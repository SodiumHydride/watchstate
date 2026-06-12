from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Change:
    type: str  # "added" | "removed" | "modified"
    item: dict[str, Any]
    diff: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class Snapshot:
    items: dict[str, dict[str, Any]]
