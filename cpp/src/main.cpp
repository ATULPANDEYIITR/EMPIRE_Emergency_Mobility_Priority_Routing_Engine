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
        const auto route = engine.plan_route("District Hospital", "Incident Site", "ambulance");

        if (!route.reachable) {
            std::cerr << "No feasible route found.\n";
            return 1;
        }

        std::cout << "EMPIRE offline emergency mobility routing demo\n";
        std::cout << "Route: ";
        for (std::size_t index = 0; index < route.nodes.size(); ++index) {
            if (index != 0U) {
                std::cout << " -> ";
            }
            std::cout << route.nodes[index];
        }
        std::cout << "\nRoad segments: ";
        for (std::size_t index = 0; index < route.road_ids.size(); ++index) {
            if (index != 0U) {
                std::cout << ", ";
            }
            std::cout << route.road_ids[index];
        }
        std::cout << "\nEstimated travel time: " << std::fixed << std::setprecision(1)
                  << route.estimated_travel_time_minutes << " minutes\n";
        std::cout << "Live traffic: not connected | Dispatch: not executed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "EMPIRE error: " << error.what() << '\n';
        return 2;
    }
}
