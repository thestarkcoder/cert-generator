import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import img2pdf

from .config import TemplateConfig
from .models import Attendee, SeminarDetails
from .qr import build_qr_text
from .render import RenderError, load_template, render_certificate

DEFAULT_DPI = 150
MANIFEST = "manifest.csv"
COMBINED = "all_certificates.pdf"
_MANIFEST_FIELDS = ["row", "name", "email", "png", "pdf", "status", "error"]


@dataclass
class RowResult:
    attendee: Attendee
    png: Path | None
    pdf: Path | None
    error: str | None


@dataclass
class BatchResult:
    folder: Path
    rows: list[RowResult]
    combined_pdf: Path | None


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    slug = slug[:60].rstrip("-")
    return slug or "attendee"


def batch_folder(base: Path, seminar: SeminarDetails) -> Path:
    return Path(base) / f"{seminar.date:%Y-%m-%d}_{slugify(seminar.title)}"


def certificate_stem(attendee: Attendee) -> str:
    return f"{attendee.row - 1:03d}_{slugify(attendee.name)}"  # Data row: the CSV header is row 1.


def generate_batch(
    config: TemplateConfig,
    seminar: SeminarDetails,
    attendees: list[Attendee],
    base_dir: Path,
    progress: Callable[[int, int], None] | None = None,
) -> BatchResult:
    folder = batch_folder(base_dir, seminar)
    png_dir, pdf_dir = folder / "png", folder / "pdf"
    png_dir.mkdir(parents=True, exist_ok=True)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    # Manifest goes first so a stopped cleanup never leaves a manifest pointing at old files.
    for old in [folder / MANIFEST, folder / COMBINED, *png_dir.glob("*.png"), *pdf_dir.glob("*.pdf")]:
        try:
            old.unlink(missing_ok=True)
        except OSError as exc:
            raise RenderError(f"Close {old.name} and generate again; another program has it open.") from exc

    template = load_template(config)
    dpi = template.info.get("dpi") or (DEFAULT_DPI, DEFAULT_DPI)
    rows: list[RowResult] = []
    total = len(attendees)
    for done, attendee in enumerate(attendees, start=1):
        stem = certificate_stem(attendee)
        png, pdf = png_dir / f"{stem}.png", pdf_dir / f"{stem}.pdf"
        try:
            qr_text = build_qr_text(config.qr.heading, attendee.name, seminar)
            image = render_certificate(template, config, attendee.name, qr_text)
            image.save(png, dpi=dpi)
            pdf.write_bytes(img2pdf.convert(str(png)))
            rows.append(RowResult(attendee, png, pdf, None))
        except RenderError as exc:
            png.unlink(missing_ok=True)
            pdf.unlink(missing_ok=True)
            rows.append(RowResult(attendee, None, None, str(exc)))
        if progress:
            progress(done, total)

    combined: Path | None = folder / COMBINED
    good = [str(r.png) for r in rows if r.png is not None]
    if good:
        combined.write_bytes(img2pdf.convert(good))
    else:
        combined.unlink(missing_ok=True)
        combined = None

    _write_manifest(folder, rows)
    return BatchResult(folder, rows, combined)


def _rel(path: Path | None, folder: Path) -> str:
    return str(path.relative_to(folder)) if path else ""


def _write_manifest(folder: Path, rows: list[RowResult]) -> None:
    with open(folder / MANIFEST, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=_MANIFEST_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "row": r.attendee.row,
                    "name": r.attendee.name,
                    "email": r.attendee.email or "",
                    "png": _rel(r.png, folder),
                    "pdf": _rel(r.pdf, folder),
                    "status": "ok" if r.error is None else "failed",
                    "error": r.error or "",
                }
            )


def read_manifest(folder: Path) -> list[RowResult]:
    folder = Path(folder)
    with open(folder / MANIFEST, newline="", encoding="utf-8-sig") as fh:
        return [
            RowResult(
                attendee=Attendee(int(rec["row"]), rec["name"], rec["email"] or None),
                png=folder / rec["png"] if rec["png"] else None,
                pdf=folder / rec["pdf"] if rec["pdf"] else None,
                error=rec["error"] or None,
            )
            for rec in csv.DictReader(fh)
        ]
