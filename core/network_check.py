"""Sorun giderme için ağ testi: internet, ağ oturumu, sağlayıcı, vekil sunucu ve
TuranX Code'un kullandığı hizmetlere erişim.

Yalnız kullanıcı "Ağı test et" düğmesine bastığında çalışır. Sağlayıcı bilgisi için
ipinfo.io'ya istek gider (IP adresi bu hizmete görünür); bu, gizlilik metninde yazılıdır.
Hiçbir istekte API anahtarı gönderilmez.
"""
from __future__ import annotations

import http.client
import json
import re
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
        return _item("İnternet", "fail", "İnternete bağlanılamıyor.",
                     "Kabloyu ya da Wi-Fi bağlantısını kontrol edin; gerekirse modemi kapatıp açın.")
    if status == 204:
        return _item("İnternet", "ok", "Bağlısınız, giriş sayfası yok.")
    if 300 <= status < 400:
        return _item("İnternet", "warn", "Bu ağda önce giriş yapmanız gerekiyor.",
                     "Otel, yurt ya da kafe ağlarında olur. Tarayıcıda herhangi bir siteyi açın, çıkan sayfadan giriş yapın, sonra testi yineleyin."
                     + (f" Yönlendirilen adres: {location[:80]}" if location else ""))
    return _item("İnternet", "warn", "Ağdan beklenmedik bir yanıt geldi.",
                 f"HTTP {status} döndü. Ağda bir giriş sayfası ya da süzgeç olabilir.")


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
        text = "IPv4 ve IPv6 ikisi de çalışıyor."
    elif v4:
        text = "IPv4 var, IPv6 yok."
    elif v6:
        text = "IPv6 var, IPv4 yok."
    else:
        return _item("IP sürümü", "fail", "Ne IPv4 ne IPv6 ile dışarı çıkılabildi.")
    detail = "EVREN iki yolu da destekliyor." if evren_v6 else "EVREN zaten yalnız IPv4 kullanıyor, eksik bir şey yok."
    if v6 and not v4:
        return _item("IP sürümü", "warn" if not evren_v6 else "ok", text,
                     detail if evren_v6 else "EVREN yalnız IPv4 kullandığı için bu ağdan EVREN’e ulaşılamayabilir.")
    return _item("IP sürümü", "ok", text, detail)


def connection_type() -> dict:
    iface = net_tools.default_iface()
    if not iface:
        return _item("Bağlantı türü", "warn", "Bağlantı türü okunamadı.")
    if net_tools.iface_is_vpn(iface):
        return _item("Bağlantı türü", "warn", f"VPN açık ({iface}).",
                     "Aşağıdaki sonuçlar sizin ağınızı değil VPN sunucusunun ağını gösterir. EVREN açılmıyorsa VPN’i kapatıp deneyin.")
    wifi = net_tools.iface_is_wifi(iface)
    if wifi:
        return wifi_item(iface)
    if wifi is False:
        return _item("Bağlantı türü", "ok", f"Kabloyla bağlısınız ({iface}).", "Ölçümler bu bağlantıda en doğru sonucu verir.")
    return _item("Bağlantı türü", "ok", f"Ağ arayüzü: {iface}")


def wifi_item(iface: str) -> dict:
    info = net_tools.wifi_details(iface)
    name = info.get("ssid")
    title = f"Wi-Fi: {name}" if name else f"Wi-Fi ile bağlısınız ({iface})."
    facts, problems = [], []
    if info.get("standard"):
        facts.append(net_tools.generation(info["standard"]))
    where = ", ".join(x for x in (f"{info['band']} bant" if info.get("band") else "",
                                  f"kanal {info['channel']}" if info.get("channel") else "") if x)
    if where:
        facts.append(where)
    security = info.get("security")
    if security:
        facts.append(f"güvenlik {security}")
        if security == "Açık":
            problems.append("Ağ şifresiz; aynı ağdaki biri trafiğinizi görebilir. Mümkünse şifreli bir ağ kullanın.")
        elif re.search(r"WEP|WPA1?(?![23])", security) and not re.search(r"WPA[23]", security):
            problems.append("Ağ eski bir güvenlik türü kullanıyor; modemden WPA2 ya da WPA3’e geçin.")
    signal, weak = net_tools.signal_words(info)
    if signal:
        facts.append(f"sinyal {signal}")
        if weak:
            problems.append("Sinyal zayıf; modeme yaklaşın ya da kablo takın.")
    if info.get("band") == "2,4 GHz":
        problems.append("2,4 GHz bant kalabalık olur; modeminiz destekliyorsa 5 GHz ağa geçin.")
    detail = (facts[0][0].upper() + "; ".join(facts)[1:] + ". ") if facts else ""
    detail += " ".join(problems) + (" " if problems else "")
    detail += "En doğru ölçüm için Ethernet kablosuyla bağlanıp testi yineleyin."
    return _item("Bağlantı türü", "warn" if problems else "ok", title, detail)


def evren_stability() -> dict:
    """EVREN API'ye 10 kez bağlanıp gecikme, dalgalanma ve kaybı ölçer."""
    stats = net_tools.stability_stats(net_tools.tcp_samples(SERVICES[0][1], count=10))
    if stats.get("avg") is None:
        return _item("EVREN’e gecikme", "fail", "10 denemenin hiçbiri bağlanamadı.")
    lost = round(stats["count"] * stats["loss"] / 100)
    detail = (f"10 denemede ortalama {stats['avg']:.0f} ms, en kötüsü {stats['max']:.0f} ms. "
              f"Ölçümler arasında ortalama {stats['jitter']:.0f} ms fark var"
              + (f", {lost} deneme başarısız." if lost else ", kopma yok."))
    if stats["loss"] > 0:
        return _item("EVREN’e gecikme", "warn", "Bağlantı ara ara kopuyor.",
                     detail + " Uzun yanıtlar yarıda kesilebilir; mümkünse kabloyla bağlanın.")
    if stats["jitter"] > 60 or stats["avg"] > 400:
        return _item("EVREN’e gecikme", "warn", "Gecikme yüksek ya da inip çıkıyor.", detail + " Model yanıtları biraz geç başlayabilir.")
    return _item("EVREN’e gecikme", "ok", "Hızlı ve düzenli." if stats["avg"] < 150 else "Düzenli.", detail)


def dns_check() -> dict:
    outside = net_tools.dns_query("1.1.1.1", "example.com")
    if not outside.get("ok"):
        return _item("DNS", "ok", "Ağ, dışarıdaki DNS sunucularını kapatmış.",
                     "Kurum ve okul ağlarında olağan. Bilgisayarın kendi DNS’i çalıştığı için sorun yok.")
    if net_tools.dns_hijacked():
        return _item("DNS", "warn", "Ağ, adres sorgularını kendi üzerinden geçiriyor.",
                     "Var olmayan bir sunucuya sorulan soruya yanıt geldi. Bazı siteler engelli ya da başka yere yönlendirilmiş olabilir.")
    return _item("DNS", "ok", "Adres sorguları olduğu gibi gidiyor.", f"1.1.1.1 {outside['ms']:.0f} ms’de yanıt verdi.")


def middlebox() -> dict:
    """Ağda FortiGate, Sophos gibi bir güvenlik cihazı ya da HTTPS denetleyen antivirüs var mı?"""
    status, page = net_tools.plain_http_probe()
    who = net_tools.find_middlebox(page) if page else None
    if who:
        return _item("Güvenlik cihazı", "warn", f"{who} bulundu.",
                     "Trafiğiniz bu güvenlik duvarından geçiyor, bazı adresler kapalı olabilir. "
                     "EVREN açılmazsa ağ yöneticisinden evren.ssyz.org.tr ve evren-llmapi.ssyz.org.tr adreslerine izin vermesini isteyin.")
    if status is not None and status >= 400:
        return _item("Güvenlik cihazı", "warn", f"Sıradan bir site HTTP {status} hatasıyla döndü.",
                     "Ağda bir süzgeç ya da engel sayfası olabilir.")
    return _item("Güvenlik cihazı", "ok", "Görülmedi.",
                 "FortiGate, Sophos gibi bir cihaz ya da güvenli bağlantılara bakan bir antivirüs bulunmadı. Sessizce süzen bir cihaz bu testte görünmeyebilir.")


def proxy() -> dict:
    found = {k: v for k, v in urllib.request.getproxies().items() if k in ("http", "https", "all")}
    if not found:
        return _item("Vekil sunucu", "ok", "Yok, bağlantılar doğrudan gidiyor.")
    return _item("Vekil sunucu", "warn", "Bağlantılar bir vekil sunucudan (proxy) geçiyor.",
                 "Kurum ağlarında olağan. EVREN açılmazsa ağ yöneticisine EVREN adreslerine izin verilip verilmediğini sorun.")


def service(name: str, host: str, path: str, purpose: str) -> dict:
    started = time.perf_counter()
    try:
        socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return _item(name, "fail", "Adres bulunamadı.",
                     f"{host} adresi çözülemedi; ağ ya da DNS ayarınız bu adresi engelliyor olabilir. {purpose}")
    try:
        conn = http.client.HTTPSConnection(host, 443, timeout=TIMEOUT, context=ssl.create_default_context())
        conn.request("GET", path, headers={"User-Agent": "TuranX-Code"})
        res = conn.getresponse()
        res.read(1024)
        conn.close()
    except ssl.SSLCertVerificationError:
        who = net_tools.find_middlebox(net_tools.unverified_cert(host))
        return _item(name, "fail", "Güvenli bağlantının arasına giriliyor.",
                     (f"Sertifikayı {who} imzalamış. " if who else "Sertifika doğrulanamadı. ")
                     + "Kurum ağı, güvenlik duvarı ya da antivirüs bağlantıyı denetliyor. "
                     "Anahtarınızı bu ağda kullanmayın. " + purpose)
    except (socket.timeout, TimeoutError):
        return _item(name, "fail", "Yanıt gelmedi.", f"{host} {TIMEOUT:.0f} saniyede yanıt vermedi. Ağ engelliyor ya da sunucu yoğun. {purpose}")
    except ConnectionRefusedError:
        return _item(name, "fail", "Ağ bağlantıya izin vermedi.", f"{host} adresine bağlantı geri çevrildi. {purpose}")
    except (OSError, http.client.HTTPException) as exc:
        return _item(name, "fail", "Bağlanılamadı.", f"{host}: {type(exc).__name__}. {purpose}")
    ms = round((time.perf_counter() - started) * 1000)
    if res.status >= 500:
        return _item(name, "warn", f"Açık ama sunucu hata veriyor (HTTP {res.status}).", f"Sorun sizde değil, sunucu tarafında; biraz sonra yeniden deneyin. {purpose}")
    return _item(name, "ok", f"Açık, {ms} ms’de yanıt verdi.", purpose)


def quick() -> list[dict]:
    """Kurulum ekranı için: üçüncü taraf hizmet kullanmadan bağlantı türü, vekil sunucu ve
    kurulumun zaten bağlandığı adresler (EVREN, Claude Code indirme, GitHub)."""
    jobs = [connection_type, proxy] + [(lambda s=s: service(*s)) for s in SERVICES]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(lambda job: job(), jobs))


def run() -> list[dict]:
    """Bütün testleri aynı anda çalıştırır; en uzun süre yaklaşık TIMEOUT kadardır."""
    jobs = [captive_portal, connection_type, provider, ip_versions, proxy, dns_check, middlebox, evren_stability] + [
        (lambda s=s: service(*s)) for s in SERVICES
    ]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(lambda job: job(), jobs))

