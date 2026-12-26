# ADR 0018: Explicit database schema migrations

- Status: Accepted
- Date: 2026-12-26

## Context

The SQLite schema currently uses CREATE TABLE IF NOT EXISTS. This initializes a fresh database but does not evolve an existing database when new columns or tables are introduced.

## Decision

Introduce a small ordered migration registry with an integer schema version stored in PRAGMA user_version or a dedicated schema metadata table. Migrations run inside an exclusive transaction and are recognized after application. Startup must fail closed if the database version is newer than the application supports.

## Consequences

Each migration needs a test against both an empty database and a copy of the previous schema. Backups are required before destructive changes. A rollback procedure must be documented. Avoid runtime ORM migration frameworks for this small SQLite schema until complexity justifies them.
