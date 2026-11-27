"""Pure-Python SSH dynamic port forwarding (SOCKS5 over an SSH channel).

Uses paramiko so no OpenSSH client or sshpass is required. The SOCKS5 server
is intentionally minimal: CONNECT (IPv4 / domain / IPv6) with no auth, which
is exactly what browsers and tun2socks need.
"""
from __future__ import annotations

import io
import select
import socket
import socketserver
import threading
from pathlib import Path
from typing import Any, Callable, Optional

from ..models import Profile


class _RelayError(Exception):
    pass


class _SocksHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        client: socket.socket = self.request
        session: "SSHSession" = self.server.session  # type: ignore[attr-defined]
        try:
            self._handshake(client)
            channel = self._connect(session, client)
            if channel is None:
                return
            self._relay(client, channel)
        except (OSError, EOFError, _RelayError):
            pass
        finally:
            try:
                client.close()
            except OSError:
                pass

    @staticmethod
    def _recv_exact(sock: socket.socket, count: int) -> bytes:
        data = b""
        while len(data) < count:
            chunk = sock.recv(count - len(data))
            if not chunk:
                raise EOFError()
            data += chunk
        return data

    def _handshake(self, client: socket.socket) -> None:
        header = self._recv_exact(client, 2)
        ver, methods = header[0], header[1]
        if ver != 5:
            raise _RelayError("Not SOCKS5")
        self._recv_exact(client, methods)
        client.sendall(b"\x05\x00")

    def _connect(self, session: "SSHSession", client: socket.socket):
        request = self._recv_exact(client, 4)
        if request[0] != 5 or request[1] != 1:
            client.sendall(b"\x05\x07\x00\x01\x00\x00\x00\x00\x00\x00")
            return None
        atyp = request[3]
        if atyp == 1:
            host = socket.inet_ntoa(self._recv_exact(client, 4))
        elif atyp == 3:
            length = self._recv_exact(client, 1)[0]
            host = self._recv_exact(client, length).decode("ascii", "replace")
        elif atyp == 4:
            host = socket.inet_ntop(socket.AF_INET6, self._recv_exact(client, 16))
        else:
            client.sendall(b"\x05\x08\x00\x01\x00\x00\x00\x00\x00\x00")
            return None
        port = int.from_bytes(self._recv_exact(client, 2), "big")

        try:
            channel = session.transport.open_channel(
                "direct-tcpip", (host, port), ("127.0.0.1", 0), timeout=15
            )
        except Exception:
            client.sendall(b"\x05\x05\x00\x01\x00\x00\x00\x00\x00\x00")
            return None

        reply = bytearray(b"\x05\x00\x00\x01")
        reply += socket.inet_aton("0.0.0.0")
        reply += bytes([0, 0])
        client.sendall(bytes(reply))
        return channel

    @staticmethod
    def _relay(client: socket.socket, channel: Any) -> None:
        while True:
            try:
                readable, _, _ = select.select([client, channel], [], [], 0.5)
            except (OSError, ValueError):
                break
            if client in readable:
                try:
                    data = client.recv(65536)
                except OSError:
                    break
                if not data:
                    break
                try:
                    channel.sendall(data)
                except Exception:
                    break
            if channel in readable:
                try:
                    data = channel.recv(65536)
                except Exception:
                    break
                if not data:
                    break
                try:
                    client.sendall(data)
                except OSError:
                    break


class _ThreadedServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    session: "SSHSession"


class SSHSession:
    """A running SSH transport plus its local SOCKS5 listener."""

    def __init__(
        self,
        config: dict,
        port: int,
        log: Callable[[str], None],
        bind: str = "127.0.0.1",
    ) -> None:
        self.config = config
        self.port = port
        self.log = log
        self.bind = bind
        self.transport: Any = None
        self.server: Optional[_ThreadedServer] = None
        self.thread: Optional[threading.Thread] = None

    def start(self) -> None:
        try:
            import paramiko
        except ImportError as exc:
            raise RuntimeError(
                "paramiko is not bundled in this AppImage; rebuild it."
            ) from exc

        host = str(self.config.get("host", ""))
        ssh_port = int(self.config.get("port", 22))
        username = str(self.config.get("username", ""))
        password = str(self.config.get("password", ""))
        key_data = str(self.config.get("private_key", ""))

        if not host or not username:
            raise RuntimeError("SSH profile needs a host and username")

        self.log(f"Connecting to SSH {username}@{host}:{ssh_port}")
        transport = paramiko.Transport((host, ssh_port))
        try:
            pkey = None
            if key_data:
                key_path = Path(key_data).expanduser()
                if key_path.is_file():
                    pkey = paramiko.PKey.from_path(str(key_path))
                else:
                    for key_cls in (
                        paramiko.Ed25519Key,
                        paramiko.RSAKey,
                        paramiko.ECDSAKey,
                    ):
                        try:
                            pkey = key_cls.from_private_key(io.StringIO(key_data))
                            break
                        except Exception:
                            continue
            transport.connect(
                username=username,
                password=password or None,
                pkey=pkey,
                look_for_keys=not password and not key_data,
                allow_agent=not password and not key_data,
            )
            transport.set_keepalive(20)
        except Exception:
            transport.close()
            raise

        self.transport = transport
        self.server = _ThreadedServer((self.bind, self.port), _SocksHandler)
        self.server.session = self
        self.thread = threading.Thread(
            target=self.server.serve_forever, name="netmod-ssh-socks", daemon=True
        )
        self.thread.start()
        self.log(f"SSH SOCKS5 listening on {self.bind}:{self.port}")

    def poll(self) -> Optional[int]:
        if self.thread and self.thread.is_alive():
            return None
        return 1

    def stop(self) -> None:
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self.transport:
            self.transport.close()
            self.transport = None
