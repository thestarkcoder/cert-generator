# Seminar certificate generator: design

- **Date:** 2026-12-10
- **Owner:** Francis Alcala
- **Status:** Approved by Francis on 2026-12-10. This is a snapshot: later approved changes
  (app name, template catalog, `MM-DD-YYYY` dates, Gmail and SMTP email instead of classic
  Outlook, review fixes) supersede parts of it. See the Plan and Decisions sections of
  [`docs\README.md`](../../README.md).

## Intent

Seminar organisers create certificates of attendance by hand in Canva, one attendee at a
time. For about 200 attendees per seminar, this is slow and error-prone. The tool automates
the repetitive part. It takes one Canva template export and one attendee CSV, then produces
a personalised certificate with a QR code for every attendee and emails each certificate.

The QR code lets attendees, employers, and other people scan the certificate and see the
attendance details.

## Users

- Francis (technical).
- Non-technical organising staff. They must be able to run the tool without installing
  Python or editing code.

## Goals

1. Generate one certificate per CSV row from a Canva PNG or JPEG export.
2. Draw the attendee name on the template at a configured position, font, size, and color.
3. Generate a QR code per attendee and place it on the certificate at a configured position.
4. Write three outputs: one PNG per attendee, one PDF per attendee, and one combined PDF
   for printing.
5. Optionally email each attendee their PNG certificate through classic Outlook desktop.
   Email is a toggle (on/off) in the GUI; generation works without it.
6. Run on Windows as a single double-click `.exe`.

## Non-goals

- Tamper-proof or verifiable certificates. The QR code holds plain text. Anyone can forge
  a certificate by editing the image. The user accepted this on 2026-12-10.
- Hosted verification pages, databases, or any server component.
- Canva API integration or editing the template design.
- Drag-and-drop visual placement editor (config file chosen instead).
- Printing seminar title, date, venue, or instructor on the certificate image. These are
  baked into each Canva export per seminar; the tool puts them only in the QR code.
- macOS or Linux support.
- Email through new Outlook, Gmail, or SMTP.

## Anti-goals (failure even if it technically works)

- A certificate shows the wrong name, or an attendee receives someone else's certificate.
- An attendee receives the same email twice after a rerun or crash.
- Staff must install Python, edit JSON by trial and error with no preview, or read stack
  traces.
- Names with accents or special characters (for example `ñ`, `é`) render as boxes or `?`.

## Constraints

- Windows 10 or 11, company-managed PCs. Application control or antivirus may block an
  unsigned PyInstaller `.exe`; IT allowlisting may be needed. Outlook may show
  object-model security prompts when antivirus status is not recognised.
- Classic Outlook desktop with exactly one account (the sender's personal Outlook.com
  account). The tool uses the default account; no sender selection.
- Templates are exported at Canva default resolution (sample: 2000x1414 px, A4 landscape,
  about 171 DPI). Prints are slightly soft; accepted by the user on 2026-12-10. The tool
  works with any resolution.
- Outlook.com personal accounts have daily send limits (commonly about 300 per day, lower
  for new accounts). Volume is about 200 per seminar.
- New Outlook for Windows does not support COM automation. Email works only with classic
  Outlook.
- Template is a flat image. Name and QR positions differ per Canva design.
- The name font must be available as a `.ttf` or `.otf` file that matches the Canva font.
- Development machine has Python 3.14.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| Python, Tkinter GUI, PyInstaller single `.exe` | Fast to build, owner knows Python, mature libraries. About 40 MB `.exe`; some antivirus tools flag PyInstaller builds. | **Chosen** |
| C# .NET 8 WinForms | Native, fewer antivirus false positives. About 2x build effort; owner less fluent in C#. | Rejected |
| PowerShell with WinForms | Weak image text rendering, QR, and PDF support. | Rejected |

## Decided design

### Inputs

1. **Template config** (`*.json`, one per Canva design). Created and edited by hand;
   validated by the tool. Contains:
   - `template_image`: path to the PNG or JPEG export (relative to the config file).
   - `name`: box `x`, `y`, `width`, `height` in template pixels; `font_file`; `font_size`
     (maximum); `min_font_size`; `color` (hex); `align` (`left`, `center`, `right`).
     Long names shrink from `font_size` down to `min_font_size` to fit the box width. Below
     the minimum, the row fails with a clear error.
   - `qr`: `x`, `y`, `size` in template pixels; `heading` (first line of QR text,
     default `Certificate of Attendance`); optional `foreground` and `background` colors.
   - Validation fails if the name box or QR box falls outside the image.
   - Sample config for `template\canva_template.png` (2000x1414, RGBA):
     - Name box above the gold line: about `x=497, y=620, width=966, height=160`,
       centered.
     - QR in the empty right margin: about `x=1620, y=560, size=300` (white space
       confirmed with 20 px clearance). The bottom gap between the signatures is too small.
   - RGBA templates are flattened onto white before PDF output.
2. **Seminar details** entered once per run in the GUI: title, venue, date, instructor.
   The last values are remembered.
3. **Attendee CSV**:
   - Required column `Name`. Optional column `Email`.
   - Header matching is case-insensitive and trims spaces.
   - Accepts UTF-8 with or without BOM (Excel "CSV UTF-8").
   - Blank rows are skipped. Rows with a blank name are reported as errors.

### QR content

Plain text, one field per line:

```
<qr.heading>
Name: <attendee name>
Seminar: <title>
Date: <date>
Venue: <venue>
Instructor: <instructor>
```

### GUI (single window, Tkinter)

1. Pick template config file.
2. Enter seminar details.
3. Pick attendee CSV. The tool shows the row count and validation errors.
4. **Preview**: renders the first row (or a chosen row) and shows it on screen. This is the
   staff's way to check placement before a batch.
5. **Generate**: produces all outputs with a progress bar. One bad row does not stop the
   batch; errors are listed at the end.
6. **Email** (optional): a "Send emails" checkbox, off by default. When off, the email
   section is disabled. When on, email is a separate step after generation (see below).

### Outputs

Folder: `output\<seminar-date YYYY-MM-DD>_<seminar-title-slug>\`. The folder name comes
from the seminar date, not the run date, so a batch finished on a later day reuses the same
folder and send log.

Regenerating into a folder that has sent emails shows a warning. Existing sent records stay
in the send log.

- `png\<NNN>_<name-slug>.png` (one per attendee; `NNN` is the CSV row number, so duplicate
  names do not collide).
- `pdf\<NNN>_<name-slug>.pdf` (one per attendee, same pixel size as template).
- `all_certificates.pdf` (combined, one page per attendee, CSV order).
- `manifest.csv`: row number, name, email, PNG path, PDF path, generation status.

### Email (classic Outlook through COM)

- Subject and body templates with placeholders `{name}`, `{title}`, `{date}`, `{venue}`,
  `{instructor}`. Defaults supplied; editable in the GUI and remembered.
- Attachment: the attendee's PNG.
- Modes:
  - **Test**: sends the first 3 certificates to one test address that the user enters.
    Test sends are not recorded as sent to attendees.
  - **Send**: sends to attendees with a configurable delay between messages (default 5
    seconds). The tool creates and sends each message directly; it does not use Outlook
    drafts.
- **Send log** (`send_log.csv` in the output folder) records each attempt with timestamp,
  name, email, attachment path, and status (`sent` or `failed` with error).
  - Key: normalised name plus lower-case email, not the CSV row number. A CSV edit or
    reorder does not cause a resend or a mismatched attachment.
  - A rerun skips keys already marked `sent`. A crash or a daily limit never causes
    duplicates.
- Before each send, the tool checks that the attachment file name matches the attendee
  name slug. A mismatch fails the row.
- Before sending, the tool shows the count to send and asks for confirmation.
- Rows without a valid email are skipped and listed.

### Packaging

- PyInstaller single-file `.exe`, windowed (no console).
- Ships with a sample template config and a sample CSV.
- Short `README.md` for staff: how to set coordinates (open template in Paint, read pixel
  position in the status bar), run Preview, Generate, then Email.
- If company application control blocks the `.exe`, request IT allowlisting by file hash
  or publisher. Code signing is out of scope for v1.

## Calls made by the assistant (review these)

Francis did not decide these explicitly. Each is a proposal he can override.

1. CSV columns: `Name` required, `Email` optional.
2. Preview button to make config-file placement usable by non-technical staff.
3. Output folder named by seminar date, not run date.
4. Send log keyed by name plus email, not CSV row number.
5. Test mode (3 emails to a test address) instead of Outlook drafts, to avoid duplicates
   from drafts sent by hand.
6. QR heading configurable, because the sample template says "Certificate of
   Appreciation".
7. Default 5-second delay between sends.
8. Long names shrink to fit; below the minimum size, the row fails.

## Left to the builder

- Library choices within Python (for example Pillow for rendering and PDF, `qrcode`,
  `pywin32`), as long as the `.exe` runs without a Python install.
- Python version used for the build if 3.14 is not yet supported by PyInstaller or a
  dependency.
- Exact GUI layout, default email wording, and slug rules.
- Test strategy (unit tests for rendering, CSV parsing, config validation, and send-log
  resume; Outlook COM mocked).
- QR error correction level and quiet-zone handling, as long as phone cameras scan it
  reliably at print size.
