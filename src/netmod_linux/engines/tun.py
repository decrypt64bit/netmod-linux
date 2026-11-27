"""System-wide TUN mode through the root helper and tun2socks."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from ..utils import bundled_binary, root_command, run
from .common import HelperProcess, interface_exists


def helper_path() -> str:
    local = Path(__file__).resolve().parents[3] / "packaging" / "netmod-helper"
    if local.is_file():
        return str(local)
    return "/usr/libexec/netmod-linux/netmod-helper"


def start(settings: Any, log: Callable[[str], None], proxy_host: str = "") -> HelperProcess:
    tun2socks = bundled_binary("tun2socks")
    if not tun2socks:
        raise RuntimeError(
            "tun2socks is not bundled in this AppImage; rebuild the AppImage "
            "or switch to SOCKS mode."
        )
    iface = str(settings.get("tun_name", "netmod0"))
    port = int(settings.get("socks_port", 1080))
    address = str(settings.get("tun_addr", "10.55.0.2/30"))
    dns = str(settings.get("dns", "1.1.1.1"))
    iface_mtu = "1500"

    log(f"Starting TUN interface {iface} -> SOCKS 127.0.0.1:{port}")
    command = root_command(
        [
            helper_path(),
            "tun-up",
            iface,
            address,
            iface_mtu,
            str(port),
            dns,
            tun2socks,
            proxy_host,
        ]
    )
    code, output = run(command, timeout=60)
    if output.strip():
        log(output.strip())
    if code != 0:
        raise RuntimeError(f"TUN setup failed (exit {code}). Root access is required.")

    log(f"TUN interface {iface} is up")
    return HelperProcess(
        [helper_path(), "tun-down", iface],
        lambda: interface_exists(iface),
        log,
    )
