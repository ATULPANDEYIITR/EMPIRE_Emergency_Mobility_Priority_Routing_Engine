#include "empire/routing_engine.hpp"

#include <cmath>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

void expect(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template <typename Function>
void expect_invalid_argument(Function&& operation, const std::string& message) {
    bool rejected = false;
    try {
        operation();
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    expect(rejected, message);
}

void test_fastest_route() {
    const empire::RoutingEngine engine(
        {"A", "B", "C", "D"},
        {{"A-B", "A", "B", 2.0, true, {}},
         {"B-D", "B", "D", 2.0, true, {}},
         {"A-C", "A", "C", 1.0, true, {}},
         {"C-D", "C", "D", 8.0, true, {}}});
    const auto route = engine.plan_route("A", "D", "ambulance");
    expect(route.reachable, "fastest route should be reachable");
    expect(route.nodes == std::vector<std::string>({"A", "B", "D"}), "wrong route nodes");
    expect(route.road_ids == std::vector<std::string>({"A-B", "B-D"}), "wrong road ids");
    expect(route.estimated_travel_time_minutes.has_value(), "reachable route must include a travel-time estimate");
    expect(std::abs(*route.estimated_travel_time_minutes - 4.0) < 1e-9, "wrong travel time");
}

void test_closed_road_and_vehicle_access() {
    const empire::RoutingEngine engine(
        {"A", "B", "C"},
        {{"A-B", "A", "B", 1.0, false, {}},
         {"A-C", "A", "C", 2.0, true, {"fire"}},
         {"C-B", "C", "B", 2.0, true, {"fire"}}});
    expect(!engine.plan_route("A", "B", "ambulance").reachable,
           "ambulance must not use a fire-only road");
    const auto route = engine.plan_route("A", "B", "fire");
    expect(route.reachable, "fire vehicle should have a feasible detour");
    expect(route.estimated_travel_time_minutes.has_value(),
           "reachable detour must include a travel-time estimate");
    expect(std::abs(*route.estimated_travel_time_minutes - 4.0) < 1e-9,
           "detour travel time is incorrect");
}

void test_deterministic_tie_break() {
    const empire::RoutingEngine engine(
        {"A", "B", "C", "D"},
        {{"Z-1", "A", "B", 1.0, true, {}},
         {"Z-2", "B", "D", 1.0, true, {}},
         {"A-1", "A", "C", 1.0, true, {}},
         {"A-2", "C", "D", 1.0, true, {}}});
    const auto route = engine.plan_route("A", "D", "ambulance");
    expect(route.road_ids == std::vector<std::string>({"A-1", "A-2"}),
           "equal routes should use lexicographically smallest road-id sequence");
}

void test_same_node_and_unreachable() {
    const empire::RoutingEngine engine({"A", "B"}, {{"A-B", "A", "B", 3.0, true, {}}});
    const auto same = engine.plan_route("A", "A", "police");
    expect(same.reachable && same.nodes == std::vector<std::string>({"A"}),
           "same-node route should be an empty trip");
    expect(same.estimated_travel_time_minutes.has_value() && *same.estimated_travel_time_minutes == 0.0,
           "same-node route should cost zero");
    const auto unreachable = engine.plan_route("B", "A", "police");
    expect(!unreachable.reachable && !unreachable.estimated_travel_time_minutes.has_value(),
           "unreachable route must not report a zero-minute estimate");
}

void test_input_normalization_matches_python_contract() {
    const empire::RoutingEngine engine(
        {" A ", "B "},
        {{" R-1 ", " A ", " B ", 1.0, true, {" ambulance "}}});
    const auto route = engine.plan_route(" A ", " B ", " AMBULANCE ");
    expect(route.reachable, "trimmed, case-insensitive request should be routable");
    expect(route.nodes == std::vector<std::string>({"A", "B"}),
           "route nodes should use normalized identifiers");
    expect(route.road_ids == std::vector<std::string>({"R-1"}),
           "road identifiers should be normalized");
    const auto plans = engine.plan_batch({{" REQ-1 ", " A ", " B ", " AMBULANCE ", 5}});
    expect(plans.size() == 1U && plans[0].request_id == "REQ-1" &&
               plans[0].vehicle_type == "ambulance" && plans[0].priority_score == 504,
           "batch request fields should be normalized consistently");
    expect(empire::RoutingEngine::priority_score(
               {"REQ-2", "A", "B", " FIRE ", 4}) == 403,
           "priority_score should normalize vehicle class names");
}

void test_normalized_duplicate_identifiers_are_rejected() {
    expect_invalid_argument(
        [] {
            const empire::RoutingEngine engine({"A", " A "}, {});
            (void)engine;
        },
        "node identifiers that normalize to the same value must be rejected");
    const empire::RoutingEngine engine({"A", "B"}, {{"R-1", "A", "B", 1.0, true, {}}});
    expect_invalid_argument(
        [&engine] {
            (void)engine.plan_batch({
                {"DUP", "A", "B", "ambulance", 3},
                {" DUP ", "A", "B", "fire", 2},
            });
        },
        "request identifiers that normalize to the same value must be rejected");
}

void test_invalid_road_cost_rejected() {
    expect_invalid_argument(
        [] {
            const empire::RoutingEngine engine({"A", "B"}, {{"bad", "A", "B", 0.0, true, {}}});
            (void)engine;
        },
        "zero road cost must be rejected");
}

void test_batch_priority_and_stable_ties() {
    const empire::RoutingEngine engine(
        {"A", "B"}, {{"A-B", "A", "B", 2.0, true, {}}});
    const std::vector<empire::RouteRequest> requests{
        {"POL-4", "A", "B", "police", 4},
        {"AMB-4-A", "A", "B", "ambulance", 4},
        {"OTHER-3", "A", "B", "other", 3},
        {"AMB-5", "A", "B", "ambulance", 5},
        {"FIRE-4", "A", "B", "fire", 4},
        {"AMB-4-B", "A", "B", "ambulance", 4},
    };

    const auto plans = engine.plan_batch(requests);
    const std::vector<std::string> expected{
        "AMB-5", "AMB-4-A", "AMB-4-B", "FIRE-4", "POL-4", "OTHER-3"};
    expect(plans.size() == expected.size(), "batch plan count is incorrect");
    for (std::size_t index = 0; index < expected.size(); ++index) {
        expect(plans[index].request_id == expected[index], "batch priority order is incorrect");
        expect(plans[index].route.reachable, "batch route should be reachable");
    }
    expect(plans[0].priority_score == 504, "ambulance level-five priority score is incorrect");
    expect(plans[3].priority_score == 403, "fire priority score is incorrect");
}

void test_batch_keeps_unroutable_requests() {
    const empire::RoutingEngine engine(
        {"A", "B"}, {{"A-B", "A", "B", 2.0, true, {}}});
    const auto plans = engine.plan_batch({
        {"RETURN", "B", "A", "ambulance", 5},
        {"OUTBOUND", "A", "B", "police", 2},
    });
    expect(plans.size() == 2U, "unroutable requests must remain in the result");
    expect(plans[0].request_id == "RETURN" && !plans[0].route.reachable &&
               !plans[0].route.estimated_travel_time_minutes.has_value(),
           "unroutable high-priority request was not reported correctly");
    expect(plans[1].request_id == "OUTBOUND" && plans[1].route.reachable,
           "reachable lower-priority request was not reported correctly");
}

void test_batch_rejects_invalid_requests() {
    const empire::RoutingEngine engine(
        {"A", "B"}, {{"A-B", "A", "B", 2.0, true, {}}});

    expect_invalid_argument(
        [&engine] {
            (void)engine.plan_batch({
                {"DUP", "A", "B", "ambulance", 3},
                {"DUP", "A", "B", "police", 2},
            });
        },
        "duplicate request ids must be rejected");
    expect_invalid_argument(
        [&engine] { (void)engine.plan_batch({{"BAD", "A", "B", "ambulance", 6}}); },
        "out-of-range emergency levels must be rejected");
    expect_invalid_argument(
        [&engine] { (void)engine.plan_batch({{"BAD", "X", "B", "ambulance", 3}}); },
        "unknown request origins must be rejected");
    expect_invalid_argument(
        [&engine] { (void)engine.plan_batch({{"BAD", "A", "B", "taxi", 3}}); },
        "unsupported vehicle classes must be rejected");
}

}  // namespace

int main() {
    try {
        test_fastest_route();
        test_closed_road_and_vehicle_access();
        test_deterministic_tie_break();
        test_same_node_and_unreachable();
        test_input_normalization_matches_python_contract();
        test_normalized_duplicate_identifiers_are_rejected();
        test_invalid_road_cost_rejected();
        test_batch_priority_and_stable_ties();
        test_batch_keeps_unroutable_requests();
        test_batch_rejects_invalid_requests();
        std::cout << "All EMPIRE C++ tests passed.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "EMPIRE C++ test failure: " << error.what() << '\n';
        return 1;
    }
}
