"""Dataset loader for the K(n) Explorer engine.

Loads spectral_geometry_dataset.csv, maps the real schema onto the engine's
expected columns, computes silently missing flags (is_carmichael,
is_lucas_prp) on the fly with sympy, and pre-computes the spatial axes
X = n or log(n), Y = K(n), Z = Omega(n) as plain numpy arrays (fast to pass
directly into VisPy Markers and the filter engine).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

EXPECTED = ["n", "K", "Omega", "omega"]
COLUMN_ALIASES = {
    "K": ["K_float", "K", "K(n)"],
    "factorization": ["prime_factorization", "factorization"],
}


class DatasetError(RuntimeError):
    pass


def _resolve_column(cols, names):
    for name in names:
        if name in cols:
            return name
    return None


def _factor_extreme(factorization, want_largest):
    """Largest / smallest prime in each factorization string.

    Handles the shapes the dataset emits -- ``2·3·5``, ``2^2·3``, and bare
    integers for primes -- and returns 1 for the (unused) value of 1.
    """
    out = np.ones(len(factorization), dtype=np.int64)
    for i, text in enumerate(factorization):
        best = 0
        for token in str(text).replace("*", "·").split("·"):
            token = token.strip()
            if not token:
                continue
            base = token.split("^")[0]
            try:
                p = int(base)
            except ValueError:
                continue
            if p > 1 and (p > best if want_largest else best == 0 or p < best):
                best = p
        out[i] = best if best > 1 else 1
    return out


def _sigma_table(m):
    """sigma(k) = sum of divisors for every k <= m (divisor-iteration sieve)."""
    s = np.zeros(m + 1, dtype=np.int64)
    for d in range(1, m + 1):
        s[d::d] += d
    return s


def _fibonacci(m):
    seq = []
    a, b = 1, 2
    while a <= m:
        seq.append(a)
        a, b = b, a + b
    return np.asarray(seq, dtype=np.int64)


def _lucas(m):
    seq = []
    a, b = 1, 3
    while a <= m:
        seq.append(a)
        a, b = b, a + b
    return np.asarray(seq, dtype=np.int64)


def load_dataset(path=None):
    """Load the CSV, map aliases, compute missing flags, labels and axes.

    Returns a dict with numpy arrays: n, K, K_exact, Omega, omega, log_n, X,
    Y, Z, factorization (list of str), and n_rows, plus the boolean flags
    is_prime / is_semiprime / is_squarefree / is_prime_power / is_carmichael /
    is_lucas_prp / is_perfect / is_abundant / is_deficient / is_twin_prime /
    is_cousin_prime / is_sexy_prime / is_fibonacci / is_lucas, and (when the
    CSV provides them) sigma / phi / tau / rad / n_over_rad / phi_over_n /
    sigma_over_n / exponent_variance / max_exponent / sum_exponents /
    number_of_prime_power_factors / is_powerful / arithmetic_class.
    """
    p = Path(path) if path is not None else DATASETS_DIR / "spectral_geometry_dataset_100k.csv"
    if not p.exists():
        raise DatasetError("dataset not found: %s" % p)
    df = pd.read_csv(p)

    cols = set(df.columns)

    def resolved(name):
        if name in COLUMN_ALIASES:
            return _resolve_column(cols, COLUMN_ALIASES[name])
        return _resolve_column(cols, [name])

    missing = [c for c in EXPECTED if resolved(c) is None]
    if missing:
        raise DatasetError("missing required columns: %s" % missing)

    out = {}

    ncol = _resolve_column(cols, ["n"])
    n = df[ncol].to_numpy(dtype=np.int64)
    out["n"] = n

    kcol = _resolve_column(cols, COLUMN_ALIASES["K"])
    out["K"] = df[kcol].to_numpy(dtype=np.float64)
    out["K_exact"] = df[kcol.replace("_float", "_exact")].to_numpy(
        dtype=object
    ) if (kcol.endswith("_float") and kcol.replace("_float", "_exact") in cols) else out["K"]

    out["Omega"] = df[_resolve_column(cols, ["Omega"])].to_numpy(dtype=np.int64)
    out["omega"] = df[_resolve_column(cols, ["omega"])].to_numpy(dtype=np.int64)

    def flag(candidates, compute):
        col = _resolve_column(cols, candidates)
        if col is not None:
            vals = df[col]
            if vals.dtype == object:
                vals = vals.map(lambda v: str(v).strip().lower() in ("true", "1", "yes"))
            arr = vals.to_numpy(dtype=bool)
            return arr
        return np.array([bool(compute(int(x))) for x in n], dtype=bool)

    out["is_prime"] = flag(["is_prime"], lambda x: False)
    out["is_semiprime"] = flag(["is_semiprime"], lambda x: False)
    out["is_squarefree"] = flag(["is_squarefree"], lambda x: False)
    out["is_prime_power"] = flag(["is_prime_power"], lambda x: False)

    from sympy.ntheory import is_carmichael
    from sympy.ntheory.primetest import is_lucas_prp

    out["is_carmichael"] = flag(["is_carmichael"], is_carmichael)
    out["is_lucas_prp"] = flag(["is_lucas_prp"], is_lucas_prp)

    def opt(name, dtype=None, fallback=None):
        col = _resolve_column(cols, [name])
        if col is None:
            return fallback
        vals = df[col]
        if dtype == bool and vals.dtype == object:
            vals = vals.map(lambda v: str(v).strip().lower() in ("true", "1", "yes"))
        return vals.to_numpy(dtype=dtype) if dtype is not None else vals.to_numpy(dtype=object)

    for key, dtype in (
        ("sigma", np.int64),
        ("phi", np.int64),
        ("tau", np.int64),
        ("rad", np.int64),
        ("n_over_rad", np.int64),
        ("max_exponent", np.int64),
        ("sum_exponents", np.int64),
        ("number_of_prime_power_factors", np.int64),
        ("phi_over_n", np.float64),
        ("sigma_over_n", np.float64),
        ("exponent_variance", np.float64),
        ("is_powerful", bool),
        ("largest_prime_factor", np.int64),
        ("smallest_prime_factor", np.int64),
        ("divisor_entropy", np.float64),
    ):
        val = opt(key, dtype)
        if val is not None:
            out[key] = val
    ac = opt("arithmetic_class")
    if ac is not None:
        out["arithmetic_class"] = ac.astype(object)

    sigma = out.get("sigma")
    if sigma is None:
        sigma = _sigma_table(int(n.max()))[n]
        out["sigma"] = sigma
    two_n = 2 * n
    out["is_perfect"] = sigma == two_n
    out["is_abundant"] = sigma > two_n
    out["is_deficient"] = sigma < two_n

    sieve_m = int(n.max()) + 7
    prime = np.ones(sieve_m + 1, dtype=bool)
    prime[:2] = False
    for i in range(2, int(sieve_m ** 0.5) + 1):
        if prime[i]:
            prime[i * i::i] = False
    is_p = out["is_prime"]
    out["is_twin_prime"] = is_p & prime[n + 2]
    out["is_cousin_prime"] = is_p & prime[n + 4]
    out["is_sexy_prime"] = is_p & prime[n + 6]
    out["is_fibonacci"] = np.isin(n, _fibonacci(sieve_m))
    out["is_lucas"] = np.isin(n, _lucas(sieve_m))

    fcol = _resolve_column(cols, COLUMN_ALIASES["factorization"])
    if fcol is not None:
        out["factorization"] = df[fcol].astype(str).tolist()
    else:
        out["factorization"] = [str(int(x)) for x in n]
    if "largest_prime_factor" not in out:
        out["largest_prime_factor"] = _factor_extreme(out["factorization"], True)
    if "smallest_prime_factor" not in out:
        out["smallest_prime_factor"] = _factor_extreme(out["factorization"], False)

    n_float = n.astype(np.float64)
    out["log_n"] = np.log(n_float)
    out["X"] = n_float
    out["X_log"] = np.log(n_float)
    out["Y"] = out["K"]
    out["Z"] = out["Omega"].astype(np.float64)
    out["n_rows"] = int(len(n))
    return out

# The folder the dataset picker reads. CSVs dropped in here are listed by name,
# so a dataset is picked rather than typed as a path.
DATASETS_DIR = Path(__file__).resolve().parent / "datasets"


def _row_count(path, chunk=1 << 20):
    """Rows in a CSV, by counting newlines. No parsing, no DataFrame.

    Counting bytes matters: the 1M set is 223 MB and reading it into pandas to
    find out how big it is would cost the whole point of listing it.
    """
    rows = 0
    last = b"\n"
    with open(path, "rb") as fh:
        while True:
            buf = fh.read(chunk)
            if not buf:
                break
            rows += buf.count(b"\n")
            last = buf[-1:]
    if last not in (b"\n", b""):
        rows += 1
    return max(0, rows - 1)          # less the header


def probe(path):
    """Describe a candidate dataset without loading it.

    Returns {name, path, rows, size_mb, ok, missing, n_max_known}. `ok` is
    whether the header carries every required column, checked against the same
    alias table load_dataset uses -- so the picker can say "this file is not a
    dataset" instead of letting a load fail five seconds in.

    `n_max_known` stays None: reading it would mean parsing the file, which is
    the expensive part this function exists to avoid.
    """
    p = Path(path)
    out = {
        "name": p.stem, "path": p, "rows": None, "size_mb": 0.0,
        "ok": False, "missing": [], "error": None,
    }
    try:
        out["size_mb"] = p.stat().st_size / (1 << 20)
        with open(p, "r", encoding="utf-8", errors="replace") as fh:
            header = fh.readline()
        if not header.strip():
            raise ValueError("the file is empty")
        cols = {c.strip() for c in header.strip().split(",")}
    except Exception as exc:
        out["error"] = "%s: %s" % (type(exc).__name__, exc)
        return out

    def resolved(name):
        if name in COLUMN_ALIASES:
            return _resolve_column(cols, COLUMN_ALIASES[name])
        return _resolve_column(cols, [name])

    out["missing"] = [c for c in EXPECTED if resolved(c) is None]
    out["ok"] = not out["missing"]
    try:
        out["rows"] = _row_count(p)
    except Exception as exc:
        out["error"] = "row count failed: %s" % exc
    return out


def list_datasets(directory=None):
    """Every CSV in the picker folder, described. A missing folder is empty."""
    d = Path(directory) if directory is not None else DATASETS_DIR
    if not d.is_dir():
        return []
    return [probe(p) for p in sorted(d.glob("*.csv")) if p.is_file()]


class UserDataError(RuntimeError):
    pass


# The folder user datasets are read from. Separate from DATASETS_DIR on purpose:
# probe() demands the whole carrier schema and would refuse an `n,field` file
# outright, so one folder cannot hold both shapes without teaching probe() to
# tell them apart. Split by location instead of by guessing from a header.
USERDATA_DIR = Path(__file__).resolve().parent / "userdata"


def list_userdata(directory=None):
    """Every .csv in the userdata folder, described but not loaded.

    Cheap: header and dtypes only, so a folder of large files can be listed.
    """
    d = Path(directory) if directory is not None else USERDATA_DIR
    if not d.is_dir():
        return []
    return [probe_userdata(p) for p in sorted(d.glob("*.csv")) if p.is_file()]


def probe_userdata(path):
    """Describe a candidate user dataset WITHOUT loading its values.

    Returns {name, path, ok, missing, columns, reason}. `ok` needs only `n` and
    one more column -- the opposite of probe(), which demands the whole carrier
    schema and would refuse a user file outright.

    Cheap on purpose: header and dtypes only, no row read. The userdata folder is
    scanned on every reload, and reading every row of every file to list it is the
    thing this exists to avoid.
    """
    p = Path(path)
    out = {"name": p.stem, "path": p, "ok": False, "missing": [],
           "columns": [], "reason": None}
    try:
        head = pd.read_csv(p, nrows=0)
    except Exception as exc:
        out["reason"] = "unreadable: %s: %s" % (type(exc).__name__, exc)
        return out
    cols = [c for c in head.columns if c != "n"]
    out["columns"] = cols
    if "n" not in head.columns:
        out["missing"] = ["n"]
    if not cols:
        out["missing"] = out["missing"] + ["(at least one field)"]
    out["ok"] = not out["missing"]
    return out


def load_userdata(path, carrier_n=None, reserved=()):
    """Read a user dataset into masked columns aligned onto the carrier.

    A user dataset is `n` plus one or more fields of any dtype pandas infers. It
    is keyed by `n`, and it is NOT a carrier: it may cover a sparse subset, and
    it may name integers the carrier does not carry.

    Alignment is a LOOKUP, never an append. An `n` the carrier lacks gets no
    value and is counted in `skipped`; it is never materialised through
    metrics_for, because computing K(n) for a ten-digit integer is expensive and
    the user asked for a filter column, not for new points. This is the whole
    reason user data cannot be `add_dataset`.

    Every column comes back as a MaskedArray over the carrier's rows, masked
    where the file said nothing. Missing must stay missing: a `False` reads as
    "the filter found nothing" rather than "the data is not there", and NaN
    fails differently under `!=` than a mask does.

    Refuses: no `n`; no field beyond it; a duplicate `n`; a field name that is
    reserved (a canonical column, a rule function or a macro). Each with its
    reason, because the alternative is a column that loads and then cannot be
    used.
    """
    p = Path(path)
    head = probe_userdata(p)
    if not head["ok"]:
        raise UserDataError("%s: needs %s" % (p.name, " and ".join(head["missing"])))
    df = pd.read_csv(p)
    n = df["n"].to_numpy(dtype=np.int64)

    dup = pd.Index(n).duplicated()
    if bool(dup.any()):
        # First-wins would silently pick a value the user did not intend, and
        # there is no way to tell afterwards which row was taken.
        bad = sorted({int(v) for v in n[dup]})
        raise UserDataError("%s: %d value(s) of n appear twice, e.g. %s. Each n "
                            "may appear once." % (p.name, int(dup.sum()),
                                                  bad[:5]))
    collisions = [c for c in head["columns"] if c in set(reserved)]
    if collisions:
        raise UserDataError("%s: %s %s already a name a rule can use. Rename the "
                            "field; a user dataset never replaces a canonical one."
                            % (p.name, ", ".join(collisions[:5]),
                               "are" if len(collisions) > 1 else "is"))

    if carrier_n is None:
        raise UserDataError("%s: no carrier to align onto" % p.name)
    carrier_set = {int(v) for v in np.asarray(carrier_n, dtype=np.int64)}

    # The FILE's n and values, untouched. Alignment belongs to the engine, which
    # holds the carrier and re-derives the columns whenever it changes; doing it
    # here too would mean two answers to the same question, and they would be
    # computed against whatever carrier happened to be current at load time.
    cols = {name: df[name].to_numpy() for name in head["columns"]}
    placed = [int(v) for v in n if int(v) in carrier_set]
    skipped = [int(v) for v in n if int(v) not in carrier_set]
    return {"name": p.stem, "path": p, "columns": cols, "n": n,
            "placed": placed, "skipped": skipped,
            "n_fields": len(head["columns"])}


def sanitize_name(name):
    """A dataset filename stem using the project's dash convention.

    Delegates to the shared rule in fibre_store, which the series folder uses for
    the same purpose.
    """
    from fibre_store import display_name

    return display_name(name)
