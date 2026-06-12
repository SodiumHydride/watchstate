from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Callable

from watchstate.diff import compute_changes
from watchstate.storage import SQLiteStore
from watchstate.types import Change, Snapshot


class Watcher:
    def __init__(
        self,
        db_path: str | Path,
        serialize: Callable[[dict[str, Any]], str] = json.dumps,
        deserialize: Callable[[str], dict[str, Any]] = json.loads,
    ) -> None:
        self._db_path = Path(db_path)
        self._serialize = serialize
        self._deserialize = deserialize

    def __enter__(self) -> Watcher:
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    async def __aenter__(self) -> Watcher:
        return self

    async def __aexit__(self, *exc: object) -> None:
        pass

    def check(
        self,
        fetch: Callable[[], list[dict[str, Any]]],
        key: str,
        watch: list[str] | None = None,
    ) -> list[Change]:
        raw = fetch()
        return self._run(raw, key, watch)

    async def acheck(
        self,
        fetch: Callable[[], Any],
        key: str,
        watch: list[str] | None = None,
    ) -> list[Change]:
        result = fetch()
        if asyncio.iscoroutine(result) or asyncio.isfuture(result):
            raw = await result
        else:
            raw = result
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, lambda: self._run(raw, key, watch))

    def _run(
        self,
        raw: list[dict[str, Any]],
        key: str,
        watch: list[str] | None,
    ) -> list[Change]:
        new_items: dict[str, dict[str, Any]] = {}
        for i, item in enumerate(raw):
            if not isinstance(item, dict):
                raise TypeError(
                    f"fetch() must return list[dict], got {type(item).__name__} at index {i}"
                )
            if key not in item:
                raise KeyError(
                    f"Item at index {i} missing key field {key!r}. "
                    f"Available fields: {list(item.keys())}"
                )
            k = str(item[key])
            if k in new_items:
                raise ValueError(
                    f"Duplicate key {k!r} in fetch result at index {i}. "
                    "Each item must have a unique key."
                )
            new_items[k] = item

        store = SQLiteStore(self._db_path, self._serialize, self._deserialize)
        try:
            old_items = store.load()
            changes = compute_changes(old_items, new_items, watch)
            store.save(Snapshot(items=new_items))
            return changes
        finally:
            store.close()
