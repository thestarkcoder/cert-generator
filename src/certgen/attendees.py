import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from .models import Attendee, RowError

_EMAIL = re.compile(r"[^@\s;,<>]+@[^@\s;,<>]+\.[^@\s;,<>]+")
# ponytail: heuristic; cp1252 text rarely forms these byte pairs, so treat them as UTF-8.
_UTF8_MULTIBYTE = re.compile(rb"[\xC2-\xDF][\x80-\xBF]|[\xE0-\xEF][\x80-\xBF]{2}|[\xF0-\xF4][\x80-\xBF]{3}")


class AttendeeFileError(ValueError):
    pass


@dataclass(frozen=True)
class AttendeeList:
    attendees: list[Attendee] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    warnings: list[RowError] = field(default_factory=list)


def is_valid_email(value: str) -> bool:
    return bool(_EMAIL.fullmatch(value))


def normalise_name(value: str) -> str:
    return " ".join(value.split())


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    if not _UTF8_MULTIBYTE.search(raw):
        try:
            return raw.decode("cp1252")
        except UnicodeDecodeError:
            pass
    raise AttendeeFileError("The attendee file has an invalid text encoding; save it as CSV UTF-8.")


def load_attendees(path: Path) -> AttendeeList:
    try:
        text = _decode(Path(path).read_bytes())
    except OSError as exc:
        raise AttendeeFileError(f"Cannot read attendee file {path}: {exc.strerror}.") from exc

    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header:
        raise AttendeeFileError("Attendee file is empty. The first row must contain a Name column.")
    columns = {h.strip().lower(): i for i, h in enumerate(header)}
    if "name" not in columns:
        raise AttendeeFileError("Attendee file has no Name column in the first row.")
    name_idx = columns["name"]
    email_idx = columns.get("email")

    result = AttendeeList()
    seen: set[str] = set()
    for row_no, values in enumerate(reader, start=2):  # Spreadsheet row; the header is row 1.
        if not any(v.strip() for v in values):
            continue
        name = normalise_name(values[name_idx]) if name_idx < len(values) else ""
        email = values[email_idx].strip() if email_idx is not None and email_idx < len(values) else ""
        if not name:
            result.errors.append(RowError(row_no, "Name is blank"))
            continue
        if email and not is_valid_email(email):
            result.warnings.append(RowError(row_no, f"Invalid email address {email!r}; no email will be sent"))
        key = f"{name.casefold()}|{email.lower()}"
        if key in seen:
            result.warnings.append(RowError(row_no, f"Possible duplicate attendee {name!r}"))
        seen.add(key)
        result.attendees.append(Attendee(row_no, name, email or None))
    return result
