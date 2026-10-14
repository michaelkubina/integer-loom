"""Getting a selection out of the engine, and finding it again afterwards.

Two things that were missing and that together make the engine a viewer rather
than an instrument:

* **export.** There was no way to get points out at all -- `to_csv` appeared only
  in the dataset generator. You could select thousands of rows and read them one
  hover at a time. `export_focus` writes the current selection as a CSV.

  The filter expression and the carrier are written into the file as leading
  comment lines, because a CSV of "which points these were" is not a result -- it
  is a list of integers, and the next reader cannot tell what question produced
  them. The provenance is the part worth keeping, and it costs three lines.

  The coordinates the reader was looking at are *prepended*, so a scatter of the
  export reproduces the view that produced it without knowing which preset was
  live, and so a carrier column cannot collide with an axis name.

  Written with the csv module rather than by joining with commas: a field that
  ever contains one would silently shift every column after it, and a file that
  is wrong in a way that still parses is the worst kind.

* **the rule.** A series survives a restart; the query that ties it together
  did not. The query is the most valuable thing in a session, so it is written
  to `engine/data/session.json` with the preset, the colour count, the display mode
  and the carrier it was written against, and restored on the next launch.

This store is deliberately *not* in `engine/data/series/`: that
  belongs to the definitions it describes, and a session is a different thing that
  merely references them by name. A session that references a deleted series
  still opens, and simply says the rule is invalid.

Reading and writing the document is all that happens here; driving the widgets
from it is `app/ui/session_manager.py`, which owns that.
"""

import csv
import json
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parents[2]
SESSION_PATH = ENGINE_DIR / "data" / "session.json"


def export_focus(engine, path):
    """Write the current selection to `path` as CSV. Returns rows written.

    The comment block is `#`-prefixed, which both pandas and numpy skip by
    default, so the file is still a readable table for a machine and a readable
    file for a person.
    """
    import numpy as np

    sel = engine.focus_mask()
    if sel is None:
        raise ValueError("the current rule does not parse, so there is no "
                         "selection to export")
    sel = np.asarray(sel)
    rows = np.flatnonzero(sel)
    path = Path(path)

    # The on-screen coordinates first, de-duplicated against the carrier's own
    # columns: a preset axis is usually a carrier column too, and a duplicated
    # header is a silent foot-gun for whoever reads the file next.
    cols, seen = [], set()
    for key, label in zip(engine.preset_columns(), engine.preset_labels()):
        if key in seen:
            continue
        seen.add(key)
        cols.append((label, np.asarray(engine.axis_column(key))))
    d = engine.data
    for key, val in d.items():
        if key in seen:
            continue
        cols.append((key, val))

    header = [str(name) for name, _v in cols]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        for line in ("# engine focus export",
                     "# filter: %s" % (engine.focus_expression() or ""),
                     "# carrier: %d rows, n in [%d, %d]"
                     % (len(engine.n), int(d["n"].min()), int(d["n"].max())),
                     "# selected: %d of %d rows" % (len(rows), len(sel))):
            fh.write(line + "\n")
        w = csv.writer(fh)
        w.writerow(header)
        for i in rows:
            w.writerow([v[i] for _n, v in cols])
    return len(rows)


def save_session(engine, extra=None):
    """Record the query and the view state. Returns the dict written."""
    path = SESSION_PATH
    doc = {
        "rule_text": engine.rule_text,
        "preset_idx": int(engine.preset_idx),
        "color_count": engine.color_count_key(),
        "highlight": bool(engine.highlight_mode),
    }
    if extra:
        doc.update(extra)
        doc["carrier"] = str(extra.get("carrier", "") or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return doc


def load_session():
    """The saved session, or None. Never raises: a corrupt file is a missing one.

    A session is a convenience, not a dependency. If it is unreadable the window
    must still open -- the alternative is a startup that crashes over a file
    nobody was looking at.
    """
    path = SESSION_PATH
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return doc if isinstance(doc, dict) else None
