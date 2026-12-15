"""Oyun ağ testinden uyarlanan ölçüm araçları."""
import struct

from core import net_tools as nt


def test_stability_stats():
    s = nt.stability_stats([100.0, 110.0, None, 300.0])
    assert s["loss"] == 25.0 and s["min"] == 100.0 and s["max"] == 300.0
    assert s["jitter"] == round((10 + 190) / 2, 1) and s["spikes"] == 1
    assert nt.stability_stats([None, None])["loss"] == 100.0


def test_parse_dns_reply():
    ok = struct.pack("!HHHHHH", 7, 0x8180, 1, 1, 0, 0)
    assert nt.parse_dns_reply(ok, 7, 12.34)["ok"] is True
    assert nt.parse_dns_reply(ok, 8, 1)["reply"] is False          # başka sorgunun yanıtı
    nx = struct.pack("!HHHHHH", 7, 0x8183, 1, 0, 0, 0)
    r = nt.parse_dns_reply(nx, 7, 1)
    assert r["reply"] is True and r["ok"] is False
    assert nt.parse_dns_reply(b"kisa", 7, 1)["ok"] is False


def test_vpn_interface_names():
    for name in ("wg0", "tun0", "utun3", "tailscale0", "ProtonVPN"):
        assert nt.iface_is_vpn(name)
    for name in ("wlp4s0", "eth0", "Wi-Fi", "Ethernet", None):
        assert not nt.iface_is_vpn(name)


def test_middlebox_signatures():
    assert nt.find_middlebox(b"...CN=FortiGate CA...") == "Fortinet FortiGate"
    assert nt.find_middlebox("<title>Web Page Blocked</title> FortiGuard") == "Fortinet FortiGate"
    assert nt.find_middlebox("Server: sophos UTM") == "Sophos"
    assert nt.find_middlebox("<h1>Example Domain</h1>") is None


def test_nmcli_connected_row():
    out = " :Komsu:WPA2:2437 MHz:6:40\n*:Ev\\:Ag:WPA3:5180 MHz:36:52\n"
    info = nt.parse_nmcli(out)
    assert info == {"ssid": "Ev:Ag", "security": "WPA3", "freq": 5180, "channel": "36", "signal_pct": 52}
    assert nt.parse_nmcli(" :Komsu::2437 MHz:6:40") == {}


def test_iw_generation_and_band():
    assert nt.iw_standard("rx bitrate: 433.3 MBit/s VHT-MCS 9 80MHz short GI") == "ac"
    assert nt.iw_standard("rx bitrate: 1200.9 MBit/s 80MHz HE-MCS 11 HE-NSS 2") == "ax"
    assert nt.iw_standard("rx bitrate: 72.2 MBit/s MCS 7 short GI") == "n"
    assert nt.generation("ax") == "Wi-Fi 6 (802.11ax)"
    assert nt.band(2437) == "2,4 GHz" and nt.band(5180) == "5 GHz" and nt.band(5955) == "6 GHz"


def test_netsh_turkish_windows():
    out = """
    Ad                     : Wi-Fi
    Durum                  : bağlı
    SSID                   : Ev Ağı
    AP BSSID               : aa:bb:cc:dd:ee:ff
    Radyo türü             : 802.11ax
    Kimlik doğrulama       : WPA3-Personal
    Şifre                  : CCMP
    Bant                   : 5 GHz
    Kanal                  : 36
    Sinyal                 : 88%
"""
    info = nt.parse_netsh(out)
    assert info["ssid"] == "Ev Ağı" and info["standard"] == "ax" and info["security"] == "WPA3 Kişisel"
    assert info["channel"] == "36" and info["signal_pct"] == 88 and info["band"] == "5 GHz"


def test_macos_airport():
    out = """Wi-Fi:
      Interfaces:
        en0:
          Current Network Information:
            Ev Agi:
              PHY Mode: 802.11ax
              Channel: 149 (5GHz, 80MHz)
              Country Code: TR
              Security: WPA2 Personal
              Signal / Noise: -55 dBm / -92 dBm
          Other Local Wi-Fi Networks:
"""
    info = nt.parse_airport(out)
    assert info == {"ssid": "Ev Agi", "standard": "ax", "channel": "149", "band": "5 GHz",
                    "security": "WPA2 Kişisel", "signal_dbm": -55}


def test_signal_words():
    assert nt.signal_words({"signal_dbm": -44}) == ("güçlü (-44 dBm)", False)
    assert nt.signal_words({"signal_pct": 30}) == ("zayıf (%30)", True)
