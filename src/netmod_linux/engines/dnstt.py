"""DNSTT DNS-tunnel engine (wraps the dnstt-client binary)."""
from __future__ import annotations

import subprocess
from typing import Any

from ..models import Profile
from ..utils import bundled_binary


def start(profile: Profile, settings: Any, port: int) -> subprocess.Popen:
    binary = bundled_binary("dnstt-client")
    if not binary:
        raise RuntimeError(
            "dnstt-client is not bundled in this AppImage; rebuild the AppImage."
        )
    cfg = profile.config
    args = [binary]
    if cfg.get("udp"):
        args += ["-udp", str(cfg["udp"])]
    elif cfg.get("doh"):
        args += ["-doh", str(cfg["doh"])]
    elif cfg.get("dot"):
        args += ["-dot", str(cfg["dot"])]
    else:
        raise RuntimeError("DNSTT profile needs a UDP, DoH or DoT resolver")
    if cfg.get("pubkey"):
        args += ["-pubkey", str(cfg["pubkey"])]
    else:
        raise RuntimeError("DNSTT profile needs a public key")
    args += [str(cfg.get("domain", "")), f"127.0.0.1:{port}"]
    if not cfg.get("domain"):
        raise RuntimeError("DNSTT profile needs a domain")
    return subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,
    )
