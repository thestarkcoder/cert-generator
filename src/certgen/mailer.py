import csv
import msvcrt
import os
import smtplib
import ssl
import string
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Callable, TextIO

from .attendees import is_valid_email, normalise_name
from .models import SeminarDetails, format_date
from .output import RowResult, slugify

DEFAULT_SUBJECT = "Your certificate for {title}"
DEFAULT_BODY = (
    "Dear {name},\n\nThank you for attending {title} on {date} at {venue}.\n"
    "Your certificate is attached.\n\nBest regards"
)
SEND_LOG = "send_log.csv"
_MAX_CONSECUTIVE_FAILURES = 3
_SMTP_TIMEOUT_S = 60
_LOG_FIELDS = ["timestamp", "key", "name", "email", "attachment", "status", "error"]
_LOG_STATUSES = {"sending", "sent", "uncertain", "failed", "retry"}
_PLACEHOLDERS = {"name", "title", "date", "venue", "instructor"}
SECURITY_MODES = ("STARTTLS", "SSL/TLS", "None")
GMAIL_SERVER = ("smtp.gmail.com", 587, "STARTTLS")


class MailError(RuntimeError):
    pass


class NotSentError(MailError):
    """The email definitely did not leave, so a later run may retry it."""


@dataclass(frozen=True)
class SmtpSettings:
    host: str
    port: int
    security: str
    username: str
    password: str = field(repr=False)
    sender: str


def smtp_settings(host: str, port: str, security: str, username: str, password: str, sender: str) -> SmtpSettings:
    host, username, sender = host.strip(), username.strip(), sender.strip()
    if not host:
        raise MailError("Enter the SMTP server name.")
    try:
        port_no = int(str(port).strip())
    except ValueError:
        port_no = 0
    if not 1 <= port_no <= 65535:
        raise MailError("The SMTP port must be a number from 1 to 65535.")
    if security not in SECURITY_MODES:
        raise MailError(f"Choose an SMTP security option: {', '.join(SECURITY_MODES)}.")
    if not is_valid_email(sender):
        raise MailError("Enter a valid From address.")
    if username and not password:
        raise MailError("Enter the SMTP password, or clear the username if the server needs no sign-in.")
    return SmtpSettings(host, port_no, security, username, password, sender)


def gmail_settings(address: str, app_password: str) -> SmtpSettings:
    address = address.strip()
    if not is_valid_email(address):
        raise MailError("Enter your Gmail address.")
    password = "".join(app_password.split())  # Google shows App Passwords in groups of four.
    if not password:
        raise MailError("Enter a Gmail App Password.")
    host, port, security = GMAIL_SERVER
    return SmtpSettings(host, port, security, address, password, address)


class SmtpClient:
    """Sends through one SMTP connection, reconnecting if the server dropped it between emails."""

    def __init__(self, settings: SmtpSettings) -> None:
        self.settings = settings
        self._smtp: smtplib.SMTP | None = None

    def close(self) -> None:
        if self._smtp is not None:
            try:
                self._smtp.quit()
            except (OSError, smtplib.SMTPException):
                pass
            self._smtp = None

    def _connection(self) -> smtplib.SMTP:
        if self._smtp is not None:
            try:
                self._smtp.noop()
                return self._smtp
            except (OSError, smtplib.SMTPException):
                self._smtp = None
        s = self.settings
        try:
            if s.security == "SSL/TLS":
                smtp = smtplib.SMTP_SSL(s.host, s.port, timeout=_SMTP_TIMEOUT_S, context=ssl.create_default_context())
            else:
                smtp = smtplib.SMTP(s.host, s.port, timeout=_SMTP_TIMEOUT_S)
                if s.security == "STARTTLS":
                    smtp.starttls(context=ssl.create_default_context())
            if s.username:
                smtp.login(s.username, s.password)
        except smtplib.SMTPAuthenticationError as exc:
            raise NotSentError(
                "The mail server rejected the username or password. "
                "For Gmail, use an App Password, not your normal password."
            ) from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise NotSentError(f"Cannot connect to {s.host}:{s.port}: {exc}") from exc
        self._smtp = smtp
        return smtp

    def send(self, to: str, subject: str, body: str, attachment: Path) -> None:
        path = Path(attachment)
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.settings.sender, to, subject
        msg.set_content(body)
        try:
            msg.add_attachment(path.read_bytes(), maintype="image", subtype="png", filename=path.name)
        except OSError as exc:
            raise NotSentError(f"Cannot read attachment {path.name}: {exc.strerror}") from exc
        smtp = self._connection()
        try:
            smtp.send_message(msg)
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPResponseException) as exc:
            raise NotSentError(f"The mail server refused the email: {exc}") from exc
        except (OSError, smtplib.SMTPException) as exc:
            self._smtp = None
            raise MailError(f"The connection dropped while sending, so delivery is unknown: {exc}") from exc


def send_key(name: str, email: str) -> str:
    return f"{normalise_name(name).casefold()}|{email.strip().lower()}"


def fill_template(template: str, attendee_name: str, seminar: SeminarDetails) -> str:
    try:
        fields = {f for _, f, _, _ in string.Formatter().parse(template) if f is not None}
    except ValueError as exc:
        raise MailError(f"Email template has a stray {{ or }}: {exc}") from exc
    unknown = sorted(fields - _PLACEHOLDERS)
    if unknown:
        raise MailError(f"Unknown placeholder {{{unknown[0]}}} in email template")
    return template.format(
        name=attendee_name,
        title=seminar.title,
        date=format_date(seminar.date),
        venue=seminar.venue,
        instructor=seminar.instructor,
    )


class SendLog:
    def __init__(self, folder: Path) -> None:
        self.path = Path(folder) / SEND_LOG
        self._states: dict[str, str] = {}
        self._fh: TextIO | None = None
        self._load()

    def _load(self) -> None:
        self._states.clear()
        try:
            with open(self.path, newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh, strict=True)
                if reader.fieldnames != _LOG_FIELDS:
                    raise MailError(f"{SEND_LOG} has an invalid header; review it before sending.")
                for rec in reader:
                    if (None in rec or any(v is None for v in rec.values())
                            or rec["status"] not in _LOG_STATUSES
                            or rec["key"] != send_key(rec["name"], rec["email"])):
                        raise MailError(f"{SEND_LOG} contains an incomplete or invalid row; review it before sending.")
                    self._states[rec["key"]] = rec["status"]
        except FileNotFoundError:
            return
        except (OSError, UnicodeError, csv.Error) as exc:
            raise MailError(f"Cannot read {SEND_LOG}; close it in other programs and check the file.") from exc

    def is_sent(self, key: str) -> bool:
        return self._states.get(key) == "sent"

    def needs_review(self, key: str) -> bool:
        return self._states.get(key) in {"sending", "uncertain"}

    def has_sent(self) -> bool:
        return "sent" in self._states.values()

    def _open(self):
        new_file = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fh = open(self.path, "a", newline="", encoding="utf-8-sig" if new_file else "utf-8")
        except OSError as exc:
            raise MailError(
                f"Cannot write {SEND_LOG}. Close it if it is open in Excel, then try again."
            ) from exc
        if new_file:
            csv.DictWriter(fh, fieldnames=_LOG_FIELDS).writeheader()
            fh.flush()
        return fh

    @contextmanager
    def session(self):
        """Lock this batch and refresh its journal before sending."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "a+b") as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise MailError("Another instance is already sending this batch; wait for it to finish.") from exc
            self._fh = self._open()
            try:
                self._load()
                yield self
            finally:
                self._fh.close()
                self._fh = None

    def record(self, name: str, email: str, attachment: Path, status: str, error: str = "") -> None:
        if status not in _LOG_STATUSES:
            raise MailError(f"Invalid send status: {status}")
        key = send_key(name, email)
        fh = self._fh or self._open()
        try:
            csv.DictWriter(fh, fieldnames=_LOG_FIELDS).writerow(
                {
                    "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "key": key,
                    "name": name,
                    "email": email,
                    "attachment": str(attachment),
                    "status": status,
                    "error": error,
                }
            )
            fh.flush()
            os.fsync(fh.fileno())
        except OSError as exc:
            raise MailError(
                f"Cannot save {SEND_LOG}; sending stopped, so check the Sent folder before retrying."
            ) from exc
        finally:
            if fh is not self._fh:
                fh.close()
        self._states[key] = status


@dataclass
class SendSummary:
    sent: int = 0
    skipped_already_sent: int = 0
    skipped_no_email: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)
    stopped_early: bool = False
    needs_review: list[tuple[str, str]] = field(default_factory=list)


def send_batch(
    client: SmtpClient,
    rows: list[RowResult],
    seminar: SeminarDetails,
    subject_tpl: str,
    body_tpl: str,
    log: SendLog,
    delay_s: float = 5.0,
    sleep: Callable[[float], None] = time.sleep,
    progress: Callable[[int, int], None] | None = None,
) -> SendSummary:
    # Validate templates once before any email leaves.
    fill_template(subject_tpl, "x", seminar)
    fill_template(body_tpl, "x", seminar)

    summary = SendSummary()
    with log.session():
        consecutive = 0
        attempted = False
        total = len(rows)
        for done, row in enumerate(rows, start=1):
            name, email = row.attendee.name, (row.attendee.email or "").strip()
            if row.png is None:
                pass
            elif not email or not is_valid_email(email):
                summary.skipped_no_email += 1
            elif log.is_sent(send_key(name, email)):
                summary.skipped_already_sent += 1
            elif log.needs_review(send_key(name, email)):
                summary.needs_review.append((name, email))
            elif not row.png.stem.endswith(slugify(name)):
                error = "Attachment does not match attendee"
                log.record(name, email, row.png, "failed", error)
                summary.failed.append((name, error))
            else:
                if attempted:
                    sleep(delay_s)
                attempted = True
                subject = fill_template(subject_tpl, name, seminar)
                body = fill_template(body_tpl, name, seminar)
                log.record(name, email, row.png, "sending")
                try:
                    client.send(email, subject, body, row.png)
                except Exception as exc:
                    error = str(exc) or exc.__class__.__name__
                    status = "failed" if isinstance(exc, NotSentError) else "uncertain"
                    log.record(name, email, row.png, status, error)
                    if status == "uncertain":
                        summary.needs_review.append((name, email))
                    summary.failed.append((name, error))
                    consecutive += 1
                    if consecutive >= _MAX_CONSECUTIVE_FAILURES:
                        summary.stopped_early = True
                        break
                else:
                    log.record(name, email, row.png, "sent")
                    summary.sent += 1
                    consecutive = 0
            if progress:
                progress(done, total)
    return summary


def send_test(
    client: SmtpClient,
    rows: list[RowResult],
    seminar: SeminarDetails,
    subject_tpl: str,
    body_tpl: str,
    test_address: str,
) -> int:
    if not is_valid_email(test_address.strip()):
        raise MailError(f"Test address {test_address!r} is not a valid email address.")
    picked = [r for r in rows if r.png is not None][:3]
    for row in picked:
        name = row.attendee.name
        client.send(
            test_address.strip(),
            "[TEST] " + fill_template(subject_tpl, name, seminar),
            fill_template(body_tpl, name, seminar),
            row.png,
        )
    return len(picked)
