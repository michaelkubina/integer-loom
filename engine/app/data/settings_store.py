"""Persistent settings for the engine.

Minimal, flat JSON: carrier_size (int), computed_fields (list of {name, expr}),
presets (list of {name, axes, labels}). All paths under engine/data/.
"""

from __future__ import annotations

import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "data" / "settings.json"

DEFAULTS = {
    "carrier_size": 100_000,
    "computed_fields": [],
    "presets": [],
}


def _ensure_dir():
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict:
    try:
        if SETTINGS_PATH.exists():
            with SETTINGS_PATH.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                out = DEFAULTS.copy()
                out.update({k: v for k, v in data.items() if k in DEFAULTS})
                # coerce types
                if "carrier_size" in data:
                    try:
                        out["carrier_size"] = int(data["carrier_size"])
                    except Exception:
                        out["carrier_size"] = DEFAULTS["carrier_size"]
                if "computed_fields" not in data or not isinstance(data["computed_fields"], list):
                    out["computed_fields"] = []
                else:
                    out["computed_fields"] = [
                        c for c in data["computed_fields"]
                        if isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("expr"), str)
                    ]
                if "presets" not in data or not isinstance(data["presets"], list):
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
    saved anything must still get a working app. Writing used to do the same,
    which meant a failed write was indistinguishable from a successful one:
    the field appeared in the UI and the status bar said "persisted" while
    nothing had reached the disk. A caller that cannot afford to lose the
    write must be able to see that it did not happen.
    """
    try:
        _ensure_dir()
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
            f.write("\n")
    except Exception as exc:
        raise PersistError("%s: %s" % (SETTINGS_PATH.name, exc)) from exc
