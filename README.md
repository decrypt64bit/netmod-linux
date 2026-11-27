# NetMod Linux

An independent, open-source Linux VPN/proxy client inspired by the feature set of
the Windows app **NetMod Syna**. It is packaged as a single **AppImage**, so it
runs on Ubuntu, Debian, Fedora, Arch, openSUSE and most other distributions
without installation or dependency hell.

> **Disclaimer:** This project is not affiliated with, endorsed by, or connected
> to NetMod / NetSyna / Henry Gustian. It contains none of the original
> application's code. It is a clean-room reimplementation that uses the same
> public protocols and config formats. Do not use it for anything illegal.

## Features

| Protocol / feature | Engine | Status |
| --- | --- | --- |
| VMess, VLESS, Trojan, Shadowsocks | Xray-core (bundled) | Working |
| Xray JSON configs (full config, routing, chains) | Xray-core | Working |
| SSH dynamic forwarding (SOCKS5, password / key auth) | paramiko | Working |
| WireGuard | `wg` + kernel interface | Working (root) |
| DNSTT | `dnstt-client` (bundled) | Working |
| ShadowsocksR | `ssr-local` | Optional / not bundled |
| Global TUN routing | `tun2socks` + root helper | Working (root) |
| Desktop-wide proxy (GNOME / KDE / env) | `gsettings` / `kwriteconfig` | Working |
| LAN tethering (HTTP proxy) | Xray / SSH | Working |
| Latency check, traffic counters, engine log | built in | Working |
| Encrypted `.nm` profiles | - | Not supported (vendor key required) |
| SSH HTTP-payload injection / SlowDNS payload | - | Not implemented |

## Download & run

Latest release: **[netmod-0.1.0-x86_64.AppImage](https://github.com/decrypt64bit/netmod-linux/releases/download/v0.1.0/netmod-0.1.0-x86_64.AppImage)** (~75 MiB).

```bash
wget -O netmod.AppImage \
  https://github.com/decrypt64bit/netmod-linux/releases/download/v0.1.0/netmod-0.1.0-x86_64.AppImage
chmod +x netmod.AppImage
./netmod.AppImage
```

The AppImage is fully self-contained: Python, Qt, Xray, tun2socks and dnstt are
all inside it. Only the host kernel and (for global modes) `iproute2` are needed.

### Root access for TUN / WireGuard

Global routing and WireGuard need `CAP_NET_ADMIN`. The GUI calls the bundled
helper through `pkexec` (preferred) or `sudo -n`. For a smooth experience,
install a PolicyKit rule once:

```bash
sudo tee /etc/polkit-1/rules.d/49-netmod.rules >/dev/null <<'EOF'
polkit.addRule(function(action, subject) {
    if (action.id == "org.freedesktop.policykit.exec" &&
        action.lookup("program") == "/usr/libexec/netmod-linux/netmod-helper" &&
        subject.isInGroup("sudo")) {
        return polkit.Result.YES;
    }
});
EOF
```

Or use `sudo -n` with a suitable NOPASSWD rule, and set **Privilege helper** to
`sudo` in Settings. In Settings you can also choose `none` if you run the
AppImage as root.

## Importing profiles

Use **File → Import profiles** and paste one or more lines, or open a file:

- `vmess://…`, `vless://…`, `trojan://…`
- `ss://…` (SIP002 and legacy base64), `ssr://…`
- `ssh://user:pass@host:22`, `user:pass@host:22`
- `dnstt://pubkey@domain?udp=8.8.8.8:53`
- an Xray JSON config (full config or a single outbound)
- a WireGuard `.conf` file

Encrypted NetMod `.nm` files cannot be decoded without the vendor's private key;
the importer reports this clearly instead of failing silently.

## Modes

- **socks** – starts a local SOCKS5 (`127.0.0.1:1080`) and HTTP (`127.0.0.1:1081`)
  proxy. Optionally applies them desktop-wide. No root needed.
- **tun** – additionally creates a TUN interface and routes all traffic through
  the local SOCKS proxy with tun2socks. Requires root and a route to the proxy
  endpoint is kept on the physical interface to avoid loops.

## Build from source

On any Linux machine:

```bash
sudo apt install python3 python3-pip curl jq unzip patchelf librsvg2-bin git gcc
python3 -m pip install appimage-builder
bash scripts/fetch-engines.sh
bash scripts/prepare-appdir.sh
appimage-builder --recipe appimage-builder.yml --skip-tests
```

The GitHub Actions workflow in `.github/workflows/build.yml` performs the same
steps on Ubuntu 22.04 (glibc 2.35) and attaches the result to each `v*` tag.

## Project layout

```
src/netmod_linux/
  core.py            connection controller
  parsers.py         URI / JSON / WireGuard importers
  settings.py        XDG settings + profile store
  system_proxy.py    GNOME/KDE/environment proxy integration
  engines/           xray, ssh_tunnel, dnstt, ssr, wireguard, tun
  ui/                PyQt5/PyQt6 interface (auto-detected)
packaging/           launcher, desktop file, privileged helper
scripts/             engine download + AppDir assembly
```

## Known limitations

- NetMod's proprietary config encryption, HTTP payload injection, TAP driver
  manager and Windows firewall integration are Windows-specific and are not
  reproduced.
- TUN mode uses a split-default-route approach. Complex multi-WAN setups may
  need manual route tuning.
- The host kernel must support TUN and (for WireGuard) the `wireguard` module.

## License

MIT for the Python/UI code. Bundled third-party components keep their own
licenses: Xray-core (MPL 2.0), tun2socks (MIT), dnstt (CC0), paramiko (LGPL),
PyQt5 (GPLv3), Qt (LGPLv3/GPLv3). See `LICENSE` for details.
