# Releases

For **users** of ShimmyCAD MCP. One zip file holds everything you download. You do not need the rest of this project, a Claude store, Git or programming tools.

How to install, test and use it: [User guide](docs/USER_GUIDE.md), or open `index.html`.

## Current download

<!-- current:start -->
| | |
|---|---|
| **Download** | [ShimmyCAD-MCP-0.2.3.zip](downloads/ShimmyCAD-MCP-0.2.3.zip) |
| Version | 0.2.3 (experimental) |
| Built | 2026-11-25 |
| Size | 1.2 MB |
| For | AutoCAD 2026 and 2027, Claude Desktop, Windows |
| SHA-256 | `1f7e160c90387ebfe90719dc21e17afb69c6d567cf4d10a51171067ef04284f3` |
<!-- current:end -->

## Earlier releases

<!-- previous:start -->
No earlier zip is kept in `downloads/` yet.
<!-- previous:end -->

To check any zip against the record, see [the hash check](security/HASH_CHECK.md).

## What is in the zip

| File | What it is for |
|---|---|
| `index.html` | The how-to. Open it in your web browser. |
| `1 Install AutoCAD plugin.bat` | Puts the plugin where AutoCAD loads it automatically |
| `ShimmyBridge.bundle` (folder) | The AutoCAD plugin, for 2026 and 2027 |
| `2 ShimmyCAD.mcpb` | The Claude Desktop extension. Double-click to install. |
| `MCP Guide.pdf` | Sample sheets showing what the tools can and cannot do |
| `Uninstall AutoCAD plugin.bat` | Removes the plugin |
| `LICENSE` | MIT license |

The download is small. On first use, Claude Desktop downloads the Python parts it needs, which are not in the zip.

## Before you trust a download
- Get it only from the official project.
- To check that the file is intact, compare its SHA-256 with the value above. In PowerShell: `Get-FileHash .\ShimmyCAD-MCP-<version>.zip`
- The plugin is **not digitally signed** yet, so Windows or AutoCAD may warn you. See the code signing policy below.

## Code signing policy

ShimmyCAD MCP has chosen the [SignPath Foundation](https://signpath.org) for code signing. **Signing is not active yet: current downloads are unsigned.**

For now, download the zip and accept the warning. Do this only if the download came from the official project and its SHA-256 matches.

- **Windows** may warn when you run the downloaded installer script. Choose to run it.
- **AutoCAD** may say that the plugin is not signed. Choose to load it.

**Team roles:** the owners of the project's GitHub repository commit, review and approve releases.

**Privacy:** the AutoCAD plugin accepts connections only from your own PC. The first start downloads Python packages from the internet. What the tools return, which can include drawing text and file paths, goes to Claude under [Anthropic's privacy policy](https://www.anthropic.com/legal/privacy).

## History

| Version | Date | Notes |
|---|---|---|
<!-- history:start -->
| 0.2.3 | 2026-11-25 | Fixes saving over the wrong drawing, saving opened drawings and block import. Adds a project folder for each chat. |
| 0.2.2 | 2026-11-25 | The zip can also be uploaded to Claude as a plugin. Adds the code signing policy. |
| 0.2.1 | 2026-11-25 | Adds mcp-guide, a first test that draws the sample sheets. Fixes tool error messages not reaching Claude. Not yet tried on a clean PC. |
| 0.2.0 | 2026-11-25 | First experimental build. Never published. Its zip was not kept. |
<!-- history:end -->

Full change list for developers: [CHANGELOG.md](CHANGELOG.md).

## Do I need to publish it in a Claude store?

No. As of November 2026, a `.mcpb` file can be shared directly and installed by double-clicking it. According to [Claude's documentation](https://claude.com/docs/connectors/building/mcpb), the directory no longer accepts `.mcpb` submissions. Listing there is optional and would mean packaging the project as a [plugin](https://claude.com/docs/plugins/submit), which this download is not. A `.mcpb` file is for Claude Desktop. Claude Code users can [install from source](README.md#install-from-source).

## For the maintainer: make a release
In Claude Code, `/release-make` walks through these steps, where that project skill is present.

1. Set the version in `pyproject.toml`.
2. Run `.venv\Scripts\python.exe tools\make_release.py --notes "What changed"`. It checks the guide PDF for personal details, builds both plugin DLLs without local folder paths, packs the extension, scans the package, writes the zip to `downloads/`, then updates this page, the README and `index.html`.
3. Test the zip on a PC without the development setup.
4. Look at every sheet of the guide PDF for personal details.
5. Commit `downloads/`, `security/`, `Releases.md`, `README.md`, `assets/site/` and `index.html` together.

Before building, the version must already be set in `pyproject.toml`, the README (two places) and a `CHANGELOG.md` heading. The script stops if a check fails, and keeps a zip only after the README and web pages are up to date. Earlier zips stay in `downloads/`; replacing an existing version needs `--replace-unpublished`.
