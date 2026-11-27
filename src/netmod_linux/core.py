"""Connection controller: ties engines, the TUN helper and desktop proxy together."""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Deque, Dict, Optional

from . import system_proxy
from .engines import dnstt, ssh_tunnel, ssr, tun, wireguard, xray
from .models import Profile
from .settings import Settings
from .utils import (
    default_interface,
    human_bytes,
    interface_stats,
    local_ip,
    measure_ping,
    port_open,
    public_ip,
)


class Controller:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.profiles = settings.load_profiles()
        self.profile: Optional[Profile] = None
        self.handle: Any = None
        self.tun_handle: Any = None
        self.state = "disconnected"
        self.error = ""
        self.mode = str(settings.get("mode", "socks"))
        self.connected_at = 0.0
        self.logs: Deque[str] = deque(maxlen=500)
        self._reader: Optional[threading.Thread] = None
        self._stop_reader = False
        self._net_last: Optional[tuple[int, int, float]] = None
        self._net_totals = [0, 0]
        self._ip = ""
        self._ping: Optional[int] = None

    # ------------------------------------------------------------------ logging
    def log(self, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.logs.append(f"[{stamp}] {message}")

    # ------------------------------------------------------------- connections
    def connect(self, profile: Profile, mode: Optional[str] = None) -> bool:
        self.disconnect()
        self.error = ""
        self.state = "connecting"
        self.mode = mode or str(self.settings.get("mode", "socks"))
        self.profile = profile
        self.log(f"Connecting to {profile.name} ({profile.protocol})")
        self.connected_at = time.time()
        self._net_totals = [0, 0]
        self._net_last = None

        try:
            if profile.kind == "wireguard":
                self.handle = wireguard.start(profile, self.settings, self.log)
            else:
                self.handle = self._start_proxy(profile)
                if self.mode == "tun":
                    self.tun_handle = tun.start(
                        self.settings, self.log, profile.server
                    )
            if self.handle is None:
                raise RuntimeError("Engine returned no process handle")
            self.state = "connected"
            profile.last_used = time.time()
            self.settings.set("last_profile", profile.id)
            self.save_profiles()

            if self.mode == "socks" and self.settings.get("system_proxy", True):
                scope = system_proxy.enable(self.settings)
                self.log(f"System proxy enabled ({scope})")
            if self.mode == "tun":
                self.log(
                    f"Global routing active; DNS {self.settings.get('dns', '1.1.1.1')}"
                )
            elif self.settings.get("tethering", False):
                self.log(
                    f"HTTP proxy tethering on {self.settings.get('tethering_address', '0.0.0.0')}:"
                    f"{self.settings.get('http_port', 1081)}"
                )

            self._start_reader()
            self.refresh_remote_info()
            return True
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI
            self.error = str(exc)
            self.log(f"ERROR: {exc}")
            self._cleanup()
            self.state = "error"
            return False

    def _start_proxy(self, profile: Profile) -> Any:
        port = int(self.settings.get("socks_port", 1080))
        if port_open(port) and profile.kind != "wireguard":
            raise RuntimeError(f"Local port {port} is already in use")
        if profile.kind == "xray":
            return xray.start(profile, self.settings)
        if profile.kind == "ssh":
            session = ssh_tunnel.SSHSession(
                profile.config,
                port,
                self.log,
                str(self.settings.get("tethering_address", "127.0.0.1"))
                if self.settings.get("tethering", False)
                else "127.0.0.1",
            )
            session.start()
            return session
        if profile.kind == "dnstt":
            return dnstt.start(profile, self.settings, port)
        if profile.kind == "ssr":
            return ssr.start(profile, port)
        raise RuntimeError(f"No engine for profile type '{profile.kind}'")

    def disconnect(self) -> None:
        if self.state == "disconnected" and self.handle is None:
            return
        self.log("Disconnecting")
        self._stop_reader = True
        self._cleanup()
        self.state = "disconnected"
        self.profile = None
        self.connected_at = 0.0
        self._ip = ""
        self._ping = None

    def _cleanup(self) -> None:
        if self.tun_handle is not None:
            try:
                self.tun_handle.terminate()
            except Exception as exc:  # noqa: BLE001
                self.log(f"TUN teardown: {exc}")
            self.tun_handle = None
        if self.handle is not None:
            try:
                self.handle.terminate()
            except Exception as exc:  # noqa: BLE001
                self.log(f"Engine teardown: {exc}")
            try:
                self.handle.wait(timeout=5)
            except Exception:
                pass
            self.handle = None
        if system_proxy.is_enabled():
            scope = system_proxy.disable()
            self.log(f"System proxy disabled ({scope})")

    def _start_reader(self) -> None:
        handle = self.handle
        if not hasattr(handle, "stdout") or handle.stdout is None:
            return
        self._stop_reader = False

        def reader() -> None:
            assert handle is not None
            try:
                for line in handle.stdout:  # type: ignore[union-attr]
                    if self._stop_reader:
                        break
                    text = str(line).rstrip()
                    if text:
                        self.log(text)
            except (OSError, ValueError):
                pass

        self._reader = threading.Thread(target=reader, name="netmod-engine-log", daemon=True)
        self._reader.start()

    # ------------------------------------------------------------------ stats
    def refresh_remote_info(self) -> None:
        if self.state != "connected":
            return
        self._ip = public_ip(timeout=4)
        if self.profile:
            self._ping = measure_ping(self.profile.server, self.profile.port)

    def stats(self) -> Dict[str, Any]:
        connected = self.state == "connected"
        uptime = int(time.time() - self.connected_at) if connected else 0
        rx = tx = 0
        if connected:
            iface = (
                str(self.settings.get("tun_name", "netmod0"))
                if self.tun_handle
                else default_interface()
            )
            counters = interface_stats(iface)
            now = time.time()
            if counters:
                if self._net_last:
                    drx = counters[0] - self._net_last[0]
                    dtx = counters[1] - self._net_last[1]
                    if drx >= 0 and dtx >= 0:
                        self._net_totals[0] += drx
                        self._net_totals[1] += dtx
                self._net_last = (counters[0], counters[1], now)
            rx, tx = self._net_totals

        port = int(self.settings.get("socks_port", 1080))
        return {
            "state": self.state,
            "profile": self.profile,
            "mode": self.mode,
            "uptime": uptime,
            "ping": self._ping,
            "local_ip": local_ip(),
            "public_ip": self._ip,
            "rx": human_bytes(rx),
            "tx": human_bytes(tx),
            "socks": f"127.0.0.1:{port}" if connected else "-",
            "http": f"127.0.0.1:{int(self.settings.get('http_port', 1081))}"
            if connected
            else "-",
            "error": self.error,
        }

    # ---------------------------------------------------------------- profiles
    def add_profiles(self, profiles: list[Profile]) -> int:
        def identity(item: Profile) -> tuple:
            return (item.kind, item.server, item.port, str(item.config))

        existing = {identity(p) for p in self.profiles}
        added = 0
        for profile in profiles:
            key = identity(profile)
            if key in existing:
                continue
            existing.add(key)
            self.profiles.append(profile)
            added += 1
        self.save_profiles()
        return added

    def remove_profile(self, profile_id: str) -> None:
        if self.profile and self.profile.id == profile_id:
            self.disconnect()
        self.profiles = [p for p in self.profiles if p.id != profile_id]
        self.save_profiles()

    def save_profiles(self) -> None:
        self.settings.save_profiles(self.profiles)
