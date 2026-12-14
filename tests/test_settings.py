import pytest

from certgen.settings import load_settings, save_settings, settings_path


@pytest.fixture(autouse=True)
def appdata(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))


def test_round_trip():
    save_settings({"a": 1, "title": "José"})
    assert load_settings() == {"a": 1, "title": "José"}


def test_missing_returns_empty():
    assert load_settings() == {}


@pytest.mark.parametrize("text", ["{not json", "[1, 2]"])
def test_corrupt_or_non_object_returns_empty(text):
    settings_path().parent.mkdir(parents=True)
    settings_path().write_text(text, encoding="utf-8")
    assert load_settings() == {}


def test_settings_path_under_appdata(tmp_path):
    assert settings_path() == tmp_path / "CertGen" / "settings.json"
