# Handoff: Certificate Generator (by theStarkCoder)

**Handoff date:** 2026-12-14, 18:45 PHT. **Owner:** Francis Alcala.
**Full context:** [README.md](README.md). This page gives you only what you need to start.

## State in one paragraph

The Windows tool works for **certificate generation**. Staff select one of two Canva
templates ("Canva appreciation" or "Food Safety attendance (DOST)") from a dropdown, enter seminar details (date as `MM-DD-YYYY`), and load an attendee CSV. The tool
creates a PNG and a PDF for each attendee, plus a combined PDF for printing; each
certificate has a plain-text QR code. **Email is optional** (off by default) and sends
through **Gmail** (App Password) or any **SMTP server**; it's tested only against a fake
server. The seminar date always opens as today. `dist\CertGen.exe` was rebuilt at 13:05,
and 129 tests pass. Both reviews and two
simplification passes are done. Source and project docs are maintained in
`thestarkcoder/cert-generator`, branch `init`. Generated certificates and real attendee data
remain excluded. Commits and pushes require Francis's explicit request.

## Do this first

1. Confirm the baseline. Expect `129 passed`.

   ```powershell
   Set-Location 'C:\git\validate\other_projects\cert-generator'
   .\.venv\Scripts\python -m pytest -q
   ```

2. Ask Francis what to work on. Likely candidates are in the table below.

## Open work, highest priority first

| ID | Priority | What | Fix direction |
|---|---|---|---|
| n/a | Check | Real Gmail or SMTP test send | Francis runs **Send test (3)**; company networks may block ports 587, 465, and 25 |
| n/a | Done | GitHub check-in | Source and project docs are on branch `init`; generated certificates and real attendee data are excluded |
| Q-003 | Decision | Attendee data retention (PRD) | Francis or the organizer answers before real attendee data is used |
| Q-006 | Decision | Which sending account staff use, and whether attendee data may go through it (PRD) | Francis or the organizer answers before real email use |
| n/a | Check | Phone scan of a printed QR code; a run on another staff PC | Manual |
| n/a | Check | Francis previews and generates with the Food Safety template | Confirm the layout on a real run, then print one certificate and scan the QR |
| n/a | P3 | Window is about 1,000 px tall in SMTP mode | Shrink the body box or add scrolling if it doesn't fit a staff screen |
| n/a | Note | `samples\output\` (earlier certificates) is missing; cause unknown | Check OneDrive's recycle bin if needed |

## Guardrails

- **Only commit or push when Francis explicitly asks.**
- **Don't send email** or run **Send to attendees**. Only Francis sends real email.
- **Never save or print passwords.** Gmail and SMTP passwords stay in memory only.
- **Never commit or change generated certificate folders** or real attendee lists.
- **Close `CertGen.exe` before you rebuild.** Ask Francis; stop processes by PID only.
- **Don't add `--clean` to the PyInstaller call.** It fails under OneDrive. To force a fresh
  build, run `Remove-Item -Recurse -Force build\CertGen`.
- **New templates:** follow "New certificate template" in `.github\copilot-instructions.md`;
  render a short name, a long name, and every capital letter before handing over.
- **Use TDD for fixes.** Write a test, watch it fail, fix the code, then run the full suite.
- **Ask before you change the design.** Change the PRD only through the PRD workflow
  (preview, then save after Francis confirms).
- Write documentation in Google style. Use PHT for times.

## Key paths

| What | Path (relative to the project root) |
|---|---|
| Source | `src\certgen\` |
| Tests | `tests\` |
| Template catalog | `templates\catalog.json`, `templates\images\`, `templates\configs\` |
| Build | `build.ps1` (tests, `dist\CertGen.exe`, and asset copies) |
| Staff guide | `README.md` |
| Task record | `docs\README.md` |
| Reviews | `docs\review-2026-12-10.md`, `docs\review-2-2026-12-10.md` (both fixed) |
| Design and plan | `docs\superpowers\specs\`, `docs\superpowers\plans\` |
| PRD (draft) | `.planning\prd\seminar-certificate-generator.md` |
| Copilot instructions | `.github\copilot-instructions.md` |
| Git ignore rules | `.gitignore` |
| Second brain | `C:\git\Obsidian Vault\Knowledgebase\Personal\Side business\Run the seminar certificate generator.md` |

## Resume prompt

Paste this into a new session:

> Resume the Certificate Generator project at
> `C:\git\validate\other_projects\cert-generator`. Read `docs\HANDOFF.md`, then
> `docs\README.md`. Run the test suite to confirm 129 tests pass. Then ask me what to work
> on next. Commit or push only if I explicitly ask. Don't send email or touch real attendee data.

## When the handoff changes

After each work session, update the state paragraph, the open-work table, the test count,
and the handoff date. Record decisions in the Decisions table in `docs\README.md`.
