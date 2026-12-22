"""API anahtarının güvenli kasada saklanması ve Claude Code `apiKeyHelper` köprüsü.

Anahtar HİÇBİR ZAMAN düz metin ayar dosyasına veya betik içine yazılmaz:
- Windows : DPAPI ile şifreli dosya (`key.dpapi` — yalnız bu Windows kullanıcısı çözebilir)
            + ayrı `read_key.ps1` okuyucu betiği (boşluklu/Türkçe/tırnaklı kullanıcı adlarında kırılmaz)
            + Credential Manager (`keyring` ile `evren_llm` / `api_key`)
- macOS   : macOS Anahtar Zinciri (`security`)
- Linux   : Secret Service (`keyring` / `secret-tool`), yoksa `0600` izinli dosya
"""
from __future__ import annotations

import os
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

from .platform_info import PlatformInfo, no_window_flags

SERVICE = "evren_llm"
USERNAME = "api_key"
KEY_PREFIX = "evren_llm_"

# Windows'ta her okuma PowerShell açar (1-2 sn). Bulunan anahtar uygulama açıkken
# kısa süre bellekte tutulur; kaydetme ve silme bu belleği hemen boşaltır.
_CACHE_SECONDS = 300
_cache: dict[str, tuple[float, str]] = {}
_cache_lock = threading.Lock()


def _forget(info: PlatformInfo) -> None:
    with _cache_lock:
        _cache.pop(str(info.config_dir), None)


PS_UTF8 = (
    "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
    "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
)


def ps_single_quote(value: str) -> str:
    """PowerShell tek tırnaklı sabit dizge kaçışı (' -> ''). $ genişlemesi yapmaz."""
    return "'" + value.replace("'", "''") + "'"


def looks_like_key(text: str) -> bool:
    return (
        text.startswith(KEY_PREFIX)
        and len(text) > len(KEY_PREFIX) + 8
        and not any(ch.isspace() for ch in text)
    )


def clean_key(raw: str) -> str:
    """Yapıştırmadan gelen boşluk, satır sonu ve tırnakları temizler."""
    return (raw or "").strip().strip("\"'`").strip()


def _key_file(info: PlatformInfo) -> Path:
    return info.config_dir / ("key.dpapi" if info.key == "windows" else "key.txt")


def _reader_script_file(info: PlatformInfo) -> Path:
    return info.config_dir / "read_key.ps1"


def _write_windows_reader_script(info: PlatformInfo) -> Path:
    info.config_dir.mkdir(parents=True, exist_ok=True)
    dpapi_lit = ps_single_quote(str(_key_file(info)))
    script = _reader_script_file(info)
    content = (
        "$ErrorActionPreference = 'Stop'\n"
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
        f"$keyPath = {dpapi_lit}\n"
        "if (-not (Test-Path -LiteralPath $keyPath)) { exit 1 }\n"
        "$raw = (Get-Content -LiteralPath $keyPath -Raw).Trim()\n"
        "if (-not $raw) { exit 1 }\n"
        "$ss = ConvertTo-SecureString $raw\n"
        "$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss)\n"
        "try {\n"
        "    [Console]::Out.Write([Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr))\n"
        "} finally {\n"
        "    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)\n"
        "}\n"
    )
    script.write_text(content, encoding="utf-8-sig")
    return script


def _try_keyring(key: str) -> bool:
    try:
        import keyring

        keyring.set_password(SERVICE, USERNAME, key)
        return True
    except Exception:
        return False


def _ps_exe(info: PlatformInfo) -> str:
    return str(info.powershell_exe or "powershell.exe")


def save_key(info: PlatformInfo, key: str) -> str:
    """Anahtarı güvenli kasaya yazar; kullanılan yöntemin Türkçe adını döndürür."""
    _forget(info)
    key = clean_key(key)
    info.config_dir.mkdir(parents=True, exist_ok=True)

    if info.key == "windows":
        dpapi_lit = ps_single_quote(str(_key_file(info)))
        ps_store = (
            PS_UTF8
            + "$ErrorActionPreference = 'Stop'; "
            + "$s = [Console]::In.ReadLine(); "
            + "if (-not $s) { exit 2 }; "
            + "$ss = ConvertTo-SecureString $s -AsPlainText -Force; "
            + f"ConvertFrom-SecureString $ss | Set-Content -LiteralPath {dpapi_lit} -NoNewline -Encoding ascii"
        )
        proc = subprocess.run(
            [_ps_exe(info), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps_store],
            input=key + "\n",
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            creationflags=no_window_flags(),
            timeout=25,
        )
        if proc.returncode != 0:
            raise RuntimeError("Anahtar Windows kullanıcı şifrelemesiyle (DPAPI) kaydedilemedi.")
        _write_windows_reader_script(info)
        _try_keyring(key)
        return "Windows kullanıcı şifrelemesi (DPAPI)"

    if info.key == "macos":
        subprocess.run(
            ["security", "add-generic-password", "-U", "-s", SERVICE, "-a", USERNAME, "-w", key],
            check=True,
            capture_output=True,
            timeout=15,
        )
        _try_keyring(key)
        return "macOS Anahtar Zinciri"

    if _try_keyring(key):
        try:
            _key_file(info).unlink(missing_ok=True)
        except OSError:
            pass
        return "Linux Anahtar Halkası (Secret Service)"

    f = _key_file(info)
    f.write_text(key, encoding="utf-8")
    os.chmod(f, 0o600)
    return "yalnızca sizin okuyabildiğiniz korumalı dosya (0600)"


def delete_key(info: PlatformInfo) -> None:
    _forget(info)
    for path in (_key_file(info), _reader_script_file(info)):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    try:
        import keyring

        keyring.delete_password(SERVICE, USERNAME)
    except Exception:
        pass
    if info.key == "macos":
        subprocess.run(
            ["security", "delete-generic-password", "-s", SERVICE, "-a", USERNAME],
            capture_output=True,
        )


def helper_argv(info: PlatformInfo) -> list[str]:
    """Windows'ta anahtar okuyucuyu PowerShell içinden doğrudan çağırmak için komut parçaları."""
    script = _reader_script_file(info)
    if not script.is_file() and _key_file(info).is_file():
        _write_windows_reader_script(info)
    return [_ps_exe(info), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)]


def helper_command(info: PlatformInfo) -> str:
    """Claude Code `apiKeyHelper` komutu: anahtarı stdout'a yazar."""
    if info.key == "windows":
        script = _reader_script_file(info)
        if not script.is_file() and _key_file(info).is_file():
            _write_windows_reader_script(info)
        return f'"{_ps_exe(info)}" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{script}"'

    if info.key == "macos":
        return f"security find-generic-password -s {SERVICE} -a {USERNAME} -w"

    venv_py = info.install_dir / ".venv" / "bin" / "python"
    preferred_py = str(venv_py if venv_py.is_file() else Path(sys.executable))
    py_code = (
        "import keyring,sys; "
        f'k=keyring.get_password("{SERVICE}","{USERNAME}"); '
        'sys.stdout.write(k or ""); sys.exit(0 if k else 1)'
    )
    inner_sh = (
        'if [ -f "$1" ]; then cat "$1"; '
        f'elif command -v secret-tool >/dev/null 2>&1 && k=$(secret-tool lookup service {SERVICE} username {USERNAME} 2>/dev/null) && [ -n "$k" ]; then printf "%s" "$k"; '
        'elif [ -x "$2" ]; then "$2" -c "$3"; '
        'else python3 -c "$3"; fi'
    )
    return " ".join([
        "sh",
        "-c",
        shlex.quote(inner_sh),
        "_",
        shlex.quote(str(_key_file(info))),
        shlex.quote(preferred_py),
        shlex.quote(py_code),
    ])


def read_key(info: PlatformInfo) -> str | None:
    """Uygulamanın ve gömülü `--api` aracının kendi kullanımı için anahtarı okur."""
    slot = str(info.config_dir)
    with _cache_lock:
        hit = _cache.get(slot)
        if hit and time.monotonic() - hit[0] < _CACHE_SECONDS:
            return hit[1]
    key = _read_key_from_store(info)
    if key:
        with _cache_lock:
            _cache[slot] = (time.monotonic(), key)
    return key


def _read_key_from_store(info: PlatformInfo) -> str | None:
    if info.key == "linux":
        f = _key_file(info)
        if f.is_file():
            try:
                val = clean_key(f.read_text(encoding="utf-8"))
                if val:
                    return val
            except OSError:
                pass
        try:
            import keyring

            kr = clean_key(keyring.get_password(SERVICE, USERNAME) or "")
            if kr:
                return kr
        except Exception:
            pass

    if info.key == "windows":
        if not _key_file(info).is_file():
            try:
                import keyring

                kr = clean_key(keyring.get_password(SERVICE, USERNAME) or "")
                return kr or None
            except Exception:
                return None
        script = _reader_script_file(info)
        if not script.is_file():
            _write_windows_reader_script(info)
        try:
            out = subprocess.run(
                [_ps_exe(info), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
                creationflags=no_window_flags(),
            )
            val = clean_key(out.stdout)
            if out.returncode == 0 and val:
                return val
        except Exception:
            pass
        return None

    try:
        out = subprocess.run(
            helper_command(info),
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
    except Exception:
        return None
    val = clean_key(out.stdout)
    return val if out.returncode == 0 and val else None
