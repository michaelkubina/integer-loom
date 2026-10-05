"""The help screen for the search bar: what it does and what it can be asked.

Built from a live engine rather than written out by hand. The list of queryable
properties is the single most drift-prone thing a help screen can contain: add a
column to the loader and a hand-written list is wrong from that moment, with
nothing failing and no symptom other than a user being told the wrong thing.
So the tables here are enumerated from ``FilterEngine.rule_namespace()`` -- the
same dict the evaluator evaluates against -- and a name with no description
below is rendered as UNDOCUMENTED, which fails a test.

Three sections are generated rather than listed, for the same reason:

* the series and fibre sets, which are whatever this session has open, so the
  help cannot quote a name that was deleted;
* the "not reachable" list, which is the carrier's columns minus the namespace's,
  recomputed each time. That set is the answer to "why can't I filter on
  smallest_prime_factor", and it moves whenever either side moves.

The debounce interval is quoted from the engine's own UI constant, so the help
cannot claim a number the field does not use.
"""

import ast

from filter_engine import RULE_NAMESPACE

# What each queryable name means, and how it reads in a rule. Keys are the names
# in FilterEngine.rule_namespace(), so a column added there without a line here
# is caught by the test rather than shipped undocumented.
#
# The kind is how the value behaves in a rule, not what it is in the carrier:
# K is a float column but is compared, and K_exact is a string that must be
# quoted. The column table derives the kind from the value where it can and
# falls back to this only for the meaning.
COLUMN_DOCS = {
    "n": "the integer itself, the column every rule is about",
    "K": "K(n), the paper's ratio: exactly 0 for every prime, in (0,1) otherwise",
    "K_exact": "K(n) as a reduced fraction string, e.g. '1/2'. Quote it, and "
               "compare exactly: '2/4' is stored reduced and will not match",
    "log_n": "the natural logarithm of n, for the spans you would otherwise "
             "write as n > 1000000",
    "Omega": "total number of prime factors, counting repeats, so 8 = 2^3 is "
             "Omega 3 and 216 = 2^3*3^3 is Omega 6",
    "omega": "number of *distinct* prime factors, so 8 = 2^3 is omega 1. The two "
             "differ on every non-squarefree n, which is most of them",
    "phi": "Euler's totient, the count of integers below n that are coprime to it",
    "sigma": "sum of the divisors",
    "tau": "number of divisors",
    "rad": "the radical: the product of the distinct primes dividing n",
    "n_over_rad": "n / rad(n), the part of n the repeated primes account for; "
                  "exactly 1 when n is squarefree",
    "phi_over_n": "phi(n) / n, the density of coprimes below n",
    "sigma_over_n": "sigma(n) / n, the abundancy index",
    "max_exponent": "the largest exponent in the factorisation",
    "sum_exponents": "the exponents added up, which is Omega again -- named "
                     "separately so the two spellings can be compared in a rule",
    "number_of_prime_power_factors": "how many distinct primes occur to a power "
                                     "of 2 or more",
    "exponent_variance": "spread of the exponents around their mean; 0 when "
                         "they are all equal",
    "arithmetic_class": "one of 'prime', 'prime_power', 'semiprime', "
                        "'squarefree', 'powerful', 'general_composite'",
    "smallest_prime_factor": "the first prime dividing n, so "
                             "smallest_prime_factor == 2 is the evens",
    "largest_prime_factor": "the last prime dividing n; the span from it to "
                            "smallest_prime_factor is how spread out the "
                            "factorisation is",
    "divisor_entropy": "Shannon entropy of the normalised divisor distribution "
                       "d/sigma, in [0, 1]: how evenly the divisors share the "
                       "total. 0 when there is only one of them",
    "is_prime": "n is prime",
    "is_prime_power": "n = p^a for one prime p and a >= 2",
    "is_semiprime": "n = p*q, that is Omega is exactly 2",
    "is_squarefree": "no prime square divides n, which is the same as "
                     "omega == Omega",
    "is_powerful": "every prime in n occurs to a power of 2 or more",
    "is_perfect": "sigma == 2n",
    "is_abundant": "sigma > 2n",
    "is_deficient": "sigma < 2n",
    "is_carmichael": "Korselt's condition: composite, squarefree, and p-1 "
                     "divides n-1 for every prime p dividing n",
    "is_lucas_prp": "n is a Lucas probable prime in its own right, which does "
                    "not make it prime",
    "is_twin_prime": "n and n+2 are both prime",
    "is_cousin_prime": "n and n+4 are both prime",
    "is_sexy_prime": "n and n+6 are both prime",
    "is_fibonacci": "n is a Fibonacci number",
    "is_lucas": "n is a Lucas number",
}

# The functions, and what they are for. Only these exist. A help screen that
# implied a richer language would send people to write rules that fail.
FUNCTION_DOCS = {
    "isin": "membership as a function: <code>isin(n, (6, 28, 496))</code> is the "
            "same as <code>n in (6, 28, 496)</code>",
    "len": "length, a scalar, so <code>len(x) > 0</code> is true for every row",
    "abs": "absolute value, element-wise",
    "min": "minimum of the whole column, so a scalar: <code>min(K) &lt; "
           "max(K)</code> is true for every row",
    "max": "maximum of the whole column, and therefore a scalar too",
    "sum": "sum of the whole column, a scalar",
    "int": "truncate towards zero, element-wise",
    "float": "to float, element-wise",
    "rank_in": "0-based rank of a column among the rows satisfying a predicate, "
               "-1 elsewhere. Equal values share a rank (1, 1, 3). "
               "<code>rank_in(K, is_semiprime, True) &lt; 10</code> is the ten "
               "semiprimes with the largest K. The third argument reverses the "
               "order",
    "local_max": "true where a column is strictly greater than both its n-"
                 "neighbours among the rows satisfying a predicate. The first "
                 "and last such row are compared against their one neighbour",
    "local_min": "the mirror of <code>local_max</code>",
    "next_gap": "the gap in n to the next row satisfying a predicate; -1 for the "
                "last one, since a 0 would be indistinguishable from a zero gap",
}

# The one place the language is not obviously pointwise, so the reason is given
# rather than left to be discovered by a rule that will not parse.
COMPARATIVE_NOTE = (
    "A rule is evaluated one row at a time, so <i>which of these is the "
    "largest</i> is not a thing it can say by itself. These four functions answer "
    "it by taking <b>the set to compare within as an argument</b>: "
    "<code>rank_in(K, is_semiprime)</code> ranks K among the semiprimes. The "
    "obvious alternative -- ranking within <i>the current selection</i> -- is "
    "circular, because the selection is what the rule computes, so a rule "
    "mentioning its own rank would have to be evaluated, ranked and re-evaluated "
    "until it settled. Passing the set makes it one well-defined pass, and you "
    "can see which set you are ranking within."
)

# Facts about the language that are not obvious, and cost a user a query each if
# they are not written down.
LANGUAGE_NOTES = [
    ("A bare number means <i>not zero</i>.",
     "<code>K</code> on its own selects every row where K is non-zero, which is "
     "every composite and nothing else. A rule that reads as a mistake is "
     "usually this."),
    ("Chained comparisons do not work.",
     "<code>0.2 &lt; K &lt; 0.5</code> reports <i>invalid rule</i>. Python's own "
     "<code>and</code> between two arrays asks whether an array is true, which "
     "raises. Write <code>K &gt; 0.2 and K &lt; 0.5</code> instead: the engine "
     "turns that into an element-wise <code>&amp;</code> on the two masks."),
    ("<code>and</code> does not short-circuit.",
     "It becomes <code>&amp;</code> on two full-length masks, so both sides are "
     "always evaluated. That is what makes a rule a filter and not a program, "
     "and it is why both sides must be valid even when one is false."),
    ("Text compares exactly, and case matters.",
     "<code>arithmetic_class == 'prime'</code> works. "
     "<code>K_exact == '1/2'</code> works. <code>'Prime'</code> matches nothing."),
]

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
    ("phi_over_n > 0.5", "n whose coprimes are dense, i.e. built from small "
                         "primes"),
    ("tau > 2*omega", "more divisors than the distinct-prime count allows"),
    ("Omega > omega", "the non-squarefree rows: 39% of the carrier, and exactly "
                      "the ones the two counts disagree about"),
    ("n_over_rad > 4", "n built mostly out of repeated primes"),
    ("max_exponent >= 3 and omega >= 2", "a cube or higher, and not alone"),
    ("abs(K - 1) < 0.05", "K near 1, using arithmetic and a function"),
    ("isin(n, (6, 28, 496, 8128))", "one small set, written by hand"),
    ("K_exact == '252/4489'", "one exact rational, by string. The value is "
                              "reduced on the way in, so this only matches if the "
                              "fraction is in lowest terms"),
    ("not is_prime and not is_semiprime", "three or more factors"),
    ("in_fibre('six')", "a fibre set you have added, by name"),
    ("in_series('giuga')", "a series you have pasted, by name"),
    ("in_fiber()", "the isocline: every n sharing one exact K(n), picked with "
                   "the N box"),
]

# The examples that name something the session may not have. Evaluated anyway so
# the test knows they are the session-dependent ones, and not counted as
# failures.
SESSION_DEPENDENT = ("in_fibre(", "in_series(", "in_fiber(")


def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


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
    """
    ns = engine.rule_namespace()
    skip = ("in_series", "in_fibre", "in_fiber")
    return sorted(
        name for name in ns
        if name not in COLUMN_DOCS
        and name not in skip
        and name not in engine.series
        and not callable(ns[name])
    )


def _macro_subject(body):
    """The COLUMN_DOCS key a macro body is about, for its help row.

    The three abundance macros are relations on sigma, and COLUMN_DOCS describes
    sigma rather than each relation, so they share one entry. A body naming no
    documented column gets None and the row reads as a generic named filter.
    """
    for node in ast.walk(ast.parse(body, mode="eval")):
        if isinstance(node, ast.Name) and node.id in COLUMN_DOCS:
            return node.id
    return None


def unreachable_columns(engine):
    """Carrier columns no rule can name: the carrier minus the namespace."""
    ns = engine.rule_namespace()
    return sorted(k for k in engine.data if k != "n_rows" and k not in ns)


def _table(header, rows):
    cells = "".join("<th%s>%s</th>" % (w, h) for w, h in header)
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r)
                   for r in rows)
    # Concatenated rather than %-formatted: the wrapper holds a literal "100%'",
    # and a % immediately before a quote is read as a conversion specifier.
    return ("<table width='100%' cellspacing='0' cellpadding='3'><tr>"
            + cells + "</tr>" + body + "</table>")


def build_html(engine, debounce_ms=250):
    """The whole help screen, as HTML, for the engine as it currently stands."""
    parts = []
    add = parts.append

    add("<h2>The search bar</h2>")
    add("<p>Type a condition and the cloud is filtered as you type. There is no "
        "apply button; the field waits %d ms after you stop before it runs, so "
        "a half-typed rule is not evaluated on every keystroke.</p>"
        % debounce_ms)
    add("<p>Read the status line to the right rather than the field. It shows "
        "the <b>composed</b> query -- your rule together with every fibre set "
        "and series you have defined -- and how many rows that selects. A rule "
        "that does not parse says <i>invalid rule</i> and leaves the last good "
        "filter on screen, so a typo narrows nothing instead of blanking the "
        "view.</p>")

    add("<h3>How it combines with the rest of the window</h3>")
    add("<p>The whole filter is one expression, and there are two kinds of "
        "term. They combine differently:</p><ul>")
    add("<li><b>OR</b> with the fibre sets, series and the isocline. These "
        "answer <i>which integers</i>, and they are alternatives to each "
        "other.</li>")
    add("<li><b>AND</b> with the field itself, which answers <i>which integers "
        "qualify</i>. A row has to satisfy both.</li></ul>")
    add("<p>So a rule can only narrow a selection, never widen one, and the "
        "status line is the authoritative statement of what was asked for. An "
        "empty field with no set defined is <i>no filter</i> and selects "
        "everything; a selection with nothing in it is still reachable, by "
        "writing a rule that matches nothing.</p>")
    add("<p>Three kinds of thing are named here, and the shape tells them "
        "apart. <code>delta</code> is a field, <code>delta()</code> is a named "
        "filter, and <code>in_series('delta')</code> is a series. A series and "
        "a field may therefore share a name: each shape finds its own.</p>")
    if engine.user_dataset_names():
        add("<p>Your own fields, from the user datasets applied: %s. A field "
            "covers only the <i>n</i> its file names; every other row is "
            "missing, and a missing value satisfies nothing -- not even the "
            "negation of a test, so <code>not (field &gt; 1)</code> will not "
            "select a row you have no data for.</p>"
            % ", ".join("<code>%s</code>" % esc(c)
                        for c in sorted(engine.user_columns)))

    add("<h2>The language</h2>")
    add("<p>A rule is a Python expression evaluated once over the whole column "
        "at a time, so every name below is an array with one entry per row and "
        "every operator acts on all of them together.</p>")
    add(_table([("width='24%'", "You write"), ("width='24%'", "It is"),
                ("", "Notes")], [
        ("<code>a == b</code> &nbsp;<code>!=</code> &nbsp;"
         "<code>&lt;</code> &nbsp;<code>&lt;=</code> &nbsp;"
         "<code>&gt;</code> &nbsp;<code>&gt;=</code>",
         "element-wise comparison",
         "the ordinary ones; <code>==</code> is exact, on numbers and on text"),
        ("<code>a and b</code> &nbsp;<code>a or b</code> &nbsp;"
         "<code>not a</code>",
         "<code>&amp;</code> &nbsp;<code>|</code> &nbsp;<code>~</code>",
         "on masks, so <code>and</code> is not a short circuit"),
        ("<code>a in (1, 2, 3)</code> &nbsp;<code>not in</code>",
         "<code>isin(a, (1, 2, 3))</code>",
         "a tuple, list or set; parentheses are required"),
        ("<code>+ - * / // % **</code>", "arithmetic",
         "element-wise, so <code>n % 4</code> is a column of residues"),
        ("<code>0.5</code> &nbsp;<code>1e6</code> &nbsp;<code>'text'</code>",
         "literals", "quote the text; there are no other string types"),
    ]))

    funcs = function_names(engine)
    add("<h3>Functions</h3>")
    add(_table([("width='18%'", "Name"), ("", "What it does")],
               [("<code>%s</code>" % esc(f), FUNCTION_DOCS.get(f, "UNDOCUMENTED"))
                for f in funcs]))
    add("<p>That is the entire function list: %s. There is no "
        "<code>sqrt</code>, no <code>log</code>, no <code>mod</code>, no regex, "
        "and no way to refer to another rule. Taking a logarithm is what "
        "<code>log_n</code> is for.</p>"
        % ", ".join("<code>%s</code>" % esc(f) for f in funcs))

    add("<h3>Worth knowing</h3><dl>")
    for head, body in LANGUAGE_NOTES:
        add("<dt>%s</dt><dd>%s</dd>" % (head, body))
    add("<dt>Comparative questions take the set as an argument.</dt>"
        "<dd>%s</dd>" % COMPARATIVE_NOTE)
    add("</dl>")

    add("<h3>Asking which of these is the largest</h3>")
    add(_table([("width='44%'", "Rule"), ("", "Selects")], [
        ("<code>is_semiprime and rank_in(K, is_semiprime, True) &lt; 10</code>",
         "the ten semiprimes with the largest K"),
        ("<code>rank_in(K, is_squarefree) == 0</code>",
         "the squarefree row with the smallest K"),
        ("<code>local_max(K, n % 4 == 1 and is_squarefree)</code>",
         "every local maximum of K along n, among squarefree n in one residue class"),
        ("<code>next_gap(is_semiprime) &gt; 5000</code>",
         "the semiprimes sitting more than 5000 from the next one: where the "
         "sequence thins out"),
        ("<code>next_gap(is_semiprime) == -1</code>",
         "the largest semiprime in the carrier, the one with no successor"),
    ]))

    add("<h2>Numbers you can query</h2>")
    add("<p>These are the columns a rule may name. <i>flag</i> stands alone as a "
        "condition, <i>number</i> wants a comparison, <i>text</i> wants "
        "quotes.</p>")
    add(_table([("width='26%'", "Name"), ("width='10%'", "Kind"),
                ("", "Meaning")],
               [("<code>%s</code>" % esc(n),
                 esc(k), COLUMN_DOCS.get(n, "UNDOCUMENTED"))
                for n, k in rule_visible_names(engine)
                if k != "function" and n not in engine.series]))
    gaps = undocumented_names(engine)
    if gaps:
        add("<p><b>Undocumented:</b> %s are usable but undescribed. That is a "
            "documentation gap, not a broken feature.</p>"
            % ", ".join("<code>%s</code>" % esc(g) for g in gaps))

    add("<h2>Named filters</h2>")
    add("<p>Called with parentheses. The parentheses are the whole "
        "disambiguation: <code>prime()</code> is this filter, and "
        "<code>prime</code> is not a name at all.</p>")
    add(_table([("width='34%'", "Name"), ("width='32%'", "Expands to"),
                ("", "About")],
               [("<code>%s()</code>" % esc(nm), "<code>%s</code>" % esc(body),
                 esc(COLUMN_DOCS.get(_macro_subject(body), "a named filter")))
                for nm, body in sorted(engine.macros.items())]))
    add("<p>A body may not call another named filter, and a name may not shadow "
        "a column or a function. A default can be redefined but not removed, so "
        "the field cannot be left with nothing to say.</p>")

    add("<h2>Series, fibre sets and the isocline</h2>")
    if engine.series:
        rows = []
        for name in sorted(engine.series):
            rows.append((esc(name), "<code>in_series('%s')</code>" % esc(name),
                         "%d" % int(engine.series_mask(name).sum())))
        add(_table([("width='26%'", "Series"), ("width='46%'", "Call"),
                    ("", "Rows")], rows))
    else:
        add("<p>No series open. A pasted set of integers becomes one, and is "
            "reached through <code>in_series</code>.</p>")
    if engine.fibres:
        add(_table([("width='22%'", "Fibre set"), ("width='16%'", "Mode"),
                    ("width='34%'", "Call"), ("", "Rows")],
                   [(esc(nm), esc(engine.fibres[nm]["mode"]),
                     "<code>in_fibre('%s')</code>" % esc(nm),
                     "%d" % int(engine.fibre_mask(nm).sum()))
                    for nm in sorted(engine.fibres)]))
        add("<p>The <b>mode</b> column is not decoration. The same fibre text is "
            "a different set of integers under each mode, so the name alone does "
            "not say what the call selects. The Fibre popover explains the four "
            "modes.</p>")
    else:
        add("<p>No fibre sets yet. One is made in the Fibre popover from a "
            "fibre string such as <code>{2^3, 3^3}</code> plus a mode, and is "
            "then reachable by name from here.</p>")
    add("<p><code>in_fiber()</code> is the isocline, not a fibre set: it is every "
        "n sharing one exact rational K(n), picked with the N box. It takes no "
        "argument and is empty when no N is picked.</p>")

    add("<h2>Worked examples</h2>")
    add("<p>Every rule in this table is run by the engine's test suite against "
        "the open dataset, so none of them can rot into something that no longer "
        "parses or no longer selects anything.</p>")
    add(_table([("width='42%'", "Rule"), ("", "Selects")],
               [("<code>%s</code>" % esc(r), w) for r, w in EXAMPLES]))
    add("<p>The last three name something the session may not have. They report "
        "<i>invalid rule</i> until you add it, which is the honest answer for a "
        "name that does not exist.</p>")

    add("<h2>What a rule cannot reach</h2>")
    hidden = unreachable_columns(engine)
    # The reason matters: a column left out by oversight and a column left out
    # because it is a duplicate are different facts, and listing them together
    # suggests the first kind still exists.
    view_aliases = {"X": "n", "X_log": "log_n", "Y": "K", "Z": "Omega"}
    aliases = [h for h in hidden if h in view_aliases]
    others = [h for h in hidden if h not in view_aliases]
    if aliases:
        add("<p>%s are the view's own coordinate columns, and each is another name "
            "for a number you can already query: %s. They are written to the CSV "
            "so a file reproduces the picture, and they are kept out of the "
            "namespace so a rule cannot be written two ways.</p>"
            % (", ".join("<code>%s</code>" % h for h in aliases),
               ", ".join("<code>%s</code> is <code>%s</code>"
                         % (h, view_aliases[h]) for h in aliases)))
    if others:
        add("<p>The carrier also carries %s, which no rule can name.</p>"
            % ", ".join("<code>%s</code>" % h for h in others))
        add("<p><code>factorization</code> is a list of prime powers rather than a "
            "number, so there is nothing for a comparison to act on. The two "
            "counts, the largest exponent and the radicals give you everything it "
            "encodes, and the hover shows the whole fibre.</p>")
    if not hidden:
        add("<p>Nothing: every column in the carrier is reachable from a rule.</p>")
    add("<p>A rule also cannot change the picture. It selects rows; the axes, "
        "the colouring and the camera are not part of the expression.</p>")
    return "".join(parts)


def build_dialog(engine, parent=None, debounce_ms=250):
    """A modal, scrollable help window over the engine as it stands.

    QTextBrowser rather than a label in a scroll area: it scrolls properly, keeps
    the table borders, and re-wraps when resized without the layout being
    hand-tuned.
    """
    from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QTextBrowser,
                                   QVBoxLayout)
    from ui_main import (UI_BORDER, UI_BORDER_INPUT, UI_FONT, UI_PANEL_BG,
                         UI_TEXT, UI_TEXT_STRONG)

    dlg = QDialog(parent)
    dlg.setObjectName("ruleHelp")
    dlg.setWindowTitle("Search bar help")
    dlg.setModal(True)
    dlg.resize(880, 680)
    # Its own stylesheet. The window's UI_QSS is set on the main window and
    # cascades to its children, but a dialog is a separate top-level window and
    # inherits none of it -- without this the text view is the platform's white,
    # which is the same bug the combo popup and the scroll bars had.
    dlg.setStyleSheet(
        "QDialog{ background:%s; }"
        "#ruleHelpBody{ background:%s; color:%s; border:1px solid %s; %s}"
        "h2{ color:%s; }"
        "code{ color:%s; }"
        "QPushButton{ background:%s; color:%s; border:1px solid %s;"
        " border-radius:3px; %s}"
        "QPushButton:hover{ background:#2b3a55; }"
        "QScrollBar:vertical{ background:transparent; width:11px; margin:0; }"
        "QScrollBar::handle:vertical{ background:%s; border-radius:5px;"
        " min-height:24px; }"
        "QScrollBar::add-line, QScrollBar::sub-line{ height:0; width:0; }"
        "QScrollBar::add-page, QScrollBar::sub-page{ background:transparent; }"
        % (UI_PANEL_BG, UI_PANEL_BG, UI_TEXT, UI_BORDER, UI_FONT,
           UI_TEXT_STRONG, UI_TEXT_STRONG,
           UI_PANEL_BG, UI_TEXT, UI_BORDER_INPUT, UI_FONT, UI_BORDER_INPUT))
    view = QTextBrowser(dlg)
    view.setObjectName("ruleHelpBody")
    view.setOpenExternalLinks(False)
    view.setHtml(build_html(engine, debounce_ms=debounce_ms))

    box = QDialogButtonBox(QDialogButtonBox.Close, parent=dlg)
    box.rejected.connect(dlg.reject)
    box.accepted.connect(dlg.accept)

    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(10, 10, 10, 8)
    lay.addWidget(view, 1)
    lay.addWidget(box, 0)
    # Named, so a test can read the rendered text without walking children.
    dlg.help_view = view
    return dlg
