import base64
import json
import unittest

from netmod_linux import parsers
from netmod_linux.engines import xray


class FakeSettings:
    def get(self, key, default=None):
        return {
            "socks_port": 1080,
            "http_port": 1081,
            "dns": "1.1.1.1",
            "dns2": "8.8.8.8",
            "bypass_private": True,
            "loglevel": "warning",
            "tethering": False,
        }.get(key, default)


class ParserTests(unittest.TestCase):
    def test_vmess(self):
        payload = {
            "v": "2",
            "ps": "My VMess",
            "add": "vm.example.com",
            "port": "443",
            "id": "b831381d-6324-4d53-ad4f-8cda48b30811",
            "aid": "0",
            "net": "ws",
            "type": "none",
            "host": "cdn.example.com",
            "path": "/ray",
            "tls": "tls",
            "sni": "cdn.example.com",
        }
        encoded = base64.urlsafe_b64encode(
            json.dumps(payload).encode()
        ).decode().rstrip("=")
        profile = parsers.parse_uri("vmess://" + encoded)
        self.assertEqual(profile.name, "My VMess")
        self.assertEqual(profile.kind, "xray")
        self.assertEqual(profile.server, "vm.example.com")
        self.assertEqual(profile.port, 443)
        self.assertEqual(profile.config["streamSettings"]["security"], "tls")
        self.assertEqual(
            profile.config["streamSettings"]["wsSettings"]["headers"]["Host"],
            "cdn.example.com",
        )

    def test_vless(self):
        uri = (
            "vless://b831381d-6324-4d53-ad4f-8cda48b30811@example.com:443"
            "?encryption=none&security=tls&type=ws&host=example.com&path=%2Fws#VLESS-1"
        )
        profile = parsers.parse_uri(uri)
        self.assertEqual(profile.name, "VLESS-1")
        self.assertEqual(profile.config["protocol"], "vless")
        self.assertEqual(profile.config["settings"]["encryption"], "none")

    def test_trojan(self):
        profile = parsers.parse_uri("trojan://pass@example.com:443?sni=example.com#Trojan")
        self.assertEqual(profile.config["protocol"], "trojan")
        self.assertEqual(
            profile.config["settings"]["servers"][0]["password"], "pass"
        )

    def test_shadowsocks(self):
        userinfo = base64.urlsafe_b64encode(b"aes-256-gcm:password").decode().rstrip("=")
        profile = parsers.parse_uri(f"ss://{userinfo}@1.2.3.4:8388#SS-1")
        self.assertEqual(profile.config["protocol"], "shadowsocks")
        self.assertEqual(profile.server, "1.2.3.4")
        self.assertEqual(profile.config["settings"]["servers"][0]["method"], "aes-256-gcm")

    def test_ssh(self):
        profile = parsers.parse_uri("ssh://alice:secret@1.2.3.4:2222#MySSH")
        self.assertEqual(profile.kind, "ssh")
        self.assertEqual(profile.config["username"], "alice")
        self.assertEqual(profile.config["password"], "secret")
        self.assertEqual(profile.port, 2222)

    def test_dnstt(self):
        profile = parsers.parse_uri("dnstt://deadbeef@t.example.com?udp=8.8.8.8:53#DNS")
        self.assertEqual(profile.kind, "dnstt")
        self.assertEqual(profile.config["pubkey"], "deadbeef")
        self.assertEqual(profile.config["udp"], "8.8.8.8:53")

    def test_wireguard(self):
        conf = """[Interface]
PrivateKey = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=
Address = 10.7.0.2/32
DNS = 1.1.1.1

[Peer]
PublicKey = BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB=
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = vpn.example.com:51820
PersistentKeepalive = 25
"""
        profile = parsers.parse_text(conf, "WG")[0]
        self.assertEqual(profile.kind, "wireguard")
        self.assertEqual(profile.config["addresses"], ["10.7.0.2/32"])
        self.assertEqual(profile.config["dns"], ["1.1.1.1"])

    def test_xray_json(self):
        config = {
            "outbounds": [
                {
                    "protocol": "vless",
                    "settings": {"vnext": [{"address": "x.com", "port": 443}]},
                },
                {"protocol": "freedom", "tag": "direct"},
            ]
        }
        profiles = parsers.parse_text(json.dumps(config))
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0].protocol, "VLESS")

    def test_nm_error(self):
        with self.assertRaises(parsers.ImportError_):
            parsers.parse_file(__file__ + ".nm")

    def test_xray_config_builder(self):
        profile = parsers.parse_uri(
            "trojan://pass@example.com:443?sni=example.com#Trojan"
        )
        config = xray.build_config(profile, FakeSettings())
        self.assertEqual(len(config["inbounds"]), 2)
        self.assertEqual(config["inbounds"][0]["port"], 1080)
        self.assertEqual(config["outbounds"][0]["tag"], "proxy")
        self.assertIn("direct", [o.get("tag") for o in config["outbounds"]])


if __name__ == "__main__":
    unittest.main()
