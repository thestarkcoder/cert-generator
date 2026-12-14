import re
from datetime import date
from pathlib import Path

from certgen.attendees import load_attendees
from certgen.catalog import load_catalog
from certgen.config import load_config
from certgen.models import SeminarDetails
from certgen.output import generate_batch

ROOT = Path(__file__).resolve().parents[1]


def test_sample_batch_generates(tmp_path):
    image, config_path = load_catalog(ROOT / "templates" / "catalog.json")["Canva appreciation"]
    config = load_config(config_path, image)
    attendees = load_attendees(ROOT / "samples" / "attendees.csv")
    assert attendees.errors == []
    seminar = SeminarDetails("Cloud Basics", "Makati City", date(2026, 12, 5), "Juan Dela Cruz")
    result = generate_batch(config, seminar, attendees.attendees, tmp_path)
    assert [r.error for r in result.rows] == [None] * 5
    pages = re.findall(rb"/Type\s*/Page\b", result.combined_pdf.read_bytes())
    assert len(pages) == 5
