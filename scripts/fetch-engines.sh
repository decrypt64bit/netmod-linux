#!/usr/bin/env bash
# Download/vendor the native engines that NetMod Linux drives.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/build/resources"
mkdir -p "$OUT/bin"

api_latest() {
    curl -fsSL -H "User-Agent: netmod-linux-build" \
        "https://api.github.com/repos/$1/releases/latest" | jq -r .tag_name
}

echo "== Xray-core =="
XRAY_TAG="$(api_latest XTLS/Xray-core)"
echo "Xray $XRAY_TAG"
curl -fsSL -o /tmp/netmod-xray.zip \
    "https://github.com/XTLS/Xray-core/releases/download/${XRAY_TAG}/Xray-linux-64.zip"
rm -rf /tmp/netmod-xray && mkdir -p /tmp/netmod-xray
unzip -qo /tmp/netmod-xray.zip -d /tmp/netmod-xray
install -m 0755 /tmp/netmod-xray/xray "$OUT/bin/xray"
for dat in geoip.dat geosite.dat; do
    [ -f "/tmp/netmod-xray/$dat" ] && install -m 0644 "/tmp/netmod-xray/$dat" "$OUT/$dat" || true
done

echo "== tun2socks =="
T2S_TAG="$(api_latest xjasonlyu/tun2socks)"
echo "tun2socks $T2S_TAG"
curl -fsSL -o /tmp/netmod-tun2socks.zip \
    "https://github.com/xjasonlyu/tun2socks/releases/download/${T2S_TAG}/tun2socks-linux-amd64.zip"
rm -rf /tmp/netmod-tun2socks && mkdir -p /tmp/netmod-tun2socks
unzip -qo /tmp/netmod-tun2socks.zip -d /tmp/netmod-tun2socks
T2S_BIN="$(find /tmp/netmod-tun2socks -type f -name 'tun2socks*' -perm -u+x | head -n1)"
[ -n "$T2S_BIN" ] || { echo "tun2socks binary not found in archive" >&2; exit 1; }
install -m 0755 "$T2S_BIN" "$OUT/bin/tun2socks"

echo "== dnstt =="
go install www.bamsoftware.com/git/dnstt.git/dnstt-client@latest
install -m 0755 "$(go env GOPATH)/bin/dnstt-client" "$OUT/bin/dnstt-client"

echo "== bundled engines =="
ls -lh "$OUT/bin"
