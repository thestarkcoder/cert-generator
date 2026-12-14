# PRD: Seminar certificate generator

**Status:** Draft, ready for human review, not approved | **Source request:** Francis Alcala, Copilot CLI session, 2026-12-10 | **Last updated:** 2026-12-14 | **Decision owner:** Francis Alcala

## Why

- **Problem and affected users:** Seminar organizers create attendance certificates by hand in Canva, one attendee at a time. With about 200 attendees per seminar, this is slow, and typing names by hand risks spelling errors and sending the wrong file. The primary users are Francis and non-technical organizing staff. Attendees, employers, and other people use the finished certificates. (S-002)
- **Outcome:** Staff turn one Canva template export and one attendee list into personalized certificates, with a QR code of attendance details, in one batch. They can then email each attendee their certificate without sending duplicates or the wrong file. (S-001, S-002)
- **Current state:**
  - No tool existed before 2026-12-10.
  - The repository has a working tool, "Certificate Generator (by theStarkCoder)": core modules, a Tkinter GUI, and a PyInstaller `CertGen.exe`. Its 130 unit tests passed locally on 2026-12-14. (S-005)
  - Email through classic Outlook failed on the development PC (COM error `0x80080005`). On 2026-12-13 it was replaced with Gmail and SMTP sending. (S-006, S-009)
  - A phone scan of a printed QR code and a real Gmail or SMTP send are not yet verified.
  - It isn't deployed to any staff PC yet.

| Success metric | Baseline | Target | Measurement method and window |
|---|---|---|---|
| Staff time to produce and send certificates for one seminar | TBD (Q-001) | TBD (Q-001) | Organizer self-report for the first 3 seminars after rollout |
| Wrong-recipient or duplicate certificate emails | TBD (Q-001) | 0 per seminar (proposed: an anti-goal in S-001) | Review `send_log.csv` and attendee complaints for each seminar, first 3 seminars |
| Rows that fail generation after Preview | n/a (new) | 0 per seminar (proposed) | `manifest.csv` `status=failed` count for each seminar |

## What

- **In scope:**
  - Windows 10 or 11 desktop tool for Francis and organizing staff.
  - Inputs: a template catalog (`templates\catalog.json`) that pairs each Canva PNG or JPEG export with its JSON placement config, an attendee CSV, and seminar details.
  - Outputs: a PNG and a PDF for each attendee, a combined print PDF, and a manifest.
  - Optional email through Gmail (App Password) or an SMTP server. (S-006)
- **Out of scope:** (S-001, S-002, S-006)
  - Tamper-proof or verifiable certificates.
  - Hosted verification pages, servers, or databases.
  - Canva API integration or template editing.
  - A drag-and-drop placement editor.
  - Printing seminar details on the certificate image. Those details are already in the Canva export.
  - macOS and Linux.
  - Email through classic or new Outlook, Microsoft Graph, or the Gmail API with OAuth.
  - Saving email passwords.
  - Code signing in v1.

### Functional requirements

| ID | Priority | Capability | Acceptance criteria | Evidence / status |
|---|---|---|---|---|
| FR-001 | Must | Load and validate a template config | **Given** a catalog entry that pairs an image with a JSON config (name box, font, size range, color, alignment, and QR box), **when** staff select it in the template dropdown, **then** the tool loads the pair and shows the image size. **Given** a missing key or file, a missing font, a box outside the image, a bad color, or bad alignment, **then** the tool shows one plain sentence that names the field or file, and Preview and Generate stay blocked until a valid template is selected. **Given** a font file name, **then** the tool looks beside the config, then in the Windows fonts folder, then in the user's per-user fonts folder, and never in the working directory. | S-001; S-002 (config file chosen); S-006 (catalog); S-007 (R2-05, R2-06) |
| FR-002 | Must | Import the attendee CSV | **Given** a CSV with a `Name` column (any case or spacing) and optional `Email`, saved as UTF-8, UTF-8 with BOM, or Excel cp1252, **when** loaded, **then** names display correctly, accented names included. **Given** a file that mixes UTF-8 with other bytes or can't be decoded, **then** loading stops, asks for a CSV UTF-8 export, and alters no name. **Then** blank rows are skipped, and blank names are listed as errors. **Then** invalid emails and duplicate name-email pairs are listed as warnings. Error and warning row numbers match the spreadsheet rows (header = row 1). **Given** the CSV is edited and saved after loading, **when** staff choose Preview or Generate, **then** the current file contents are used. **Given** no `Name` column, **then** loading fails with a clear message. | S-001; S-002 (CSV proposal accepted); S-007 (R2-02 to R2-04) |
| FR-003 | Must | Enter seminar details once per run | **Given** title, venue, date (`MM-DD-YYYY`), and instructor, **when** staff generate, **then** every QR code uses those values. **Then** the next session pre-fills title, venue, and instructor, and the date starts as today's date. **Given** an invalid date, such as `2026-12-05` or `02-30-2026`, **then** generation doesn't start, and the message shows the expected format. | S-001; S-006 (date format, 2026-12-10) |
| FR-004 | Must | Draw the attendee name | **Given** a name box, font, maximum size, minimum size, color, and alignment, **when** a certificate renders, **then** the name stays inside the box in that color and alignment. **Then** long names shrink in 1 pt steps. **Given** a name that doesn't fit at the minimum size, **then** that row fails with "Name too long to fit". | S-001; S-007 (step size) |
| FR-005 | Must | Block names with missing glyphs | **Given** a name with a character the font can't draw (for example `ễ` in Georgia Bold), **when** the row renders, **then** it fails with "Font `<file>` has no glyph for: ễ", and no certificate with placeholder boxes is produced. | S-001 anti-goal |
| FR-006 | Must | Generate and place a plain-text QR code | **Given** a configured QR box and heading, **when** a certificate renders, **then** the QR code sits at that position and size, and a scan shows exactly 6 lines: heading, `Name:`, `Seminar:`, `Date:` (for example "December 5, 2026"), `Venue:`, `Instructor:`. The default heading is "Certificate of Attendance". **Given** a QR box too small for the text, **then** the row fails with a size message. | S-001; S-002 |
| FR-007 | Must | Preview before the batch | **Given** a loaded config, CSV, and seminar details, **when** staff choose Preview for row N, **then** a window shows that attendee's finished certificate without writing output files. | S-001; S-002 (needed because staff edit pixel coordinates) |
| FR-008 | Must | Generate the batch output | **Given** N valid attendees, **when** staff run Generate, **then** the output folder contains N PNG files, N PDF files, `all_certificates.pdf` with N pages in CSV order, and `manifest.csv`. **Given** one failing row, **then** the other rows still generate, and the summary lists the failed row and reason. **Given** an earlier batch for the same seminar, **when** staff generate again, **then** its PNGs, PDFs, combined PDF, and manifest are replaced, and no stale certificate remains. **Given** one of those files is open in another program, **then** the tool asks staff to close it and creates no certificates. | S-001; S-002 (all three formats); S-007 (R2-01) |
| FR-009 | Must | Use predictable, unique output names | **When** a batch is generated, **then** the folder is `<YYYY-MM-DD>_<title-slug>`, and each file is `<NNN>_<name-slug>`, where NNN is the CSV data row (spreadsheet row minus the header, so the first attendee is `001`; a blank row still uses a number). **Given** two attendees with the same name, **then** their files don't overwrite each other. | S-001; S-006 (`001` numbering, 2026-12-13) |
| FR-010 | Must | Make email optional | **Given** the tool opens, **then** "Send emails" is off and all email controls are disabled. **When** staff turn it on, **then** the controls are enabled, and staff choose **Send with**: Gmail or SMTP server. Only the chosen method's fields are shown. | S-002 (toggle requested); S-006 |
| FR-011 | Must | Send a test batch | **Given** a valid test address, **when** staff choose Send test, **then** the first 3 successful certificates go to that address, with `[TEST] ` added to the subject. No attendee is emailed, and the send log doesn't record them. | S-001 |
| FR-013 | Must | Never send a certificate twice | **Given** a send that was interrupted (crash, closed app, or daily limit), **when** staff run Send to attendees again on the same folder, **then** attendees recorded as `sent` are skipped. **Then** attendees the server refused, or whose connection or sign-in failed (`failed`), are sent again. **Then** attendees whose outcome is unknown (`sending` or `uncertain`, for example after a dropped connection) are listed for review and aren't sent until staff record a reviewed `retry` or `sent`. **Given** the same name and email twice in the CSV, **then** only one email is sent. The same name and email always counts as one attendee, even if the CSV row order changes. | S-001 anti-goal; S-010 (review 1 journal); S-006 |
| FR-014 | Must | Check each attachment before sending | **Given** an attachment whose file name doesn't match the attendee's name slug, **when** sending, **then** that email isn't sent, and the row is logged as "Attachment does not match attendee". | S-001 anti-goal (wrong certificate) |
| FR-015 | Must | Skip attendees without a usable email | **Given** a missing or invalid email, **when** sending, **then** that row is skipped and counted in the summary. | S-001 |
| FR-016 | Should | Stop after repeated failures | **Given** 3 sends in a row fail, **when** sending, **then** the tool stops and reports that it stopped early. | Proposed: avoids repeated attempts at a mail-server limit or with wrong settings (S-001 constraint; S-008) |
| FR-017 | Should | Warn before regenerating after emails are sent | **Given** a folder whose send log shows sent emails, **when** staff choose Generate, **then** the tool asks "Emails were already sent from this folder. Regenerate anyway?" | S-001 |
| FR-018 | Must | Email attendees through Gmail or an SMTP server | **Given** a generated batch and a valid sending setup, **when** staff choose Send to attendees and confirm "Send N emails from `<sender>` through `<server>`?", **then** each attendee with a valid email receives their own PNG from that sender. The subject and body support `{name}`, `{title}`, `{date}`, `{venue}`, and `{instructor}`. Emails go out 5 seconds apart by default, and staff can change the delay. **Given** an unknown placeholder, **then** the tool sends nothing and names the placeholder. **Given** Gmail, **then** the tool uses `smtp.gmail.com` on port 587 with STARTTLS, and the Gmail address as both sign-in and From. | S-006 (2026-12-13); replaces FR-012 |
| FR-019 | Must | Configure the sending account | **Given** SMTP server mode, staff enter the server, port (1 to 65535), security (STARTTLS, SSL/TLS, or None), an optional username, a password, and a From address. **Given** Gmail mode, staff enter the Gmail address and an App Password; spaces in the App Password are ignored. **Given** a missing or invalid value (no server, bad port, invalid From, a username without a password, an invalid Gmail address, or an empty App Password), **then** nothing is sent, and the message names the field. **Given** security None, **then** the confirmation warns that the emails and password aren't encrypted. **Given** a rejected sign-in, **then** the message says to use an App Password for Gmail. **When** the tool reopens, **then** every email setting except passwords is pre-filled. | S-006 (2026-12-13); S-008 |

### Non-functional requirements

| ID | Priority | Quality or constraint | Verification | Evidence / status |
|---|---|---|---|---|
| NFR-001 | Must | Runs as one double-click `CertGen.exe` on Windows 10 or 11 without installing Python | Start the built `.exe` on a PC without Python | S-001; S-002 |
| NFR-002 | Must | Every user-facing error is one plain sentence, with no stack trace | Check GUI error paths manually, and check messages in unit tests | S-001 anti-goal |
| NFR-003 | Must | Attendee names and emails stay on the PC, except emails sent to the configured mail server; no other network calls; no telemetry | Code inspection: `smtplib` is the only network use | S-001 non-goals; proposed for privacy; S-006 |
| NFR-004 | Must | Memory use for 200 attendees stays bounded: the combined PDF is built from PNG files on disk, not from images in memory | Unit test `test_combined_pdf_built_from_files`, plus a manual 200-row run | Proposed; S-004 |
| NFR-005 | Must | QR codes scan with stock iOS and Android camera apps when printed at A4 (QR about 4.4 cm on the sample template) | Manual phone scan of a printed sample | S-002 (attendees and employers scan it); S-003 |
| NFR-006 | Must | The send log is append-only. Before each send, the tool durably records a `sending` entry (flushed and synced), then the outcome, so a crash never loses a sent record or triggers an automatic resend | Unit tests `test_interrupted_send_is_not_automatically_retried`, `test_durable_journal_failure_prevents_send`, and `test_rerun_skips_sent` | S-001; S-010 |
| NFR-007 | Must | Accented Latin names render correctly when the font supports them | Unit test with `José Ñuñez` | S-001 anti-goal |
| NFR-008 | Should | The GUI stays responsive during generation and sending, with a progress bar | Manual check: the window responds during a 200-row run | Proposed |
| NFR-009 | Should | Core logic is separate from the GUI and unit-tested | `pytest` suite passes | Proposed; S-004 |
| NFR-010 | Could | The GUI works by keyboard alone | Manual Tab-order check | Proposed: accessibility |
| NFR-011 | Should | Generating a 200-attendee batch finishes within an agreed time | Time a 200-row batch on a staff PC | Target TBD (Q-002) |
| NFR-012 | Must | Email passwords are never written to disk (settings, logs, or output) and are masked on screen | Unit test `test_send_method_switch_and_passwords_never_saved`; code inspection | S-006 (Francis, 2026-12-13) |
| NFR-013 | Must | SMTP connections use STARTTLS or SSL/TLS with certificate verification by default. An unencrypted connection is used only when staff explicitly choose None, after a warning | Unit test `test_smtp_client_connects_once_and_sends_png`; code inspection of the TLS context; manual check of the warning | S-006 (unencrypted option allowed by Francis, 2026-12-13) |

## Dependencies, assumptions, and risks

| ID | Type | Item and impact | Validation, mitigation, or owner role |
|---|---|---|---|
| D-002 | Dependency | A licensed `.ttf` or `.otf` file that matches the Canva font must be on the PC | Staff guide; organizer confirms font licensing (R-007) |
| D-003 | Dependency | A sending account: a Google account with 2-Step Verification and an App Password, or SMTP server details from the email provider or IT | Staff guide section 5; S-008; owner: Francis |
| D-004 | Dependency | A network that allows outgoing SMTP on port 587, 465, or 25 | Send test (3) before each run; R-008 |
| A-002 | Assumption | Each seminar has a single date | If false, see Q-004 |
| A-003 | Assumption | Up to about 200 attendees per seminar | Stated by Francis (S-002) |
| A-004 | Assumption | Canva exports are flat images with a blank name area and enough empty space for the QR code | Sample template verified (S-003); future templates need a QR space |
| R-001 | Risk (accepted) | A plain-text QR code can be forged by editing the image, so employers can't use it to detect a fake | Accepted by Francis on 2026-12-10 (S-002); the README states it |
| R-002 | Risk | Company application control or antivirus may block the unsigned PyInstaller `.exe` | Request IT allowlisting by hash or publisher; owner: Francis |
| R-003 | Risk | A personal Gmail account can send to about 500 recipients a day; over the limit, Gmail refuses mail for up to 24 hours. Test sends and other mail count toward the limit. | Refused emails are recorded as `failed` and retried on the next run (FR-013); FR-016 stops early. Owner: Francis. (S-008) |
| R-005 | Risk (accepted) | Default Canva export is about 171 DPI, so A4 prints are slightly soft | Accepted by Francis on 2026-12-10 (S-002) |
| R-006 | Risk | Output folders, send logs, and emails contain attendee names and email addresses (personal data). Emails pass through a third-party mail provider. | Q-003; Q-006 |
| R-007 | Risk | Canva fonts may not be licensed for desktop install | Organizer confirms the font license or chooses a licensed similar font |
| R-008 | Risk | Company networks often block outgoing SMTP ports, so sending may fail from the office | Run a test send first; use another network or request an IT exception. Owner: Francis |
| R-009 | Risk | Google discourages App Passwords and may not offer them for work or school accounts or with Advanced Protection; changing the Google password revokes them | Use SMTP server mode with an organization relay if needed (S-008) |
| R-010 | Risk (accepted) | Choosing security None sends the emails and password in clear text | Accepted by Francis on 2026-12-13; the tool warns before sending, and the README limits it to trusted internal relays |

## Open decisions

| ID | Question | Proposed decision owner | Impact / blocks approval? |
|---|---|---|---|
| Q-001 | How long does producing and sending certificates take today for one seminar, and was any wrong or duplicate certificate ever sent? | Francis or the seminar organizer | Sets the baseline and target for the success metrics. Doesn't block approval. |
| Q-002 | What batch generation time is acceptable for 200 attendees on a staff PC? | Francis | Sets the NFR-011 target. Doesn't block approval. |
| Q-003 | What are the retention, consent, and privacy obligations for attendee personal data in output folders, send logs, and emails? Who deletes the files, and when? | Seminar organizer or data protection officer | Affects data handling. Blocks production use; doesn't block building. |
| Q-004 | Do any seminars span more than one day, so the QR code needs a date range? | Francis | Would change FR-003 and FR-006. Doesn't block approval. |
| Q-005 | Who distributes the `.exe` to staff, keeps it updated, and supports them? | Francis | Operability. Doesn't block approval. |
| Q-006 | Which sending account will staff use (a personal Gmail account or an organization SMTP relay), and may attendee data be sent through it? | Francis or the seminar organizer | Affects privacy (R-006) and sending limits (R-003). Blocks production email use; doesn't block building. |

## Retired items

| ID | Was | Retired | Reason | Successor |
|---|---|---|---|---|
| FR-012 | Email attendees through classic Outlook | 2026-12-13 | Classic Outlook COM activation failed on the development PC; Francis chose Gmail and SMTP (S-006, S-009) | FR-018, FR-019 |
| D-001 | Dependency: classic Outlook desktop with COM automation | 2026-12-13 | Outlook support removed | D-003, D-004 |
| A-001 | Assumption: staff PCs have exactly one Outlook account | 2026-12-13 | Outlook is no longer used | None |
| R-004 | Risk: Outlook object-model security prompt on managed PCs | 2026-12-13 | Outlook is no longer used | None |

## Evidence

| ID | Reference and locator | Authority and limits |
|---|---|---|
| S-001 | `docs/superpowers/specs/2026-12-10-cert-generator-design.md` | Design approved by Francis on 2026-12-10; intended behavior. Later decisions (S-006) supersede parts of it |
| S-002 | Francis's answers in a Copilot CLI session, 2026-12-10 (QR purpose, plain-text proof, CSV, config placement, outputs, Outlook, company PCs, email toggle, export resolution) | Explicit user decisions; not stored outside the session except in S-001 and the task record |
| S-003 | `templates/images/canva_template.png` (moved from `template/` on 2026-12-10): 2000x1414 px RGBA, about 171 DPI; white area at x 1600 to 1940, y 540 to 880 checked by pixel scan | Sample template only; local inspection on 2026-12-10 |
| S-004 | `docs/superpowers/plans/2026-12-10-cert-generator.md` | Implementation plan; not a product decision |
| S-005 | `tests/` suite, local run on 2026-12-14: 130 passed; `dist\CertGen.exe` rebuilt and launched on 2026-12-14; sample QR decoded with zxing-cpp on 2026-12-10 | Repository behavior on the dev PC only; phone scan and real email send not yet verified; not deployed |
| S-006 | `docs/README.md`, Decisions table (Francis's decisions, 2026-12-10 to 2026-12-13) | Explicit user decisions recorded in the task record |
| S-007 | `docs/review-2-2026-12-10.md`, findings R2-01 to R2-06 (fixed 2026-12-13) | Code review findings; fixes verified by tests |
| S-008 | Google Help: [Sign in with app passwords](https://support.google.com/accounts/answer/185833) and [Limits for sending and getting mail](https://support.google.com/mail/answer/22839), read 2026-12-13 | Vendor documentation; limits and policies can change |
| S-009 | `docs/README.md`, Root cause section: classic Outlook COM activation failed with `0x80080005` | Dev PC evidence, 2026-12-10; underlying cause not confirmed |
| S-010 | `docs/review-2026-12-10.md` (review 1: send journal, single-address validation) | Review findings and verified fixes |

## Decision log and handoff

- 2026-12-10, Francis: plain-text QR code, with no verification (forgery risk accepted).
- 2026-12-10, Francis: JSON config placement.
- 2026-12-10, Francis: PNG and PDF for each attendee, plus a combined PDF.
- 2026-12-10, Francis: classic Outlook from a personal account, with a PNG attachment. Superseded on 2026-12-13.
- 2026-12-10, Francis: Python with a PyInstaller `.exe`.
- 2026-12-10, Francis: QR code in the right margin of the sample template.
- 2026-12-10, Francis: seminar details in the QR code only.
- 2026-12-10, Francis: email optional, with an on/off toggle.
- 2026-12-10, Francis: keep the default Canva export resolution.
- 2026-12-10, Francis: design approved.
- 2026-12-10, Francis: app name "Certificate Generator (by theStarkCoder)"; the executable stays `CertGen.exe`.
- 2026-12-10, Francis: seminar date input `MM-DD-YYYY`; folder names keep `YYYY-MM-DD`.
- 2026-12-10, Francis: template catalog dropdown with paired configs.
- 2026-12-10, Francis: generation only, after the classic Outlook connection failed. Superseded on 2026-12-13.
- 2026-12-13, Francis: fix all review 2 findings.
- 2026-12-13, Francis: optional email through Gmail (App Password over SMTP) or an SMTP server; classic Outlook removed.
- 2026-12-13, Francis: passwords asked each session and never saved.
- 2026-12-13, Francis: allow unencrypted SMTP, with a warning.
- 2026-12-13, Francis: certificate file numbering starts at `001`.
- 2026-12-14, Francis: the seminar date always opens as today's date and isn't remembered.
- **Next review:** Francis reviews this PRD. Answer Q-003 and Q-006 before staff use it with real attendees. Verify a real Gmail or SMTP send and a phone scan of a printed QR code.
