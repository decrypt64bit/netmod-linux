"""ShadowsocksR engine.

Xray does not implement the ShadowsocksR protocol, so an ``ssr-local`` binary
is optional. When it is not bundled the profile remains importable and the UI
shows a precise explanation instead of failing cryptically.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .. import settings as settings_mod
from ..models import Profile
from ..utils import bundled_binary


def start(profile: Profile, port: int) -> subprocess.Popen:
    binary = bundled_binary("ssr-local")
    if not binary:
        raise RuntimeError(
            "ShadowsocksR needs an ssr-local binary, which is not bundled in "
            "this build. Convert the profile to Shadowsocks/VLESS where possible."
        )
    runtime = settings_mod.CACHE_DIR / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    config_path = runtime / "ssr-config.json"
    cfg = dict(profile.config)
    cfg.setdefault("local_address", "127.0.0.1")
    cfg.setdefault("local_port", port)
    cfg.setdefault("timeout", 300)
    config_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return subprocess.Popen(
        [binary, "-c", str(config_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,
    )
