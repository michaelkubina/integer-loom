"""Filter engine for the K(n) Explorer.

Holds boolean mask layers over the loaded dataset. The custom expression filters
are evaluated lazily and cached per text input, invalidated by an epoch that any
filter-state change bumps.
"""

from __future__ import annotations

import ast
import numpy as np

import macro_store

from dataset_loader import build_fibre_csr, parse_factorization





def _wraps_a_search(node):
    """True if `node` is itself a filter()/highlight() call."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in ("filter", "highlight"))


def _wrapping_name(node):
    return node.func.id if _wraps_a_search(node) else "?"


# One list, for both phases of ENGINE_TASK.md: a macro may not take a name here
# (phase 1), and a user-defined column may not either (phase 2). Deriving it
# beats keeping it, so the column and class halves are computed from the engine
# and only the language's own function names are written down here.
RESERVED_RULE_NAMES = frozenset((
    "isin", "in_series", "in_fibre", "in_fiber", "fibre",
    "rank_in", "local_max", "local_min", "next_gap",
    "len", "abs", "min", "max", "sum", "float", "int",
))

# The 15 arithmetic classes are gone. They were checkboxes, not a selection: a
# point is in 2.9 of them on average, so unticking one usually left its points
# selected by another, and what it changed reliably was their colour.
#
# The eight anyone reached for are default macros (engine/macros/macros.json), as
# call syntax, and each one was checked against the class it stood in for on the
# 100k carrier. The other seven became series files in engine/series: they are
# sparse, so a column of mostly-false booleans is mostly carrier weight, and
# `in_series('carmichael')` is the same filter with 43 members instead of 999999.
# They are deliberately not in the manifest, so they load from the Series popover
# rather than being folded into every carrier.
#
# What is lost, and was never worth keeping: the `class_` rule identifiers and
# the per-class colour table. `class_Primes` said `is_prime` in a longer form,
# and a colour per class was invisible anyway -- the Omega ramp is the scheme in
# both presets, so a class channel was drawn in the ramp colour regardless.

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
}

SERIES_PALETTE = [
    [0.10, 0.95, 0.95],
    [1.00, 0.55, 0.15],
    [0.60, 0.45, 1.00],
    [1.00, 0.30, 0.65],
    [0.35, 1.00, 0.65],
    [1.00, 0.95, 0.35],
    [0.55, 0.75, 1.00],
    [0.95, 0.60, 0.95],
    [0.45, 0.45, 0.95],
    [0.85, 0.85, 0.85],
]

# A separate palette for fibre sets, and deliberately not a rotation of
# SERIES_PALETTE: a fibre set and a series are different kinds of thing that
# can both be active on the same point, and reusing hues would make them look
# like one. Cyan-first, because the K-isocline tracer already owns cyan.
FIBRE_PALETTE = [
    [1.00, 0.45, 0.85],
    [0.55, 0.55, 1.00],
    [0.30, 0.95, 0.60],
    [1.00, 0.70, 0.25],
    [0.75, 0.45, 0.95],
    [0.40, 0.80, 0.95],
]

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


# The two kinds of fibre set, and the only two. Named in the UI as well, so the
# vocabulary has one home.
FIBRE_MODES = {"anywhere", "ends", "ray", "starts"}
# "extension" is the name the first version of this had; accepted on load so a
# store written by that version still opens, and folded onto "anywhere", which
# is the same question under a name that sits next to its two siblings.
FIBRE_MODE_ALIASES = {"extension": "anywhere"}

# How many terms of a power ray to enumerate. A ray is base^t for t >= 1, and
# the terms grow as fast as the base does, so a fixed count is the only bound
# that is cheap and predictable: 64 terms of base 2 is 2^64, far past any
# carrier, and 64 terms of base 210 stops at 210^64. Terms beyond the carrier
# are still reported by count -- the point is that the user can see that a ray
# has 40 terms and 3 of them are in this dataset, not that we hid the rest.
RAY_MAX_TERMS = 64


def ray_from_fibre(text):
    """The primitive power ray generated by a fibre string.

    Returns (base, terms, source_fibre) where `terms` is [base, base^2, ...].

    A fibre is a point in exponent space, and scaling it by t moves along a ray
    from the origin. Scaling the exponents by t multiplies the number itself by
    t in the logs, so the numbers on that ray are exactly the powers of the
    product:  m = prod p_i^(t*e_i) = (prod p_i^e_i)^t = n^t.  That identity is
    why the ray is computable as a short integer-power walk rather than a scan
    over every row's factorisation.

    The exponents are divided by their gcd first, so a fibre that is a whole
    multiple of another names the same ray: {2^2, 3^2} and {2^1, 3^1} both
    start at 6. What the user is describing is the direction, not the scale, and
    keeping both would put two entries in the list that select the same points.
    """
    pairs = parse_factorization(text, allow_braces=True)
    g = 0
    for _p, e in pairs:
        g = _gcd(g, e)
    base = 1
    for p, e in pairs:
        base *= p ** (e // g)
    terms = []
    m = base
    for _t in range(RAY_MAX_TERMS):
        terms.append(m)
        m *= base
    return base, terms, pairs

def _gcd(a, b):
    while b:
        a, b = b, a % b
    return a


FIBRE_WILDCARD_MODES = {"starts", "ends", "contains"}


def _fibre_pattern(text):
    """A fibre pattern as (prime_or_None, exponent_or_None) tokens.

    Same grammar as a typed fibre string, with ``x`` accepted as a wildcard for
    the prime (``x^2``: any prime at exponent 2) or for the exponent (``2^x``:
    the prime 2 at any exponent). Separators are the brace/space set the fibre
    field accepts, so a rule can pass ``'2^2 3^2'`` exactly as it would be
    typed elsewhere. Returns [] for empty input; raises ValueError on the same
    things parse_factorization rejects -- a prime below 2, a non-positive
    exponent, a repeated concrete prime.
    """
    raw = str(text).strip()
    if not raw:
        return []
    raw = (raw.replace("{", " ").replace("}", " ")
              .replace(",", " ").replace("\n", " ").replace("\t", " "))
    tokens = []
    seen = set()
    for token in (raw.replace("*", "\xb7").replace("\xc2\xb7", "\xb7")
                      .replace("\xb7", " ").split()):
        token = token.strip()
        if not token:
            continue
        if "^" in token:
            base, _, exp = token.partition("^")
            p = None if base.strip() == "x" else int(base.strip())
            e = None if exp.strip() == "x" else int(exp.strip())
        else:
            p = None if token == "x" else int(token)
            e = 1
        if p is not None and p < 2:
            raise ValueError("prime must be >= 2: %r" % token)
        if e is not None and e < 1:
            raise ValueError("exponent must be positive: %r" % token)
        if p is not None:
            if p in seen:
                raise ValueError("prime %d appears twice: a fibre is a set" % p)
            seen.add(p)
        tokens.append((p, e))
    return tokens


class FilterEngine:
    def __init__(self, data):
        self.data = data
        self.n = data["n"]
        self.series = {}
        self.series_colors = {}
        self.series_visible = {}
        # Named fibre sets, each a fibre string plus a mode ("ray" or
        # "extension"). The *text* is the source of truth and the members are
        # derived from it, never stored: a set's membership depends on which
        # carrier is loaded, so persisting the integer list would go stale the
        # moment the dataset changed. Recomputing from the text is what makes
        # "carry the filter across a dataset switch" work.
        self.fibres = {}
        self.fibre_colors = {}
        self.fibre_visible = {}
        self.n_min = int(self.n.min())
        self.n_max = int(self.n.max())
        self.omega_range = int(data["Omega"].max())
        self.w_max = int(data["omega"].max())
        self.fiber_mask = None
        self._expr_cache = {}
        # Bumped by anything the rule *text* cannot express. `in_fiber()` and
        # `in_series('name')` are calls, not literals: two different fibres
        # produce the identical string, so a cache keyed on that string served
        # the first fibre's mask for the second one. Clicking Clear on a fibre
        # then showed a handful of stale fibre-2 points. Key the cache on the
        # epoch as well, so a state change cannot alias onto an old mask.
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
        # Columns from a user dataset, {field: MaskedArray over the carrier},
        # masked where the file said nothing. Separate from self.data on purpose:
        # nothing here may ever overwrite a canonical column, and the refusal at
        # load is what guarantees that. A mask, not NaN, because a missing value
        # must read as absent -- NaN compares False under `>` but True under
        # `!=`, so a negated rule would select every row that has no data.
        self.user_columns = {}
        # The sparse truth: {field: (n_values, raw_values)} as the file gave
        # them. The dense masked column is DERIVED from this and the carrier's n,
        # never the other way round, so every carrier change re-derives it by
        # lookup and cannot leave a column at the old length. That failure is not
        # hypothetical: _append_rows loops over the keys metrics_for returned,
        # so a column added by hand kept 99,999 rows while n grew to 100,001,
        # and every rule naming it then compared mismatched arrays and answered
        # None -- which reads as "invalid rule" rather than as a broken column.
        self.user_data = {}
        # Named filters live in macros/macros.json, loaded here. The kind is not
        # decoration: a default is immutable, so the registry has to know which
        # is which on every call rather than only at load time.
        self.macros, self.macro_kind, self.macro_errors = macro_store.load()
        self._forget_carrier_caches()
        # The loader deserialises the factorization once at load; seed the fibre
        # cache from that instead of re-parsing every string here. Popped out of
        # the data dict so a consumer that iterates engine.data (session export,
        # rule help, the ragged-column check) never sees a CSR tuple.
        self._fibre_cache = data.pop("factorization_csr", None)
        # Row index by n, for membership tests that have to be exact. A ray is
        # a short list of specific integers, so isin over the whole carrier is
        # both slower and less clear than a dict lookup per term.
        self._n_index = {int(v): i for i, v in enumerate(self.n)}

    def clear_fiber(self):
        self.fiber_mask = None
        self._bump_rule_epoch()

    def set_fiber(self, n_val):
        n_val = int(n_val)
        idx = int(np.searchsorted(self.n, n_val))
        if idx >= len(self.n) or int(self.n[idx]) != n_val:
            self.clear_fiber()
            return False
        ref = self.data["K_exact"][idx]
        mask = np.asarray(self.data["K_exact"]) == ref
        self.fiber_mask = np.asarray(mask, dtype=bool)
        self.fiber_n = n_val
        self.fiber_size = int(self.fiber_mask.sum())
        self.fiber_members = self.n[self.fiber_mask].tolist()
        self._bump_rule_epoch()
        return True

    def _append_rows(self, extra):
        """Extend the carrier with new rows, re-sorted by n, masks rebuilt."""
        import numpy as _np

        order = _np.argsort(
            _np.concatenate([self.data["n"], extra["n"]]), kind="stable"
        )
        for key in extra:
            if key == "n_rows":
                continue
            cur = self.data[key]
            merged = cur + extra[key] if isinstance(cur, list) else _np.concatenate([cur, extra[key]])
            self.data[key] = [merged[i] for i in order] if isinstance(cur, list) else merged[order]
        self.data["n_rows"] = len(self.data["n"])
        self.n = self.data["n"]
        self._n_index = {int(v): i for i, v in enumerate(self.n)}
        self.n_min = int(self.n.min())
        self.n_max = int(self.n.max())
        self.omega_range = int(self.data["Omega"].max())
        self.w_max = int(self.data["omega"].max())
        self._realign_user_columns()
        # Both are keyed on the factorization list, which just changed shape.
        self._forget_carrier_caches()
        if self.fiber_mask is not None:
            self.set_fiber(self.fiber_n)

    def _forget_carrier_caches(self):
        """Drop everything derived from the carrier, not from the filter.

        Three caches and one rule: anything computed from self.n or from the
        factorization column has to be dropped when either of those changes,
        because its length silently stops matching the row count. That is not a
        performance concern -- a stale spf/lpf from a smaller carrier compared
        against a bigger mask raises a broadcast error, or worse, broadcasts
        happily against a carrier of the same size but different contents.

        Named rather than inlined so the invariant is stated once: anything
        derived from the carrier goes through here when the carrier changes, so
        a fourth such cache cannot be added and quietly missed.
        """
        self._fibre_cache = None
        self._extremes_cache = None

    def _normalise_series(self, name, values):
        name = str(name).strip()
        if not name:
            raise ValueError("series name required")
        ints = np.array(sorted({int(v) for v in values if int(v) >= 2}), dtype=np.int64)
        if not ints.size:
            raise ValueError("no integers to add")
        return name, ints

    def _register_series(self, name, ints, color=None):
        self.series[name] = ints
        self.series_visible[name] = True
        if color is not None:
            self.series_colors[name] = np.asarray(color, dtype=float)
        elif name not in self.series_colors:
            used = {tuple(np.asarray(c).round(3).tolist()) for c in self.series_colors.values()}
            self.series_colors[name] = next(
                (np.asarray(c, dtype=float) for c in SERIES_PALETTE
                 if tuple(np.asarray(c).round(3).tolist()) not in used),
                np.asarray([0.2, 1.0, 0.45]),
            )

    def add_dataset(self, name, values, color=None):
        """Add a series, materialising members that are not in the base."""
        name, ints = self._normalise_series(name, values)
        new_n = np.setdiff1d(ints, self.data["n"])
        if new_n.size:
            from metrics import metrics_for

            self._append_rows(metrics_for(new_n))
        self._register_series(name, ints, color)
        self._bump_rule_epoch()
        return int(len(ints)), int(new_n.size)

    def carry_series(self, name, values, color=None, visible=True):
        """Register a series across a dataset switch WITHOUT adding rows.

        A series is a selection over rows, not a source of them: series_mask
        intersects with self.n, so a member outside the new carrier matches
        nothing and needs no row. add_dataset appends, which is right when the
        user types integers that are not in the base and wrong on a switch --
        it re-materialised every carried member beyond the new carrier's
        range, so going from the 100k set to the 1k set left 20666 rows
        instead of 999 and the prior dataset was still on screen.
        """
        name, ints = self._normalise_series(name, values)
        self._register_series(name, ints, color)
        self.series_visible[name] = bool(visible)
        return int(len(ints))

    def remove_dataset(self, name):
        self.series.pop(name, None)
        self.series_colors.pop(name, None)
        self.series_visible.pop(name, None)
        self._bump_rule_epoch()

    def series_mask(self, name=None):
        if name not in self.series:
            return np.zeros(len(self.n), dtype=bool)
        return np.isin(self.n, self.series[name])

    # ---- fibre sets -------------------------------------------------------
    #
    # One collection, two kinds of set, both written the same way: a fibre
    # string, and a rule for which n's fibre it selects.
    #
    #   "anywhere"  {2^3, 3^3}  ->  216, 1080, 1512, 2376, ...
    #                  every n whose factorisation *contains* this core: the
    #                  core's primes keep exactly the exponents given and any
    #                  other prime may appear anywhere, on either side. That is
    #                  n = core * s with gcd(s, core) = 1.
    #
    #   "starts"    {2^3, 3^3}  ->  as above, plus no prime below the core's
    #                  first one, so the core really is the *prefix* of the
    #                  factorisation. {2^3,3^3,5^1} starts with {2^3,3^3};
    #                  {2^4,3^3,5^1} does not, and neither does 2^3*3^3*5*7 for
    #                  a core of {5,7}, because 2 and 3 sit below it.
    #
    #   "ends"      {5, 7}       ->  the mirror: no prime above the core's last
    #                  one, so the core is the *suffix*. 35, 70, 105, 140, 210
    #                  ... but not 385 = 5*7*11.
    #
    #   "ray"       {2^1, 3^1}  ->  6, 36, 216, 1296, ...
    #                  the numbers whose exponent vector is a whole-number
    #                  multiple of this one, which is exactly the powers of the
    #                  product, since m = prod p^(t*e) = (prod p^e)^t = n^t.
    #
    # The three positional modes share one base mask and differ by one
    # comparison each, so "starts" and "ends" are "anywhere" plus the core
    # being the row's smallest (or largest) prime factor. That is a single
    # gather from the factorisation cache rather than a scan.
    #
    # They are one collection rather than two because everything downstream is
    # identical: one mask, one colour, one visibility flag, one term in the
    # composed query, one channel, one row in the list. Splitting them would
    # have meant three parallel implementations of all of that.
    #
    # Both select rows and only rows: neither ever appends to the carrier. A ray
    # of 210 has 64 terms and the 100k dataset holds two, and the right answer
    # to that is "2 of 64", not materialising 62 new numbers into the data so
    # a filter can see them. A filter that mutated the carrier would also make
    # the dataset switch incoherent, because the new carrier would arrive
    # carrying rows the previous filter invented.

    def set_fibre(self, name, text, mode="ray", color=None):
        """Define or redefine a named fibre set from a fibre string.

        `mode` is "ray" or "extension"; see the block comment. Returns the
        record. Raises ValueError on a fibre that will not parse, so a typo is
        reported rather than stored as a set about some other number.
        """
        name = str(name).strip()
        if not name:
            raise ValueError("fibre-set name required")
        mode = str(mode).strip().lower()
        mode = FIBRE_MODE_ALIASES.get(mode, mode)
        if mode not in FIBRE_MODES:
            raise ValueError("unknown mode %r: expected one of %s"
                             % (mode, ", ".join(sorted(FIBRE_MODES))))
        base, terms, pairs = ray_from_fibre(text)
        # The gcd normalisation inside ray_from_fibre is right for a ray and
        # wrong for the positional modes, so the core is recomputed from the raw
        # pairs here. It matters: it turned {2^3, 3^3} into the core 6, so the
        # set selected 6, 12, 18, ... instead of 216, 1080, 1512, ...
        # A ray asks "same direction", where the multiple is immaterial; the
        # other three ask for this exact core, where every exponent typed is a
        # constraint. The three then differ only in where the tail may sit, and
        # that is decided by the mode below rather than by the core.
        core = 1
        for p, ex in pairs:
            core *= p ** ex
        rec = {"text": str(text).strip(), "mode": mode, "fibre": pairs,
               "base": base, "core": core}
        if mode == "ray":
            present = [m for m in terms if m in self._n_index]
            rec["terms"] = terms
            rec["members"] = present
            rec["size"] = len(present)
            rec["term_count"] = len(terms)
        elif mode in ("anywhere", "starts", "ends"):
            mask = self._exact_mask(core, pairs)
            if mode in ("starts", "ends"):
                spf, lpf = self._prime_extremes()
                # the core is the prefix  <=> the row's smallest prime is the
                # core's first; the suffix <=> its largest is the core's last.
                want_first = pairs[0][0]
                want_last = pairs[-1][0]
                mask = mask & ((spf == want_first) if mode == "starts"
                               else (lpf == want_last))
            members = [int(v) for v in self.n[mask]]
            rec["terms"] = None
            rec["members"] = members
            rec["size"] = len(members)
            # The positional modes are a condition over the whole carrier, not
            # a short list, so there is no "of N" to report. The count *is* the
            # answer. Only a ray has a finite term list to run out of.
            rec["term_count"] = None
        self.fibres[name] = rec
        if color is not None:
            self.fibre_colors[name] = np.asarray(color, dtype=float)
        elif name not in self.fibre_colors:
            used = {tuple(np.asarray(c).round(3).tolist())
                    for c in self.fibre_colors.values()}
            self.fibre_colors[name] = next(
                (np.asarray(c, dtype=float) for c in FIBRE_PALETTE
                 if tuple(np.asarray(c).round(3).tolist()) not in used),
                np.asarray([1.0, 0.45, 0.85]),
            )
        self.fibre_visible.setdefault(name, True)
        self._bump_rule_epoch()
        return rec

    def _prime_extremes(self):
        """(smallest, largest) prime factor per row, from the factorisation cache.

        One gather each, because _parse_fibres already holds every row's primes
        in ascending order. Cached with it and dropped together, since both
        describe the carrier rather than the filter.
        """
        if self._extremes_cache is not None:
            return self._extremes_cache
        offsets, primes, _exps = self._parse_fibres()
        rows = len(offsets) - 1
        spf = np.zeros(rows, dtype=np.int64)
        lpf = np.zeros(rows, dtype=np.int64)
        nz = offsets[:-1] < offsets[1:]
        spf[nz] = primes[offsets[:-1][nz]]
        lpf[nz] = primes[offsets[1:][nz] - 1]
        self._extremes_cache = (spf, lpf)
        return self._extremes_cache

    def _exact_mask(self, core, pairs):
        """Rows whose factorisation contains `core`: n = core*s, gcd(s,core)=1.

        The base for the three positional modes. Two conditions, and the second
        is the point. `n % core == 0` alone gives every multiple, which includes
        n = core*p for a prime p already in the core -- so {2^3,3^3} would
        select 2^4*3^3, and the "contains {2^3,3^3}" claim would be false for
        it. Requiring the quotient to be coprime to the core pins each core
        prime to the exact exponent typed, and leaves the tail free to be
        anything the mode allows.

        Computed by masking rather than by np.gcd over the whole column: this
        is a handful of vectorised comparisons on the subset that is divisible,
        which is a fraction of the rows for a core with a prime in it.
        """
        n = self.n
        if core <= 1 or not len(n):
            return np.zeros(len(n), dtype=bool)
        div = (n % core) == 0
        out = np.zeros(len(n), dtype=bool)
        if not div.any():
            return out
        idx = np.flatnonzero(div)
        quotient = n[idx] // core
        # A boolean mask aligned with idx, NOT a filtered copy of quotient:
        # shrinking the array loses which rows survived, and then marking
        # idx[:k] selects the first k multiples of the core rather than the
        # coprime ones -- which is every multiple, i.e. no filter at all.
        keep = np.ones(len(idx), dtype=bool)
        for p, _e in pairs:
            keep &= (quotient % p) != 0
        out[idx[keep]] = True
        return out

    def remove_fibre(self, name):
        self.fibres.pop(name, None)
        self.fibre_colors.pop(name, None)
        self.fibre_visible.pop(name, None)
        self._bump_rule_epoch()

    def fibre_mask(self, name):
        if name not in self.fibres:
            return np.zeros(len(self.n), dtype=bool)
        return np.isin(self.n, self.fibres[name]["members"])

    def fibre_summary(self, name):
        """The one-line description a list row shows, per mode.

        A ray is a short list that mostly misses the carrier, so "7 of 64" is
        the honest report: without it there is no way to tell an empty ray from
        a short one. An extension is a condition evaluated over the whole
        carrier, so it has no "of N" and the count is the whole answer.
        """
        rec = self.fibres.get(name)
        if rec is None:
            return ""
        if rec["mode"] == "ray":
            return "%d/%d" % (rec["size"], rec["term_count"])
        return "%d" % rec["size"]

    def toggle_fibre(self, name, on=None):
        if name in self.fibre_visible:
            self.fibre_visible[name] = (not self.fibre_visible[name]
                                        if on is None else bool(on))
            self._bump_rule_epoch()

    def set_user_columns(self, name, n_values, columns):
        """Register a user dataset's columns, keyed by the n they describe.

        `n_values` is the file's own key column and `columns` is {field: values}
        in the same order. The dense per-carrier arrays are derived from these,
        so storing them is cheap and switching carrier cannot desynchronise them.
        Refuses a field name a rule already uses: a canonical column, a macro or
        a rule function. Refusing rather than overwriting is the point -- a user
        dataset never replaces a canonical field.
        """
        n_values = np.asarray(n_values, dtype=np.int64)
        others = {f for other, (_n, fs) in self.user_data.items() if other != str(name)
                  for f in fs}
        for field in columns:
            if field in self.reserved_rule_names() or field in self.macros:
                raise ValueError(
                    "%r is already a name a rule can use. Rename the field; a "
                    "user dataset never replaces a canonical one." % field)
            if field in others:
                # user_columns is keyed by field name alone, so two datasets
                # offering the same field would silently share one column, and
                # dropping either would take the other's field with it.
                raise ValueError(
                    "%r is already a field of another user dataset. Rename it; "
                    "two datasets cannot both provide %r." % (field, field))
        self.user_data[str(name)] = (n_values,
                                     {f: np.asarray(v) for f, v in columns.items()})
        self._realign_user_columns()
        return len(columns)

    def remove_user_dataset(self, name):
        """Drop a user dataset. Its columns leave the namespace with it."""
        if str(name) in self.user_data:
            del self.user_data[str(name)]
            self._realign_user_columns()
            return True
        return False

    def user_dataset_names(self):
        return sorted(self.user_data)

    def _realign_user_columns(self):
        """Re-derive every dense user column against the current carrier.

        A lookup, never an append: an n the carrier does not carry gets no value
        and is counted, because materialising it through metrics_for would be an
        expensive, unrequested computation for a point nobody is looking at.
        Called after every carrier change, so a column can never be left at the
        previous carrier's length.
        """
        cols = {}
        for _name, (n_values, fields) in self.user_data.items():
            # user n -> the user's own row. The carrier is walked below, so the
            # lookup has to be keyed by the FILE's key, not the carrier's: keyed
            # the other way round every carrier row matches and the user's array
            # gets indexed with a carrier position.
            at = {int(v): i for i, v in enumerate(n_values)}
            for field, raw in fields.items():
                col = np.ma.masked_array(
                    np.zeros(len(self.n), dtype=raw.dtype),
                    mask=np.ones(len(self.n), dtype=bool))
                for row, value in enumerate(self.n):
                    src = at.get(int(value))
                    if src is not None:
                        col[row] = raw[src]
                cols[field] = col
        self.user_columns = cols
        self._bump_rule_epoch()

    def rebind_fibres(self):
        """Recompute every fibre set's members against the current carrier.

        Called on a dataset switch, after self.n and self._n_index already
        point at the new carrier. The fibre text and the mode are unchanged;
        only the intersection with the carrier moves, which is the whole reason
        the text is what gets stored.

        Takes no argument on purpose. It used to take an n_index, and used it
        for rays while recomputing extensions from self.n -- so passing an index
        map that disagreed with the carrier silently moved the rays and left the
        extensions where they were. There is now one source of truth, the
        carrier the engine is holding.
        """
        for name, rec in self.fibres.items():
            if rec["mode"] == "ray":
                present = [m for m in rec["terms"] if m in self._n_index]
                rec["members"] = present
                rec["size"] = len(present)
            else:
                mask = self._exact_mask(rec["core"], rec["fibre"])
                if rec["mode"] in ("starts", "ends"):
                    spf, lpf = self._prime_extremes()
                    mask = mask & ((spf == rec["fibre"][0][0])
                                   if rec["mode"] == "starts"
                                   else (lpf == rec["fibre"][-1][0]))
                members = [int(v) for v in self.n[mask]]
                rec["members"] = members
                rec["size"] = len(members)
        self._bump_rule_epoch()

    def set_highlight_mode(self, on):
        self.highlight_mode = bool(on)

    def set_rule_text(self, text):
        self.rule_text = (text or "").strip()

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
        import ast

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

        One list, shared by both halves of ENGINE_TASK.md. A shadow is refused
        rather than resolved because the failure is silent: a `K` that means
        something else still answers, and answers plausibly, so nothing reports
        the collision except this check.
        """
        return RESERVED_RULE_NAMES | set(self.rule_namespace())

    def macro_is_default(self, name):
        return self.macro_kind.get(name) == macro_store.DEFAULT

    def unknown_calls(self, body):
        """Call names in `body` that are neither a macro nor a rule function.

        Returns them sorted, so a rejection can name them. Two things this
        catches that nothing else did:

        - a typo, `primee()`. It registered fine and then evaluated to None,
          with the status line saying only "invalid rule" -- indistinguishable
          from the macro being wrong.
        - a chain, `semiprime() and n > 5`. Chaining is refused, and a body
          that chains is a rule that silently matches nothing.

        A body may not call a macro, so the answer is computed against the
        namespace's own callables. Both cases are one `ast.walk`.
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
            and node.func.id not in ("filter", "highlight")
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
        if not name or not name.isidentifier() or name in self.reserved_rule_names():
            raise ValueError("%r is not available as a macro name" % (name or ""))
        if self.macro_is_default(name):
            raise ValueError(
                "%r is one of the engine's own and cannot be changed. Store "
                "your own under another name, e.g. my_%s()." % (name, name))
        try:
            ast.parse((body or "").strip(), mode="eval")
        except SyntaxError:
            raise ValueError("macro %r body is not an expression" % name)
        unknown = self.unknown_calls(body)
        if unknown:
            raise ValueError(
                "macro %r body calls %s, which is neither a rule function nor "
                "another macro. A macro body may not chain."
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
        control that filters, which is what this method used to have to reconcile:
        the classes, the level pickers and the divisibility spin boxes were each
        fragments of this expression, and every one of them was expressible here
        already (``Omega == 2``, ``n % 4 in (1, 3)``, ``in_series('carmichael')``,
        ``in_series('giuga')``). Six controls for one expression was duplication,
        not convenience.

        Two kinds of term, and the split is forced rather than stylistic:

        * *Which integers* -- series, fibre sets, the K-fibre -- union together.
          These name sets, and alternative answers to "which integers" are
          alternatives.
        * *Which integers qualify* -- the free-text field -- ANDs with them.
          This is a predicate on n, and a point must satisfy all of them.

        An empty rule with no named set is NO filter, and it returns None to say so.
        None here means "no query", which is not the same as "a query that
        matched nothing" and is not an error; focus_mask() turns it into the
        whole carrier.

        This was decided, not inherited. While the 15 class checkboxes existed,
        an empty rule still showed the whole carrier -- the union of all 15
        ticked classes is every n -- so "empty means everything" was what the
        window actually did, and it was only half true: unticking a class was a
        removal, and removing everything gave `isin(n, ())`. With one rule field
        there is no tick state left to remove, so a rule that asks for nothing
        asks for no narrowing. An empty selection is still reachable, by typing
        a rule that matches nothing.
        """
        point = []
        if self.fiber_mask is not None:
            point.append("in_fiber()")
        for name in self.fibres:
            if self.fibre_visible.get(name, True):
                point.append("in_fibre('%s')"
                             % name.replace("\\", "\\\\").replace("'", "\\'"))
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

    def describe_focus(self):
        """A one-line human summary of the same thing focus_expression() says.

        Composed from describe_focus_parts(); see there for why the two are
        separate.
        """
        generated, rule = self.describe_focus_parts()
        if not generated:
            return "nothing selected" if not rule else rule
        return generated + ("  and  " + rule if rule else "")

    def describe_focus_parts(self):
        """(generated_groups, free_text) for the status line.

        Split because the status line has a fixed width: when the whole
        description does not fit it elides the *generated* part and keeps the
        free text and the count, because those are the two things a reader
        needs. Eliding the rule out of the middle would lose it exactly when
        the filter was most composed, which is when it is most worth reading.

        The named sets are the only generated part left: the fibre sets, the
        series and the K-fibre, listed by name because there are as many of them
        as the user made. It is a description, not a second source of truth:
        focus_expression() remains the thing that is evaluated and saved.
        """
        groups = []
        sets = []
        if self.fiber_mask is not None:
            sets.append("K-fibre")
        for name in self.fibres:
            if self.fibre_visible.get(name, True):
                sets.append(name)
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
        is drawn once, in one colour, at one size. The priority is deliberate,
        most specific claim first:

        1. a fibre set -- a rule the user named;
        2. the K-fibre -- a collision set, a specific claim about these n;
        3. a series -- a set the user named and supplied;
        4. neutral -- matched by the rule alone.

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

        for name in self.fibres:
            if self.fibre_visible.get(name, True):
                claim(self.fibre_mask(name), "fibre:%s" % name, name)
        if self.fiber_mask is not None:
            claim(self.fiber_mask, "fiber", "K-fibre")
        for name in self.series:
            if self.series_visible.get(name, True):
                claim(np.isin(self.n, self.series[name]),
                      "series:%s" % name, name)
        claim(unassigned, "neutral", "")

        return ids, descs

    def _transform(self, node, expand_macros=True):
        import ast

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
                comp = node.comparators[0]
                if isinstance(comp, (ast.Tuple, ast.List, ast.Set)):
                    comp = self._transform(comp, expand_macros)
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
                import ast as _ast

                try:
                    inner = _ast.parse(self.macros[node.func.id], mode="eval")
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

    def rank_within(self, values, pred, reverse=False):
        """0-based competition rank of `values` among the rows where `pred` holds.

        The pointwise language could not ask a comparative question, so the
        canonical one -- *which of these are the largest* -- was inexpressible and
        had to be done outside the engine. `rank_in(K, semiprime(), True) < 10`
        is now "the ten semiprimes with the largest K".

        `pred` is an **argument**, not "the current focus", and that is the whole
        design. A rank over the focus would be circular: the focus is what the
        rule computes, and a rule mentioning its own rank would have to be
        evaluated, ranked and re-evaluated until it settled. Passing the predicate
        makes it one well-defined pass, and it is more honest besides -- the
        reader can see which set they are ranking within.

        Competition ranking: equal values share a rank and the next distinct value
        skips accordingly, so 5,5,5,7 ranks 0,0,0,3. Rows failing the predicate
        get -1, which is not a rank and cannot be compared usefully -- so
        `rank_in(K, pred) < 10` never selects them by accident, and `>= 0` is how
        you ask "is in the set at all".
        """
        vals = np.asarray(values, dtype=np.float64)
        keep = np.asarray(pred).astype(bool)
        out = np.full(len(vals), -1, dtype=np.int64)
        idx = np.flatnonzero(keep)
        if not len(idx):
            return out
        sub = vals[idx]
        if reverse:
            sub = -sub
        order = np.argsort(sub, kind="stable")
        srt = sub[order]
        # searchsorted('left') on the *full* sorted array, duplicates included:
        # the number of entries strictly below each value. That is competition
        # ranking. Taking the index into np.unique instead would be *dense*
        # ranking and would give 0,0,0,1 -- counting distinct values rather than
        # rows, which disagrees with every other ranking a reader has met.
        ranks_sorted = np.searchsorted(srt, srt, side="left")
        back = np.empty(len(idx), dtype=np.int64)
        back[order] = ranks_sorted
        out[idx] = back
        return out

    def local_extremum(self, values, pred, want_max=True, strict=True):
        """Rows where `values` is a local maximum or minimum among the pred rows.

        Neighbours are in *n* order, which is the only order the carrier has -- and
        it is the order a question about a function of n is asked in. The gap
        between two qualifying rows is not checked, so this is local in the
        sequence and not in the value: two enormous gaps count the same as two
        small ones. `next_gap` is the companion for that.

        The first and last qualifying rows have one neighbour and are compared
        against it alone, which is the honest reading: a row at the edge of the
        data cannot be interior to anything.

        A NaN is never extremal. A missing value is neither smaller nor larger
        than anything, and letting one win would be a silent yes.
        """
        vals = np.asarray(values, dtype=np.float64)
        keep = np.asarray(pred).astype(bool)
        out = np.zeros(len(vals), dtype=bool)
        idx = np.flatnonzero(keep)
        if len(idx) < 2:
            return out
        sub = vals[idx]
        ok = np.isfinite(sub)
        if want_max:
            better = (lambda a, b: a > b) if strict else (lambda a, b: a >= b)
        else:
            better = (lambda a, b: a < b) if strict else (lambda a, b: a <= b)
        for j in range(1, len(idx) - 1):
            if not (ok[j - 1] and ok[j] and ok[j + 1]):
                continue
            if better(sub[j], sub[j - 1]) and better(sub[j], sub[j + 1]):
                out[idx[j]] = True
        # The edges, against the single neighbour they have.
        for j, other in ((0, 1), (len(idx) - 1, len(idx) - 2)):
            if ok[j] and ok[other] and better(sub[j], sub[other]):
                out[idx[j]] = True
        return out

    def next_gap(self, pred):
        """For each row where `pred` holds, the n-gap to the next such row.

        The last qualifying row has no next one and gets -1 rather than 0: a 0
        would be indistinguishable from a gap of zero, which is not a thing. This
        is how you find where a sequence *stops* -- the rows with a large gap are
        where the phenomenon thins out or ends.
        """
        n = np.asarray(self.data["n"], dtype=np.int64)
        keep = np.asarray(pred).astype(bool)
        out = np.full(len(n), -1, dtype=np.int64)
        idx = np.flatnonzero(keep)
        if len(idx) < 2:
            return out
        out[idx[:-1]] = n[idx[1:]] - n[idx[:-1]]
        return out

    def focus_statistics(self, mask=None):
        """Count, and the min/median/max/mean of each coordinate, over a selection.

        The question a scatter tool exists to answer, asked of the thing just
        selected: not how many, but where they sit. It was unavailable -- the
        status line said "-> N points" and nothing else, so the shape of a
        selection could only be learned one hover at a time.

        The coordinates are the *current preset's* axes, so the numbers are the
        ones on screen. The colour count is included because it is what a reader
        uses to see structure, and after a colour switch it is the one that is
        not on an axis.

        Median first, mean beside it and never instead of it: every coordinate
        here is either heavily skewed (Omega) or has a mass at one end (K is
        exactly 0 for every prime), so on a skewed set the two disagree and
        which one you want depends on the question.

        This is deliberately *not* part of the rule language. An aggregate over
        the focus cannot be a term in the expression that defines the focus --
        see rank_within for why -- so it lives here, on the surface that can be
        downstream of the filter without being inside it. The caller computes it
        once per focus change, not per mouse-move.
        """
        sel = self.focus_mask() if mask is None else np.asarray(mask)
        out = {"count": int(np.count_nonzero(sel))}
        for key in self.preset_columns():
            try:
                col = np.asarray(self.axis_column(key), dtype=np.float64)
            except Exception:
                out[key] = None
                continue
            vals = col[sel]
            out[key] = (float(vals.min()), float(np.median(vals)),
                        float(vals.max()), float(vals.mean()),
                        float(vals.std())) if len(vals) else None
        try:
            col = np.asarray(self.data[self.color_count_key()], dtype=np.float64)
            vals = col[sel]
            out["colour_count"] = (float(vals.min()), float(np.median(vals)),
                                   float(vals.max()), float(vals.mean()),
                                   float(vals.std())) if len(vals) else None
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
        three lambdas are the named predicates; everything else is a column or a
        class mask.
        """
        d = self.data
        ns = {
            "n": d["n"],
            "K": d["K"],
            "M1": d["M1"],
            "M2": d["M2"],
            "Omega": d["Omega"].astype(np.int64),
            "omega": d["omega"],
        }
        for key in (
            "K_exact",
            "sigma", "phi", "tau", "rad", "n_over_rad",
            "phi_over_n", "sigma_over_n", "exponent_variance",
            "max_exponent", "sum_exponents", "number_of_prime_power_factors",
            # The three that were carried in the file and unreachable from a rule.
            # smallest_prime_factor and largest_prime_factor are the most basic
            # numbers in a study of prime factorizations -- where the first prime
            # is and where the last is -- and divisor_entropy is a real shape
            # statistic in [0, 1]. Leaving them out made a rule unable to ask the
            # most obvious question about a factorisation.
            "smallest_prime_factor", "largest_prime_factor",
            "divisor_entropy",
        ):
            if key in d:
                ns[key] = d[key]
        ns["in_series"] = lambda series_name: np.isin(
            d["n"], self.series[series_name]
        )
        ns["in_fibre"] = lambda nm: self.fibre_mask(nm)
        ns["fibre"] = lambda pattern, mode="contains": self.fibre_match(pattern, mode)
        ns["in_fiber"] = lambda: (
            self.fiber_mask if self.fiber_mask is not None
            else np.zeros(len(self.n), dtype=bool)
        )
        # The comparative functions. Each takes the set to compare within as an
        # argument rather than reading the current focus, because a rank over the
        # focus is circular: the focus is what the rule computes. See
        # rank_within.
        ns["rank_in"] = self.rank_within
        ns["local_max"] = lambda v, p: self.local_extremum(v, p, want_max=True)
        ns["local_min"] = lambda v, p: self.local_extremum(v, p, want_max=False)
        ns["next_gap"] = self.next_gap
        for name, col in self.user_columns.items():
            ns[name] = col
        return ns

    def evaluate_rule(self, text):
        import ast

        text = (text or "").strip()
        if not text:
            return np.zeros(len(self.n), dtype=bool)
        key = (text, self._rule_epoch)
        if key in self._expr_cache:
            return self._expr_cache[key]
        ns = self.rule_namespace()
        try:
            tree = ast.parse(text, mode="eval")
            tree = self._transform(tree)
            ast.fix_missing_locations(tree)
            result = eval(compile(tree, "<rule>", "eval"), dict(RULE_NAMESPACE), ns)
        except Exception:
            return None
        # filled(False) before asarray, because asarray on a MaskedArray DROPS
        # the mask and hands back the underlying data -- every absent row would
        # then read as whatever filler the column carried. Filling False is the
        # only safe default: an absent value satisfies no condition, including
        # the negation of one.
        arr = np.asarray(np.ma.filled(result, False))
        if arr.dtype == bool:
            mask = arr
        elif np.issubdtype(arr.dtype, np.number):
            mask = (arr != 0).astype(bool)
        else:
            return None
        mask = np.broadcast_to(mask, (len(self.n),)).copy()
        self._expr_cache[key] = mask
        return mask

    def axis_keys(self):
        """(x, y, z) effective axis keys: per-axis override, or preset key."""
        cols = PRESETS[self.preset_idx][0]
        return tuple(o if o is not None else c
                     for o, c in zip(self.axis_overrides, cols))

    def numeric_axis_fields(self):
        """Every carrier field an axis may be overridden with, sorted.

        A one-dimensional numeric column aligned to the carrier. Factorization,
        K_exact and the CSR-like leftovers are excluded by dtype; anything else
        numeric can stand on an axis.
        """
        n = len(self.n)
        out = []
        for key, val in self.data.items():
            arr = np.asarray(val)
            if arr.ndim == 1 and arr.size == n and arr.dtype.kind in "iuf":
                out.append(key)
        return sorted(out)

    def set_axis_override(self, idx, key):
        """Replace one axis of the active preset with a numeric carrier field.

        `idx` is the axis position (0=x, 1=y, 2=z). `key` may be None to go
        back to the preset's own column for that axis. Does not touch the rule
        epoch -- changing what is *plotted* selects nothing.
        """
        i = int(idx)
        if not 0 <= i < 3:
            raise ValueError("axis index must be 0, 1 or 2")
        if key is None:
            self.axis_overrides[i] = None
            return
        key = str(key)
        if key not in self.numeric_axis_fields():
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
        labs = PRESETS[self.preset_idx][1]
        return tuple(o if o is not None else lab
                     for o, lab in zip(self.axis_overrides, labs))

    def preset_count(self):
        """How many view presets exist (the number keys are 1..this)."""
        return len(PRESETS)

    def preset_labels_list(self):
        """Labels of every preset, for the mode buttons' tooltips."""
        return [tuple(labs) for _cols, labs, _opts in PRESETS]

    def preset_name(self, idx=None):
        """The canonical name of one preset: the coordinate system's own name.

        This is the single source for the name. The bar's mode buttons render
        it rather than an index, so a reader sees "Moment-Fibre" instead of
        having to count to a preset, and the prose here, the tooltips and the
        tests all name the same thing instead of three sets of words drifting.
        """
        i = self.preset_idx if idx is None else int(idx)
        return PRESETS[i][2].get("name") or "Mode %d" % (i + 1)

    def preset_names(self):
        """Canonical name of every preset, in order, for the mode buttons."""
        return [self.preset_name(i) for i in range(len(PRESETS))]

    def preset_options(self):
        """Per-preset behaviour flags, e.g. intrinsic / omega colouring."""
        return PRESETS[self.preset_idx][2]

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

    # The two prime-factor counts, which differ only in whether repeats count.
    # Omega is the sum of the exponents -- every prime counted once per power,
    # so 8 = 2^3, 12 = 2^2*3 and 30 = 2*3*5 are all Omega = 3. omega is the
    # number of distinct primes, so those same three are omega 1, 2 and 3. They
    # agree exactly on the squarefree n and disagree on 39% of a typical
    # carrier, which is why this is a choice and not a detail.
    COLOR_COUNTS = ("Omega", "omega")

    def color_count_key(self):
        """Which prime-factor count the colour ramp is built over.

        Deliberately not an axis setting. The z axis keeps whatever the current
        preset says -- in the Separation preset that is Omega -- so in that
        preset height and colour can legitimately encode different counts. The
        axis is labelled, so it reads, but it is worth knowing before switching.
        """
        return self.color_count

    def set_color_count(self, key):
        """Choose the count the colour ramp encodes. Omega is the default.

        Does not touch the rule epoch, and that is the whole care here: this is
        how points are painted, not what is selected. Bumping the epoch would
        invalidate every cached mask and rebuild the focus for a change that
        cannot alter it, and a colour switch that appeared to change the filter
        would be worse than useless.
        """
        key = str(key).strip()
        if key not in self.COLOR_COUNTS:
            raise ValueError("color count %r: expected one of %s"
                             % (key, ", ".join(self.COLOR_COUNTS)))
        if key != self.color_count:
            self.color_count = key
            return True
        return False

    def color_count_max(self):
        """Highest value the chosen count reaches, i.e. the ramp's extent.

        Not the axis extent and not omega_range/w_max: those drive the level
        pickers, and this drives only how many colours the ramp has.
        """
        return int(self.data[self.color_count_key()].max())

    def toggle_color_count(self):
        """Flip between the two counts and report the new one."""
        other = "omega" if self.color_count == "Omega" else "Omega"
        self.set_color_count(other)
        return other

    def _parse_fibres(self):
        """The carrier's flattened factorization as CSR (offsets, primes, exps).

        Built by the loader, which deserialises the on-disk strings once at
        load; this accessor only holds that cached CSR and rebuilds it from the
        merged factorization strings after a merge. Returned as CSR (offsets
        into one flat prime/exponent pair list) rather than a dict per row, so
        a 100k-row carrier stays a few MB of numpy instead of 100k python
        objects.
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

        The four modes are the set_fibre ones -- contains, starts, ends, ray --
        asked of the CSR instead of through a named set, so the rule language
        can reach the same question one-shot: ``fibre('2^2 3^2', 'starts')``.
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
        """Float64 array for one axis key: a carrier field, verbatim.

        Every axis key is a column now -- M1 and M2 are stored, Omega is read
        under its own name and the separator view's x is M1 -- so there is no
        synthesis to dispatch on; the only special case left is K, whose closure
        kept the eager-conversion cost away from the keys that never use it.
        """
        d = self.data

        def k():
            return np.asarray(d["K"], dtype=np.float64)

        if key == "K":
            return k()
        return np.asarray(d[key], dtype=np.float64)

    def set_preset(self, idx):
        idx = int(idx)
        self.preset_idx = max(0, min(len(PRESETS) - 1, idx))
        # A preset names its own axes; an override from a previous mode must
        # not leak across the switch and silently plot tau where M2 was asked
        # for.
        self.axis_overrides = [None, None, None]

    def coordinates(self):
        return np.column_stack([self.axis_column(c) for c in self.axis_keys()])
