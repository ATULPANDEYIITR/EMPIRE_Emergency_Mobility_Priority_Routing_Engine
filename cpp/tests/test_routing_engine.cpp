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
    expect(std::abs(route.estimated_travel_time_minutes - 4.0) < 1e-9, "wrong travel time");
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
    expect(std::abs(route.estimated_travel_time_minutes - 4.0) < 1e-9,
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
    expect(same.estimated_travel_time_minutes == 0.0, "same-node route should cost zero");
    expect(!engine.plan_route("B", "A", "police").reachable,
           "directed graph should not create a reverse road");
}

void test_invalid_road_cost_rejected() {
    bool rejected = false;
    try {
        const empire::RoutingEngine engine({"A", "B"}, {{"bad", "A", "B", 0.0, true, {}}});
        (void)engine;
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    expect(rejected, "zero road cost must be rejected");
}

}  // namespace

int main() {
    try {
        test_fastest_route();
        test_closed_road_and_vehicle_access();
        test_deterministic_tie_break();
        test_same_node_and_unreachable();
        test_invalid_road_cost_rejected();
        std::cout << "All EMPIRE C++ tests passed.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "EMPIRE C++ test failure: " << error.what() << '\n';
        return 1;
    }
}
