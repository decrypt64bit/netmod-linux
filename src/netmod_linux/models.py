"""Data models for NetMod Linux."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class Profile:
    """A single connection profile.

    ``kind`` selects the engine that knows how to run the profile:
      * ``xray``      - an Xray outbound object (vmess/vless/trojan/shadowsocks/socks/http)
      * ``ssh``       - SSH dynamic forwarding
      * ``wireguard`` - WireGuard peer configuration
      * ``dnstt``     - DNSTT DNS tunnel
      * ``ssr``       - ShadowsocksR (needs ssr-local)
    """

    name: str
    kind: str
    config: Dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    enabled: bool = True
    ping: Optional[int] = None
    created: float = field(default_factory=time.time)
    last_used: float = 0.0
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def protocol(self) -> str:
        if self.kind == "xray":
            return str(self.config.get("protocol", "xray")).upper()
        return self.kind.upper()

    @property
    def server(self) -> str:
        if self.kind == "xray":
            vnext = self.config.get("settings", {}).get("vnext") or []
            servers = self.config.get("settings", {}).get("servers") or []
            if vnext:
                return str(vnext[0].get("address", ""))
            if servers:
                return str(servers[0].get("address", ""))
            return ""
        return str(self.meta.get("host", self.meta.get("domain", "")))

    @property
    def port(self) -> int:
        if self.kind == "xray":
            vnext = self.config.get("settings", {}).get("vnext") or []
            servers = self.config.get("settings", {}).get("servers") or []
            if vnext:
                return int(vnext[0].get("port", 0))
            if servers:
                return int(servers[0].get("port", 0))
            return 0
        return int(self.meta.get("port", 0))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "config": self.config,
            "id": self.id,
            "enabled": self.enabled,
            "ping": self.ping,
            "created": self.created,
            "last_used": self.last_used,
            "meta": self.meta,
        }

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "Profile":
        return cls(
            name=str(value.get("name", "Unnamed")),
            kind=str(value.get("kind", "xray")),
            config=value.get("config") or {},
            id=str(value.get("id") or uuid.uuid4().hex),
            enabled=bool(value.get("enabled", True)),
            ping=value.get("ping"),
            created=float(value.get("created") or time.time()),
            last_used=float(value.get("last_used") or 0),
            meta=value.get("meta") or {},
        )
