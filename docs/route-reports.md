# Route-plan CSV reports

The optional web application provides `POST /api/v1/scenarios/{scenario_id}/plan.csv` to calculate the saved scenario's route requests and return a downloadable UTF-8 CSV file.

## Columns

- `request_id`
- `vehicle_type`
- `status`
- `priority_score`
- `estimated_travel_time_minutes`
- `path`
- `road_ids`
- `reason`

Unroutable requests remain in the CSV. Their estimated travel-time field is blank rather than a fabricated zero. The report preserves the engine's deterministic request ordering.

## Spreadsheet safety

Text values beginning with `=`, `+`, `-`, `@`, tab, or carriage-return are prefixed with an apostrophe before CSV serialization. This reduces spreadsheet formula interpretation when opening a report in common spreadsheet applications. CSV is still untrusted input; recipients should review the file and use their spreadsheet application's import safeguards.

## Audit

The endpoint records a `route.csv_exported` event with aggregate route counts and the request ID. It does not place the full CSV contents, road graph, or credentials into the audit record.
