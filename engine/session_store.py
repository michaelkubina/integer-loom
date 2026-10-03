"""Getting a selection out of the engine, and finding it again afterwards.

Two things that were missing and that together make the engine a viewer rather
than an instrument:

* **export.** There was no way to get points out at all -- `to_csv` appeared only
  in the dataset generator. You could select thousands of rows and read them one
  hover at a time. `export_focus` writes the current selection as a CSV.

  The filter expression and the carrier are written into the file as leading
  comment lines, because a CSV of "which points these were" is not a result -- it
  is a list of integers, and the next reader cannot tell whether it came from
  `is_semiprime` or from four ticked boxes. The provenance is the part worth
  keeping, and it costs three lines.

  The coordinates the reader was looking at are *prepended*, so a scatter of the
  export reproduces the view that produced it without knowing which preset was
  live, and so a carrier column cannot collide with an axis name.

  Written with the csv module rather than by joining with commas: a field that
  ever contains one would silently shift every column after it, and a file that
  is wrong in a way that still parses is the worst kind.

* **the rule.** A series and a fibre set survive a restart; the query that ties
  them together did not. The query is the most valuable thing in a session, so it
  is written to `engine/session.json` with the preset, the colour count and the
  display mode, and restored on the next launch.

This store is deliberately *not* in `engine/series/` or `engine/fibres/`: those
belong to the definitions they describe, and a session is a different thing that
merely references them by name. A session that references a deleted fibre set
still opens, and simply says the rule is invalid.
"""

import csv
import json
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent
SESSION_PATH = ENGINE_DIR / "session.json"


def export_focus(engine, path, mask=None):
    """Write the current selection to `path` as CSV. Returns rows written.

    The comment block is `#`-prefixed, which both pandas and numpy skip by
    default, so the file is still a readable table for a machine and a readable
    file for a person.
    """
    import numpy as np

    sel = engine.focus_mask() if mask is None else mask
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
        if key == "n_rows" or key in seen:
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


def save_session(engine, extra=None, path=None):
    """Record the query and the view state. Returns the dict written."""
    path = Path(path or SESSION_PATH)
    doc = {
        "rule_text": engine.rule_text,
        "preset_idx": int(engine.preset_idx),
        "color_count": engine.color_count_key(),
        "highlight": bool(engine.highlight_mode),
        "divisibility": [int(engine.mod_m), int(engine.mod_a), int(engine.div_d)],
        "omega_layers": sorted(int(z) for z in engine.omega_layers),
        "omega_sub_layers": sorted(int(w) for w in engine.omega_sub_layers),
    }
    if extra:
        doc.update({k: v for k, v in extra.items() if k != "dataset"})
        doc["dataset"] = str(extra.get("dataset", "") or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return doc


def load_session(path=None):
    """The saved session, or None. Never raises: a corrupt file is a missing one.

    A session is a convenience, not a dependency. If it is unreadable the window
    must still open -- the alternative is a startup that crashes over a file
    nobody was looking at.
    """
    path = Path(path or SESSION_PATH)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return doc if isinstance(doc, dict) else None
