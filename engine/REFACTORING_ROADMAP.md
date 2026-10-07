# Refactoring Roadmap

## Executive Summary
- Current state: ~7,290 lines in engine/, 4,826 in tests/
- Target: Modular, testable, maintainable architecture
- Guiding principle: Extract, don't rewrite

## Priority 1: Extract UI Components from ui_main.py (2,665 lines)

| Component | Target Module | Lines | Rationale |
|-----------|--------------|-------|-----------|
| Popover system | `popover.py` | ~150 | Reusable, isolated |
| Inspector | `inspector.py` | ~200 | Separate hover/selection logic |
| Action bar / view snaps / fly hint | `toolbar.py` | ~200 | UI chrome separate from logic |
| Rule bar / status / scheduling | `rulebar.py` | ~150 | Rule input separate from canvas |
| Mouse schema / camera | `camera.py` | ~200 | VisPy integration separate |
| Session persistence | `session.py` | ~150 | Separate from UI class |

**Estimated reduction**: ~1,050 lines from `ui_main.py`

## Priority 2: Split filter_engine.py (1,414 lines)

| Component | Target Module | Lines | Rationale |
|-----------|--------------|-------|-----------|
| Rule AST parsing/eval | `rule_parser.py` | ~250 | Pure logic, highly testable |
| Macro management | `macro_store.py` | ~150 | Already separate but logic split |
| Focus channels/expression | `focus.py` | ~150 | Separate from mask logic |
| Series/user data | `series_store.py` | ~100 | Already exists |

## Priority 3: Rule Help → Markdown
- Current: HTML generation in `rule_help.py`
- Target: `rule_help.py` renders markdown from structured data
- Auto-generate from live namespace + metadata

## Priority 4: Centralize UI Constants
- `engine/theme.py` for: `SERIES_PALETTE`, `PRESETS`, `VIEW_CUBE`, fonts, colors, `VIEW_CUBE`, `ZOOM_NOTCH`, etc.
- Remove from `filter_engine.py` and `ui_main.py`

## Priority 5: vispy_canvas.py Cleanup
- Remove engine knowledge leaks (fibre_colors, channel priority logic)
- Pure rendering: takes arrays + colours, renders
- Channel priority: `series > neutral` (no fibre)

## Testing Strategy
- All tests must pass after each extraction
- Add unit tests for extracted modules
- `selftest` + `uitest` must remain green throughout

## Timeline
- Week 1: UI constants + theme module
- Week 2: Extract popover + inspector
- Week 3: Extract toolbar + rulebar
- Week 4: Split filter_engine rule parser
- Week 5: Rule help markdown renderer
- Week 6: vispy_canvas cleanup + integration testing