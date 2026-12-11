# Question: does a short index of tools save time, or only tokens?

## Short answer

It saves **tokens** reliably. It can cost **time** as well, because each tool the model needs becomes one or two extra
round trips. Whether that is a net saving depends on the session, and on whether the prompt cache is warm.

## What their design does

Their default lists six tools: `search_tools`, `describe_tool`, `call_tool`, and three pinned tools. The model searches,
reads the description of the one it wants, then calls it through `call_tool`. Every other tool stays callable by name.
Their measured prompt payload is 1,026 tokens against 59,138 for the full list of 253 tools (their method, an offline
ratio estimate).

## The trade-off

| | Full list (ours, all groups) | Index (their design) | Group loading (ours, now) |
|---|---|---|---|
| Tokens of tool definitions per turn | about 25,000 (estimate) | about 1,000 (their figure) | 8,000 to 11,000 (estimate) |
| Calls to reach a tool the model already knows | 1 | 2 to 3 (`search_tools`, `describe_tool`, `call_tool`) | 1 |
| Argument checking | The client checks each tool's schema | `call_tool` wraps the arguments; the model reads the schema from `describe_tool` and can get it wrong | The client checks each tool's schema |
| Wrong tool choice | Shows all names and descriptions | Depends on search; a missed synonym means the tool is hard to find (their corpus exists for this reason) | Shows the tools in the groups loaded; a missing group means a missing tool |
| Prompt caching | Tool list is the same each turn, so it is cached after the first | Also cacheable | Same, per group setting |

Two cautions:

1. **Caching changes the arithmetic.** Their figures are the *uncached* cost. If the tool list is cached, the per-turn
   saving is much smaller, and the extra round trips can cost more time than the tokens save. Their README says this
   too: prompt caching "amortises the idle term".
2. **Extra round trips are paid by the drafter.** Each one is latency, and the model reads search results, which
   costs more tokens than the saving on a short task.

## What we decided

- **Group loading now** (`SHIMMY_TOOL_GROUPS`, already built). It is deterministic: a tool is either listed or not, so
  no extra calls and no search corpus. A drafter picks the group for the job, and `core` is always there.
- **No index for now.** With 104 tools, the group sets already cut the list by two thirds to a half. An index needs a
  synonym corpus, which is real work, and it adds round trips to every task that uses a tool outside the first search.
- **Measure before deciding more.** The right test is end to end: the same task in a chat, with each setting, counting
  tool calls, time and total tokens. Our bench tier can run the probe cases but not a chat, so this stays a manual test
  (see `docs/MANUAL_CHECKS.md`, the "Claude chat" section, which asks to check the tool list size).
- **If we build an index later**, keep the full schema for the tools a task needs, and index only the rest.

## What would change this

- If a session routinely uses more than about 40 tools, an index starts to pay.
- If the prompt cache is cold on most turns (for example, many short chats), the token saving grows.
- If clients handle `call_tool` wrappers well with schemas attached, the argument risk falls.
