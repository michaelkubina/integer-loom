"""Persistence for dataset series (named integer sets + colors).

Each series is stored as a plain integer-per-line .txt file under
engine/series/, indexed by manifest.json. load() metricizes any out-of-range
values again through FilterEngine.add_dataset (cached base values are reused).
"""

from __future__ import annotations

import json
from pathlib import Path

SERIES_DIR = Path(__file__).resolve().parent / "series"
MANIFEST = "manifest.json"
# The manifest path is resolved from SERIES_DIR at use, not at import, so a test
# (or a future "open a different store" control) can point the store elsewhere
# by setting SERIES_DIR alone.
MANIFEST_PATH = SERIES_DIR / MANIFEST


def _display(name):
    """The dash-convention display name: spaces become dashes.

    One implementation, because the dataset folder and the series folder both
    use it and a set that shows as "carmichael numbers" in one list and
    "carmichael-numbers" in another is the kind of small inconsistency that
    makes a name hard to type again.
    """
    cleaned = "".join(c if (c.isalnum() or c in "._-") else "-" for c in str(name))
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-") or "dataset"


def _safe_filename(name):
    keep = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(name))
    return keep or "series"


def save(engine):
    """Write engine.series (with colors/visibility) to disk. Returns count.

    The manifest is rewritten wholesale with only the live series, so it is the
    only thing load() follows.

    It used to also delete every .txt the new manifest did not name, on the
    reasoning that an unnamed file is unreachable. That is true of files this
    function wrote and false of every other file in the folder: the folder is
    somewhere a user drops a set of integers to try it, and the next save
    deleted it. A save silently destroying a file the user put there is not a
    defensible default, so ownership is now explicit -- the manifest records
    which files it wrote, and only those are ever removed. A side-placed file is
    read by the catalog, loadable, and left alone.
    """
    SERIES_DIR.mkdir(parents=True, exist_ok=True)
    previous = {}
    if MANIFEST_PATH.exists():
        try:
            for e in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
                if isinstance(e, dict) and e.get("file"):
                    previous[e["file"]] = e
        except Exception:
            # A manifest we cannot parse tells us nothing about ownership, so
            # the safe reading is that we own nothing and delete nothing.
            previous = {}
    entries = []
    for name, arr in engine.series.items():
        fname = _safe_filename(name) + ".txt"
        (SERIES_DIR / fname).write_text(
            "\n".join(str(int(v)) for v in arr) + "\n", encoding="utf-8"
        )
        color = engine.series_colors.get(name)
        entries.append({
            "name": name,
            "file": fname,
            "color": list(map(float, color)) if color is not None else None,
            "visible": bool(engine.series_visible.get(name, True)),
            "owned": True,
        })
    MANIFEST_PATH.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    keep = {e["file"] for e in entries}
    removed = 0
    for fname in previous:
        if fname in keep:
            continue
        path = SERIES_DIR / fname
        # only ever a file this store wrote
        if path.exists():
            path.unlink()
            removed += 1
    return len(entries)


def catalog():
    """Every set discoverable in the folder, manifest and loose files together.

    Returns a list of dicts, one per candidate, in a stable order:

        {name, file, path, in_manifest, loaded_ok, missing_file, count}

    `in_manifest` is whether the store claims it, `missing_file` is a manifest
    entry whose file is gone, and the rest is metadata for the row. A file the
    user dropped in with no manifest entry appears here like any other, which is
    the point: the folder is the catalog, not the manifest.
    """
    claimed = {}
    if MANIFEST_PATH.exists():
        try:
            for e in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
                if isinstance(e, dict) and e.get("name"):
                    claimed[e.get("file") or (_safe_filename(e["name"]) + ".txt")] = e
        except Exception:
            claimed = {}
    on_disk = {}
    if SERIES_DIR.is_dir():
        for path in sorted(SERIES_DIR.glob("*.txt")):
            on_disk[path.name] = path
    names = []
    for fname, e in claimed.items():
        names.append((_display(e.get("name") or Path(fname).stem),
                      fname, e, True))
    for fname, path in on_disk.items():
        if fname in claimed:
            continue
        names.append((_display(path.stem), fname, None, False))
    rows = []
    for name, fname, entry, in_manifest in names:
        path = on_disk.get(fname)
        row = {
            "name": name,
            "file": fname,
            "path": path,
            "in_manifest": in_manifest,
            "missing_file": in_manifest and path is None,
            "count": _count_integers(path) if path is not None else 0,
            "color": (entry or {}).get("color"),
        }
        rows.append(row)
    # sorted by file, not by name: two files can share a display name (a b.txt
    # and a-b.txt both read "a-b") and the rows are keyed by filename, so
    # sorting by the file keeps the list stable and unambiguous.
    rows.sort(key=lambda r: r["file"].lower())
    return rows


def _count_integers(path):
    """How many usable integers a .txt holds, without loading it into the engine."""
    n = 0
    try:
        for tok in path.read_text(encoding="utf-8").split():
            t = tok.strip()
            if t.lstrip("-").isdigit() and int(t) >= 2:
                n += 1
    except Exception:
        return 0
    return n


def read_integers(path):
    """The usable integers in a .txt file, sorted and de-duplicated."""
    out = set()
    for tok in Path(path).read_text(encoding="utf-8").split():
        t = tok.strip()
        if t.lstrip("-").isdigit() and int(t) >= 2:
            out.add(int(t))
    return sorted(out)



def load(engine):
    """Load saved series into the engine. Returns count of series restored.

    Reports rather than swallows. It used to `return 0` on a malformed manifest
    and `continue` on a per-series failure, both silently, so a corrupt store
    looked exactly like an empty one -- which is how 24 saved series became
    unreachable with nothing to say so. A missing store is still a normal "no
    saved series"; a broken one raises.
    """
    mf = SERIES_DIR / MANIFEST
    if not mf.exists():
        return 0
    try:
        entries = json.loads(mf.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError("series manifest %s is unreadable: %s" % (mf, exc))
    if not isinstance(entries, list):
        raise RuntimeError("series manifest %s is not a list" % mf)
    count = 0
    failed = []
    for e in entries:
        f = SERIES_DIR / _safe_filename(e.get("file"))
        if not f.exists():
            failed.append("%s: file %s listed but missing" % (e.get("name"), f.name))
            continue
        vals = []
        for t in f.read_text(encoding="utf-8").split():
            ts = t.strip()
            if ts.lstrip("-").isdigit() and int(ts) >= 2:
                vals.append(int(ts))
        if not vals:
            failed.append("%s: no usable integers in %s" % (e.get("name"), f.name))
            continue
        try:
            engine.add_dataset(e["name"], vals, color=e.get("color"))
        except Exception as exc:
            failed.append("%s: %s" % (e.get("name"), exc))
            continue
        if "visible" in e:
            engine.series_visible[e["name"]] = bool(e["visible"])
        count += 1
    if failed:
        print("series_store: %d of %d series could not be restored:"
              % (len(failed), len(entries)))
        for line in failed:
            print("  %s" % line)
    return count