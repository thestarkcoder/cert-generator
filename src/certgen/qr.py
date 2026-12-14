import qrcode
from PIL import Image, ImageColor

from .models import SeminarDetails, format_date

_QUIET_ZONE = 4


def build_qr_text(heading: str, attendee_name: str, seminar: SeminarDetails) -> str:
    return "\n".join(
        [
            heading,
            f"Name: {attendee_name}",
            f"Seminar: {seminar.title}",
            f"Date: {format_date(seminar.date)}",
            f"Venue: {seminar.venue}",
            f"Instructor: {seminar.instructor}",
        ]
    )


def make_qr_image(text: str, size: int, foreground: str, background: str) -> Image.Image:
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M, border=_QUIET_ZONE, box_size=1
    )
    qr.add_data(text)
    qr.make(fit=True)
    modules = qr.modules_count + 2 * _QUIET_ZONE
    box = size // modules
    if box < 2:
        raise ValueError(
            f"QR size too small for this text: needs at least {modules * 2} px, config has {size} px."
        )
    qr.box_size = box
    code = qr.make_image(fill_color=foreground, back_color=background).get_image().convert("RGB")

    canvas = Image.new("RGB", (size, size), ImageColor.getrgb(background))
    offset = (size - code.size[0]) // 2
    canvas.paste(code, (offset, offset))
    return canvas
