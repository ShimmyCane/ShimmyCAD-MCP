# Git for newcomers

You want the ShimmyCAD MCP files, or you want to contribute. You do not need to know git to get the software. Start
with the first section.

## Just want the files? Download the zip

You do not need git. On the [Releases page](../../Releases.md), download the zip for the version marked **Stable**.
Right-click the zip and choose **Extract All**. Keep the folder somewhere you will not move it, such as `Documents`.

Check the download matches the recorded checksum (the SHA-256 on the Releases page). In PowerShell:

```powershell
Get-FileHash .\ShimmyCAD-MCP-0.2.3.zip -Algorithm SHA256
```

The long number it prints must match the one on the page. If it does not, do not use the file; download it again.

## Words you will see in git

| Word | Plain meaning |
|---|---|
| repository (repo) | The project folder with its full history |
| clone | Make a copy of a repo on your PC |
| commit | A saved step, with a message saying what changed |
| branch | A separate line of work, such as a try-out |
| pull request (PR) | A proposal to merge a branch into the main line, with a discussion |
| draft PR | A PR that is not ready for review yet |
| main | The main line, the version others use |

## Get the code with git

1. Install **Git for Windows** from git-scm.com. Keep the defaults.
2. Open PowerShell in a folder you want the project in, and run:

   ```powershell
   git clone https://github.com/ShimmyCane/ShimmyCAD-MCP.git
   cd ShimmyCAD-MCP
   git status
   ```

   `git status` should say the working tree is clean. If it lists files you did not change, ask before you go on.
3. To see the work in progress, list the branches and switch to one:

   ```powershell
   git branch -a
   git switch claude/ecstatic-goldberg-jqgpa2
   ```

   Switching branches changes the files on disk. Commit or stash your own changes first.

## Do not

- Do not edit files in `security/HASH_CHECK.md`. A script writes that file.
- Do not commit drawings, client files, tokens or personal details. The `.gitignore` keeps most of them out; check
  `git status` before every commit.
- Do not use `git push --force` on a shared branch.

## Getting help

Open an issue on the repository, and say what you did, what you expected, and what happened. Paste the error text,
not a screenshot of a screen full of it.
