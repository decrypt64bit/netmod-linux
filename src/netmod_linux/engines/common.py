"""Shared handle types for engines that are managed by a root helper."""
from __future__ import annotations

import subprocess
from typing import Callable, List, Optional

from ..utils import root_command, run


class HelperProcess:
    """Handle for a long-lived system state (TUN/WireGuard) set up by a helper."""

    def __init__(
        self,
        stop_args: List[str],
        check,
        log: Callable[[str], None],
    ) -> None:
        self.stop_args = stop_args
        self.check = check
        self.log = log
        self.active = True

    def poll(self) -> Optional[int]:
        if not self.active:
            return 0
        try:
            return None if self.check() else 1
        except Exception:
            return 1

    def terminate(self) -> None:
        if not self.active:
            return
        self.active = False
        code, output = run(root_command(self.stop_args), timeout=30)
        if output.strip():
            self.log(output.strip())
        if code != 0:
            self.log(f"Helper teardown returned {code}")

    def wait(self, timeout: int = 5) -> int:
        return 0


def interface_exists(name: str) -> bool:
    from pathlib import Path

    return (Path("/sys/class/net") / name).exists()
