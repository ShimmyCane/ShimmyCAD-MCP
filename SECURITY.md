# Security

ShimmyCAD MCP lets an AI model change drawings on your computer. It is experimental. Use copies of drawings and keep backups.

## Reporting a problem

Use **Report a vulnerability** on this repository's **Security** tab (GitHub private vulnerability reporting). If that button is not there, open an issue that asks for a private contact, **without** the details of the problem.

Never include drawings, client information, tokens or unedited logs in a public issue.

Only the latest version on the main branch is maintained. There is no promised response time.

## What protects you, and what does not

Read [Safety and limits](README.md#7-safety-and-limits). In short:

- The bridge accepts connections from your own computer only and needs a token that changes each run.
- The token is stored in your Windows user profile. Any program running as you can read it.
- The `confirm` flags are set by the AI model. Your real control is Claude's tool permission prompt.
- Some edits, and saving the current drawing inside the allowed folders, need no confirmation.
- **Releases 0.2.2 and earlier:** `acad_save`, and close with save, can overwrite a different drawing. Save in AutoCAD itself, or use `acad_save_as` with the intended path. Fixed in 0.2.3: update both the extension and `ShimmyBridge.dll`.
- `acad_send_command` bypasses the folder and confirm checks. It is off unless you turn it on.
- Anything the tools read from a drawing is sent to the AI service. Text inside an untrusted drawing could try to steer the model.

## Safe use

- Do not auto-approve tools that erase, save, close, bind, detach or redefine.
- Leave `SHIMMY_ALLOW_SENDCOMMAND` unset.
- Add only folders you trust to `SHIMMY_ALLOWED_ROOTS`.
- Project folders (version 0.2.3 on) keep each chat's changes and files in one folder. They rely on Claude passing its own project ID and asking before it sets a confirm flag, so keep reviewing tool permission prompts.
- Run `SHIMMYSTOP` when you are done.
- Load a `ShimmyBridge.dll` only if you built it yourself, or it came from this project's own [release](Releases.md). Releases are not digitally signed; compare the SHA-256 listed there.
- Check client confidentiality terms before using this on client drawings.

## Checking files

[security/HASH_CHECK.md](security/HASH_CHECK.md) records a SHA-256 value for each release zip, published folder and file. Run `python security/hash_check.py` to compare. It shows accidental changes and damaged copies; it cannot prove anything against someone who can change both the files and the record. Releases are not digitally signed.

## For contributors

Do not commit secrets, real drawings, logs, or personal details. PDFs, images and DWGs are ignored by default because they can carry hidden names and paths.
