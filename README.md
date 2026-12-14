# Certificate Generator (by theStarkCoder)

Certificate Generator (by theStarkCoder) creates seminar certificates in bulk. It takes a
certificate design exported from Canva and a list of attendees. For each attendee, it adds
their name and a QR code to the design. It can also email each attendee their certificate
through Gmail or another SMTP mail server. The executable is `CertGen.exe`.

For each seminar, it creates:

- one PNG and one PDF certificate per attendee
- `all_certificates.pdf`, with one page per attendee, for printing
- `manifest.csv`, which lists each attendee and whether their certificate was created

## Prerequisites

### Run the packaged app (recommended for staff)

- **64-bit Windows 10 or 11:** The current `CertGen.exe` build targets Windows x64.
  **You don't need to install Python or Python packages.** The executable includes its
  Python runtime and libraries.
- **Program files:** Copy `CertGen.exe`, `README.md`, and the entire `templates` folder
  from `dist` to your PC. Keep `templates` beside the executable. You can also copy
  `samples\attendees.csv`; don't distribute generated certificate folders.
- **Certificate inputs:** Have a Canva PNG or JPEG export, its JSON template config, and
  a CSV with a `Name` column. Add an `Email` column only if you want to send certificates.
  You don't need Canva installed or signed in to process an existing export.
- **Font file:** Make the configured `.ttf` or `.otf` file available on the PC. You can
  reference a font in `C:\Windows\Fonts`, a font installed only for your account, or a
  font file beside the config. The sample uses
  `georgiab.ttf` (Georgia Bold). Use a font you're licensed to use.
- **File access:** You need permission to read the inputs and write to the output folder,
  your Windows temporary folder, and `%APPDATA%\CertGen` for remembered settings. Leave
  enough free disk space for the individual PNGs, PDFs, and combined PDF.

On company-managed PCs, ask IT to approve the unsigned executable if application control or
antivirus blocks it. Don't disable those controls.

### Enable email (optional)

You need one of these sending accounts, plus a network that allows outgoing SMTP
connections (ports 587, 465, or 25). Company networks often block these ports; if a test
send can't connect, try another network or ask IT.

- **Gmail:** a Google account with 2-Step Verification and an App Password. See
  "Send with Gmail" in section 5.
- **SMTP server:** the server name, port, security type, and sign-in details from your
  email provider or IT team.

Outlook isn't needed. You can generate and preview certificates offline. Leave **Send emails**
off when you don't need it. With an existing template export, no Canva API access is needed.

### Run from source or build the executable

These requirements are for maintainers, not staff who use `CertGen.exe`:

- **64-bit Python 3.14:** Development uses Python 3.14.10; other versions haven't been
  verified. Install an approved distribution with `pip`, `venv`, and Tcl/Tk (`tkinter`).
  The standard [Python installer for Windows](https://www.python.org/downloads/windows/)
  provides these components. Make sure `python` resolves to that installation.
- **PowerShell and the full source folder:** Run the commands below from the project root,
  not `dist`. The `dist` folder doesn't include the source or dependency manifests.
- **Package access:** Initial setup needs access to PyPI or your organization's approved
  package mirror. After dependencies are installed, certificate generation is offline.

Install dependencies from the manifests rather than installing packages individually:

| Manifest | Packages | Purpose |
|---|---|---|
| `requirements.txt` | Pillow 13.0.0, qrcode 8.2, img2pdf, fontTools | Image rendering, QR codes, PDFs, and font checks. Email uses Python's built-in `smtplib`. |
| `requirements-dev.txt` | All runtime packages, pytest 9.2.0, PyInstaller 6.22.3 | Tests and executable packaging |

## 1. Prepare the certificate design in Canva

1. Leave the name area blank.
2. Leave an empty square, about 4 to 5 cm wide, for the QR code.
3. Download the design as **PNG** or **JPG**.

## 2. Register a template (once per design)

Select a certificate design from the app's **Certificate template** dropdown. Its image and
paired placement config load together; staff don't need to select a JSON file separately.

The source project and packaged app use this layout:

```text
templates\
  catalog.json
  images\
    canva_template.png
  configs\
    canva_template.json
samples\
  attendees.csv
```

`templates\catalog.json` is the lookup table:

```json
{
  "templates": [
    {
      "name": "Canva appreciation",
      "image": "images\\canva_template.png",
      "config": "configs\\canva_template.json"
    }
  ]
}
```

The name appears in the dropdown and must be unique. Image and config paths are relative
to `catalog.json`. The catalog chooses the image; paired configs contain the `name` and
`qr` settings, without a duplicate `template_image` setting.

To register another design:

1. Save its Canva export in `templates\images`, for example `my_seminar.png`.
2. Copy `templates\configs\canva_template.json` to `templates\configs\my_seminar.json`.
3. Use **Paint** to find pixel coordinates. Edit the new config's `name` box (`x`, `y`,
   `width`, `height`) and `qr` square (`x`, `y`, `size`). Coordinates start at the top-left.
4. Add an entry to the catalog's `templates` list with a unique `name`,
   `"image": "images\\my_seminar.png"`, and `"config": "configs\\my_seminar.json"`.
5. In the app, select **Reload templates**, choose the new design, and use **Preview**.

Missing images, missing configs, and invalid settings block generation for the selected
design. After upgrading from manual config selection, choose your template once; the app
remembers the new selection.

What each setting means:

| Setting | Meaning |
|---|---|
| `font_file` | Font file name, such as `georgiab.ttf`, or a full path to a `.ttf` or `.otf` file. A name is looked up beside the config, then in `C:\Windows\Fonts`, then in your per-user fonts folder. |
| `font_size` | Largest text size for names |
| `min_font_size` | Smallest text size. Long names shrink down to this size. If a name still doesn't fit, its certificate fails and the tool tells you. |
| `color` | Text color, in `#RRGGBB` format. Example: `#0E3F0E` is dark green. |
| `align` | Text alignment: `left`, `center`, or `right` |
| `heading` | First line shown when someone scans the QR code. Example: `Certificate of Attendance` |

Use **Preview** to check where the name and QR code appear. After editing a paired config,
select **Reload templates** before previewing it again.

## 3. Prepare the attendee list

Save the attendee list from Excel as **CSV UTF-8**. The first row has the column names:

```
Name,Email
Ana Cruz,ana.cruz@example.com
José Peña,jose.pena@example.com
```

- The `Name` column is required. The `Email` column is optional.
- Rows with a blank name are reported and skipped.
- The tool warns you about invalid email addresses and repeated attendees. Row numbers in
  its messages match the spreadsheet rows.
- Enter one bare email address per attendee, not a display name or a recipient list.
  Commas, semicolons, and angle brackets aren't accepted in email addresses.
- If text can't be decoded without changing a name, import stops. Export the list again
  as **CSV UTF-8** instead of replacing unreadable characters.

## 4. Create the certificates

1. Start `CertGen.exe`.
2. **Certificate template:** Choose a design from the dropdown.
3. **Seminar details:** Enter the title, venue, date (`MM-DD-YYYY`, for example `12-05-2026`),
   and instructor. These details go into the QR code. The date starts as today's date each
   time you open the tool; change it if the seminar was on another day. The tool remembers
   the title, venue, and instructor.
4. **Attendee list:** Select **Browse**, and choose your CSV file.
5. **Output folder:** Use the folder the tool fills in (`output`, next to the CSV), or choose
   another folder.
6. Select **Preview**. Check the name and QR code positions. Try a long name too.
7. Select **Generate certificates**.

The tool saves the certificates in a folder named after the seminar date and title, for
example `output\2026-12-05_cloud-basics\`. Each file name starts with the attendee's
row number below the header, so the first attendee is `001_ana-cruz.pdf`. A blank row still
uses up a number.

Generating again for the same seminar replaces that folder's certificates, combined PDF,
and manifest. If one of those files is open in another program, the tool asks you to close
it before it creates any certificates.

Output folder dates use `YYYY-MM-DD`, and QR codes show a readable date, such as
December 5, 2026.

The CSV path is read-only. Use **Browse** to select a different attendee list. **Preview**
and **Generate certificates** read the selected file again, so changes you save in Excel
apply right away. Use
**Reload templates** after changing the template catalog or a paired config.

## 5. Email the certificates (optional)

Email is off by default. To send, select **Send emails**, and then choose how under
**Send with**.

### Send with Gmail

1. Turn on [2-Step Verification](https://support.google.com/accounts/answer/185839) for the
   Google account you want to send from.
2. Create an App Password at
   [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords). Google
   shows a 16-character code; you can paste it with or without the spaces.
3. In the tool, select **Gmail**. Enter the Gmail address and the App Password.

Use the App Password, not your normal Google password. Work or school Google accounts might
not offer App Passwords; ask your administrator, or use **SMTP server** instead. The tool
connects to `smtp.gmail.com` on port 587 with STARTTLS.

### Send with an SMTP server

Select **SMTP server**, and enter the details from your email provider or IT team:

| Field | What to enter |
|---|---|
| **Server** | SMTP server name, such as `smtp.example.com` |
| **Port** | Usually 587 for STARTTLS, 465 for SSL/TLS, or 25 for an internal relay |
| **Security** | `STARTTLS`, `SSL/TLS`, or `None`. `None` sends the emails and password unencrypted; use it only for a trusted internal relay. The tool warns you before sending. |
| **Username** | Sign-in name. Leave it blank if the server doesn't need sign-in. |
| **Password** | Sign-in password |
| **From address** | The address attendees see the email from |

### Send the emails

1. Check the subject and body. These placeholders are filled in for each attendee:
   `{name}`, `{title}`, `{date}`, `{venue}`, `{instructor}`.
2. Enter your own email address as the **Test address**, and select **Send test (3)**.
   Three sample emails, with `[TEST]` in the subject, go to your test address. No attendee
   gets an email. A wrong password or blocked connection shows up here.
3. Check the test emails. Then select **Send to attendees**, check the count and sending
   account, and confirm.

The tool remembers your email settings, but **not passwords**. Enter the password again each
time you open the tool. The tool waits 5 seconds between emails. For 200 attendees, sending
takes about 17 minutes. Leave the tool open until it finishes.

### Resume an interrupted batch

The tool saves a `sending` entry to `send_log.csv` before it hands each email to the mail
server. It then records one of these:

- `sent`: the server accepted the email.
- `failed`: the server refused it, or the tool couldn't connect or sign in, so the email
  wasn't sent. The next **Send to attendees** tries it again.
- `uncertain`: the connection dropped while sending, so delivery is unknown.

A crash can leave `sending` as the last state. On a rerun, `sending` and `uncertain` are
listed under **Needs review** and aren't retried automatically. Recorded `sent` emails are
skipped. This avoids repeating an attempt whose outcome is unknown; it doesn't guarantee
exactly-once delivery. After three failures in a row, the tool stops so you can check the
settings. Test emails are separate and aren't recorded in this journal.

- Don't open `send_log.csv` in Excel while emails are sending. If it's open when you start,
  the tool asks you to close it first.
- The app uses `send_log.lock` to prevent two instances from sending the same local batch
  at once. Don't delete that file while sending, and don't delete or reset the log to
  restart a batch. An incomplete or invalid log blocks sending until it's reviewed.
- To reopen a seminar on another day, enter the same seminar date and title, and choose the
  same attendee list or output folder. The date isn't remembered, so retype the seminar's
  date; the tool remembers the title, venue, and instructor.

### Check for bounces after sending

`sent` means the mail server accepted the email. It doesn't mean the email was delivered.
After sending, check the sending account's inbox for **undeliverable** (bounce) emails, such
as a mistyped address. Use the recovery steps below for an uncertain attempt or a confirmed
bounce.

### Review an uncertain attempt or authorize a retry

**Don't authorize a retry while delivery is unknown.** Check the sending account's **Sent**
folder and bounce emails for the recipient and certificate before changing the log. Some
SMTP servers don't keep a copy in **Sent**; if yours doesn't, ask the attendee.

1. Close Certificate Generator and make a backup of `send_log.csv`.
2. In a CSV-aware editor, copy the attendee's most recent log row and append it at the
   bottom. Keep the original rows, header, `key`, name, email, and attachment unchanged.
3. Set the new row's `status` to `sent` if the email was delivered. Use `retry` only after
   confirming it wasn't delivered, or confirming a bounce. Record the review time in
   `timestamp` and the reason in `error`.
4. Save as **CSV UTF-8**, close the editor, and reopen the same seminar in the app.
5. Select **Send to attendees** and review the count before confirming. The last log state
   for each attendee controls eligibility; only explicitly reviewed retries and other
   eligible unsent attendees are sent.

If you can't determine what happened, leave the attempt unresolved. Restore a damaged log
from a backup and reconcile later attempts against the Sent folder before resuming.

## Things to know

- **Anyone can fake the QR code.** It contains plain text only: the attendee's name,
  seminar, date, venue, and instructor. Anyone can create a fake certificate with a matching
  QR code. The QR code makes details easy to read; it doesn't prove a certificate is real.
- **Gmail sending limits:** A personal Gmail account can send to about 500 recipients a
  day. Over the limit, Gmail refuses further emails for up to 24 hours. The tool records
  them as `failed` and stops after three in a row; select **Send to attendees** the next day
  to send the rest. Work or school accounts have
  [different limits](https://support.google.com/a/answer/166852).
- **Personal data:** The output folders contain attendee names and email addresses. Store
  them securely, and delete them when you no longer need them.
- **Print quality:** For sharper prints, download the design from Canva at a larger size.
  The tool works with any image size; update the config numbers to match the new size.

## For maintainers

### Set up and run from source

In PowerShell, open the project root. On the development PC, it's
`C:\git\validate\other_projects\cert-generator`; use your own source folder on another PC.

```powershell
Set-Location 'C:\git\validate\other_projects\cert-generator'
python --version
python -c "import tkinter, venv; print('Python GUI and virtual environment support available')"
python -m pip --version
```

Confirm Python 3.14 is selected before creating the virtual environment. If `python` isn't
recognized or an import fails, repair the Python installation or ask IT before continuing.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m certgen
```

Stop if any setup command fails. You don't need to activate the virtual environment; the
commands use its interpreter explicitly.

### Test or build

For testing, install the development dependencies and run the suite:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest
```

To package the app, run:

```powershell
.\build.ps1
```

The script creates `.venv` if needed, installs development dependencies, runs tests, and
builds `dist\CertGen.exe`. It copies `templates`, `samples\attendees.csv`, and the README
into `dist`. Generated certificates under `samples\output` aren't packaged.
If company policy blocks PowerShell scripts, ask IT for an approved way to run the build;
don't bypass the policy.

- Design: `docs\superpowers\specs\2026-12-10-cert-generator-design.md`
- PRD: `.planning\prd\seminar-certificate-generator.md`
