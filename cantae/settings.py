"""Caminhos e configuração da aplicação."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    config_dir: Path = PROJECT_ROOT / "config"
    web_dir: Path = PROJECT_ROOT / "web"

    @property
    def library_dir(self) -> Path:
        return self.data_dir / "library"

    @property
    def results_file(self) -> Path:
        return self.data_dir / "results.jsonl"

    @property
    def players_file(self) -> Path:
        return self.data_dir / "players.json"

    @property
    def archive_dir(self) -> Path:
        return self.data_dir / "archive"

    @property
    def temp_dir(self) -> Path:
        return self.data_dir / "tmp"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.library_dir, self.temp_dir):
            d.mkdir(parents=True, exist_ok=True)

    def scoring(self) -> dict:
        return json.loads((self.config_dir / "scoring.json").read_text(encoding="utf-8"))


def get_settings() -> Settings:
    data = os.environ.get("CANTAE_DATA_DIR")
    return Settings(data_dir=Path(data) if data else PROJECT_ROOT / "data")
