---
name: shimmycad-guide-build
description: "Run mcp-guide: build the SHIMMYCAD MCP GUIDE sheets (DWG and PDF) with the ShimmyCAD MCP. Use when asked to build or rebuild the MCP guide."
---

# ShimmyCAD: build the MCP Guide

Works with the downloaded extension or a copy of the project (set up with its quick start, including the `guide` extra).

1. Check the connection with `acad_ping` and `acad_status`. If the tools include `acad_start_project`, start this chat's project first (ask where and what to call it): the guide is saved in it.
2. Tell the user: the build creates new drawings and takes over AutoCAD for a few minutes. Ask them to save their work and not to click in AutoCAD. **Wait for a yes.**
3. Call `acad_build_mcp_guide` with `confirm=true`.
4. Tell them to come back after a quick coffee break. Do not call other AutoCAD tools while it runs.
5. When asked, call `acad_mcp_guide_status`.
6. **Done:** give the PDF and DWG paths. A finished build does not prove that every sample is right: ask the user to check the PDF by eye. Status words on the sheets are set by review, not measured by the build.
7. **Failed:** report the recent log lines. Do not retry without asking, and do not close or delete drawings to force it through.

## Before publishing a guide
- Check every sheet for personal names, folder paths and client details.
- A DWG stores the Windows user name inside the file. Do not publish one without cleaning it.
- Replacing the published PDF is the user's decision.
