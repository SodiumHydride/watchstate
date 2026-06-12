from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Callable

from watchstate.types import Snapshot


class SQLiteStore:
    def __init__(
        self,
        db_path: Path,
        serialize: Callable[[dict[str, Any]], str] = json.dumps,
        deserialize: Callable[[str], dict[str, Any]] = json.loads,
    ) -> None:
        self._serialize = serialize
        self._deserialize = deserialize
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), timeout=10)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                key TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )

    def load(self) -> dict[str, dict[str, Any]]:
        cur = self._conn.execute("SELECT key, payload FROM items")
        return {row[0]: self._deserialize(row[1]) for row in cur.fetchall()}

    def save(self, snapshot: Snapshot) -> None:
        self._conn.execute("DELETE FROM items")
        self._conn.executemany(
            "INSERT INTO items (key, payload) VALUES (?, ?)",
            [(k, self._serialize(v)) for k, v in snapshot.items.items()],
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
