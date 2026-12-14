from datetime import date

import pytest

from certgen.models import SeminarDetails
from certgen.qr import build_qr_text, make_qr_image

SEMINAR = SeminarDetails("Cloud 101", "Makati", date(2026, 12, 5), "J. Rizal")


def test_qr_text_exact():
    assert build_qr_text("Certificate of Attendance", "Ana Cruz", SEMINAR) == (
        "Certificate of Attendance\nName: Ana Cruz\nSeminar: Cloud 101\n"
        "Date: December 5, 2026\nVenue: Makati\nInstructor: J. Rizal"
    )


def test_qr_image_exact_size_and_mode():
    img = make_qr_image(build_qr_text("H", "Ana", SEMINAR), 300, "#000000", "#FFFFFF")
    assert img.size == (300, 300)
    assert img.mode == "RGB"


def test_qr_image_has_dark_modules():
    img = make_qr_image("hello", 300, "#000000", "#FFFFFF")
    assert (0, 0, 0) in {c for _, c in img.getcolors(maxcolors=1000)}


def test_qr_too_small_raises():
    with pytest.raises(ValueError, match="too small"):
        make_qr_image("x" * 150, 40, "#000000", "#FFFFFF")


def test_qr_colors_applied():
    img = make_qr_image("hello", 200, "#102030", "#F0E0D0")
    assert img.getpixel((0, 0)) == (0xF0, 0xE0, 0xD0)
    assert (0x10, 0x20, 0x30) in {c for _, c in img.getcolors(maxcolors=1000)}
