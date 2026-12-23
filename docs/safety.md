# Safety and operating boundaries

EMPIRE currently performs offline route calculations on user-supplied data. It is not certified or validated for emergency operations.

## Current guarantees

- A road is ignored when `is_open` is false.
- A road with an explicit vehicle allow-list is used only by a listed supported vehicle class.
- Road travel-time values must be positive and finite.
- Invalid identifiers, unknown graph endpoints, unsupported vehicle types, duplicate IDs, and invalid severity values are rejected before planning.
- A route that cannot be found is reported as `unroutable` rather than silently replaced with an unverified path.
- Output identifies that live traffic was not used and that dispatch was not executed.

## Not implemented

- Live maps, GPS, traffic congestion, incidents, roadworks, weather, or closures.
- Emergency-service dispatch, vehicle telemetry, communications, or traffic-signal pre-emption.
- Road capacity, lane restrictions beyond the supplied allow-list, vehicle dimensions, bridge/load restrictions, turn restrictions, or multi-vehicle conflict resolution.
- Route freshness, ETA calibration against actual trips, operational failover, authentication, audit logging, or jurisdiction-specific legal controls.

## Required controls before operational use

1. Obtain authoritative, licensed road, restriction, and closure data from responsible agencies.
2. Define freshness thresholds and fail closed or request human review when inputs are stale, missing, or contradictory.
3. Verify route legality and vehicle suitability with local emergency-service authorities.
4. Keep a trained human dispatcher responsible for decisions and provide a tested manual fallback.
5. Validate performance and failure behavior in simulation and supervised field trials before any live use.
6. Complete security, privacy, safety, and legal reviews for every data source and integration.

Do not use this software as the sole navigation or dispatch source in an emergency. Call the appropriate local emergency number and follow official instructions.
