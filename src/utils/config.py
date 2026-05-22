"""Config loader — reads YAML and returns a plain dict."""

from pathlib import Path
import yaml


def load_config(path: Path) -> dict:
    with open(path, "r") as f:
        config = yaml.safe_load(f)

    _validate(config)
    return config


def _validate(config: dict) -> None:
    required = [
        ("telegram.api_id",),
        ("telegram.api_hash",),
        ("telegram.phone",),
        ("channels",),
        ("ai.provider",),
        ("ai.api_key",),
        ("ai.system_prompt",),
    ]
    for keys in required:
        node = config
        for k in keys[0].split("."):
            if not isinstance(node, dict) or k not in node:
                raise ValueError(f"Missing required config key: {keys[0]}")
            node = node[k]
        if not node and node != 0:
            raise ValueError(f"Config key '{keys[0]}' must not be empty")
