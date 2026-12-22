"""Compares three versions of one config section, setting by setting: what a tab loaded, what
the file holds now, and what the tab wants to save.

A setting is one top-level key. A list, or a group of settings nested under one name, counts
as a whole. The page compares with the same rules (sameSetting() in app.js).
"""
from __future__ import annotations

import json
from typing import Any

COMBINED = "unconflicted"  # the answer that saves the changes which do not conflict
NOT_SHOWN, SECRET_CHANGED = "(not shown)", "changed (not shown)"


def _comparable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _comparable(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_comparable(v) for v in value]
    if isinstance(value, bool) or (isinstance(value, float) and value.is_integer()):
        return int(value)
    return value


def canonical(value: Any) -> str:
    """Text that is equal for values that count as the same: true is 1, 2.0 is 2, null is a
    missing setting, and the order of names does not matter."""
    return json.dumps(_comparable(value), sort_keys=True)


def same(a: Any, b: Any) -> bool:
    return canonical(a) == canonical(b)


def without_passwords(value: Any, before: Any, key: str = "") -> Any:
    """`value` with every password in it replaced by whether it differs from `before`."""
    if "password" in key.lower():
        return None if value is None else NOT_SHOWN if same(value, before) else SECRET_CHANGED
    if isinstance(value, dict):
        old = before if isinstance(before, dict) else {}
        return {k: without_passwords(v, old.get(k), k) for k, v in value.items()}
    if isinstance(value, list):
        old = before if isinstance(before, list) else []
        return [without_passwords(v, old[i] if i < len(old) else None) for i, v in enumerate(value)]
    return value


def compare(base: Any, now: Any, data: dict[str, Any], changed: list[str]) -> list[dict[str, Any]]:
    """The settings a person has to know about before saving `data`, as {"key", "group"}:

    elsewhere   changed in the file only: saving `data` would undo it
    conflict    changed in the file and by the user, to different values
    yours       changed by the user only

    The first two together are exactly what saving `data` would undo. They also carry "now",
    the value in the file without passwords, unless the setting is gone. `changed` comes from
    the page: it knows which differences are the user's and which its form filled in."""
    base = base if isinstance(base, dict) else {}
    now = now if isinstance(now, dict) else {}
    out = []
    for key in dict.fromkeys([*now, *base, *data]):  # in the order of the file
        old, new, mine = base.get(key), now.get(key), data.get(key)
        if same(new, mine):
            continue
        by_user = key in changed and not same(old, mine)
        if same(old, new):
            if by_user:
                out.append({"key": key, "group": "yours"})
            continue
        found = {"key": key, "group": "conflict" if by_user else "elsewhere"}
        if new is not None:
            found["now"] = without_passwords(new, old, key)
        out.append(found)
    return out


def combine(now: Any, data: dict[str, Any], settings: list[dict[str, Any]]) -> dict[str, Any]:
    """The newest settings with the user's changes that do not conflict. `settings` is the
    answer of compare() for the same values."""
    mine = [s["key"] for s in settings if s["group"] == "yours"]
    if not mine:
        raise ValueError("None of your changes can be saved without undoing a newer one")
    out = dict(now) if isinstance(now, dict) else {}
    for key in mine:
        if data.get(key) is None:
            out.pop(key, None)
        else:
            out[key] = data[key]
    return out
