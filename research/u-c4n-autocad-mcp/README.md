# U-C4N/Autocad-MCP ("AutoCAD MCP Pro"): research folder

Read on 2026-11-28 from a shallow clone of the public `main` branch (commit `6f6a538`), with the repository's own
README, CLAUDE.md, ADRs and analysis documents. Nothing was copied into this project. The licence is MIT; any idea
taken from it should be re-derived and credited, not pasted.

Their tree is larger than ours: about 300 test files, a 161-file `engineering/` package, 82 benchmark files, 50 docs.
This folder is an analysis, not a plan for theirs. Our build stays separate and tuned to our own work.

## Contents

| File | What it answers |
|---|---|
| [analysis.md](analysis.md) | How they approach things: architecture, tool surface, verification, speed, safety, and where they are tuned. |
| [comparison.md](comparison.md) | Side by side with ShimmyCAD MCP, and what to borrow, adapt or leave. |
| [tool-index-question.md](tool-index-question.md) | Does a short index that loads descriptions on demand save time, or only tokens? Their numbers, and ours. |

## Short version

- Their core idea is a **dual engine**: live AutoCAD through COM on Windows, or headless DXF through ezdxf anywhere.
  We use a bridge plug-in inside AutoCAD. Different trade-offs, both valid.
- Their tuning is **mechanical, P&ID, and architectural floor plans with takeoffs**, plus standards data (ISO GD&T,
  ISA-5.1, ISO 13567 layers). Ours is **small-scale architectural sheets and guides**, imperial, with review mode.
- They publish their **limits** on the README ("What this release is bad at"). We should do the same.
- Their tool-discovery mode (6 tools listed instead of 253) is the clearest token saving in the repo. See the
  tool-index file.
- Their checks are mostly headless and deterministic; their live checks run on a real AutoCAD 2026 seat. Our
  quality tiers (see `tools/quality_check.py`) follow the same split.

## A note on the "500 comments"

The GitHub issue and comment list is not reachable from this session: the GitHub API returned an access error for
this repository, and the public API from the container was refused. So the review comments analysed here are the
repository's own review backlogs (`docs/analysis/track-a-review-backlog.md`, 383 lines, and the audit and triage
files), not the issue thread. If you want the issue thread read, attach the repository with push access through the
session's repository tool, or paste the comments in.
