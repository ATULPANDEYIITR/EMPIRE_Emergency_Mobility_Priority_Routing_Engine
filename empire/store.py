"""SQLite-backed persistence for named EMPIRE scenarios."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

AUDIT_EVENT_PATTERN = re.compile(r"^[a-z][a-z0-9_.-]{0,79}$")
AUDIT_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
AUDIT_METADATA_KEYS = frozenset({
    "name", "route_count", "planned_count", "unroutable_count", "reason_code", "changed_fields"
})

from .migrations import apply_migrations


class IdempotencyConflictError(RuntimeError):
    """Raised when an idempotency key is reused with a different payload."""


class ScenarioRevisionConflictError(RuntimeError):
    """Raised when an update is based on a stale scenario revision."""

    def __init__(self, expected_revision: int, current_revision: int) -> None:
        self.expected_revision = expected_revision
        self.current_revision = current_revision
        super().__init__(
            f"scenario revision conflict: expected {expected_revision}, current {current_revision}"
        )


class ScenarioStore:
    """Small, transactional repository for user-supplied scenario documents."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=5.0)
        if os.name == "posix":
            os.chmod(self.database_path, 0o600)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            apply_migrations(connection)

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    @staticmethod
    def _serialize(scenario: dict[str, Any]) -> str:
        return json.dumps(scenario, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

    @staticmethod
    def _record(row: sqlite3.Row, *, include_scenario: bool) -> dict[str, Any]:
        item: dict[str, Any] = {
            "id": row["id"],
            "name": row["name"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "revision": row["revision"],
        }
        if include_scenario:
            item["scenario"] = json.loads(row["scenario_json"])
        return item

    def ping(self) -> bool:
        with self._connection() as connection:
            return connection.execute("SELECT 1").fetchone()[0] == 1

    @staticmethod
    def _search_pattern(query: str | None) -> str | None:
        if query is None or not query.strip():
            return None
        escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return f"%{escaped}%"

    @staticmethod
    def _validate_page(limit: int, offset: int) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer from 1 to 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")

    def count_scenarios(self, query: str | None = None) -> int:
        pattern = self._search_pattern(query)
        with self._connection() as connection:
            if pattern is None:
                row = connection.execute("SELECT COUNT(*) FROM scenarios").fetchone()
            else:
                row = connection.execute(
                    "SELECT COUNT(*) FROM scenarios WHERE name LIKE ? ESCAPE '\\'",
                    (pattern,),
                ).fetchone()
        return int(row[0])

    def list_scenarios(
        self, *, limit: int = 50, offset: int = 0, query: str | None = None
    ) -> list[dict[str, Any]]:
        self._validate_page(limit, offset)
        pattern = self._search_pattern(query)
        sql = "SELECT id, name, created_at, updated_at, revision FROM scenarios "
        parameters: tuple[Any, ...] = ()
        if pattern is not None:
            sql += "WHERE name LIKE ? ESCAPE '\\' "
            parameters = (pattern,)
        sql += "ORDER BY updated_at DESC, id LIMIT ? OFFSET ?"
        parameters += (limit, offset)
        with self._connection() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [self._record(row, include_scenario=False) for row in rows]

    def get_scenario(self, scenario_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, name, scenario_json, created_at, updated_at, revision "
                "FROM scenarios WHERE id = ?",
                (scenario_id,),
            ).fetchone()
        return None if row is None else self._record(row, include_scenario=True)

    def create_scenario(
        self, name: str, scenario: dict[str, Any], *, request_id: str | None = None
    ) -> dict[str, Any]:
        scenario_id = str(uuid.uuid4())
        timestamp = self._now()
        serialized = self._serialize(scenario)
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO scenarios(id, name, scenario_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (scenario_id, name, serialized, timestamp, timestamp),
            )
            if request_id is not None:
                self._insert_audit_event(
                    connection, "scenario.created", request_id,
                    scenario_id=scenario_id, metadata={"name": name},
                )
        return {
            "id": scenario_id,
            "name": name,
            "scenario": scenario,
            "created_at": timestamp,
            "updated_at": timestamp,
            "revision": 1,
        }

    def create_scenario_idempotent(
        self,
        name: str,
        scenario: dict[str, Any],
        idempotency_key: str,
        *,
        request_id: str | None = None,
        ttl_seconds: int = 86_400,
    ) -> tuple[dict[str, Any], bool]:
        """Create once per key and return the original response for safe retries."""
        if not isinstance(idempotency_key, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", idempotency_key
        ):
            raise ValueError("Idempotency-Key must be 1 to 128 safe ASCII characters")
        if (
            isinstance(ttl_seconds, bool)
            or not isinstance(ttl_seconds, int)
            or not 60 <= ttl_seconds <= 604_800
        ):
            raise ValueError("idempotency TTL must be between 60 and 604800 seconds")
        normalized_name = name.strip()
        canonical = json.dumps(
            {"name": normalized_name, "scenario": scenario},
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        request_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds").replace("+00:00", "Z")
        expiry_text = (now + timedelta(seconds=ttl_seconds)).isoformat(
            timespec="seconds"
        ).replace("+00:00", "Z")
        scope = "scenarios:create:v1"

        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM idempotency_keys WHERE expires_at <= ?", (now_text,)
            )
            existing = connection.execute(
                "SELECT request_sha256, response_json FROM idempotency_keys "
                "WHERE scope = ? AND idempotency_key = ?",
                (scope, idempotency_key),
            ).fetchone()
            if existing is not None:
                if existing["request_sha256"] != request_digest:
                    raise IdempotencyConflictError(
                        "Idempotency-Key was already used with a different request payload."
                    )
                return json.loads(existing["response_json"]), True

            scenario_id = str(uuid.uuid4())
            timestamp = now_text
            serialized = self._serialize(scenario)
            connection.execute(
                "INSERT INTO scenarios(id, name, scenario_json, created_at, updated_at, revision) "
                "VALUES (?, ?, ?, ?, ?, 1)",
                (scenario_id, normalized_name, serialized, timestamp, timestamp),
            )
            record = {
                "id": scenario_id,
                "name": normalized_name,
                "scenario": scenario,
                "created_at": timestamp,
                "updated_at": timestamp,
                "revision": 1,
            }
            if request_id is not None:
                self._insert_audit_event(
                    connection, "scenario.created", request_id,
                    scenario_id=scenario_id, metadata={"name": normalized_name},
                )
            connection.execute(
                "INSERT INTO idempotency_keys "
                "(scope, idempotency_key, request_sha256, response_json, created_at, expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    scope,
                    idempotency_key,
                    request_digest,
                    json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
                    timestamp,
                    expiry_text,
                ),
            )
        return record, False

    def update_scenario(
        self,
        scenario_id: str,
        name: str,
        scenario: dict[str, Any],
        *,
        expected_revision: int | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any] | None:
        timestamp = self._now()
        serialized = self._serialize(scenario)
        with self._connection() as connection:
            if expected_revision is None:
                cursor = connection.execute(
                    "UPDATE scenarios SET name = ?, scenario_json = ?, updated_at = ?, "
                    "revision = revision + 1 WHERE id = ?",
                    (name, serialized, timestamp, scenario_id),
                )
            else:
                if (
                    isinstance(expected_revision, bool)
                    or not isinstance(expected_revision, int)
                    or expected_revision < 1
                ):
                    raise ValueError("expected_revision must be a positive integer")
                cursor = connection.execute(
                    "UPDATE scenarios SET name = ?, scenario_json = ?, updated_at = ?, "
                    "revision = revision + 1 WHERE id = ? AND revision = ?",
                    (name, serialized, timestamp, scenario_id, expected_revision),
                )
            if cursor.rowcount != 1:
                current = connection.execute(
                    "SELECT revision FROM scenarios WHERE id = ?", (scenario_id,)
                ).fetchone()
                if current is None:
                    return None
                if expected_revision is not None:
                    raise ScenarioRevisionConflictError(expected_revision, int(current[0]))
                return None
            if request_id is not None:
                self._insert_audit_event(
                    connection, "scenario.updated", request_id,
                    scenario_id=scenario_id, metadata={"name": name},
                )
        return self.get_scenario(scenario_id)

    def delete_scenario(self, scenario_id: str, *, request_id: str | None = None) -> bool:
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM scenarios WHERE id = ?", (scenario_id,))
            deleted = cursor.rowcount == 1
            if deleted and request_id is not None:
                self._insert_audit_event(
                    connection, "scenario.deleted", request_id, scenario_id=scenario_id
                )
        return deleted

    @staticmethod
    def _audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
        if metadata is None:
            return {}
        if not isinstance(metadata, dict):
            raise ValueError("audit metadata must be an object")
        unknown = set(metadata) - AUDIT_METADATA_KEYS
        if unknown:
            raise ValueError(f"unsupported audit metadata key(s): {', '.join(sorted(unknown))}")
        encoded = json.dumps(metadata, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > 4096:
            raise ValueError("audit metadata exceeds the 4 KiB limit")
        return json.loads(encoded)

    def _insert_audit_event(
        self,
        connection: sqlite3.Connection,
        event_type: str,
        request_id: str,
        *,
        outcome: str = "success",
        scenario_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(event_type, str) or not AUDIT_EVENT_PATTERN.fullmatch(event_type):
            raise ValueError("event_type must be a lowercase audit event identifier")
        if not isinstance(request_id, str) or not AUDIT_REQUEST_ID_PATTERN.fullmatch(request_id):
            raise ValueError("request_id must be a safe, bounded identifier")
        if outcome not in {"success", "failure"}:
            raise ValueError("audit outcome must be success or failure")
        safe_metadata = self._audit_metadata(metadata)
        event = {
            "id": str(uuid.uuid4()),
            "created_at": self._now(),
            "request_id": request_id,
            "event_type": event_type,
            "scenario_id": scenario_id,
            "outcome": outcome,
            "metadata": safe_metadata,
        }
        serialized = json.dumps(
            safe_metadata, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
        connection.execute(
            "INSERT INTO audit_events "
            "(id, created_at, request_id, event_type, scenario_id, outcome, metadata_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                event["id"], event["created_at"], request_id, event_type,
                scenario_id, outcome, serialized,
            ),
        )
        return event

    def record_audit_event(
        self,
        event_type: str,
        request_id: str,
        *,
        outcome: str = "success",
        scenario_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._connection() as connection:
            return self._insert_audit_event(
                connection, event_type, request_id, outcome=outcome,
                scenario_id=scenario_id, metadata=metadata,
            )

    def list_audit_events(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        scenario_id: str | None = None,
    ) -> list[dict[str, Any]]:
        self._validate_page(limit, offset)
        sql = (
            "SELECT id, created_at, request_id, event_type, scenario_id, outcome, metadata_json "
            "FROM audit_events "
        )
        parameters: tuple[Any, ...] = ()
        if scenario_id is not None:
            sql += "WHERE scenario_id = ? "
            parameters = (scenario_id,)
        sql += "ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
        parameters += (limit, offset)
        with self._connection() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "request_id": row["request_id"],
                "event_type": row["event_type"],
                "scenario_id": row["scenario_id"],
                "outcome": row["outcome"],
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in rows
        ]

    def count_audit_events(self, scenario_id: str | None = None) -> int:
        with self._connection() as connection:
            if scenario_id is None:
                row = connection.execute("SELECT COUNT(*) FROM audit_events").fetchone()
            else:
                row = connection.execute(
                    "SELECT COUNT(*) FROM audit_events WHERE scenario_id = ?", (scenario_id,)
                ).fetchone()
        return int(row[0])

    @staticmethod
    def _aware_utc_timestamp(value: datetime) -> str:
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be a timezone-aware datetime")
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    def count_expired_idempotency_keys(self, now: datetime | None = None) -> int:
        timestamp = self._aware_utc_timestamp(now or datetime.now(timezone.utc))
        with self._connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM idempotency_keys WHERE expires_at <= ?", (timestamp,)
            ).fetchone()
        return int(row[0])

    def purge_expired_idempotency_keys(self, now: datetime | None = None) -> int:
        timestamp = self._aware_utc_timestamp(now or datetime.now(timezone.utc))
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM idempotency_keys WHERE expires_at <= ?", (timestamp,)
            )
        return cursor.rowcount

    def count_audit_events_before(self, cutoff: datetime) -> int:
        timestamp = self._aware_utc_timestamp(cutoff)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE created_at < ?", (timestamp,)
            ).fetchone()
        return int(row[0])

    def purge_audit_events_before(self, cutoff: datetime) -> int:
        timestamp = self._aware_utc_timestamp(cutoff)
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM audit_events WHERE created_at < ?", (timestamp,)
            )
        return cursor.rowcount
