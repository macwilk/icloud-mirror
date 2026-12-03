import os
from pathlib import Path
from typing import override

import yaml
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

APP = "icloud-mirror"


class SettingsError(Exception):
    pass


class Settings(BaseSettings):
    """Settings from the environment, over the config file, over these defaults.

    Lists take JSON in the environment, like EXCLUDE='["node_modules", ".venv"]'.
    """

    model_config = SettingsConfigDict(extra="forbid")

    source: Path = Path("/source")
    destination: Path = Path("/backup")
    interval: int = Field(default=3600, ge=60)
    max_delete: int = Field(default=5000, ge=1)
    # Folder and file names left out at any depth, in rsync's --exclude pattern syntax.
    exclude: list[str] = Field(
        default_factory=lambda: [
            "node_modules",
            ".venv",
            "venv",
            ".next",
            ".turbo",
            ".terraform",
            ".pnpm-store",
            "__pycache__",
            ".mypy_cache",
            ".ruff_cache",
            ".pytest_cache",
            ".DS_Store",
            ".tmp.drivedownload",
        ]
    )

    @override
    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # The config file arrives as init values, which the environment overrides.
        return env_settings, init_settings


def default_config_path() -> Path:
    """./config.yml if there is one, otherwise the one under $XDG_CONFIG_HOME."""
    if (local := Path("config.yml")).exists():
        return local
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP / "config.yml"


def load_settings(path: Path | None = None) -> Settings:
    file = path or default_config_path()
    values: object = {}
    if file.exists():
        values = yaml.safe_load(file.read_text()) or {}
    elif path is not None:
        msg = f"{path} doesn't exist"
        raise SettingsError(msg)
    source = file if file.exists() else "settings"
    if not isinstance(values, dict):
        msg = f"{source}: expected a mapping of settings"
        raise SettingsError(msg)
    try:
        return Settings(**values)
    except ValidationError as err:
        msg = f"{source}: {err}"
        raise SettingsError(msg) from err
