"""WireGuard engine using the vendored `wg` tool via a root helper."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .. import settings as settings_mod
from ..models import Profile
from ..utils import bundled_binary, root_command, run
from .common import HelperProcess, interface_exists


def build_config(profile: Profile, settings: Any) -> str:
    cfg = profile.config
    interface = cfg.get("interface", {})
    peer = cfg.get("peer", {})
    private_key = str(interface.get("privatekey", ""))
    public_key = str(peer.get("publickey", ""))
    if not private_key or not public_key:
        raise RuntimeError("WireGuard profile is missing interface/peer keys")

    lines = ["[Interface]", f"PrivateKey = {private_key}"]
    addresses = cfg.get("addresses") or []
    if addresses:
        lines.append("Address = " + ", ".join(addresses))
    dns = cfg.get("dns") or []
    if not dns:
        dns = [str(settings.get("dns", "1.1.1.1"))]
    lines.append("DNS = " + ", ".join(dns))
    mtu = interface.get("mtu")
    if mtu:
        lines.append(f"MTU = {mtu}")

    lines += ["", "[Peer]", f"PublicKey = {public_key}"]
    allowed = cfg.get("allowed_ips") or ["0.0.0.0/0", "::/0"]
    lines.append("AllowedIPs = " + ", ".join(allowed))
    if cfg.get("endpoint"):
        lines.append(f"Endpoint = {cfg['endpoint']}")
    keepalive = peer.get("persistentkeepalive")
    if keepalive:
        lines.append(f"PersistentKeepalive = {keepalive}")
    psk = peer.get("presharedkey")
    if psk:
        lines.append(f"PresharedKey = {psk}")
    return "\n".join(lines) + "\n"


def start(
    profile: Profile, settings: Any, log: Callable[[str], None]
) -> HelperProcess:
    wg_binary = bundled_binary("wg")
    if not wg_binary:
        raise RuntimeError(
            "WireGuard tools are not bundled. Install wireguard-tools and rebuild."
        )
    iface = str(settings.get("tun_name", "netmod0"))
    runtime = settings_mod.CACHE_DIR / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    path = runtime / "wireguard.conf"
    path.write_text(build_config(profile, settings), encoding="utf-8")
    path.chmod(0o600)

    helper = Path(__file__).resolve().parents[3] / "packaging" / "netmod-helper"
    if not helper.is_file():
        helper = Path("/usr/libexec/netmod-linux/netmod-helper")
    log(f"Starting WireGuard interface {iface}")
    code, output = run(
        root_command([str(helper), "wg-up", str(path), iface, wg_binary]), timeout=45
    )
    if output.strip():
        log(output.strip())
    if code != 0:
        raise RuntimeError(f"WireGuard setup failed (exit {code})")
    log(f"WireGuard interface {iface} is up")
    return HelperProcess(
        [str(helper), "wg-down", iface],
        lambda: interface_exists(iface),
        log,
    )
