from __future__ import annotations

from typing import Any

from watchstate.types import Change


def compute_changes(
    old: dict[str, dict[str, Any]],
    new: dict[str, dict[str, Any]],
    watch: list[str] | None,
) -> list[Change]:
    old_keys = set(old.keys())
    new_keys = set(new.keys())

    changes: list[Change] = []

    for key in new_keys - old_keys:
        changes.append(Change(type="added", item=new[key]))

    for key in old_keys - new_keys:
        changes.append(Change(type="removed", item=old[key]))

    for key in old_keys & new_keys:
        diff: dict[str, dict[str, Any]] = {}
        fields = watch if watch is not None else set(old[key].keys()) | set(new[key].keys())
        for f in fields:
            old_val = old[key].get(f)
            new_val = new[key].get(f)
            if old_val != new_val:
                diff[f] = {"old": old_val, "new": new_val}
        if diff:
            changes.append(Change(type="modified", item=new[key], diff=diff))

    return changes
