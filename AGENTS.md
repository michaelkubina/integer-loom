# AGENTS.md

Rules for working in this repository. A standing instruction from the owner
overrides anything here; this file is the fallback, not the authority.


- **ABSOLUTE IMMUTABILITY — the 'Disclaimer' in `README.md`: under no circumstances change or remove the 'Disclaimer' in the projects README.md

## Output Discipline (Critical)

- **Zero Chat:** Respond with the exact file changes or code requested. Never include conversational filler, introductory remarks ("Sure, I can do that"), or concluding summaries. 
- **No Self-Narration:** Do not explain *how* your code or document works inside the file or in chat unless the code is non-obvious algorithmic logic.
- **No Unsolicited Cross-References:** Do not link documents to other documents, add "See also" sections, or reference external modules/directories unless explicitly asked.

## Anti-Bloat Code Rules

- **No Premature Abstraction:** Write inline logic before writing a helper function. Do not create classes, wrappers, or configuration files for a one-off task.
- **No Defensive Boilerplate:** Do not add try/catch blocks, input validation, or fallback states unless the surrounding code already mandates them for that specific function.
- **Minimal Comments:** If code requires a multi-line explanation block to be understood, rewrite the code to be simpler instead of adding comments.

## Hygiene & Local Refactoring

- **In-Scope Cleanup Only:** When editing a file, you are permitted to fix localized hygiene issues *inside that specific file* (e.g., stripping a redundant local wrapper, removing a dead comment, or cutting a local block of unused code). 
- **No Drive-By Cleanups:** Do not touch, reformat, or refactor files or directories outside your direct task scope just because they look messy or un-idiomatic. A messy neighbor is out of bounds unless explicitly assigned.
- **Micro-Refactoring Over Rewrites:** If you spot systemic over-engineering or broad architectural bloat outside your current task path, **do not fix it**. Log it or mention it briefly in your final status report so the owner can schedule a dedicated reduction task.
- **Zero Document Expansion:** Never add cross-references, "See also" links, or background summaries to documents unless the user explicitly requested an edit to those exact sections.

## Scope

- Touch only what the task needs. Name the files you intend to change before
  changing them. If the task turns out to need more, say so rather than
  expanding into it.
- Do not reorganise, rename or tidy files that were not part of the request. A
  tidy repository is not a reason to change a repository.
- Work inside this repository. Do not read, search, list or write outside it, and
  do not go poking at backups, archives or neighbouring projects. The one
  sanctioned exception is the OS temp folder, for scratch work that genuinely
  cannot live here. Anything else outside is the owner's to grant.
- **Never reach above the project directory.** The project root is the ceiling,
  not the working directory: no command, path or glob may touch its parent, its
  siblings, or anything beside it. This holds even when a command would work,
  even inside a pipeline, and even for a path that looks harmless
  (`/tmp/opencode/...`, `../sibling/...`). Do not use `cd ..` to get back up —
  pass the directory to the tool instead, so the root is never left at all. If a
  task appears to need something outside, **stop and ask** rather than
  constructing the path. Scratch work belongs in the OS temp folder by explicit
  exception only, and the same way every time, never case by case.
- Markdown and notebooks are both in scope, and so is the mathematics they
  state. Datasets and engine code need the owner to name them.

## Engine Architecture & Scope (`engine/`)

- **Scope:** The engine is a sophisticated 3D data visualization tool with interactive filters—not an enterprise software application. Do not introduce heavy frameworks, complex dependency injection, or excessive abstraction layers.
- **GUI stack is fixed: PySide6 and vispy.** The engine's widgets and 3-D canvas are PySide6 and vispy, and they stay that way. Never PyQt5 or PyQt6, and never both Qt bindings in one environment — PySide6 pulls its own Qt in through the `PySide6-Essentials` and `PySide6-Addons` distributions, so PySide6 alone is complete. A parallel PyQt6 was installed alongside it, and nothing in this repository imports it.
- **No package without a proven import.** Add a dependency only when a file in this repository actually imports it, or when the owner names it. Do not add a library for a feature being planned, "while we're here", or because a tutorial or a transitive dependency pulls it in. `requirements.txt` records what is genuinely imported, verified by scanning every import with `ast`; keep it honest when that set changes.
- **Separation of Concerns:** Strictly separate data processing and mathematical logic from rendering and view logic. Keep computational state and visual state decoupled, but use lightweight modules rather than rigid enterprise patterns.
- **Folder Structure:** Organize into the minimal required folders (e.g., separating core math/data transforms from rendering/view components). Do not over-nest directories.
- **Test Separation:** All tests must live in a distinct `tests/` directory within `engine/` and remain completely isolated from implementation files. Never mix test code into production engine scripts.

## Simplicity

- Make the smallest change that solves the stated problem. One new file needs a
  reason; two needs a very good one.
- Do not add manifests, indexes or crosswalks unless asked. Ceremony goes
  stale and nobody re-reads it. The six first-level directories do carry a
  README each, by the owner's explicit request; treat those as settled rather
  than as licence to add more.
- Prefer a git command over a document that duplicates what git can produce.
- Do not add type hints or an abstraction layer to code you are touching only
  incidentally. This codebase uses none; match its neighbours.

## Git safety

- Before a bulk change, create a tag or branch. "One command undoes it" is the bar.
- Before `rm`, `git clean`, `git reset --hard` or `git rm`: run the dry run, list
  what it would remove, confirm it is recoverable, and state the undo command.
- `git reset --hard` does not restore untracked or ignored files. Never assume a
  reset puts the working tree back.
- Deleting an untracked or ignored file is **unrecoverable from git**. Say so
  explicitly before removing one, and name what is lost. An autosave checkpoint,
  a `.pyc` cache or a scratch module may be the only surviving copy of something.
- Never run a delete or a sweep across a working tree you have not just read.
  `git status` first: unexpected staged deletions, renames or new untracked
  files mean someone else has been at work, so stop and ask rather than assume.
- Untracking a file is not deleting it. Say which one you did.

## The pillars

The repository is a layer model. Each pillar has a different job, and the
boundary between them is the point.

| Pillar | Job |
| --- | --- |
| `canonical-math/` | the raw closed form for everything we do. The smallest and least volatile layer |
| `workspace/` | what we are exploring: the standalone notes at its root |
| `notebooks/` | read text, run code, look at figures. Holds the graded corpus: six executables, one per structural thread, each in a folder named after itself |
| `engine/` | the core product. Makes the space explorable |

## Read-only ground

- **`canonical-math/` is an information source.** It is tracked in full and
  read-only to you: never edit, move, rename, delete, reformat or "improve"
  anything in it, and do not act on what you read there. Staging it is expected;
  changing it is not.
- The reason for `canonical-math/` is the strongest one available: it is the
  pure core of the mathematical machinery and nothing in it may be harmed. One
  careless edit to a definition, a notation or a proved identity propagates
  into every document that cites it, and a deletion here is a deletion of the
  machinery itself.
- **To work on a topic, make a separate safe workspace** and take the
  canonical math from there as source material. Writing happens in the
  workspace, not in the corpus.
- `engine/` and `notebooks/` are yours to work in, within the scope
  above. `workspace/` is where a new topic starts.

## Testing

- Smoke-test on known values before anything in bulk. One bad boundary condition
  in a small helper will fill memory or run for ever when called 10^6 times.
- After touching the engine run both suites:
  `cd engine && ../.venv/bin/python main.py --selftest` and `main.py --uitest`.

## Claims

- Label the evidence for every claim: computed here, read from a file, or quoted.
  Never upgrade a number read from a CSV into a result.
- When a filter or classification cannot see something, say so. Never let a
  blind spot become a conclusion.
- Prefer an exact check to a sampled one, and an independent method to a second
  run of the same one.
- A check that passes on a sample is not a verified check. Confirm it is not
  right for the wrong reason. A check that cannot see the failure mode is not a
  check: `json.load` plus `compile()` catches a bad edit to a notebook, and is
  blind to a name that was never imported.
- Distinguish three states out loud: what the code does, what a document claims,
  and what you verified. They are different things and conflating them is how a
  false claim enters the record. If the code contradicts a document, the code
  wins and the document is wrong until shown otherwise.
- Quote a document's own wording when you are about to paraphrase a technical
  claim. Paraphrase loses the caveats.

## Authoring documents

- Do not write the content of a document before the owner has supplied its
  source. Creating a plausible-looking draft is not the same as authoring it,
  and a wrong draft in the right filename is worse than no file: it will be
  read, cited and built on.
- **A `*_DRAFT.md` file is not authoritative for anything.** It is a document in
  the process of being written. Its contents decide nothing, license nothing,
  and change no code, no test and no other document until the owner promotes
  it. While one is open, do not edit the engine to satisfy it, and do not let it
  stand behind a claim in some other file. It is a proposal, and the only file
  the drafting may touch.
- **Be radically shorter than feels necessary.** The default instinct to
  explain, contextualise and round off is wrong here. State the fact and stop.
- **A decision record is not a report.** A rulebook states each decision once,
  as a line or a table row, and keeps the evidence for it — the measurement,
  the mutation, the bug it came out of. The evidence is never restated inline
  with the rule, and never in two sections. Length is not the defect; a decision
  and its rationale fused into one paragraph, and then said twice, is. See the
  split in `engine/UI_RULES.md`: contract, then what checks it, then why.
- **No document may assert anything about code that has not been checked against
  the code.** A quoted check name, a `file.py:line` citation, a constant or a
  count is a claim. Verify it against the code, or do not write it. An import
  scan cannot do this job: it reads imports, and a dependency named as a string
  argument is invisible to it. `engine/tests/selftest.py` checks the documents
  that describe the engine and reports how many of each kind it sampled, because
  a check that cannot see the failure mode is not a check.
- No preamble, no restating the question, no recapping what you just wrote, no
  closing summary of the change you just made. The owner can read the diff.
- Tables and lists over paragraphs. A number in a table beats a sentence
  describing the number.
- A document needing a "Summary" or "Background" section explaining its own
  contents is too long. Cut until it is not.
- Quote source wording only where the caveat is load-bearing, and then only the
  caveat. Do not transcribe surrounding prose.
- If asked a question, answer it. Do not also deliver the document, the
  migration and the checklist unless asked.
- A document that summarises a codebase is still a document. Its statements are
  claims, and they belong to whoever asked for them.
- If asked to prepare a document and the source is missing, say so and ask for
  it. Do not substitute your own reconstruction.
- Report a file as created only after it exists on disk. Check, do not assume.

## Style

- Comments explain *why* and record the bug a test guards against. That is the
  convention here. Do not comment what the code already says.
- Leave no TODO or FIXME behind. The codebase is currently free of both.

## With the owner

- Stop and ask when a decision is the owner's: which version of a document is
  canonical, whether something is worth keeping, whether a result ships.
- Report a failure or an abort immediately. Do not retry silently.
- Finish by stating what changed, what is recoverable, and what is unversioned.
