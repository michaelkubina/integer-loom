"""Persistent settings for the engine.

Minimal, flat JSON: total_carrier_size and loaded_carrier_size (ints),
computed_fields (list of {name, expr}), presets (list of {name, axes, labels}).
All paths under engine/data/.
"""

from __future__ import annotations

import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "data" / "settings.json"

DEFAULTS = {
    "total_carrier_size": 100_000,
    "loaded_carrier_size": 100_000,
    "computed_fields": [],
    "presets": [],
}


def _ensure_dir():
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)


def _size(value, fallback):
    try:
        return max(1_000, int(value))
    except Exception:
        return fallback


def load_settings() -> dict:
    """The stored settings, or defaults when there is no readable file."""
    try:
        if SETTINGS_PATH.exists():
            with SETTINGS_PATH.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                out = DEFAULTS.copy()
                # Legacy: one size meant both tiers.
                total = data.get("total_carrier_size", data.get("carrier_size"))
                out["total_carrier_size"] = _size(total, DEFAULTS["total_carrier_size"])
                out["loaded_carrier_size"] = _size(
                    data.get("loaded_carrier_size", out["total_carrier_size"]),
                    out["total_carrier_size"])
                out["loaded_carrier_size"] = min(out["loaded_carrier_size"],
                                                 out["total_carrier_size"])
                if not isinstance(data.get("computed_fields"), list):
                    out["computed_fields"] = []
                else:
                    out["computed_fields"] = [
                        c for c in data["computed_fields"]
                        if isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("expr"), str)
                    ]
                if not isinstance(data.get("presets"), list):
                    out["presets"] = []
                else:
                    out["presets"] = [
                        p for p in data["presets"]
                        if isinstance(p, dict)
                        and isinstance(p.get("name"), str) and p["name"].strip()
                        and isinstance(p.get("axes"), list) and len(p["axes"]) == 3
                        and all(isinstance(a, str) for a in p["axes"])
                        and isinstance(p.get("labels"), list) and len(p["labels"]) == 3
                        and all(isinstance(l, str) for l in p["labels"])
                    ]
                return out
    except Exception:
        pass
    return DEFAULTS.copy()


class PersistError(RuntimeError):
    """A write that did not reach the disk.

    One type for the whole zoo -- PermissionError, IsADirectoryError, a full
    disk -- so a caller can tell "this did not save" apart from "this was
    refused", and report the difference, instead of catching OSError and
    guessing which of the two it got.
    """


def save_settings(settings: dict) -> None:
    """Write settings, or raise PersistError.

    Reading falls back to defaults on a corrupt file, because a user who never
    saved anything must still get a working app. A failed write is not allowed to
    look like a successful one, so a caller that cannot afford to lose the write
    can see that it did not happen.
    """
    try:
        _ensure_dir()
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
            f.write("\n")
    except Exception as exc:
        raise PersistError("%s: %s" % (SETTINGS_PATH.name, exc)) from exc
