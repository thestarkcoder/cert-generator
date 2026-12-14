# Copilot instructions: Certificate Generator (by theStarkCoder)

Windows-only Tkinter app (`CertGen.exe`) that stamps attendee names and a plain-text QR code
onto a Canva certificate export, writes PNG/PDF outputs, and optionally emails them over SMTP
or Gmail. Python 3.14 x64. Resume context lives in `docs\HANDOFF.md` and `docs\README.md`.

## Commands

Run everything from the project root with the venv interpreter (no activation needed).
`pyproject.toml` sets `pythonpath = ["src"]` for pytest. There's no linter configured.

```powershell
.\.venv\Scripts\python -m pytest -q                                   # full suite
.\.venv\Scripts\python -m pytest -q tests\test_output.py              # one file
.\.venv\Scripts\python -m pytest -q tests\test_output.py::test_certificate_stem   # one test
.\.venv\Scripts\python -m pytest -q -k "gmail or smtp"                # by keyword
$env:PYTHONPATH = "src"; .\.venv\Scripts\python -m certgen             # run the GUI from source
.\build.ps1                                                           # tests + dist\CertGen.exe + assets
```

- `build.ps1` installs `requirements-dev.txt`, runs the tests, runs PyInstaller with
  `--specpath build` and an absolute `--paths`, then copies `templates\*`,
  `samples\attendees.csv`, and `README.md` into `dist\`. `tests\test_build.py` executes the
  script's `New-Item`/`Copy-Item` lines, so keep copies idempotent (no nested folders).
- The project lives under OneDrive. Don't add `--clean` (rmtree fails on read-only folders).
  To force a fresh build, run `Remove-Item -Recurse -Force build\CertGen` first; otherwise
  PyInstaller may reuse its cache and leave `dist\CertGen.exe` unchanged.
- Close `CertGen.exe` before rebuilding. Stop processes by PID only.

## Architecture

Pipeline, each step in its own module under `src\certgen\`; `gui.py` orchestrates:

1. `catalog.py`: `templates\catalog.json` maps a dropdown name to an `(image, config)` path
   tuple (paths relative to the catalog). `default_catalog_path()` uses the `.exe` folder
   when `sys.frozen`, otherwise the repo root, so `templates\` must sit beside the `.exe`.
2. `config.py`: `load_config(config, image)`; the image always comes from the catalog, never
   from the config file. Validates boxes against
   the real image size. Fonts resolve beside the config, then `%WINDIR%\Fonts`, then
   `%LOCALAPPDATA%\Microsoft\Windows\Fonts`; never the working directory.
3. `attendees.py`: CSV decode is UTF-8 (BOM ok), then strict cp1252 only if the bytes contain
   no UTF-8 multibyte sequences; otherwise `AttendeeFileError`. `Attendee.row` is the
   spreadsheet row (header = 1, blank rows still count).
4. `qr.py` + `render.py`: QR text is built by `build_qr_text`; `render_certificate` checks
   glyph coverage with fontTools, shrinks the font 1 pt at a time to `min_font_size`, then
   pastes the QR. Failures are `RenderError` and fail only that row.
5. `output.py`: `generate_batch` writes `<out>\<YYYY-MM-DD>_<title-slug>\` with `png\`, `pdf\`,
   `all_certificates.pdf`, and `manifest.csv`. It deletes the previous manifest, combined PDF,
   PNGs, and PDFs first (manifest first) and raises `RenderError` if one is locked.
   File stems are `certificate_stem` = `row - 1` (data row, so the first attendee is `001`).
6. `mailer.py`: email reads the **manifest**, not the CSV. `SmtpClient` (stdlib `smtplib`)
   serves both modes; Gmail is just `gmail_settings()` presetting `smtp.gmail.com:587`
   STARTTLS. `send_batch` journals to `send_log.csv` (fsync'd, `send_log.lock` via `msvcrt`).

The GUI runs long work in a thread (`_run`) and reports through a queue polled by `_poll`;
never touch Tk widgets from `work()`. Settings persist in `%APPDATA%\CertGen\settings.json`.

## Conventions

- **User-facing errors are plain sentences in a module exception**: `ConfigError`,
  `AttendeeFileError`, `RenderError`, `MailError` (`NotSentError` subclass), and the GUI's
  `UserError`. `App._guard` and the worker in `App._run` each catch an explicit tuple; a new
  exception type must be added to both or it shows as "Unexpected error".
- **Send-journal semantics are deliberate.** States: `sending`, `sent`, `failed`, `uncertain`,
  `retry`; the last row per key (`normalised name|lower-case email`) wins. Raise
  `NotSentError` only when the email definitely didn't leave (refused, connect, sign-in);
  anything else becomes `uncertain`, which is never retried automatically. A malformed log
  must block sending.
- **Row numbers**: messages and the manifest use spreadsheet rows; only file names use
  `row - 1`. Preview's "Attendee #" is the list position, not a row number.
- **Dates**: GUI input is `MM-DD-YYYY` and always opens as today (the date isn't saved); folder names
  stay `%Y-%m-%d`; QR and email text use `models.format_date` ("December 5, 2026").
- **Passwords are never persisted.** `App._remember` lists every saved key explicitly; don't
  add password variables to it.
- **Preview and Generate reread the CSV** through `_require_inputs` → `_load_csv`; don't cache
  attendee data between actions.
- **Tests**: `make_app` (in `tests\test_gui.py`) points `APPDATA` at `tmp_path`. Tk variables
  bind to the first `tk.Tk()`, so drive widgets only on the first `App` in a test; use a
  second `App` just to read restored values. `conftest.py` provides a 600x400 template with
  a 150 px QR box (smaller boxes can't fit the QR text). Mail tests use fake clients or the
  `fake_smtp` fixture; never send real email.
- **Docs**: the staff `README.md` is copied into `dist\` by the build; keep it in Google
  style and update it with behavior changes. Task history goes in `docs\README.md` and
  `docs\HANDOFF.md` (times in PHT); the draft PRD stays in `.planning\prd\`.
- Never modify `samples\output\` (real generated certificates). The project is in
  `thestarkcoder/cert-generator` on branch `init`. Commit or push only when Francis
  explicitly requests it; never commit generated certificates or real attendee lists.

## Common changes

- **New certificate template:** put the image in `templates\images\`, the placement JSON in
  `templates\configs\` (no `template_image` key), and add `{"name", "image", "config"}` to
  `templates\catalog.json`; names must be unique. Config keys: `name` = `x`, `y`, `width`,
  `height`, `font_file`, `font_size`, `min_font_size`, optional `color` (`#RRGGBB`) and
  `align` (`left`/`center`/`right`); `qr` = `x`, `y`, `size`, optional `heading`,
  `foreground`, `background`. Coordinates are template pixels (read them in Paint), and both
  boxes must fit inside the image. Check with **Reload templates**, then **Preview**.
  `tests\test_samples.py` renders the shipped "Canva appreciation" entry.
- **Email:** `send_batch`/`send_test` only call `client.send(to, subject, body, attachment)`;
  tests pass duck-typed fakes, so keep SMTP details inside `SmtpClient`. Callers close it with
  `contextlib.closing(SmtpClient(settings))`. Connection settings are built and validated by `smtp_settings()` /
  `gmail_settings()` in `mailer.py`, not in the GUI. The GUI builds settings on the Tk
  thread, then opens the client inside `work()`.
- **GUI:** wire buttons as `command=lambda: self._guard(self._do_x)`. Add new long-running
  actions through `self._run(work, on_done, label)`. Add persisted inputs to the `_remember`
  dict and read them with `s.get(key, default)` in `__init__`. Non-email controls that must
  lock during a run go in `_set_busy`; anything inside `email_frame` is enabled and disabled
  recursively by `_set_email_state`.
- **Packaging:** anything read at runtime (templates, sample CSV, README) must be resolved
  relative to the `.exe` when `sys.frozen` (see `default_catalog_path`) and copied by
  `build.ps1`. Add the copy as a plain `New-Item`/`Copy-Item` line so `test_build.py`
  exercises it. New third-party imports go in `requirements.txt`; prefer stdlib.
- **After a behaviour change:** update the staff `README.md`, `docs\README.md` (Implementation,
  Issues, Decisions), and `docs\HANDOFF.md` (state, test count, open work). Change the PRD
  only through the PRD workflow (preview, then save after confirmation). Rebuild `dist\` so
  its README copy matches.
