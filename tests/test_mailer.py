import csv
import os
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest

from certgen import mailer
from certgen.mailer import (
    MailError,
    NotSentError,
    SendLog,
    SmtpClient,
    fill_template,
    gmail_settings,
    send_batch,
    send_key,
    send_test,
    smtp_settings,
)
from certgen.models import Attendee, SeminarDetails
from certgen.output import RowResult

SEMINAR = SeminarDetails("Cloud 101", "Makati", date(2026, 12, 5), "J. Rizal")


class FakeClient:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body, attachment):
        self.sent.append((to, subject, body, attachment))


class FailingClient:
    def __init__(self):
        self.attempts = 0

    def send(self, to, subject, body, attachment):
        self.attempts += 1
        raise RuntimeError("SMTP quota exceeded")


def _row(tmp_path, row, name, email, png_name=None):
    png = tmp_path / "png" / (png_name or f"{row:03d}_{name.lower().replace(' ', '-')}.png")
    png.parent.mkdir(exist_ok=True)
    png.write_bytes(b"png")
    return RowResult(Attendee(row, name, email), png, None, None)


def _send(client, rows, folder, **kw):
    return send_batch(client, rows, SEMINAR, "Hi {name}", "Body {title}", SendLog(folder),
                      sleep=lambda s: None, **kw)


def test_send_key_normalises():
    assert send_key(" Ana  CRUZ ", "Ana@X.com") == "ana cruz|ana@x.com"


def test_fill_template():
    assert fill_template("{name} - {date}", "Ana Cruz", SEMINAR) == "Ana Cruz - December 5, 2026"


def test_unknown_placeholder_raises():
    with pytest.raises(MailError, match="Unknown placeholder {email}"):
        fill_template("Hi {email}", "Ana", SEMINAR)


def test_sends_and_logs(tmp_path):
    client = FakeClient()
    rows = [_row(tmp_path, 1, "Ana Cruz", "ana@x.com"), _row(tmp_path, 2, "Ben Reyes", "ben@x.com")]
    summary = _send(client, rows, tmp_path)
    assert summary.sent == 2
    assert [s[0] for s in client.sent] == ["ana@x.com", "ben@x.com"]
    assert client.sent[0][1] == "Hi Ana Cruz"
    assert client.sent[0][3] == rows[0].png
    with (tmp_path / "send_log.csv").open(newline="", encoding="utf-8-sig") as fh:
        assert [r["status"] for r in csv.DictReader(fh)] == ["sending", "sent", "sending", "sent"]


def test_rerun_skips_sent(tmp_path):
    rows = [_row(tmp_path, 1, "Ana Cruz", "ana@x.com"), _row(tmp_path, 2, "Ben Reyes", "ben@x.com")]
    _send(FakeClient(), rows, tmp_path)
    client = FakeClient()
    summary = _send(client, rows, tmp_path)
    assert client.sent == []
    assert summary.skipped_already_sent == 2


def test_failed_send_requires_review_before_retry(tmp_path):
    rows = [_row(tmp_path, 1, "Ana Cruz", "ana@x.com")]
    _send(FailingClient(), rows, tmp_path)
    client = FakeClient()
    summary = _send(client, rows, tmp_path)
    assert client.sent == []
    assert summary.needs_review == [("Ana Cruz", "ana@x.com")]


def test_duplicate_key_sent_once(tmp_path):
    client = FakeClient()
    rows = [_row(tmp_path, 1, "Ana Cruz", "ana@x.com"), _row(tmp_path, 2, "Ana Cruz", "ANA@x.com")]
    summary = _send(client, rows, tmp_path)
    assert len(client.sent) == 1
    assert summary.skipped_already_sent == 1


def test_no_email_skipped(tmp_path):
    client = FakeClient()
    rows = [
        _row(tmp_path, 1, "Ana Cruz", None),
        _row(tmp_path, 2, "Ben Reyes", "ben@"),
        _row(tmp_path, 3, "Cora", "Cora;other@example.com"),
    ]
    summary = _send(client, rows, tmp_path)
    assert client.sent == []
    assert summary.skipped_no_email == 3


def test_failed_render_row_skipped(tmp_path):
    client = FakeClient()
    rows = [RowResult(Attendee(1, "Ana", "ana@x.com"), None, None, "Name too long")]
    summary = _send(client, rows, tmp_path)
    assert client.sent == [] and summary.sent == 0


def test_attachment_mismatch_fails(tmp_path):
    client = FakeClient()
    rows = [_row(tmp_path, 1, "Ana Cruz", "ana@x.com", png_name="001_ben-cruz.png")]
    summary = _send(client, rows, tmp_path)
    assert client.sent == []
    assert summary.failed == [("Ana Cruz", "Attachment does not match attendee")]


def test_delay_between_sends_only(tmp_path):
    sleeps = []
    rows = [_row(tmp_path, i, f"P{i}", f"p{i}@x.com") for i in (1, 2, 3)]
    send_batch(FakeClient(), rows, SEMINAR, "s", "b", SendLog(tmp_path), sleep=sleeps.append)
    assert sleeps == [5.0, 5.0]


def test_stops_after_consecutive_failures(tmp_path):
    client = FailingClient()
    rows = [_row(tmp_path, i, f"P{i}", f"p{i}@x.com") for i in range(1, 6)]
    summary = _send(client, rows, tmp_path)
    assert client.attempts == 3
    assert summary.stopped_early is True
    assert len(summary.failed) == 3


def test_progress_reported(tmp_path):
    calls = []
    rows = [_row(tmp_path, i, f"P{i}", f"p{i}@x.com") for i in (1, 2)]
    _send(FakeClient(), rows, tmp_path, progress=lambda d, t: calls.append((d, t)))
    assert calls == [(1, 2), (2, 2)]


def test_send_test_not_logged(tmp_path):
    client = FakeClient()
    rows = [_row(tmp_path, i, f"P{i}", f"p{i}@x.com") for i in range(1, 6)]
    count = send_test(client, rows, SEMINAR, "Hi {name}", "b", "me@x.com")
    assert count == 3
    assert {s[0] for s in client.sent} == {"me@x.com"}
    assert all(s[1].startswith("[TEST] ") for s in client.sent)
    assert SendLog(tmp_path).has_sent() is False


def test_test_email_rejects_recipient_list(tmp_path):
    client = FakeClient()
    rows = [_row(tmp_path, 1, "Ana", "ana@example.com")]
    with pytest.raises(MailError, match="valid email"):
        send_test(client, rows, SEMINAR, "s", "b", "Ana;other@example.com")
    assert client.sent == []


def test_send_log_has_sent(tmp_path):
    log = SendLog(tmp_path)
    assert log.has_sent() is False
    log.record("Ana", "ana@x.com", Path("a.png"), "sent")
    assert SendLog(tmp_path).has_sent() is True
    assert SendLog(tmp_path).is_sent(send_key("Ana", "ana@x.com"))


def test_locked_log_stops_before_any_send(tmp_path, monkeypatch):
    import builtins

    rows = [_row(tmp_path, 1, "Ana Cruz", "ana@x.com")]
    log = SendLog(tmp_path)
    real_open = builtins.open

    def locked(file, *a, **k):
        if str(file).endswith("send_log.csv"):
            raise PermissionError(13, "Permission denied")
        return real_open(file, *a, **k)

    monkeypatch.setattr(builtins, "open", locked)
    client = FakeClient()
    with pytest.raises(MailError, match="send_log.csv"):
        send_batch(client, rows, SEMINAR, "s", "b", log, sleep=lambda s: None)
    assert client.sent == []


def test_log_handle_held_during_batch(tmp_path, monkeypatch):
    """A log that becomes unwritable mid-batch must not lose a sent record."""
    import builtins

    rows = [_row(tmp_path, i, f"P{i}", f"p{i}@x.com") for i in (1, 2)]
    real_open = builtins.open
    opened = []

    def counting(file, *a, **k):
        if str(file).endswith("send_log.csv") and (a[:1] == ("a",) or k.get("mode") == "a"):
            opened.append(file)
        return real_open(file, *a, **k)

    monkeypatch.setattr(builtins, "open", counting)
    _send(FakeClient(), rows, tmp_path)
    assert len(opened) == 1
    assert SendLog(tmp_path).is_sent(send_key("P2", "p2@x.com"))


@pytest.mark.parametrize("failure", ["process_exit", "log_write"])
def test_interrupted_send_is_not_automatically_retried(tmp_path, monkeypatch, failure):
    rows = [_row(tmp_path, 1, "Ana", "ana@example.com")]

    class InterruptedClient(FakeClient):
        def send(self, *args):
            super().send(*args)
            if failure == "process_exit":
                raise SystemExit("Simulated interruption")

    record = SendLog.record

    def interrupted_record(self, name, email, attachment, status, error=""):
        if status == "sent":
            raise OSError("Simulated log write failure")
        return record(self, name, email, attachment, status, error)

    client = InterruptedClient()
    with monkeypatch.context() as patch:
        if failure == "log_write":
            patch.setattr(SendLog, "record", interrupted_record)
        with pytest.raises((SystemExit, OSError, MailError)):
            _send(client, rows, tmp_path)
    assert len(client.sent) == 1
    retried = FakeClient()
    summary = _send(retried, rows, tmp_path)
    assert retried.sent == []
    assert summary.needs_review == [("Ana", "ana@example.com")]


def test_durable_journal_failure_prevents_send(tmp_path, monkeypatch):
    rows = [_row(tmp_path, 1, "Ana", "ana@example.com")]
    client = FakeClient()

    def fail_sync(_):
        raise OSError("Simulated disk failure")

    monkeypatch.setattr(os, "fsync", fail_sync)
    with pytest.raises(MailError, match="send_log.csv"):
        _send(client, rows, tmp_path)
    assert client.sent == []


def test_explicit_reviewed_retry_allows_resending(tmp_path):
    rows = [_row(tmp_path, 1, "Ana", "ana@example.com")]
    log = SendLog(tmp_path)
    log.record("Ana", "ana@example.com", rows[0].png, "sending")
    client = FakeClient()
    assert _send(client, rows, tmp_path).sent == 0
    assert client.sent == []
    log.record("Ana", "ana@example.com", rows[0].png, "retry")
    assert _send(client, rows, tmp_path).sent == 1


def test_truncated_journal_blocks_sending(tmp_path):
    rows = [_row(tmp_path, 1, "Ana", "ana@example.com")]
    SendLog(tmp_path).record("Ana", "ana@example.com", rows[0].png, "sending")
    with (tmp_path / "send_log.csv").open("a", encoding="utf-8") as fh:
        fh.write("incomplete,row\n")
    client = FakeClient()
    with pytest.raises(MailError, match="send_log.csv"):
        _send(client, rows, tmp_path)
    assert client.sent == []


def test_second_sender_cannot_use_an_active_batch(tmp_path):
    rows = [_row(tmp_path, 1, "Ana", "ana@example.com")]
    client = FakeClient()
    with SendLog(tmp_path).session():
        with pytest.raises(MailError, match="already sending"):
            _send(client, rows, tmp_path)
    assert client.sent == []
    assert _send(client, rows, tmp_path).sent == 1


class FakeSMTP:
    instances = []
    refuse = None

    def __init__(self, host, port, timeout=None, context=None):
        self.calls = [("connect", type(self).__name__, host, port)]
        self.sent = []
        FakeSMTP.instances.append(self)

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user, password))

    def noop(self):
        return 250, b"ok"

    def send_message(self, msg):
        if FakeSMTP.refuse:
            raise FakeSMTP.refuse
        self.sent.append(msg)

    def quit(self):
        self.calls.append("quit")


class FakeSMTP_SSL(FakeSMTP):
    pass


@pytest.fixture
def fake_smtp(monkeypatch):
    FakeSMTP.instances, FakeSMTP.refuse = [], None
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSMTP_SSL)
    return FakeSMTP


def test_gmail_preset_uses_starttls_and_strips_app_password_spaces():
    s = gmail_settings(" me@gmail.com ", "abcd efgh ijkl mnop")
    assert (s.host, s.port, s.security) == ("smtp.gmail.com", 587, "STARTTLS")
    assert (s.username, s.password, s.sender) == ("me@gmail.com", "abcdefghijklmnop", "me@gmail.com")
    assert "abcd" not in repr(s)


@pytest.mark.parametrize("args, message", [
    (("", "587", "STARTTLS", "", "", "me@x.com"), "server"),
    (("smtp.x.com", "70000", "STARTTLS", "", "", "me@x.com"), "port"),
    (("smtp.x.com", "587", "STARTTLS", "", "", "me"), "From"),
    (("smtp.x.com", "587", "STARTTLS", "me", "", "me@x.com"), "password"),
    (("smtp.x.com", "587", "Telnet", "", "", "me@x.com"), "security"),
])
def test_smtp_settings_rejects_incomplete_input(args, message):
    with pytest.raises(MailError, match=message):
        smtp_settings(*args)


def test_gmail_settings_need_address_and_app_password():
    with pytest.raises(MailError, match="Gmail address"):
        gmail_settings("me", "abcd")
    with pytest.raises(MailError, match="App Password"):
        gmail_settings("me@gmail.com", "  ")


@pytest.mark.parametrize("security, first_calls", [
    ("STARTTLS", [("connect", "FakeSMTP", "smtp.x.com", 587), "starttls", ("login", "me", "pw")]),
    ("SSL/TLS", [("connect", "FakeSMTP_SSL", "smtp.x.com", 587), ("login", "me", "pw")]),
    ("None", [("connect", "FakeSMTP", "smtp.x.com", 587), ("login", "me", "pw")]),
])
def test_smtp_client_connects_once_and_sends_png(tmp_path, fake_smtp, security, first_calls):
    rows = [_row(tmp_path, 2, "Ana Cruz", "ana@x.com"), _row(tmp_path, 3, "Ben Reyes", "ben@x.com")]
    settings = smtp_settings("smtp.x.com", "587", security, "me", "pw", "certs@x.com")
    with closing(SmtpClient(settings)) as client:
        assert _send(client, rows, tmp_path).sent == 2
    [server] = fake_smtp.instances
    assert server.calls == first_calls + ["quit"]
    msg = server.sent[0]
    assert (msg["From"], msg["To"], msg["Subject"]) == ("certs@x.com", "ana@x.com", "Hi Ana Cruz")
    [attachment] = msg.iter_attachments()
    assert attachment.get_filename() == rows[0].png.name
    assert attachment.get_content_type() == "image/png"


def test_smtp_without_username_skips_login(tmp_path, fake_smtp):
    settings = smtp_settings("relay.x.com", "25", "None", "", "", "certs@x.com")
    with closing(SmtpClient(settings)) as client:
        client.send("ana@x.com", "s", "b", _row(tmp_path, 2, "Ana", "ana@x.com").png)
    assert not any(isinstance(c, tuple) and c[0] == "login" for c in fake_smtp.instances[0].calls)


def test_refused_email_is_failed_and_retried_next_run(tmp_path, fake_smtp):
    import smtplib

    rows = [_row(tmp_path, 2, "Ana", "ana@x.com")]
    settings = smtp_settings("smtp.x.com", "587", "STARTTLS", "me", "pw", "certs@x.com")
    fake_smtp.refuse = smtplib.SMTPRecipientsRefused({"ana@x.com": (550, b"No such user")})
    with closing(SmtpClient(settings)) as client:
        summary = _send(client, rows, tmp_path)
    assert summary.needs_review == [] and len(summary.failed) == 1
    fake_smtp.refuse = None
    with closing(SmtpClient(settings)) as client:
        assert _send(client, rows, tmp_path).sent == 1


def test_bad_login_is_not_sent_and_mentions_app_password(tmp_path, fake_smtp, monkeypatch):
    import smtplib

    def reject(self, user, password):
        raise smtplib.SMTPAuthenticationError(535, b"Bad credentials")

    monkeypatch.setattr(FakeSMTP, "login", reject)
    with closing(SmtpClient(gmail_settings("me@gmail.com", "wrong"))) as client:
        with pytest.raises(NotSentError, match="App Password"):
            client.send("ana@x.com", "s", "b", _row(tmp_path, 2, "Ana", "ana@x.com").png)


def test_connection_drop_while_sending_is_uncertain(tmp_path, fake_smtp):
    import smtplib

    rows = [_row(tmp_path, 2, "Ana", "ana@x.com")]
    fake_smtp.refuse = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
    with closing(SmtpClient(smtp_settings("smtp.x.com", "587", "STARTTLS", "me", "pw", "c@x.com"))) as client:
        summary = _send(client, rows, tmp_path)
    assert summary.needs_review == [("Ana", "ana@x.com")]
