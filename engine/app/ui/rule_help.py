"""Rule help: the markdown source, its tables, and the session's help dialog.

The markdown in docs/rule_help.md is the content; COLUMN_DOCS, FUNCTION_DOCS
and EXAMPLES are the tables the tests check against the live engine, so the
help cannot document a language the evaluator does not speak. build_html is
the rendering path the tests read, build_dialog the one the user opens.
"""

from pathlib import Path

HELP_PATH = Path(__file__).resolve().parents[2] / "docs" / "rule_help.md"


# What each queryable name means, and how it reads in a rule. Keys are the names
# in FilterEngine.rule_namespace(), so a column added there without a line here
# is caught by the test rather than shipped undocumented.
COLUMN_DOCS = {
    "n": "the integer itself, the column every rule is about",
    "K": "K(n), the paper's ratio: exactly 0 for every prime, in (0,1) otherwise",
    "K_exact": "K(n) as a reduced fraction string, e.g. '1/2'. Quote it, and "
               "compare exactly: '2/4' is stored reduced and will not match",
    "M1": "the first logarithmic moment, sum_i e_i ln p_i, which is ln n exactly "
          "by construction: the x axis of both views and the nearest thing the "
          "rule language has to a logarithm",
    "M2": "the second logarithmic moment, sum_i e_i (ln p_i)^2; the spread of "
          "the log-prime weights",
    "Omega": "total number of prime factors, counting repeats, so 8 = 2^3 is "
             "Omega 3 and 216 = 2^3*3^3 is Omega 6",
    "omega": "number of *distinct* prime factors, so 8 = 2^3 is omega 1. The two "
             "differ on every non-squarefree n, which is most of them",
    "phi": "Euler's totient, the count of integers below n that are coprime to it",
    "sigma": "sum of the divisors",
    "tau": "number of divisors",
    "rad": "the radical: the product of the distinct primes dividing n",
    "max_exponent": "the largest exponent in the factorisation",
    "number_of_prime_power_factors": "how many distinct primes occur to a power "
                                     "of 2 or more",
    "exponent_variance": "spread of the exponents around their mean; 0 when "
                         "they are all equal",
    "smallest_prime_factor": "the first prime dividing n, so "
                             "smallest_prime_factor == 2 is the evens",
    "largest_prime_factor": "the last prime dividing n; the span from it to "
                            "smallest_prime_factor is how spread out the "
                            "factorisation is",
    "divisor_entropy": "Shannon entropy of the normalised divisor distribution "
                       "d/sigma, in [0, 1]: how evenly the divisors share the "
                       "total. 0 when there is only one of them",
}

# The functions, and what they are for. Only these exist.
FUNCTION_DOCS = {
    "isin": "membership as a function: `isin(n, (6, 28, 496))` is the "
            "same as `n in (6, 28, 496)`",
    "len": "length, a scalar, so `len(x) > 0` is true for every row",
    "abs": "absolute value, element-wise",
    "min": "minimum of the whole column, so a scalar: `min(K) < "
           "max(K)` is true for every row",
    "max": "maximum of the whole column, and therefore a scalar too",
    "sum": "sum of the whole column, a scalar",
    "int": "truncate towards zero, element-wise",
    "float": "to float, element-wise",
    "fibre": "the rows whose factorisation matches a fibre pattern, as a mask: "
             "`fibre('2^2 3^2', 'starts')`. The four modes are "
             "`contains` (the core anywhere in the number), "
             "`starts` (no prime below the core's first one), "
             "`ends` (no prime above its last one) and "
             "`ray` (the whole-number multiples of the core's "
             "exponents). `x` wildcards either side: "
             "`x^2` is any prime to the second power, `2^x` "
             "is the prime 2 to any power",
    "in_series": "series membership: `in_series('carmichael')` selects the "
                 "carmichael numbers you pasted",
}

# Worked examples. Every rule here is evaluated by the test suite, so an example
# cannot rot into something that no longer parses or no longer selects anything,
# which is the usual fate of examples in a help screen.
EXAMPLES = [
    ("Omega == 2", "semiprimes and prime powers, by the repeated count"),
    ("omega == 1", "the prime powers, by the distinct count: 8 and 4 both"),
    ("Omega == 2 and omega == 2", "semiprimes exactly: two factors, neither "
                                  "repeated"),
    ("Omega == omega", "squarefree, spelled as an equality between the two "
                       "counts rather than using the flag"),
    ("n % 4 in (1, 3)", "the odd residues; <code>in</code> takes a tuple"),
    ("sigma == 2*n", "the perfect numbers, arithmetic rather than the flag"),
    ("phi / n > 0.5", "n whose coprimes are dense, i.e. built from small "
                     "primes"),
    ("tau > 2*omega", "more divisors than the distinct-prime count allows"),
    ("Omega > omega", "the non-squarefree rows: 39% of the carrier, and exactly "
                      "the ones the two counts disagree about"),
    ("n // rad > 4", "n built mostly out of repeated primes"),
    ("max_exponent >= 3 and omega >= 2", "a cube or higher, and not alone"),
    ("abs(K - 1) < 0.05", "K near 1, using arithmetic and a function"),
    ("isin(n, (6, 28, 496, 8128))", "one small set, written by hand"),
    ("K_exact == '252/4489'", "one exact rational, by string. The value is "
                              "reduced on the way in, so this only matches if the "
                              "fraction is in lowest terms"),
    ("Omega >= 3", "three or more factors, counted with multiplicity"),
    ("in_series('giuga')", "a series you have pasted, by name"),
]

# The examples that name something the session may not have. Evaluated anyway so
# the test knows they are the session-dependent ones, and not counted as
# failures.
SESSION_DEPENDENT = ("in_series(",)


def get_help_markdown() -> str:
    """Load the rule help markdown document."""
    return HELP_PATH.read_text(encoding="utf-8")


def kind_of(value):
    """How a name reads in a rule, derived from the value the engine holds."""
    import numpy as np

    if callable(value):
        return "function"
    arr = np.asarray(value)
    if arr.dtype == bool:
        return "flag"
    if arr.dtype.kind in "US":
        return "text"
    return "number"


def rule_visible_names(engine):
    """Every name a rule can type, with its kind, sorted for display."""
    ns = engine.rule_namespace()
    out = []
    for name in sorted(ns):
        kind = "function" if callable(ns[name]) else kind_of(ns[name])
        out.append((name, kind))
    return out


def function_names(engine):
    """Every callable a rule can reach, from both places they live.

    Two sources, and reading only the first is a bug this module already made
    once: the engine's own predicates are in rule_namespace(), while isin and the
    handful of builtins are in RULE_NAMESPACE, which is a separate dict handed to
    eval as the globals. A Functions table built from the first alone listed
    three names and then claimed to be the entire list, while the eight that
    everybody actually reaches -- isin, abs, min, max, sum, len, int, float --
    were missing. The union is the list.
    """
    from app.core.filter_engine import RULE_NAMESPACE
    names = {k for k in RULE_NAMESPACE if k != "__builtins__"}
    # __builtins__ is a plain dict here, not the module, so it is read as a dict.
    # Reading it as a module -- getattr(..., "__dict__", {}) -- silently yields
    # nothing, which is how the first version of this returned three names and
    # no error at all.
    builtins = RULE_NAMESPACE.get("__builtins__") or {}
    names |= {k for k in (builtins if isinstance(builtins, dict)
                          else vars(builtins))
              if not k.startswith("__")}
    ns = engine.rule_namespace()
    names |= {k for k in ns if callable(ns[k])}
    return sorted(names)


def undocumented_names(engine):
    """Names a rule can use that COLUMN_DOCS does not describe.

    Should be empty. It is a function rather than a test-local calculation so the
    help screen can surface it to the user as a known gap rather than hiding it,
    and so the test and the screen cannot disagree about what is missing.

    A user's own columns -- dataset and computed fields -- are excluded: the
    static help describes the built-in language, and a column the user added
    cannot be part of what it promises to document.
    """
    ns = engine.rule_namespace()
    user = set(engine.dataset_columns) | set(engine.computed_fields)
    return sorted(
        name for name in ns
        if name not in user
        and name not in COLUMN_DOCS and not callable(ns[name])
    )


def unreachable_columns(engine):
    """Carrier columns no rule can name: the carrier minus the namespace."""
    ns = engine.rule_namespace()
    return sorted(k for k in engine.data if k not in ns)


def _session_series_md(engine) -> str:
    """The session's series as a markdown section, shared by both builders so
    the dialog and the tests' HTML cannot describe different sessions."""
    if not engine.series:
        return ""
    lines = ["- `%s` (%d members)  —  `in_series('%s')`"
             % (name, len(engine.series[name]), name)
             for name in sorted(engine.series)]
    return "\n\n## Current Session Series\n\n" + "\n".join(lines) + "\n"


def build_html(engine):
    """Render the help for this session as HTML, the string the tests read."""
    import markdown
    text = get_help_markdown() + _session_series_md(engine)
    return markdown.markdown(text, extensions=['tables', 'fenced_code'])


def build_dialog(engine, parent=None):
    """The help dialog: markdown rendered dark, built for this session."""
    from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout
    from PySide6.QtGui import QPalette, QColor
    from app.ui.window import (UI_BORDER, UI_FONT, UI_HOVER_BG, UI_PANEL_BG,
                        UI_TEXT, UI_TEXT_STRONG, VERSION)
    import markdown as md
    dlg = QDialog(parent)
    dlg.setWindowTitle("Search Bar Help \u2014 Integer Loom %s" % VERSION)
    dlg.resize(880, 680)
    dlg.setModal(True)
    layout = QVBoxLayout(dlg)
    browser = QTextBrowser()
    browser.setOpenExternalLinks(False)

    text = get_help_markdown() + _session_series_md(engine)
    html = md.markdown(text, extensions=['tables', 'fenced_code'])
    # One stylesheet for both places it is used: the <style> block below, which
    # the document parses when set, and setDefaultStyleSheet afterwards. UI_FONT
    # is a ready-made declaration pair ("font-family:...; font-size:...;"), so
    # it is spliced in as declarations, not as the value of a single property.
    css = f"""
        body {{ background-color: {UI_PANEL_BG}; color: {UI_TEXT}; {UI_FONT}
                margin: 0; padding: 0; }}
        html {{ background-color: {UI_PANEL_BG}; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid {UI_BORDER}; padding: 4px 8px; }}
        th {{ background-color: {UI_BORDER}; color: {UI_TEXT_STRONG}; }}
        h1, h2, h3, h4 {{ color: {UI_TEXT_STRONG}; {UI_FONT} }}
        code {{ background-color: {UI_BORDER}; color: {UI_TEXT_STRONG}; padding: 2px 4px; border-radius: 3px; {UI_FONT} }}
        pre {{ background-color: {UI_BORDER}; color: {UI_TEXT}; padding: 8px; overflow: auto; {UI_FONT} }}
        a {{ color: {UI_TEXT_STRONG}; }}
    """
    dark_html = f"<html><head><style>{css}</style></head>" \
                f"<body>{html}</body></html>"
    browser.setHtml(dark_html)
    # Force dark background on the viewport and document
    browser.setStyleSheet(f"""
        QTextBrowser {{
            background-color: {UI_PANEL_BG};
            color: {UI_TEXT};
        }}
    """)
    browser.viewport().setStyleSheet(f"background-color: {UI_PANEL_BG};")
    browser.viewport().setAutoFillBackground(True)
    pal = browser.viewport().palette()
    pal.setColor(QPalette.Base, QColor(UI_PANEL_BG))
    pal.setColor(QPalette.Text, QColor(UI_TEXT))
    browser.viewport().setPalette(pal)
    browser.document().setDefaultStyleSheet(css)

    layout.addWidget(browser)
    dlg.help_view = browser  # for tests

    # Dark stylesheet matching the main window
    stylesheet = (
        "QDialog{{ background:{0}; }}"
        "h2{{ color:{4}; }}"
        "code{{ color:{4}; }}"
        "QPushButton{{ background:{0}; color:{1}; border:1px solid {2}; border-radius:3px; {3} }}"
        "QPushButton:hover{{ background:{5}; }}"
        "QScrollBar:vertical{{ background:transparent; width:11px; margin:0; }}"
        "QScrollBar::handle:vertical{{ background:{0}; border-radius:5px; min-height:24px; }}"
        "QScrollBar::add-line, QScrollBar::sub-line{{ height:0; width:0; }}"
        "QScrollBar::add-page, QScrollBar::sub-page{{ background:transparent; }}"
    ).format(UI_PANEL_BG, UI_TEXT, UI_BORDER, UI_FONT, UI_TEXT_STRONG,
             UI_HOVER_BG)
    dlg.setStyleSheet(stylesheet)
    dlg.setObjectName("ruleHelp")
    return dlg