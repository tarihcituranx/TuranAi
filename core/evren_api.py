"""EVREN LLM API istemcisi ve Python gerektirmeyen gömülü `--api` CLI motoru."""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import keystore
from . import platform_info as pi


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Yönlendirmeleri izlemez: API anahtarı başka bir adrese (ör. şifresiz http) taşınamaz."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Yalnız HTTPS ve sertifika doğrulaması açık; yönlendirme izlenmez.
_OPENER = urllib.request.build_opener(_NoRedirect)

BASE = "https://evren-llmapi.ssyz.org.tr/v1"
SITE = "https://evren.ssyz.org.tr/"
KEYS_PAGE = "https://evren.ssyz.org.tr/api-keys"
GITHUB_PAGE = "https://github.com/tarihcituranx"


@dataclass
class ApiResult:
    status: int
    data: dict
    network_error: str | None = None
    network_kind: str | None = None

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    @property
    def code(self) -> str:
        err = self.data.get("error") if isinstance(self.data, dict) else None
        return (err or {}).get("code", "") if isinstance(err, dict) else ""


def call(
    path: str,
    key: str,
    method: str = "GET",
    payload: dict | None = None,
    timeout: int = 35,
) -> ApiResult:
    headers = {
        "X-API-Key": key,
        "Accept": "application/json",
        "User-Agent": "TuranXCode/2.0",
    }
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return ApiResult(r.status, json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            data = json.loads(raw)
        except ValueError:
            data = {"message": raw[:1000]}
        return ApiResult(e.code, data)
    except (urllib.error.URLError, TimeoutError) as exc:
        reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
        if isinstance(reason, socket.gaierror):
            kind = "dns"
        elif isinstance(reason, TimeoutError):
            kind = "timeout"
        else:
            kind = "connection"
        return ApiResult(0, {}, network_error=str(exc), network_kind=kind)
    except Exception as e:
        return ApiResult(0, {}, network_error=str(e))


def list_models(key: str) -> ApiResult:
    return call("/models", key)


def get_model(key: str, model_id: str) -> ApiResult:
    return call("/models/" + urllib.parse.quote(model_id, safe=""), key)


def get_quota(key: str, model_id: str | None = None) -> ApiResult:
    path = "/quota"
    if model_id:
        path += "?model=" + urllib.parse.quote(model_id, safe="")
    return call(path, key)


def terms_status(key: str) -> ApiResult:
    return call("/terms/status", key)


def terms_text(key: str) -> ApiResult:
    return call("/terms/text", key)


def accept_terms(key: str, version: int) -> ApiResult:
    return call("/terms/accept", key, "POST", {"version": version})


def chat_completion(key: str, model_id: str, prompt: str, max_tokens: int = 2048) -> ApiResult:
    return call(
        "/chat/completions",
        key,
        "POST",
        {
            "model": model_id,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        },
        timeout=60,
    )


def usable_models(models: list[dict]) -> list[dict]:
    """Claude Code araç çağırma ister: yalnız sohbet + tools=true modeller."""
    out = [
        m
        for m in models
        if m.get("task") in ("chat", "vision_chat")
        and (m.get("capabilities") or {}).get("tools")
    ]
    out.sort(key=lambda m: m.get("context_length") or 0, reverse=True)
    return out


def describe(m: dict) -> str:
    caps = m.get("capabilities") or {}
    parts = ["Sohbet ve kod yazma"]
    if "image" in (m.get("modalities") or []):
        parts.append("görsel anlama")
    if caps.get("thinking"):
        parts.append("derin düşünme")
    return ", ".join(parts)


def capability_badges(m: dict) -> list[str]:
    caps = m.get("capabilities") or {}
    badges = ["Kod ve araçlar"]
    if "image" in (m.get("modalities") or []):
        badges.append("Görsel anlama")
    if caps.get("thinking"):
        badges.append("Derin düşünme")
    return badges


def memory_label(ctx: int | None) -> str:
    if not ctx:
        return "Standart"
    if ctx >= 500_000:
        return "Çok geniş hafıza"
    if ctx >= 200_000:
        return "Geniş hafıza"
    if ctx >= 100_000:
        return "Orta hafıza"
    return "Temel hafıza"


def peak_active(m: dict) -> bool:
    return bool(((m.get("pricing") or {}).get("peak") or {}).get("active_now"))


def friendly_error(res: ApiResult) -> str:
    """Hata kodunu sade Türkçe açıklamaya çevirir."""
    if res.network_error:
        return (
            "EVREN sunucusuna ulaşılamadı. İnternet bağlantınızı kontrol edin "
            "(kurum veya okul ağlarında güvenlik duvarı engelliyor olabilir)."
        )
    return {
        "missingKey": "Anahtar gönderilemedi. Anahtarı kutuya yeniden yapıştırın.",
        "unauthorized": "Bu anahtar geçersiz. Eksik ya da fazla karakter olmadığından emin olun veya yeni bir anahtar oluşturun.",
        "invalidKey": "Bu anahtar geçersiz, iptal edilmiş ya da süresi dolmuş. EVREN sitesinden yeni bir anahtar oluşturun.",
        "suspended": "Hesabınız şu an API kullanımına izin vermiyor. EVREN yönetimiyle iletişime geçin.",
        "orgMember": "Bu anahtar, üyeliği sona eren bir kuruma bağlı. Kendi hesabınızla yeni anahtar oluşturun.",
        "apiClosed": "EVREN hizmeti bakım nedeniyle geçici olarak kapalı. Biraz sonra tekrar deneyin.",
        "terms": "Kullanım şartları henüz kabul edilmemiş.",
    }.get(res.code) or {
        429: "EVREN aynı anda gönderilebilecek istek sınırına ulaştınız. Birkaç saniye bekleyip tekrar deneyin.",
        502: "EVREN sunucusu şu an yanıt veremiyor. Biraz sonra tekrar deneyin.",
        503: "Bu model şu an kullanılamıyor (yoğunluk ya da bakım). Başka bir model seçin ya da biraz sonra deneyin.",
        504: "EVREN zamanında yanıt vermedi. Biraz sonra tekrar deneyin.",
    }.get(res.status, f"Beklenmeyen sunucu yanıtı (HTTP {res.status}). Yeni bir anahtar oluşturup tekrar deneyin.")


# ---------- Gömülü CLI (`EvrenCode.exe --api ...`) ----------

def _resolve_cli_key(info: pi.PlatformInfo) -> str:
    key = keystore.read_key(info) or keystore.clean_key(os.environ.get("EVREN_API_KEY", ""))
    if not key:
        raise RuntimeError(
            "EVREN API anahtarı bulunamadı. TuranX Code sihirbazından anahtarınızı kaydedin "
            "ya da EVREN_API_KEY ortam değişkenini tanımlayın."
        )
    return key


def _print_result(res: ApiResult) -> None:
    if res.network_error:
        print(f"NetworkError: {res.network_error}", file=sys.stderr)
        return
    print("HTTP", res.status)
    print(json.dumps(res.data, ensure_ascii=False, indent=2))


def _print_catalog(data: dict) -> None:
    rows = data.get("data") or []
    print(
        f"{'MODEL':<26} {'GÖREV':<10} {'GİRDİ':<12} {'BAĞLAM':>9} "
        f"{'MAXÇIKTI':>9} {'ALET':>5} {'DÜŞÜN':>6} {'2x ŞU AN':>9} {'FREE_UNTIL':>10}"
    )
    for m in rows:
        p = m.get("pricing") or {}
        cap = m.get("capabilities") or {}
        ctx = m.get("context_length")
        out = m.get("default_max_output_tokens")
        peak = (p.get("peak") or {}).get("active_now")
        print(
            f"{m.get('id', ''):<26} {str(m.get('task') or '-'):<10} "
            f"{','.join(m.get('modalities') or ['-']):<12} "
            f"{(str(ctx) if ctx else '-'):>9} {(str(out) if out else '-'):>9} "
            f"{str(bool(cap.get('tools'))):>5} {str(bool(cap.get('thinking'))):>6} "
            f"{str(peak):>9} {str(p.get('free_until')):>10}"
        )
    print("\nFiyat (1M token, CR):")
    for m in rows:
        p = m.get("pricing") or {}
        pp = p.get("prompt_token_price")
        cp = p.get("completion_token_price")
        rp = p.get("reasoning_token_price")
        fmt = lambda v: "-" if v is None else f"{v * 1_000_000:.2f}"
        print(f"  {m.get('id', ''):<26} girdi={fmt(pp)}  çıktı={fmt(cp)}  düşünme={fmt(rp)}")


def _cli_doctor(info: pi.PlatformInfo) -> int:
    checks: list[tuple[str, str, str]] = []
    checks.append(("OK", "İşletim sistemi", f"{info.label} ({info.native_arch})"))
    key = keystore.read_key(info) or keystore.clean_key(os.environ.get("EVREN_API_KEY", ""))
    checks.append(("OK" if key else "FAIL", "Kayıtlı API anahtarı", "bulundu" if key else "yok"))
    if key:
        q = get_quota(key)
        if q.ok:
            checks.append(("OK", "Ağ / kota", f"HTTP 200, günlük kalan: {q.data.get('daily_remaining_tokens')}"))
        else:
            checks.append(("FAIL" if q.status in (0, 401) else "WARN", "Ağ / kota", f"HTTP {q.status}"))
    claude = pi.find_claude(info)
    checks.append(("OK" if claude else "WARN", "Claude Code", str(claude) if claude else "bulunamadı"))

    icons = {"OK": "[OK]", "WARN": "[UYARI]", "FAIL": "[HATA]"}
    for level, name, detail in checks:
        print(f"{icons[level]} {name:<22} {detail}")
    fails = sum(1 for lv, _, _ in checks if lv == "FAIL")
    return 0 if fails == 0 else 1


def run_cli(argv: list[str], info: pi.PlatformInfo | None = None) -> int:
    """Gömülü EVREN API CLI çalıştırıcısı (`EvrenCode.exe --api <komut>`)."""
    info = info or pi.detect()
    parser = argparse.ArgumentParser(prog=f"{pi.APP_NAME} --api", description="EVREN LLM API yardımcısı")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("overview", help="Canlı kota ve atanmış modelleri getir")
    sub.add_parser("models", help="Atanmış modelleri listele")
    sub.add_parser("catalog", help="Görev seçimi için özet model tablosu")
    sub.add_parser("doctor", help="Bağlantı ve anahtar sağlık kontrolü")

    p_model = sub.add_parser("model", help="Tek model ayrıntısı")
    p_model.add_argument("--model-id", required=True)

    p_quota = sub.add_parser("quota", help="Hesap kotasını göster")
    p_quota.add_argument("--model", default=None)

    sub.add_parser("terms-status", help="Kabul edilen kullanım şartları sürümü")
    sub.add_parser("terms-text", help="Güncel kullanım şartları metni")

    p_acc = sub.add_parser("accept-terms", help="Kullanıcı onayı sonrası şartları kabul et")
    p_acc.add_argument("--version", required=True, type=int)
    p_acc.add_argument("--i-have-read-and-accept", action="store_true")

    p_chat = sub.add_parser("chat", help="Kısa sohbet isteği gönder")
    p_chat.add_argument("--model", required=True)
    p_chat.add_argument("--prompt", required=True)
    p_chat.add_argument("--max-tokens", type=int, default=2048)

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1

    try:
        if args.command == "doctor":
            return _cli_doctor(info)
        key = _resolve_cli_key(info)
        if args.command == "overview":
            for label, fn in (("/quota", lambda: get_quota(key)), ("/models", lambda: list_models(key))):
                res = fn()
                print("\n" + label)
                _print_result(res)
                if not res.ok:
                    return 1
            return 0
        if args.command == "models":
            res = list_models(key)
        elif args.command == "catalog":
            res = list_models(key)
            if res.ok:
                _print_catalog(res.data)
                return 0
        elif args.command == "model":
            res = get_model(key, args.model_id)
        elif args.command == "quota":
            res = get_quota(key, args.model)
        elif args.command == "terms-status":
            res = terms_status(key)
        elif args.command == "terms-text":
            res = terms_text(key)
        elif args.command == "accept-terms":
            if not args.i_have_read_and_accept:
                raise RuntimeError(
                    "Önce tam kullanım şartlarını okuyup açık kullanıcı onayı alın; "
                    "ardından --i-have-read-and-accept bayrağını verin."
                )
            res = accept_terms(key, args.version)
        else:
            res = chat_completion(key, args.model, args.prompt, args.max_tokens)

        _print_result(res)
        return 0 if res.ok else 1
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
