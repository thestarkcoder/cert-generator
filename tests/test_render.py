import os
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from certgen.config import load_config
from certgen.render import RenderError, check_glyphs, fit_font, load_template, render_certificate

QR_TEXT = "Certificate of Attendance\nName: Ana Cruz\nSeminar: Cloud 101"


@pytest.fixture
def cfg(config_file, template_png):
    return load_config(config_file, template_png)


def _changed_bbox(a: Image.Image, b: Image.Image):
    return ImageChops.difference(a, b).getbbox()


def test_rgba_flattened_to_rgb_white(cfg):
    template = load_template(cfg)
    assert template.mode == "RGB"
    assert template.getpixel((5, 5)) == (255, 255, 255)


def test_template_not_mutated(cfg):
    template = load_template(cfg)
    before = template.tobytes()
    render_certificate(template, cfg, "Ana Cruz", QR_TEXT)
    assert template.tobytes() == before


def test_name_drawn_inside_box_only(cfg):
    template = load_template(cfg)
    out = render_certificate(template, cfg, "Ana Cruz", QR_TEXT)
    n = cfg.name
    name_region = (n.x, n.y, n.x + n.width, n.y + n.height)
    assert _changed_bbox(template.crop(name_region), out.crop(name_region)) is not None
    masked_template, masked_out = template.copy(), out.copy()
    for img in (masked_template, masked_out):
        img.paste((0, 0, 0), name_region)
        img.paste((0, 0, 0), (cfg.qr.x, cfg.qr.y, cfg.qr.x + cfg.qr.size, cfg.qr.y + cfg.qr.size))
    assert _changed_bbox(masked_template, masked_out) is None


def test_name_uses_configured_color(cfg):
    out = render_certificate(load_template(cfg), cfg, "Ana Cruz", QR_TEXT)
    n = cfg.name
    colors = {c for _, c in out.crop((n.x, n.y, n.x + n.width, n.y + n.height)).getcolors(100000)}
    assert (0x11, 0x22, 0x33) in colors


def test_qr_pasted_at_position(cfg):
    template = load_template(cfg)
    out = render_certificate(template, cfg, "Ana Cruz", QR_TEXT)
    q = cfg.qr
    region = (q.x, q.y, q.x + q.size, q.y + q.size)
    assert _changed_bbox(template.crop(region), out.crop(region)) is not None


def test_long_name_shrinks(cfg):
    font = fit_font("A" * 20, cfg.name)
    assert cfg.name.min_font_size <= font.size < cfg.name.font_size


def test_short_name_keeps_max_size(cfg):
    assert fit_font("Ana", cfg.name).size == cfg.name.font_size


def test_name_too_long_raises(cfg):
    with pytest.raises(RenderError, match="too long"):
        fit_font("A" * 200, cfg.name)


def test_accented_name_renders(cfg):
    out = render_certificate(load_template(cfg), cfg, "José Ñuñez", QR_TEXT)
    assert out.size == cfg.image_size


def test_missing_glyph_fails_row():
    with pytest.raises(RenderError, match="no glyph for: ễ"):
        check_glyphs("Nguyễn", Path(r"C:\Windows\Fonts\georgiab.ttf"))


def test_render_checks_glyphs(cfg):
    with pytest.raises(RenderError, match="no glyph"):
        render_certificate(load_template(cfg), cfg, "Ana 😀", QR_TEXT)


def test_italic_overhang_at_left_edge_still_fits_inside_box(cfg):
    # Arial Italic "j" leans left of its origin, so it used to fail at every size.
    italic = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "ariali.ttf"
    config = replace(cfg, name=replace(cfg.name, font_file=italic, align="left"))
    n = config.name
    assert fit_font("jo", n).size == n.font_size
    template = load_template(config)
    out = render_certificate(template, config, "jo", QR_TEXT)
    ink = _changed_bbox(template.crop((0, 0, config.qr.x, config.image_size[1])),
                        out.crop((0, 0, config.qr.x, config.image_size[1])))
    assert n.x <= ink[0] and ink[2] <= n.x + n.width
