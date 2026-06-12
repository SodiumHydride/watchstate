# watchstate

Poll a data source. Detect what changed. Persist state in SQLite. Zero dependencies.

## What is this?

watchstate is a Python library that answers one question: **"what changed since I last checked?"**

You give it a function that fetches data (a list of dicts), and it tells you which items were added, removed, or modified. It remembers the previous state in a SQLite file, so it works across process restarts.

This is the missing glue between "I have an API" and "I need to know when things change." Every Python developer has written this pattern manually — watchstate does it in one function call.

## Install

```bash
pip install watchstate
```

## Quick Start

```python
from watchstate import Watcher

w = Watcher("prices.db")

# First check: everything is "added"
changes = w.check(
    fetch=lambda: [{"id": "AAPL", "price": 150}, {"id": "GOOG", "price": 2800}],
    key="id",
)
# -> [Change(type="added", ...), Change(type="added", ...)]

# Second check: only diffs reported
changes = w.check(
    fetch=lambda: [{"id": "AAPL", "price": 155}, {"id": "GOOG", "price": 2800}],
    key="id",
    watch=["price"],
)
# -> [Change(type="modified", item={"id":"AAPL","price":155}, diff={"price":{"old":150,"new":155}})]
```

## Who needs this?

- **Price/stock monitors** — fetch product data, detect price drops
- **RSS/API polling** — fetch feeds, detect new entries
- **Config drift detection** — fetch config, detect unauthorized changes
- **Inventory tracking** — fetch stock levels, detect low inventory
- **Any "check this thing regularly and tell me what's different" loop**

## API

### `Watcher(db_path, serialize=json.dumps, deserialize=json.loads)`

Creates a watcher backed by a SQLite file. The file is created automatically.

```python
w = Watcher("state.db")                          # default location
w = Watcher("/tmp/my.db")                        # custom path
w = Watcher("state.db", serialize=my_fn, ...)    # custom serialization
```

Context manager supported (both sync and async):

```python
with Watcher("state.db") as w:
    changes = w.check(...)

async with Watcher("state.db") as w:
    changes = await w.acheck(fetch=async_fn, key="id")
```

### `w.check(fetch, key, watch=None) -> list[Change]`

| Param | Type | Description |
|-------|------|-------------|
| `fetch` | `() -> list[dict]` | Returns current data snapshot |
| `key` | `str` | Field name used as primary key |
| `watch` | `list[str] \| None` | Fields to monitor. `None` = all fields |

Returns a list of `Change` objects. Empty list means nothing changed.

### `await w.acheck(fetch, key, watch=None) -> list[Change]`

Async variant. `fetch` can be a regular or async callable.

### `Change`

```python
@dataclass(frozen=True)
class Change:
    type: str                                    # "added" | "removed" | "modified"
    item: dict[str, Any]                         # current item (for "removed": last known state)
    diff: dict[str, dict[str, Any]]              # {"field": {"old": x, "new": y}}
```

## How it works

1. `fetch()` returns a list of dicts
2. watchstate loads the previous snapshot from SQLite
3. Keys in new but not old -> `added`
4. Keys in old but not new -> `removed`
5. Keys in both where watched fields differ -> `modified`
6. New snapshot replaces old in SQLite

State survives process restarts. No in-memory state. No magic.

## Real-world example

```python
from watchstate import Watcher
import requests

def fetch_prices():
    resp = requests.get("https://api.example.com/products")
    return resp.json()["products"]

w = Watcher("products.db")
changes = w.check(fetch=fetch_prices, key="sku", watch=["price", "in_stock"])

for c in changes:
    if c.type == "modified" and "price" in c.diff:
        old = c.diff["price"]["old"]
        new = c.diff["price"]["new"]
        if new < old * 0.9:
            send_alert(f"{c.item['name']} dropped {(old-new)/old*100:.0f}%!")
```

## What's NOT in scope

| Feature | Why not | What to use instead |
|---------|---------|-------------------|
| Scheduling | Too opinionated | `asyncio.create_task`, `APScheduler`, cron |
| Notifications | Too opinionated | Read `Change` list, call whatever you want |
| Deep/nested diff | Complex, domain-specific | `deepdiff` inside a custom callback |
| Multi-source merge | Different problem | One watcher per source |

## Known limitations

- **All items loaded into memory.** Fine for thousands of items. For millions, consider a streaming approach.
- **Key coercion.** Keys are stored as strings. Integer `1` and string `"1"` are treated as the same key.
- **One writer at a time.** SQLite WAL mode handles concurrent readers, but only one `Watcher` should write to the same DB file at a time.

## Compared to alternatives

| | watchstate | deepdiff + polling2 + shelve | watchdog | reactive.poll (Shiny) |
|---|---|---|---|---|
| Structured data diff | Built-in | DIY wiring | Filesystem only | Built-in |
| State persistence | SQLite | DIY | None | In-memory cache |
| Standalone (no framework) | Yes | Yes | Yes | No (Shiny) |
| Dependencies | 0 | 3+ | 1 | Shiny ecosystem |
| Lines to get started | 3 | 20+ | 10+ | 30+ |

## License

MIT
