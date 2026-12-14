import json
import sys
from pathlib import Path

from .config import ConfigError


def default_catalog_path() -> Path:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    return base / "templates" / "catalog.json"


def load_catalog(path: Path) -> dict[str, tuple[Path, Path]]:
    """Map each template name to its (image, config) paths."""
    path = Path(path).resolve()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Cannot read template catalog {path}: {exc}") from exc
    entries = data.get("templates") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ConfigError("The template catalog must contain a non-empty templates list.")
    templates: dict[str, tuple[Path, Path]] = {}
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ConfigError(f"Catalog entry {index} must be an object.")
        for key in ("name", "image", "config"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                raise ConfigError(f"Catalog entry {index} needs a non-empty {key}.")
        name = entry["name"].strip()
        if name in templates:
            raise ConfigError(f"Catalog template name {name!r} is duplicated.")
        templates[name] = ((path.parent / entry["image"]).resolve(), (path.parent / entry["config"]).resolve())
    return templates
