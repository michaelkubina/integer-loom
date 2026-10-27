"""Filter engine for the Integer Loom.

Holds boolean mask layers over the loaded dataset. The custom expression filters
are evaluated lazily and cached per text input, invalidated by an epoch that any
filter-state change bumps.
"""

from __future__ import annotations

import ast
import numpy as np

from app.data import macro_store

from app.core.rule_text import (
    _fibre_pattern,
    _wraps_a_search,
    _wrapping_name,
    ray_from_fibre,
)
from app.data.dataset_loader import build_fibre_csr


# One list, for both the macro registry and user columns: a macro may not take
# a name here, and a user-defined column may not either. Deriving it beats
# keeping it, so the column half is computed from the engine and only the
# language's own function names are written down here.
RESERVED_RULE_NAMES = frozenset((
    "isin", "in_series", "fibre",
    "len", "abs", "min", "max", "sum", "float", "int",
))


# One naming policy for the five registries. They disagreed before: series
# stripped whitespace and then compared case-sensitively, so "S1" and "s1"
# coexisted and only one of them could ever be picked in a rule without the
# reader noticing why; datasets, macros and computed fields each had their own
# rule again. Casefolded comparison is the shared answer.
#
# Casefold compares a *candidate* against what exists. It never compares two
# existing names against each other, which matters here: the canonical columns
# carry real case pairs (Omega and omega, M1 and M2), and those must stay
# distinct.
def _collision_with(name, taken):
    """The existing name `name` collides with, or None if it is free.

    Surrounding whitespace is not part of a name anywhere else, so it is not
    part of one here either.
    """
    folded = str(name).strip().casefold()
    for other in taken:
        if str(other).strip().casefold() == folded:
            return other
    return None


def _collides(name, taken):
    """True when `name` is already used by something in `taken`."""
    return _collision_with(name, taken) is not None


def _is_same_name(a, b):
    """True when two names are the same object once whitespace is stripped."""
    return str(a).strip() == str(b).strip()

# The eight class filters anyone reached for are default macros, as call syntax
# (engine/data/macros/macros.json); each is checked against the class it stands
# in for on the 100k carrier. The other seven are series files in engine/series:
# they are sparse, so a column of mostly-false booleans is mostly carrier weight,
# and `in_series('carmichael')` is the same filter with 43 members instead of
# 999999. They are deliberately not in the manifest, so they load from the Series
# popover rather than being folded into every carrier.

RULE_NAMESPACE = {
    "__builtins__": {
        "len": len,
        "abs": abs,
        "min": min,
        "max": max,
        "sum": sum,
        "float": float,
        "int": int,
    },
    "isin": np.isin,
    # Vectorized math for value expressions (on-the-fly materialization)
    "sqrt": np.sqrt,
    "cbrt": np.cbrt,
    "log": np.log,
    "ln": np.log,
    "log10": np.log10,
    "log2": np.log2,
    "exp": np.exp,
    "expm1": np.expm1,
    "log1p": np.log1p,
    "sin": np.sin,
    "cos": np.cos,
    "tan": np.tan,
    "arcsin": np.arcsin,
    "arccos": np.arccos,
    "arctan": np.arctan,
    "arctan2": np.arctan2,
    "sinh": np.sinh,
    "cosh": np.cosh,
    "tanh": np.tanh,
    "arcsinh": np.arcsinh,
    "arccosh": np.arccosh,
    "arctanh": np.arctanh,
    "floor": np.floor,
    "ceil": np.ceil,
    "trunc": np.trunc,
    "round": np.round,
    "fabs": np.fabs,
    "hypot": np.hypot,
    "pi": np.pi,
    "e": np.e,
}

# View presets: (axis_keys, (x_label, y_label, z_label), options).
#
# Both modes are logarithmic in x because M1 = ln n, and M1 is a column now:
# the separation view's x IS M1, wearing the label "ln n" so the two views can
# name the same quantity differently (the Moment-Fibre view calls it M1 because
# the identity is what makes it injective; the separation view's triple is not a
# moment triple).
#
# Preset 0 is the Moment-Fibre projection, (M1, K, M2) with M_k(n) =
# sum_i e_i (ln p_i)^k over the exact factorization n = prod p_i^e_i. It is the
# default. Its options mark it intrinsic: its coordinates are the raw moment
# values, with no offset, no rescaling and no jitter, and nothing in the UI may
# re-express them. The view transform is affine with one shared denominator, so
# it cannot separate anything the moments themselves do not. That is also why it
# gets the richer hover: its axes are moments, so the point readout leads with
# the whole exact fibre.
#
# Note that M1 = ln n is injective, so this projection has no interior
# collisions at all: no two distinct integers can share an x. That is forced by
# the identity, not by a property of the dataset. A projection meant to show
# real collisions has to leave M1 off the axes -- K(n) alone does collide,
# heavily, which is what the separation view is for.
#
# Preset 1 is the separation view, (M1, K, Omega): y is raw K, so each
# big-Omega layer is a clean sheet and the K stratification stays readable,
# with the primes on the K = 0 ray. Its x is M1, the same number as mode 0's
# M1, so the two modes are directly comparable in x and differ only in z.
# Toggled live with the number keys 1..2.
PRESETS = [
    # The intrinsic view, so its Y is raw K(n) and nothing may re-express it:
    # K is the statistic itself, with no re-parameterisation applied by any
    # control. That is why the key is just "K".
    (("M1", "K", "M2"), ("M1", "K(n)", "M2"),
     {"name": "Moment-Fibre", "intrinsic": True,
      "color": "omega"}),
    (("M1", "K", "Omega"), ("ln n", "K(n)", "Omega"),
     {"name": "Separation"}),
]

# The "· 0" axis: a flat coordinate, plotted as a constant zero column. It is
# not a field (no identifier can collide with it) and it never reaches the
# colour picker, only the three axis pickers.
NEUTRAL_AXIS_KEY = "\u00b7 0"


# "extension" is what an older store wrote; accepted on load and folded onto
# "anywhere", which is the same question under a name that sits next to its two
# siblings.
FIBRE_MODE_ALIASES = {"extension": "anywhere"}


# Wildcard modes for the one-shot fibre() rule function (contains/starts/ends).
FIBRE_WILDCARD_MODES = {"starts", "ends", "contains"}


class FilterEngine:
    """The engine: carrier columns, five registries, the rule language.

    One object holds the carrier and every user-owned set beside it -- series,
    datasets, computed fields, macros and view presets -- and answers the three
    masks the canvas draws from (focus, highlight, channels).
    """
    def __init__(self, data):
        self.data = data
        self.n = data["n"]
        self.series = {}
        self.series_colors = {}
        self.series_visible = {}
        # The palette for series colours comes from the active theme. Imported
        # lazily: the engine is a core module and must not make the whole UI
        # reachable during an import -- the window drives the engine's __init__,
        # so importing app.ui.theme at module scope would be a cycle.
        from app.ui import theme
        sc = theme.scene_colors(theme.active_theme())
        self.series_palette = list(sc["series_palette"])
        self.series_fallback = np.asarray(sc["series_fallback"], dtype=float)
        self.n_min = int(self.n.min())
        self.n_max = int(self.n.max())
        self.omega_range = int(data["Omega"].max())
        self._expr_cache = {}
        # Bumped by anything the rule *text* cannot express. `in_series('name')`
        # is a call, not a literal: two different series produce the identical
        # string, so a cache keyed on that string served the first series' mask
        # for the second one. Clicking Clear on a series then showed a handful
        # of stale points. Key the cache on the epoch as well, so a state change
        # cannot alias onto an old mask.
        self._rule_epoch = 0
        self.rule_text = ""
        self.highlight_mode = False
        self.preset_idx = 0
        self.color_count = "Omega"
        # Per-axis override, one entry per axis of the active preset. Each is
        # either None (use the preset's key) or a numeric carrier field; an
        # override replaces that axis in coordinates(). Selecting a preset
        # clears all three, so a preset always names its own axes.
        self.axis_overrides = [None, None, None]
        # The effective presets: the built-in PRESETS, plus any stored custom
        # ones (appended later in __init__, once computed fields have loaded).
        self._presets = list(PRESETS)
        # Columns from a dataset, {field: MaskedArray over the carrier},
        # masked where the file said nothing. Separate from self.data on purpose:
        # nothing here may ever overwrite a canonical column, and the refusal at
        # load is what guarantees that. A mask, not NaN, because a missing value
        # must read as absent -- NaN compares False under `>` but True under
        # `!=`, so a negated rule would select every row that has no data.
        self.dataset_columns = {}
        # The sparse truth: {field: (n_values, raw_values)} as the file gave
        # them. The dense masked column is DERIVED from this and the carrier's n,
        # never the other way round, so every carrier change re-derives it by
        # lookup and cannot leave a column at a stale length.
        self.datasets = {}
        # Computed fields: {name: float array over the carrier}, each derived
        # from an expression the user wrote. Unlike a dataset they are not a
        # file, but they are the same kind of thing to the engine -- a numeric
        # column a rule and the axis/colour pickers may use -- so they enter the
        # namespace and the field lists the same way. `computed_exprs` keeps the
        # text so the set can be persisted and re-evaluated against a new
        # carrier.
        self.computed_fields = {}
        self.computed_exprs = {}
        # Saved fields that name a column not yet present (a dataset, or a
        # computed field defined later). They are retried after every dataset
        # registration; see _resolve_computed_fields.
        self._deferred_computed = []
        # Series raw storage: full user-provided integer lists (including out-of-range)
        # so series can be re-clipped when carrier bounds change.
        self.series_raw = {}
        # Named filters live in macros/macros.json, loaded here. The kind is not
        # decoration: a default is immutable, so the registry has to know which
        # is which on every call rather than only at load time.
        # A broken store must not look like an empty one, but it must also not
        # keep the engine from opening: load() raises for an unreadable file,
        # and the reason -- entry-level drops included -- is reported here the
        # way series_store's failures are, printed rather than swallowed.
        try:
            self.macros, self.macro_kind, store_errors = macro_store.load()
        except ValueError as exc:
            self.macros, self.macro_kind, store_errors = {}, {}, [str(exc)]
        if store_errors:
            print("macro store: %s" % "; ".join(store_errors))
        # The loader deserialises the factorization once at load; seed the fibre
        # cache from that instead of re-parsing every string here. Popped out of
        # the data dict so a consumer that iterates engine.data (session export,
        # rule help, the ragged-column check) never sees a CSR tuple. The cache
        # lives for the engine's life: the carrier is never changed in place,
        # a carrier switch builds a new engine.
        self._fibre_cache = data.pop("factorization_csr", None)
        self._load_computed_fields()
        self._load_custom_presets()

    def _load_computed_fields(self):
        """Load the fields persisted in settings, deferring unresolved ones.

        A saved field may name a dataset column (datasets apply after the
        engine is built) or another computed field stored later in the file.
        Deferring rather than dropping is what lets both arrive; the retry runs
        whenever a dataset is registered.
        """
        try:
            from app.data import settings_store
            saved = settings_store.load_settings().get("computed_fields", [])
        except Exception:
            return
        self._deferred_computed = [(str(entry.get("name", "")),
                                    entry.get("expr", ""))
                                   for entry in saved
                                   if isinstance(entry, dict)]
        self._resolve_computed_fields()

    def _resolve_computed_fields(self):
        """Register deferred fields until nothing more resolves.

        Unknown names are a dependency, not an error: they stay deferred until
        a dataset supplies them. A field that fails for any other reason is
        reported once and dropped, so a broken saved expression cannot silently
        retry forever.
        """
        progressed = True
        while progressed:
            progressed = False
            for name, expr in list(self._deferred_computed):
                try:
                    self.register_computed(name, expr, persist=False)
                except ValueError as exc:
                    if self._missing_names(expr):
                        continue
                    print("computed field %r: %s" % (name, exc))
                self._deferred_computed.remove((name, expr))
                progressed = True

    def _missing_names(self, expr):
        """Names in `expr` the namespace cannot resolve yet.

        Syntax errors are not missing names; they are permanent failures and
        the caller reports them.
        """
        try:
            tree = ast.parse((expr or "").strip(), mode="eval")
        except SyntaxError:
            return set()
        known = (RESERVED_RULE_NAMES | set(RULE_NAMESPACE)
                 | set(self.rule_namespace()) | set(self.macros))
        return {node.id for node in ast.walk(tree)
                if isinstance(node, ast.Name) and node.id not in known}

    def _load_custom_presets(self):
        """Append the stored custom presets to the effective preset list.

        No key-resolution here: a preset may point at a dataset column that is
        not present yet (datasets apply after the engine is built), so it is
        left in place and simply not pickable until its columns resolve.
        """
        try:
            from app.data import settings_store
            saved = settings_store.load_settings().get("presets", [])
        except Exception:
            return
        for entry in saved:
            opts = {"name": entry["name"], "custom": True}
            self._presets.append((tuple(entry["axes"]), tuple(entry["labels"]), opts))

    def _persist_computed_fields(self):
        """Write the computed fields out, or let the failure reach the caller.

        Registering is in-memory state and stays intact either way; only the write
        failed, and whoever asked for the field is the one who can report that.
        Deferred fields are written back unchanged, so waiting for a dataset is
        not the same as being deleted.
        """
        from app.data import settings_store
        s = settings_store.load_settings()
        stored = dict(self._deferred_computed)
        stored.update(self.computed_exprs)
        s["computed_fields"] = [{"name": n, "expr": e}
                                for n, e in sorted(stored.items())]
        settings_store.save_settings(s)

    def register_computed(self, name, expr, persist=True):
        """Add a computed field from an expression, and return its values.

        The name may not be one a rule already uses -- a canonical column, a
        dataset field, a macro or a rule function -- by the same convention that
        refuses those names to a dataset. `persist` writes the name/expr pair to
        the settings so the field is re-derived on the next launch.
        """
        name = str(name).strip()
        expr = (expr or "").strip()
        if not name or not name.isidentifier():
            raise ValueError("a field name must be a valid identifier")
        if _collides(name, self.computed_fields):
            raise ValueError("%r is already a computed field" % name)
        if _collides(name, self.reserved_rule_names()) or _collides(name,
                                                                    self.macros):
            raise ValueError(
                "%r is already a name a rule can use. Rename the field; a "
                "computed field never replaces a canonical one." % name)
        vals = self.evaluate_values(expr)
        if vals is None:
            raise ValueError("the expression does not give one value per row")
        self.computed_fields[name] = vals
        self.computed_exprs[name] = expr
        self._bump_rule_epoch()
        if persist:
            self._persist_computed_fields()
        return vals

    def remove_computed(self, name, persist=True):
        """Drop a computed field. Returns False if there was none."""
        name = str(name)
        if name not in self.computed_fields:
            return False
        del self.computed_fields[name]
        self.computed_exprs.pop(name, None)
        self._bump_rule_epoch()
        if persist:
            self._persist_computed_fields()
        return True

    def computed_field_names(self):
        """The computed field names, sorted."""
        return sorted(self.computed_fields)

    def _normalise_series(self, name, values):
        name = str(name).strip()
        if not name:
            raise ValueError("series name required")
        # A fractional value is not silently floored to an integer the user never
        # named.
        ints = []
        for v in values:
            i = int(v)
            if not isinstance(v, (int, np.integer)) and float(v) != i:
                raise ValueError("series values must be integers, not %r" % (v,))
            if i >= 2:
                ints.append(i)
        ints = np.array(sorted(set(ints)), dtype=np.int64)
        if not ints.size:
            raise ValueError("no integers to add")
        return name, ints

    def _register_series(self, name, ints, color=None, visible=True):
        self.series[name] = ints
        self.series_visible[name] = bool(visible)
        if color is not None:
            self.series_colors[name] = np.asarray(color, dtype=float)
        elif name not in self.series_colors:
            used = {tuple(np.asarray(c).round(3).tolist()) for c in self.series_colors.values()}
            self.series_colors[name] = next(
                (np.asarray(c, dtype=float) for c in self.series_palette
                 if tuple(np.asarray(c).round(3).tolist()) not in used),
                self.series_fallback,
            )
        self._bump_rule_epoch()

    def _clipped(self, ints):
        """The members inside the current carrier bounds."""
        return ints[(ints >= self.n_min) & (ints <= self.n_max)]

    def set_series_palette(self, palette, fallback=None):
        """Swap the palette new series colours are drawn from.

        Called when the theme changes: existing series keep their colour, so a
        palette switch never repaints anything already on screen -- only the
        colours of series added afterwards.
        """
        self.series_palette = list(palette)
        if fallback is not None:
            self.series_fallback = np.asarray(fallback, dtype=float)

    def add_series(self, name, values, color=None):
        """Add a series as a selection within the carrier.

        The full integer list is stored in `series_raw` for future re-clipping
        when carrier bounds change. Only integers within the current carrier
        bounds [n_min, n_max] become the active series selection.

        Refuses a name already in use. `carry_series` carries a series across a
        carrier switch, which is a different operation and does not collide.
        """
        name, ints = self._normalise_series(name, values)
        if _collides(name, self.series_raw):
            raise ValueError(
                "%r is already a series. Rename it, or remove the existing "
                "one first." % name)
        # Store FULL list (including out-of-range) for future re-clipping.
        self.series_raw[name] = ints
        clipped = self._clipped(ints)
        self._register_series(name, clipped, color)
        return int(len(clipped)), int(len(ints) - len(clipped))

    def reclip_series(self):
        """Rebuild all series from series_raw against current carrier bounds.

        Called when carrier bounds change (carrier switch or carrier expand).
        """
        for name, full_ints in self.series_raw.items():
            self.series[name] = self._clipped(full_ints)
        self._bump_rule_epoch()

    def carry_series(self, name, values, color=None, visible=True):
        """Register a series across a carrier switch WITHOUT adding rows.

        A series is a selection over rows, not a source of them: series_mask
        intersects with self.n, so a member outside the new carrier matches
        nothing and needs no row.
        """
        name, ints = self._normalise_series(name, values)
        # Store FULL list for re-clipping, then clip to current carrier.
        self.series_raw[name] = ints
        clipped = self._clipped(ints)
        self._register_series(name, clipped, color, visible)
        return int(len(clipped))

    def remove_series(self, name):
        """Drop a series and everything derived from it. True if it was there.

        Every removal here returns True/False and never raises on a name that
        was not present: "not there" is a state, not a caller error. Only a
        removal that would break an invariant raises -- refusing to take a
        built-in macro, or a built-in view.
        """
        if name not in self.series and name not in self.series_raw:
            return False
        self.series.pop(name, None)
        self.series_raw.pop(name, None)
        self.series_colors.pop(name, None)
        self.series_visible.pop(name, None)
        self._bump_rule_epoch()
        return True

    def series_mask(self, name=None):
        """Boolean mask over the carrier naming the series `name` (all False if absent)."""
        if name not in self.series:
            return np.zeros(len(self.n), dtype=bool)
        return np.isin(self.n, self.series[name])

    def set_dataset_columns(self, name, n_values, columns):
        """Register a dataset's columns, keyed by the n they describe.

        `n_values` is the file's own key column and `columns` is {field: values}
        in the same order. The dense per-carrier arrays are derived from these,
        so storing them is cheap and switching carrier cannot desynchronise them.
        Refuses a field name a rule already uses: a canonical column, a macro or
        a rule function. Refusing rather than overwriting is the point -- a user
        dataset never replaces a canonical field. Re-registering the SAME
        dataset name is an update, not a collision, and is checked first: its
        own fields are in the namespace like everyone else's, so the canonical
        check has to come after them or it would claim a dataset field is
        canonical.
        """
        name = str(name).strip()
        n_values = np.asarray(n_values, dtype=np.int64)
        # Same-name is an update and stays allowed; a name differing only by
        # case is a different dataset and would sit beside it unreadably.
        _hit = _collision_with(name, self.datasets)
        if _hit is not None and not _is_same_name(name, _hit):
            raise ValueError(
                "%r differs only in case from the dataset %r. Rename it."
                % (name, _hit))
        others = {f for other, (_n, fs) in self.datasets.items() if other != name
                  for f in fs}
        mine = set(self.datasets.get(name, (None, {}))[1])
        reserved = self.reserved_rule_names()
        for field in columns:
            if field in mine:
                continue
            if field in others:
                # dataset_columns is keyed by field name alone, so two datasets
                # offering the same field would silently share one column, and
                # dropping either would take the other's field with it.
                raise ValueError(
                    "%r is already a field of another dataset. Rename it; "
                    "two datasets cannot both provide %r." % (field, field))
            if field in reserved or field in self.macros:
                raise ValueError(
                    "%r is already a name a rule can use. Rename the field; a "
                    "dataset never replaces a canonical one." % field)
        self.datasets[name] = (n_values,
                                {f: np.asarray(v) for f, v in columns.items()})
        self._realign_dataset_columns()
        self._resolve_computed_fields()
        return len(columns)

    def remove_dataset(self, name):
        """Drop a dataset. Its columns leave the namespace with it."""
        name = str(name).strip()
        if name in self.datasets:
            del self.datasets[name]
            self._realign_dataset_columns()
            return True
        return False

    def dataset_names(self):
        """The dataset names, sorted."""
        return sorted(self.datasets)

    def _realign_dataset_columns(self):
        """Re-derive every dense user column against the current carrier.

        A lookup, never an append: an n the carrier does not carry gets no value
        and is counted, because materialising it through metrics_for would be an
        expensive, unrequested computation for a point nobody is looking at.
        Called after every carrier change, so a column can never be left at the
        previous carrier's length.
        """
        order = np.argsort(self.n)
        carrier = self.n[order]
        cols = {}
        for _name, (n_values, fields) in self.datasets.items():
            # searchsorted maps the FILE's n to the carrier's row. Keyed the
            # other way round every carrier row would match and the user's
            # array would be indexed with a carrier position.
            at = np.clip(np.searchsorted(carrier, n_values),
                         0, len(carrier) - 1)
            present = carrier[at] == n_values
            src = np.full(len(self.n), -1, dtype=np.int64)
            src[order[at[present]]] = np.flatnonzero(present)
            missing = src < 0
            for field, raw in fields.items():
                col = np.ma.masked_array(
                    np.zeros(len(self.n), dtype=raw.dtype), mask=missing)
                col[~missing] = raw[src[~missing]]
                cols[field] = col
        self.dataset_columns = cols
        self._bump_rule_epoch()

    def set_highlight_mode(self, on):
        """Turn Focus/Context mode on or off."""
        self.highlight_mode = bool(on)

    def set_rule_text(self, text):
        """Set the rule text, stripped; empty clears it.

        The mask cache is keyed by the text as well as the epoch, so dropping
        entries when the text changes only forgets strings nothing will ask for
        again. Without this, every distinct rule typed in a session left one
        carrier-sized mask behind.
        """
        text = (text or "").strip()
        if text != self.rule_text:
            self.rule_text = text
            self._expr_cache.clear()

    def split_rule_text(self):
        """(filter_text, highlight_text, error) for the one rule field.

        Two searches, one field. `filter(X)` reduces the available points and
        `highlight(X)` marks points inside that reduced set, so a whole search
        state is one string and can be copied, saved or handed over whole. The
        split is at the TOP LEVEL only, and a bare term is a filter term, so a
        rule that never mentions either wrapper keeps filtering exactly as it
        did.

        `or` cannot cross the two searches -- its left side is a filter and its
        right side is a filter, but nothing says which set the union belongs to,
        and picking one silently would be a wrong answer that looks right. So it
        is refused, with the reason, rather than resolved.

        Text that does not parse is returned whole as filter text. A half-typed
        rule must keep filtering while it is being typed; whether it is valid is
        the evaluator's answer, and it already reports one.
        """
        text = self.rule_text
        if not text:
            return "", None, None

        try:
            node = ast.parse(text, mode="eval").body
        except SyntaxError:
            return text, None, None

        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
            return text, None, (
                "`or` cannot join a filter to a highlight: it would have to say "
                "which set the union belongs to. Use `and`, or write the `or` "
                "inside one wrapper -- filter(A or B).")
        terms = node.values if isinstance(node, ast.BoolOp) else [node]

        filt, hi = [], []
        for t in terms:
            if not (isinstance(t, ast.Call) and isinstance(t.func, ast.Name)
                    and t.func.id in ("filter", "highlight")):
                filt.append(ast.unparse(t))
                continue
            if len(t.args) != 1 or t.keywords:
                return text, None, (
                    "%s() takes exactly one expression, as in %s(n %% 2 == 0)"
                    % (t.func.id, t.func.id))
            inner = t.args[0]
            if _wraps_a_search(inner):
                return text, None, (
                    "%s() cannot contain %s(). One field, one level: write the "
                    "inner condition beside it instead."
                    % (t.func.id, _wrapping_name(inner)))
            (hi if t.func.id == "highlight" else filt).append(ast.unparse(inner))
        return (" and ".join("(%s)" % f for f in filt),
                " and ".join("(%s)" % h for h in hi) or None,
                None)

    def highlight_expression(self):
        """The highlight half of the rule field, or None when there is none.

        None means "no highlight", which is not the same as an empty one: an
        empty highlight has to be written, and an unwritten one is the state the
        field opens in.
        """
        return self.split_rule_text()[1]

    def highlight_mask(self):
        """The highlighted points, already intersected with the filter.

        None when the field asks for no highlight, or for one that does not
        parse. Intersecting here rather than in the renderer is what makes
        "highlight within the reduced set" true by construction: a highlight can
        never reach a point the filter excluded, whatever the caller does with
        the two masks.
        """
        expr = self.highlight_expression()
        if not expr:
            return None
        mask = self.evaluate_rule(expr)
        if mask is None:
            return None
        focus = self.focus_mask()
        if focus is None:
            return None
        return np.asarray(mask, dtype=bool) & np.asarray(focus, dtype=bool)

    def reserved_rule_names(self):
        """Every name a macro or a user column may not take.

        One list, shared by macros and user columns. A shadow is refused
        rather than resolved because the failure is silent: a `K` that means
        something else still answers, and answers plausibly, so nothing reports
        the collision except this check. The language's own functions and
        constants count: a column called `sqrt` would shadow the function in
        the evaluator's locals.
        """
        return (RESERVED_RULE_NAMES | set(RULE_NAMESPACE)
                | set(self.rule_namespace()))

    def macro_is_default(self, name):
        """True when `name` is a built-in macro."""
        return self.macro_kind.get(name) == macro_store.DEFAULT

    def unknown_calls(self, body):
        """Call names in `body` that are not a rule function.

        Returns them sorted, so a rejection can name them: a typo, `primee()`,
        otherwise evaluates to None under the single "invalid rule" status, and
        a chained call, `semiprime() and n > 5`, which is refused because a body
        that chains silently matches nothing. The search wrappers `filter` and
        `highlight` count as unknown here too: a macro body is one condition,
        not a rule with its own search.
        """
        try:
            tree = ast.parse((body or "").strip(), mode="eval")
        except SyntaxError:
            return []
        known = self.reserved_rule_names()
        return sorted({
            node.func.id for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id not in known
        })

    def define_macro(self, name, body):
        """Register a named filter. Raises ValueError with the reason.

        Returns True so a caller can report the rejection as a message rather
        than an exception crossing a Qt slot.

        A default is refused, in both halves. Redefining one is the case that
        matters: the redefinition would keep the name, and `remove_macro` keeps
        refusing on the basis of the name, so the engine would report a macro as
        protected while it is not. To disagree with `prime`, store `my_prime`.
        """
        name = (name or "").strip()
        if not name or not name.isidentifier() or _collides(
                name, self.reserved_rule_names()):
            raise ValueError("%r is not available as a macro name" % (name or ""))
        if self.macro_is_default(name):
            raise ValueError(
                "%r is one of the engine's own and cannot be changed. Store "
                "your own under another name, e.g. my_%s()." % (name, name))
        # Re-using the exact same name is an edit, which is how the macro
        # manager saves a change. A name differing only by case is a different
        # name, so it is refused.
        _hit = _collision_with(name, self.macros)
        if _hit is not None and not _is_same_name(name, _hit):
            raise ValueError(
                "%r differs only in case from the existing macro %r. "
                "Rename it." % (name, _hit))
        try:
            ast.parse((body or "").strip(), mode="eval")
        except SyntaxError:
            raise ValueError("macro %r body is not an expression" % name)
        unknown = self.unknown_calls(body)
        if unknown:
            raise ValueError(
                "macro %r body calls %s, which is not a rule function. A macro "
                "body may not call another macro or a search wrapper."
                % (name, " and ".join(repr(u) for u in unknown)))
        self.macros[name] = body.strip()
        self.macro_kind[name] = macro_store.CUSTOM
        self._bump_rule_epoch()
        return True

    def remove_macro(self, name):
        """Drop a custom macro. A default cannot be removed."""
        if self.macro_is_default(name):
            raise ValueError(
                "%r is one of the engine's own and cannot be removed." % name)
        if name in self.macros:
            del self.macros[name]
            self.macro_kind.pop(name, None)
            self._bump_rule_epoch()
            return True
        return False

    def macro_names(self):
        """The macro names, sorted."""
        return sorted(self.macros)

    def macro_body(self, name):
        """The expression behind a macro, or None if there is no such macro."""
        return self.macros.get(name)

    def save_macros(self, path=None):
        """Write the store. Only the engine can do this; the bar calls it."""
        return macro_store.save(self.macros, self.macro_kind, path)

    def _bump_rule_epoch(self):
        """Invalidate every cached rule: the namespace answers differently now.

        The epoch exists because the expression is a *name* for a computation,
        not the computation. Anything a rule can reach without appearing in its
        text has to bump this, or the cache will hand back a mask that was
        correct for a different fibre, a different series, or a different set of
        class rows.
        """
        self._rule_epoch += 1
        self._expr_cache.clear()

    def focus_expression(self):
        """The entire filter state as one evaluable boolean expression.

        The rule field and the named sets, and nothing else. There is no second
        control that filters, so a rule that asks for nothing asks for no
        narrowing.

        Two kinds of term, and the split is forced rather than stylistic:

        * *Which integers* -- series, the K-fibre -- union together.
          These name sets, and alternative answers to "which integers" are
          alternatives.
        * *Which integers qualify* -- the free-text field -- ANDs with them.
          This is a predicate on n, and a point must satisfy all of them.

        An empty rule with no named set is NO filter, and it returns None to say so.
        None here means "no query", which is not the same as "a query that
        matched nothing" and is not an error; focus_mask() turns it into the
        whole carrier.
        """
        point = []
        for name in self.series:
            if self.series_visible.get(name, True):
                point.append("in_series('%s')"
                             % name.replace("\\", "\\\\").replace("'", "\\'"))

        parts = []
        if point:
            parts.append("(" + " or ".join(point) + ")")

        # Only the FILTER half composes here. The highlight half is a second
        # mask and must not reach this expression: ANDing it in would delete
        # every point it failed to mark, which is the opposite of marking them.
        rule_filter, _hi, _err = self.split_rule_text()
        if rule_filter:
            parts.append("(" + rule_filter + ")")

        if not parts:
            return None
        return " and ".join(parts)

    def focus_mask(self):
        """The one mask every consumer should use.

        No expression means no query, which is the whole carrier. An expression
        that does not evaluate means the free text is bad, and that returns None:
        the window then keeps the last good focus on screen and says "invalid
        rule" rather than blanking the view.
        """
        expr = self.focus_expression()
        if expr is None:
            return np.ones(len(self.n), dtype=bool)
        return self.evaluate_rule(expr)

    def describe_focus_parts(self):
        """(generated_groups, free_text) for the status line.

        Split because the status line has a fixed width: when the whole
        description does not fit it elides the *generated* part and keeps the
        free text and the count, because those are the two things a reader
        needs. Eliding the rule out of the middle would lose it exactly when
        the filter was most composed, which is when it is most worth reading.

        The named sets are the series, listed by name because there are as many
        of them as the user made. It is a description, not a second source of
        truth: focus_expression() remains the thing that is evaluated and saved.
        """
        groups = []
        sets = []
        for name in self.series:
            if self.series_visible.get(name, True):
                sets.append(name)
        if sets:
            groups.append(" ∪ ".join(sets) if len(sets) > 1 else sets[0])

        rule = self.rule_text
        if not groups and not rule:
            return "no filter", ""
        return "  and  ".join(groups), rule

    def focus_channels(self, focus):
        """(ids, descriptors): exactly one accent channel per focused point.

        ids is 0 for "not focused" and 1..len(descriptors) otherwise, so a point
        is drawn once, in one colour, at one size. The priority is deliberate:

        1. a series -- a set the user named and supplied;
        2. neutral -- matched by the rule alone.

        Conditions never earn a channel. Every focused point has satisfied the
        free text by construction, so treating the free text as a channel would
        make typing any rule flatten every colour to one.
        """
        ids = np.zeros(len(self.n), dtype=np.int32)
        unassigned = np.asarray(focus, dtype=bool).copy()
        descs = []

        def claim(mask, key, label):
            nonlocal unassigned
            sel = unassigned & np.asarray(mask, dtype=bool)
            if not sel.any():
                return
            descs.append((key, label))
            ids[sel] = len(descs)
            unassigned &= ~sel

        for name in self.series:
            if self.series_visible.get(name, True):
                claim(np.isin(self.n, self.series[name]),
                      "series:%s" % name, name)
        claim(unassigned, "neutral", "")

        return ids, descs

    def _transform(self, node, expand_macros=True):
        if isinstance(node, ast.BoolOp):
            op = ast.BitAnd() if isinstance(node.op, ast.And) else ast.BitOr()
            values = [self._transform(v, expand_macros) for v in node.values]
            left = values[0]
            for right in values[1:]:
                left = ast.BinOp(left=left, op=op, right=right)
            return left
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return ast.UnaryOp(op=ast.Invert(),
                               operand=self._transform(node.operand, expand_macros))
        if isinstance(node, ast.Expression):
            return ast.Expression(body=self._transform(node.body, expand_macros))
        if isinstance(node, ast.BinOp):
            node.left = self._transform(node.left, expand_macros)
            node.right = self._transform(node.right, expand_macros)
            return node
        if isinstance(node, ast.Compare):
            node.left = self._transform(node.left, expand_macros)
            if len(node.ops) == 1 and isinstance(node.ops[0], (ast.In, ast.NotIn)):
                # EVERY membership test becomes isin, not just the literal
                # tuple/list/set: Python's `in` on an array column answers
                # one positional .any() for the whole rule, so `n in K` selected
                # everything or nothing instead of asking per row.
                comp = self._transform(node.comparators[0], expand_macros)
                call = ast.Call(
                    func=ast.Name(id="isin", ctx=ast.Load()),
                    args=[node.left, comp],
                    keywords=[],
                )
                if isinstance(node.ops[0], ast.NotIn):
                    call = ast.UnaryOp(op=ast.Invert(), operand=call)
                return call
            ops = []
            comps = []
            for op, comp in zip(node.ops, node.comparators):
                ops.append(op)
                comps.append(self._transform(comp, expand_macros))
            node.ops = ops
            node.comparators = comps
            return node
        if isinstance(node, ast.Call):
            # A macro is a call, and the parentheses are what say so. Nothing in
            # the language used the call syntax before this, so `prime` stays a
            # column reference and `prime()` is a macro -- the parser tells them
            # apart, not a convention.
            #
            # The body is expanded in place rather than evaluated to a mask and
            # pasted, so `squarefree() and n % 3 == 0` gets its precedence from
            # the tree it was written in. A body is transformed with
            # expand_macros=False, so a macro inside a macro is left as a call
            # the namespace cannot resolve: nesting is not offered, and this is
            # how "not offered" is enforced rather than merely left out.
            if (expand_macros and isinstance(node.func, ast.Name)
                    and node.func.id in self.macros and not node.args
                    and not node.keywords):
                try:
                    inner = ast.parse(self.macros[node.func.id], mode="eval")
                except SyntaxError:
                    return node
                # `_transform` on an Expression returns an Expression, so taking
                # .body is what substitutes the macro *in place of the call*
                # instead of nesting one Expression inside another.
                return self._transform(inner.body, expand_macros=False)
            node.func = self._transform(node.func, expand_macros)
            node.args = [self._transform(a, expand_macros) for a in node.args]
            node.keywords = [ast.keyword(arg=k.arg, value=self._transform(k.value, expand_macros)) for k in node.keywords]
            return node
        if isinstance(node, ast.Attribute):
            node.value = self._transform(node.value, expand_macros)
            return node
        if isinstance(node, ast.Subscript):
            node.value = self._transform(node.value, expand_macros)
            node.slice = self._transform(node.slice, expand_macros)
            return node
        if isinstance(node, ast.Tuple):
            node.elts = [self._transform(e, expand_macros) for e in node.elts]
            return node
        return node

    def focus_statistics(self, mask=None):
        """Count, and the min/median/max/mean/std of each coordinate, over a selection.

        The question a scatter tool exists to answer, asked of the thing just
        selected: not how many, but where they sit.

        The coordinates are the *current preset's* axes, so the numbers are the
        ones on screen. The colour count is included because it is what a reader
        uses to see structure, and after a colour switch it is the one that is
        not on an axis. A value that is absent or not finite is left out of the
        ranges, because it is not a coordinate the viewer can read.

        Median first, mean beside it and never instead of it: every coordinate is
        either heavily skewed (Omega) or has a mass at one end (K is exactly 0
        for every prime), so on a skewed set the two disagree.

        This is deliberately *not* part of the rule language. An aggregate over
        the focus cannot be a term in the expression that defines the focus --
        so it lives here, on the surface that can be downstream of the filter
        without being inside it. The caller computes it once per focus change,
        not per mouse-move.

        None when focus_mask() is None (the rule does not parse): a count of 0
        beside the carrier's own medians would be two contradicting claims.
        """
        sel = self.focus_mask() if mask is None else np.asarray(mask)
        if sel is None:
            return None

        def stats(values):
            values = np.asarray(values, dtype=np.float64)
            values = values[np.isfinite(values)]
            if not len(values):
                return None
            return (float(values.min()), float(np.median(values)),
                    float(values.max()), float(values.mean()),
                    float(values.std()))

        out = {"count": int(np.count_nonzero(sel))}
        for key in self.preset_columns():
            try:
                out[key] = stats(self.axis_column(key)[sel])
            except Exception:
                out[key] = None
        try:
            out["colour_count"] = stats(
                self.axis_column(self.color_count_key())[sel])
        except Exception:
            out["colour_count"] = None
        return out

    def rule_namespace(self):
        """Every name and function a rule may use, as a plain dict.

        Split out of evaluate_rule so the help screen can enumerate the *same*
        dict rather than a hand-written list beside it. A list of queryable
        properties in a help screen is a second source of truth that drifts the
        moment a column is added, and the drift is invisible: the docs would
        describe a language the evaluator no longer speaks, or the reverse.

        Values are the real columns, so a caller can read dtype and range. The
        two lambdas are the named predicates; everything else is a column,
        canonical or user-defined.
        """
        d = self.data
        ns = {
            "n": d["n"],
            "K": d["K"],
            "M1": d["M1"],
            "M2": d["M2"],
            "Omega": np.asarray(d["Omega"], dtype=np.int64),
            "omega": d["omega"],
        }
        for key in (
            "K_exact",
            "sigma", "phi", "tau", "rad", "exponent_variance",
            "max_exponent", "number_of_prime_power_factors",
            "smallest_prime_factor", "largest_prime_factor",
            "divisor_entropy",
        ):
            if key in d:
                ns[key] = d[key]
        ns["in_series"] = lambda series_name: np.isin(
            d["n"], self.series[series_name]
        )
        ns["fibre"] = lambda pattern, mode="contains": self.fibre_match(pattern, mode)
        for name, col in self.dataset_columns.items():
            ns[name] = col
        for name, col in self.computed_fields.items():
            ns[name] = col
        return ns

    def _evaluate(self, text):
        """Parse, transform and evaluate `text`; the raw result or None.

        Warnings are suppressed rather than treated as failures: `log(0)` is
        -inf and `sqrt(-1)` is nan, which the mask and renderer paths already
        handle as undefined. Letting a warning escape also breaks evaluation,
        because the warning machinery needs `__import__`, which the restricted
        builtins deliberately do not provide.
        """
        ns = self.rule_namespace()
        try:
            tree = ast.parse(text, mode="eval")
            tree = self._transform(tree)
            ast.fix_missing_locations(tree)
            with np.errstate(all="ignore"):
                return eval(compile(tree, "<rule>", "eval"),
                            dict(RULE_NAMESPACE), ns)
        except Exception:
            return None

    def evaluate_rule(self, text):
        """The rule `text` as a boolean mask over the carrier; empty text matches nothing."""
        text = (text or "").strip()
        if not text:
            return np.zeros(len(self.n), dtype=bool)
        key = (text, self._rule_epoch)
        if key in self._expr_cache:
            return self._expr_cache[key]
        result = self._evaluate(text)
        if result is None:
            return None
        try:
            # filled(False) before asarray, because asarray on a MaskedArray
            # DROPS the mask and hands back the underlying data -- every absent
            # row would then read as whatever filler the column carried. Filling
            # False is the only safe default: an absent value satisfies no
            # condition, including the negation of one.
            arr = np.asarray(np.ma.filled(result, False))
            if arr.dtype == bool:
                mask = arr
            elif np.issubdtype(arr.dtype, np.number):
                mask = (arr != 0).astype(bool)
            else:
                return None
            # Shaping lives inside the try: callers expect None or a mask, and a
            # result of the wrong shape must not escape.
            mask = np.broadcast_to(mask, (len(self.n),)).copy()
        except Exception:
            return None
        self._expr_cache[key] = mask
        return mask

    def evaluate_values(self, text):
        """Evaluate an expression to a per-row float column, aligned to n.

        The same language and namespace as evaluate_rule, but the answer is the
        expression's *value* rather than a mask, so `floor(K * 100)` or
        `Omega - omega` can become a field. A boolean expression comes back as
        0.0/1.0. Returns None when the text does not parse or does not give one
        value per carrier row. A non-finite value is kept: it is the caller's
        job to treat it as undefined.
        """
        text = (text or "").strip()
        if not text:
            return None
        result = self._evaluate(text)
        if result is None:
            return None
        try:
            if np.ma.isMaskedArray(result):
                result = result.astype(np.float64).filled(np.nan)
            arr = np.asarray(result)
            if arr.dtype == bool:
                arr = arr.astype(np.float64)
            elif not np.issubdtype(arr.dtype, np.number):
                return None
            arr = np.broadcast_to(arr, (len(self.n),))
            return np.array(arr, dtype=np.float64)
        except Exception:
            return None

    def axis_keys(self):
        """(x, y, z) effective axis keys: per-axis override, or preset key."""
        cols = self._presets[self.preset_idx][0]
        return tuple(o if o is not None else c
                     for o, c in zip(self.axis_overrides, cols))

    def preset_axes(self, idx=None):
        """The (x, y, z) axis keys a preset itself names, overrides not applied."""
        i = self.preset_idx if idx is None else int(idx)
        return tuple(self._presets[i][0])

    def preset_resolvable(self, idx=None):
        """True when every axis the preset names is a field that exists now.

        A saved preset may point at a dataset column that is not loaded in this
        session -- datasets apply after the engine is built -- or at a computed
        field that was removed. Until its columns are present it cannot be
        plotted, so selection must refuse it rather than KeyError later.
        """
        fields = set(self.numeric_axis_fields())
        fields.add(NEUTRAL_AXIS_KEY)
        return all(k in fields for k in self.preset_axes(idx))

    def numeric_axis_fields(self):
        """Every carrier field an axis may be overridden with, sorted.

        Includes carrier fields and dataset columns that are numeric & aligned.
        """
        n = len(self.n)
        out = []
        # Carrier fields
        for key, val in self.data.items():
            arr = np.asarray(val)
            if arr.ndim == 1 and arr.size == n and arr.dtype.kind in "iuf":
                out.append(key)
        # Dataset columns - numeric, 1D, aligned to carrier
        for key, col in self.dataset_columns.items():
            if col.ndim == 1 and col.size == n and col.dtype.kind in "iuf":
                out.append(key)
        # Computed fields - always numeric, 1D, aligned
        for key, col in self.computed_fields.items():
            if col.ndim == 1 and col.size == n and col.dtype.kind in "iuf":
                out.append(key)
        return sorted(out)

    def set_axis_override(self, idx, key):
        """Replace one axis of the active preset with a numeric carrier field.

        `idx` is the axis position (0=x, 1=y, 2=z). `key` may be None to go
        back to the preset's own column for that axis, or NEUTRAL_AXIS_KEY for
        a flat axis. Does not touch the rule epoch -- changing what is
        *plotted* selects nothing.
        """
        i = int(idx)
        if not 0 <= i < 3:
            raise ValueError("axis index must be 0, 1 or 2")
        if key is None:
            self.axis_overrides[i] = None
            return
        key = str(key)
        if key != NEUTRAL_AXIS_KEY and key not in self.numeric_axis_fields():
            raise ValueError("axis %d: %r is not a carrier column" % (i, key))
        self.axis_overrides[i] = key

    def preset_columns(self):
        """The (x, y, z) axis keys of the active view preset, overrides applied."""
        return self.axis_keys()

    def preset_labels(self):
        """(x, y, z) display labels of the active axis keys, for the 3D axes.

        The preset's own labels are literal -- the separation view's x is M1
        but is called "ln n", by design -- and an overridden axis is labelled
        with the column that now stands there.
        """
        labs = self._presets[self.preset_idx][1]
        return tuple(o if o is not None else lab
                     for o, lab in zip(self.axis_overrides, labs))

    def preset_count(self):
        """How many view presets exist (the number keys are 1..this)."""
        return len(self._presets)

    def preset_labels_list(self):
        """Labels of every preset, for the preset pickers' tooltips."""
        return [tuple(labs) for _cols, labs, _opts in self._presets]

    def preset_name(self, idx=None):
        """The canonical name of one preset: the coordinate system's own name.

        This is the single source for the name. The bar's preset picker renders
        it rather than an index, so a reader sees "Moment-Fibre" instead of
        having to count to a preset, and the prose here, the tooltips and the
        tests all name the same thing instead of three sets of words drifting.
        """
        i = self.preset_idx if idx is None else int(idx)
        return self._presets[i][2].get("name") or "Mode %d" % (i + 1)

    def preset_names(self):
        """Canonical name of every preset, in order, for the preset picker."""
        return [self.preset_name(i) for i in range(len(self._presets))]

    def preset_options(self):
        """Per-preset behaviour flags, e.g. intrinsic / omega colouring."""
        return self._presets[self.preset_idx][2]

    def preset_is_intrinsic(self):
        """True when the preset's axes are the quantities themselves.

        An intrinsic preset is a fixed coordinate system: its numbers are the
        raw moments, with no offset and no rescaling, so nothing in the UI may
        re-express them or it would stop being the projection it claims to be.
        It is also why this view gets the richer hover -- its axes are moments,
        so the point readout leads with the whole exact fibre.
        """
        return bool(self.preset_options().get("intrinsic"))

    def preset_color_scheme(self):
        """How points are coloured: the Omega ramp.

        The only scheme. It reads as one thing across the whole cloud, and it is
        what was already on screen in both presets: a class channel was drawn in
        the ramp colour regardless, because the ramp is applied per channel in
        _sync_channel_markers. The "class" option existed and could never win.
        """
        return self.preset_options().get("color", "omega")

    def save_custom_preset(self, name, persist=True):
        """Store the current axis configuration as a custom preset.

        Captures each axis's effective key and label -- whatever stands there
        now, including the neutral axis -- under `name`. `persist` writes the
        preset to settings so it returns on the next launch. A preset's axes
        are resolved only when it is picked, so a column that is gone later is
        not a problem here; the preset simply sits unpickable until it returns.
        """
        name = str(name).strip()
        if not name:
            raise ValueError("a preset name may not be empty")
        if len(name) > 40:
            raise ValueError("a preset name may not exceed 40 characters")
        _hit = _collision_with(name, [self._presets[i][2].get("name")
                                      for i in range(len(self._presets))])
        if _hit is not None:
            if _is_same_name(name, _hit):
                raise ValueError("%r is already a view preset" % name)
            raise ValueError(
                "%r differs only in case from the view preset %r. Rename it."
                % (name, _hit))
        entry = {"name": name,
                 "axes": [str(k) for k in self.axis_keys()],
                 "labels": [str(l) for l in self.preset_labels()]}
        self._presets.append((tuple(entry["axes"]), tuple(entry["labels"]),
                              {"name": name, "custom": True}))
        if persist:
            from app.data import settings_store
            s = settings_store.load_settings()
            s["presets"] = [p for p in s.get("presets", [])] + [entry]
            settings_store.save_settings(s)

    def custom_preset_index(self, name):
        """Index of the custom preset called `name`, or None if there is none.

        The other four registries are addressed by name and this one was
        addressed by position, which meant a removal acted on whatever had
        shifted into that slot. The picker shows names, not indices, so the
        name is what the caller actually holds.
        """
        target = str(name).strip().casefold()
        for i in range(len(PRESETS), len(self._presets)):
            if (self._presets[i][2].get("name") or "").strip().casefold() == target:
                return i
        return None

    def remove_custom_preset(self, name, persist=True):
        """Forget one user-saved preset, named. True if it was there.

        Built-in presets cannot be removed, and asking for that is a caller
        error rather than a state: raising is right for it, and wrong for a
        name that is simply not registered.
        """
        idx = self.custom_preset_index(name)
        if idx is None:
            if str(name).strip().casefold() in {
                    self.preset_name(i).strip().casefold()
                    for i in range(len(PRESETS))}:
                raise ValueError("%r is a built-in view and cannot be removed"
                                 % name)
            return False
        removed = self._presets[idx][2].get("name")
        self._presets.pop(idx)
        if persist:
            from app.data import settings_store
            s = settings_store.load_settings()
            s["presets"] = [p for p in s.get("presets", [])
                            if p.get("name") != removed]
            settings_store.save_settings(s)
        if self.preset_idx >= len(self._presets):
            self.set_preset(0)
        return True

    # The two prime-factor counts, which differ only in whether repeats count.
    # Omega is the sum of the exponents -- every prime counted once per power,
    # so 8 = 2^3, 12 = 2^2*3 and 30 = 2*3*5 are all Omega = 3. omega is the
    # number of distinct primes, so those same three are omega 1, 2 and 3. They
    # agree exactly on the squarefree n and disagree on 39% of a typical
    # carrier, which is why this is a choice and not a detail.

    def color_fields(self):
        """Every field the ramp may colour by: the axis picker's numeric fields.

        The same set the axis picker offers (`numeric_axis_fields`): the ramp is
        indexed by the field's integer part -- canvas `_sync_channel_markers`
        casts to int64 -- so a whole-numbered field colours exactly and a float
        field buckets by its floor. Not a separate, narrower list, because a
        column you may plot on an axis you may also colour by. Omega and omega
        lead, since they are the counts the switch started with; the rest follow
        alphabetically.
        """
        fields = self.numeric_axis_fields()
        lead = [k for k in ("Omega", "omega") if k in fields]
        return lead + [k for k in fields if k not in lead]

    def color_count_key(self):
        """Which field the colour ramp is built over.

        Deliberately not an axis setting. The z axis keeps whatever the current
        preset says -- in the Separation preset that is Omega -- so in that
        preset height and colour can legitimately encode different fields. The
        axis is labelled, so it reads, but it is worth knowing before switching.
        """
        return self.color_count

    def set_color_count(self, key):
        """Choose the field the colour ramp encodes. Omega is the default.

        Does not touch the rule epoch, and that is the whole care here: this is
        how points are painted, not what is selected. Bumping the epoch would
        invalidate every cached mask and rebuild the focus for a change that
        cannot alter it, and a colour switch that appeared to change the filter
        would be worse than useless.
        """
        key = str(key).strip()
        if key not in self.color_fields():
            raise ValueError("color count %r: not a numeric field" % key)
        if key != self.color_count:
            self.color_count = key
            return True
        return False

    def color_count_max(self):
        """Highest value the chosen count reaches, i.e. the ramp's extent.

        Not the axis extent and not omega_range: that drives the level
        pickers, and this drives only how many colours the ramp has. Non-finite
        values cannot index the ramp and are left out; 1 is the floor so the
        table always has a row.
        """
        col = np.asarray(self.axis_column(self.color_count_key()),
                         dtype=np.float64)
        col = col[np.isfinite(col)]
        return max(1, int(col.max())) if len(col) else 1

    def toggle_color_count(self):
        """Flip between the two counts and report the new one."""
        other = "omega" if self.color_count == "Omega" else "Omega"
        self.set_color_count(other)
        return other

    def _parse_fibres(self):
        """The carrier's flattened factorization as CSR (offsets, primes, exps).

        Built by the loader, which deserialises the on-disk strings once at
        load; this accessor only holds that cached CSR. Returned as CSR
        (offsets into one flat prime/exponent pair list) rather than a dict per
        row, so a 100k-row carrier stays a few MB of numpy instead of 100k
        python objects.
        """
        if self._fibre_cache is None:
            self._fibre_cache = build_fibre_csr(self.data["factorization"])
        return self._fibre_cache

    def fibre_pairs(self, idx):
        """The exact arithmetic fibre F(n) = {(p_i, e_i)} of one row.

        M1 and M2 are a lossy projection of this; the point of exposing it is
        that the projection cannot be inverted, so the exact factorization has
        to stay reachable.
        """
        offsets, primes, exps = self._parse_fibres()
        i = int(idx)
        lo, hi = int(offsets[i]), int(offsets[i + 1])
        return [(int(primes[k]), int(exps[k])) for k in range(lo, hi)]

    def fibre_match(self, pattern, mode="contains"):
        """Rows whose factorisation matches a pattern, read straight off the CSR.

        The four modes (contains, starts, ends, ray) are the ones the rule
        language reaches one-shot straight off the CSR:
        ``fibre('2^2 3^2', 'starts')``.
        ``x`` is a wildcard for either side of a token (``x^2`` is any prime
        at exponent 2, ``2^x`` is the prime 2 with any exponent). ``ray`` needs
        every token exact, because it is the powers of a number; the other
        three keep the typed exponents exact and differ only in where the
        remaining primes may sit.

        A mode or pattern the carrier cannot express raises ValueError, which
        the rule evaluator reports as "invalid rule" rather than crashing.
        """
        tokens = _fibre_pattern(pattern)
        if not tokens:
            raise ValueError("empty fibre pattern")
        mode = (mode or "contains").strip().lower()
        mode = FIBRE_MODE_ALIASES.get(mode, mode)
        if mode == "anywhere":
            mode = "contains"
        if mode == "ray":
            if any(p is None or e is None for p, e in tokens):
                raise ValueError("ray needs exact primes and exponents")
            base, terms, _pairs = ray_from_fibre(
                "*".join("%s^%s" % (p, e) for p, e in tokens))
            return np.isin(self.n, terms)
        if mode not in FIBRE_WILDCARD_MODES:
            raise ValueError("fibre mode %r: expected one of starts, ends, "
                             "contains, ray" % mode)
        offsets, primes, exps = self._parse_fibres()
        n_rows = len(offsets) - 1
        rows = np.repeat(np.arange(n_rows, dtype=np.int64), np.diff(offsets))

        def bincount(sel):
            return np.bincount(rows[sel], minlength=n_rows) > 0

        if mode == "contains":
            out = np.ones(n_rows, dtype=bool)
            for p, e in tokens:
                if p is not None and e is not None:
                    sel = (primes == p) & (exps == e)
                elif p is None and e is not None:
                    sel = exps == e
                elif p is not None:
                    sel = primes == p
                else:
                    continue  # x^x matches every row, so it narrows nothing
                out &= bincount(sel)
            return out

        # starts / ends: the tokens match the first / last k factors in order.
        # A token bound an absent rank reads False because the default prime is
        # 0 and the default exponent is 0.0, neither of which an exact token or
        # a positive exponent can hit. Each row has nfacs its own number of
        # factors, so "last k positions" is an offset from that count (nfac-k+j),
        # not from k -- an ends token is simply its rank counted from the back.
        k = len(tokens)
        pos = np.arange(len(primes), dtype=np.int64) - offsets[rows]
        if mode == "starts":
            wanted_for = lambda j: np.full(len(primes), j, dtype=np.int64)
        else:
            nfac = np.diff(offsets)
            wanted_for = lambda j: (nfac[rows] - k + j).astype(np.int64)
        out = np.ones(n_rows, dtype=bool)
        for j, (p, e) in enumerate(tokens):
            at = pos == wanted_for(j)
            pj = np.zeros(n_rows, dtype=np.int64)
            ej = np.zeros(n_rows, dtype=np.float64)
            rj = rows[at]
            pj[rj] = primes[at]
            ej[rj] = exps[at]
            if p is not None and e is not None:
                this = (pj == p) & (ej == e)
            elif p is None and e is not None:
                this = ej == e
            elif p is not None:
                this = pj == p
            else:
                this = np.ones(n_rows, dtype=bool)
            out &= this
        return out

    def axis_column(self, key):
        """Float64 array for one axis key: a carrier field, dataset or computed column.

        Dataset and computed columns are checked first since they share the
        same namespace as carrier fields (collision prevented at registration).
        An absent dataset value becomes NaN here, at the display boundary: a
        rule treats absent as False, but a coordinate has no false, and NaN is
        what the renderer, statistics and export omit.
        """
        if key == NEUTRAL_AXIS_KEY:
            return np.zeros(len(self.n), dtype=np.float64)
        col = self.dataset_columns.get(key)
        if col is None:
            col = self.computed_fields.get(key)
        if col is None:
            col = self.data[key]
        return np.ma.filled(np.ma.asarray(col, dtype=np.float64), np.nan)

    def set_preset(self, idx):
        """Switch to preset `idx`, clamped; refused if its axes are not all present."""
        idx = int(idx)
        idx = max(0, min(len(self._presets) - 1, idx))
        # A preset whose axes are not all present cannot be plotted -- a saved
        # preset may name a dataset column that is not loaded yet -- so the
        # switch is refused rather than KeyErroring on the first draw. The
        # picker greyed it out, and once its columns return the switch works.
        if not self.preset_resolvable(idx):
            return
        self.preset_idx = idx
        # A preset names its own axes; an override from a previous mode must
        # not leak across the switch and silently plot tau where M2 was asked
        # for.
        self.axis_overrides = [None, None, None]

    def coordinates(self):
        """The (N, 3) point cloud in the active preset's axes."""
        return np.column_stack([self.axis_column(c) for c in self.axis_keys()])
