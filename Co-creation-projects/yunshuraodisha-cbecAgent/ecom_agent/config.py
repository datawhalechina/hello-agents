"""YAML configuration loading, validation and serializable snapshots."""

from __future__ import annotations

from datetime import date, datetime, time
from enum import Enum
from pathlib import Path
from typing import Any, Mapping, TypeVar

import yaml
from pydantic import BaseModel

from .models import (
    AccessMode,
    DiscoveryConfig,
    EmailSettings,
    OutreachConfig,
    WorkflowConfig,
)

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
ModelT = TypeVar("ModelT", bound=BaseModel)


class ConfigError(ValueError):
    """Raised when a YAML configuration file has an invalid shape."""


def load_yaml(path: str | Path) -> dict[str, Any]:
    """Load a YAML mapping using the safe loader."""

    yaml_path = Path(path)
    try:
        with yaml_path.open("r", encoding="utf-8-sig") as handle:
            data = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {yaml_path}: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, Mapping):
        raise ConfigError(f"Configuration root in {yaml_path} must be a mapping")
    return dict(data)


def validate_config(data: Mapping[str, Any], model_type: type[ModelT]) -> ModelT:
    """Validate a configuration mapping with a Pydantic v2 model."""

    if not isinstance(data, Mapping):
        raise ConfigError("Configuration data must be a mapping")
    return model_type.model_validate(dict(data))


def load_config(
    path: str | Path = DEFAULT_CONFIG_DIR / "workflow.yaml",
    model_type: type[ModelT] | None = None,
) -> dict[str, Any] | ModelT:
    """Load YAML and optionally validate it as ``model_type``.

    With no model type the raw mapping is returned, which is useful for tools
    that need to inspect the complete configuration.
    """

    data = load_yaml(path)
    if model_type is None:
        return data
    return validate_config(data, model_type)


def load_discovery_config(path: str | Path | None = None) -> DiscoveryConfig:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_DIR / "influencer_rules.yaml"
    return validate_config(load_yaml(config_path), DiscoveryConfig)


def load_outreach_config(path: str | Path | None = None) -> OutreachConfig:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_DIR / "outreach_rules.yaml"
    return validate_config(load_yaml(config_path), OutreachConfig)


def load_email_settings(path: str | Path | None = None) -> EmailSettings:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_DIR / "email_settings.yaml"
    return validate_config(load_yaml(config_path), EmailSettings)


def load_configs(config_dir: str | Path | None = None) -> dict[str, Any]:
    """Load and validate the complete configuration set."""

    directory = Path(config_dir) if config_dir is not None else DEFAULT_CONFIG_DIR
    return {
        "workflow": load_workflow_config(directory),
        "discovery": load_discovery_config(directory / "influencer_rules.yaml"),
        "outreach": load_outreach_config(directory / "outreach_rules.yaml"),
        "email": load_email_settings(directory / "email_settings.yaml"),
    }


def load_workflow_config(config_dir: str | Path | None = None) -> WorkflowConfig:
    """Load the aggregate workflow configuration.

    ``config_dir`` may also point directly at a workflow YAML file.  Separate
    discovery/outreach files remain available through their dedicated loaders.
    """

    if config_dir is None:
        config_path = DEFAULT_CONFIG_DIR / "workflow.yaml"
    else:
        candidate = Path(config_dir)
        config_path = candidate if candidate.suffix.lower() in {".yaml", ".yml"} else candidate / "workflow.yaml"
    return validate_config(load_yaml(config_path), WorkflowConfig)


def config_snapshot(value: Any) -> Any:
    """Convert models and common Python values to JSON-safe snapshot data.

    Task contexts frequently contain Pydantic configuration objects.  Taking a
    snapshot at task creation prevents later in-memory mutation from changing
    the historical record of what the task was asked to do.
    """

    if isinstance(value, BaseModel):
        return config_snapshot(value.model_dump(mode="python"))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping):
        return {str(key): config_snapshot(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [config_snapshot(item) for item in value]
    if value is None or isinstance(value, str | int | float | bool):
        return value
    raise TypeError(f"Unsupported configuration snapshot value: {type(value).__name__}")


def save_config_snapshot(path: str | Path, config: Any) -> None:
    """Atomically persist a JSON configuration snapshot."""

    from .files import FileManager

    FileManager().write_json(Path(path), config_snapshot(config))


__all__ = [
    "AccessMode",
    "DEFAULT_CONFIG_DIR",
    "ConfigError",
    "DiscoveryConfig",
    "EmailSettings",
    "OutreachConfig",
    "WorkflowConfig",
    "config_snapshot",
    "load_config",
    "load_configs",
    "load_discovery_config",
    "load_email_settings",
    "load_outreach_config",
    "load_workflow_config",
    "load_yaml",
    "save_config_snapshot",
    "validate_config",
]
