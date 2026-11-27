"""Import parsers for the formats NetMod understands.

Standard, interoperable formats are supported: vmess://, vless://, trojan://,
ss://, ssr://, ssh://, dnstt://, Xray JSON and WireGuard .conf files.

NetMod's proprietary encrypted ``.nm`` files cannot be decoded without the
vendor's key material; we surface a clear error for those instead of silently
ignoring them.
"""
from __future__ import annotations

import base64
import binascii
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .models import Profile


class ImportError_(ValueError):
    """Raised when a config cannot be parsed."""


def _b64decode(value: str) -> bytes:
    value = value.strip()
    value += "=" * (-len(value) % 4)
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            return decoder(value)
        except (binascii.Error, ValueError):
            continue
    raise ImportError_("Invalid base64 data")


def _decode(value: str) -> str:
    try:
        return _b64decode(value).decode("utf-8")
    except UnicodeDecodeError:
        return _b64decode(value).decode("latin-1")


def _first(query: Dict[str, List[str]], key: str, default: str = "") -> str:
    values = query.get(key)
    return values[0] if values else default


def _fragment(url: urllib.parse.SplitResult) -> str:
    return urllib.parse.unquote(url.fragment or "")


def _stream_settings(
    network: str,
    *,
    host: str = "",
    path: str = "",
    tls: str = "",
    sni: str = "",
    alpn: str = "",
    fingerprint: str = "",
    header_type: str = "none",
    service_name: str = "",
    security: str = "",
    key: str = "",
) -> Dict[str, Any]:
    network = (network or "tcp").lower()
    settings: Dict[str, Any] = {"network": network}

    secure = str(tls).strip().lower() in ("tls", "yes", "true", "1")
    if secure:
        tls_settings: Dict[str, Any] = {
            "serverName": sni or host,
            "allowInsecure": False,
        }
        if alpn:
            tls_settings["alpn"] = [x for x in alpn.split(",") if x]
        if fingerprint:
            tls_settings["fingerprint"] = fingerprint
        settings["security"] = "tls"
        settings["tlsSettings"] = tls_settings

    if network == "ws":
        settings["wsSettings"] = {
            "path": path or "/",
            "headers": {"Host": host},
        }
    elif network in ("h2", "http"):
        settings["httpSettings"] = {
            "path": path or "/",
            "host": [host] if host else [],
        }
    elif network == "grpc":
        settings["grpcSettings"] = {
            "serviceName": service_name or path or "",
            "multiMode": False,
        }
    elif network == "kcp":
        settings["kcpSettings"] = {
            "mtu": 1350,
            "tti": 50,
            "uplinkCapacity": 12,
            "downlinkCapacity": 100,
            "congestion": False,
            "readBufferSize": 1,
            "writeBufferSize": 1,
            "header": {"type": header_type or "none"},
        }
    elif network == "quic":
        settings["quicSettings"] = {
            "security": security or "none",
            "key": key,
            "header": {"type": header_type or "none"},
        }
    elif network in ("xhttp", "splice"):
        settings["xhttpSettings"] = {"path": path or "/", "host": host}
    else:
        settings["tcpSettings"] = {"header": {"type": header_type or "none"}}
    return settings


def parse_vmess(uri: str) -> Profile:
    raw = uri[len("vmess://") :]
    data = json.loads(_decode(raw))
    address = str(data.get("add", ""))
    if not address:
        raise ImportError_("VMess config has no address")
    port = int(data.get("port", 443))
    user: Dict[str, Any] = {
        "id": str(data.get("id", "")),
        "alterId": int(data.get("aid", 0) or 0),
        "security": data.get("scy") or "auto",
    }
    outbound = {
        "protocol": "vmess",
        "tag": "proxy",
        "settings": {
            "vnext": [{"address": address, "port": port, "users": [user]}],
        },
        "streamSettings": _stream_settings(
            str(data.get("net", "tcp")),
            host=str(data.get("host", "")),
            path=str(data.get("path", "")),
            tls=str(data.get("tls", "")),
            sni=str(data.get("sni", "")),
            alpn=str(data.get("alpn", "")),
            fingerprint=str(data.get("fp", "")),
            header_type=str(data.get("type", "none")),
        ),
    }
    return Profile(
        name=_fragment(urllib.parse.urlsplit(uri)) or data.get("ps") or f"VMess {address}",
        kind="xray",
        config=outbound,
        meta={"source": "vmess", "address": address, "port": port},
    )


def parse_vless(uri: str) -> Profile:
    parts = urllib.parse.urlsplit(uri)
    query = urllib.parse.parse_qs(parts.query)
    address = parts.hostname or ""
    if not address:
        raise ImportError_("VLESS config has no address")
    port = parts.port or 443
    user_id = urllib.parse.unquote(parts.username or "")
    flow = _first(query, "flow")
    encryption = _first(query, "encryption", "none")
    user: Dict[str, Any] = {"id": user_id}
    if flow:
        user["flow"] = flow
    settings: Dict[str, Any] = {
        "vnext": [{"address": address, "port": port, "users": [user]}],
        "encryption": encryption,
    }
    outbound = {
        "protocol": "vless",
        "tag": "proxy",
        "settings": settings,
        "streamSettings": _stream_settings(
            _first(query, "type", "tcp"),
            host=_first(query, "host"),
            path=_first(query, "path"),
            tls=_first(query, "tls"),
            sni=_first(query, "sni") or _first(query, "host"),
            alpn=_first(query, "alpn"),
            fingerprint=_first(query, "fp"),
            service_name=_first(query, "serviceName"),
        ),
    }
    return Profile(
        name=_fragment(parts) or f"VLESS {address}",
        kind="xray",
        config=outbound,
        meta={"source": "vless", "address": address, "port": port},
    )


def parse_trojan(uri: str) -> Profile:
    parts = urllib.parse.urlsplit(uri)
    query = urllib.parse.parse_qs(parts.query)
    address = parts.hostname or ""
    if not address:
        raise ImportError_("Trojan config has no address")
    outbound = {
        "protocol": "trojan",
        "tag": "proxy",
        "settings": {
            "servers": [
                {
                    "address": address,
                    "port": parts.port or 443,
                    "password": urllib.parse.unquote(parts.username or ""),
                }
            ]
        },
        "streamSettings": _stream_settings(
            _first(query, "type", "tcp"),
            host=_first(query, "host"),
            path=_first(query, "path"),
            tls=_first(query, "tls", "tls"),
            sni=_first(query, "sni") or _first(query, "host"),
            alpn=_first(query, "alpn"),
            fingerprint=_first(query, "fp"),
        ),
    }
    return Profile(
        name=_fragment(parts) or f"Trojan {address}",
        kind="xray",
        config=outbound,
        meta={"source": "trojan", "address": address, "port": parts.port or 443},
    )


def parse_shadowsocks(uri: str) -> Profile:
    payload = uri[len("ss://") :]
    name = ""
    if "#" in payload:
        payload, name = payload.split("#", 1)
        name = urllib.parse.unquote(name)
    if "@" in payload:
        userinfo, location = payload.rsplit("@", 1)
        if ":" not in userinfo:
            userinfo = _decode(userinfo)
        method, password = userinfo.split(":", 1)
        host, _, port_text = location.rpartition(":")
        port = int(port_text)
    else:
        decoded = _decode(payload)
        method, password = decoded.split(":", 1)
        host, _, port_text = password.rpartition("@")
        password, port_text = port_text.split(":", 1)
        port = int(port_text)
    outbound = {
        "protocol": "shadowsocks",
        "tag": "proxy",
        "settings": {
            "servers": [
                {
                    "address": host,
                    "port": port,
                    "method": method,
                    "password": password,
                }
            ]
        },
    }
    return Profile(
        name=name or f"Shadowsocks {host}",
        kind="xray",
        config=outbound,
        meta={"source": "ss", "address": host, "port": port},
    )


def parse_shadowsocksr(uri: str) -> Profile:
    payload = _decode(uri[len("ssr://") :])
    main, _, query = payload.partition("/?")
    parts = main.split(":")
    if len(parts) < 6:
        raise ImportError_("Invalid ShadowsocksR URI")
    host, port, protocol, method, obfs, password_b64 = parts[:6]
    params = urllib.parse.parse_qs(query)
    password = _decode(password_b64)
    remark = _decode(_first(params, "remark", ""))
    config = {
        "server": host,
        "server_port": int(port),
        "password": password,
        "method": method,
        "protocol": protocol,
        "obfs": obfs,
        "obfs_param": _decode(_first(params, "obfsparam", "")),
        "protocol_param": _decode(_first(params, "protoparam", "")),
    }
    return Profile(
        name=remark or f"SSR {host}",
        kind="ssr",
        config=config,
        meta={"source": "ssr", "address": host, "port": int(port)},
    )


def parse_ssh(uri: str) -> Profile:
    raw = uri[len("ssh://") :] if uri.startswith("ssh://") else uri
    query: Dict[str, List[str]] = {}
    if "?" in raw:
        raw, query_text = raw.split("?", 1)
        query = urllib.parse.parse_qs(query_text)
    name = ""
    if "#" in raw:
        raw, name = raw.split("#", 1)
        name = urllib.parse.unquote(name)
    host_port = raw.rsplit("@", 1)[-1]
    credentials = raw.rsplit("@", 1)[0] if "@" in raw else ""
    username, _, password = credentials.partition(":")
    if ":" in host_port:
        host, _, port_text = host_port.rpartition(":")
        port = int(port_text)
    else:
        host, port = host_port, 22
    config = {
        "host": host,
        "port": port,
        "username": urllib.parse.unquote(username),
        "password": urllib.parse.unquote(password),
        "private_key": urllib.parse.unquote(_first(query, "private_key")),
        "payload": urllib.parse.unquote(_first(query, "payload")),
    }
    return Profile(
        name=name or f"SSH {username}@{host}".strip("@"),
        kind="ssh",
        config=config,
        meta={
            "source": "ssh",
            "host": host,
            "port": port,
            "username": config["username"],
        },
    )


def parse_dnstt(uri: str) -> Profile:
    parts = urllib.parse.urlsplit(uri)
    query = urllib.parse.parse_qs(parts.query)
    pubkey = urllib.parse.unquote(parts.username or _first(query, "pubkey"))
    domain = parts.hostname or _first(query, "domain")
    if not domain:
        raise ImportError_("DNSTT config has no domain")
    config = {
        "domain": domain,
        "pubkey": pubkey,
        "udp": _first(query, "udp"),
        "doh": _first(query, "doh"),
        "dot": _first(query, "dot"),
    }
    return Profile(
        name=_fragment(parts) or f"DNSTT {domain}",
        kind="dnstt",
        config=config,
        meta={"source": "dnstt", "host": domain, "domain": domain, "port": 53},
    )


def parse_wireguard(text: str, name: str = "") -> Profile:
    interface: Dict[str, str] = {}
    peer: Dict[str, str] = {}
    section = ""
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            section = line.strip("[] ").lower()
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if section == "interface":
            interface[key] = value
        elif section == "peer":
            peer[key] = value
    if "privatekey" not in interface or "publickey" not in peer:
        raise ImportError_("WireGuard config is missing keys")
    addresses = [x.strip() for x in interface.get("address", "").split(",") if x.strip()]
    allowed = [x.strip() for x in peer.get("allowedips", "0.0.0.0/0").split(",") if x.strip()]
    dns = [x.strip() for x in interface.get("dns", "").split(",") if x.strip()]
    config = {
        "interface": interface,
        "peer": peer,
        "addresses": addresses,
        "allowed_ips": allowed,
        "dns": dns,
        "endpoint": peer.get("endpoint", ""),
    }
    host = config["endpoint"].split(":")[0]
    return Profile(
        name=name or f"WireGuard {host or peer.get('publickey', '')[:8]}",
        kind="wireguard",
        config=config,
        meta={"source": "wireguard", "host": host, "port": 0},
    )


def parse_xray_json(data: Dict[str, Any], name: str = "") -> List[Profile]:
    profiles: List[Profile] = []
    if isinstance(data.get("outbounds"), list):
        full = data
        for index, outbound in enumerate(data["outbounds"]):
            protocol = str(outbound.get("protocol", ""))
            if protocol in ("direct", "block", "freedom", "blackhole", "dns"):
                continue
            meta = {"source": "xray-json", "full_config": full}
            if protocol == "wireguard":
                # Xray's WireGuard outbound uses a different shape than the
                # classic wg config; keep it as an xray outbound.
                pass
            profiles.append(
                Profile(
                    name=name or f"{protocol.title()} {index + 1}",
                    kind="xray",
                    config=outbound,
                    meta=meta,
                )
            )
    elif data.get("protocol"):
        profiles.append(
            Profile(
                name=name or f"{str(data.get('protocol')).title()} profile",
                kind="xray",
                config=data,
                meta={"source": "xray-json", "full_config": data},
            )
        )
    else:
        raise ImportError_("Unrecognised Xray JSON structure")
    return profiles


def parse_uri(uri: str) -> Profile:
    uri = uri.strip()
    lower = uri.lower()
    if lower.startswith("vmess://"):
        return parse_vmess(uri)
    if lower.startswith("vless://"):
        return parse_vless(uri)
    if lower.startswith("trojan://"):
        return parse_trojan(uri)
    if lower.startswith("ss://"):
        return parse_shadowsocks(uri)
    if lower.startswith("ssr://"):
        return parse_shadowsocksr(uri)
    if lower.startswith("ssh://"):
        return parse_ssh(uri)
    if lower.startswith("dnstt://"):
        return parse_dnstt(uri)
    if re.match(r"^[^:@/\s]+:[^@\s]+@[^@\s]+:\d+$", uri):
        return parse_ssh(uri)
    raise ImportError_(f"Unsupported config: {uri[:60]}")


def parse_text(text: str, name: str = "") -> List[Profile]:
    text = text.strip()
    if not text:
        return []
    if "[Interface]" in text and "[Peer]" in text:
        return [parse_wireguard(text, name)]
    if text.startswith(("{", "[")):
        data = json.loads(text)
        if isinstance(data, list):
            result: List[Profile] = []
            for item in data:
                result.extend(parse_text(json.dumps(item), name))
            return result
        return parse_xray_json(data, name)
    profiles: List[Profile] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "[Interface]" in line:
            profiles.append(parse_wireguard(text, name))
            break
        profiles.append(parse_uri(line))
    return profiles


def parse_file(path: str | Path, name: str = "") -> List[Profile]:
    path = Path(path)
    if path.suffix.lower() == ".nm":
        raise ImportError_(
            "Encrypted NetMod .nm profiles cannot be decoded without the "
            "vendor's private key. Please use a standard URI or Xray JSON config."
        )
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_text(text, name or path.stem)
