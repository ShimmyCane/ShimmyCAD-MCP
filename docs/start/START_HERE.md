# Start here

ShimmyCAD MCP lets Claude draw and edit in a running AutoCAD on your PC. You describe the drawing work in plain words;
Claude calls the tools; AutoCAD does the drawing. You stay in charge: every change is in a drawing you can check,
and anything that deletes or overwrites asks first.

Pick the page that fits you.

| You are | Read this |
|---|---|
| I use AutoCAD every day, and AI and MCP are new to me | [For AutoCAD users](FOR_AUTODESK_USERS.md) |
| I know MCP, Claude or another AI tool, and AutoCAD is new to me | [For MCP users](FOR_MCP_USERS.md) |
| I want the files from GitHub, and git is new to me | [Git for newcomers](GIT_FOR_NEWCOMERS.md) |
| I am an AI model or an agent working on this repository | [AGENTS.md](../../AGENTS.md) (and [other models](../OTHER_LLMS.md)) |
| I want to know what does not work yet | [Limits](../LIMITS.md) |

The fastest route to a working setup is the **Quick start** in the [README](../../README.md#2-quick-start). It has
eight steps, from installing the extension to running `/mcp-check`.

## Words used in these pages

- **MCP** (Model Context Protocol): a standard way for an AI app such as Claude to use tools from another program.
  ShimmyCAD MCP is one such server.
- **Tool**: one action Claude can take, such as "add a line" or "save as". There are about 100.
- **Plug-in** (`ShimmyBridge.dll`): a small program loaded inside AutoCAD. It does the drawing work.
- **Bridge**: the local connection between the server and the plug-in. It runs on your PC only.
- **Project folder**: the folder where a chat's drawings are kept. Claude works inside it.
- **Confirm**: a tool that deletes or overwrites needs you to say yes. Claude will ask.
- **Handle**: AutoCAD's ID for one object in a drawing. Tools use it to find the object.
- **Ribbon**: the tabs and panels across the top of AutoCAD (Home, Annotate, Insert, Output). The
  [ribbon catalogue](../ribbon.json) groups the tools the same way, so a drafter can find a tool by its tab.
