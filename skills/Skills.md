# ShimmyCAD public skills

A **skill** is a short set of instructions that Claude loads when a task matches it. These help Claude use [ShimmyCAD MCP](../README.md) carefully. They do not install the MCP: do the [quick start](../README.md#2-quick-start) first.

Last reviewed 2026-11-25, against package version 0.2.3.

| Skill | Use it for |
|---|---|
| [shimmycad-connect](shimmycad-connect/SKILL.md) | Checking that Claude, the server and AutoCAD are talking |
| [shimmycad-drafting](shimmycad-drafting/SKILL.md) | Drawing and editing safely, and checking the result |
| [shimmycad-sheets-and-plot](shimmycad-sheets-and-plot/SKILL.md) | Layouts, viewports, page setups and PDF plots |
| [shimmycad-guide-build](shimmycad-guide-build/SKILL.md) | Building the MCP Guide sheets |

## How to use them

**Copy into your own setup.** Copy a whole skill folder (not only the file):

| Where | Who gets it |
|---|---|
| `<your project>\.claude\skills\` | Claude Code in that project |
| `%USERPROFILE%\.claude\skills\` | Claude Code in all your projects |

For example, in PowerShell from this folder:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse .\shimmycad-drafting "$env:USERPROFILE\.claude\skills\"
```

Restart the Claude Code session if the skill does not appear. Type `/shimmycad-drafting` to call it, or let Claude pick it up from your request. See [Claude Code skills](https://code.claude.com/docs/en/skills).

**Or reference it.** Without copying, tell Claude: *"Follow skills/shimmycad-drafting/SKILL.md."*

Copies do not update themselves. Read a skill before you use it, and before you take an update: a skill is instructions that Claude will follow.

## What these are not

These are the published versions, for other people. They are not necessarily the skills used to develop this project. A skill cannot enforce safety: it guides Claude, while your tool permission prompt is what stops an action. Read [Safety and limits](../README.md#7-safety-and-limits).
