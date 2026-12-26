# Offline network diagnostics

The optional API provides `POST /api/v1/scenarios/{scenario_id}/diagnostics` for a saved scenario. The endpoint is authenticated whenever the scenario API requires a bearer token.

## Reported network measures

- Number of locations and road segments.
- Number of open, closed, and vehicle-restricted road segments.
- Weakly connected components of the open road network.
- Locations with no open incoming or outgoing road segment.
- Number of route requests by vehicle type.
- Planned and unroutable request counts and unroutable request IDs.
- Warnings for isolated locations, closed links, disconnected components, and unroutable requests.

Weak connectivity ignores direction only for structural grouping. It does not mean a route exists in both directions. Route feasibility is calculated by the existing directed routing engine with vehicle access restrictions.

## Interpretation

Diagnostics describe only the scenario document submitted by the operator. They do not verify that the locations or roads exist in the physical world, that the road data is current, or that the route is safe or legally usable. A structurally connected graph may still be invalid for a real vehicle because dimensions, turning restrictions, temporary closures, bridge limits, or emergency-specific rules may be missing.

The response includes `live_traffic_used: false` and `dispatch_executed: false`. A successful diagnostic is not operational approval.

## Auditing

Each diagnostics call records a minimal `scenario.analyzed` event with counts only. Scenario JSON and route payloads are not copied into the audit metadata.
