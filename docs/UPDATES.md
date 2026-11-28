# Update check (prepared, not released)

Status: the checking and verifying logic is written and tested in Python (`server/shimmy_acad/updates.py`, `tests/test_updates.py`). Nothing calls it yet, the release builder does not write the manifest yet, and no release is made from this. Back to the [tool guide](TOOLS.md).

## What the user sees

When the server starts, or when the user asks, Claude checks a release list. If a newer release is on the user's channel, Claude says so in one line, and asks: "Version 0.2.4 (stable) is available. Download it?" It never installs by itself. It downloads only after a yes.

- A **stable** user is offered only stable releases.
- An **experimental** user is offered both, newest first.
- The check runs at most once a day and is cached. It can be turned off with an environment variable (to be added with the wiring).

## Where the code runs

Only the Python server checks and downloads. The AutoCAD plugin (`ShimmyBridge.dll`) does not need to change for this: it keeps reporting its build, and `mcp-check` already compares it with the server's version.

Installing is a separate step, and cannot be done while AutoCAD runs: AutoCAD locks the loaded DLL, and the running server holds its own files. The plan:

1. The download goes to `%LOCALAPPDATA%\ShimmyACAD2027\updates\<version>\`, and is checked (below).
2. The user closes AutoCAD and the MCP client, then runs an install script that copies the verified files in. The script is in the release, so it can be read before it runs.
3. The user reopens AutoCAD and runs `SHIMMYSTART`. `mcp-check` shows the versions.

Users who installed with the `.mcpb` get the new extension through Claude Desktop. The zip and the `.mcpb` must be from the same version.

## The release list

A JSON file at one fixed `https://` address, written by `tools/make_release.py` when a release is made. Schema 1:

```json
{
  "schema": 1,
  "releases": [
    {"version": "0.2.4", "channel": "stable", "published": "2026-12-01",
     "zip_url": "https://.../ShimmyCAD-MCP-0.2.4.zip", "size": 1234567,
     "sha256": "<64 hex characters>", "notes_url": "https://..."}
  ]
}
```

The module refuses the whole list if one entry is wrong. A bad entry could hide a newer stable release, so a partly read list is not trusted.

## How a download is checked

1. Only `https://` addresses, including the one a redirect ends at.
2. The size must match the list, and the download stops if it runs over.
3. The SHA-256 must match the list. A file that fails is deleted.
4. Before unpacking, every name inside the zip is checked: no absolute paths, no drive letters, no `..`.

**What this does not protect against.** The list and the zip come from the same host. If that host were taken over, an attacker could change both. The checks above catch damaged downloads and mistakes. They do not catch a changed release.

## Stronger checks (decision needed)

| Option | Protects against | Cost |
|---|---|---|
| Authenticode signing of `ShimmyBridge.dll` (SignPath, in progress) | A changed DLL, checked with `Get-AuthenticodeSignature` against the publisher | Waiting for SignPath; the install script checks it |
| Signed release list: an offline Ed25519 key signs the list; the public key is in the server | A changed list or zip, even if the host is taken over | One key to keep safe; one extra Python package (`cryptography`) |
| The hash record already in the repo (`security/HASH_CHECK.md`) | A changed file in the repo, checked by someone who has the repo | Not yet linked to the download |

Proposed: the signed release list, plus the SignPath signature for the DLL when it is active. Either alone is a partial answer.

## Open decisions

1. Where the release list is hosted: GitHub Pages (the web page already uses it) or the raw file on `main`. A commit to `main` would change the list, so Pages is the cleaner choice.
2. Channels: are experimental builds published the same way, or only on a branch?
3. Signed list: approve the Ed25519 key approach, and who keeps the key.
4. Whether the daily check should run without asking, or only when the user asks.

## Not done yet

- Tools for the check and download (`acad_check_update`, `acad_download_update`, which needs `confirm=true`).
- The install script.
- The manifest step in `tools/make_release.py`.
- Tests of a real download from the release host.
- `security/HASH_CHECK.md` is not changed. It is updated only for a release, as now.
