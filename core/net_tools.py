"""Ağ ölçüm araçları.

Geliştiricinin "oyun ağ testi" aracından (ag_diag.py) uyarlandı; yalnız TuranX Code'un
işine yarayan parçalar alındı: TCP gecikme/kararlılık, DNS sorgusu ve DNS yönlendirme
denetimi, varsayılan ağ arayüzü, Wi-Fi ve VPN tespiti. Hepsi standart kütüphaneyle
çalışır. Windows'ta komutlar konsol penceresi açmadan çalıştırılır.
"""
from __future__ import annotations

import os
import random
import re
import socket
import struct
import subprocess
import sys
import time

from .platform_info import no_window_flags

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"

VPN_IFACE_PREFIX = ("tun", "tap", "wg", "wintun", "utun", "ppp", "tailscale", "zt")
VPN_IFACE_CONTAINS = ("sing-box", "singbox", "warp", "openvpn", "wireguard", "hiddify", "nekoray", "clash", "wintun", "proton", "nord", "mullvad")
# Yönlendirilemeyen belge adresleri (RFC 5737). Buradan DNS yanıtı gelirse ağ araya giriyordur.
TEST_NET_DNS = ("192.0.2.53", "192.0.2.54")


def _run(cmd: list[str], timeout: float = 10.0) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace",
                           creationflags=no_window_flags() if IS_WIN else 0)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, ""
    except (subprocess.SubprocessError, OSError):
        return 1, ""


def _powershell(script: str, timeout: float = 15.0) -> str:
    rc, out = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout)
    return out.strip() if rc == 0 else ""


# ---------- Gecikme ve kararlılık ----------

def tcp_samples(host: str, port: int = 443, count: int = 10, timeout: float = 3.0, gap: float = 0.15) -> list[float | None]:
    """Her deneme için TCP bağlantı kurma süresi (ms); başarısız denemede None."""
    samples: list[float | None] = []
    for index in range(count):
        started = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                samples.append((time.perf_counter() - started) * 1000.0)
        except OSError:
            samples.append(None)
        if index + 1 < count:
            time.sleep(gap)
    return samples


def stability_stats(samples: list[float | None]) -> dict:
    """min/ortalama/p95/maks, dalgalanma (ardışık farkların ortalaması) ve kayıp yüzdesi."""
    times = [t for t in samples if t is not None]
    count = len(samples)
    if not times:
        return {"count": count, "loss": 100.0 if count else None}
    ordered = sorted(times)
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    jitter = sum(abs(b - a) for a, b in zip(times, times[1:])) / max(1, len(times) - 1)
    low = min(times)
    return {
        "count": count,
        "min": round(low, 1),
        "avg": round(sum(times) / len(times), 1),
        "p95": round(p95, 1),
        "max": round(max(times), 1),
        "jitter": round(jitter, 1),
        "loss": round(100.0 * (count - len(times)) / count, 1),
        "spikes": sum(1 for t in times if t > low + 30),
    }


# ---------- DNS ----------

def dns_query(server: str, name: str, timeout: float = 2.0) -> dict:
    """Tek bir UDP DNS A sorgusu. Yanıt gelip gelmediğini ve süresini döndürür."""
    tid = random.randint(0, 0xFFFF)
    header = struct.pack("!HHHHHH", tid, 0x0100, 1, 0, 0, 0)
    qname = b"".join(bytes([len(p)]) + p.encode("ascii") for p in name.rstrip(".").split(".")) + b"\x00"
    query = header + qname + struct.pack("!HH", 1, 1)
    family = socket.AF_INET6 if ":" in server else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.connect((server, 53))
            started = time.perf_counter()
            sock.send(query)
            data = sock.recv(512)
            elapsed = (time.perf_counter() - started) * 1000.0
    except OSError as exc:
        return {"ok": False, "reply": False, "error": str(exc)}
    return parse_dns_reply(data, tid, elapsed)


def parse_dns_reply(data: bytes, tid: int, elapsed: float) -> dict:
    if len(data) < 12:
        return {"ok": False, "reply": False, "error": "geçersiz yanıt"}
    reply_id, flags, _, answers, _, _ = struct.unpack_from("!HHHHHH", data)
    if reply_id != tid or not flags & 0x8000:
        return {"ok": False, "reply": False, "error": "geçersiz yanıt"}
    rcode = flags & 0x000F
    if rcode or flags & 0x0200 or not answers:
        return {"ok": False, "reply": True, "error": f"RCODE={rcode}"}
    return {"ok": True, "reply": True, "ms": round(elapsed, 1), "answers": answers}


def dns_hijacked() -> bool:
    """Yönlendirilemeyen adreslere giden DNS sorgusuna yanıt gelirse ağ DNS'e araya giriyordur."""
    return any(dns_query(server, "example.com", timeout=1.5).get("reply") for server in TEST_NET_DNS)


# ---------- Arayüz, Wi-Fi ve VPN ----------

def iface_is_vpn(name: str | None) -> bool:
    n = (name or "").lower()
    return bool(n) and (n.startswith(VPN_IFACE_PREFIX) or any(h in n for h in VPN_IFACE_CONTAINS))


def default_iface() -> str | None:
    """İnternete giden varsayılan yolun ağ arayüzü."""
    if sys.platform.startswith("linux"):
        try:
            best = None
            with open("/proc/net/route", encoding="ascii") as fh:
                next(fh)
                for line in fh:
                    f = line.split()
                    if f[1] == "00000000" and int(f[3], 16) & 2:
                        metric = int(f[6])
                        if best is None or metric < best[0]:
                            best = (metric, f[0])
            return best[1] if best else None
        except (OSError, StopIteration, ValueError, IndexError):
            return None
    if IS_MAC:
        rc, out = _run(["route", "-n", "get", "default"])
        match = re.search(r"interface:\s*(\S+)", out)
        return match.group(1) if rc == 0 and match else None
    if IS_WIN:
        return _powershell("(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Sort-Object RouteMetric | "
                           "Select-Object -First 1).InterfaceAlias") or None
    return None


def iface_is_wifi(iface: str | None) -> bool | None:
    if not iface:
        return None
    if sys.platform.startswith("linux"):
        return os.path.isdir(f"/sys/class/net/{iface}/wireless") or os.path.isdir(f"/sys/class/net/{iface}/phy80211")
    if IS_MAC:
        rc, out = _run(["networksetup", "-listallhardwareports"])
        for block in out.split("\n\n"):
            if f"Device: {iface}" in block:
                return "wi-fi" in block.lower() or "airport" in block.lower()
        return None
    if IS_WIN:
        alias = iface.replace("'", "''")
        low = _powershell(f"(Get-NetAdapter -Name '{alias}' | Select-Object PhysicalMediaType, InterfaceDescription | Out-String)").lower()
        if not low:
            return None
        return any(word in low for word in ("802.11", "wi-fi", "wireless", "kablosuz"))
    return None


# ---------- Araya giren güvenlik cihazı / yazılımı ----------

# Sertifikada ya da engel sayfasında geçen adlar -> kullanıcıya gösterilecek ad.
MIDDLEBOX_SIGNATURES = {
    "fortinet": "Fortinet FortiGate", "fortigate": "Fortinet FortiGate", "fortiguard": "Fortinet FortiGate",
    "sophos": "Sophos", "zscaler": "Zscaler", "palo alto": "Palo Alto Networks", "paloalto": "Palo Alto Networks",
    "check point": "Check Point", "checkpoint": "Check Point", "cisco umbrella": "Cisco Umbrella",
    "opendns": "Cisco Umbrella", "netsweeper": "Netsweeper", "barracuda": "Barracuda", "kerio": "Kerio Control",
    "watchguard": "WatchGuard", "cyberoam": "Sophos (Cyberoam)", "untangle": "Untangle", "pfsense": "pfSense",
    "squid": "Squid vekil sunucusu", "bluecoat": "Symantec Blue Coat", "forcepoint": "Forcepoint",
    "kaspersky": "Kaspersky (antivirüs)", "eset": "ESET (antivirüs)", "avast": "Avast (antivirüs)",
    "avg technologies": "AVG (antivirüs)", "bitdefender": "Bitdefender (antivirüs)", "trend micro": "Trend Micro",
    "mcafee": "McAfee", "norton": "Norton (antivirüs)",
}


def find_middlebox(blob: bytes | str) -> str | None:
    text = (blob.decode("latin-1", "ignore") if isinstance(blob, bytes) else blob).lower()
    for needle, name in MIDDLEBOX_SIGNATURES.items():
        if needle in text:
            return name
    return None


def unverified_cert(host: str, port: int = 443, timeout: float = 5.0) -> bytes:
    """Doğrulanamayan sertifikanın ham hâli (yalnız kimin imzaladığını okumak için; veri gönderilmez)."""
    import ssl
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw, ctx.wrap_socket(raw, server_hostname=host) as tls:
            return tls.getpeercert(binary_form=True) or b""
    except OSError:
        return b""


def plain_http_probe(host: str = "example.com", timeout: float = 5.0) -> tuple[int | None, str]:
    """Şifresiz HTTP isteği: ağ bir engel sayfası döndürüyor mu? (Başlıklar ve gövdenin başı.)"""
    import http.client
    try:
        conn = http.client.HTTPConnection(host, 80, timeout=timeout)
        conn.request("GET", "/", headers={"User-Agent": "TuranX-Code"})
        res = conn.getresponse()
        head = "\n".join(f"{k}: {v}" for k, v in res.getheaders())
        body = res.read(8192).decode("utf-8", "replace")
        conn.close()
        return res.status, head + "\n" + body
    except (OSError, http.client.HTTPException):
        return None, ""


# ---------- Wi-Fi ayrıntıları: ağ adı, güvenlik, Wi-Fi kuşağı, bant, sinyal ----------

GENERATIONS = {"be": "Wi-Fi 7", "ax": "Wi-Fi 6", "ac": "Wi-Fi 5", "n": "Wi-Fi 4", "a": "Wi-Fi 2", "g": "Wi-Fi 3", "b": "Wi-Fi 1"}


def generation(standard: str | None) -> str | None:
    """'ac' -> 'Wi-Fi 5 (802.11ac)'."""
    if not standard:
        return None
    name = GENERATIONS.get(standard.lower())
    return f"{name} (802.11{standard.lower()})" if name else f"802.11{standard.lower()}"


def band(freq_mhz: float | None) -> str | None:
    if not freq_mhz:
        return None
    if freq_mhz < 3000:
        return "2,4 GHz"
    return "6 GHz" if freq_mhz >= 5925 else "5 GHz"


def iw_standard(link: str) -> str | None:
    """`iw dev X link` çıktısındaki hız satırından kuşak: EHT=be, HE=ax, VHT=ac, MCS=n."""
    for marker, std in (("EHT-", "be"), ("HE-", "ax"), ("VHT-", "ac"), ("MCS", "n")):
        if re.search(rf"bitrate:.*\b{marker}", link):
            return std
    return None


def _split_nmcli(line: str) -> list[str]:
    return [part.replace("\\:", ":") for part in re.split(r"(?<!\\):", line)]


def parse_nmcli(output: str) -> dict:
    """`nmcli -t -f IN-USE,SSID,SECURITY,FREQ,CHAN,SIGNAL dev wifi list` çıktısında bağlı ağ."""
    for line in output.splitlines():
        parts = _split_nmcli(line)
        if len(parts) >= 6 and parts[0].strip() == "*":
            freq = re.match(r"\d+", parts[3])
            return {"ssid": parts[1], "security": parts[2].strip() or "Açık",
                    "freq": int(freq.group()) if freq else None, "channel": parts[4] or None,
                    "signal_pct": int(parts[5]) if parts[5].isdigit() else None}
    return {}


def parse_netsh(output: str) -> dict:
    """`netsh wlan show interfaces` (Türkçe ya da İngilizce Windows)."""
    info: dict = {}
    for line in output.splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if not value:
            continue
        if key == "ssid":
            info["ssid"] = value
        elif "802.11" in value and "standard" not in info:
            match = re.search(r"802\.11(be|ax|ac|n|a|g|b)\b", value)
            if match:
                info["standard"] = match.group(1)
        elif re.search(r"\b(WPA3|WPA2|WPA|WEP)\b", value, re.I) and "security" not in info and "cipher" not in key and "şifre" not in key:
            info["security"] = value.replace("-Personal", " Kişisel").replace("-Enterprise", " Kurumsal")
        elif re.fullmatch(r"(open|açık)", value, re.I) and "security" not in info:
            info["security"] = "Açık"
        elif re.fullmatch(r"\d{1,3}\s*%", value):
            info["signal_pct"] = int(value.rstrip("% "))
        elif key in ("channel", "kanal") and value.isdigit():
            info["channel"] = value
        elif re.fullmatch(r"[256](,|\.)?\d?\s*GHz", value):
            info["band"] = value.replace(".", ",")
    return info


def parse_airport(output: str) -> dict:
    """macOS `system_profiler SPAirPortDataType` içindeki 'Current Network Information' bölümü."""
    info: dict = {}
    _, found, rest = output.partition("Current Network Information:")
    if not found:
        return info
    lines = [line for line in rest.splitlines() if line.strip()]
    if lines and lines[0].strip().endswith(":"):
        info["ssid"] = lines[0].strip()[:-1]
    for line in lines[1:14]:
        key, _, value = line.strip().partition(":")
        value = value.strip()
        if key == "PHY Mode":
            match = re.search(r"802\.11(be|ax|ac|n|a|g|b)", value)
            info["standard"] = match.group(1) if match else None
        elif key == "Channel":
            match = re.match(r"(\d+)\s*\(([\d.]+)\s*GHz", value)
            if match:
                info["channel"] = match.group(1)
                info["band"] = match.group(2).replace(".", ",") + " GHz"
        elif key == "Security":
            info["security"] = value.replace(" Personal", " Kişisel").replace(" Enterprise", " Kurumsal").replace("None", "Açık")
        elif key.startswith("Signal"):
            match = re.match(r"(-\d+)\s*dBm", value)
            if match:
                info["signal_dbm"] = int(match.group(1))
        elif line.startswith(" " * 8) and line.strip().endswith(":") and info.get("security"):
            break
    return info


def wifi_details(iface: str) -> dict:
    """Bağlı Wi-Fi ağının adı, güvenliği, kuşağı, bandı ve sinyali (okunamayan alan boş kalır)."""
    info: dict = {}
    if sys.platform.startswith("linux"):
        _, out = _run(["nmcli", "-t", "-f", "IN-USE,SSID,SECURITY,FREQ,CHAN,SIGNAL", "dev", "wifi", "list", "ifname", iface, "--rescan", "no"])
        info = parse_nmcli(out)
        rc, link = _run(["iw", "dev", iface, "link"])
        if rc == 0:
            info["standard"] = iw_standard(link)
            sig = re.search(r"signal:\s*(-\d+)\s*dBm", link)
            if sig:
                info["signal_dbm"] = int(sig.group(1))
            if not info.get("ssid"):
                ssid = re.search(r"SSID:\s*(.+)", link)
                info["ssid"] = ssid.group(1).strip() if ssid else None
            if not info.get("freq"):
                freq = re.search(r"freq:\s*([\d.]+)", link)
                info["freq"] = float(freq.group(1)) if freq else None
        info["band"] = band(info.get("freq"))
    elif IS_WIN:
        _, out = _run(["netsh", "wlan", "show", "interfaces"])
        info = parse_netsh(out)
    elif IS_MAC:
        _, out = _run(["system_profiler", "SPAirPortDataType"], timeout=12)
        info = parse_airport(out)
    return info


def signal_words(info: dict) -> tuple[str | None, bool]:
    """('güçlü (-44 dBm)', zayıf_mı)"""
    dbm, pct = info.get("signal_dbm"), info.get("signal_pct")
    if dbm is not None:
        word = "güçlü" if dbm >= -60 else "orta" if dbm >= -70 else "zayıf"
        return f"{word} ({dbm} dBm)", dbm < -70
    if pct is not None:
        word = "güçlü" if pct >= 70 else "orta" if pct >= 45 else "zayıf"
        return f"{word} (%{pct})", pct < 45
    return None, False
