# Task record: Certificate Generator (by theStarkCoder)

Resume entry point for a new session. For a short start-here page, read
[HANDOFF.md](HANDOFF.md). This file has the full context. All times are Philippine Time
(PHT, UTC+8). Last updated 2026-12-14, 19:07 PHT.

## Task

- **Request (2026-12-10):** Build a Windows tool that automates seminar attendance
  certificates. It uses Canva PNG or JPEG exports, a CSV of attendees, and a QR code that
  holds the certificate details. Optionally, it emails each attendee their certificate.
- **Owner:** Francis Alcala. This is a personal side project, not Validate infrastructure.
- **Users:** Francis and non-technical organizing staff on company-managed Windows PCs.
- **Project folder:** `C:\git\others\cert-generator`.
- **GitHub repository:** `thestarkcoder/cert-generator`, branch `init`. Source and project
  docs are checked in; commits and pushes require Francis's explicit request.
- **Ticket:** n/a.
- **Status (2026-12-14, 18:45):**
  - Certificate generation works with two templates: "Canva appreciation" and
    "Food Safety attendance (DOST)". `dist\CertGen.exe` was rebuilt at 13:05, and 129 tests
    pass.
  - Source and project docs are checked in on branch `init`; generated certificates and
    real attendee data remain excluded.
  - Names in italic fonts now fit (the 13:05 fix for "Name too long to fit").
  - Email is optional and off by default. It sends through **Gmail** (App Password) or any
    **SMTP server**; classic Outlook was removed. No real email has been sent yet.
  - Both code reviews and two simplification passes (ponytail review and audit) are done.
  - The draft PRD is current (FR-003 updated 13:10); it isn't approved.
  - Source and project docs are checked in on `init`; generated certificates and real
    attendee data remain excluded.

### Current behavior

1. Select a design from the **Certificate template** dropdown. `templates\catalog.json`
   pairs each design's image with its placement config.
2. Enter the seminar title, venue, date (`MM-DD-YYYY`), and instructor. The date always
   opens as today's date; title, venue, and instructor are remembered.
3. Browse to an attendee CSV: `Name` is required and `Email` is optional.
4. Select **Preview**, then **Generate certificates**. Both reread the CSV, so edits saved
   in Excel apply without browsing again. Generating again for the same seminar deletes the
   old outputs first, and stops before rendering if one of them is open.
5. Output goes to `<output>\<YYYY-MM-DD>_<title-slug>\`:
   - `png\NNN_<name>.png` and `pdf\NNN_<name>.pdf` for each attendee. `NNN` is the data
     row (spreadsheet row minus the header), so the first attendee is `001`.
   - `all_certificates.pdf`, for printing.
   - `manifest.csv`.
6. Optional email: select **Send emails**, choose **Gmail** or **SMTP server**, enter the
   account details (passwords are never saved), send a test, then **Send to attendees**.
7. QR content is plain text, one item per line: heading, name, seminar, date, venue, and
   instructor. The QR code can be forged; Francis accepted this.

## Analysis

### Requirements (gathered 2026-12-10, 15:00 to 15:20; later changes noted)

| Topic | Decision | Source |
|---|---|---|
| QR purpose | Attendees, employers, and others scan it to see attendance details | Francis |
| QR proof | Plain text, so anyone can forge it | Francis (forgery risk accepted) |
| CSV | `Name` required, `Email` optional. Seminar details are entered once per run | Proposal, accepted |
| Placement | A JSON config for each design, plus Preview. Since 2026-12-10, a catalog pairs each image with its config | Francis |
| Outputs | PNG and PDF for each attendee, plus a combined PDF | Francis |
| Email | Optional toggle, PNG attachment, about 200 emails per seminar. Since 2026-12-13, through Gmail or SMTP | Francis |
| Stack | Python, Tkinter, single PyInstaller `.exe` | Francis |
| Sample template | 2000x1414 px, about 171 DPI. QR goes in the right margin (`x=1620, y=560, size=300`) | Pixel scan and Francis |
| Seminar details on the image | None; they're only in the QR code | Francis |
| Staff PCs | Company-managed. (The original "one Outlook account" assumption no longer applies.) | Francis |

### Architecture

| Module | Responsibility |
|---|---|
| `src\certgen\models.py` | `Attendee`, `RowError`, `SeminarDetails`, `format_date` |
| `src\certgen\catalog.py` | Reads `templates\catalog.json` into `{name: (image, config)}`. When frozen, the path is relative to the `.exe` |
| `src\certgen\config.py` | `load_config(path, template_image)` validates a placement config against the image the catalog supplies. Fonts resolve beside the config, then in Windows fonts, then in per-user fonts |
| `src\certgen\attendees.py` | Loads the CSV (UTF-8, then strict cp1252 unless the bytes contain UTF-8 sequences), numbers rows as the spreadsheet does, validates single email addresses, and warns about duplicates |
| `src\certgen\qr.py` | Builds the QR text and the QR image |
| `src\certgen\render.py` | Flattens the template, checks that the font has every character, shrinks the name until its ink fits the box (`_position` nudges italic overhang back inside), and pastes the QR code |
| `src\certgen\output.py` | Batch folder, PNG, PDF, combined PDF (`img2pdf` from files), and manifest; clears old outputs first |
| `src\certgen\mailer.py` | `smtp_settings`/`gmail_settings` validation, `SmtpClient` (`smtplib`, one reused connection, closed with `contextlib.closing`), `NotSentError` for definite failures, durable send log, and lock file |
| `src\certgen\settings.py` | Remembered values in `%APPDATA%\CertGen\settings.json` (never passwords) |
| `src\certgen\gui.py` | Tkinter window; work runs in a thread and reports through a queue. The app name is `APP_NAME` in `__init__.py` |
| `build.ps1` | Runs tests, builds with PyInstaller (spec in `build\`, absolute `src` path), and copies `templates\`, `samples\attendees.csv`, and `README.md` into `dist\` |
| `.github\copilot-instructions.md` | Commands, architecture, conventions, and common-change checklists for future sessions |
| `.gitignore` | Keeps build output, caches, logs, and attendee data (all CSVs except the sample, `output\` folders, manifests, send logs) out of Git |

### Evidence log

| Time | Evidence |
|---|---|
| 2026-12-10 16:20 | The sample QR code decoded with zxing-cpp (installed temporarily) to the exact UTF-8 text, including `José Peña` |
| 2026-12-10 16:46 | Review 1 reproduced its findings with a fake mail client and temporary files |
| 2026-12-10 17:2x | A test email failed with "Classic Outlook desktop is not available" |
| 2026-12-10 17:2x | `olk` (new Outlook) was running. Classic `OUTLOOK.EXE` 16.0.20527.20194 is installed, and the `Outlook.Application` COM class is registered (64-bit) |
| 2026-12-10 17:2x | Read-only COM check: `Dispatch("Outlook.Application")` failed with HRESULT `0x80080005`. No message was created |
| 2026-12-10 17:44 | Packaged catalog lookup returned the 2000x1414 image and its paired config. The `.exe` opened and responded |
| 2026-12-10 18:30 | Review 2 completed. The suite passed with 111 tests |
| 2026-12-13 23:20 | Review 2 fixes: 17 tests failed before the change and passed after it; 117 passed in total |
| 2026-12-13 23:40 | Google docs checked: App Passwords need 2-Step Verification and may be unavailable for work or school accounts; personal Gmail allows about 500 recipients a day |
| 2026-12-13 23:45 | SMTP and Gmail email: new tests failed first, then 131 passed, also with pywin32 uninstalled. GUI screenshots checked for both modes |
| 2026-12-14 00:06 | `.gitignore` tested in a throwaway repo: attendee CSVs, `output\`, manifests, send logs, `dist\`, and caches are ignored; source, docs, templates, and `samples\attendees.csv` are tracked |
| 2026-12-14 00:06 | `samples\output\` (earlier generated certificates) no longer exists. This session didn't delete it, and no command ran in it |
| 2026-12-14 00:10 | Francis's `%APPDATA%\CertGen\settings.json` still stores the date as `2026-12-10` (ISO). Only that field was read |
| 2026-12-14 00:22 | After the audit cuts: 129 passed, pyflakes clean, `.exe` rebuilt and launched with the app title |
| 2026-12-14 12:45 | `fs_template_01.png`: 2000x1414 RGB, about 171 DPI. Pixel scan: name band `y 600 to 760` is blank; text column starts at `x 602`, paragraph ends at `x 1901`; title color `#19377B`; lower right `1600..1940, 1000..1340` is blank |
| 2026-12-14 12:52 | Francis's color sample is `#1EA9E1`, bold italic |
| 2026-12-14 13:00 | Francis's Preview failed: "Name too long to fit: Ana Cruz". Reproduced: Segoe UI Bold Italic glyph boxes start at -5 to -7 px for `A`, `J`, `X`, `Z`, `À` to `Æ` (Pillow `getbbox`, anchor `lm`). Moving or widening the box didn't help, because the anchor moves with it |
| 2026-12-14 13:02 | Reference layout measured from Francis's image: name about 705 px wide (80 pt), QR about 200 px near `x 1655, y 1076`, QR color about `#1A3474` (navy) |
| 2026-12-14 13:05 | After the fix: every capital fits; a 276-character QR fits a 220 px box; the date field opens as `12-14-2026`; 129 passed; pyflakes clean; `.exe` rebuilt |

## Root cause

### Email test failure ("Classic Outlook desktop is not available")

- **Confirmed:** COM activation of `Outlook.Application` fails with `0x80080005`
  (`CO_E_SERVER_EXEC_FAILURE`). New Outlook doesn't provide COM automation.
- **Possible, not verified:** New Outlook is the active client and classic Outlook can't
  start as a COM server; a privilege-level mismatch; or company policy.
- **Resolution (2026-12-13):** Francis chose Gmail and SMTP sending, so the COM failure no
  longer matters. Classic Outlook support and pywin32 were removed.

### Review findings

- **Review 1 (fixed 2026-12-10):** recipient lists accepted as one address; lossy cp1252
  fallback; `sent` written after the send (crash window); editable path fields; nested
  build copies. See [review-2026-12-10.md](review-2026-12-10.md).
- **Review 2 (fixed 2026-12-13):** stale certificates survived regeneration; mostly UTF-8
  files garbled by the cp1252 fallback; font lookup used the working directory and missed
  per-user fonts; PyInstaller rewrote `CertGen.spec` in the project root on every build.
  See [review-2-2026-12-10.md](review-2-2026-12-10.md).

### Italic names failed to fit (fixed 2026-12-14)

- **Symptom:** Preview on the Food Safety template showed "Name too long to fit: Ana Cruz".
- **Confirmed root cause:** Italic glyphs such as `A` lean left of their origin. Left-aligned
  names were anchored at the box's left edge, and `_fits` required the ink to stay inside
  the box, so the lean failed the check at every font size. The name length didn't matter.
- **Fix:** `render.py` checks whether the ink's width and height fit, then nudges the text
  inside the box (`_position`). Text that already fit isn't moved, so existing templates
  render the same.

### Missing `samples\output\` (open)

- **Confirmed:** The folder existed on 2026-12-10 and was gone at 00:06 on 2026-12-14.
- **Unknown:** Who or what removed it. No session command targeted it. Check OneDrive's
  recycle bin or version history if the certificates are still needed.

## Plan

- **Design (approved 2026-12-10):**
  [superpowers/specs/2026-12-10-cert-generator-design.md](superpowers/specs/2026-12-10-cert-generator-design.md).
  It's a snapshot; the changes below supersede parts of it.
- **Implementation plan (8 tasks):**
  [superpowers/plans/2026-12-10-cert-generator.md](superpowers/plans/2026-12-10-cert-generator.md)
- **PRD (Draft, not approved; cleaned up 2026-12-14):**
  `..\.planning\prd\seminar-certificate-generator.md`
- **Approved changes after the design:** app name; template catalog; `MM-DD-YYYY` input;
  Gmail and SMTP email instead of classic Outlook; passwords never saved; review fixes;
  `001` file numbering; simplification cuts; a second template (Food Safety, DOST); the
  seminar date always opens as today.
- **Execution:** Native (inline), test-first. The original ledger is at
  `..\.superpowers\sdd\2026-12-10-cert-generator\progress.md`.

## Implementation

| When (PHT) | Change | Verification |
|---|---|---|
| 2026-12-10 15:45 to 16:25 | Plan tasks 1 to 8 built with TDD: config, CSV, QR, renderer, output, mailer, GUI and settings, samples, README, `.exe` | 79 passed; GUI smoke test with a fake Outlook; `.exe` launched |
| 2026-12-10 16:25 to 16:42 | Final-review fixes; README prerequisites; first simplification (-19 lines); app name | Red then green; rebuilt |
| 2026-12-10 17:09 | Review 1 fixes: single-address validation, strict cp1252, `sending` journal with `fsync`, `uncertain` and `retry` states, `send_log.lock`, read-only path fields, idempotent build copy | 96 passed; rebuilt; launch check |
| 2026-12-10 17:44 | Template catalog, dropdown, **Reload templates**; `MM-DD-YYYY` input | 111 passed; packaged lookup; launch check |
| 2026-12-13 23:20 | Review 2 fixes (all 6): clear old outputs and stop early on a locked file; reject mixed-encoding CSVs; spreadsheet row numbers; reread the CSV; per-user fonts; no working-directory fonts. Also `fit_font` steps by 1 and the spec moved to `build\` | 117 passed; rebuilt and launched |
| 2026-12-13 23:45 | Email via **Gmail** (App Password, `smtp.gmail.com:587` STARTTLS) or **SMTP server** (STARTTLS, SSL/TLS, or None with a warning). Outlook and pywin32 removed. Refused, connect, and sign-in errors record `failed` (retried next run); a dropped connection records `uncertain`. Staff README email sections rewritten | 131 passed; screenshots of both modes; rebuilt and launched |
| 2026-12-13 23:50 | File names back to `001` (`certificate_stem` uses spreadsheet row minus 1) | Tests failed first, then passed; real CSV check |
| 2026-12-13 23:55 to 2026-12-14 00:04 | `.github\copilot-instructions.md`: commands, architecture, conventions, and common-change checklists | Documented single-test and keyword commands run |
| 2026-12-14 00:05 | PRD revision: Gmail and SMTP (FR-018, FR-019, NFR-012, NFR-013, Q-006), catalog, dates, review fixes | Saved file matches the confirmed preview; IDs and cited tests checked |
| 2026-12-14 00:06 | `.gitignore` created; empty `run\` folder deleted | Throwaway-repo test of the ignore rules |
| 2026-12-14 00:13 | Ponytail review cuts (-32 lines): `__version__`, `catalog_path`, the saved-ISO-date display conversion, a duplicate test-address check, the `MailClient` Protocol, `SmtpClient.__enter__/__exit__` (now `contextlib.closing`), unused parameters; shorter send-key lookups | 130 passed; pyflakes clean; rebuilt and launched |
| 2026-12-14 00:20 | PRD cleanup: retired items in their own table, American spelling, refreshed numbers; FR-003 date-conversion sentence removed | Saved file matches the confirmed preview |
| 2026-12-14 13:05 | Italic-name fix and Food Safety layout. Root cause of "Name too long to fit: Ana Cruz": Segoe UI Bold Italic letters (`A`, `J`, `X`, `Z`, `À` to `Æ`) lean up to 7 px left of the anchor, and left-aligned text is anchored at the box edge, so the fit check failed at every size. `render.py` now fits by ink size and nudges overhanging text back inside the box (`_position` replaces `_fits`). Config: `segoeuiz.ttf`, 80 to 48 pt, `#1EA9E1`; QR `1640,1056,220`, foreground `#19377B`, matching Francis's reference. The seminar date now always opens as today and is no longer saved | Red then green (`test_italic_overhang_at_left_edge_still_fits_inside_box`, `test_seminar_date_always_opens_as_today`); every capital `A` to `Z` and `À` to `Þ` fits; a 276-character QR fits 220 px; preview matches the reference; 129 passed; pyflakes clean; rebuilt 13:05 |
| 2026-12-14 12:50 | Second template added: `templates\images\fs_template_01.png` (DOST Food Safety attendance, 2000x1414) with `configs\fs_template_01.json` and catalog entry "Food Safety attendance (DOST)". Name box `602,600,1300x160`, left-aligned, `segoeuib.ttf` 96 to 48 pt, `#1EA9E1` (light blue sampled from Francis's reference image, 12:52; was `#19377B`). QR `1600,1040,300` in the lower right, per Francis | Pixel scan confirmed the boxes are blank; rendered previews ("Ana Cruz" at 96 pt, a 39-character name at 69 pt); 129 passed; `dist\templates\` updated |
| 2026-12-14 00:22 | Ponytail audit cuts (-11 lines): `TemplateSource` became an `(image, config)` tuple; `load_config` requires the catalog image (no `template_image` key fallback); fixed SMTP timeout and slug length; stale build logs deleted | 129 passed (the removed fallback's test went with it); pyflakes clean; rebuilt and launched |

### Resume commands

```powershell
Set-Location 'C:\git\others\cert-generator'
.\.venv\Scripts\python -m pytest -q                        # expect 129 passed
.\.venv\Scripts\python -m pytest -q tests\test_output.py   # one file
$env:PYTHONPATH = "src"; .\.venv\Scripts\python -m certgen  # run from source
.\build.ps1                                                 # tests + dist\CertGen.exe
```

Close any running `CertGen.exe` before you rebuild. To force a fresh build, run
`Remove-Item -Recurse -Force build\CertGen` first; don't use `--clean` under OneDrive.

## Issues

| ID | Sev | Status | Summary |
|---|---|---|---|
| R1-01 to R1-05 | P1 to P3 | Fixed | Review 1 findings |
| R2-01 to R2-06 | P2 to P3 | Fixed | Review 2 findings |
| Email | n/a | Built, not verified live | Tested against a fake server only. Company networks may block ports 587, 465, and 25 |
| Saved date | Note | Resolved | The date is no longer saved; it always opens as today |
| `samples\output` | Note | Open | Earlier generated certificates are missing; cause unknown. See Root cause |
| Window height | P3 | Open | In **SMTP server** mode the window is about 1,000 px tall at 100% scaling; at 150% the send buttons may fall below a 1080p screen |
| Verification | n/a | Pending | Phone scan of a printed QR code; a run on another staff PC |
| PRD Q-003, Q-006 | n/a | Open | Data retention, and which sending account staff use. Both block production use |
| Italic fit | P1 | Fixed | "Name too long to fit" for italic fonts; see Root cause |
| Minors | P3 | Deferred | NFC name normalization |

## Decisions

| Date | Who | Decision | Why |
|---|---|---|---|
| 2026-12-10 | Francis | Plain-text QR code, no verification | Simple and offline. Forgery risk accepted |
| 2026-12-10 | Francis | JSON config placement, plus Preview | Simpler to build |
| 2026-12-10 | Francis | PNG and PDF per attendee, plus a combined PDF | Email and print |
| 2026-12-10 | Francis | Python, Tkinter, and a PyInstaller `.exe` | Familiar stack; no install for staff |
| 2026-12-10 | Francis | QR code in the right margin of the sample template | Largest white area |
| 2026-12-10 | Francis | Seminar details only in the QR code | They're already in the Canva export |
| 2026-12-10 | Francis | Email optional (toggle); classic Outlook; PNG attachment. Outlook superseded 2026-12-13 | Not every run needs email |
| 2026-12-10 | Francis | Keep the default Canva export resolution | Slightly soft prints accepted |
| 2026-12-10 | Francis | Native (inline) plan execution | Cheaper; one final review |
| 2026-12-10 | Francis | Apply the first simplification recommendations | Fewer lines, same behavior |
| 2026-12-10 | Francis | App name `Certificate Generator (by theStarkCoder)` | Branding. The `.exe` stays `CertGen.exe`; settings stay in `%APPDATA%\CertGen` |
| 2026-12-10 | Francis | Fix all review 1 findings | Duplicate-send and wrong-recipient risks |
| 2026-12-10 | Francis | Seminar date input `MM-DD-YYYY` | Preference. Folders keep ISO dates |
| 2026-12-10 | Francis | Template catalog dropdown (`templates\catalog.json`) | Choose a design; its config is paired automatically |
| 2026-12-10 | Francis | Generation only (superseded 2026-12-13) | No app registration or SMTP access at the time |
| 2026-12-13 | Francis | Task docs live in the project's `docs\` folder; the PRD stays in `.planning\prd\` | Self-contained project; the PRD workflow owns `.planning\prd\` |
| 2026-12-13 | Francis | Fix all review 2 findings | Stale certificates and garbled names reach attendees |
| 2026-12-13 | Francis | Email through Gmail (App Password over SMTP) or an SMTP server; remove classic Outlook | Outlook COM fails on this PC; no Graph or app registration |
| 2026-12-13 | Francis | Passwords asked each session, kept in memory only | Nothing secret is stored on disk |
| 2026-12-13 | Francis | Allow unencrypted SMTP (`None`), with a warning | Internal relays |
| 2026-12-13 | Francis | File names start at `001`; messages and the manifest keep spreadsheet rows | Familiar numbering for staff |
| 2026-12-14 | Francis | Apply the ponytail review cuts, including removing the saved-ISO-date conversion | Less code; the tool was never deployed |
| 2026-12-14 | Francis | Check the project in to GitHub on `init`; add a `.gitignore`; delete the empty `run\` folder | Version control; keep attendee data and binaries out of Git |
| 2026-12-14 | Francis | PRD cleanup | Readability; retired items separated |
| 2026-12-14 | Francis | Apply the ponytail audit cuts | Less code, same behavior |
| 2026-12-14 | Francis | Food Safety template: QR in the lower right; name in light blue `#1EA9E1`, Segoe UI Bold Italic; layout per his reference image | Match the DOST design |
| 2026-12-14 | Francis | Seminar date always opens as today's date (`MM-DD-YYYY`); it isn't remembered. (Replaced a brief request for a fixed `03-17-2025` default.) | A stale remembered date was showing |

Assistant calls, which Francis can override:

- Send log keyed by name and email; uncertain sends are never retried automatically.
- Refused, connect, and sign-in failures are retried on the next run.
- Output folder named by the seminar date; regenerating deletes old outputs first.
- Gmail is a preset of the same SMTP client. Default send method is **Gmail**; default
  SMTP port 587 with STARTTLS; 5-second delay between emails.
- Long names shrink 1 pt at a time, and the row fails below `min_font_size`.
- The template image always comes from the catalog, never from the config file.
- The `.gitignore` ignores every CSV except `samples\attendees.csv`, so real attendee lists
  can't be committed by accident. Publish `CertGen.exe` as a GitHub release asset, not in Git.

## Next steps

1. Send a real test email with **Gmail** (App Password) from a network that allows port 587.
2. Print one certificate and scan its QR code with a phone.
3. Answer PRD Q-003 (data retention) and Q-006 (sending account) before real use.
4. No repository setup remains. Future commits and pushes require Francis's explicit
   request; generated certificates and real attendee data remain excluded.
5. Optional: find out what happened to `samples\output\`; shrink the email section if the
   window doesn't fit a staff screen.

## References

- Start here: [HANDOFF.md](HANDOFF.md)
- Staff guide: [`..\README.md`](../README.md)
- Review 1: [review-2026-12-10.md](review-2026-12-10.md)
- Review 2: [review-2-2026-12-10.md](review-2-2026-12-10.md)
- Design: [superpowers/specs/2026-12-10-cert-generator-design.md](superpowers/specs/2026-12-10-cert-generator-design.md)
- Plan: [superpowers/plans/2026-12-10-cert-generator.md](superpowers/plans/2026-12-10-cert-generator.md)
- PRD: `..\.planning\prd\seminar-certificate-generator.md`
- Copilot instructions: `..\.github\copilot-instructions.md`
- Execution ledger: `..\.superpowers\sdd\2026-12-10-cert-generator\progress.md`
- Second-brain note: `C:\git\Obsidian Vault\Knowledgebase\Personal\Side business\Run the seminar certificate generator.md`
- Google: [Sign in with app passwords](https://support.google.com/accounts/answer/185833),
  [Gmail sending limits](https://support.google.com/mail/answer/22839)
