import pytest

from certgen.attendees import AttendeeFileError, load_attendees
from certgen.models import Attendee, RowError


def _csv(tmp_path, text, name="a.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_name_and_email(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name,Email\nAna Cruz,ana@x.com\n"))
    assert result.attendees == [Attendee(2, "Ana Cruz", "ana@x.com")]
    assert result.errors == []
    assert result.warnings == []


def test_header_case_and_spaces(tmp_path):
    result = load_attendees(_csv(tmp_path, " name , EMAIL \nAna Cruz, ana@x.com \n"))
    assert result.attendees == [Attendee(2, "Ana Cruz", "ana@x.com")]


def test_utf8_bom(tmp_path):
    path = tmp_path / "bom.csv"
    path.write_bytes("\ufeffName\nJosé\n".encode("utf-8"))
    assert load_attendees(path).attendees[0].name == "José"


def test_cp1252_fallback(tmp_path):
    path = tmp_path / "excel.csv"
    path.write_bytes("Name\nJosé Peña\n".encode("cp1252"))
    assert load_attendees(path).attendees[0].name == "José Peña"


def test_missing_name_column_raises(tmp_path):
    with pytest.raises(AttendeeFileError, match="Name"):
        load_attendees(_csv(tmp_path, "Full Name,Email\nAna,ana@x.com\n"))


def test_blank_rows_skipped_row_numbers_kept(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name\nAna\n,\nBen\n"))
    assert [(a.row, a.name) for a in result.attendees] == [(2, "Ana"), (4, "Ben")]
    assert result.errors == []


def test_blank_name_is_error(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name,Email\nAna,a@x.com\n ,b@x.com\n"))
    assert [a.name for a in result.attendees] == ["Ana"]
    assert result.errors == [RowError(3, "Name is blank")]


def test_whitespace_collapsed(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name\n  Ana   Cruz \n"))
    assert result.attendees[0].name == "Ana Cruz"


def test_blank_email_is_none(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name,Email\nAna,  \n"))
    assert result.attendees[0].email is None
    assert result.warnings == []


@pytest.mark.parametrize("email", [
    "ana@", "Ana;other@example.com", "ana@example.com;Other",
    "Ana,other@example.com", "Ana<ana@example.com>",
])
def test_invalid_email_warns(tmp_path, email):
    result = load_attendees(_csv(tmp_path, f'Name,Email\nAna,"{email}"\n'))
    assert result.attendees == [Attendee(2, "Ana", email)]
    assert len(result.warnings) == 1
    assert "email" in result.warnings[0].message.lower()


def test_duplicate_attendee_warning(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name,Email\nAna Cruz,a@x.com\nana  cruz,A@X.com\n"))
    assert len(result.attendees) == 2
    assert len(result.warnings) == 1
    assert "duplicate" in result.warnings[0].message.lower()
    assert result.warnings[0].row == 3


def test_name_only_csv(tmp_path):
    result = load_attendees(_csv(tmp_path, "Name\nAna\n"))
    assert result.attendees == [Attendee(2, "Ana", None)]


def test_empty_file_raises(tmp_path):
    with pytest.raises(AttendeeFileError):
        load_attendees(_csv(tmp_path, ""))


def test_undecodable_csv_rejected_without_replacing_name(tmp_path):
    path = tmp_path / "damaged.csv"
    path.write_bytes(b"Name\nJos\xe9\x81\n")
    with pytest.raises(AttendeeFileError, match="CSV UTF-8"):
        load_attendees(path)


def test_mostly_utf8_csv_with_one_bad_byte_rejected(tmp_path):
    path = tmp_path / "mixed.csv"
    path.write_bytes("Name\nJosé\n".encode("utf-8") + "Peña\n".encode("cp1252"))
    with pytest.raises(AttendeeFileError, match="CSV UTF-8"):
        load_attendees(path)
