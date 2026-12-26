#ifndef EMPIRE_ROUTING_ENGINE_HPP
#define EMPIRE_ROUTING_ENGINE_HPP

#include <algorithm>
#include <cmath>
#include <cctype>
#include <cstddef>
#include <limits>
#include <optional>
#include <queue>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace empire {

struct RoadSegment {
    std::string id;
    std::string source;
    std::string target;
    double travel_time_minutes{};
    bool is_open{true};
    std::vector<std::string> allowed_vehicle_types;
};

struct Route {
    bool reachable{false};
    std::vector<std::string> nodes;
    std::vector<std::string> road_ids;
    std::optional<double> estimated_travel_time_minutes;
};

struct RouteRequest {
    std::string request_id;
    std::string origin;
    std::string destination;
    std::string vehicle_type;
    int emergency_level{3};
};

struct RoutePlan {
    std::string request_id;
    std::string vehicle_type;
    int emergency_level{};
    int priority_score{};
    Route route;
};

class RoutingEngine {
public:
    RoutingEngine(std::vector<std::string> nodes, std::vector<RoadSegment> roads) {
        if (nodes.empty()) {
            throw std::invalid_argument("nodes must contain at least one location");
        }
        for (auto& node : nodes) {
            node = normalize_text(node, "node");
            if (!nodes_.insert(node).second) {
                throw std::invalid_argument("duplicate node: " + node);
            }
        }

        std::unordered_set<std::string> road_ids;
        for (auto& road : roads) {
            road.id = normalize_text(road.id, "road id");
            road.source = normalize_text(road.source, "road source");
            road.target = normalize_text(road.target, "road target");
            if (!std::isfinite(road.travel_time_minutes) || road.travel_time_minutes <= 0.0) {
                throw std::invalid_argument("road travel time must be a positive finite number");
            }
            if (!road_ids.insert(road.id).second) {
                throw std::invalid_argument("duplicate road id: " + road.id);
            }
            if (nodes_.count(road.source) == 0U) {
                throw std::invalid_argument("unknown road source node: " + road.source);
            }
            if (nodes_.count(road.target) == 0U) {
                throw std::invalid_argument("unknown road target node: " + road.target);
            }
            std::unordered_set<std::string> allowed_seen;
            for (auto& vehicle : road.allowed_vehicle_types) {
                vehicle = normalize_text(vehicle, "allowed vehicle type");
                validate_vehicle_type(vehicle);
                if (!allowed_seen.insert(vehicle).second) {
                    throw std::invalid_argument("duplicate allowed vehicle type on road: " + road.id);
                }
            }
            adjacency_[road.source].push_back(std::move(road));
        }

        for (auto& entry : adjacency_) {
            auto& outgoing = entry.second;
            std::sort(outgoing.begin(), outgoing.end(), [](const RoadSegment& left, const RoadSegment& right) {
                return std::tie(left.target, left.id) < std::tie(right.target, right.id);
            });
        }
    }

    Route plan_route(std::string origin, std::string destination,
                     std::string vehicle_type) const {
        origin = normalize_text(origin, "origin");
        destination = normalize_text(destination, "destination");
        vehicle_type = normalize_vehicle_type(vehicle_type);
        if (nodes_.count(origin) == 0U) {
            throw std::invalid_argument("unknown origin node: " + origin);
        }
        if (nodes_.count(destination) == 0U) {
            throw std::invalid_argument("unknown destination node: " + destination);
        }
        if (origin == destination) {
            return Route{true, {origin}, {}, std::optional<double>{0.0}};
        }

        struct Label {
            double distance;
            std::vector<std::string> road_key;
            std::string previous_node;
            std::string previous_road;
            bool has_previous{false};
        };
        struct State {
            double distance;
            std::vector<std::string> road_key;
            std::string node;
        };
        struct LaterState {
            bool operator()(const State& left, const State& right) const {
                return std::tie(left.distance, left.road_key, left.node) >
                       std::tie(right.distance, right.road_key, right.node);
            }
        };

        std::unordered_map<std::string, Label> best;
        best.emplace(origin, Label{0.0, {}, {}, {}, false});
        std::priority_queue<State, std::vector<State>, LaterState> pending;
        pending.push(State{0.0, {}, origin});

        while (!pending.empty()) {
            State current = pending.top();
            pending.pop();
            const auto known = best.find(current.node);
            if (known == best.end() || current.distance != known->second.distance ||
                current.road_key != known->second.road_key) {
                continue;
            }
            if (current.node == destination) {
                break;
            }

            const auto outgoing = adjacency_.find(current.node);
            if (outgoing == adjacency_.end()) {
                continue;
            }
            for (const auto& road : outgoing->second) {
                if (!road.is_open || !permits(road, vehicle_type)) {
                    continue;
                }
                const double candidate_distance = current.distance + road.travel_time_minutes;
                if (!std::isfinite(candidate_distance)) {
                    continue;
                }
                std::vector<std::string> candidate_key = current.road_key;
                candidate_key.push_back(road.id);
                const auto existing = best.find(road.target);
                const bool improves = existing == best.end() ||
                    std::tie(candidate_distance, candidate_key) <
                    std::tie(existing->second.distance, existing->second.road_key);
                if (improves) {
                    best[road.target] = Label{candidate_distance, candidate_key,
                                               current.node, road.id, true};
                    pending.push(State{candidate_distance, std::move(candidate_key), road.target});
                }
            }
        }

        const auto final_label = best.find(destination);
        if (final_label == best.end()) {
            return Route{};
        }

        std::vector<std::string> reverse_nodes{destination};
        std::vector<std::string> reverse_roads;
        std::string cursor = destination;
        while (cursor != origin) {
            const auto label = best.find(cursor);
            if (label == best.end() || !label->second.has_previous) {
                throw std::logic_error("route reconstruction failed for a reachable destination");
            }
            reverse_roads.push_back(label->second.previous_road);
            cursor = label->second.previous_node;
            reverse_nodes.push_back(cursor);
        }
        std::reverse(reverse_nodes.begin(), reverse_nodes.end());
        std::reverse(reverse_roads.begin(), reverse_roads.end());
        return Route{true, std::move(reverse_nodes), std::move(reverse_roads),
                     std::optional<double>{final_label->second.distance}};
    }

    std::vector<RoutePlan> plan_batch(const std::vector<RouteRequest>& requests) const {
        std::vector<RouteRequest> normalized_requests = requests;
        std::vector<std::size_t> ordered_indices;
        ordered_indices.reserve(normalized_requests.size());
        std::unordered_set<std::string> request_ids;

        for (std::size_t index = 0; index < normalized_requests.size(); ++index) {
            auto& request = normalized_requests[index];
            request.request_id = normalize_text(request.request_id, "request id");
            request.origin = normalize_text(request.origin, "request origin");
            request.destination = normalize_text(request.destination, "request destination");
            request.vehicle_type = normalize_vehicle_type(request.vehicle_type);
            validate_request(request);
            if (!request_ids.insert(request.request_id).second) {
                throw std::invalid_argument("duplicate request id: " + request.request_id);
            }
            ordered_indices.push_back(index);
        }

        std::stable_sort(
            ordered_indices.begin(), ordered_indices.end(),
            [&normalized_requests](std::size_t left, std::size_t right) {
                return priority_score(normalized_requests[left]) >
                       priority_score(normalized_requests[right]);
            });

        std::vector<RoutePlan> plans;
        plans.reserve(ordered_indices.size());
        for (const auto index : ordered_indices) {
            const auto& request = normalized_requests[index];
            plans.push_back(RoutePlan{
                request.request_id,
                request.vehicle_type,
                request.emergency_level,
                priority_score(request),
                plan_route(request.origin, request.destination, request.vehicle_type),
            });
        }
        return plans;
    }

    static int priority_score(const RouteRequest& request) {
        if (request.emergency_level < 1 || request.emergency_level > 5) {
            throw std::invalid_argument("emergency level must be an integer from 1 to 5");
        }
        const std::string vehicle_type = normalize_vehicle_type(request.vehicle_type);
        return request.emergency_level * 100 + vehicle_priority(vehicle_type);
    }

private:
    static std::string normalize_text(const std::string& value, const std::string& field) {
        const auto is_space = [](unsigned char character) {
            return std::isspace(character) != 0;
        };
        const auto first = std::find_if_not(value.begin(), value.end(), is_space);
        const auto last = std::find_if_not(value.rbegin(), value.rend(), is_space).base();
        if (first >= last) {
            throw std::invalid_argument(field + " must be a non-empty string");
        }
        return std::string(first, last);
    }

    static std::string normalize_vehicle_type(const std::string& value) {
        std::string normalized = normalize_text(value, "vehicle_type");
        std::transform(normalized.begin(), normalized.end(), normalized.begin(),
                       [](unsigned char character) {
                           return static_cast<char>(std::tolower(character));
                       });
        validate_vehicle_type(normalized);
        return normalized;
    }

    static void validate_vehicle_type(const std::string& vehicle_type) {
        static const std::unordered_set<std::string> supported{
            "ambulance", "fire", "police", "rescue", "other"};
        if (supported.count(vehicle_type) == 0U) {
            throw std::invalid_argument("unsupported vehicle type: " + vehicle_type);
        }
    }

    static int vehicle_priority(const std::string& vehicle_type) {
        if (vehicle_type == "ambulance") {
            return 4;
        }
        if (vehicle_type == "fire") {
            return 3;
        }
        if (vehicle_type == "police") {
            return 2;
        }
        if (vehicle_type == "rescue") {
            return 1;
        }
        if (vehicle_type == "other") {
            return 0;
        }
        throw std::invalid_argument("unsupported vehicle type: " + vehicle_type);
    }

    void validate_request(const RouteRequest& request) const {
        validate_vehicle_type(request.vehicle_type);
        if (request.emergency_level < 1 || request.emergency_level > 5) {
            throw std::invalid_argument("emergency level must be an integer from 1 to 5");
        }
        if (nodes_.count(request.origin) == 0U) {
            throw std::invalid_argument("unknown origin node: " + request.origin);
        }
        if (nodes_.count(request.destination) == 0U) {
            throw std::invalid_argument("unknown destination node: " + request.destination);
        }
    }

    static bool permits(const RoadSegment& road, const std::string& vehicle_type) {
        return road.allowed_vehicle_types.empty() ||
               std::find(road.allowed_vehicle_types.begin(), road.allowed_vehicle_types.end(),
                         vehicle_type) != road.allowed_vehicle_types.end();
    }

    std::unordered_set<std::string> nodes_;
    std::unordered_map<std::string, std::vector<RoadSegment>> adjacency_;
};

}  // namespace empire

#endif  // EMPIRE_ROUTING_ENGINE_HPP
