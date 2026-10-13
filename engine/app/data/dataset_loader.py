"""Dataset loader for the Integer Loom engine.

Loads spectral_geometry_dataset.csv and maps the real schema onto the engine's
expected columns. It invents nothing: the axes are the fields the file carries,
M1 and M2 are columns rather than a computed view, and the factorization is
deserialised exactly once at load into the CSR (offsets, primes, exps) the
fibre machinery reads -- the engine no longer re-parses strings.

The spatial axes the engine used to synthesise here (X = n or log(n), Y = K,
Z = Omega, log_n, n_rows) are gone with the schema change: M1 = ln n is a
column, Omega is read under its own name, and the view axes come from the
carrier's fields.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

EXPECTED = [
    "n", "K", "K_exact", "Omega", "omega",
    "tau", "phi", "sigma", "rad",
    "smallest_prime_factor", "largest_prime_factor",
    "max_exponent", "number_of_prime_power_factors",
    "exponent_variance", "divisor_entropy",
    "factorization", "M1", "M2",
]
COLUMN_ALIASES = {
    "K": ["K_float", "K", "K(n)"],
    "factorization": ["prime_factorization", "factorization"],
}


class CarrierError(RuntimeError):
    pass


def _ints(df, col, name):
    """A required integer column, with an empty cell refused.

    A missing cell widens the column to float64, and the int64 cast would then
    materialise it as INT64_MIN with only a RuntimeWarning -- a sentinel row
    every downstream filter would treat as a value.
    """
    vals = df[col]
    empty = int(vals.isna().sum())
    if empty:
        raise CarrierError("%s: %d empty value(s); integer columns are "
                           "required" % (name, empty))
    return vals.to_numpy(dtype=np.int64)


def _resolve_column(cols, names):
    for name in names:
        if name in cols:
            return name
    return None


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


def build_fibre_csr(factorization):
    """Flatten every factorization string into CSR (offsets, primes, exps).

    Built once at load because it is a full pass over every row's string and
    the fibre machinery needs it whole: seeds the engine's fibre cache so
    nothing re-parses the on-disk spelling again. exps stay float64 -- they are
    logs of primes' exponents after a scale change.
    """
    offsets = np.zeros(len(factorization) + 1, dtype=np.int64)
    primes, exps = [], []
    for i, text in enumerate(factorization):
        for p, e in parse_factorization(text):
            primes.append(p)
            exps.append(e)
        offsets[i + 1] = len(primes)
    return (
        offsets,
        np.asarray(primes, dtype=np.int64),
        np.asarray(exps, dtype=np.float64),
    )


def load_carrier(path=None, size=None):
    """Load the CSV, map aliases and return the carrier as a dict.

    Returns a dict with the EXPECTED fields as numpy arrays (factorization as
    a list of str), plus the factorization CSR under ``factorization_csr`` for
    the engine's fibre cache. The maximum n is read from the data itself,
    never guessed from the filename, and every fallback is gone: the required
    columns are required.

    With no `path`, the carrier of `size` (or the settings' carrier_size) is
    used, generated on demand if it is not on disk.
    """
    if path is None:
        p = ensure_carrier(size)
    else:
        p = Path(path)
        if not p.exists():
            raise CarrierError("carrier not found: %s" % p)
    df = pd.read_csv(p)

    cols = set(df.columns)

    def resolved(name):
        if name in COLUMN_ALIASES:
            return _resolve_column(cols, COLUMN_ALIASES[name])
        return _resolve_column(cols, [name])

    missing = [c for c in EXPECTED if resolved(c) is None]
    if missing:
        raise CarrierError("missing required columns: %s" % missing)

    out = {}

    ncol = _resolve_column(cols, ["n"])
    out["n"] = _ints(df, ncol, "n")

    kcol = _resolve_column(cols, COLUMN_ALIASES["K"])
    out["K"] = df[kcol].to_numpy(dtype=np.float64)
    # K_exact is required, so it is read under its own name: the float K is
    # not a stand-in for it, and an all-integral column must stay strings or
    # `K_exact == '0'` would compare int against str and match nothing.
    out["K_exact"] = df[_resolve_column(cols, ["K_exact"])].astype(str).to_numpy()

    out["Omega"] = _ints(df, _resolve_column(cols, ["Omega"]), "Omega")
    out["omega"] = _ints(df, _resolve_column(cols, ["omega"]), "omega")

    def opt(name, dtype=None, fallback=None):
        col = _resolve_column(cols, [name])
        if col is None:
            return fallback
        if dtype is np.int64:
            return _ints(df, col, name)
        vals = df[col]
        return vals.to_numpy(dtype=dtype) if dtype is not None else vals.to_numpy(dtype=object)

    for key, dtype in (
        ("sigma", np.int64),
        ("phi", np.int64),
        ("tau", np.int64),
        ("rad", np.int64),
        ("max_exponent", np.int64),
        ("number_of_prime_power_factors", np.int64),
        ("exponent_variance", np.float64),
        ("largest_prime_factor", np.int64),
        ("smallest_prime_factor", np.int64),
        ("divisor_entropy", np.float64),
        ("M1", np.float64),
        ("M2", np.float64),
    ):
        val = opt(key, dtype)
        if val is not None:
            out[key] = val

    fcol = _resolve_column(cols, COLUMN_ALIASES["factorization"])
    out["factorization"] = df[fcol].astype(str).tolist()
    out["factorization_csr"] = build_fibre_csr(out["factorization"])
    return out

# The folder the carrier picker reads. CSVs dropped in here are listed by name,
# so a carrier is picked rather than typed as a path.
CARRIERS_DIR = Path(__file__).resolve().parents[2] / "data" / "carriers"

# A carrier is exactly n = 2..N. The engine uses the one size the settings ask
# for (default 100k) and generates it lazily rather than keeping every size.
DEFAULT_CARRIER_SIZE = 100_000


def carrier_path_for_size(size):
    """The conventional path a carrier of `size` lives at.

    The name uses underscore thousands separators (spectral_geometry_dataset_1_000_000.csv),
    matching the shipped sets, so a lookup finds the file that exists.
    """
    return CARRIERS_DIR / (
        "spectral_geometry_dataset_%s.csv" % format(int(size), "_"))


def carrier_size_from_name(name):
    """The size a carrier filename encodes (e.g. ..._1_000_000.csv -> 1000000)."""
    digits = "".join(ch for ch in Path(name).stem if ch.isdigit())
    return int(digits) if digits else None


def configured_carrier_size():
    """The carrier size the settings ask for, defaulting to 1M."""
    try:
        from app.data import settings_store
        return int(settings_store.load_settings().get(
            "carrier_size", DEFAULT_CARRIER_SIZE))
    except Exception:
        return DEFAULT_CARRIER_SIZE


def ensure_carrier(size=None, progress=None):
    """Path to the carrier of `size`, generating it on disk if missing."""
    if size is None:
        size = configured_carrier_size()
    size = int(size)
    p = carrier_path_for_size(size)
    if not p.exists():
        if progress:
            progress(size)
        from app.data.dataset_generator import generate_carrier
        generate_carrier(size, p)
    return p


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
    """Describe a candidate carrier without loading it.

    Returns {name, path, rows, size_mb, ok, missing, n_max_known}. `ok` is
    whether the header carries every required column, checked against the same
    header parse and alias table load_carrier uses -- a comma split is not
    enough (an R-style quoted header spells every column with quotes), and the
    picker must refuse exactly the files a load would refuse, no others.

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
        cols = set(pd.read_csv(p, nrows=0).columns)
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


def list_carriers(directory=None):
    """Every carrier CSV in the picker folder, described. A missing folder is empty."""
    d = Path(directory) if directory is not None else CARRIERS_DIR
    if not d.is_dir():
        return []
    return [probe(p) for p in sorted(d.glob("*.csv")) if p.is_file()]


class DatasetError(RuntimeError):
    pass


# The folder datasets are read from. Separate from CARRIERS_DIR on purpose:
# probe() demands the whole carrier schema and would refuse an `n,field` file
# outright, so one folder cannot hold both shapes without teaching probe() to
# tell them apart. Split by location instead of by guessing from a header.
DATASETS_DIR = Path(__file__).resolve().parents[2] / "data" / "datasets"


def list_datasets(directory=None, carrier_size=None):
    """Every .csv in the dataset folder, described but not loaded.

    Cheap: header and dtypes only, so a folder of large files can be listed.

    A carrier is one size (n = 2..N), so a dataset built for another size does
    not line up and is hidden when `carrier_size` is given. Only the `n` column
    is read to learn a file's size, and only then.
    """
    d = Path(directory) if directory is not None else DATASETS_DIR
    if not d.is_dir():
        return []
    found = [probe_dataset(p) for p in sorted(d.glob("*.csv")) if p.is_file()]
    if carrier_size is None:
        return found
    size = int(carrier_size)
    kept = []
    for info in found:
        info["n_max"] = _dataset_n_max(info["path"])
        if info["n_max"] == size:
            kept.append(info)
    return kept


def _dataset_n_max(path):
    """Highest `n` a dataset file carries, or None if it cannot be read."""
    try:
        n = pd.read_csv(path, usecols=["n"])["n"]
        return int(n.max()) if len(n) else None
    except Exception:
        return None


def probe_dataset(path):
    """Describe a candidate dataset WITHOUT loading its values.

    Returns {name, path, ok, missing, columns, reason}. `ok` needs only `n` and
    one more column -- the opposite of probe(), which demands the whole carrier
    schema and would refuse a dataset file outright.

    Cheap on purpose: header and dtypes only, no row read. The dataset folder is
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


def load_dataset(path, carrier_n=None, reserved=()):
    """Read a dataset into masked columns aligned onto the carrier.

    A dataset is `n` plus one or more fields of any dtype pandas infers. It
    is keyed by `n`, and it is NOT a carrier: it may cover a sparse subset, and
    it may name integers the carrier does not carry.

    Alignment is a LOOKUP, never an append. An `n` the carrier lacks gets no
    value and is counted in `skipped`; it is never materialised through
    metrics_for, because computing K(n) for a ten-digit integer is expensive and
    the user asked for a filter column, not for new points. This is the whole
    reason a dataset is not `add_series`.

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
    head = probe_dataset(p)
    if not head["ok"]:
        raise DatasetError("%s: needs %s" % (p.name, " and ".join(head["missing"])))
    df = pd.read_csv(p)
    n = df["n"].to_numpy(dtype=np.int64)

    dup = pd.Index(n).duplicated()
    if bool(dup.any()):
        # First-wins would silently pick a value the user did not intend, and
        # there is no way to tell afterwards which row was taken.
        bad = sorted({int(v) for v in n[dup]})
        raise DatasetError("%s: %d value(s) of n appear twice, e.g. %s. Each n "
                            "may appear once." % (p.name, int(dup.sum()),
                                                  bad[:5]))
    collisions = [c for c in head["columns"] if c in set(reserved)]
    if collisions:
        raise DatasetError("%s: %s %s already a name a rule can use. Rename the "
                            "field; a dataset never replaces a canonical one."
                            % (p.name, ", ".join(collisions[:5]),
                               "are" if len(collisions) > 1 else "is"))

    if carrier_n is None:
        raise DatasetError("%s: no carrier to align onto" % p.name)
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
    """A file stem using the project's dash convention.

    Spaces become dashes; other non-alphanumeric characters become dashes;
    consecutive dashes are collapsed; leading/trailing dashes are trimmed.
    """
    cleaned = "".join(c if (c.isalnum() or c in "._-") else "-" for c in str(name))
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-") or "dataset"
