"""Themes and the colour-ramp list.

Every colour the chrome and scene draw lives in a JSON file under
`engine/data/themes/`, never in code. A theme names its chrome (the panels,
fields and text of the UI) and its scene (the canvas background, the grids and
the point colours). This module is the one place that reads them, and
`active()` is the one the rest of the engine asks.

The colour ramp is *not* part of a theme and is not data: the ramps are vispy's
own colormaps, so a ramp is just the colormap's name. `RAMP_NAMES` is the
curated list the bar offers; the choice is a session-level override
(`active_ramp`/`set_ramp`), independent of the theme in use.

A theme is validated as it loads -- structurally, and against the WCAG contrast
floors a UI colour has to clear to be legible -- so a broken or unreadable theme
fails at startup rather than at the point where someone cannot read the text.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TypedDict

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
THEMES_DIR = DATA_DIR / "themes"
DEFAULT_NAME = "dark"

# The ramps the bar offers, in the order it shows them: vispy's perceptual maps
# first, then the classic sequential ones. Vispy resolves each name (its own
# colormaps, and matplotlib's through `MatplotlibColormap`), so the list is the
# only thing that decides what a user may pick.
DEFAULT_RAMP = "turbo"
RAMP_NAMES = (
    "turbo", "viridis", "cividis", "plasma", "magma", "inferno",
    "cool", "ice", "cubehelix",
    "spring", "summer", "autumn", "grays",
)


# ---- TypedDict schemas for theme JSON ----------------------------------------

class ChromeTokens(TypedDict):
    panel_bg: str
    field_bg: str
    hover_bg: str
    border: str
    border_input: str
    border_focus: str
    text: str
    text_strong: str
    text_dim: str
    accent: str
    ok: str
    err: str
    text_disabled: str
    disabled_field_bg: str
    disabled_bg: str
    disabled_border: str
    popover_border: str


class SceneTokens(TypedDict):
    axis_label: list[float]
    grid_label: list[float]
    highlight: list[float]
    marker: list[float]
    marked: list[float]
    backdrop: list[float]
    series_fallback: list[float]
    grid_slab: list[float]
    marked_alpha: float
    backdrop_alpha: float
    view_bg: str


class ThemeDoc(TypedDict):
    label: str
    chrome: ChromeTokens
    scene: SceneTokens

CHROME_TOKENS = (
    "panel_bg", "field_bg", "hover_bg", "border", "border_input", "border_focus",
    "text", "text_strong", "text_dim", "accent", "ok", "err", "text_disabled",
    "disabled_field_bg", "disabled_bg", "disabled_border", "popover_border",
)
# Scene colours are floats in 0..1 because vispy takes them that way, unlike the
# chrome, which is QSS text.
SCENE_VEC3 = (
    "axis_label", "grid_label", "highlight", "marker", "marked", "backdrop",
    "series_fallback",
)
SCENE_VEC4 = ("grid_slab",)
SCENE_SCALAR = ("marked_alpha", "backdrop_alpha")
SCENE_HEX = ("view_bg",)

# Contrast floors, as WCAG 2.1 ratios. Ordinary text and the semantic colours
# sit on the panel; an input's border sits on its field, which is where a user
# has to see that it is an input.
CONTRAST_FLOORS = {
    "text": ("panel_bg", 4.5),
    "text_strong": ("panel_bg", 7.0),
    "text_dim": ("panel_bg", 4.5),
    "accent": ("panel_bg", 3.0),
    "ok": ("panel_bg", 4.5),
    "err": ("panel_bg", 4.5),
    "border_input": ("field_bg", 3.0),
}


def parse_color(text):
    """A QSS colour string as (r, g, b, a) floats in 0..1."""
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


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(color):
    r, g, b = (_lin(c) for c in color[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG 2.1 contrast ratio between two (r, g, b, a) colours."""
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


class Theme:
    def __init__(self, name, doc):
        self.name = name
        self.label = doc.get("label", name)
        chrome = doc["chrome"]
        for token in CHROME_TOKENS:
            setattr(self, token, chrome[token])
        scene = doc["scene"]
        for token in SCENE_VEC3 + SCENE_VEC4 + SCENE_SCALAR + SCENE_HEX:
            setattr(self, token, scene[token])
        self.series_palette = scene["series_palette"]


def _read(path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("cannot read %s: %s" % (path.name, exc))


def _check_chrome(name, chrome):
    for token in CHROME_TOKENS:
        if token not in chrome:
            raise ValueError("theme %s: missing chrome.%s" % (name, token))
        parse_color(chrome[token])


def _check_scene(name, scene):
    for token in SCENE_HEX:
        if token not in scene:
            raise ValueError("theme %s: missing scene.%s" % (name, token))
        parse_color(scene[token])
    for token, want in [(t, 3) for t in SCENE_VEC3] + [(t, 4) for t in SCENE_VEC4]:
        if token not in scene:
            raise ValueError("theme %s: missing scene.%s" % (name, token))
        vec = scene[token]
        if not isinstance(vec, list) or len(vec) != want:
            raise ValueError("theme %s: scene.%s must be %d numbers"
                             % (name, token, want))
        if not all(isinstance(v, (int, float)) and 0.0 <= v <= 1.0 for v in vec):
            raise ValueError("theme %s: scene.%s out of range" % (name, token))
    for token in SCENE_SCALAR:
        if token not in scene:
            raise ValueError("theme %s: missing scene.%s" % (name, token))
        if not isinstance(scene[token], (int, float)):
            raise ValueError("theme %s: scene.%s must be a number" % (name, token))
    palette = scene.get("series_palette")
    if not isinstance(palette, list) or not palette:
        raise ValueError("theme %s: scene.series_palette must be a non-empty list"
                         % name)
    for entry in palette:
        if (not isinstance(entry, list) or len(entry) != 3
                or not all(isinstance(v, (int, float)) and 0.0 <= v <= 1.0
                           for v in entry)):
            raise ValueError("theme %s: series_palette entries must be 3 numbers"
                             % name)


def contrast_failures(theme):
    """Every contrast floor `theme` misses, as `token: ratio < floor`."""
    failures = []
    for token, (base, floor) in CONTRAST_FLOORS.items():
        ratio = contrast(parse_color(getattr(theme, token)),
                         parse_color(getattr(theme, base)))
        if ratio + 1e-9 < floor:
            failures.append("%s: %.2f < %.1f" % (token, ratio, floor))
    return failures


def _load_themes():
    themes = {}
    for path in sorted(THEMES_DIR.glob("*.json")):
        name = path.stem
        doc = _read(path)
        try:
            if "chrome" not in doc or "scene" not in doc:
                raise ValueError("needs both a chrome and a scene group")
            _check_chrome(name, doc["chrome"])
            _check_scene(name, doc["scene"])
            theme = Theme(name, doc)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("theme %s: %s" % (path.name, exc))
        failures = contrast_failures(theme)
        if failures:
            raise ValueError("theme %s fails contrast: %s"
                             % (path.name, "; ".join(failures)))
        themes[name] = theme
    if DEFAULT_NAME not in themes:
        raise ValueError("default theme %r is missing" % DEFAULT_NAME)
    return themes


THEMES = _load_themes()
_ACTIVE = None
# The ramp is a session choice, not a theme's: it outlives a theme switch, so a
# reader who picked a ramp keeps it while changing the skin.
_RAMP_OVERRIDE = None


def names():
    """Theme names, default first, then alphabetical."""
    rest = sorted(n for n in THEMES if n != DEFAULT_NAME)
    return [DEFAULT_NAME] + rest


def ramps():
    """The ramp names the bar offers, in the curated order."""
    return list(RAMP_NAMES)


def get(name):
    if name not in THEMES:
        raise ValueError("unknown theme %r" % name)
    return THEMES[name]


def active():
    global _ACTIVE
    if _ACTIVE is None:
        _ACTIVE = THEMES[DEFAULT_NAME]
    return _ACTIVE


def set_active(name):
    global _ACTIVE
    _ACTIVE = get(name)
    return _ACTIVE


def active_ramp():
    """The ramp in use: the session override, else the default."""
    return _RAMP_OVERRIDE or DEFAULT_RAMP


def set_ramp(name):
    """Set the session ramp to `name`, or clear the override with None/an unknown."""
    global _RAMP_OVERRIDE
    _RAMP_OVERRIDE = name if name in RAMP_NAMES else None
    return _RAMP_OVERRIDE
