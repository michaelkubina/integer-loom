"""Filter engine for the K(n) Explorer.

Holds boolean mask layers over the loaded dataset. The fifteen default
classes are defined from the loader flags. Visibility toggles and the
divisibility filter are applied with inexpensive boolean ops; the custom
expression filters are evaluated lazily and cached per text input.
"""

from __future__ import annotations

import ast
import re

import numpy as np


def _int_list(values):
    """Ascending, comma-separated integers, for a literal in a rule.

    The trailing comma on a one-element list is load-bearing, not style: `in (3)`
    parses as a parenthesised integer, so the AST carries a Constant rather than
    a Tuple, `3 in 3` is evaluated verbatim and raises "argument of type 'int' is
    not iterable". `in (3,)` is a real one-tuple and the rewrite to `isin` fires.
    """
    got = sorted(int(v) for v in values)
    return ", ".join(str(v) for v in got) + ("," if len(got) == 1 else "")


def _plain_list(values):
    """Ascending, comma-separated integers, for display only."""
    return ", ".join(str(int(v)) for v in sorted(values))


def class_var(name):
    """A safe Python identifier for a class name, usable inside a rule.

    The 15 class names are display strings ("Square-free Composites"), so they
    cannot go into the rule namespace verbatim. Prefixing rather than sanitising
    alone keeps them from colliding with the column names a user can already
    type -- K, n, Omega, omega, sigma and the rest are all bare identifiers, and
    a class called "General Composites" must not shadow one of them.
    """
    return "class_" + re.sub(r"\W+", "_", name).strip("_")


def _wraps_a_search(node):
    """True if `node` is itself a filter()/highlight() call."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in ("filter", "highlight"))


def _wrapping_name(node):
    return node.func.id if _wraps_a_search(node) else "?"


# Named filters, called with parentheses: `semiprime()` is this macro, `semiprime`
# is not a thing at all. The parentheses are the whole disambiguation, and they
# are free -- the language had no call syntax before this, so `prime()` parsed as
# an unknown name and returned None rather than colliding with anything.
#
# Each body was checked against the class it stands in for, on the 100k carrier.
# Where a body is written as a relation rather than reusing the flag column, that
# is because the column is the same claim stated once already:
#
#   prime()             K == 0                 9592   == Primes
#   prime_power()       omega == 1 and K != 0   108   == Prime Powers
#   semiprime()         Omega == 2             23378  == Semiprimes
#   squarefree()        omega == Omega         60793  == is_squarefree
#   perfect()           sigma == 2 * n             4   == Perfect Numbers
#   abundant()          sigma > 2 * n          24795  == Abundant Numbers
#   deficient()         sigma < 2 * n          75200  == Deficient Numbers
#   general_composite() K != 0                90407  == General Composites
#
# Two bodies that were tried and are wrong, recorded so they are not re-adopted:
#
#   'Omega == 2 and omega == 2' for semiprime -- `omega == 2` demands two
#   DISTINCT primes, so it drops the 65 prime squares (4, 9, 25, ...).
#   'omega == 1 and not prime()' for prime_power -- the same thing spelled the
#   other way round, and `K != 0` is the negation of the class's own definition.
#
# `squarefree()` is the FLAG (60793), which includes the primes, not the
# Square-free Composites class (51201) which excluded them. The composite-only
# form is not a macro: `squarefree() and not prime()` says it in one line, and a
# named filter for it would be a checkbox with extra syntax.
DEFAULT_MACROS = {
    "prime": "K == 0",
    "prime_power": "omega == 1 and K != 0",
    "semiprime": "Omega == 2",
    "squarefree": "omega == Omega",
    "perfect": "sigma == 2 * n",
    "abundant": "sigma > 2 * n",
    "deficient": "sigma < 2 * n",
    "general_composite": "K != 0",
}

# One list, for both phases of ENGINE_TASK.md: a macro may not take a name here
# (phase 1), and a user-defined column may not either (phase 2). Deriving it
# beats keeping it, so the column and class halves are computed from the engine
# and only the language's own function names are written down here.
RESERVED_RULE_NAMES = frozenset((
    "isin", "in_series", "in_fibre", "in_fiber",
    "rank_in", "local_max", "local_min", "next_gap",
    "len", "abs", "min", "max", "sum", "float", "int",
))

DEFAULT_CLASSES = [
    ("Primes", lambda d: d["is_prime"]),
    ("Prime Powers", lambda d: (~d["is_prime"]) & d["is_prime_power"]),
    ("Semiprimes", lambda d: d["is_semiprime"]),
    ("Square-free Composites", lambda d: d["is_squarefree"] & (~d["is_prime"])),
    ("Carmichael Numbers", lambda d: d["is_carmichael"]),
    ("Lucas PRPs", lambda d: d["is_lucas_prp"]),
    ("Perfect Numbers", lambda d: d["is_perfect"]),
    ("Abundant Numbers", lambda d: d["is_abundant"]),
    ("Deficient Numbers", lambda d: d["is_deficient"]),
    ("Twin Primes", lambda d: d["is_twin_prime"]),
    ("Cousin Primes", lambda d: d["is_cousin_prime"]),
    ("Sexy Primes", lambda d: d["is_sexy_prime"]),
    ("Fibonacci Numbers", lambda d: d["is_fibonacci"]),
    ("Lucas Numbers", lambda d: d["is_lucas"]),
    ("General Composites", lambda d: (~d["is_prime"]) & (d["n"] > 1)),
]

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
# There are exactly two modes and no size-scale control. Both are logarithmic in
# x, and that is the whole reason the scale control is gone: mode 1's x is M1,
# which is ln n by definition, and mode 2's x is ln n written out. A control
# that could put a linear n back on an axis would have had nothing to act on
# without undoing the mode it was there to serve.
#
# Preset 0 is the Moment-Fibre projection, (X, Y, Z) = (M1, K, M2) with
# M_k(n) = sum_i e_i (ln p_i)^k over the exact factorization n = prod p_i^e_i.
# It is the default. Its options mark it intrinsic: its coordinates are the raw
# moment values, with no offset, no rescaling and no jitter, and nothing in the
# UI may re-express them. The view transform is affine with one shared
# denominator, so it cannot separate anything the moments themselves do not.
# That is also why it gets the richer hover: its axes are moments, so the
# point readout leads with the whole exact fibre.
#
# Note that M1 = ln n is injective, so this projection has no interior
# collisions at all: no two distinct integers can share an x. That is forced by
# the identity, not by a property of the dataset. A projection meant to show
# real collisions has to leave M1 off the axes -- K(n) alone does collide,
# heavily, which is what mode 1 is for.
#
# Preset 1 is the separation view, (ln n, K, Omega): y is raw K, so each
# big-Omega layer is a clean sheet and the K stratification stays readable,
# with the primes on the K = 0 ray. Its x is ln n, the same number as mode 0's
# M1, so the two modes are directly comparable in x and differ only in z.
# Toggled live with the number keys 1..2.
PRESETS = [
    # The intrinsic view, so its Y is raw K(n) and nothing may re-express it:
    # K is the statistic itself, with no re-parameterisation applied by any
    # control. That is why the key is just "K".
    (("M1", "K", "M2"), ("M1", "K(n)", "M2"),
     {"name": "Moment-Fibre", "intrinsic": True,
      "color": "omega", "symbol": "class"}),
    (("log_n", "K", "Omega"), ("ln n", "K(n)", "Omega"),
     {"name": "Separation"}),
]

# How many logarithmic moments to carry. M1 and M2 are the two the geometry
# uses -- M1 is the x axis of the default view, M2 its z -- and M3 was carried
# for a projection that never arrived. It is gone rather than left computed: a
# moment nothing reads is a per-hover bincount and a key the inspector has to
# decide whether to show.
MOMENT_ORDERS = 2


def parse_factorization(text, allow_braces=False):
    """Exact arithmetic fibre of one n, as a list of (prime, exponent) pairs.

    The dataset writes factorizations as ``2^1*3^1`` but ``·`` and a bare
    ``p`` (meaning p^1) also occur, and the loader falls back to the decimal
    n for a prime. Raises ValueError on anything else rather than silently
    dropping a prime, because a dropped factor would quietly corrupt every
    moment downstream.

    `allow_braces` additionally accepts the shapes a person types into a
    field -- ``{2^1, 3^1}``, ``2, 3, 5``, ``2 3 5`` -- by treating ``{``,
    ``}``, ``,`` and whitespace as separators. It is off by default because
    the dataset's own strings never contain them, and a permissive parser on a
    path that feeds the moments would quietly accept a typo as a different n.
    Two things are rejected in both modes because a fibre is a *set* of pairs:
    a repeated prime (which would silently multiply two exponents) and a
    non-positive prime or exponent.
    """
    raw = str(text).strip()
    if not raw:
        raise ValueError("empty factorization")
    if allow_braces:
        raw = (raw.replace("{", " ").replace("}", " ")
                  .replace(",", " ").replace("\n", " ").replace("\t", " "))
        # Every remaining separator collapses to the middot the loop splits on,
        # so the brace and the star spellings share one code path.
        raw = " ".join(t for t in raw.split() if t)
        raw = raw.replace(" ", "\xb7")
    pairs = []
    seen = set()
    for token in raw.replace("*", "\xb7").replace("\xc2\xb7", "\xb7").split("\xb7"):
        token = token.strip()
        if not token:
            continue
        if "^" in token:
            base, _, exp = token.partition("^")
            p, e = int(base), int(exp)
        else:
            p, e = int(token), 1
        if p == 0:
            # 1 is skipped (n = 1 carries no prime mass and appears in the
            # dataset's own strings), but 0 is never legitimate in a fibre and
            # silently dropping it would turn a typo into a different number:
            # {0, 3} would quietly become the fibre of 3.
            raise ValueError("0 is not a prime: %r" % token)
        if p < 0:
            raise ValueError("prime must be positive: %r" % token)
        if p < 2:
            # n = 1 (or a stray 1): no prime mass, so it contributes nothing.
            continue
        if e < 1:
            raise ValueError("exponent must be positive: %r" % token)
        if p in seen:
            raise ValueError("prime %d appears twice: a fibre is a set of pairs" % p)
        seen.add(p)
        pairs.append((p, e))
    if not pairs:
        raise ValueError("no usable prime factors in %r" % str(text))
    pairs.sort()
    return pairs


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


class FilterEngine:
    def __init__(self, data, classes=None):
        self.data = data
        self.n = data["n"]
        self._classes = list(classes if classes is not None else DEFAULT_CLASSES)
        self.masks = {}
        self.visible = {}
        self.colors = {}
        for name, fn in self._classes:
            self.masks[name] = np.asarray(fn(data), dtype=bool)
            self.visible[name] = True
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
        self.omega_range = int(data["Z"].max())
        self.w_max = int(data["omega"].max())
        self.omega_layers = set(range(1, self.omega_range + 1))
        # Small-omega (distinct prime factors) sub-layers. Same shape and
        # semantics as omega_layers but keyed on data["omega"], so the two are
        # independent: hiding Omega=7 does not hide every omega=3 point.
        self.omega_sub_layers = set(range(1, self.w_max + 1))
        self.mod_m = 0
        self.mod_a = 0
        self.div_d = 0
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
        self.macros = dict(DEFAULT_MACROS)
        self._forget_carrier_caches()
        # Row index by n, for membership tests that have to be exact. A ray is
        # a short list of specific integers, so isin over the whole carrier is
        # both slower and less clear than a dict lookup per term.
        self._n_index = {int(v): i for i, v in enumerate(self.n)}

    def set_omega_layers(self, layers):
        self.omega_layers = set(int(z) for z in layers)

    def set_omega_sub_layers(self, layers):
        self.omega_sub_layers = set(int(w) for w in layers)

    def set_divisibility(self, mod_m=0, mod_a=0, div_d=0):
        self.mod_m = int(mod_m)
        self.mod_a = int(mod_a)
        self.div_d = int(div_d)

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
        self._rebuild_masks()
        self.n_min = int(self.n.min())
        self.n_max = int(self.n.max())
        new_max = int(self.data["Z"].max())
        if new_max > self.omega_range:
            self.omega_layers |= set(range(self.omega_range + 1, new_max + 1))
            self.omega_range = new_max
        prev_w = self.w_max
        self.w_max = int(self.data["omega"].max())
        if self.w_max > prev_w:
            self.omega_sub_layers |= set(range(prev_w + 1, self.w_max + 1))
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
        self._moment_cache = None
        self._fibre_cache = None
        self._extremes_cache = None

    def _rebuild_masks(self):
        for name, fn in self._classes:
            self.masks[name] = np.asarray(fn(self.data), dtype=bool)
        self._bump_rule_epoch()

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

    def toggle(self, name):
        if name in self.visible:
            self.visible[name] = not self.visible[name]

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
        return (RESERVED_RULE_NAMES
                | {class_var(nm) for nm, _fn in self._classes}
                | set(self.rule_namespace()))

    def define_macro(self, name, body):
        """Register a named filter. Raises ValueError on a reserved or bad name.

        Returns True so a caller can report the rejection as a message rather
        than an exception crossing a Qt slot.
        """
        name = (name or "").strip()
        if not name or not name.isidentifier() or name in self.reserved_rule_names():
            raise ValueError("%r is not available as a macro name" % (name or ""))
        try:
            import ast

            ast.parse((body or "").strip(), mode="eval")
        except SyntaxError:
            raise ValueError("macro %r body is not an expression" % name)
        self.macros[name] = body.strip()
        self._bump_rule_epoch()
        return True

    def remove_macro(self, name):
        """Drop a user macro. A default cannot be removed, only redefined."""
        if name in DEFAULT_MACROS:
            raise ValueError("%r is a default macro; redefine it instead" % name)
        if name in self.macros:
            del self.macros[name]
            self._bump_rule_epoch()
            return True
        return False

    def macro_names(self):
        return sorted(self.macros)

    def macro_body(self, name):
        """The expression behind a macro, or None if there is no such macro."""
        return self.macros.get(name)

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

        Everything the UI can filter by is a term here, so there is a single
        mask, a single cache key, and a single string a user can read, copy or
        save. The dedicated controls are not separate filters that happen to
        agree with this language -- they are fragments of it, which is why the
        language could always express them (``Omega == 2``,
        ``n % 4 in (1, 3)``, ``is_carmichael``, ``in_series('giuga')``) and why
        keeping six controls for it was duplication rather than convenience.

        Two kinds of term, and the split is forced rather than stylistic:

        * *Which integers* -- classes, series, the K-fibre -- union together.
          The 15 classes overlap (mean 2.9 per point, up to 7), so ANDing any
          two of them would usually be the empty set. Classes and series are
          alternative answers to "which integers", so they are alternatives.
        * *Which integers qualify* -- the Omega and omega level pickers,
          divisibility, and the free-text field -- AND together. These are
          predicates on n, and a point must satisfy all of them.

        Two different things are called "empty" here, and they mean opposite
        things, because they are different kinds of widget:

        * A *group* with nothing ticked -- no class, no level -- contributes no
          term. Untick a level and you have stopped filtering on it. Ticking
          every level of every group is the neutral state and is what the UI
          opens in.
        * Nothing ticked *anywhere*, and nothing typed, is an empty selection,
          and an empty selection selects nothing. It is written as a real
          expression, `isin(n, ())`, so it goes through the same evaluator as
          everything else rather than as a special case in the mask.

        The distinction matters because "untick everything" has to mean
        "show me nothing", not "show me everything": a checkbox you unticked is
        a thing you removed from the selection, and a selection with nothing in
        it has nothing to show. Treating it as "no filter" instead made the
        None button show the entire cloud.

        Returns None only when the whole expression is absent, which cannot
        happen now -- see above -- so callers always get a real expression.
        """
        point = []
        for name, _fn in self._classes:
            if self.visible.get(name, False):
                point.append(class_var(name))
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

        # A level picker with every level ticked is not a filter, so it adds no
        # term: the composed expression then shows only what was narrowed.
        all_omega = set(range(1, self.omega_range + 1))
        if self.omega_layers and self.omega_layers != all_omega:
            parts.append("Omega in (%s)" % _int_list(self.omega_layers))
        all_sub = set(range(1, self.w_max + 1))
        if self.omega_sub_layers and self.omega_sub_layers != all_sub:
            parts.append("omega in (%s)" % _int_list(self.omega_sub_layers))
        if self.mod_m >= 2:
            parts.append("(n %% %d == %d)" % (self.mod_m, self.mod_a))
        if self.div_d >= 2:
            parts.append("(n %% %d == 0)" % self.div_d)
        # Only the FILTER half composes here. The highlight half is a second
        # mask and must not reach this expression: ANDing it in would delete
        # every point it failed to mark, which is the opposite of marking them.
        rule_filter, _hi, _err = self.split_rule_text()
        if rule_filter:
            parts.append("(" + rule_filter + ")")

        if not parts:
            return "isin(n, ())"
        return " and ".join(parts)

    def focus_mask(self):
        """The one mask every consumer should use, or None if the rule is bad.

        None means the free text did not parse. The window then keeps the last
        good focus on screen and says "invalid rule" rather than blanking the
        view, which is what it did when only the rule bar existed.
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

        The canonical expression lists every ticked class by name, which at the
        neutral state is all fifteen and is unreadable in a status line. This
        collapses the untouched case to a count and leaves the parts the user
        actually changed spelled out, so what is on screen can be read without
        counting identifiers. It is a description, not a second source of truth:
        focus_expression() remains the thing that is evaluated and saved.
        """
        groups = []
        on = [n for n, _ in self._classes if self.visible.get(n, False)]
        all_on = len(on) == len(self._classes)
        sets = []
        if all_on:
            sets.append("all %d classes" % len(on))
        elif on:
            shown = ", ".join(on[:4]) + (", +%d" % (len(on) - 4) if len(on) > 4 else "")
            sets.append("{%s}" % shown)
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

        all_omega = set(range(1, self.omega_range + 1))
        if self.omega_layers and self.omega_layers != all_omega:
            got = sorted(self.omega_layers)
            groups.append("Omega in {%s}" % (_plain_list(got) if len(got) <= 6
                                             else "%s..%s" % (got[0], got[-1])))
        all_sub = set(range(1, self.w_max + 1))
        if self.omega_sub_layers and self.omega_sub_layers != all_sub:
            got = sorted(self.omega_sub_layers)
            groups.append("omega in {%s}" % (_plain_list(got) if len(got) <= 6
                                             else "%s..%d" % (got[0], got[-1])))
        if self.mod_m >= 2:
            groups.append("n = %d mod %d" % (self.mod_a, self.mod_m))
        if self.div_d >= 2:
            groups.append("%d | n" % self.div_d)
        rule = self.rule_text
        if not groups and not rule:
            return "nothing selected", ""
        return "  and  ".join(groups), rule

    def focus_channels(self, focus):
        """(ids, descriptors): exactly one accent channel per focused point.

        ids is 0 for "not focused" and 1..len(descriptors) otherwise, so a point
        is drawn once, in one colour, at one size. The priority is deliberate,
        most specific claim first:

        1. the K-fibre -- a collision set is a specific claim about these n;
        2. a series -- a set the user named and supplied;
        3. a class -- the ambient arithmetic identity of the point;
        4. neutral -- matched by conditions alone, e.g. a bare free-text query.

        Conditions never earn a channel. Every focused point has satisfied the
        free text by construction, so treating the free text as a channel would
        make typing any rule flatten every class colour to one -- which is
        precisely the ambient map the class colours exist to carry.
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
        for name, _fn in self._classes:
            if self.visible.get(name, False):
                claim(self.masks[name], "class:%s" % name, name)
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
        had to be done outside the engine. `rank_in(K, is_semiprime, True) < 10`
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
            "Omega": d["Z"].astype(np.int64),
            "omega": d["omega"],
            "log_n": d["log_n"],
            "is_prime": d["is_prime"],
            "is_semiprime": d["is_semiprime"],
            "is_squarefree": d["is_squarefree"],
            "is_carmichael": d["is_carmichael"],
            "is_lucas_prp": d["is_lucas_prp"],
        }
        for key in (
            "K_exact", "is_prime_power", "is_powerful",
            "is_perfect", "is_abundant", "is_deficient",
            "is_twin_prime", "is_cousin_prime", "is_sexy_prime",
            "is_fibonacci", "is_lucas",
            "sigma", "phi", "tau", "rad", "n_over_rad",
            "phi_over_n", "sigma_over_n", "exponent_variance",
            "max_exponent", "sum_exponents", "number_of_prime_power_factors",
            "arithmetic_class",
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
        # Every class is a rule identifier, so the composed expression can
        # select classes by name and the class checkboxes need no side channel.
        for name, _fn in self._classes:
            ns[class_var(name)] = self.masks[name]
        ns["in_series"] = lambda series_name: np.isin(
            d["n"], self.series[series_name]
        )
        ns["in_fibre"] = lambda nm: self.fibre_mask(nm)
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
        for series_name, series_arr in self.series.items():
            if series_name.isidentifier() and series_name not in ns:
                ns[series_name] = np.isin(d["n"], series_arr)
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
        arr = np.asarray(result)
        if arr.dtype == bool:
            mask = arr
        elif np.issubdtype(arr.dtype, np.number):
            mask = (arr != 0).astype(bool)
        else:
            return None
        mask = np.broadcast_to(mask, (len(self.n),)).copy()
        self._expr_cache[key] = mask
        return mask

    def preset_columns(self):
        """The (x, y, z) axis keys of the active view preset."""
        return PRESETS[self.preset_idx][0]

    def preset_labels(self):
        """(x, y, z) display labels of the active preset, for the 3D axes.

        Literal, with no substitution: both modes are logarithmic in x by
        construction, so there is no live scale whose name they would have to
        pick up.
        """
        return tuple(PRESETS[self.preset_idx][1])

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
        """How points are coloured: the Omega ramp, or the per-class colours.

        The Omega ramp is the base scheme, for both presets. It reads as one
        thing across the whole cloud rather than as 15 unrelated accents, and
        it was already in force in the default view, so it is the scheme the
        eye was trained on. A preset can still ask for "class", which is what
        keeps the per-class colours reachable instead of deleted.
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

    def preset_symbol_scheme(self):
        """How points are symbol-coded: "class" or a single symbol."""
        return self.preset_options().get("symbol", "none")

    def _parse_fibres(self):
        """Flatten every factorization into (row, prime, exponent) triples.

        Cached because it is a full pass over every row's factorization string
        and the intrinsic view needs it on every scale change. Returned as CSR
        (offsets into one flat prime/exponent pair list) rather than a dict per
        row, so a 100k-row carrier stays a few MB of numpy instead of 100k
        python objects.
        """
        if self._fibre_cache is not None:
            return self._fibre_cache
        import numpy as _np

        texts = self.data["factorization"]
        offsets = _np.zeros(len(texts) + 1, dtype=_np.int64)
        primes, exps = [], []
        for i, text in enumerate(texts):
            pairs = parse_factorization(text)
            for p, e in pairs:
                primes.append(p)
                exps.append(e)
            offsets[i + 1] = len(primes)
        cache = (
            offsets,
            _np.asarray(primes, dtype=_np.int64),
            _np.asarray(exps, dtype=_np.float64),
        )
        self._fibre_cache = cache
        return cache

    def fibre_pairs(self, idx):
        """The exact arithmetic fibre F(n) = {(p_i, e_i)} of one row.

        The moments are a lossy projection of this; the point of exposing it is
        that the projection cannot be inverted, so the exact factorization has
        to stay reachable.
        """
        offsets, primes, exps = self._parse_fibres()
        i = int(idx)
        lo, hi = int(offsets[i]), int(offsets[i + 1])
        return [(int(primes[k]), int(exps[k])) for k in range(lo, hi)]

    def moments(self):
        """(M1, M2) with M_k(n) = sum_i e_i (ln p_i)^k.

        M1 = ln n exactly, by construction: sum_i e_i ln p_i = ln prod p_i^e_i.
        That identity is the default view's x axis and is asserted in the
        selftest rather than assumed here.

        Returned as a list of float64 arrays, index M_k at k-1.
        """
        if self._moment_cache is not None:
            return self._moment_cache
        import numpy as _np

        offsets, primes, exps = self._parse_fibres()
        rows = _np.repeat(
            _np.arange(len(offsets) - 1, dtype=_np.int64),
            _np.diff(offsets),
        )
        ln_p = _np.log(primes.astype(_np.float64))
        n_rows = len(offsets) - 1
        out = []
        for k in range(1, MOMENT_ORDERS + 1):
            weight = exps * (ln_p ** k)
            # bincount over row ids accumulates the per-factor contributions.
            out.append(_np.bincount(rows, weights=weight, minlength=n_rows))
        self._moment_cache = out
        return out

    def moment_column(self, key):
        """M1 / M2 as an axis column, indexed 1..MOMENT_ORDERS."""
        order = int(key[1:])
        if order < 1 or order > MOMENT_ORDERS:
            raise KeyError("no moment %r" % key)
        return self.moments()[order - 1]

    def axis_column(self, key):
        """Numeric array for one axis key, honouring the live toggles."""
        d = self.data

        def k():
            # Raw K(n). Resolved through a closure rather than hoisted to the
            # top of the method: most keys never need it, and this array is
            # one element per point, so converting it eagerly would cost a
            # full copy on every axis_column("log_n") or axis_column("omega").
            return np.asarray(d["K"], dtype=np.float64)

        if key == "K":
            return k()
        if key in ("M1", "M2"):
            return self.moment_column(key)
        if key == "log_n":
            # The separation view's x. This is ln n, the same number as M1, and
            # it is a *different key* only so the two views can name the same
            # quantity differently: the Moment-Fibre view's x is the first
            # moment of the fibre, and the identity M1 = ln n is what makes that
            # view injective, so there it is called M1. The separation view's
            # triple is (ln n, K, Omega) -- a size axis, the statistic, and a
            # count -- and calling its x M1 would import a moment framing that
            # view is not about. Key and label are separate, so the naming
            # choice needs no second computation.
            #
            # The two arrays are equal to ln n, not to each other bit-for-bit:
            # M1 is a summation (bincount of e_i * ln p_i) and this column is
            # np.log(n), so they differ by up to 1 ulp -- measured 1.8e-15
            # absolute, 2.2e-16 relative, on 19694 of 99999 rows. That is
            # unobservable in practice: picking projects to pixels and takes
            # the nearest within 14px, and 1 ulp of x moves a projected point
            # by ~3e-13px. Asserted in the selftest so a change to either route
            # is caught rather than assumed.
            return d["log_n"].astype(np.float64)
        if key == "omega":
            return d["omega"].astype(np.float64)
        if key == "Omega":
            return d["Z"].astype(np.float64)
        return np.asarray(d[key], dtype=np.float64)

    def set_preset(self, idx):
        idx = int(idx)
        self.preset_idx = max(0, min(len(PRESETS) - 1, idx))

    def coordinates(self):
        cols, _labs, _opts = PRESETS[self.preset_idx]
        return np.column_stack([self.axis_column(c) for c in cols])
