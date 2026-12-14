import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ALIGNS = ("left", "center", "right")


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class NameStyle:
    x: int
    y: int
    width: int
    height: int
    font_file: Path
    font_size: int
    min_font_size: int
    color: str
    align: str


@dataclass(frozen=True)
class QrStyle:
    x: int
    y: int
    size: int
    heading: str = "Certificate of Attendance"
    foreground: str = "#000000"
    background: str = "#FFFFFF"


@dataclass(frozen=True)
class TemplateConfig:
    template_image: Path
    image_size: tuple[int, int]
    name: NameStyle
    qr: QrStyle


def _get(section: dict, key: str, prefix: str, kind=None, default=None):
    if key not in section:
        if default is not None:
            return default
        raise ConfigError(f"Config is missing {prefix}{key}.")
    value = section[key]
    if kind is int and (not isinstance(value, int) or isinstance(value, bool)):
        raise ConfigError(f"Config {prefix}{key} must be a whole number.")
    if kind is str and not isinstance(value, str):
        raise ConfigError(f"Config {prefix}{key} must be text.")
    return value


def _color(section: dict, key: str, prefix: str, default=None) -> str:
    value = _get(section, key, prefix, str, default)
    if not _COLOR.match(value):
        raise ConfigError(f"Config {prefix}{key} must be a color like #1A2B3C, not {value!r}.")
    return value


def _resolve_font(value: str, base: Path) -> Path:
    folders = [base, Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
    if local := os.environ.get("LOCALAPPDATA"):
        folders.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    for folder in folders:
        candidate = folder / value  # An absolute value replaces the folder.
        if candidate.is_file():
            return candidate.resolve()
    raise ConfigError(f"Config name.font_file: font {value!r} was not found.")


def _check_box(label: str, x: int, y: int, w: int, h: int, size: tuple[int, int]) -> None:
    if w <= 0 or h <= 0:
        raise ConfigError(f"The {label} must have a positive size.")
    if x < 0 or y < 0 or x + w > size[0] or y + h > size[1]:
        raise ConfigError(
            f"The {label} ({x}, {y}, {w}x{h}) falls outside the {size[0]}x{size[1]} template image."
        )


def load_config(path: Path, template_image: Path) -> TemplateConfig:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Config file is not valid JSON: {exc.msg} at line {exc.lineno}.") from exc
    except UnicodeError as exc:
        raise ConfigError(f"Config file {path.name} must be saved as UTF-8.") from exc
    except OSError as exc:
        raise ConfigError(f"Cannot read config file {path}: {exc.strerror}.") from exc
    if not isinstance(data, dict):
        raise ConfigError("Config file must contain a JSON object.")

    base = path.parent.resolve()
    image_path = Path(template_image).resolve()
    if not image_path.is_file():
        raise ConfigError(f"Template image {image_path} was not found.")
    try:
        with Image.open(image_path) as img:
            image_size = img.size
    except OSError as exc:
        raise ConfigError(f"Template image {image_path.name} is not a readable image.") from exc

    n = _get(data, "name", "")
    if not isinstance(n, dict):
        raise ConfigError("Config name must be an object.")
    align = _get(n, "align", "name.", str, "center")
    if align not in _ALIGNS:
        raise ConfigError(f"Config name.align must be one of {', '.join(_ALIGNS)}, not {align!r}.")
    name = NameStyle(
        x=_get(n, "x", "name.", int),
        y=_get(n, "y", "name.", int),
        width=_get(n, "width", "name.", int),
        height=_get(n, "height", "name.", int),
        font_file=_resolve_font(_get(n, "font_file", "name.", str), base),
        font_size=_get(n, "font_size", "name.", int),
        min_font_size=_get(n, "min_font_size", "name.", int),
        color=_color(n, "color", "name.", "#000000"),
        align=align,
    )
    if name.min_font_size <= 0 or name.min_font_size > name.font_size:
        raise ConfigError("Config name.min_font_size must be above 0 and not larger than name.font_size.")
    _check_box("name box", name.x, name.y, name.width, name.height, image_size)

    q = _get(data, "qr", "")
    if not isinstance(q, dict):
        raise ConfigError("Config qr must be an object.")
    qr = QrStyle(
        x=_get(q, "x", "qr.", int),
        y=_get(q, "y", "qr.", int),
        size=_get(q, "size", "qr.", int),
        heading=_get(q, "heading", "qr.", str, QrStyle.heading),
        foreground=_color(q, "foreground", "qr.", QrStyle.foreground),
        background=_color(q, "background", "qr.", QrStyle.background),
    )
    _check_box("QR box", qr.x, qr.y, qr.size, qr.size, image_size)

    return TemplateConfig(template_image=image_path, image_size=image_size, name=name, qr=qr)
