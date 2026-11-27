"""Xray-core engine (VMess, VLESS, Trojan, Shadowsocks, SOCKS, HTTP)."""
from __future__ import annotations

import json
import shutil
import subprocess
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional

from .. import settings as settings_mod
from ..models import Profile
from ..utils import bundled_binary

PRIVATE_IPS = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "100.64.0.0/10",
    "::1/128",
    "fc00::/7",
    "fe80::/10",
]


def build_config(profile: Profile, settings: Any) -> Dict[str, Any]:
    socks_port = int(settings.get("socks_port", 1080))
    http_port = int(settings.get("http_port", 1081))
    tethering = bool(settings.get("tethering", False))
    bind = "0.0.0.0" if tethering else "127.0.0.1"

    inbounds: list[Dict[str, Any]] = [
        {
            "tag": "socks-in",
            "port": socks_port,
            "listen": "127.0.0.1",
            "protocol": "socks",
            "settings": {"auth": "noauth", "udp": True, "allowTransparent": False},
            "sniffing": {
                "enabled": True,
                "destOverride": ["http", "tls", "quic"],
                "routeOnly": True,
            },
        },
        {
            "tag": "http-in",
            "port": http_port,
            "listen": bind,
            "protocol": "http",
            "settings": {"auth": "noauth"},
        },
    ]

    dns = {
        "servers": [
            str(settings.get("dns", "1.1.1.1")),
            str(settings.get("dns2", "8.8.8.8")),
        ]
    }
    routing: Dict[str, Any] = {"domainStrategy": "IPIfNonMatch", "rules": []}
    if bool(settings.get("bypass_private", True)):
        routing["rules"].append({"ip": PRIVATE_IPS, "outboundTag": "direct"})

    full = profile.meta.get("full_config")
    if isinstance(full, dict):
        outbounds = deepcopy(full.get("outbounds") or [profile.config])
        if isinstance(full.get("dns"), dict):
            dns = deepcopy(full["dns"])
        if isinstance(full.get("routing"), dict):
            routing = deepcopy(full["routing"])
            routing.setdefault("rules", [])
        if isinstance(full.get("log"), dict):
            log = deepcopy(full["log"])
        else:
            log = {"loglevel": str(settings.get("loglevel", "warning"))}
    else:
        outbound = deepcopy(profile.config)
        outbound["tag"] = "proxy"
        outbounds = [outbound]
        log = {"loglevel": str(settings.get("loglevel", "warning"))}

    tags = {item.get("tag") for item in outbounds if isinstance(item, dict)}
    if "direct" not in tags:
        outbounds.append({"protocol": "freedom", "tag": "direct", "settings": {}})

    return {
        "log": log,
        "inbounds": inbounds,
        "outbounds": outbounds,
        "routing": routing,
        "dns": dns,
    }


def start(profile: Profile, settings: Any) -> subprocess.Popen:
    binary = bundled_binary("xray")
    if not binary:
        raise RuntimeError(
            "The Xray engine is missing from this AppImage. "
            "Install Xray-core or rebuild the AppImage."
        )
    config = build_config(profile, settings)
    runtime = settings_mod.CACHE_DIR / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    path = runtime / "xray-config.json"
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")

    return subprocess.Popen(
        [binary, "run", "-c", str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,
    )


def config_preview(profile: Profile, settings: Any) -> str:
    return json.dumps(build_config(profile, settings), indent=2, ensure_ascii=False)
