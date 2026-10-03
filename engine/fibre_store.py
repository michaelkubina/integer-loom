"""Persistence for fibre sets, and the on-disk catalog behind both tools.

A fibre set is stored as its *fibre text plus its mode*, never as its member
list. Its membership is derived from those two against whichever carrier is
loaded, so a stored integer list would be wrong the moment the dataset changed;
the text is what defines the set and everything else is derived. That is what
lets a set survive a dataset switch instead of going stale.

The mode has to be stored as well as the text. {2^2, 3^2} and {2, 3} name the
same power ray, because a ray asks for a direction and the scale does not
matter -- but as extensions they are different sets, because there every
exponent is a constraint: {2^2, 3^2} means v_2 = v_3 = 2 and {2, 3} means
v_2 = v_3 = 1. Persisting the text alone would silently change which of those
you get.

Folder layout, mirroring series/:

    engine/fibres/manifest.json   index: name, file, colour, visible
    engine/fibres/<name>.json     one set: the fibre text, the mode, nothing else

Also the shared directory-scan helper the series catalog needs. A folder the
user drops files into has to be discoverable without a manifest entry, and the
manifest has to be the union of what it says and what is actually on disk --
neither alone is the truth.
"""

from __future__ import annotations

import json
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent
FIBRES_DIR = ENGINE_DIR / "fibres"
MANIFEST = "manifest.json"


def safe_filename(name):
    """A filesystem-safe stem for a user-supplied name.

    The name survives in the manifest, so this only has to be unambiguous and
    collision-free in practice, not reversible.
    """
    keep = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(name))
    return keep or "unnamed"


def display_name(name):
    """The project's filename convention: spaces become dashes.

    One implementation, because the dataset folder and the series folder both
    use it and a set that shows as "carmichael numbers" in one list and
    "carmichael-numbers" in another is the kind of small inconsistency that
    makes a name hard to type again.

    Deliberately only that. A more aggressive sanitiser would mangle a name the
    user chose on purpose, and this is the name they will see and retype.
    """
    cleaned = "".join(c if (c.isalnum() or c in "._-") else "-" for c in str(name))
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-") or "dataset"


def scan_folder(directory, suffix):
    """Every file in `directory` ending in `suffix`, as {stem: path}.

    Includes files the manifest has never heard of, which is the whole point:
    a folder the user drops files into must not require a manifest entry to be
    seen. Unreadable entries are skipped rather than raising, because a
    catalog is a listing and one bad file must not hide the good ones.
    """
    out = {}
    d = Path(directory)
    if not d.is_dir():
        return out
    for path in sorted(d.glob("*" + suffix)):
        if not path.is_file() or path.name == MANIFEST:
            continue
        out[path.stem] = path
    return out


def read_manifest(directory):
    """The manifest's entries, or raises. A missing folder is an empty store.

    Reports rather than swallows: a corrupt store that reads as an empty one
    looks exactly like "you have no saved sets", which is how work goes missing
    without anything saying so.
    """
    mf = Path(directory) / MANIFEST
    if not mf.exists():
        return []
    try:
        entries = json.loads(mf.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError("manifest %s is unreadable: %s" % (mf, exc))
    if not isinstance(entries, list):
        raise RuntimeError("manifest %s is not a list" % mf)
    return entries


# ------------------------------------------------------------- fibres ----

def save_fibres(engine):
    """Write engine.fibres to engine/fibres/. Returns the number saved.

    Only the fibre text, the colour and the visibility. A ray's members are
    recomputed on load against whatever carrier is open, so a ray saved on the
    1M set and reopened on the 100k set reports the smaller membership instead
    of selecting numbers that are not there.
    """
    FIBRES_DIR.mkdir(parents=True, exist_ok=True)
    entries = []
    for name, rec in engine.fibres.items():
        fname = safe_filename(name) + ".json"
        (FIBRES_DIR / fname).write_text(json.dumps({
            "name": name,
            "text": rec["text"],
            "mode": rec["mode"],
        }, indent=2), encoding="utf-8")
        colour = engine.fibre_colors.get(name)
        entries.append({
            "name": name,
            "file": fname,
            "color": list(map(float, colour)) if colour is not None else None,
            "visible": bool(engine.fibre_visible.get(name, True)),
        })
    (FIBRES_DIR / MANIFEST).write_text(json.dumps(entries, indent=2),
                                     encoding="utf-8")
    return len(entries)


def load_fibres(engine):
    """Restore saved rays onto `engine`. Returns (restored, failed).

    A ray whose fibre text no longer parses -- hand-edited, or written by an
    older version -- is reported and skipped rather than taking the whole load
    down with it. One bad ray must not cost you the other nine.
    """
    FIBRES_DIR.mkdir(parents=True, exist_ok=True)
    try:
        entries = read_manifest(FIBRES_DIR)
    except RuntimeError:
        raise
    restored, failed = 0, []
    for e in entries:
        fname = e.get("file") or (safe_filename(e.get("name")) + ".json")
        path = FIBRES_DIR / fname
        if not path.exists():
            failed.append("%s: %s listed but missing" % (e.get("name"), fname))
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            text = payload.get("text")
        except Exception as exc:
            failed.append("%s: %s unreadable (%s)" % (e.get("name"), fname, exc))
            continue
        try:
            engine.set_fibre(e.get("name") or payload.get("name"), text,
                            mode=payload.get("mode", "ray"), color=e.get("color"))
        except ValueError as exc:
            failed.append("%s: %s" % (e.get("name"), exc))
            continue
        if "visible" in e:
            engine.fibre_visible[e["name"]] = bool(e["visible"])
        restored += 1
    if failed:
        print("fibre_store: %d of %d fibre sets could not be restored:"
              % (len(failed), len(entries)))
        for line in failed:
            print("  %s" % line)
    return restored, failed
