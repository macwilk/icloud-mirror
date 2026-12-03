from pathlib import Path

import pytest

from icloud_mirror.settings import Settings, SettingsError, default_config_path, load_settings

EXAMPLE = Path(__file__).parents[1] / "config.example.yml"


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))


def config(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.yml"
    path.write_text(text)
    return path


def test_the_example_lists_the_defaults() -> None:
    assert load_settings(EXAMPLE) == Settings()


def test_the_environment_wins_over_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = config(tmp_path, "interval: 600\nmax_delete: 10\n")
    monkeypatch.setenv("INTERVAL", "900")
    monkeypatch.setenv("EXCLUDE", '["node_modules"]')
    settings = load_settings(path)
    assert (settings.interval, settings.exclude) == (900, ["node_modules"])
    assert settings.max_delete == 10, "keys the environment leaves out keep the file's values"


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("interval: 30\n", "greater than or equal to 60"),
        ("max_delete: 0\n", "greater than or equal to 1"),
        ("excludes: [x]\n", "excludes"),
        ("- a list\n", "expected a mapping"),
    ],
)
def test_rejects_a_bad_file(tmp_path: Path, text: str, error: str) -> None:
    with pytest.raises(SettingsError, match=error):
        load_settings(config(tmp_path, text))


def test_a_named_config_file_has_to_exist(tmp_path: Path) -> None:
    with pytest.raises(SettingsError, match="doesn't exist"):
        load_settings(tmp_path / "missing.yml")


def test_default_config_path(tmp_path: Path) -> None:
    assert default_config_path() == tmp_path / "xdg" / "icloud-mirror" / "config.yml"
    Path("config.yml").touch()
    assert default_config_path() == Path("config.yml")
