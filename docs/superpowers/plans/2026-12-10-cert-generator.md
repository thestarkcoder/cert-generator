# Seminar Certificate Generator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows `.exe` that stamps attendee names and plain-text QR codes onto a Canva
certificate export, writes PNG, PDF, and combined PDF output, and optionally emails each PNG
through classic Outlook.

**Architecture:** Pure-Python core modules (config, attendees, QR, render, output, mailer)
with no GUI dependency, each unit-tested with pytest. A thin Tkinter GUI calls the core in a
worker thread. PyInstaller packages everything into one windowed `.exe`.

**Tech Stack:** Python 3.14, Pillow 13, qrcode 8.2, img2pdf, fontTools, pywin32 312,
PyInstaller 6.22, pytest 9.

**Spec:** `docs/superpowers/specs/2026-12-10-cert-generator-design.md`

## Global Constraints

- Project root: `C:\git\validate\other_projects\cert-generator`. All paths below are relative
  to it.
- Not a git repository. **No commits.** Francis commits manually. Each task ends with a
  passing test run instead of a commit.
- Python environment: `.venv` in the project root. Run tests with
  `.\.venv\Scripts\python -m pytest`.
- Windows 10 or 11 only. Email only through classic Outlook COM (`Outlook.Application`).
- QR text is plain text. No signing, hashing, URLs, or network calls.
- Seminar details go only into the QR code, never drawn on the image.
- Default QR heading: `Certificate of Attendance`.
- Email is off by default. Default delay between sends: 5 seconds. Test mode sends 3.
- Output folder: `<base>\<seminar-date YYYY-MM-DD>_<title-slug>\`. Default `<base>` is
  `<CSV folder>\output`.
- File stem per attendee: `<NNN>_<name-slug>`, `NNN` = 1-based data row, zero-padded to 3.
- Send-log key: normalised name (casefold, single spaces) + `|` + lower-case email.
- User-facing errors are one plain sentence. No stack traces in the GUI.

## Review Focus

1. **Name contains a character the font lacks** (for example `Nguyễn` in a Latin-only font,
   or an emoji). Expect the row to fail with `Font <file> has no glyph for: ễ`, not render
   boxes. Test: Task 4 `test_missing_glyph_fails_row`.
2. **CSV saved by Excel as plain "CSV" (cp1252), not "CSV UTF-8"**, with `José Peña`.
   Expect the correct name, not mojibake. Test: Task 2 `test_cp1252_fallback`.
3. **Same attendee listed twice** (same name and email). Expect two certificates, a
   duplicate warning, and only one email. Tests: Task 2 `test_duplicate_attendee_warning`,
   Task 6 `test_duplicate_key_sent_once`.
4. **Outlook missing, or only new Outlook installed.** Expect one clear error before any
   send and no send-log rows. Test: Task 6 `test_outlook_unavailable_raises_mail_error`.
5. **200-row batch.** Expect the combined PDF to be built by passing PNG file paths to
   `img2pdf.convert`, never by holding 200 decoded images in memory. Test: Task 5
   `test_combined_pdf_built_from_files`.

---

## File structure

| File | Responsibility |
|---|---|
| `requirements.txt` | Runtime deps: `pillow==13.0.0`, `qrcode==8.2`, `img2pdf`, `fonttools`, `pywin32==312` |
| `requirements-dev.txt` | `-r requirements.txt`, `pytest==9.2.0`, `pyinstaller==6.22.3` |
| `pyproject.toml` | pytest config only: `pythonpath = ["src"]`, `testpaths = ["tests"]` |
| `src/certgen/__init__.py` | `__version__ = "1.0.0"` |
| `src/certgen/models.py` | `Attendee`, `RowError`, `SeminarDetails`, `format_date` |
| `src/certgen/config.py` | Template config loading and validation |
| `src/certgen/attendees.py` | CSV loading and validation |
| `src/certgen/qr.py` | QR text and QR image |
| `src/certgen/render.py` | Template loading, glyph check, font fitting, compositing |
| `src/certgen/output.py` | Slugs, batch folder, PNG, PDF, combined PDF, manifest |
| `src/certgen/mailer.py` | Email templates, send log, Outlook client, send and test |
| `src/certgen/settings.py` | Remembered GUI values in `%APPDATA%\CertGen\settings.json` |
| `src/certgen/gui.py` | Tkinter window |
| `src/certgen/__main__.py` | Entry point: `from certgen.gui import main; main()` |
| `samples/canva_template.json` | Sample config for `template/canva_template.png` |
| `samples/attendees.csv` | 5 fake attendees, including an accented name |
| `build.ps1` | Creates venv if missing, installs dev deps, runs tests, builds `.exe` |
| `README.md` | Staff guide |
| `tests/conftest.py` | Shared fixtures: small template PNG, config JSON, Arial path |
| `tests/test_*.py` | One test file per module |

---

### Task 1: Scaffold and template config loader

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`,
  `src/certgen/__init__.py`, `src/certgen/models.py`, `src/certgen/config.py`,
  `tests/conftest.py`, `tests/test_config.py`

**Interfaces:**
- Produces (`models.py`):
  - `@dataclass(frozen=True) class Attendee: row: int; name: str; email: str | None`
  - `@dataclass(frozen=True) class RowError: row: int; message: str`
  - `@dataclass(frozen=True) class SeminarDetails: title: str; venue: str; date: datetime.date; instructor: str`
  - `def format_date(d: date) -> str`, which returns `"December 5, 2026"` (no leading zero).
- Produces (`config.py`):
  - `class ConfigError(ValueError)`
  - `@dataclass(frozen=True) class NameStyle: x: int; y: int; width: int; height: int; font_file: Path; font_size: int; min_font_size: int; color: str; align: str`
  - `@dataclass(frozen=True) class QrStyle: x: int; y: int; size: int; heading: str = "Certificate of Attendance"; foreground: str = "#000000"; background: str = "#FFFFFF"`
  - `@dataclass(frozen=True) class TemplateConfig: template_image: Path; image_size: tuple[int, int]; name: NameStyle; qr: QrStyle`
  - `def load_config(path: Path) -> TemplateConfig`

JSON shape:

```json
{
  "template_image": "../template/canva_template.png",
  "name": {"x": 497, "y": 620, "width": 966, "height": 160, "font_file": "georgiab.ttf",
           "font_size": 96, "min_font_size": 48, "color": "#0E3F0E", "align": "center"},
  "qr": {"x": 1620, "y": 560, "size": 300, "heading": "Certificate of Attendance"}
}
```

- [ ] **Step 1: Create the files listed under `requirements*.txt` and `pyproject.toml`, then
  create the venv**

Run: `python -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements-dev.txt`
Expected: the output ends with `Successfully installed`.

- [ ] **Step 2: Write failing tests in `tests/test_config.py`**

Create these `conftest.py` fixtures:
- `template_png(tmp_path)` writes a 400x300 RGBA PNG.
- `config_file(tmp_path, template_png)` writes valid JSON with name box `(20, 20, 300, 80)`,
  `font_file` = `C:\Windows\Fonts\arial.ttf`, and QR `(300, 180, 90)`.
- `write_config(tmp_path, **overrides)` writes invalid variants.

```python
def test_loads_valid_config(config_file):
    cfg = load_config(config_file)
    assert cfg.image_size == (400, 300)
    assert cfg.name.align == "center"
    assert cfg.qr.heading == "Certificate of Attendance"

def test_template_path_relative_to_config(...)        # cfg.template_image is absolute and exists
def test_bare_font_name_resolves_to_windows_fonts(...) # "arial.ttf" -> %WINDIR%\Fonts\arial.ttf
def test_name_box_outside_image_rejected(...)          # x=350, width=100 -> ConfigError, "name box" in message
def test_qr_box_outside_image_rejected(...)            # ConfigError, "QR box" in message
def test_missing_font_rejected(...)                    # ConfigError, "font" in message
def test_min_font_larger_than_max_rejected(...)
def test_bad_color_rejected(...)                       # "green" -> ConfigError
def test_bad_align_rejected(...)                       # "middle" -> ConfigError
def test_missing_key_names_the_key(...)                # remove name.width -> "name.width" in message
def test_format_date():
    assert format_date(date(2026, 12, 5)) == "December 5, 2026"
```

- [ ] **Step 3: Run tests, expect FAIL** (`ModuleNotFoundError: certgen.config`)

Run: `.\.venv\Scripts\python -m pytest tests/test_config.py -q`

- [ ] **Step 4: Implement `models.py` and `config.py`**

Font lookup order: path relative to the config file, then absolute path, then
`%WINDIR%\Fonts\<name>`. Colors must match `^#[0-9A-Fa-f]{6}$`. Read `image_size` with
`Image.open(...).size`, without decoding the full image. Error messages name the JSON key
path.

- [ ] **Step 5: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_config.py -q`

---

### Task 2: Attendee CSV loader

**Files:**
- Create: `src/certgen/attendees.py`, `tests/test_attendees.py`

**Interfaces:**
- Consumes: `Attendee`, `RowError` from `models.py`.
- Produces:
  - `class AttendeeFileError(ValueError)`
  - `@dataclass(frozen=True) class AttendeeList: attendees: list[Attendee]; errors: list[RowError]; warnings: list[RowError]`
  - `def load_attendees(path: Path) -> AttendeeList`
  - `def is_valid_email(value: str) -> bool` (regex `^[^@\s]+@[^@\s]+\.[^@\s]+$`)

Rules:
- Decode with `utf-8-sig`. If that raises `UnicodeDecodeError`, decode with `cp1252`.
- Match headers without regard to case or surrounding spaces.
- If the `Name` column is missing, raise `AttendeeFileError`.
- Skip fully blank rows, but count them in row numbers.
- Trim each name and collapse repeated spaces.
- A blank name is an error, and the row is excluded.
- A blank email becomes `None`.
- An invalid email is a warning. Keep the row and the email.
- A duplicate `name|email` key is a warning. Keep the row.

- [ ] **Step 1: Write failing tests**

```python
def test_reads_name_and_email(tmp_path):  # "Name,Email\nAna Cruz,ana@x.com\n"
    result = load_attendees(p)
    assert result.attendees == [Attendee(1, "Ana Cruz", "ana@x.com")]

def test_header_case_and_spaces(...)       # " name , EMAIL " works
def test_utf8_bom(...)                     # "\ufeffName\nJosé" -> "José"
def test_cp1252_fallback(tmp_path):
    p.write_bytes("Name\nJosé Peña\n".encode("cp1252"))
    assert load_attendees(p).attendees[0].name == "José Peña"
def test_missing_name_column_raises(...)
def test_blank_rows_skipped_row_numbers_kept(...)  # Ana, blank, Ben -> rows 1 and 3
def test_blank_name_is_error(...)          # errors == [RowError(2, "Name is blank")]
def test_whitespace_collapsed(...)         # "  Ana   Cruz " -> "Ana Cruz"
def test_blank_email_is_none(...)
def test_invalid_email_warns(...)          # "ana@" -> row kept, 1 warning containing "email"
def test_duplicate_attendee_warning(...)   # same name and email twice -> 2 attendees, 1 warning containing "duplicate"
def test_name_only_csv(...)                # no Email column -> email None
```

- [ ] **Step 2: Run tests, expect FAIL**

Run: `.\.venv\Scripts\python -m pytest tests/test_attendees.py -q`

- [ ] **Step 3: Implement `attendees.py`** with `csv.DictReader` over the decoded text.

- [ ] **Step 4: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_attendees.py -q`

---

### Task 3: QR text and QR image

**Files:**
- Create: `src/certgen/qr.py`, `tests/test_qr.py`

**Interfaces:**
- Consumes: `SeminarDetails`, `format_date`.
- Produces:
  - `def build_qr_text(heading: str, attendee_name: str, seminar: SeminarDetails) -> str`
  - `def make_qr_image(text: str, size: int, foreground: str, background: str) -> Image.Image`
    (mode `RGB`, exactly `size x size` pixels)

Exact QR text:

```
{heading}
Name: {attendee_name}
Seminar: {title}
Date: {format_date(date)}
Venue: {venue}
Instructor: {instructor}
```

Image algorithm:
1. Build `qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=4, box_size=1)` and call
   `make(fit=True)`.
2. Calculate `modules = qr.modules_count + 8` and `box = size // modules`.
3. If `box < 2`, raise `ValueError("QR size too small for this text")`.
4. Render with `box_size=box`.
5. Paste the result centred on a `size x size` background canvas. The integer box size keeps
   every module the same size.

- [ ] **Step 1: Write failing tests**

```python
def test_qr_text_exact():
    s = SeminarDetails("Cloud 101", "Makati", date(2026, 12, 5), "J. Rizal")
    assert build_qr_text("Certificate of Attendance", "Ana Cruz", s) == (
        "Certificate of Attendance\nName: Ana Cruz\nSeminar: Cloud 101\n"
        "Date: December 5, 2026\nVenue: Makati\nInstructor: J. Rizal")

def test_qr_image_exact_size_and_mode()  # size 300 -> (300, 300), "RGB"
def test_qr_too_small_raises()           # size 40 with 150-character text -> ValueError
def test_qr_colors_applied()             # corner pixel == background RGB
```

- [ ] **Step 2: Run tests, expect FAIL**

Run: `.\.venv\Scripts\python -m pytest tests/test_qr.py -q`

- [ ] **Step 3: Implement `qr.py`**

- [ ] **Step 4: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_qr.py -q`

---

### Task 4: Certificate renderer

**Files:**
- Create: `src/certgen/render.py`, `tests/test_render.py`

**Interfaces:**
- Consumes: `TemplateConfig`, `NameStyle`, `make_qr_image`.
- Produces:
  - `class RenderError(ValueError)`
  - `def load_template(config: TemplateConfig) -> Image.Image`: returns an RGB image.
    RGBA templates are flattened onto white, and `info["dpi"]` is preserved.
  - `def check_glyphs(text: str, font_file: Path) -> None`: uses fontTools `getBestCmap()` and
    ignores spaces. It raises `RenderError(f"Font {font_file.name} has no glyph for: {chars}")`.
  - `def fit_font(text: str, style: NameStyle) -> ImageFont.FreeTypeFont`: reduces the size in
    steps of 2, from `font_size` to `min_font_size`, until the text width and height fit the
    box. Otherwise, it raises `RenderError("Name too long to fit: <name>")`.
  - `def render_certificate(template: Image.Image, config: TemplateConfig, attendee_name: str, qr_text: str) -> Image.Image`:
    calls `check_glyphs` and `fit_font`, then draws the name and pastes the QR code. It
    returns a new image and never changes `template`.

Text anchor:
- `center` uses anchor `"mm"` at the box centre.
- `left` uses `"lm"` at `(x, y + height/2)`.
- `right` uses `"rm"` at `(x + width, y + height/2)`.

- [ ] **Step 1: Write failing tests**

```python
def test_rgba_flattened_to_rgb_white(...)   # transparent pixel -> (255, 255, 255)
def test_template_not_mutated(...)          # template bytes are the same before and after
def test_name_drawn_inside_box_only(...)    # changed pixels inside box; none outside the box and QR area
def test_qr_pasted_at_position(...)         # QR region differs from the template
def test_long_name_shrinks(...)             # fit_font("A"*40) size < font_size and >= min_font_size
def test_name_too_long_raises(...)          # "A"*200 -> RenderError containing "too long"
def test_accented_name_renders(...)         # "José Ñuñez" with arial.ttf -> no error
def test_missing_glyph_fails_row():
    with pytest.raises(RenderError, match="no glyph for: ễ"):
        check_glyphs("Nguyễn", Path(r"C:\Windows\Fonts\georgiab.ttf"))
```

- [ ] **Step 2: Run tests, expect FAIL**

Run: `.\.venv\Scripts\python -m pytest tests/test_render.py -q`

If `georgiab.ttf` has a glyph for `ễ` on the build machine, use `😀` in
`test_missing_glyph_fails_row` instead.

- [ ] **Step 3: Implement `render.py`**

- [ ] **Step 4: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_render.py -q`

---

### Task 5: Batch output writer

**Files:**
- Create: `src/certgen/output.py`, `tests/test_output.py`

**Interfaces:**
- Consumes: `TemplateConfig`, `SeminarDetails`, `Attendee`, `load_template`,
  `render_certificate`, `build_qr_text`, `RenderError`.
- Produces:
  - `def slugify(text: str, max_len: int = 60) -> str`: normalises NFKD text to ASCII,
    lower-cases it, changes non-alphanumeric characters to `-`, and trims it. An empty result
    becomes `"attendee"`.
  - `def batch_folder(base: Path, seminar: SeminarDetails) -> Path`
  - `def certificate_stem(attendee: Attendee) -> str`, which returns
    `f"{row:03d}_{slugify(name)}"`.
  - `@dataclass class RowResult: attendee: Attendee; png: Path | None; pdf: Path | None; error: str | None`
  - `@dataclass class BatchResult: folder: Path; rows: list[RowResult]; combined_pdf: Path | None`
  - `def generate_batch(config: TemplateConfig, seminar: SeminarDetails, attendees: list[Attendee], base_dir: Path, progress: Callable[[int, int], None] | None = None) -> BatchResult`
  - `def read_manifest(folder: Path) -> list[RowResult]`

Behaviour:
- Create `png\` and `pdf\`.
- For each attendee:
  - Render the certificate.
  - Save the PNG with the template DPI. Use 150 DPI if the template has no DPI.
  - Write the PDF from that PNG with `img2pdf.convert(str(png))`.
  - If `RenderError` occurs, record the error and continue. Let other exceptions propagate.
- After the loop, create `all_certificates.pdf` with
  `img2pdf.convert([str(p) for p in successful_pngs])`, in CSV order. Use `None` if no rows
  succeeded.
- Write `manifest.csv` as UTF-8 with BOM, for Excel. Columns:
  `row,name,email,png,pdf,status,error`.
  - `status` is `ok` or `failed`.
  - Paths are relative to the batch folder.
- Overwrite existing files.

- [ ] **Step 1: Write failing tests**

```python
def test_slugify():
    assert slugify("José  Peña-Cruz!") == "jose-pena-cruz"
    assert slugify("李") == "attendee"
def test_batch_folder_uses_seminar_date(tmp_path):
    s = SeminarDetails("Cloud 101: Intro", "V", date(2026, 12, 5), "I")
    assert batch_folder(tmp_path, s) == tmp_path / "2026-12-05_cloud-101-intro"
def test_generate_writes_png_pdf_combined_manifest(...)  # 3 attendees -> 3 PNG, 3 PDF, 3-page combined PDF
def test_duplicate_names_do_not_collide(...)              # two "Ana Cruz" -> 001_ana-cruz, 002_ana-cruz
def test_bad_row_continues(...)                           # middle name "A"*200 -> ok/failed/ok, 2-page combined PDF
def test_progress_called(...)                             # calls (1,3), (2,3), (3,3)
def test_read_manifest_round_trip(...)                    # read_manifest(folder) == result.rows (absolute paths)
def test_combined_pdf_built_from_files(monkeypatch, ...)  # spy on certgen.output.img2pdf.convert: the last call
                                                          # gets a list of str paths, one per successful PNG
```

To count PDF pages, use `len(re.findall(rb"/Type\s*/Page\b", data))`.

- [ ] **Step 2: Run tests, expect FAIL**

Run: `.\.venv\Scripts\python -m pytest tests/test_output.py -q`

- [ ] **Step 3: Implement `output.py`**

- [ ] **Step 4: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_output.py -q`

---

### Task 6: Mailer (send log, templates, Outlook)

**Files:**
- Create: `src/certgen/mailer.py`, `tests/test_mailer.py`

**Interfaces:**
- Consumes: `RowResult`, `SeminarDetails`, `format_date`, `slugify`, `is_valid_email`.
- Produces:
  - `DEFAULT_SUBJECT = "Your certificate for {title}"`
  - `DEFAULT_BODY = "Dear {name},\n\nThank you for attending {title} on {date} at {venue}.\nYour certificate is attached.\n\nBest regards"`
  - `class MailError(RuntimeError)`
  - `class MailClient(Protocol): def send(self, to: str, subject: str, body: str, attachment: Path) -> None`
  - `class OutlookClient`, which implements `MailClient`.
    - `__init__` calls `win32com.client.Dispatch("Outlook.Application")`. Any failure raises
      `MailError("Classic Outlook desktop is not available. Open classic Outlook and try again.")`.
    - `send` uses `CreateItem(0)`, sets `To`, `Subject`, and `Body`, calls
      `Attachments.Add(str(path))`, then calls `Send()`.
  - `def send_key(name: str, email: str) -> str`
  - `def fill_template(template: str, attendee_name: str, seminar: SeminarDetails) -> str`
    - Placeholders: `{name} {title} {date} {venue} {instructor}`.
    - An unknown placeholder raises `MailError("Unknown placeholder {x} in email template")`.
  - `class SendLog: __init__(self, folder: Path); is_sent(key: str) -> bool; has_sent() -> bool; record(name: str, email: str, attachment: Path, status: str, error: str = "") -> None`
    - Append to `send_log.csv`; never rewrite earlier rows.
    - Columns: `timestamp,key,name,email,attachment,status,error`.
    - Timestamp: local ISO 8601 with UTC offset.
    - Load the existing file on init.
  - `@dataclass class SendSummary: sent: int; skipped_already_sent: int; skipped_no_email: int; failed: list[tuple[str, str]]; stopped_early: bool`
  - `def send_batch(client: MailClient, rows: list[RowResult], seminar: SeminarDetails, subject_tpl: str, body_tpl: str, log: SendLog, delay_s: float = 5.0, sleep: Callable[[float], None] = time.sleep, progress: Callable[[int, int], None] | None = None, max_consecutive_failures: int = 3) -> SendSummary`
  - `def send_test(client: MailClient, rows: list[RowResult], seminar: SeminarDetails, subject_tpl: str, body_tpl: str, test_address: str, count: int = 3) -> int`

`send_batch` rules:
- Skip rows where `png is None`.
- Skip a missing or invalid email and count it in `skipped_no_email`.
- Skip a key that is already sent and count it in `skipped_already_sent`. This includes keys
  sent earlier in the same run.
- Before sending, check `png.stem.endswith(slugify(name))`. A mismatch is a failure with
  `"Attachment does not match attendee"`.
- Record every attempt.
- Sleep `delay_s` between sends, but not after the last send.
- Stop after `max_consecutive_failures` consecutive failures and set `stopped_early=True`.

`send_test` writes nothing to `SendLog`. It adds `[TEST] ` to the start of the subject.

- [ ] **Step 1: Write failing tests** using `FakeClient`, which records calls, and
  `FailingClient`, which raises.

```python
def test_send_key_normalises(): assert send_key(" Ana  CRUZ ", "Ana@X.com") == "ana cruz|ana@x.com"
def test_fill_template()                       # "{name} - {date}" -> "Ana Cruz - December 5, 2026"
def test_unknown_placeholder_raises()
def test_sends_and_logs(...)                   # 2 rows -> 2 sends; log has 2 "sent" rows
def test_rerun_skips_sent(...)                 # new SendLog on same folder -> 0 sends, skipped_already_sent == 2
def test_duplicate_key_sent_once(...)          # 2 rows with same name and email -> 1 send
def test_no_email_skipped(...)                 # None and "ana@" -> skipped_no_email == 2
def test_attachment_mismatch_fails(...)        # "001_ben-cruz.png" for "Ana Cruz" -> failed, no send
def test_delay_between_sends_only(...)         # 3 sends -> sleep called twice with 5.0
def test_stops_after_consecutive_failures(...) # FailingClient, 5 rows -> 3 attempts, stopped_early
def test_send_test_not_logged(...)             # 3 of 5 rows -> 3 sends to test address, "[TEST] " prefix, has_sent() False
def test_outlook_unavailable_raises_mail_error(monkeypatch):
    monkeypatch.setattr("win32com.client.Dispatch", raise_com_error)
    with pytest.raises(MailError, match="Classic Outlook"):
        OutlookClient()
```

- [ ] **Step 2: Run tests, expect FAIL**

Run: `.\.venv\Scripts\python -m pytest tests/test_mailer.py -q`

- [ ] **Step 3: Implement `mailer.py`**

- [ ] **Step 4: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_mailer.py -q`

---

### Task 7: Settings and GUI

**Files:**
- Create: `src/certgen/settings.py`, `src/certgen/gui.py`, `src/certgen/__main__.py`,
  `tests/test_settings.py`

**Interfaces:**
- Consumes: all interfaces above.
- Produces:
  - `def settings_path() -> Path`, which returns `%APPDATA%\CertGen\settings.json`.
  - `def load_settings(path: Path | None = None) -> dict`. A missing or corrupt file returns
    `{}`.
  - `def save_settings(data: dict, path: Path | None = None) -> None`
  - `def main() -> None` in `gui.py`

GUI layout, top to bottom, in one window:

1. **Template config**: a path field and **Browse** button. After loading, show the image size
   or the `ConfigError`.
2. **Seminar**: Title, Venue, Date (`YYYY-MM-DD`, validated), and Instructor fields.
3. **Attendees CSV**: a path field and **Browse** button.
   - Show `N attendees, E errors, W warnings`.
   - Add a **Details** button that lists the errors and warnings.
4. **Output folder**: defaults to `<CSV folder>\output`. Use **Browse** to change it.
5. **Preview**: use a row spinbox, defaulting to 1. Open a top-level window with the
   certificate scaled to fit 900 px wide.
6. **Generate**: show a progress bar, then a summary dialog that lists failed rows.
   - Before generating, if `SendLog(folder).has_sent()` is true, show this warning:
     "Emails were already sent from this folder. Regenerate anyway?"
7. **Send emails** checkbox: off by default. When it is off, disable the email frame.
   - Email frame fields: Subject, Body (multi-line), Delay seconds (default 5), and Test
     address.
   - Buttons: **Send test (3)** and **Send to attendees**.
   - **Send to attendees** reads `read_manifest(folder)`, shows the confirmation
     "Send N emails from classic Outlook?", and then sends.

Run long work in a `threading.Thread`. Send progress back through `queue.Queue`, and poll it
with `root.after(100, ...)`. Disable buttons while work runs. Show every worker exception with
`messagebox.showerror` and `str(exc)`.

After a successful Generate or Send, save these values with `settings.py`: title, venue,
instructor, last config path, subject, body, delay, and test address.

- [ ] **Step 1: Write failing settings tests**

```python
def test_round_trip(tmp_path): save_settings({"a": 1}, p); assert load_settings(p) == {"a": 1}
def test_missing_returns_empty(tmp_path)
def test_corrupt_returns_empty(tmp_path)   # "{not json" -> {}
```

- [ ] **Step 2: Run tests, expect FAIL**

Run: `.\.venv\Scripts\python -m pytest tests/test_settings.py -q`

- [ ] **Step 3: Implement `settings.py`**

- [ ] **Step 4: Run tests, expect PASS**

Run: `.\.venv\Scripts\python -m pytest tests/test_settings.py -q`

- [ ] **Step 5: Implement `gui.py` and `__main__.py`**

- [ ] **Step 6: Check the GUI manually from source**

Run: `$env:PYTHONPATH = "src"; .\.venv\Scripts\python -m certgen`

Expected:
- The window opens.
- After you load a config and CSV (use test fixture data if Task 8 isn't done), Preview row 1
  shows the name inside the name box and the QR code at its configured position.
- The email frame stays disabled until you select **Send emails**.

---

### Task 8: Samples, staff README, and `.exe` build

**Files:**
- Create: `samples/canva_template.json`, `samples/attendees.csv`, `build.ps1`, `README.md`,
  `tests/test_samples.py`

**Interfaces:**
- Consumes: `load_config`, `load_attendees`, `generate_batch`.

Sample config values:
- `template_image`: `../template/canva_template.png`
- Name box: `x=497`, `y=620`, `width=966`, `height=160`, `font_file` = `georgiab.ttf`,
  `font_size` = 96, `min_font_size` = 48, `color` = `#0E3F0E`, `align` = `center`
- QR: `x=1620`, `y=560`, `size=300`, heading `Certificate of Appreciation`

Sample CSV:
- Save it as UTF-8 with BOM.
- Use the header `Name,Email` and 5 fake rows.
- Include `José Peña` and one row with no email.
- Use only `@example.com` addresses.

`build.ps1`:
1. Create `.venv` if it's missing.
2. Install `requirements-dev.txt`.
3. Run pytest and stop on failure.
4. Run
   `pyinstaller --noconfirm --onefile --windowed --name CertGen --paths src src\certgen\__main__.py`.
5. Copy `samples\` and `template\` next to `dist\CertGen.exe`.

Write the README for staff in plain language. Include these sections:
- What the tool does.
- First-time setup: IT may need to allow `CertGen.exe`, and email needs classic Outlook.
- How to make a template config: open the PNG in Paint, read the X and Y pixel position in
  the status bar, then copy `samples\canva_template.json`.
- How to run Preview, Generate, Send test, and then Send to attendees.
- What `send_log.csv` does, and why it's safe to run the tool again.
- QR codes are plain text and can be faked.
- Outlook.com has daily sending limits.

- [ ] **Step 1: Write failing test** `test_sample_batch_generates(tmp_path)`. It loads the
  sample config and CSV, generates into `tmp_path`, and asserts 5 `ok` rows and a combined PDF
  with 5 pages.

- [ ] **Step 2: Run test, expect FAIL** because the samples are missing.

Run: `.\.venv\Scripts\python -m pytest tests/test_samples.py -q`

- [ ] **Step 3: Create samples, `build.ps1`, and `README.md`**

- [ ] **Step 4: Run full suite, expect PASS**

Run: `.\.venv\Scripts\python -m pytest -q`

- [ ] **Step 5: Build the `.exe`**

Run: `.\build.ps1`
Expected:
- `dist\CertGen.exe` exists and is about 30 to 60 MB.
- `dist\samples\` and `dist\template\` exist.

- [ ] **Step 6: Run a manual end-to-end check from the `.exe`**

1. Run `dist\CertGen.exe`. Load the sample config and CSV, and enter seminar details.
2. Preview row 2 (`José Peña`). Check that accents render, the name sits above the gold line,
   and the QR code is in the right margin.
3. Generate. Check for 5 PNG files, 5 PDF files, `all_certificates.pdf` with 5 pages, and
   `manifest.csv`.
4. Scan one QR code on screen with a phone. It shows the 6 lines of plain text.
5. Select **Send emails**, enter Francis's address as the test address, and select
   **Send test (3)**. Check that 3 emails arrive with `[TEST]` in the subject and the PNG
   attached, and that `send_log.csv` wasn't created.
6. Don't run **Send to attendees** with sample data.
