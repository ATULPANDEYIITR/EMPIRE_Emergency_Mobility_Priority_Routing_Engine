# ADR 0013: Scenario pagination and deterministic ordering

- Status: Accepted
- Date: 2026-12-26

## Context

The scenario library endpoint currently returns all records. This is convenient for a small local demo but creates unbounded responses as saved scenarios accumulate.

## Decision

Add bounded pagination with a default page size and a strict maximum. Use a stable ordering on update timestamp and ID. Return page metadata and the number of records in the selected page separately from the total count. Keep the existing response fields during a documented transition or version the response deliberately.

## Consequences

The browser must load one page at a time and handle an empty final page. Tests must cover page boundaries, negative values, excessive limits, deterministic ordering, and empty databases. Scenario records remain small and do not include full JSON unless requested by a detail endpoint.
