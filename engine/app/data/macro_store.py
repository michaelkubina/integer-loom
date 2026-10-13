"""The macro store: engine/data/macros/macros.json.

One file, two kinds of named filter, and the kind is the whole of the
immutability rule:

- `default` — shipped by the engine. Its name and body are fixed. To disagree
  with one, store `my_prime()`. Redefining `prime` is refused rather than
  allowed, because a redefinition is indistinguishable from the original
  afterwards: the name still answers to `remove_macro`'s refusal, so the
  engine would be claiming it is protected while it is not.
- `custom` — made here. Renamed, redefined and deleted freely.

`save()` writes the engine's own registry: the defaults exactly as `load()`
read them, the customs as this session defined them. So a default cannot be
altered by using the application -- `define_macro` and `remove_macro` both
refuse on the name -- and saving is never the thing that changes one. The
file is the source for both kinds: a hand edit before startup is what the app
runs with, and one made during a session is overwritten by the registry the
app already holds.

A missing file is a normal empty store, not an error. A malformed one is
reported rather than swallowed, because a store that cannot be read must not be
indistinguishable from a store with nothing in it -- the same rule
series_store.load follows.
"""

from __future__ import annotations

import ast
import json
import keyword
from pathlib import Path

MACROS_DIR = Path(__file__).resolve().parents[2] / "data" / "macros"
MACROS_PATH = MACROS_DIR / "macros.json"

DEFAULT = "default"
CUSTOM = "custom"


def load(path=None):
    """(macros, kind, errors) read from the store.

    `macros` is {name: body}, `kind` is {name: "default"|"custom"}. Entries are
    validated and the bad ones are dropped with the reason, so one broken entry
    costs that entry and not the store.

    Returns ({}, {}, []) for a missing file. Raises ValueError for a file that
    cannot be parsed at all, because there is no partial answer to give and a
    silently empty registry would leave the search bar with no macros and no
    reason why.
    """
    p = Path(path or MACROS_PATH)
    if not p.exists():
        return {}, {}, []
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError("%s is unreadable: %s" % (p.name, exc))
    entries = doc.get("macros") if isinstance(doc, dict) else None
    if not isinstance(entries, list):
        raise ValueError("%s has no 'macros' list" % p.name)

    macros, kind, errors = {}, {}, []
    for raw in entries:
        if not isinstance(raw, dict):
            errors.append("an entry is not an object: %r" % (raw,))
            continue
        name = raw.get("name")
        body = raw.get("body")
        if not isinstance(name, str) or not isinstance(body, str):
            errors.append("an entry has no name or no body: %r" % (raw,))
            continue
        if not name.isidentifier() or keyword.iskeyword(name):
            errors.append("%r is not a usable name" % name)
            continue
        if name in macros:
            errors.append("%r is defined twice; the first is kept" % name)
            continue
        # The half of define_macro's contract this layer can check without an
        # engine: a body has to be an expression. Reserved names and chaining
        # need the rule namespace, so they stay the engine's to refuse.
        try:
            ast.parse(body.strip(), mode="eval")
        except SyntaxError:
            errors.append("%r has a body that is not an expression: %r"
                          % (name, body))
            continue
        # An unknown kind is read as custom, the more permissive of the two.
        # Reading it as default would make an unrecognised file silently
        # un-deletable, which is the worse way to be wrong.
        macros[name] = body
        kind[name] = raw.get("kind") if raw.get("kind") in (DEFAULT, CUSTOM) else CUSTOM
    return macros, kind, errors


def save(macros, kind, path=None):
    """Write the store from the engine's registry: body and kind per name.

    One pass for both kinds, because for a default the registry *is* what
    load() read: the app refuses to define or remove one, so saving cannot be
    the thing that changes a default -- only the file, its source, can.
    """
    p = Path(path or MACROS_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    entries = [
        {"name": name, "body": body, "kind": kind.get(name, CUSTOM)}
        for name, body in sorted(macros.items())
    ]
    p.write_text(json.dumps({"macros": entries}, indent=2) + "\n",
                 encoding="utf-8")
    return p
