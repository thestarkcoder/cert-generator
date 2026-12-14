from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageColor, ImageDraw, ImageFont

from .config import NameStyle, TemplateConfig
from .qr import make_qr_image

_ANCHORS = {"left": "lm", "center": "mm", "right": "rm"}


class RenderError(ValueError):
    pass


def load_template(config: TemplateConfig) -> Image.Image:
    with Image.open(config.template_image) as src:
        dpi = src.info.get("dpi")
        img = src.convert("RGBA")
    flat = Image.new("RGB", img.size, (255, 255, 255))
    flat.paste(img, mask=img.getchannel("A"))
    if dpi:
        flat.info["dpi"] = dpi
    return flat


@lru_cache(maxsize=8)
def _codepoints(font_file: Path) -> frozenset[int]:
    if font_file.suffix.lower() == ".ttc":
        font = TTCollection(str(font_file)).fonts[0]
    else:
        font = TTFont(str(font_file), lazy=True)
    return frozenset(font.getBestCmap() or {})


def check_glyphs(text: str, font_file: Path) -> None:
    available = _codepoints(Path(font_file))
    missing = sorted({ch for ch in text if not ch.isspace() and ord(ch) not in available})
    if missing:
        raise RenderError(f"Font {Path(font_file).name} has no glyph for: {''.join(missing)}")


@lru_cache(maxsize=64)
def _font(font_file: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(font_file), size)


def _anchor_point(style: NameStyle) -> tuple[float, float]:
    cy = style.y + style.height / 2
    if style.align == "left":
        return style.x, cy
    if style.align == "right":
        return style.x + style.width, cy
    return style.x + style.width / 2, cy


def _position(text: str, font: ImageFont.FreeTypeFont, style: NameStyle) -> tuple[float, float] | None:
    """Where to draw the text so its ink stays inside the box, or None if it can't fit."""
    left, top, right, bottom = font.getbbox(text, anchor=_ANCHORS[style.align])
    if right - left > style.width or bottom - top > style.height:
        return None
    ax, ay = _anchor_point(style)
    # Italic letters can lean past the anchor (for example, a box's left edge); nudge them back in.
    ax += max(0, style.x - (ax + left)) - max(0, ax + right - (style.x + style.width))
    ay += max(0, style.y - (ay + top)) - max(0, ay + bottom - (style.y + style.height))
    return ax, ay


def fit_font(text: str, style: NameStyle) -> ImageFont.FreeTypeFont:
    for size in range(style.font_size, style.min_font_size - 1, -1):
        font = _font(style.font_file, size)
        if _position(text, font, style) is not None:
            return font
    raise RenderError(f"Name too long to fit: {text}")


def render_certificate(
    template: Image.Image, config: TemplateConfig, attendee_name: str, qr_text: str
) -> Image.Image:
    style = config.name
    check_glyphs(attendee_name, style.font_file)
    font = fit_font(attendee_name, style)

    out = template.copy()
    draw = ImageDraw.Draw(out)
    draw.text(
        _position(attendee_name, font, style),
        attendee_name,
        font=font,
        fill=ImageColor.getrgb(style.color),
        anchor=_ANCHORS[style.align],
    )

    q = config.qr
    try:
        qr_img = make_qr_image(qr_text, q.size, q.foreground, q.background)
    except ValueError as exc:
        raise RenderError(str(exc)) from exc
    out.paste(qr_img, (q.x, q.y))
    return out
