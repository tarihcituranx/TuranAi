"""Sorun giderme için ağ testi: internet, ağ oturumu, sağlayıcı, vekil sunucu ve
TuranX Code'un kullandığı hizmetlere erişim.

Yalnız kullanıcı "Ağı test et" düğmesine bastığında çalışır. Sağlayıcı bilgisi için
ipinfo.io'ya istek gider (IP adresi bu hizmete görünür); bu, gizlilik metninde yazılıdır.
Hiçbir istekte API anahtarı gönderilmez.
"""
from __future__ import annotations

import http.client
import json
import socket
import ssl
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import net_tools, updates

TIMEOUT = 6.0

# (ad, sunucu, yol, açıklama). Yanıt kodu önemli değil: sunucunun cevap vermesi yeter.
SERVICES = [
    ("EVREN API", "evren-llmapi.ssyz.org.tr", "/v1/models", "Modeller ve kota buradan gelir."),
    ("EVREN sitesi", "evren.ssyz.org.tr", "/", "Giriş ve anahtar sayfası."),
    ("Claude Code indirme", "downloads.claude.ai", "/", "Kurulum ve Claude Code güncellemeleri."),
    ("GitHub", "api.github.com", f"/repos/{updates.REPOSITORY}/releases/latest", "TuranX Code güncellemeleri."),
]


def _item(name: str, status: str, text: str, detail: str = "") -> dict:
    return {"name": name, "status": status, "text": text, "detail": detail}


def captive_portal() -> dict:
    """Ağ oturum açma sayfası (otel, yurt, kafe Wi-Fi'si) var mı?"""
    try:
        conn = http.client.HTTPConnection("connectivitycheck.gstatic.com", 80, timeout=TIMEOUT)
        conn.request("GET", "/generate_204", headers={"User-Agent": "TuranX-Code"})
        res = conn.getresponse()
        status, location = res.status, res.getheader("Location") or ""
        conn.close()
    except OSError:
        return _item("İnternet", "fail", "İnternete çıkılamıyor.",
                     "Kablo ya da Wi-Fi bağlantısını, modemi kontrol edin.")
    if status == 204:
        return _item("İnternet", "ok", "İnternet bağlantısı var.")
    if 300 <= status < 400:
        return _item("İnternet", "warn", "Bu ağ oturum açmanızı istiyor.",
                     "Tarayıcıda herhangi bir siteyi açın; çıkan giriş sayfasında oturum açın."
                     + (f" Yönlendirilen adres: {location[:80]}" if location else ""))
    return _item("İnternet", "warn", "Ağ, internet isteğine beklenmeyen yanıt verdi.",
                 f"HTTP {status}. Ağda bir giriş sayfası ya da süzgeç olabilir.")


def _mask_ip(ip: str) -> str:
    if ":" in ip:
        parts = ip.split(":")
        return ":".join(parts[:2]) + ":…"
    parts = ip.split(".")
    return ".".join(parts[:2] + ["x", "x"]) if len(parts) == 4 else ip


# Türkiye'deki yaygın ağlar: ipinfo.io'nun ham şirket adı yerine bilinen ad ve bağlantı türü.
KNOWN_NETWORKS = {
    "AS9121": ("Türk Telekom", "ev ya da iş interneti"),
    "AS20978": ("Türk Telekom", "mobil hat"),
    "AS34984": ("Turkcell Superonline", "ev ya da iş interneti"),
    "AS16135": ("Turkcell", "mobil hat"),
    "AS15897": ("Vodafone", "mobil hat"),
    "AS8386": ("Vodafone Net", "ev ya da iş interneti"),
    "AS12735": ("TurkNet", "ev ya da iş interneti"),
    "AS47524": ("Türksat Kablonet", "ev ya da iş interneti"),
    "AS8517": ("ULAKBİM (üniversite ya da KYK yurt ağı)", "kurum ağı"),
}

COUNTRIES = {"TR": "Türkiye", "DE": "Almanya", "NL": "Hollanda", "GB": "Birleşik Krallık", "US": "ABD", "AZ": "Azerbaycan"}


def _tidy_company(name: str) -> str:
    name = name.strip().rstrip(".")
    for raw, nice in ((" A.S", " A.Ş."), (" A.s", " A.Ş."), ("Iletisim", "İletişim")):
        name = name.replace(raw, nice)
    return name


def provider() -> dict:
    """İnternet sağlayıcı ve dış IP (ipinfo.io)."""
    try:
        req = urllib.request.Request("https://ipinfo.io/json", headers={"User-Agent": "TuranX-Code", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = json.loads(r.read(64 * 1024))
    except (OSError, ValueError):
        return _item("İnternet sağlayıcı", "warn", "Sağlayıcı bilgisi alınamadı.")
    org = str(data.get("org") or "").strip()
    asn, _, name = org.partition(" ")
    if not asn.upper().startswith("AS"):
        asn, name = "", org
    ip = str(data.get("ip") or "")
    # Şehir yazılmaz: IP konumu (özellikle mobil hatta) sık yanlış çıkar ve gereksiz kişisel bilgidir.
    country = str(data.get("country") or "")
    place = COUNTRIES.get(country, country)
    known = KNOWN_NETWORKS.get(asn.upper())
    title = f"{known[0]}, {known[1]}" if known else (_tidy_company(name) or "Bilinmiyor")
    notes = []
    if asn.upper() == "AS8517":
        notes.append("Bu ağlarda bazı adresler engelli olabilir; aşağıdaki erişim sonuçlarına bakın.")
    if country and country != "TR":
        notes.append("Türkiye dışından bağlanıyorsunuz (VPN olabilir). EVREN bağlantınızı farklı değerlendirebilir.")
    detail = " · ".join(x for x in (f"IP {_mask_ip(ip)}" if ip else "", asn, place) if x)
    if notes:
        detail += ". " + " ".join(notes)
    return _item("İnternet sağlayıcı", "warn" if notes else "ok", title, detail)


def _connects(family: int, address: str) -> bool:
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(3)
            sock.connect((address, 443))
        return True
    except OSError:
        return False


def ip_versions() -> dict:
    """Ağ IPv4 ve IPv6 ile internete çıkabiliyor mu? (Cloudflare DNS adresleri)"""
    v4 = _connects(socket.AF_INET, "1.1.1.1")
    v6 = socket.has_ipv6 and _connects(socket.AF_INET6, "2606:4700:4700::1111")
    try:
        evren_v6 = any(info[0] == socket.AF_INET6 for info in socket.getaddrinfo(SERVICES[0][1], 443, type=socket.SOCK_STREAM))
    except OSError:
        evren_v6 = False
    if v4 and v6:
        text = "IPv4 ve IPv6 destekleniyor."
    elif v4:
        text = "Yalnız IPv4 kullanılıyor."
    elif v6:
        text = "Yalnız IPv6 kullanılıyor."
    else:
        return _item("IP sürümü", "fail", "IPv4 ile de IPv6 ile de dışarı çıkılamadı.")
    detail = "EVREN API IPv6 adresi de veriyor." if evren_v6 else "EVREN API yalnız IPv4 ile çalışıyor; IPv4 yeterli."
    if v6 and not v4:
        return _item("IP sürümü", "warn" if not evren_v6 else "ok", text,
                     detail if evren_v6 else "EVREN API yalnız IPv4 adresi veriyor; bu ağdan erişim sorunlu olabilir.")
    return _item("IP sürümü", "ok", text, detail)


def connection_type() -> dict:
    iface = net_tools.default_iface()
    if not iface:
        return _item("Bağlantı türü", "warn", "Bağlantı türü anlaşılamadı.")
    if net_tools.iface_is_vpn(iface):
        return _item("Bağlantı türü", "warn", f"İnternet bir VPN üzerinden gidiyor ({iface}).",
                     "Sonuçlar VPN sunucusunun ağını gösterir. EVREN’e bağlanamıyorsanız VPN’i kapatıp yeniden deneyin.")
    wifi = net_tools.iface_is_wifi(iface)
    if wifi:
        return _item("Bağlantı türü", "warn", f"Wi-Fi ({iface})",
                     "Ölçümlerin sağlıklı olması için mümkünse Ethernet kablosuyla bağlanıp testi tekrarlayın. "
                     "Kablosuz bağlantıda gecikme ve kayıp, ağın değil havanın sorunu olabilir.")
    if wifi is False:
        return _item("Bağlantı türü", "ok", f"Kablolu bağlantı ({iface})", "Ölçümler için en sağlıklı bağlantı türü.")
    return _item("Bağlantı türü", "ok", f"Ağ arayüzü: {iface}")


def evren_stability() -> dict:
    """EVREN API'ye 10 kez bağlanıp gecikme, dalgalanma ve kaybı ölçer."""
    stats = net_tools.stability_stats(net_tools.tcp_samples(SERVICES[0][1], count=10))
    if stats.get("avg") is None:
        return _item("EVREN bağlantı kararlılığı", "fail", "EVREN’e hiç bağlanılamadı.")
    detail = (f"Ortalama {stats['avg']:.0f} ms, en yüksek {stats['max']:.0f} ms, "
              f"dalgalanma {stats['jitter']:.0f} ms, kayıp %{stats['loss']:.0f}.")
    if stats["loss"] > 0:
        return _item("EVREN bağlantı kararlılığı", "warn", "Bazı bağlantılar kayboldu.",
                     detail + " Yanıtlar yarıda kesilebilir; mümkünse kablolu bağlanın.")
    if stats["jitter"] > 60 or stats["avg"] > 400:
        return _item("EVREN bağlantı kararlılığı", "warn", "Bağlantı yavaş ya da dalgalı.", detail)
    return _item("EVREN bağlantı kararlılığı", "ok", "Bağlantı kararlı.", detail)


def dns_check() -> dict:
    outside = net_tools.dns_query("1.1.1.1", "example.com")
    if not outside.get("ok"):
        return _item("DNS", "ok", "Dışarıdaki DNS sunucularına doğrudan çıkış kapalı.",
                     "Kurum ve okul ağlarında olağandır; sistem DNS’i çalıştığı sürece sorun değil.")
    if net_tools.dns_hijacked():
        return _item("DNS", "warn", "Ağınız DNS sorgularına araya giriyor.",
                     "Var olmayan bir sunucuya giden sorguya yanıt geldi. Ağ, adres sorgularını yönlendiriyor ya da süzüyor; "
                     "bazı siteler engelli ya da farklı yere yönlendirilmiş olabilir.")
    return _item("DNS", "ok", "DNS sorguları değiştirilmeden gidiyor.", f"1.1.1.1 yanıt süresi {outside['ms']:.0f} ms.")


def middlebox() -> dict:
    """Ağda FortiGate, Sophos gibi bir güvenlik cihazı ya da HTTPS denetleyen antivirüs var mı?"""
    status, page = net_tools.plain_http_probe()
    who = net_tools.find_middlebox(page) if page else None
    if who:
        return _item("Güvenlik cihazı", "warn", f"Ağda {who} var.",
                     "İnternet trafiği bir güvenlik duvarından geçiyor; bazı adresler engellenebilir. "
                     "EVREN’e erişilemiyorsa ağ yöneticisinden evren.ssyz.org.tr ve evren-llmapi.ssyz.org.tr adreslerinin açılmasını isteyin.")
    if status is not None and status >= 400:
        return _item("Güvenlik cihazı", "warn", f"Ağ, sıradan bir siteye HTTP {status} döndürdü.",
                     "Bir süzgeç ya da engel sayfası olabilir.")
    return _item("Güvenlik cihazı", "ok", "Araya giren bir güvenlik cihazı görülmedi.",
                 "HTTPS denetimi yapan bir cihaz ya da antivirüs olsaydı, aşağıdaki erişim satırlarında adıyla görünürdü.")


def proxy() -> dict:
    found = {k: v for k, v in urllib.request.getproxies().items() if k in ("http", "https", "all")}
    if not found:
        return _item("Vekil sunucu", "ok", "Vekil sunucu (proxy) yok.")
    return _item("Vekil sunucu", "warn", "Bağlantılar bir vekil sunucudan geçiyor.",
                 "Kurum ağlarında olağandır. Bağlantı sorunu varsa ağ yöneticisine EVREN adreslerini sorun.")


def service(name: str, host: str, path: str, purpose: str) -> dict:
    started = time.perf_counter()
    try:
        socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return _item(name, "fail", "Adres bulunamadı (DNS).",
                     f"{host} çözülemedi. DNS ayarınız ya da ağınız bu adresi engelliyor olabilir. {purpose}")
    try:
        conn = http.client.HTTPSConnection(host, 443, timeout=TIMEOUT, context=ssl.create_default_context())
        conn.request("GET", path, headers={"User-Agent": "TuranX-Code"})
        res = conn.getresponse()
        res.read(1024)
        conn.close()
    except ssl.SSLCertVerificationError:
        who = net_tools.find_middlebox(net_tools.unverified_cert(host))
        return _item(name, "fail", "Güvenli bağlantıya araya giriliyor.",
                     (f"Sertifikayı {who} imzalamış. " if who else "Sertifika doğrulanamadı. ")
                     + "Kurum ağı, güvenlik duvarı ya da antivirüs bağlantıyı denetliyor. "
                     "Anahtarınızı bu ağda kullanmayın. " + purpose)
    except (socket.timeout, TimeoutError):
        return _item(name, "fail", "Sunucu zamanında yanıt vermedi.", f"{host}: ağ engelliyor ya da sunucu yoğun. {purpose}")
    except ConnectionRefusedError:
        return _item(name, "fail", "Bağlantı reddedildi.", f"{host}: ağınız bu adrese bağlantıyı engelliyor olabilir. {purpose}")
    except (OSError, http.client.HTTPException) as exc:
        return _item(name, "fail", "Bağlanılamadı.", f"{host}: {type(exc).__name__}. {purpose}")
    ms = round((time.perf_counter() - started) * 1000)
    if res.status >= 500:
        return _item(name, "warn", f"Ulaşılıyor ama sunucu sorunlu (HTTP {res.status}).", f"{ms} ms. {purpose}")
    return _item(name, "ok", f"Erişilebiliyor ({ms} ms).", purpose)


def run() -> list[dict]:
    """Bütün testleri aynı anda çalıştırır; en uzun süre yaklaşık TIMEOUT kadardır."""
    jobs = [captive_portal, connection_type, provider, ip_versions, proxy, dns_check, middlebox, evren_stability] + [
        (lambda s=s: service(*s)) for s in SERVICES
    ]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(lambda job: job(), jobs))

