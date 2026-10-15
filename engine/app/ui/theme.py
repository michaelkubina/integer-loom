"""Theme management: QSS loading, scene colours, and ramp names.

Qt widget styling lives in ``data/themes/{name}.qss`` and is applied via
``app.setStyleSheet()``.  Canvas scene colours live in
``data/themes/{name}.scene.json`` and are applied to the vispy canvas.

This module loads both from disk so that no design value is hardcoded in
Python.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_RAMP = "turbo"
RAMP_NAMES = (
    "turbo", "viridis", "cividis", "plasma", "magma", "inferno",
    "cool", "ice", "cubehelix",
    "spring", "summer", "autumn", "grays",
)

THEMES_DIR = Path(__file__).resolve().parents[2] / "data" / "themes"
DEFAULT_THEME = "dark"
_META_KEYS = ("label", "description", "author", "version", "created", "website")


def _discover():
    """Theme names that have both halves on disk: a .qss and a .scene.json.

    A theme *is* the pair, so a lone file is not offered: half a theme would
    restyle the chrome and leave the scene (or the reverse) on the previous
    skin. Sorted, so the box's order does not depend on directory order.
    """
    if not THEMES_DIR.is_dir():
        return ()
    return tuple(sorted(
        q.stem for q in THEMES_DIR.glob("*.qss")
        if (THEMES_DIR / (q.stem + ".scene.json")).is_file()))


_THEME_NAMES = None


def _ensure_themes():
    global _THEME_NAMES
    if _THEME_NAMES is None:
        _THEME_NAMES = _discover()
    return _THEME_NAMES

# Chrome metrics the stylesheet cannot express, so they stay in Python.
# UI_BUTTON_H: QSS min-height is a content-box minimum, and Qt adds the button
# border on top, so `min-height: 22px` renders 30px. Only dropping the border
# would make the sheet agree, which is a worse trade than one constant here.
# UI_GAP: the one small margin the layout uses wherever things sit next to each
# other (popover-to-trigger, bar-to-overlay, cell corner). The popover's own
# inner padding is the matching `padding: 5px` in each .qss; the two agree by
# design rather than being the same number in two places.
UI_BUTTON_H = 22
UI_GAP = 5

_ACTIVE_THEME = DEFAULT_THEME
_RAMP_OVERRIDE = None


def ramps():
    return list(RAMP_NAMES)


def active_ramp():
    return _RAMP_OVERRIDE or DEFAULT_RAMP


def set_ramp(name):
    global _RAMP_OVERRIDE
    _RAMP_OVERRIDE = name if name in RAMP_NAMES else None
    return _RAMP_OVERRIDE


def names():
    return list(_ensure_themes())


def reload():
    """Re-scan the theme folder, so a dropped-in file pair appears at once.

    The scan is cached, so this is what makes a new pair visible to every caller
    rather than only to the next lookup. Returns the names now available; if the
    active theme's files were removed it cannot be re-read, so the active theme
    falls back to the default.
    """
    global _THEME_NAMES, _ACTIVE_THEME
    _THEME_NAMES = None
    found = list(_ensure_themes())
    if found and _ACTIVE_THEME not in found:
        _ACTIVE_THEME = (DEFAULT_THEME if DEFAULT_THEME in found else found[0])
    return found


def active_theme():
    return _ACTIVE_THEME


def set_active_theme(name):
    global _ACTIVE_THEME
    if name not in _ensure_themes():
        raise ValueError("unknown theme %r" % name)
    _ACTIVE_THEME = name


def load_qss(name):
    return (THEMES_DIR / ("%s.qss" % name)).read_text(encoding="utf-8")


def scene_doc(name):
    """The whole scene.json, meta block included -- use scene_colors for colours."""
    return json.loads(
        (THEMES_DIR / ("%s.scene.json" % name)).read_text(encoding="utf-8"))


def scene_colors(name):
    """The scene colours, as tuples -- the meta block stripped."""
    doc = scene_doc(name)
    doc.pop("meta", None)
    return {k: tuple(v) if isinstance(v, list) else v for k, v in doc.items()}


def metadata(name):
    """A theme's `meta` block, with the two keys the UI shows filled in.

    `label` is the theme box entry and `description` its tooltip; both fall
    back to the name and an empty string, so a hand-written scene.json needs no
    meta block to be usable. author, version, created and website are passed
    through exactly as written.
    """
    meta = scene_doc(name).get("meta")
    if not isinstance(meta, dict):
        meta = {}
    out = {k: meta[k] for k in _META_KEYS if k in meta}
    out["label"] = str(meta.get("label") or name)
    out["description"] = str(meta.get("description") or "")
    return out


def chrome_colors(name):
    """The few chrome values read back out of the stylesheet by regex.

    Only what a pixel inspector needs and the sheet cannot be asked for at
    runtime, so a rule that moves is a line that no longer answers.
    """
    qss = load_qss(name)
    colors = {}

    m = re.search(r"QWidget\s*\{([^}]*)\}", qss)
    if m:
        block = m.group(1)
        for prop in ("color", "background", "font"):
            pm = re.search(r"%s:\s*([^;]+);" % prop, block)
            if pm:
                colors[prop] = pm.group(1).strip()

    m = re.search(r"QLineEdit,\s*QPlainTextEdit\s*\{([^}]*)\}", qss)
    if m:
        block = m.group(1)
        bm = re.search(r"background:\s*([^;]+);", block)
        if bm:
            colors["field_bg"] = bm.group(1).strip()
        bm = re.search(r"border:\s*1px solid\s*([^;]+);", block)
        if bm:
            colors["input_border"] = bm.group(1).strip()

    m = re.search(r"QPushButton:hover\s*\{([^}]*)\}", qss)
    if m:
        bm = re.search(r"background:\s*([^;]+);", m.group(1))
        if bm:
            colors["hover_bg"] = bm.group(1).strip()

    m = re.search(r"QGroupBox\s*\{([^}]*)\}", qss)
    if m:
        bm = re.search(r"border:\s*1px solid\s*([^;]+);", m.group(1))
        if bm:
            colors["border"] = bm.group(1).strip()

    return colors


def hex_rgb(text):
    """(r, g, b) as 0-255 ints, the form the scene colours are written in.

    The counterpart to parse_color, which normalises to 0-1 floats: this is for
    feeding a theme value straight into an image buffer, where 255 is the top of
    the range rather than 1.0.
    """
    digits = str(text).lstrip("#")
    if len(digits) != 6:
        raise ValueError("not a #rrggbb colour: %r" % (text,))
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))


def qcolor(spec):
    """A 0-1 float colour as a CSS rgb()/rgba() string, for a Qt stylesheet."""
    import numpy as np
    c = np.clip(np.asarray(spec, dtype=float) * 255.0, 0, 255)
    if c.size > 3:
        return "rgba(%d,%d,%d,%d)" % tuple(int(x) for x in c[:4])
    return "rgb(%d,%d,%d)" % tuple(int(x) for x in c[:3])


def active_font():
    """The chrome font the active theme's stylesheet names, e.g. '8pt monospace'."""
    return chrome_colors(active_theme()).get("font", "8pt monospace")


def parse_color(text):
    s = str(text).strip().lower()
    match = re.fullmatch(r"rgba?\(([^)]*)\)", s)
    if match:
        parts = [p.strip() for p in match.group(1).split(",")]
        if len(parts) not in (3, 4):
            raise ValueError("expected 3 or 4 channels, got %r" % text)
        vals = [float(p) / 255.0 for p in parts]
        if len(vals) == 3:
            vals.append(1.0)
    elif s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            h += "ff"
        if len(h) != 8:
            raise ValueError("not a hex colour: %r" % text)
        vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4, 6)]
    else:
        raise ValueError("not a colour: %r" % text)
    if not all(0.0 <= v <= 1.0 for v in vals):
        raise ValueError("channel out of range: %r" % text)
    return tuple(vals)
