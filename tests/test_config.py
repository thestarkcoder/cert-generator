import os
import shutil
from datetime import date
from pathlib import Path

import pytest

from certgen.config import ConfigError, load_config
from certgen.models import format_date


def test_loads_valid_config(config_file, template_png):
    cfg = load_config(config_file, template_png)
    assert cfg.image_size == (600, 400)
    assert cfg.name.align == "center"
    assert cfg.qr.heading == "Certificate of Attendance"


def test_bare_font_name_resolves_to_windows_fonts(write_config, template_png):
    path = write_config(lambda d: d["name"].update(font_file="arial.ttf"))
    cfg = load_config(path, template_png)
    expected = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf"
    assert cfg.name.font_file.resolve() == expected.resolve()


def test_font_installed_for_current_user_resolves(write_config, tmp_path, monkeypatch, template_png):
    user_fonts = tmp_path / "local" / "Microsoft" / "Windows" / "Fonts"
    user_fonts.mkdir(parents=True)
    shutil.copy(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf", user_fonts / "userfont.ttf")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    cfg = load_config(write_config(lambda d: d["name"].update(font_file="userfont.ttf")), template_png)
    assert cfg.name.font_file == (user_fonts / "userfont.ttf").resolve()


def test_relative_font_ignores_working_directory(write_config, tmp_path, monkeypatch, template_png):
    cwd = tmp_path / "elsewhere"
    cwd.mkdir()
    shutil.copy(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf", cwd / "cwdfont.ttf")
    monkeypatch.chdir(cwd)
    with pytest.raises(ConfigError, match="font"):
        load_config(write_config(lambda d: d["name"].update(font_file="cwdfont.ttf")), template_png)


def test_name_box_outside_image_rejected(write_config, template_png):
    path = write_config(lambda d: d["name"].update(x=550, width=100))
    with pytest.raises(ConfigError, match="name box"):
        load_config(path, template_png)


def test_qr_box_outside_image_rejected(write_config, template_png):
    path = write_config(lambda d: d["qr"].update(y=300))
    with pytest.raises(ConfigError, match="QR box"):
        load_config(path, template_png)


def test_missing_font_rejected(write_config, template_png):
    path = write_config(lambda d: d["name"].update(font_file="no-such-font.ttf"))
    with pytest.raises(ConfigError, match="font"):
        load_config(path, template_png)


def test_min_font_larger_than_max_rejected(write_config, template_png):
    path = write_config(lambda d: d["name"].update(min_font_size=60))
    with pytest.raises(ConfigError, match="min_font_size"):
        load_config(path, template_png)


def test_bad_color_rejected(write_config, template_png):
    path = write_config(lambda d: d["name"].update(color="green"))
    with pytest.raises(ConfigError, match="color"):
        load_config(path, template_png)


def test_bad_align_rejected(write_config, template_png):
    path = write_config(lambda d: d["name"].update(align="middle"))
    with pytest.raises(ConfigError, match="align"):
        load_config(path, template_png)


def test_missing_key_names_the_key(write_config, template_png):
    path = write_config(lambda d: d["name"].pop("width"))
    with pytest.raises(ConfigError, match=r"name\.width"):
        load_config(path, template_png)


def test_missing_template_image_rejected(config_file, tmp_path):
    with pytest.raises(ConfigError, match="Template image"):
        load_config(config_file, tmp_path / "missing.png")


def test_invalid_json_rejected(tmp_path, template_png):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON"):
        load_config(path, template_png)


def test_format_date():
    assert format_date(date(2026, 12, 5)) == "December 5, 2026"
