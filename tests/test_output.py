import re
from datetime import date

import pytest

from certgen.config import load_config
from certgen.models import Attendee, SeminarDetails
from certgen import output
from certgen.output import batch_folder, certificate_stem, generate_batch, read_manifest, slugify
from certgen.render import RenderError

SEMINAR = SeminarDetails("Cloud 101", "Makati", date(2026, 12, 5), "J. Rizal")


def _pages(path) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", path.read_bytes()))


@pytest.fixture
def cfg(config_file, template_png):
    return load_config(config_file, template_png)


def _people(*names):  # Rows as loaded from a CSV: spreadsheet row 2 is the first attendee.
    return [Attendee(i, n, f"p{i}@example.com") for i, n in enumerate(names, start=2)]


def test_slugify():
    assert slugify("José  Peña-Cruz!") == "jose-pena-cruz"
    assert slugify("李") == "attendee"
    assert len(slugify("a" * 100)) == 60


def test_batch_folder_uses_seminar_date(tmp_path):
    s = SeminarDetails("Cloud 101: Intro", "V", date(2026, 12, 5), "I")
    assert batch_folder(tmp_path, s) == tmp_path / "2026-12-05_cloud-101-intro"


def test_certificate_stem():
    assert certificate_stem(Attendee(2, "Ana Cruz", None)) == "001_ana-cruz"
    assert certificate_stem(Attendee(8, "Ana Cruz", None)) == "007_ana-cruz"


def test_generate_writes_png_pdf_combined_manifest(cfg, tmp_path):
    result = generate_batch(cfg, SEMINAR, _people("Ana Cruz", "Ben Reyes", "José Peña"), tmp_path)
    folder = tmp_path / "2026-12-05_cloud-101"
    assert result.folder == folder
    assert sorted(p.name for p in (folder / "png").iterdir()) == [
        "001_ana-cruz.png", "002_ben-reyes.png", "003_jose-pena.png"]
    assert len(list((folder / "pdf").glob("*.pdf"))) == 3
    assert result.combined_pdf == folder / "all_certificates.pdf"
    assert _pages(result.combined_pdf) == 3
    assert (folder / "manifest.csv").exists()
    assert all(r.error is None for r in result.rows)


def test_duplicate_names_do_not_collide(cfg, tmp_path):
    result = generate_batch(cfg, SEMINAR, _people("Ana Cruz", "Ana Cruz"), tmp_path)
    assert [r.png.name for r in result.rows] == ["001_ana-cruz.png", "002_ana-cruz.png"]


def test_bad_row_continues(cfg, tmp_path):
    result = generate_batch(cfg, SEMINAR, _people("Ana", "A" * 200, "Ben"), tmp_path)
    assert [r.error is None for r in result.rows] == [True, False, True]
    assert "too long" in result.rows[1].error
    assert result.rows[1].png is None
    assert _pages(result.combined_pdf) == 2


def test_all_rows_fail_no_combined(cfg, tmp_path):
    result = generate_batch(cfg, SEMINAR, _people("A" * 200), tmp_path)
    assert result.combined_pdf is None
    assert not (result.folder / "all_certificates.pdf").exists()


def test_progress_called(cfg, tmp_path):
    calls = []
    generate_batch(cfg, SEMINAR, _people("A", "B", "C"), tmp_path, progress=lambda d, t: calls.append((d, t)))
    assert calls == [(1, 3), (2, 3), (3, 3)]


def test_png_keeps_template_dpi(cfg, tmp_path):
    from PIL import Image
    result = generate_batch(cfg, SEMINAR, _people("Ana"), tmp_path)
    with Image.open(result.rows[0].png) as img:
        assert round(img.info["dpi"][0]) == 150


def test_read_manifest_round_trip(cfg, tmp_path):
    result = generate_batch(cfg, SEMINAR, _people("Ana Cruz", "A" * 200, "José Peña"), tmp_path)
    assert read_manifest(result.folder) == result.rows


def test_regenerate_removes_previous_certificates(cfg, tmp_path):
    generate_batch(cfg, SEMINAR, _people("Ana", "Ben"), tmp_path)
    result = generate_batch(cfg, SEMINAR, _people("Ana"), tmp_path)
    assert [p.name for p in (result.folder / "png").iterdir()] == ["001_ana.png"]
    assert [p.name for p in (result.folder / "pdf").iterdir()] == ["001_ana.pdf"]


def test_open_previous_pdf_stops_before_rendering(cfg, tmp_path):
    first = generate_batch(cfg, SEMINAR, _people("Ana", "Ben"), tmp_path)
    with open(first.rows[1].pdf, "rb"):
        with pytest.raises(RenderError, match="002_ben.pdf"):
            generate_batch(cfg, SEMINAR, _people("Ana", "Ben"), tmp_path)
    assert not (first.folder / "manifest.csv").exists()


def test_combined_pdf_built_from_files(cfg, tmp_path, monkeypatch):
    calls = []
    real = output.img2pdf.convert

    def spy(arg, *a, **k):
        calls.append(arg)
        return real(arg, *a, **k)

    monkeypatch.setattr(output.img2pdf, "convert", spy)
    result = generate_batch(cfg, SEMINAR, _people("Ana", "Ben"), tmp_path)
    combined_arg = calls[-1]
    assert isinstance(combined_arg, list)
    assert combined_arg == [str(r.png) for r in result.rows]
