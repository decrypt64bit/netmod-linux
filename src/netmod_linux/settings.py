"""Persistent settings and profile storage using XDG directories."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, List

from .models import Profile

DEFAULTS: Dict[str, Any] = {
    "socks_port": 1080,
    "http_port": 1081,
    "dns": "1.1.1.1",
    "dns2": "8.8.8.8",
    "mode": "socks",  # socks | tun
    "system_proxy": True,
    "tethering": False,
    "tethering_address": "0.0.0.0",
    "tun_name": "netmod0",
    "tun_addr": "10.55.0.2/30",
    "auto_reconnect": True,
    "ping_interval": 30,
    "loglevel": "warning",
    "bypass_private": True,
    "root_backend": "auto",
    "startup_minimized": False,
    "last_profile": "",
}


def _base(path_var: str, fallback: str) -> Path:
    value = os.environ.get(path_var)
    return Path(value) if value else Path.home() / fallback


CONFIG_DIR = _base("XDG_CONFIG_HOME", ".config") / "netmod-linux"
DATA_DIR = _base("XDG_DATA_HOME", ".local/share") / "netmod-linux"
CACHE_DIR = _base("XDG_CACHE_HOME", ".cache") / "netmod-linux"


class Settings:
    def __init__(self) -> None:
        self.values: Dict[str, Any] = dict(DEFAULTS)
        self._lock = threading.RLock()
        self.path = CONFIG_DIR / "settings.json"
        self.profiles_path = DATA_DIR / "profiles.json"
        for directory in (CONFIG_DIR, DATA_DIR, CACHE_DIR / "runtime"):
            directory.mkdir(parents=True, exist_ok=True)
        self.load()

    def load(self) -> None:
        with self._lock:
            if self.path.is_file():
                try:
                    stored = json.loads(self.path.read_text(encoding="utf-8"))
                    if isinstance(stored, dict):
                        self.values.update(stored)
                except (OSError, ValueError):
                    pass

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.values, indent=2, ensure_ascii=False), encoding="utf-8"
            )

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self.values.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self.values[key] = value
        self.save()

    def update(self, values: Dict[str, Any]) -> None:
        with self._lock:
            self.values.update(values)
        self.save()

    def load_profiles(self) -> List[Profile]:
        if not self.profiles_path.is_file():
            return []
        try:
            data = json.loads(self.profiles_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if isinstance(data, dict):
            data = data.get("profiles", [])
        return [Profile.from_dict(item) for item in data if isinstance(item, dict)]

    def save_profiles(self, profiles: List[Profile]) -> None:
        self.profiles_path.parent.mkdir(parents=True, exist_ok=True)
        self.profiles_path.write_text(
            json.dumps(
                {"version": 1, "profiles": [p.to_dict() for p in profiles]},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
