"""Bilibili 弹幕插件配置持久化。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class BilibiliLiveConfig:
    room_id: int = 0
    debounce_interval: float = 5.0
    max_wait_interval: float = 15.0
    sessdata: str = ""

    def clamp(self) -> None:
        if self.room_id < 0:
            self.room_id = 0
        if self.debounce_interval < 1.0:
            self.debounce_interval = 5.0
        if self.max_wait_interval < self.debounce_interval:
            self.max_wait_interval = self.debounce_interval * 3


def default_config_path(plugin_root: Path) -> Path:
    return plugin_root / "config.json"


def load_config(path: Path) -> BilibiliLiveConfig:
    if not path.is_file():
        return BilibiliLiveConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return BilibiliLiveConfig()
        return BilibiliLiveConfig(
            room_id=int(raw.get("room_id", 0)),
            debounce_interval=float(raw.get("debounce_interval", 5.0)),
            max_wait_interval=float(raw.get("max_wait_interval", 15.0)),
            sessdata=str(raw.get("sessdata", "")),
        )
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return BilibiliLiveConfig()


def save_config(path: Path, cfg: BilibiliLiveConfig) -> None:
    cfg.clamp()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8"
    )
