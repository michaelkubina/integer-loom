"""Persistence for series (named integer sets + colors).

Each series is stored as a plain integer-per-line .txt file under
engine/data/series/, indexed by manifest.json. save() writes series_raw, the full
member list; load() passes it through FilterEngine.add_series, which clips to
the current carrier and keeps the list, so members outside today's carrier
survive a round trip and reclip when the carrier grows.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.data.dataset_loader import sanitize_name

SERIES_DIR = Path(__file__).resolve().parents[2] / "data" / "series"
MANIFEST = "manifest.json"
# The manifest path is resolved from SERIES_DIR at use, not at import, so a test
# (or a future "open a different store" control) can point the store elsewhere
# by setting SERIES_DIR alone.


def _safe_filename(name):
    keep = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(name))
    return keep or "series"


def save(engine):
    """Write every series to disk: full member list, color and visibility.

    Returns count.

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
    if (SERIES_DIR / MANIFEST).exists():
        try:
            for e in json.loads((SERIES_DIR / MANIFEST).read_text(encoding="utf-8")):
                if isinstance(e, dict) and e.get("file"):
                    previous[e["file"]] = e
        except Exception:
            # A manifest we cannot parse tells us nothing about ownership, so
            # the safe reading is that we own nothing and delete nothing.
            previous = {}
    entries = []
    used = set()
    # series_raw, not engine.series: the clipped view would shed every member
    # outside today's carrier on the first save, and reclip_series would have
    # nothing to restore them from.
    for name in engine.series:
        # Names colliding under _safe_filename (a b / a_b) would share one file
        # and hand both the last writer's members on load. The "~" suffix
        # cannot be shadowed by another name: "~" is not in the keep set.
        base = _safe_filename(name)
        fname = base + ".txt"
        suffix = 2
        while fname in used:
            fname = "%s~%d.txt" % (base, suffix)
            suffix += 1
        used.add(fname)
        (SERIES_DIR / fname).write_text(
            "\n".join(str(int(v)) for v in engine.series_raw[name]) + "\n",
            encoding="utf-8",
        )
        color = engine.series_colors.get(name)
        entries.append({
            "name": name,
            "file": fname,
            "color": list(map(float, color)) if color is not None else None,
            "visible": bool(engine.series_visible.get(name, True)),
        })
    (SERIES_DIR / MANIFEST).write_text(json.dumps(entries, indent=2),
                                       encoding="utf-8")
    keep = {e["file"] for e in entries}
    for fname in previous:
        if fname in keep:
            continue
        path = SERIES_DIR / fname
        # only ever a file this store wrote
        if path.exists():
            path.unlink()
    return len(entries)


def catalog():
    """Every set discoverable in the folder, manifest and loose files together.

    Returns a list of dicts, one per candidate, in a stable order:

        {name, file, path, in_manifest, missing_file, count}

    `name` is what loading will call the set: the stored name for a manifest
    entry (an engine identity, shown unmodified like the series list shows it),
    the dash-convention stem for a loose file. `missing_file` is a manifest
    entry whose file is gone. A file the user dropped in with no manifest entry
    appears here like any other, which is the point: the folder is the catalog,
    not the manifest.
    """
    manifest = SERIES_DIR / MANIFEST
    claimed = {}
    if manifest.exists():
        try:
            for e in json.loads(manifest.read_text(encoding="utf-8")):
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
        names.append((e["name"], fname, True))
    for fname, path in on_disk.items():
        if fname in claimed:
            continue
        names.append((sanitize_name(path.stem), fname, False))
    rows = []
    for name, fname, in_manifest in names:
        path = on_disk.get(fname)
        rows.append({
            "name": name,
            "file": fname,
            "path": path,
            "in_manifest": in_manifest,
            "missing_file": in_manifest and path is None,
            "count": len(read_integers(path)) if path is not None else 0,
        })
    # sorted by file, not by name: two files can share a display name (a b.txt
    # and a-b.txt both read "a-b") and the rows are keyed by filename, so
    # sorting by the file keeps the list stable and unambiguous.
    rows.sort(key=lambda r: r["file"].lower())
    return rows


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
        # The file field is used as given, minus any directory component:
        # save() writes safe names, and re-sanitising here would mangle its
        # collision suffixes or read a different file than the one listed.
        f = SERIES_DIR / Path(str(e.get("file") or "")).name
        if not f.exists():
            failed.append("%s: file %r listed but missing"
                          % (e.get("name"), e.get("file")))
            continue
        try:
            vals = read_integers(f)
            engine.add_series(e["name"], vals, color=e.get("color"))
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
