import json
import os
from pathlib import Path

import pytest
from PIL import Image

ARIAL = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf"


@pytest.fixture
def template_png(tmp_path):
    path = tmp_path / "template.png"
    Image.new("RGBA", (600, 400), (0, 0, 0, 0)).save(path)
    return path


def _base_config(template_png: Path) -> dict:
    return {
        "name": {
            "x": 20, "y": 20, "width": 300, "height": 80,
            "font_file": str(ARIAL), "font_size": 48, "min_font_size": 12,
            "color": "#112233", "align": "center",
        },
        "qr": {"x": 440, "y": 240, "size": 150},
    }


@pytest.fixture
def write_config(tmp_path, template_png):
    """Write a config JSON. Pass `mutate` to change the dict before writing."""

    def _write(mutate=None, name="config.json"):
        data = _base_config(template_png)
        if mutate:
            mutate(data)
        path = tmp_path / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    return _write


@pytest.fixture
def config_file(write_config):
    return write_config()
