# How U-C4N/Autocad-MCP ("AutoCAD MCP Pro") approaches the problem

Source: their README (v1.8 snapshot), CLAUDE.md, `docs/adr/0001`, `docs/analysis/` (recon dossier, diagnostics, roadmap,
audit verification, track A review backlog), `benchmarks/README.md`, and the layout of `discovery/`, `backends/`,
`engineering/`, `scripts/`, `tests/`. Facts are stated as they appear there; numbers are their own measurements.

## 1. What it is

- FastMCP 3.0 server, Python 3.11+, MIT licence. Listed as 257 tools, 13 resources and 5 prompt templates in the 1.8
  snapshot (their own README says the registered count is the authority; their CLAUDE.md says do not hardcode it).
- Published on PyPI as `autocad-mcp-pro`, with a CI badge and a Discord. Public star count was about 400 at the time
  of the search (from the search result, not checked on the page).
- Two engines behind one typed contract:
  - **COM** (`backends/com_backend.py`): attaches to a running AutoCAD 2026 (Windows) or starts one.
  - **ezdxf** (`backends/ezdxf_backend.py`): headless, works on macOS and Linux, reads and writes DXF. DWG reading
    needs the ODA File Converter or `accoreconsole`.
- The contract is `backends/contracts/` (23 modules, one per domain). Capabilities that one engine lacks are
  marked with `@capability(key, reason=...)`, which refuses by name rather than doing nothing. 45 capability keys;
  a test keeps both engines' key sets equal.

## 2. Tool surface: how they keep the token cost down

This is their most useful idea for us. Their numbers, measured with `benchmarks/token_suite.py`:

| Advertised surface | Tools listed | Prompt payload (tokens, estimate) |
|---|---:|---:|
| Full catalogue (`DISCOVERY_MODE=off`) | 253 | 59,138 |
| Packs `core,mech` | 207 | 46,767 |
| Profile `lean` | 68 | 16,182 |
| Discovery mode, the default since 1.8.0 | 6 | 1,026 |

In discovery mode the client sees `search_tools`, `describe_tool`, `call_tool` and three pinned tools. Every other
tool stays callable by name through `call_tool`. The search is backed by an authored corpus: 207 AutoCAD command
names and 1,479 synonym phrases, with a test that refuses a tool without an entry. Their reason: "A drafter searches
for `FILLET`, not `entity_fillet`". Before the corpus, a stock search found none of the tools.

Also: a description over 800 characters is shown as its opening paragraphs, with `Details: describe_tool.` for the rest.
Tokens are offline ratio estimates, not tokenizer counts; they say so, and `--tokenizer anthropic` counts for real.

## 3. Verification: "a score is not an acceptance"

This is the part of their design we have not built, and it lines up with the review-depth work.

- A requirement set is written first (`drawing_preflight`: id, quantity, target with unit, feature, source), and
  stored inside the DWG (`drawing_plan(persist_requirements=True)`).
- Generators tag every entity with the feature it belongs to (`mech_part_draw`).
- `drawing_verify_requirements` measures the document and answers pass / fail / unknown / ambiguous. A requirement
  that cannot be bound to a feature is `unknown`, not a pass. A report full of `unknown` means better selectors.
- `drawing_critique` runs drafting checks over every entity. It is a score, not an acceptance.
- `drawing_finalize` returns a 0 to 100 score, and with `requirements=` a failed requirement blocks it whatever the score.
- `drawing_deliver` exports, reopens and measures the file again. A manifest hash lets a later call tell whether the
  delivered file has changed.

Our review-depth flags are a lighter version of this: heuristic flags on each result, never blocking.

## 4. Durability, undo and checkpoints

- **Operation journal** (`journal.sqlite3` under the state folder): every mutating call is recorded, so a client
  operation ID replays after a restart. A call that was running when the server died answers `requires_reconcile`.
  Arguments are kept up to 4,096 bytes, or as a digest with `JOURNAL_ARGS=digest`.
- **Checkpoints**: on headless DXF, a snapshot at a save, open, rollback batch or explicit `checkpoint_create`. On live
  AutoCAD, a `Document.Export` snapshot at explicit points and before risky bulk edits. A live checkpoint restores as
  a new document, not in place.
- They are candid that live undo is weaker than headless: `UNDO` marks are "best effort", recorded in ADR 0001 with
  the rule that would justify a native .NET worker (not met on the measurements so far).

Relevance to us: our review-mode reject works from our own change log, not from a checkpoint. Their live checkpoint
(a full export at a point) is a different and heavier route to the same goal. Worth comparing the cost when we
build reject.

## 5. Speed, and what they say about it

- They benchmark against their own previous tag, 83 deterministic checks, each in its own subprocess. v1.8.0: 83/83.
- Headless entity creation is **slower than v1.4.0** (1.25× to 1.38× on their workloads) and they say so in the
  README's "bad at" section, with a table. Roadmap criterion 7 "is not met and moves to 1.7.1".
- COM speed-ups: 2.9× (batch create) and 3.8× (batch delete) against targets of 5×, and an 8.9% single-create
  change against a 30% target. They report the misses.
- Other MCP servers are compared on the same matrix, using their pinned published reports, which are not re-scored.

## 6. Domain tuning: where they are fixed

| Area | What they built | Notes from their own docs |
|---|---|---|
| Mechanical | Feature tables, GD&T (ISO), part drawing, `mech_part_revise` | DIN 471/472, DIN 509, DIN 332, ISO 3601-2 tables ship **empty** until licensed copies are transcribed. A wrong groove diameter is worse than a missing one. |
| P&ID | ISA-5.1 symbols, a graph, routing (orthogonal, obstacle-aware), `pid_project` across sheets | Routing is "blind" by default. Readers were tuned on one synthetic pair and one real pair. |
| Architecture | Walls, doors, stairs, furniture and sanitary blocks, schedules, ISO 13567 layer names | Furniture sizes are **nominal**. The stair rule is a design check, "never a building code". Layer colours are their own convention. Labels in English or Turkish. |
| Takeoffs | Layout length (rectilinear minimum spanning tree plus a vertical allowance), cable and panel estimates | Estimates, labelled as such. Cable sections only from the user's own rules. |
| Engineering layers | `engineering/layers.py`: mech, pid, iso13567 sets, ISO 128 lineweights | Their recon found that line weights were truncated to 0 by `int()` in `layer_create`. The recon reports it; this read did not check the fix. |

Their floor plans and walls are the part closest to our world, and it is not ours: we exclude walls, doors and
windows on purpose (see our schematic). Our small-scale architecture work is sheet-based: guides, title blocks,
outlines, revision clouds, review tracking.

## 7. Safety stance

- Raw commands are a **guardrail, not a security boundary**. Their README says so in the rejection message. A
  36-verb denylist, and `DANGEROUS_COMMANDS_ENABLED=true` turns it off. Their advice: `TOOL_DENYLIST=system_run_command,system_run_lisp`.
- Path validation is per tool, and with `ALLOWED_PATHS` empty it is nearly unbounded: their README says "Set
  `ALLOWED_PATHS`" in bold.
- An HTTP guard for the HTTP transport, and tool and write-path policies.

Our stance is stricter on paths (project folders, confirm flags, outside-folder rules) and stricter on raw commands
(off until a flag is set). Their denylist approach would be weaker than ours.

## 8. Testing and release discipline

- 7,583 collected tests (their README) across unit, fault-injection, contract, drift and live smoke files.
- Live smoke scripts (`scripts/smoke_*_com.py`, 14 of them) that assert on a real AutoCAD 2026 seat through one harness
  that only attaches to the seat and uses its own documents.
- A capability contract test, a token budget gate in CI, a `check_doc_numbers.py` script that keeps README numbers
  in step with the code, and a `check_dist_contents.py` for the package.
- Their own recon said the COM backend and the section module had zero coverage at one point. That is a warning
  that the live path needs its own tests.

## 9. Their own list of what is wrong

From the README's "What this release is bad at" section, paraphrased:
- Headless creation is slower than 1.4.0.
- Four mechanical tables are empty.
- Undo after a restart is only as fine as the checkpoints.
- Part revision refuses what it cannot rebuild.
- Live speed-ups miss three of four targets.
- Takeoffs are estimates.
- Verification says `unknown` when it cannot bind a feature.
- The live revision counter sees the operator's object edits only in some cases.
- Journal writes to disk; an unusable store degrades silently to memory.
- A damaged DXF is recovered only when asked, and only partly.
- No Plant 3D (the maintainer does not use it).
- No REGION or 2D booleans headlessly; one substitute loses 28% of the area on a test shape.
- `system_run_command` is not a security boundary.
- Path validation is unscoped until `ALLOWED_PATHS` is set.
- Non-AutoCAD ProgIDs (BricsCAD, ZWCAD, GstarCAD) are unverified.
- The live engine starts AutoCAD on the first call unless `CAD_LAUNCH=never`.

We should match this kind of page for our own release. Our current limits are scattered in docs and not measured.
