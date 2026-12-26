"""SQLite-backed persistence for named EMPIRE scenarios."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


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
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS scenarios (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    scenario_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_scenarios_updated_at "
                "ON scenarios(updated_at DESC, id)"
            )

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
                    "SELECT COUNT(*) FROM scenarios WHERE name LIKE ? ESCAPE '\\\\'",
                    (pattern,),
                ).fetchone()
        return int(row[0])

    def list_scenarios(
        self, *, limit: int = 50, offset: int = 0, query: str | None = None
    ) -> list[dict[str, Any]]:
        self._validate_page(limit, offset)
        pattern = self._search_pattern(query)
        sql = "SELECT id, name, created_at, updated_at FROM scenarios "
        parameters: tuple[Any, ...] = ()
        if pattern is not None:
            sql += "WHERE name LIKE ? ESCAPE '\\\\' "
            parameters = (pattern,)
        sql += "ORDER BY updated_at DESC, id LIMIT ? OFFSET ?"
        parameters += (limit, offset)
        with self._connection() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [self._record(row, include_scenario=False) for row in rows]

    def get_scenario(self, scenario_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, name, scenario_json, created_at, updated_at "
                "FROM scenarios WHERE id = ?",
                (scenario_id,),
            ).fetchone()
        return None if row is None else self._record(row, include_scenario=True)

    def create_scenario(self, name: str, scenario: dict[str, Any]) -> dict[str, Any]:
        scenario_id = str(uuid.uuid4())
        timestamp = self._now()
        serialized = self._serialize(scenario)
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO scenarios(id, name, scenario_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (scenario_id, name, serialized, timestamp, timestamp),
            )
        return {
            "id": scenario_id,
            "name": name,
            "scenario": scenario,
            "created_at": timestamp,
            "updated_at": timestamp,
        }

    def update_scenario(
        self, scenario_id: str, name: str, scenario: dict[str, Any]
    ) -> dict[str, Any] | None:
        timestamp = self._now()
        serialized = self._serialize(scenario)
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE scenarios SET name = ?, scenario_json = ?, updated_at = ? WHERE id = ?",
                (name, serialized, timestamp, scenario_id),
            )
            if cursor.rowcount != 1:
                return None
        return self.get_scenario(scenario_id)

    def delete_scenario(self, scenario_id: str) -> bool:
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM scenarios WHERE id = ?", (scenario_id,))
        return cursor.rowcount == 1
