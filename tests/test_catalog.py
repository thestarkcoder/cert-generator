import json

import pytest

from certgen.catalog import load_catalog
from certgen.config import ConfigError, load_config


def test_catalog_pairs_image_with_config_relative_to_catalog(tmp_path, config_file, template_png):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"templates": [{
        "name": "Sample certificate", "image": template_png.name, "config": config_file.name,
    }]}), encoding="utf-8")
    image, config_path = load_catalog(path)["Sample certificate"]
    config = load_config(config_path, image)
    assert config.template_image == template_png.resolve()
    assert config.image_size == (600, 400)
    assert config.name.font_size == 48


@pytest.mark.parametrize("data", [
    {},
    {"templates": []},
    {"templates": [{"name": "Incomplete", "image": "image.png"}]},
    {"templates": [
        {"name": "Duplicate", "image": "one.png", "config": "one.json"},
        {"name": "Duplicate", "image": "two.png", "config": "two.json"},
    ]},
])
def test_invalid_catalog_rejected(tmp_path, data):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="[Cc]atalog"):
        load_catalog(path)


def test_missing_catalog_has_actionable_error(tmp_path):
    with pytest.raises(ConfigError, match="[Cc]atalog"):
        load_catalog(tmp_path / "missing.json")
