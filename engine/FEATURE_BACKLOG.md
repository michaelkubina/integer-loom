# Feature backlog

Planned, not built. One line per item, with the reason it is not done yet.

- [ ] **A dialog for editing a custom macro.** The bar creates; it does not
      edit. `define_macro` and `remove_macro` already do redefine, rename and
      delete, so this is a dialog and nothing else. The route today is
      `macros/macros.json` by hand, which is fine for a handful of filters and a
      chore past a dozen.

- [ ] **A combo box beside the store button**, to insert `name()` rather than
      type it. About 100px of the 426px rule field. `rule_help` lists every
      macro and `prime()` is seven characters, so it is not yet worth the width.

- [x] **Remove `rank_in`, `local_max`, `local_min`, `next_gap`, and free their
      four names.** They work, nothing in the window or the help offers them,
      and they are the only namespace entries with no route in. Footprint:

      | file | what |
      | --- | --- |
      | `app/core/filter_engine.py:35` | the four entries in `RESERVED_RULE_NAMES` |
      | `app/core/filter_engine.py:1176, 1219, 1258` | `rank_within`, `local_extremum`, `next_gap` |
      | `app/core/filter_engine.py:1379-1382` | four namespace injections |
      | `app/ui/rule_help.py:104-113` | four `FUNCTION_DOCS` entries |
      | `app/ui/rule_help.py:377-386` | five `EXAMPLES` |
      | `tests/selftest.py:1300-1373` | ~50 lines of checks |
      | `tests/selftest.py:1705` | one probe expecting eight refusals |

      Two consequences that are not obvious from the line counts:

      - Every `EXAMPLES` entry is evaluated by the suite and must select
        something, so the five examples go with the functions or the help check
        fails.
      - Freeing `rank_in` drops that probe from eight refusals to seven. Swap in
        another real function name — `min` or `sum` — rather than letting the
        coverage shrink quietly.

  Done: removed from app/core/filter_engine.py (RESERVED_RULE_NAMES, namespace, implementations), app/ui/rule_help.py (FUNCTION_DOCS, SESSION_DEPENDENT, COMPARATIVE_NOTE), tests/selftest.py (test blocks), docs/rule_help.md (function table, comparative section, examples). Both selftest and uitest pass.