from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]  # commerce-ops/


@dataclass
class Settings:
    rules: dict
    database_url: str
    data_dir: Path

    @property
    def inbox(self) -> Path:
        return self.data_dir / "inbox"

    @property
    def outbox(self) -> Path:
        return self.data_dir / "outbox"

    def channel(self, name: str) -> dict:
        return self.rules["channels"][name]

    def commission_rate(self, channel: str, category: str) -> float:
        rates = self.channel(channel)["commission"]
        return rates.get(category, rates["default"])


def load_settings(rules_path: str | Path | None = None, database_url: str | None = None,
                  data_dir: str | Path | None = None) -> Settings:
    rules_path = Path(rules_path or os.getenv("RULES_PATH", ROOT / "config" / "rules.yaml"))
    data = Path(data_dir or os.getenv("DATA_DIR", ROOT / "data"))
    data.mkdir(parents=True, exist_ok=True)
    url = database_url or os.getenv("DATABASE_URL") or f"sqlite:///{data / 'commerce.db'}"
    with open(rules_path, encoding="utf-8") as f:
        rules = yaml.safe_load(f)
    return Settings(rules=rules, database_url=url, data_dir=data)
