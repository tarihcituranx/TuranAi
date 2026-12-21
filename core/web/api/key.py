"""EVREN anahtarı, kullanım şartları ve pano uç noktaları."""
from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ... import evren_api, keystore, platform_auth
from .. import dialogs, validate
from ..routes import Response, error, router

if TYPE_CHECKING:
    from ...ui_server import EvrenUiServer

# Yanlış parola denemesinden sonra beklenen süre (kaba kuvvet denemelerini yavaşlatır).
_REVEAL_RETRY_DELAY = 2.0


def _saved(server: "EvrenUiServer", key: str, models: list[dict]) -> Response:
    try:
        how = keystore.save_key(server.info, key)
    except Exception as exc:  # noqa: BLE001 (ör. Windows DPAPI/PowerShell hatası)
        return error(f"Anahtar bu bilgisayara kaydedilemedi. {exc}")
    server.pending_key = None
    server.set_models(models)
    server._save_models_cache(models)
    return 200, {"status": "ok", "storage_method": how, "models": server.public_models()}


def _terms_required(server: "EvrenUiServer", key: str, version: int | None = None) -> Response:
    """Bekleyen anahtarı saklar, güncel şart metnini getirir ve onay ekranı için döndürür."""
    text = evren_api.terms_text(key)
    if not text.ok:
        return error("Kullanım şartları metni EVREN’den alınamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.")
    if not version:
        version = validate.positive_int(text.data.get("version"))
    server.pending_key = key
    return 200, {
        "status": "terms_required",
        "terms_version": version,
        "terms_content": str(text.data.get("content") or ""),
    }


def _terms_not_accepted(terms: evren_api.ApiResult) -> bool:
    """`/terms/status` yanıtına göre anahtar sahibinin şart onayı eksik mi?"""
    return bool(terms.ok and isinstance(terms.data, dict) and terms.data.get("accepted") is False)


@router.post("/api/verify-key")
def verify_key(server: "EvrenUiServer", payload: dict) -> Response:
    key = keystore.clean_key(str(payload.get("key") or "")[:4096])
    if not key:
        return error("Önce anahtarı kutuya yapıştırın.")
    if not keystore.looks_like_key(key):
        return error(f"Bu metin bir EVREN anahtarına benzemiyor. Anahtar '{keystore.KEY_PREFIX}' ile başlamalıdır.")

    listed = evren_api.list_models(key)
    terms = evren_api.terms_status(key)
    need_terms = (
        listed.code == "terms"
        or (listed.status == 403 and not listed.code)
        or _terms_not_accepted(terms)
    )
    if not listed.ok and not need_terms:
        return error(evren_api.friendly_error(listed))
    if need_terms:
        version = validate.positive_int((terms.data if terms.ok else {}).get("current_version") or 0, 0) or None
        return _terms_required(server, key, version)

    return _saved(server, key, listed.data.get("data") or [])


@router.post("/api/terms-requirement")
def terms_requirement(server: "EvrenUiServer", payload: dict) -> Response:
    """Kayıtlı (ya da onay bekleyen) anahtar için EVREN’in şart onayı isteyip istemediğini denetler.

    Önceden kaydedilmiş bir anahtar şart onayı olmadan (ya da EVREN yeni bir şart
    sürümü yayımladığında) kullanılmaya çalışılırsa onay ekranı bu uçla açılır.
    """
    key = server.pending_key or keystore.read_key(server.info)
    if not key:
        return error("Önce EVREN anahtarınızı ekleyin.")
    terms = evren_api.terms_status(key)
    if not terms.ok:
        if terms.network_error:
            return error(evren_api.friendly_error(terms))
        return error("Kullanım şartları durumu EVREN’den okunamadı. Biraz sonra tekrar deneyin.")
    if not _terms_not_accepted(terms):
        return 200, {"status": "ok", "accepted": True}
    version = validate.positive_int(terms.data.get("current_version") or 0, 0) or None
    return _terms_required(server, key, version)


@router.post("/api/accept-terms")
def accept_terms(server: "EvrenUiServer", payload: dict) -> Response:
    key = server.pending_key
    if payload.get("agreed") is not True or not key:
        return error("Devam etmek için kullanım şartlarını onaylamanız gerekir.")
    version = validate.positive_int(payload.get("version"))
    accepted = evren_api.accept_terms(key, version)
    if not accepted.ok and accepted.code == "termsVersion":
        # EVREN yeni bir şart sürümü yayımlamış: güncel sürümü getirip bir kez daha dene.
        fresh = evren_api.terms_text(key)
        latest = validate.positive_int(fresh.data.get("version"), 0) if fresh.ok else 0
        if latest and latest != version:
            accepted = evren_api.accept_terms(key, latest)
    if not accepted.ok:
        detail = evren_api.friendly_error(accepted)
        return error(f"Kullanım şartları onaylanamadı. {detail}")
    # Onay kaydedildi; EVREN’de yayılması birkaç saniye sürebilir: model listesini kısa süre dene.
    listed = evren_api.list_models(key)
    for _ in range(3):
        if listed.ok or listed.network_error or listed.code != "terms":
            break
        time.sleep(0.5)
        listed = evren_api.list_models(key)
    if not listed.ok:
        return error(evren_api.friendly_error(listed))
    return _saved(server, key, listed.data.get("data") or [])


@router.post("/api/cancel-terms")
def cancel_terms(server: "EvrenUiServer", payload: dict) -> Response:
    server.pending_key = None
    return 200, {"status": "ok"}


@router.post("/api/reveal-key")
def reveal_key(server: "EvrenUiServer", payload: dict) -> Response:
    password = validate.password(payload.get("password"))
    if password is None:
        return error("İşletim sistemi parolanızı girin.")
    if not server.key_auth_lock.acquire(blocking=False):
        return error("Bir doğrulama zaten sürüyor.")
    try:
        if time.monotonic() < server.key_auth_retry_at:
            return error("Birkaç saniye bekleyip tekrar deneyin.")
        try:
            verified = platform_auth.verify_password(server.info.key, password)
        except platform_auth.AuthenticationUnavailable:
            return error("Bu bilgisayarda parola denetimi yapılamıyor.")
        if not verified:
            server.key_auth_retry_at = time.monotonic() + _REVEAL_RETRY_DELAY
            return error("İşletim sistemi parolası doğrulanamadı.")
        key = keystore.read_key(server.info)
        if not key:
            return error("Kayıtlı EVREN anahtarı bulunamadı.")
        return 200, {"status": "ok", "key": key}
    finally:
        server.key_auth_lock.release()


@router.post("/api/delete-key")
def delete_key(server: "EvrenUiServer", payload: dict) -> Response:
    """Kayıtlı EVREN anahtarını bu bilgisayardan (kasa, şifreli dosya, okuyucu betik) kaldırır."""
    if payload.get("confirm") is not True:
        return error("Anahtarı kaldırmak için onay gerekir.")
    server.pending_key = None
    try:
        keystore.delete_key(server.info)
    except OSError:
        return error("Anahtar kaldırılamadı. Uygulamayı kapatıp tekrar deneyin.")
    if keystore.read_key(server.info):
        return error("Anahtarın bir kopyası kasada kaldı. İşletim sistemi kasasını kontrol edin.")
    return 200, {"status": "ok"}


@router.post("/api/clipboard")
def clipboard(server: "EvrenUiServer", payload: dict) -> Response:
    return 200, {"text": dialogs.read_clipboard(server.info)}
