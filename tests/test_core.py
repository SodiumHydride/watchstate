import asyncio
import json
from pathlib import Path

import pytest

from watchstate import Watcher, Change


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test.db"


def test_first_check_all_added(db_path: Path) -> None:
    w = Watcher(db_path)
    items = [{"id": "a", "price": 10}, {"id": "b", "price": 20}]
    changes = w.check(fetch=lambda: items, key="id")
    assert len(changes) == 2
    assert all(c.type == "added" for c in changes)
    ids = {c.item["id"] for c in changes}
    assert ids == {"a", "b"}


def test_no_changes(db_path: Path) -> None:
    w = Watcher(db_path)
    items = [{"id": "a", "price": 10}]
    w.check(fetch=lambda: items, key="id")
    changes = w.check(fetch=lambda: items, key="id")
    assert changes == []


def test_modification_detected(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a", "price": 10}], key="id")
    changes = w.check(fetch=lambda: [{"id": "a", "price": 15}], key="id")
    assert len(changes) == 1
    c = changes[0]
    assert c.type == "modified"
    assert c.item["price"] == 15
    assert c.diff == {"price": {"old": 10, "new": 15}}


def test_removal_detected(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a"}, {"id": "b"}], key="id")
    changes = w.check(fetch=lambda: [{"id": "a"}], key="id")
    assert len(changes) == 1
    assert changes[0].type == "removed"
    assert changes[0].item["id"] == "b"


def test_watch_filters_fields(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a", "price": 10, "stock": 5}], key="id")
    changes = w.check(
        fetch=lambda: [{"id": "a", "price": 10, "stock": 0}],
        key="id",
        watch=["price"],
    )
    assert changes == []


def test_watch_multiple_fields(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a", "x": 1, "y": 2, "z": 3}], key="id")
    changes = w.check(
        fetch=lambda: [{"id": "a", "x": 10, "y": 20, "z": 3}],
        key="id",
        watch=["x", "y"],
    )
    assert len(changes) == 1
    assert changes[0].type == "modified"
    assert "x" in changes[0].diff
    assert "y" in changes[0].diff
    assert "z" not in changes[0].diff


def test_context_manager_sync(db_path: Path) -> None:
    with Watcher(db_path) as w:
        changes = w.check(fetch=lambda: [{"id": "a"}], key="id")
        assert len(changes) == 1


def test_mixed_operations(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a", "v": 1}, {"id": "b", "v": 2}], key="id")
    changes = w.check(
        fetch=lambda: [{"id": "b", "v": 2}, {"id": "c", "v": 3}],
        key="id",
    )
    by_type = {c.type: c.item["id"] for c in changes}
    assert by_type["added"] == "c"
    assert by_type["removed"] == "a"
    assert len([c for c in changes if c.type == "modified"]) == 0


def test_complex_key(db_path: Path) -> None:
    w = Watcher(db_path)
    items = [{"symbol": "AAPL", "price": 150}]
    changes = w.check(fetch=lambda: items, key="symbol")
    assert changes[0].type == "added"
    assert changes[0].item["symbol"] == "AAPL"


def test_empty_fetcher(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a"}], key="id")
    changes = w.check(fetch=lambda: [], key="id")
    assert len(changes) == 1
    assert changes[0].type == "removed"


def test_custom_serialization(db_path: Path) -> None:
    counter = {"calls": 0}

    def custom_dumps(obj):
        counter["calls"] += 1
        return json.dumps(obj)

    w = Watcher(db_path, serialize=custom_dumps, deserialize=json.loads)
    w.check(fetch=lambda: [{"id": "a", "x": 1}], key="id")
    assert counter["calls"] >= 1


def test_context_manager_async(db_path: Path) -> None:
    async def async_fetch():
        return [{"id": "a", "price": 10}]

    async def run():
        async with Watcher(db_path) as w:
            changes = await w.acheck(fetch=async_fetch, key="id")
            assert len(changes) == 1
            assert changes[0].type == "added"

    asyncio.run(run())


def test_async_modification(db_path: Path) -> None:
    async def run():
        async with Watcher(db_path) as w:
            async def fetch1():
                return [{"id": "a", "price": 10}]
            await w.acheck(fetch=fetch1, key="id")

            async def fetch2():
                return [{"id": "a", "price": 20}]
            changes = await w.acheck(fetch=fetch2, key="id")
            assert len(changes) == 1
            assert changes[0].type == "modified"
            assert changes[0].diff["price"]["old"] == 10

    asyncio.run(run())


def test_many_items(db_path: Path) -> None:
    w = Watcher(db_path)
    batch1 = [{"id": str(i), "v": i} for i in range(100)]
    changes = w.check(fetch=lambda: batch1, key="id")
    assert len(changes) == 100
    assert all(c.type == "added" for c in changes)
    batch2 = [{"id": str(i), "v": i + 1000} for i in range(100)]
    changes = w.check(fetch=lambda: batch2, key="id")
    assert len(changes) == 100
    assert all(c.type == "modified" for c in changes)


def test_duplicate_key_raises(db_path: Path) -> None:
    w = Watcher(db_path)
    with pytest.raises(ValueError, match="Duplicate key"):
        w.check(
            fetch=lambda: [{"id": "a", "v": 1}, {"id": "a", "v": 2}],
            key="id",
        )


def test_state_persists_across_instances(db_path: Path) -> None:
    Watcher(db_path).check(fetch=lambda: [{"id": "a", "v": 1}], key="id")
    w2 = Watcher(db_path)
    changes = w2.check(fetch=lambda: [{"id": "a", "v": 2}], key="id")
    assert len(changes) == 1
    assert changes[0].type == "modified"


def test_integer_key(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": 1, "v": 10}, {"id": 2, "v": 20}], key="id")
    changes = w.check(fetch=lambda: [{"id": 1, "v": 10}, {"id": 2, "v": 99}], key="id", watch=["v"])
    assert len(changes) == 1
    assert changes[0].type == "modified"
    assert changes[0].diff == {"v": {"old": 20, "new": 99}}


def test_missing_key_field_raises(db_path: Path) -> None:
    w = Watcher(db_path)
    with pytest.raises(KeyError, match="missing key field"):
        w.check(fetch=lambda: [{"name": "a"}], key="id")


def test_non_dict_item_raises(db_path: Path) -> None:
    w = Watcher(db_path)
    with pytest.raises(TypeError, match=r"list\[dict\]"):
        w.check(fetch=lambda: ["not", "dicts"], key="id")


def test_removed_item_shows_last_known_state(db_path: Path) -> None:
    w = Watcher(db_path)
    w.check(fetch=lambda: [{"id": "a", "name": "widget", "price": 10}], key="id")
    changes = w.check(fetch=lambda: [], key="id")
    assert changes[0].item == {"id": "a", "name": "widget", "price": 10}
