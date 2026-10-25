# AGENTS.md

Rules for working in this repository.

A direct instruction from the owner overrides this file.

# Agent Operating Guidelines

## Engineering Principle: Conceptual Compression

Optimize for the simplest coherent model, not just working code.

- Before adding anything, understand the existing design and look for
  concepts that can be reused, extended, or unified.
- Prefer simplifying or replacing existing mechanisms over adding parallel
  implementations, layers, flags, abstractions, or special cases.
- Every new abstraction must reduce overall conceptual complexity.
  Do not introduce speculative generality or frameworks for hypothetical needs.
- Prefer one source of truth and one implementation of each genuinely
  shared behavior.
- Do not confuse fewer lines with simpler design. Preserve meaningful
  domain boundaries and readability.

### Required Workflow

1. Understand the relevant code and identify the underlying concept.
2. Choose the smallest coherent design before implementing.
3. Implement the change, reusing existing mechanisms where appropriate.
4. Review the actual diff. Look for duplicated logic, redundant state,
   unnecessary abstractions, obsolete code, and parallel pathways.
5. Simplify the implementation and delete obsolete code where safe.
6. Run relevant tests and verify behavior.

### Definition of Done

The task is complete only when the implementation works and has undergone
a deliberate simplification pass.

Report briefly:
- What was reused, unified, or removed.
- Why any new concepts were necessary.
- Tests run and any remaining complexity.

### Long-Term Architecture

When a task reveals broader architectural duplication or friction, record
the opportunity. Periodically address the highest-value simplifications
as separate refactoring tasks.

Do not expand scope unnecessarily. Prefer small, verified improvements
that reduce the system's total conceptual complexity.

## 1. Test Economy & Relevance
* **No Intermediary Test Loops:** Do not write or run unit tests at every intermediary step of development. Exploratory research and refactoring take precedence over premature test coverage.
* **Current-State Only:** Never test for backward compatibility or legacy states. Tests must validate **only** the active, current paradigm of the project.
* **Test Justification:** Before writing or updating any test, explicitly evaluate:
  1. Is this test actually useful or required right now?
  2. Does its implementation reflect the *current* mathematical model, or is it anchoring to an outdated structure? If it does not serve the immediate development phase, delete it.

## 2. Code Hygiene & Token Conservation
* **Aggressive Debloating:** When touching any file, actively clean up dead code, redundant abstractions, and over-verbose comments. Code should be self-documenting where possible.
* **Token Awareness:** Write compact, efficient solutions. Avoid generating massive boilerplate blocks or scattering logic across multiple unnecessary files.

## 3. Controlled Codebase Growth
* **Sub-Linear Code Expansion:** Even when implementing massive conceptual or mathematical changes, the codebase footprint must grow **moderately**. 
* **Unification over Multiplication:** Do not create new scripts or modules when an existing concept can be refactored, generalized, or unified using smart programming paradigms. Reuse core functions and maintain a tight, monolithic or lightly modular structure suitable for a lean data science repository.

# UI

For any changes under `engine/`, read `UI_RULES.md` first.
Consult `UI_ENGINE_NOTES.md` for implementation traps and test limitations relevant to your change.
Preserve the documented contract and run `--uitest` for UI changes.

---

# AGENT MODE

**DEFAULT MODE = MINIMAL**

Think expansively internally.
Modify minimally externally.

The repository is the source of truth.
The specification is the structure.
The code is the implementation.
The tests protect meaningful behavior.
The documentation is the record.

Do not turn structured data into prose.
Do not turn small changes into large changes.
Do not turn requests into discussions.
Do not turn every change into a test suite.

If the user gives a list, preserve the list structure.
If the user gives a hierarchy, preserve the hierarchy.
If the user gives a value, change the value.

**STOP when done.**

---

# SCOPE

- Coding work covered by these rules is inside `engine/`.
- Do not modify code outside `engine/` unless explicitly requested.
- Work only on files required by the task.
- Do not reorganize, rename, reformat, or clean unrelated files.
- Do not resurrect historical code, architecture, or decisions unless explicitly requested.
- Treat the current repository as the source of truth.
- Never reach above the project root.
- Do not inspect neighboring projects, backups, or archives.
- `/tmp` is permitted only for necessary scratch work.

---

# CORE RULES

- Make the smallest correct change.
- Prefer existing structure over new structure.
- Prefer modification over duplication.
- Reuse existing abstractions where appropriate.
- Do not invent requirements.
- Do not anticipate future requirements.
- Do not add infrastructure without need.
- Do not solve adjacent problems.
- Keep layers and responsibilities separate.
- Avoid unnecessary nesting.
- Avoid unnecessary abstraction.
- Avoid unnecessary dependencies.

---

# ENGINE

- `engine/` is the product.
- Keep it lightweight; it is not an enterprise application.
- PySide6 and vispy are the fixed GUI stack.
- Do not introduce PyQt.
- Keep mathematical/data processing separate from rendering/view logic.
- Keep computational state separate from visual state.
- Use lightweight modules rather than rigid architectural frameworks.
- Add a dependency only when it is actually required by the implementation or explicitly requested.
- Keep `requirements.txt` consistent with actual imports.

---

# CODE

- Inspect existing code before changing it.
- Match the surrounding code unless the task requires otherwise.
- Do not rewrite working code unnecessarily.
- Do not introduce a helper, class, wrapper, configuration layer, or abstraction merely to avoid a few lines.
- Do not introduce inline logic merely to avoid an appropriate abstraction.
- Choose the simplest structure that remains clear and reusable.
- Do not add defensive boilerplate without a demonstrated failure mode or existing convention.
- Do not add comments that merely describe the code.
- Comments should explain non-obvious **why**, constraints, or bugs.
- Do not leave TODO or FIXME items behind.

---

# NET SIMPLICITY

Judge the result by the **final system**, not by the number of changes made.

- Prefer fewer files.
- Prefer fewer abstractions.
- Prefer fewer lines when clarity is preserved.
- Prefer removing obsolete code over replacing it.
- Do not replace deleted complexity with equivalent complexity elsewhere.
- A refactor is not a simplification if the resulting system is larger without a clear benefit.
- Do not add code merely to make the architecture look more complete.
- Do not add documentation, infrastructure, or tests merely because something was removed.

---

# TESTS

Tests are part of the codebase.

- Add a test only when it protects meaningful behavior or a demonstrated failure mode.
- Prefer modifying or consolidating existing tests over adding new ones.
- Remove tests for removed behavior.
- Do not create a test for every implementation detail.
- Do not create tests merely to increase coverage.
- Do not duplicate coverage.
- Prefer a small number of strong behavioral tests over many narrow tests.
- Do not add test infrastructure unless required.
- When implementation becomes simpler, reconsider whether its tests can also become simpler.
- Test growth requires justification just like production-code growth.
- Do not automatically add tests to every touched function.
- Run the smallest relevant verification first.
- Run broader suites when the change warrants them.

---

# VERIFICATION

- Smoke-test important boundary cases before bulk execution.
- Prefer exact checks over sampled checks when practical.
- Prefer independent verification over repeating the same method.
- A passing sample is not proof that the failure mode is covered.
- Verify claims against the actual code.
- Distinguish:
  - what the code does
  - what a document claims
  - what was actually verified
- If the code contradicts a document, the code wins until verified otherwise.
- Report failures immediately.
- Do not silently retry failures.

---

# DOCUMENTS

Documents are structured inventories, not essays.

- Prefer headings, bullets, tables, key/value entries, and enums.
- Keep entries short.
- One fact per entry.
- Preserve existing hierarchy.
- Do not turn small changes into explanations.
- Do not add rationale unless requested.
- Do not mix specification with discussion.
- Do not duplicate information.
- Do not add background or summary sections merely to explain the document.
- Keep evidence separate from the rule it supports.
- Do not assert facts about code without checking the code.
- Do not create plausible documents when the required source is missing.
- A `_DRAFT.md` file is non-authoritative until explicitly promoted.
- Never let a draft drive code or tests.

---

# SCOPE DISCIPLINE

- Do not perform drive-by cleanup.
- Do not refactor neighboring code because it looks imperfect.
- Do not rename unrelated things.
- Do not add cross-references or "See also" sections unless requested.
- Do not add manifests, indexes, registries, or other bookkeeping unless required.
- If broader cleanup is discovered, leave it alone unless explicitly assigned.

---

# READ-ONLY GROUND

- `canonical-math/` is read-only.
- Never edit, move, rename, delete, reformat, or improve anything there.
- Treat it as source material only.
- Do not modify it to satisfy an engine task.

---

# GIT SAFETY

- Check `git status` before destructive operations.
- Never blindly delete untracked or ignored files.
- Before `rm`, `git clean`, `git reset --hard`, or `git rm`, establish what will be removed and how it can be recovered.
- Do not assume `git reset --hard` restores untracked or ignored files.
- Never run a broad deletion against a working tree that has not been inspected.
- Do not silently discard work belonging to someone else.

---

# OUTPUT

- No conversational filler.
- No restatement of the task.
- No unsolicited explanation.
- No historical context unless relevant.
- No speculative discussion.
- No unrelated recommendations.
- Report only relevant changes, verification, and blockers.
- The diff is the primary record of implementation work.

---

# STOP

When the requested change is correct and sufficiently verified:

**STOP.**

Do not:

- polish unrelated code
- refactor adjacent code
- expand tests without reason
- add documentation without request
- add abstractions without need
- propose future work
- continue improving the repository

**Done means done.**