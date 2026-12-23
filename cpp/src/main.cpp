#include "empire/routing_engine.hpp"

#include <iomanip>
#include <iostream>
#include <vector>

int main() {
    try {
        const std::vector<std::string> nodes{
            "District Hospital", "Hazratganj Junction", "Civil Hospital", "Incident Site"};
        const std::vector<empire::RoadSegment> roads{
            {"R-01", "District Hospital", "Hazratganj Junction", 4.0, true, {}},
            {"R-02", "Hazratganj Junction", "Incident Site", 6.0, true, {}},
            {"R-03", "District Hospital", "Civil Hospital", 5.0, true, {}},
            {"R-04", "Civil Hospital", "Incident Site", 4.0, true,
             {"ambulance", "fire", "police", "rescue"}},
        };
        const empire::RoutingEngine engine(nodes, roads);
        const std::vector<empire::RouteRequest> requests{
            {"AMB-001", "District Hospital", "Incident Site", "ambulance", 5},
            {"FIRE-001", "District Hospital", "Incident Site", "fire", 4},
            {"POL-001", "Hazratganj Junction", "Incident Site", "police", 2},
        };
        const auto plans = engine.plan_batch(requests);

        std::cout << "EMPIRE offline emergency mobility priority demo\n";
        for (const auto& plan : plans) {
            std::cout << "\nRequest " << plan.request_id << " (" << plan.vehicle_type
                      << ", severity " << plan.emergency_level << ", priority "
                      << plan.priority_score << ")\n";
            if (!plan.route.reachable || !plan.route.estimated_travel_time_minutes.has_value()) {
                std::cout << "  Status: unroutable\n";
                continue;
            }
            std::cout << "  Route: ";
            for (std::size_t index = 0; index < plan.route.nodes.size(); ++index) {
                if (index != 0U) {
                    std::cout << " -> ";
                }
                std::cout << plan.route.nodes[index];
            }
            std::cout << "\n  Road segments: ";
            for (std::size_t index = 0; index < plan.route.road_ids.size(); ++index) {
                if (index != 0U) {
                    std::cout << ", ";
                }
                std::cout << plan.route.road_ids[index];
            }
            std::cout << "\n  Estimated travel time: " << std::fixed << std::setprecision(1)
                      << *plan.route.estimated_travel_time_minutes << " minutes\n";
        }
        std::cout << "\nLive traffic: not connected | Dispatch: not executed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "EMPIRE error: " << error.what() << '\n';
        return 2;
    }
}
