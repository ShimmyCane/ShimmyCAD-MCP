# Side by side: U-C4N/Autocad-MCP and ShimmyCAD MCP

Our facts are from this repository as of 2026-11-28 (branch `claude/ecstatic-goldberg-jqgpa2`, PR #1 open as draft).
Their facts are from `analysis.md` in this folder. Token figures are not directly comparable: they count their
own tool list with a ratio estimate, and we count ours by characters divided by 4.

| Topic | U-C4N AutoCAD MCP Pro | ShimmyCAD MCP |
|---|---|---|
| Licence | MIT | MIT |
| Scale | 257 tools (1.8 snapshot); about 300 test files | 104 tools; 369 unit tests passing, 10 failing (7 need `matplotlib`, 3 are pre-existing save-rule failures) |
| How it reaches AutoCAD | Out-of-process COM from Python, attaches to or starts AutoCAD. Plus a headless ezdxf engine. | A plug-in (`ShimmyBridge.dll`) loaded inside AutoCAD by NETLOAD, talking over a loopback socket with a per-run token. Windows and AutoCAD only. |
| Headless / no AutoCAD | Yes, ezdxf engine (DXF, and DWG via ODA or accoreconsole) | No. Server logic and protocol are testable with a fake plugin; drawing behaviour needs AutoCAD. |
| Tool surface | Discovery mode: 6 tools listed by default; all callable through `call_tool` | Groups by `SHIMMY_TOOL_GROUPS`; all 104 listed by default; `core` always on |
| Token figures (their method / ours) | 59,138 for 253 tools; 1,026 in discovery | About 25,000 for all 104; 8,000 to 11,000 for group sets (estimate) |
| Tool search | Authored synonym corpus (1,479 phrases) so a drafter's words find the tool | None. Names and descriptions only. |
| Architecture focus | Mechanical, P&ID, floor plans with takeoffs, standards tables | Small-scale architectural sheets: guides, title blocks, outlines, revision clouds, project folders |
| Units | Metric standards (ISO, DIN, ISA); imperial not checked in this read | Imperial, by rule (CLAUDE.md) |
| Walls, doors, windows | Yes (architecture track) | No. Out of scope on purpose. |
| Standards data | DIN, ISO, ISA tables; empty where no licensed copy yet | No standards tables |
| Verification | Requirement set stored in the drawing; pass / fail / unknown / ambiguous; blocking acceptance | Review-depth flags on each result (heuristic, never blocking). No requirement set. |
| Review and change tracking | Checkpoints; live `Document.Export` snapshot; no tracked-change view | Review mode (designed, not built): deletes moved to round layers, rev clouds on new work, change log, branch saves |
| Undo | Journal and checkpoints; durable on disk; live undo is "best effort" | Planned: reject from our own change log |
| Safety of raw commands | Denylist, a guardrail not a boundary; flag can disable the denylist | `acad_send_command` off until its flag is on; confirm flags on destructive tools |
| File paths | `ALLOWED_PATHS` (empty by default, so nearly unbounded: they tell users to set it) | Project folders per chat; outside-folder rule asks first |
| Limits page | Published, measured, in the README | Scattered across docs; to be consolidated (see `tools/quality_check.py` and `docs/MANUAL_CHECKS.md`) |
| Benchmarks | 83 headless checks, token budget gate in CI, live smoke scripts, competitor matrix | 369 unit tests; probe cases (17) on a live seat; no benchmark matrix |
| Release process | PyPI, CI badge, Discord | Zip plus `.mcpb`, hash record, signing pending (SignPath); update check designed, not built |

## What to borrow (ideas only, re-derived and credited)

1. **Short index for tools.** Their discovery design is the clearest token saving. Our group loading is simpler and
   deterministic; see `tool-index-question.md` for the trade-off and what we decided.
2. **A published "bad at" page** with measured numbers. Our `docs/TESTING_OFFLINE.md` and the manual checklist are a
   start. A limits page belongs in the release.
3. **Acceptance versus score.** A check that can block a result, separate from a score. Our review-depth flags do
   not block. Keep them advisory for now; a blocking check needs a requirement set, which we do not have.
4. **Synonym corpus for tool search.** If we ever add search, a drafter's words ("fillet", "revision cloud",
   "title block") should find the tools. Their 1,479-phrase corpus with a coverage test is a good model.
5. **Requirement set stored in the drawing.** Relevant to our sheet guides: a sheet's checklist could live in the DWG
   as an XRECORD, the way their `drawing_plan(persist_requirements=True)` does. Later, not now.
6. **Coverage test that refuses a tool with no entry.** We already have a version: `test_every_tool_is_in_a_named_group`
   in `tests/test_offline_and_review.py`, and the same check in `tools/quality_check.py`.
7. **Double-entry for standards data.** Their rule: a table row is typed twice by two named people, checked against
   invariants, then generated. Relevant only if we ever carry standard sizes. For architectural nominal sizes, we
   should label them nominal, as they do.
8. **Honest refusals by name.** A capability the engine lacks is refused with a reason, not silently skipped.
   Our bridge should do the same for AutoCAD versions that lack a command.

## What not to borrow

- Their headless engine. Our users work in AutoCAD on Windows; a second engine doubles the surface to test.
- Their denylist as a safety layer. It is a guardrail they say is not a boundary. Our confirm flags and project
  folders are stricter and should stay that way.
- Their architecture scope (walls, doors, stairs). It conflicts with our stated scope.
- Their 1.8 release process. It is built for a PyPI package; ours is a zip with a hash record and a signing plan.

## Where we are tuned differently (on purpose)

- A drafter's small-scale architectural sheet: guides, sheet outlines, title blocks, PDF output and revision clouds.
- Imperial units, with no conversion.
- The review cycle: a tracked change view that a drafter can accept or reject, saving branch files on each toggle.
- Project folders per chat, so a chat's drawings stay in one place.
- Ownership and safety: a drafter reviews every destructive step.
