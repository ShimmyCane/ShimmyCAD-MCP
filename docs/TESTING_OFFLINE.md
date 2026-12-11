# Testing without AutoCAD

Back to the [tool guide](TOOLS.md).

## What runs without AutoCAD

- **Server logic and argument checks:** every `acad_*` tool checks its inputs and builds its request in Python.
- **The socket protocol:** `tests/test_offline_and_review.py` runs real tool calls through the bridge client to a
  fake plugin on the loopback address. The fake plugin returns canned replies, so the replies are whatever the test sets.
- **Tool groups** (`SHIMMY_TOOL_GROUPS`) and **review depth** (`acad_review_depth`).
- **Review mode rules** (`server/shimmy_acad/review.py`) and **update checks** (`server/shimmy_acad/updates.py`).

Run all the unit tests with `python -m pytest -q`. Ten tests need `matplotlib` for the PDF renderer and fail
without it. Install it with the `test` extra to run them.

## What needs AutoCAD and Windows

- Whether AutoCAD draws what the tool says. The fake plugin only echoes replies.
- Building the plugin (`ShimmyBridge.dll`). It needs .NET 10 and the AutoCAD SDK DLLs, and is not built in
  a Linux container.
- Live tests: `tests/live_suite_2027.py` and `tests/probe.py` draw in an open drawing.

## Tool groups: the token saving

Every tool description is sent to the model on each turn. Measured on the current build (characters, roughly
4 per token):

| `SHIMMY_TOOL_GROUPS` | Tools | About tokens per turn |
|---|---|---|
| `all` (default) | 104 | 25,000 |
| `core,draw` | 47 | 11,000 |
| `core,sheets` | 38 | 8,500 |
| `core,edit` | 41 | 8,000 |

Groups: `core` (always on), `draw`, `edit`, `blocks`, `sheets`, `guide`, `raw`, `other`.
A tool that is not in any named group falls into `other`. Tests fail if a tool is missing from the table.

## Review depth: checks on each result

| Depth | Checks | Output |
|---|---|---|
| `off` | none | results as they are |
| `quick` (default) | AutoCAD warnings, zero changes, a write with no handle | `review` field only when a check flags |
| `standard` | quick, plus empty query results and malformed handles | `review` field only when a check flags |
| `deep` | standard, plus writes not read back and numbers that look wrong | `review` on every result |

The `confidence` is a heuristic: it starts at 1.0 and loses a fixed weight per kind of flag. It is not a
probability that the drawing is right. The weights should be tuned against real cases before anyone relies on them.
