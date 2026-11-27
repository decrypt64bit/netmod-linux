"""Small helpers shared across the application."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def app_version() -> str:
    return os.environ.get("NETMOD_VERSION", "0.1.0")


def resource_dir() -> Path:
    """Directory holding bundled binaries and data (inside the AppImage too)."""
    override = os.environ.get("NETMOD_RESOURCE_DIR")
    if override:
        return Path(override)
    appdir = os.environ.get("APPDIR")
    if appdir:
        candidate = Path(appdir) / "usr/share/netmod"
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parent.parent / "resources"


def helper_path() -> str:
    """Locate the privileged helper both in the source tree and in an AppImage."""
    appdir = os.environ.get("APPDIR")
    if appdir:
        candidate = Path(appdir) / "usr/libexec/netmod-linux/netmod-helper"
        if candidate.is_file():
            return str(candidate)
    here = Path(__file__).resolve()
    # AppDir: usr/share/netmod/netmod_linux/utils.py -> parents[2]/packaging
    # Source: src/netmod_linux/utils.py            -> parents[2]/packaging
    for parent_index in (2, 3):
        candidate = here.parents[parent_index] / "packaging" / "netmod-helper"
        if candidate.is_file():
            return str(candidate)
    return "/usr/libexec/netmod-linux/netmod-helper"


def bundled_binary(name: str) -> Optional[str]:
    candidate = resource_dir() / "bin" / name
    if candidate.is_file() and os.access(str(candidate), os.X_OK):
        return str(candidate)
    return shutil.which(name)


def run(
    args: List[str], *, timeout: int = 15, input_text: Optional[str] = None
) -> Tuple[int, str]:
    try:
        result = subprocess.run(
            args,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except FileNotFoundError:
        return 127, f"Command not found: {args[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"Timed out: {args[0]}"


def root_command(args: List[str]) -> List[str]:
    """Wrap a command in the available privilege escalation helper."""
    backend = os.environ.get("NETMOD_ROOT_BACKEND", "auto")
    if backend == "sudo":
        return ["sudo", "-n"] + args
    if backend == "pkexec":
        return ["pkexec"] + args
    if backend == "none":
        return args
    if os.geteuid() == 0:
        return args
    if shutil.which("pkexec"):
        return ["pkexec"] + args
    if shutil.which("sudo"):
        return ["sudo", "-n"] + args
    return args


def human_bytes(value: float) -> str:
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(value) < 1024:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} PiB"


def measure_ping(host: str, port: int, timeout: float = 2.0) -> Optional[int]:
    if not host or not port:
        return None
    started = time.monotonic()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return int((time.monotonic() - started) * 1000)
    except OSError:
        return None


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=0.4):
            return True
    except OSError:
        return False


def interface_stats(name: str) -> Optional[Tuple[int, int]]:
    """Return (received, sent) byte counters for a network interface."""
    try:
        with open("/proc/net/dev", "r", encoding="utf-8") as handle:
            for line in handle.readlines()[2:]:
                if ":" not in line:
                    continue
                iface, values = line.split(":", 1)
                if iface.strip() != name:
                    continue
                numbers = values.split()
                return int(numbers[0]), int(numbers[8])
    except (OSError, ValueError, IndexError):
        pass
    return None


def default_interface() -> str:
    try:
        with open("/proc/net/route", "r", encoding="utf-8") as handle:
            for line in handle.readlines()[1:]:
                parts = line.split()
                if len(parts) > 1 and parts[1] == "00000000":
                    return parts[0]
    except OSError:
        pass
    return ""


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("1.1.1.1", 53))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def public_ip(timeout: int = 5) -> str:
    import urllib.request

    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.read(128).decode("utf-8", "replace").strip()
        except Exception:
            continue
    return ""


def parse_port(value: object, default: int) -> int:
    try:
        port = int(str(value).strip())
        return port if 1 <= port <= 65535 else default
    except (TypeError, ValueError):
        return default


def snake_to_title(value: str) -> str:
    return " ".join(part.capitalize() for part in value.replace("_", " ").split())
