"""Optional desktop-wide proxy configuration (GNOME / KDE / environment)."""
from __future__ import annotations

import os
from pathlib import Path

from . import settings as settings_mod
from .utils import run

STATE = settings_mod.CONFIG_DIR / "proxy-state.json"


def _gsettings(args: list[str]) -> None:
    run(["gsettings"] + args, timeout=8)


def _kwrite(group: str, key: str, value: str) -> None:
    for tool in ("kwriteconfig6", "kwriteconfig5"):
        code, _ = run(
            [tool, "--file", "kioslaverc", "--group", group, "--key", key, value],
            timeout=8,
        )
        if code == 0:
            return


def enable(settings: object) -> str:
    """Enable the manual proxy in the desktop environment. Returns a summary."""
    port = int(settings.get("socks_port", 1080))  # type: ignore[attr-defined]
    http_port = int(settings.get("http_port", 1081))  # type: ignore[attr-defined]
    ignore = "localhost,127.0.0.1,169.254.0.0/16,10.0.0.0/8,192.168.0.0/16,172.16.0.0/12"
    actions: list[str] = []

    if os.environ.get("XDG_CURRENT_DESKTOP", "").lower().find("gnome") >= 0 or os.environ.get(
        "GSETTINGS_SCHEMA_DIR"
    ):
        _gsettings(["set", "org.gnome.system.proxy", "mode", "manual"])
        _gsettings(["set", "org.gnome.system.proxy.socks", "host", "127.0.0.1"])
        _gsettings(["set", "org.gnome.system.proxy.socks", "port", str(port)])
        _gsettings(["set", "org.gnome.system.proxy.http", "host", "127.0.0.1"])
        _gsettings(["set", "org.gnome.system.proxy.http", "port", str(http_port)])
        _gsettings(["set", "org.gnome.system.proxy", "ignore-hosts", f"['{ignore}']"])
        actions.append("GNOME")

    if os.environ.get("XDG_CURRENT_DESKTOP", "").lower().find("kde") >= 0:
        _kwrite("Proxy Settings", "ProxyType", "1")
        _kwrite("Proxy Settings", "socksProxy", f"socks://127.0.0.1 {port}")
        _kwrite("Proxy Settings", "httpProxy", f"http://127.0.0.1 {http_port}")
        _kwrite("Proxy Settings", "noProxyFor", ignore.replace(",", ", "))
        actions.append("KDE")

    env_file = settings_mod.CONFIG_DIR / "env.sh"
    env_file.write_text(
        f"export http_proxy=http://127.0.0.1:{http_port}\n"
        f"export https_proxy=http://127.0.0.1:{http_port}\n"
        f"export ALL_PROXY=socks5h://127.0.0.1:{port}\n"
        f"export no_proxy=localhost,127.0.0.1,10.0.0.0/8,192.168.0.0/16\n",
        encoding="utf-8",
    )
    STATE.write_text("enabled", encoding="utf-8")
    return ", ".join(actions) if actions else "environment only"


def disable() -> str:
    actions: list[str] = []
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if "gnome" in desktop:
        _gsettings(["set", "org.gnome.system.proxy", "mode", "'none'"])
        actions.append("GNOME")
    if "kde" in desktop:
        _kwrite("Proxy Settings", "ProxyType", "0")
        actions.append("KDE")
    env_file = settings_mod.CONFIG_DIR / "env.sh"
    if env_file.exists():
        env_file.unlink()
    if STATE.exists():
        STATE.unlink()
    return ", ".join(actions) if actions else "environment only"


def is_enabled() -> bool:
    return STATE.exists()
