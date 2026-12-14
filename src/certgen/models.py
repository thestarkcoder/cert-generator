from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Attendee:
    row: int
    name: str
    email: str | None


@dataclass(frozen=True)
class RowError:
    row: int
    message: str


@dataclass(frozen=True)
class SeminarDetails:
    title: str
    venue: str
    date: date
    instructor: str


def format_date(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"
