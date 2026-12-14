import queue
import threading
from contextlib import closing
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from . import APP_NAME
from .attendees import AttendeeFileError, AttendeeList, is_valid_email, load_attendees
from .catalog import default_catalog_path, load_catalog
from .config import ConfigError, TemplateConfig, load_config
from .mailer import (
    DEFAULT_BODY,
    DEFAULT_SUBJECT,
    SECURITY_MODES,
    MailError,
    SendLog,
    SendSummary,
    SmtpClient,
    SmtpSettings,
    gmail_settings,
    send_batch,
    send_key,
    send_test,
    smtp_settings,
)
from .models import SeminarDetails
from .output import MANIFEST, batch_folder, generate_batch, read_manifest
from .qr import build_qr_text
from .render import RenderError, load_template, render_certificate
from .settings import load_settings, save_settings

PREVIEW_WIDTH = 900


class UserError(Exception):
    """A problem the user can fix; shown as a plain message."""


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings = load_settings()
        self.config: TemplateConfig | None = None
        self.templates: dict[str, tuple[Path, Path]] = {}
        self.attendees: AttendeeList | None = None
        self.queue: queue.Queue = queue.Queue()
        self.busy = False

        s = self.settings
        self.template_name = tk.StringVar(value=s.get("template_name", ""))
        self.title = tk.StringVar(value=s.get("title", ""))
        self.venue = tk.StringVar(value=s.get("venue", ""))
        self.date = tk.StringVar(value=date.today().strftime("%m-%d-%Y"))
        self.instructor = tk.StringVar(value=s.get("instructor", ""))
        self.csv_path = tk.StringVar()
        self.out_dir = tk.StringVar()
        self.preview_row = tk.IntVar(value=1)
        self.email_on = tk.BooleanVar(value=False)
        self.subject = tk.StringVar(value=s.get("subject", DEFAULT_SUBJECT))
        self.delay = tk.StringVar(value=str(s.get("delay", 5)))
        self.test_address = tk.StringVar(value=s.get("test_address", ""))
        self.mail_mode = tk.StringVar(value=s.get("mail_mode", "gmail"))
        self.gmail_address = tk.StringVar(value=s.get("gmail_address", ""))
        self.gmail_password = tk.StringVar()  # Passwords stay in memory; never saved.
        self.smtp_host = tk.StringVar(value=s.get("smtp_host", ""))
        self.smtp_port = tk.StringVar(value=str(s.get("smtp_port", 587)))
        self.smtp_security = tk.StringVar(value=s.get("smtp_security", "STARTTLS"))
        self.smtp_username = tk.StringVar(value=s.get("smtp_username", ""))
        self.smtp_password = tk.StringVar()
        self.smtp_from = tk.StringVar(value=s.get("smtp_from", ""))
        self.config_status = tk.StringVar(value="No template loaded.")
        self.csv_status = tk.StringVar(value="No attendee list loaded.")
        self.progress_text = tk.StringVar(value="Ready.")

        root.report_callback_exception = self._unexpected
        root.title(APP_NAME)
        root.minsize(720, 0)
        self._build()
        self._set_email_state()
        self._load_templates(show_error=False)
        root.after(100, self._poll)

    # ---------- layout ----------
    def _build(self) -> None:
        pad = {"padx": 6, "pady": 3}
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        f = ttk.LabelFrame(main, text="1. Certificate template", padding=6)
        f.grid(row=0, column=0, sticky="ew", **pad)
        f.columnconfigure(0, weight=1)
        self.template_picker = ttk.Combobox(f, textvariable=self.template_name, state="readonly")
        self.template_picker.grid(row=0, column=0, sticky="ew", **pad)
        self.template_picker.bind("<<ComboboxSelected>>", lambda _: self._load_config(show_error=True))
        self.btn_reload = ttk.Button(f, text="Reload templates", command=lambda: self._load_templates(show_error=True))
        self.btn_reload.grid(row=0, column=1, **pad)
        ttk.Label(f, textvariable=self.config_status).grid(row=1, column=0, columnspan=2, sticky="w", **pad)

        f = ttk.LabelFrame(main, text="2. Seminar details (shown in the QR code)", padding=6)
        f.grid(row=1, column=0, sticky="ew", **pad)
        f.columnconfigure(1, weight=1)
        for i, (label, var) in enumerate(
            [("Title", self.title), ("Venue", self.venue), ("Date (MM-DD-YYYY)", self.date),
             ("Instructor", self.instructor)]
        ):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", **pad)
            ttk.Entry(f, textvariable=var).grid(row=i, column=1, sticky="ew", **pad)

        f = ttk.LabelFrame(main, text="3. Attendee list (CSV with a Name column, optional Email)", padding=6)
        f.grid(row=2, column=0, sticky="ew", **pad)
        f.columnconfigure(0, weight=1)
        ttk.Entry(f, textvariable=self.csv_path, state="readonly").grid(row=0, column=0, sticky="ew", **pad)
        self.btn_csv = ttk.Button(f, text="Browse...", command=self._browse_csv)
        self.btn_csv.grid(row=0, column=1, **pad)
        ttk.Label(f, textvariable=self.csv_status).grid(row=1, column=0, sticky="w", **pad)
        self.btn_details = ttk.Button(f, text="Details", command=self._show_details)
        self.btn_details.grid(row=1, column=1, **pad)

        f = ttk.LabelFrame(main, text="4. Output folder", padding=6)
        f.grid(row=3, column=0, sticky="ew", **pad)
        f.columnconfigure(0, weight=1)
        ttk.Entry(f, textvariable=self.out_dir).grid(row=0, column=0, sticky="ew", **pad)
        self.btn_out = ttk.Button(f, text="Browse...", command=self._browse_out)
        self.btn_out.grid(row=0, column=1, **pad)

        f = ttk.LabelFrame(main, text="5. Preview and generate", padding=6)
        f.grid(row=4, column=0, sticky="ew", **pad)
        ttk.Label(f, text="Attendee #").grid(row=0, column=0, **pad)
        self.spin_row = ttk.Spinbox(f, from_=1, to=1, width=6, textvariable=self.preview_row)
        self.spin_row.grid(row=0, column=1, **pad)
        self.btn_preview = ttk.Button(f, text="Preview", command=lambda: self._guard(self._do_preview))
        self.btn_preview.grid(row=0, column=2, **pad)
        self.btn_generate = ttk.Button(f, text="Generate certificates", command=lambda: self._guard(self._do_generate))
        self.btn_generate.grid(row=0, column=3, **pad)

        ttk.Checkbutton(main, text="Send emails", variable=self.email_on,
                        command=self._set_email_state).grid(row=5, column=0, sticky="w", **pad)
        self.email_frame = f = ttk.LabelFrame(main, text="6. Email", padding=6)
        f.grid(row=6, column=0, sticky="ew", **pad)
        f.columnconfigure(1, weight=1)
        ttk.Label(f, text="Send with").grid(row=0, column=0, sticky="w", **pad)
        modes = ttk.Frame(f)
        modes.grid(row=0, column=1, columnspan=3, sticky="w", **pad)
        self.radio_gmail = ttk.Radiobutton(modes, text="Gmail", value="gmail", variable=self.mail_mode,
                                           command=self._show_mail_mode)
        self.radio_gmail.grid(row=0, column=0, padx=(0, 12))
        self.radio_smtp = ttk.Radiobutton(modes, text="SMTP server", value="smtp", variable=self.mail_mode,
                                          command=self._show_mail_mode)
        self.radio_smtp.grid(row=0, column=1)

        self.gmail_frame = g = ttk.Frame(f)
        g.grid(row=1, column=0, columnspan=4, sticky="ew")
        g.columnconfigure(1, weight=1)
        ttk.Label(g, text="Gmail address").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(g, textvariable=self.gmail_address).grid(row=0, column=1, sticky="ew", **pad)
        ttk.Label(g, text="App Password").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(g, textvariable=self.gmail_password, show="*").grid(row=1, column=1, sticky="ew", **pad)
        ttk.Label(g, text="Create one at myaccount.google.com/apppasswords (needs 2-Step Verification). "
                          "Not saved.").grid(row=2, column=1, sticky="w", **pad)

        self.smtp_frame = g = ttk.Frame(f)
        g.grid(row=1, column=0, columnspan=4, sticky="ew")
        g.columnconfigure(1, weight=1)
        for i, (label, var) in enumerate([("Server", self.smtp_host), ("Port", self.smtp_port)]):
            ttk.Label(g, text=label).grid(row=i, column=0, sticky="w", **pad)
            ttk.Entry(g, textvariable=var).grid(row=i, column=1, sticky="ew", **pad)
        ttk.Label(g, text="Security").grid(row=2, column=0, sticky="w", **pad)
        ttk.Combobox(g, textvariable=self.smtp_security, values=SECURITY_MODES, state="readonly").grid(
            row=2, column=1, sticky="w", **pad)
        for i, (label, var) in enumerate(
            [("Username (blank = no sign-in)", self.smtp_username), ("Password (not saved)", self.smtp_password),
             ("From address", self.smtp_from)], start=3
        ):
            ttk.Label(g, text=label).grid(row=i, column=0, sticky="w", **pad)
            ttk.Entry(g, textvariable=var, show="*" if var is self.smtp_password else "").grid(
                row=i, column=1, sticky="ew", **pad)

        ttk.Label(f, text="Subject").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.subject).grid(row=2, column=1, columnspan=3, sticky="ew", **pad)
        ttk.Label(f, text="Body").grid(row=3, column=0, sticky="nw", **pad)
        self.body = tk.Text(f, height=6, wrap="word", font="TkDefaultFont")
        self.body.insert("1.0", self.settings.get("body", DEFAULT_BODY))
        self.body.grid(row=3, column=1, columnspan=3, sticky="ew", **pad)
        ttk.Label(f, text="Placeholders: {name} {title} {date} {venue} {instructor}").grid(
            row=4, column=1, columnspan=3, sticky="w", **pad)
        ttk.Label(f, text="Seconds between emails").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.delay, width=6).grid(row=5, column=1, sticky="w", **pad)
        ttk.Label(f, text="Test address").grid(row=6, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.test_address).grid(row=6, column=1, sticky="ew", **pad)
        self.btn_test = ttk.Button(f, text="Send test (3)", command=lambda: self._guard(self._do_send_test))
        self.btn_test.grid(row=6, column=2, **pad)
        self.btn_send = ttk.Button(f, text="Send to attendees", command=lambda: self._guard(self._do_send_all))
        self.btn_send.grid(row=6, column=3, **pad)
        self._show_mail_mode()

        bar = ttk.Frame(main)
        bar.grid(row=7, column=0, sticky="ew", **pad)
        bar.columnconfigure(0, weight=1)
        self.progress = ttk.Progressbar(bar, mode="determinate")
        self.progress.grid(row=0, column=0, sticky="ew")
        ttk.Label(main, textvariable=self.progress_text).grid(row=8, column=0, sticky="w", **pad)

    def _show_mail_mode(self) -> None:
        gmail = self.mail_mode.get() == "gmail"
        (self.gmail_frame.grid if gmail else self.gmail_frame.grid_remove)()
        (self.smtp_frame.grid_remove if gmail else self.smtp_frame.grid)()

    def _set_email_state(self) -> None:
        enabled = self.email_on.get() and not self.busy
        widgets = list(self.email_frame.winfo_children())
        while widgets:
            child = widgets.pop()
            widgets.extend(child.winfo_children())
            if isinstance(child, tk.Text):
                child.configure(state="normal" if enabled else "disabled",
                                background="white" if enabled else "#F0F0F0",
                                foreground="black" if enabled else "#808080")
            else:
                child.state(["!disabled"] if enabled else ["disabled"])

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        for btn in (self.btn_reload, self.btn_csv, self.btn_details, self.btn_out,
                    self.btn_preview, self.btn_generate):
            btn.state(["disabled"] if busy else ["!disabled"])
        self.template_picker.configure(state="disabled" if busy else "readonly")
        self._set_email_state()

    # ---------- inputs ----------
    def _load_templates(self, show_error: bool) -> None:
        self.config = None
        self.templates = {}
        try:
            self.templates = load_catalog(default_catalog_path())
        except ConfigError as exc:
            self.template_picker.configure(values=())
            self.template_name.set("")
            self.config_status.set(f"Error: {exc}")
            if show_error:
                messagebox.showerror("Template catalog", str(exc))
            return
        self.template_picker.configure(values=tuple(self.templates))
        if self.template_name.get() not in self.templates:
            self.template_name.set("")
        self._load_config(show_error)

    def _load_config(self, show_error: bool) -> None:
        self.config = None
        source = self.templates.get(self.template_name.get())
        if source is None:
            self.config_status.set("Select a template.")
            return
        try:
            image, config = source
            self.config = load_config(config, image)
        except ConfigError as exc:
            self.config_status.set(f"Error: {exc}")
            if show_error:
                messagebox.showerror("Template config", str(exc))
            return
        w, h = self.config.image_size
        self.config_status.set(f"Loaded {self.config.template_image.name} ({w} x {h} px).")

    def _load_csv(self) -> AttendeeList:
        try:
            a = load_attendees(Path(self.csv_path.get()))
        except AttendeeFileError as exc:
            self.attendees = None
            self.csv_status.set(f"Error: {exc}")
            raise
        self.attendees = a
        self.csv_status.set(f"{len(a.attendees)} attendees, {len(a.errors)} errors, {len(a.warnings)} warnings.")
        self.spin_row.configure(to=max(1, len(a.attendees)))
        return a

    def _browse_csv(self) -> None:
        path = filedialog.askopenfilename(title="Choose attendee list", filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        self.csv_path.set(path)
        try:
            a = self._load_csv()
        except AttendeeFileError as exc:
            messagebox.showerror("Attendee list", str(exc))
            return
        self.preview_row.set(1)
        self.out_dir.set(str(Path(path).parent / "output"))
        if a.errors or a.warnings:
            self._show_details()

    def _browse_out(self) -> None:
        path = filedialog.askdirectory(title="Choose output folder")
        if path:
            self.out_dir.set(path)

    def _show_details(self) -> None:
        if not self.attendees:
            messagebox.showinfo("Attendee list", "Load an attendee list first.")
            return
        lines = [f"Row {e.row}: ERROR - {e.message}" for e in self.attendees.errors]
        lines += [f"Row {w.row}: warning - {w.message}" for w in self.attendees.warnings]
        messagebox.showinfo("Attendee list details", "\n".join(lines) or "No errors or warnings.")

    def _seminar(self) -> SeminarDetails:
        values = {k: v.get().strip() for k, v in
                  [("Title", self.title), ("Venue", self.venue), ("Instructor", self.instructor)]}
        missing = [k for k, v in values.items() if not v]
        if missing:
            raise UserError(f"Enter the seminar {', '.join(missing).lower()}.")
        try:
            day = datetime.strptime(self.date.get().strip(), "%m-%d-%Y").date()
        except ValueError:
            raise UserError("Enter the seminar date as MM-DD-YYYY, for example 12-05-2026.") from None
        return SeminarDetails(values["Title"], values["Venue"], day, values["Instructor"])

    def _require_inputs(self) -> tuple[TemplateConfig, AttendeeList, SeminarDetails]:
        if not self.config:
            raise UserError("Select a valid template first.")
        if not self.csv_path.get():
            raise UserError("Load an attendee list with at least one name first.")
        attendees = self._load_csv()  # Reread so edits saved after Browse are used.
        if not attendees.attendees:
            raise UserError("Load an attendee list with at least one name first.")
        return self.config, attendees, self._seminar()

    def _folder(self, seminar: SeminarDetails) -> Path:
        if not self.out_dir.get().strip():
            raise UserError("Choose an output folder.")
        return batch_folder(Path(self.out_dir.get().strip()), seminar)

    def _remember(self) -> None:
        values = {
            "template_name": self.template_name.get(),
            "title": self.title.get(),
            "venue": self.venue.get(),
            "instructor": self.instructor.get(),
            "subject": self.subject.get(),
            "body": self.body.get("1.0", "end-1c"),
            "delay": self.delay.get(),
            "test_address": self.test_address.get(),
            "mail_mode": self.mail_mode.get(),
            "gmail_address": self.gmail_address.get(),
            "smtp_host": self.smtp_host.get(),
            "smtp_port": self.smtp_port.get(),
            "smtp_security": self.smtp_security.get(),
            "smtp_username": self.smtp_username.get(),
            "smtp_from": self.smtp_from.get(),
        }
        self.settings.update(values)
        try:
            save_settings(self.settings)
        except OSError:
            pass  # Remembering values is a convenience; never block the user on it.

    # ---------- actions ----------
    def _unexpected(self, exc_type, exc, tb) -> None:
        messagebox.showerror(APP_NAME, f"Unexpected error: {exc}")

    def _guard(self, action) -> None:
        try:
            action()
        except (UserError, ConfigError, AttendeeFileError, MailError, RenderError) as exc:
            messagebox.showerror(APP_NAME, str(exc))

    def _do_preview(self) -> None:
        config, attendees, seminar = self._require_inputs()
        try:
            index = int(self.preview_row.get())
        except (tk.TclError, ValueError):
            raise UserError("Enter an attendee number.") from None
        if not 1 <= index <= len(attendees.attendees):
            raise UserError(f"Enter an attendee number from 1 to {len(attendees.attendees)}.")
        attendee = attendees.attendees[index - 1]
        image = render_certificate(
            load_template(config), config, attendee.name,
            build_qr_text(config.qr.heading, attendee.name, seminar),
        )
        scale = min(1.0, PREVIEW_WIDTH / image.width)
        image = image.resize((int(image.width * scale), int(image.height * scale)))
        win = tk.Toplevel(self.root)
        win.title(f"Preview - {attendee.name}")
        photo = ImageTk.PhotoImage(image, master=win)
        label = ttk.Label(win, image=photo)
        label.image = photo  # Keep a reference so Tk does not drop the image.
        label.pack()

    def _do_generate(self) -> None:
        config, attendees, seminar = self._require_inputs()
        folder = self._folder(seminar)
        if SendLog(folder).has_sent() and not messagebox.askyesno(
            APP_NAME, "Emails were already sent from this folder. Regenerate anyway?"
        ):
            return
        self._remember()
        base = Path(self.out_dir.get().strip())

        def work():
            return generate_batch(config, seminar, attendees.attendees, base, progress=self._report)

        self._run(work, self._generated, "Generating certificates...")

    def _generated(self, result) -> None:
        failed = [r for r in result.rows if r.error]
        ok = len(result.rows) - len(failed)
        lines = [f"{ok} certificates created in:", str(result.folder)]
        if failed:
            lines += ["", f"{len(failed)} failed:"]
            lines += [f"Row {r.attendee.row} ({r.attendee.name}): {r.error}" for r in failed]
        (messagebox.showwarning if failed else messagebox.showinfo)("Generate", "\n".join(lines))

    def _manifest_rows(self):
        seminar = self._seminar()
        folder = self._folder(seminar)
        if not (folder / MANIFEST).exists():
            raise UserError(
                f"No certificates found for {seminar.date:%m-%d-%Y} / {seminar.title} in "
                f"{folder.parent}. If you already generated them, check the seminar date, title, "
                "and output folder. Otherwise, select Generate certificates first."
            )
        return folder, read_manifest(folder)

    def _mail_settings(self) -> SmtpSettings:
        if self.mail_mode.get() == "gmail":
            return gmail_settings(self.gmail_address.get(), self.gmail_password.get())
        return smtp_settings(self.smtp_host.get(), self.smtp_port.get(), self.smtp_security.get(),
                             self.smtp_username.get(), self.smtp_password.get(), self.smtp_from.get())

    def _do_send_test(self) -> None:
        seminar = self._seminar()
        _, rows = self._manifest_rows()
        address = self.test_address.get().strip()
        settings = self._mail_settings()
        subject, body = self.subject.get(), self.body.get("1.0", "end-1c")
        self._remember()

        def work():
            with closing(SmtpClient(settings)) as client:
                return send_test(client, rows, seminar, subject, body, address)

        self._run(work, lambda n: messagebox.showinfo("Send test", f"Sent {n} test emails to {address}."),
                  "Sending test emails...")

    def _do_send_all(self) -> None:
        seminar = self._seminar()
        folder, rows = self._manifest_rows()
        try:
            delay = float(self.delay.get())
        except ValueError:
            raise UserError("Seconds between emails must be a number.") from None
        if delay < 0:
            raise UserError("Seconds between emails cannot be negative.")
        log = SendLog(folder)
        pairs = [(r, send_key(r.attendee.name, r.attendee.email)) for r in rows if r.attendee.email]
        review = [(r.attendee.name, r.attendee.email) for r, k in pairs if log.needs_review(k)]
        keys = {k for r, k in pairs if r.png and is_valid_email(r.attendee.email)
                and not log.is_sent(k) and not log.needs_review(k)}
        if not keys:
            if review:
                self._sent(SendSummary(needs_review=review))
            else:
                messagebox.showinfo("Send", "Nothing to send. No eligible unsent certificates were found.")
            return
        settings = self._mail_settings()
        question = f"Send {len(keys)} emails from {settings.sender} through {settings.host}?"
        if settings.security == "None":
            question += "\n\nThis connection isn't encrypted. Others on the network could read the emails and password."
        if not messagebox.askyesno("Send", question):
            return
        subject, body = self.subject.get(), self.body.get("1.0", "end-1c")
        self._remember()

        def work():
            with closing(SmtpClient(settings)) as client:
                return send_batch(client, rows, seminar, subject, body, log,
                                  delay_s=delay, progress=self._report)

        self._run(work, self._sent, "Sending emails...")

    def _sent(self, summary) -> None:
        lines = [
            f"Accepted by the mail server: {summary.sent}",
            f"Already sent before (skipped): {summary.skipped_already_sent}",
            f"No valid email (skipped): {summary.skipped_no_email}",
            f"Needs review (not retried): {len(summary.needs_review)}",
            f"Failed: {len(summary.failed)}",
        ]
        lines += [f"  {name}: {err}" for name, err in summary.failed]
        if summary.needs_review:
            lines += [f"  {name} <{email}>" for name, email in summary.needs_review]
            lines += ["", "The connection dropped during these sends. Check the sending account's "
                      "Sent folder, then follow the README's recovery steps before allowing a retry."]
        if summary.sent:
            lines += ["", "Check the sending account's inbox for undeliverable (bounce) emails."]
        if summary.failed and len(summary.failed) > len(summary.needs_review):
            lines += ["", "Emails the server refused weren't sent; the next Send to attendees retries them."]
        if summary.stopped_early:
            lines += ["", "Stopped after repeated failures. Check the email settings and connection "
                          "before continuing."]
        bad = summary.failed or summary.stopped_early or summary.needs_review
        (messagebox.showwarning if bad else messagebox.showinfo)("Send", "\n".join(lines))

    # ---------- worker plumbing ----------
    def _report(self, done: int, total: int) -> None:
        self.queue.put(("progress", done, total))

    def _run(self, work, on_done, label: str) -> None:
        self._set_busy(True)
        self.progress.configure(value=0, maximum=1)
        self.progress_text.set(label)

        def target():
            try:
                self.queue.put(("done", on_done, work()))
            except (UserError, ConfigError, AttendeeFileError, MailError, RenderError) as exc:
                self.queue.put(("error", str(exc)))
            except Exception as exc:  # Unexpected: still show one plain sentence.
                self.queue.put(("error", f"Unexpected error: {exc}"))

        threading.Thread(target=target, daemon=True).start()

    def _poll(self) -> None:
        try:
            while True:
                msg = self.queue.get_nowait()
                if msg[0] == "progress":
                    _, done, total = msg
                    self.progress.configure(maximum=max(total, 1), value=done)
                    self.progress_text.set(f"{done} of {total}")
                elif msg[0] == "done":
                    self._set_busy(False)
                    self.progress_text.set("Done.")
                    msg[1](msg[2])
                elif msg[0] == "error":
                    self._set_busy(False)
                    self.progress_text.set("Stopped.")
                    messagebox.showerror(APP_NAME, msg[1])
        except queue.Empty:
            pass
        self.root.after(100, self._poll)


def main() -> None:
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()
