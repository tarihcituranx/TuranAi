"""Claude Code CLI sıfır-PC kurulumu, EVREN geçit ayarları, ilk açılış hazırlığı ve başlatıcı."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable

from . import ai_ecosystem, keystore, terminal
from . import platform_info as pi
from .platform_info import PlatformInfo, find_claude, no_window_flags

EVREN_GATEWAY = "https://evren-llmapi.ssyz.org.tr"
CLAUDE_RELEASES_BASE = "https://downloads.claude.ai/claude-code-releases"
AUTO_GUIDE_MARKER = "<!-- evren-code-managed-guide -->"
PERMISSION_MODES = frozenset({"manual", "plan", "bypassPermissions"})


def _ps_exe(info: PlatformInfo) -> str:
    return str(info.powershell_exe or "powershell.exe")


def _http_get_bytes(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "TuranXCode/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _direct_install_claude(
    info: PlatformInfo,
    log: Callable[[str], None],
    progress: Callable[[int, str], None] | None,
) -> Path:
    plat = info.claude_platform
    if not plat:
        raise RuntimeError("Desteklenmeyen sistem mimarisi.")

    if progress:
        progress(5, "Son sürüm bilgisi kontrol ediliyor...")
    version = _http_get_bytes(f"{CLAUDE_RELEASES_BASE}/latest", timeout=25).decode("utf-8", "replace").strip()
    if not re.match(r"^\d+\.\d+\.\d+", version):
        raise RuntimeError(f"Geçersiz sürüm yanıtı alındı: {version[:60]}")

    log(f"Claude Code v{version} sürüm bilgisi alındı ({plat}).")
    if progress:
        progress(10, f"Claude Code v{version} paket özeti doğrulanıyor...")

    manifest = json.loads(_http_get_bytes(f"{CLAUDE_RELEASES_BASE}/{version}/manifest.json", timeout=25).decode("utf-8"))
    plat_info = (manifest.get("platforms") or {}).get(plat) or {}
    expected_sha = str(plat_info.get("checksum") or "").lower().strip()
    expected_size = int(plat_info.get("size") or 0)
    if not expected_sha:
        raise RuntimeError(f"Manifest içinde {plat} platformu bulunamadı.")

    dl_dir = info.home / ".claude" / "downloads"
    dl_dir.mkdir(parents=True, exist_ok=True)
    ext = ".exe" if info.key == "windows" else ""
    bin_url = f"{CLAUDE_RELEASES_BASE}/{version}/{plat}/claude{ext}"
    tmp_bin = dl_dir / f"claude-{version}-{plat}{ext}"

    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            log(f"Claude Code indiriliyor (deneme {attempt}/3)...")
            req = urllib.request.Request(bin_url, headers={"User-Agent": "TuranXCode/2.0"})
            hasher = hashlib.sha256()
            downloaded = 0
            last_pct = -1
            with urllib.request.urlopen(req, timeout=60) as resp, tmp_bin.open("wb") as out_fh:
                total = int(resp.headers.get("Content-Length") or expected_size or 0)
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out_fh.write(chunk)
                    hasher.update(chunk)
                    downloaded += len(chunk)
                    if progress and total > 0:
                        pct = min(85, 12 + int((downloaded / total) * 73))
                        if pct != last_pct:
                            last_pct = pct
                            mb_done = downloaded / (1024 * 1024)
                            mb_tot = total / (1024 * 1024)
                            progress(pct, f"İndiriliyor: {mb_done:.1f} / {mb_tot:.1f} MB")
            actual_sha = hasher.hexdigest().lower()
            if actual_sha != expected_sha:
                tmp_bin.unlink(missing_ok=True)
                raise RuntimeError("İndirilen dosyanın SHA-256 güvenlik özeti eşleşmedi.")
            last_err = None
            break
        except Exception as exc:
            last_err = exc
            tmp_bin.unlink(missing_ok=True)
            if attempt < 3:
                log(f"İndirme kesildi ({exc}), yeniden deneniyor...")
                time.sleep(1.5 * attempt)

    if last_err is not None:
        raise last_err

    if info.key != "windows":
        try:
            os.chmod(tmp_bin, 0o755)
        except OSError:
            pass

    if progress:
        progress(88, "Güvenlik doğrulaması tamam, sisteme yerleştiriliyor...")
    log("SHA-256 doğrulandı. Claude Code kuruluyor...")

    install_rc = 1
    install_out = ""
    try:
        for attempt in range(1, 4):
            try:
                proc = subprocess.run(
                    [str(tmp_bin), "install", "latest"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=180,
                    creationflags=no_window_flags() if info.key == "windows" else 0,
                )
                install_rc = proc.returncode
                install_out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
                if install_out:
                    for ln in install_out.splitlines():
                        if ln.strip():
                            log(ln.strip())
                if install_rc == 0:
                    break
            except PermissionError:
                # Windows Defender anlık tarama kilidi
                log("Antivirüs taraması bekleniyor...")
            time.sleep(1.5 * attempt)
    finally:
        for _ in range(3):
            try:
                tmp_bin.unlink(missing_ok=True)
                break
            except OSError:
                time.sleep(0.5)

    if install_rc != 0:
        raise RuntimeError(f"Claude Code kurulum komutu hata döndürdü (kod {install_rc}).")

    found = find_claude(info)
    if not found:
        raise RuntimeError("Kurulum tamamlandı ancak claude çalıştırılabilir dosyası bulunamadı.")
    return found


def _fallback_script_install(info: PlatformInfo, log: Callable[[str], None]) -> Path:
    log("Yedek resmî kurulum betiği çalıştırılıyor...")
    if info.key == "windows":
        ps_cmd = (
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; "
            "irm https://claude.ai/install.ps1 | iex"
        )
        cmd = [_ps_exe(info), "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd]
    else:
        cmd = ["bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"]

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=no_window_flags() if info.key == "windows" else 0,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        s = line.strip()
        if s:
            log(s)
    if proc.wait() != 0:
        raise RuntimeError("Kurulum betiği tamamlanamadı. İnternet bağlantınızı ve güvenlik duvarınızı kontrol edin.")
    found = find_claude(info)
    if not found:
        raise RuntimeError("Kurulum bitti ancak 'claude' programı bulunamadı.")
    return found


def ensure_user_path(info: PlatformInfo) -> None:
    """`~/.local/bin` (ve Windows'ta uygulama kurulum klasörünü) mevcut süreç ve kullanıcı PATH'ine ekler."""
    dirs_to_add = [info.home / ".local" / "bin"]
    if info.key == "windows":
        dirs_to_add.append(info.install_dir)

    cur_parts = os.environ.get("PATH", "").split(os.pathsep) if os.environ.get("PATH") else []
    cur_norm = {p.rstrip("\\/").lower() for p in cur_parts if p}
    prepend = [str(d) for d in dirs_to_add if str(d).rstrip("\\/").lower() not in cur_norm]
    if prepend:
        os.environ["PATH"] = os.pathsep.join(prepend + cur_parts)

    if info.key == "windows":
        targets_ps = ", ".join(keystore.ps_single_quote(str(d)) for d in dirs_to_add)
        ps_script = (
            "$ErrorActionPreference = 'SilentlyContinue'; "
            "$u = [Environment]::GetEnvironmentVariable('Path', 'User'); "
            "$parts = @(); if ($u) { $parts = @($u -split ';' | Where-Object { $_ }) }; "
            f"foreach ($d in @({targets_ps})) {{ "
            "  $exists = $parts | Where-Object { $_.TrimEnd('\\') -ieq $d.TrimEnd('\\') }; "
            "  if (-not $exists) { $parts += $d; $changed = $true } "
            "}; "
            "if ($changed) { [Environment]::SetEnvironmentVariable('Path', ($parts -join ';'), 'User') }"
        )
        try:
            subprocess.run(
                [_ps_exe(info), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                timeout=15,
                creationflags=no_window_flags(),
            )
        except Exception:
            pass


def persist_self_and_shortcuts(info: PlatformInfo, log: Callable[[str], None] | None = None) -> Path | None:
    """PyInstaller EXE olarak çalışıyorsa kendini kalıcı klasöre kopyalar ve Masaüstü/Başlat kısayolu bırakır."""
    if info.key != "windows" or not getattr(sys, "frozen", False):
        return None

    current_exe = Path(sys.executable).resolve()
    target_exe = info.installed_exe
    try:
        info.install_dir.mkdir(parents=True, exist_ok=True)
        if current_exe != target_exe.resolve():
            shutil.copy2(current_exe, target_exe)
            if log:
                log(f"TuranX Code kalıcı klasöre yerleştirildi: {target_exe}")
    except OSError:
        target_exe = current_exe

    try:
        subprocess.run(
            _windows_shortcut_command(info, target_exe),
            capture_output=True,
            timeout=15,
            creationflags=no_window_flags(),
        )
        if log:
            log("Masaüstü ve Başlat menüsü kısayolları hazırlandı.")
    except Exception:
        pass
    return target_exe


def _windows_shortcut_command(info: PlatformInfo, target_exe: Path, *, preserve_existing: bool = False) -> list[str]:
    exe_lit = keystore.ps_single_quote(str(target_exe))
    wd_lit = keystore.ps_single_quote(str(target_exe.parent))
    preserve = "    if (Test-Path -LiteralPath $newLink) { continue }; " if preserve_existing else ""
    ps_lnk = (
        "$ErrorActionPreference = 'SilentlyContinue'; "
        "$ws = New-Object -ComObject WScript.Shell; "
        "$locs = @([Environment]::GetFolderPath('Desktop'), "
        "          (Join-Path ([Environment]::GetFolderPath('Programs')) '')); "
        "foreach ($dir in $locs) { "
        "  if ($dir -and (Test-Path -LiteralPath $dir)) { "
        "    $newLink = Join-Path $dir 'TuranX Code.lnk'; "
        f"{preserve}"
        "    $lnk = $ws.CreateShortcut($newLink); "
        f"    $lnk.TargetPath = {exe_lit}; "
        f"    $lnk.WorkingDirectory = {wd_lit}; "
        f"    $lnk.IconLocation = {exe_lit}; "
        "    $lnk.Description = 'TuranX Code — Yapay Zeka Asistani'; "
        "    $lnk.Save() "
        "  } "
        "}"
    )
    return [_ps_exe(info), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps_lnk]


def migrate_legacy_exe(info: PlatformInfo) -> bool:
    """EvrenCode.exe adıyla kurulmuş kopyayı TuranXCode.exe'ye taşır.

    Yeni kopya yoksa çalışan uygulama yeni adla yerleştirilir ve kısayollar ona çevrilir.
    Eski dosya çalışırken silinemez; o durumda sonraki açılışta yeniden denenir.
    Kısayollar bu çağrıda güncellendiyse True döner.
    """
    legacy = info.legacy_installed_exe
    if info.key != "windows" or not getattr(sys, "frozen", False) or legacy is None or not legacy.is_file():
        return False
    target = info.installed_exe
    moved = False
    if not target.is_file():
        temp = target.with_name(target.name + ".tmp")
        try:
            shutil.copy2(Path(sys.executable).resolve(), temp)
            os.replace(temp, target)
        except OSError:
            temp.unlink(missing_ok=True)
            return False
        subprocess.Popen(
            _windows_shortcut_command(info, target),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=no_window_flags(),
        )
        moved = True
    try:
        legacy.unlink()
    except OSError:
        pass
    return moved


def refresh_windows_shortcuts(info: PlatformInfo) -> None:
    if info.key == "windows" and getattr(sys, "frozen", False) and info.installed_exe.is_file():
        subprocess.Popen(
            _windows_shortcut_command(info, info.installed_exe, preserve_existing=True),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=no_window_flags(),
        )


def install_claude(
    info: PlatformInfo,
    log: Callable[[str], None],
    progress: Callable[[int, str], None] | None = None,
) -> Path:
    """Claude Code kurulu değilse indirip kurar, PATH ve kısayolları hazırlar."""
    if not info.is_64bit_os:
        raise RuntimeError(
            "Claude Code 32-bit işletim sistemlerini desteklemez. "
            "Lütfen 64-bit Windows 10 veya Windows 11 bilgisayarda çalıştırın."
        )

    existing = find_claude(info)
    if existing:
        log(f"Claude Code zaten kurulu: {existing}")
        ensure_user_path(info)
        persist_self_and_shortcuts(info, log)
        if progress:
            progress(100, "Claude Code hazır")
        return existing

    try:
        found = _direct_install_claude(info, log, progress)
    except Exception as direct_err:
        log(f"Doğrudan indirme tamamlanamadı ({direct_err}); resmî kurulum betiği deneniyor...")
        if progress:
            progress(35, "Resmî kurulum betiği çalıştırılıyor...")
        found = _fallback_script_install(info, log)

    ensure_user_path(info)
    persist_self_and_shortcuts(info, log)
    if progress:
        progress(100, "Kurulum tamamlandı")
    return found


def prepare_claude_onboarding(info: PlatformInfo, workdir: Path) -> Path:
    """`~/.claude.json` içinde ilk açılış (onboarding) ve çalışma klasörü güven kaydını hazırlar."""
    cj = info.home / ".claude.json"
    data: dict = {}
    if cj.is_file():
        try:
            loaded = json.loads(cj.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
            else:
                shutil.copy2(cj, info.home / ".claude.json.bak")
        except (OSError, ValueError):
            try:
                shutil.copy2(cj, info.home / ".claude.json.bak")
            except OSError:
                pass
            data = {}

    data["hasCompletedOnboarding"] = True
    projects = data.get("projects")
    if not isinstance(projects, dict):
        projects = {}
        data["projects"] = projects

    for key_variant in {str(workdir), str(workdir.resolve())}:
        entry = projects.get(key_variant)
        if not isinstance(entry, dict):
            entry = {}
            projects[key_variant] = entry
        entry["hasTrustDialogAccepted"] = True

    tmp = info.home / ".claude.json.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(cj)
    return cj


def ensure_workspace_guide(workdir: Path, synced_skills: list[str] | None = None) -> Path:
    """Çalışma klasöründe acemi dostu Türkçe `CLAUDE.md` rehberi oluşturur (kullanıcı dosyasını ezmez)."""
    workdir.mkdir(parents=True, exist_ok=True)
    guide = workdir / "CLAUDE.md"
    if guide.is_file():
        try:
            existing = guide.read_text(encoding="utf-8")
            if AUTO_GUIDE_MARKER not in existing:
                return guide
        except OSError:
            return guide

    skill_note = ""
    if synced_skills:
        sample = ", ".join(synced_skills[:15])
        more = f" (+{len(synced_skills) - 15} diğer)" if len(synced_skills) > 15 else ""
        skill_note = (
            f"\n- Bu bilgisayarda kullanıcının ortak beceri (skill) kütüphanesi tespit edildi ve bağlandı "
            f"({len(synced_skills)} beceri: {sample}{more}). Görevle ilgili bir beceri varsa öncelikle onu kullan."
        )

    content = (
        f"{AUTO_GUIDE_MARKER}\n"
        "# TuranX Code Çalışma Alanı Rehberi\n\n"
        "- Kullanıcıyla her zaman **sade, anlaşılır ve doğal Türkçeyle** iletişim kur.\n"
        "- Kullanıcı yapay zekâ ve kodlamayı ilk kez deneyimliyor olabilir: karmaşık teknik terimleri boğmadan, "
        "ne yaptığını kısaca açıklayarak adım adım ilerle.\n"
        "- Bilgisayarda Python, Git veya Node.js henüz kurulu değilse ve görev bunları gerektiriyorsa, "
        "kullanıcıdan onay alarak Windows'ta `winget install --scope user --accept-source-agreements "
        "--accept-package-agreements <PaketID>` komutuyla yönetici izni gerektirmeden kurabilirsin.\n"
        "- EVREN kota, model ve kullanım şartları işlemleri için `evren-llm-api` becerisini kullan."
        f"{skill_note}\n"
    )
    guide.write_text(content, encoding="utf-8")
    return guide


# Claude Code'un kimlik önceliğinde EVREN anahtarını (apiKeyHelper) geçen ya da oturumu başka bir
# sağlayıcıya yönelten değişkenler. Kabukta ya da kullanıcının kendi ~/.claude/settings.json'unda
# tanımlıysalar istekler EVREN anahtarı yerine (ör. kullanıcının Anthropic anahtarıyla) gönderilir.
# https://code.claude.com/docs/en/authentication
COMPETING_AUTH_VARS = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "CLAUDE_CODE_OAUTH_TOKEN",
    "CLAUDE_CODE_USE_BEDROCK",
    "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY",
)


def anthropic_account_in_use(info: PlatformInfo) -> str | None:
    """Claude Code Anthropic hesabıyla kullanılıyor mu?

    Claude Code'un `/login` ile kaydettiği oturum bilgisine bakar: Console API anahtarı
    varsa "api_key", Pro/Max abonelik girişi varsa "subscription" döner. Hiçbiri yoksa None.
    """
    config = ai_ecosystem.claude_config_dir(info)
    for path in (info.home / ".claude.json", config / ".claude.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        if data.get("primaryApiKey"):
            return "api_key"
        if data.get("oauthAccount"):
            return "subscription"
    for path in (config / ".credentials.json", info.home / ".claude" / ".credentials.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("claudeAiOauth"):
            return "subscription"
    return None


def competing_credentials(info: PlatformInfo) -> list[str]:
    """EVREN oturumunun önüne geçebilecek, TuranX Code'un kendisinin kaldıramadığı kimlik kayıtları.

    Ortam değişkenleri ve kullanıcı ayarlarındaki `env` değerleri oturumda zaten etkisiz bırakılır;
    burada yalnız Claude Code'un `/login` ile Claude Console'dan kaydettiği API anahtarı aranır.
    Belgeye göre bu anahtar öteki bütün kaynakların yerine kullanılır.
    """
    issues: list[str] = []
    config = ai_ecosystem.claude_config_dir(info)
    for path in (info.home / ".claude.json", config / ".claude.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("primaryApiKey"):
            issues.append(
                "Claude Code'a Anthropic Console anahtarıyla giriş yapılmış. Bu kayıt EVREN anahtarının önüne geçer "
                "ve oturum EVREN yerine bu anahtarla çalışmaya çalışır. Bir terminalde `claude` açıp `/logout` yazın; "
                "Claude Pro/Max aboneliğiyle giriş yapmışsanız bu uyarı sizin için geçerli değildir."
            )
            break
    return issues


def build_settings(info: PlatformInfo, model: dict) -> Path:
    """Seçilen model için izole `settings.json` yazar (kullanıcının kendi Claude ayarlarına dokunmaz)."""
    mid = model["id"]
    caps = model.get("capabilities") or {}
    env: dict[str, str] = {
        "ANTHROPIC_BASE_URL": EVREN_GATEWAY,
        "ANTHROPIC_MODEL": mid,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": mid,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": mid,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": mid,
        "CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY": "1",
        "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1",
        # Boş değer, kabuktan ya da kullanıcının kendi ayarlarından gelen değeri bu oturumda geçersiz kılar.
        **{name: "" for name in COMPETING_AUTH_VARS},
    }
    if model.get("context_length"):
        env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] = str(model["context_length"])

    max_out = int(model.get("default_max_output_tokens") or 0)
    if caps.get("thinking"):
        max_out = max(max_out, 4096)
    if max_out > 0:
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(max_out)

    if info.key == "windows":
        git_bash = pi.find_git_bash(info)
        if git_bash:
            env["CLAUDE_CODE_GIT_BASH_PATH"] = str(git_bash)
        else:
            env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"

    settings = {"apiKeyHelper": keystore.helper_command(info), "env": env}
    info.config_dir.mkdir(parents=True, exist_ok=True)
    path = info.config_dir / "settings.json"
    path.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def default_workdir(info: PlatformInfo) -> Path:
    documents = next((path for name in ("Documents", "Belgeler") if (path := info.home / name).is_dir()), info.home)
    workdir = documents / pi.APP_NAME
    previous = documents / "Evren Code"
    if previous.is_dir() and not workdir.exists():
        return previous
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir


def _claude_args(settings: Path, permission_mode: str | None, initial_prompt: str | None) -> list[str]:
    args = ["--settings", str(settings)]
    if permission_mode:
        args.extend(["--permission-mode", permission_mode])
    if initial_prompt:
        args.append(initial_prompt)
    return args


def _windows_session_script(
    info: PlatformInfo,
    argv: list[str],
    workdir: Path,
    title: str,
    script: Path,
    *,
    tool_name: str,
    exit_hint: str,
    key_env: str | None = None,
    env: dict[str, str] | None = None,
) -> Path:
    """UTF-8 BOM'lu, Türkçe karşılama kutulu ve hata anında kapanmayan PowerShell başlatıcısı üretir."""
    info.config_dir.mkdir(parents=True, exist_ok=True)
    q = keystore.ps_single_quote
    key_lines = ""
    if key_env:
        # Anahtar yalnız bu oturumun ortamına, güvenli kasadan okunarak konur; diske yazılmaz.
        reader = " ".join(q(part) for part in keystore.helper_argv(info))
        key_lines = (
            f"$env:{key_env} = ((& {reader}) | Out-String).Trim()\n"
            f"if (-not $env:{key_env}) {{ Write-Host '  [!] EVREN anahtarı okunamadı. TuranX Code’da anahtarınızı yeniden ekleyin.' -ForegroundColor Yellow }}\n"
        )
    env_lines = "".join(f"$env:{name} = {q(value)}\n" for name, value in (env or {}).items())
    ps_body = (
        "$ErrorActionPreference = 'Continue'\n"
        "try { chcp.com 65001 > $null } catch {}\n"
        "[Console]::InputEncoding = [System.Text.Encoding]::UTF8\n"
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
        f"$Host.UI.RawUI.WindowTitle = {q(title)}\n"
        f"$env:PATH = {q(str(info.home / '.local' / 'bin') + ';' + str(info.install_dir) + ';')} + $env:PATH\n"
        f"Set-Location -LiteralPath {q(str(workdir))}\n"
        # EVREN anahtarının önüne geçebilecek kimlik değişkenleri bu oturumdan kaldırılır.
        + "".join(f"Remove-Item Env:{name} -ErrorAction SilentlyContinue\n" for name in COMPETING_AUTH_VARS)
        + key_lines
        + env_lines
        + "Clear-Host\n"
        "Write-Host '  ============================================================' -ForegroundColor DarkCyan\n"
        f"Write-Host ('   ' + {q(title)}) -ForegroundColor Cyan\n"
        "Write-Host '   Ne yapmak istediğinizi Türkçe yazıp Enter tuşuna basın.' -ForegroundColor Gray\n"
        f"Write-Host {q('   Oturumu kapatmak için ' + exit_hint + '.')} -ForegroundColor DarkGray\n"
        "Write-Host '  ============================================================' -ForegroundColor DarkCyan\n"
        "Write-Host ''\n"
        f"$toolArgs = @({', '.join(q(arg) for arg in argv[1:])})\n"
        f"& {q(argv[0])} @toolArgs\n"
        "$code = $LASTEXITCODE\n"
        "if ($code -ne 0) {\n"
        "    Write-Host ''\n"
        f"    Write-Host \"  [!] {tool_name} beklenmedik biçimde kapandı (kod: $code).\" -ForegroundColor Yellow\n"
        "    Write-Host '  İnternet bağlantınızı ya da TuranX Code penceresindeki Sorun giderme bölümünü kontrol edin.' -ForegroundColor Gray\n"
        "    [void](Read-Host '  Pencereyi kapatmak için Enter tuşuna basın')\n"
        "}\n"
    )
    script.write_text(ps_body, encoding="utf-8-sig")
    return script


def write_windows_launch_script(
    info: PlatformInfo,
    claude: Path,
    settings: Path,
    workdir: Path,
    title: str,
    initial_prompt: str | None = None,
    permission_mode: str | None = None,
) -> Path:
    """Claude Code için PowerShell başlatıcısı."""
    if permission_mode is not None and permission_mode not in PERMISSION_MODES:
        raise ValueError("Geçersiz izin modu.")
    script = info.config_dir / (f"launch_session_{permission_mode}.ps1" if permission_mode else "launch_session.ps1")
    return _windows_session_script(
        info, [str(claude), *_claude_args(settings, permission_mode, initial_prompt)], workdir, title, script,
        tool_name="Claude Code", exit_hint="/exit yazın",
    )


def open_session(
    info: PlatformInfo,
    argv: list[str],
    workdir: Path,
    title: str,
    script_stem: str,
    *,
    tool_name: str,
    exit_hint: str,
    key_env: str | None = None,
    env: dict[str, str] | None = None,
) -> None:
    """Komutu yeni bir terminal penceresinde açar (Windows, macOS, Linux).

    `key_env` verilirse EVREN anahtarı güvenli kasadan okunup yalnız bu oturumun ortamına konur.
    `env` oturuma eklenecek öteki değişkenlerdir. EVREN anahtarının önüne geçebilecek kimlik
    değişkenleri her durumda kaldırılır.
    """
    workdir.mkdir(parents=True, exist_ok=True)
    info.config_dir.mkdir(parents=True, exist_ok=True)
    if info.key == "windows":
        script = _windows_session_script(
            info, argv, workdir, title, info.config_dir / f"{script_stem}.ps1",
            tool_name=tool_name, exit_hint=exit_hint, key_env=key_env, env=env,
        )
        ps = _ps_exe(info)
        wt = shutil.which("wt.exe")
        if wt:
            subprocess.Popen(
                [wt, "-d", str(workdir), "--title", title, ps, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                cwd=str(workdir),
            )
        else:
            creation = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            subprocess.Popen(
                [ps, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                cwd=str(workdir),
                creationflags=creation,
            )
        return

    # EVREN anahtarının önüne geçebilecek kimlik değişkenleri bu oturumdan kaldırılır.
    prefix = ["env"] + [part for name in COMPETING_AUTH_VARS for part in ("-u", name)]
    prefix += [f"{name}={value}" for name, value in (env or {}).items()]
    cmd = " ".join(shlex.quote(a) for a in prefix + argv)
    key_part = ""
    if key_env:
        # Anahtar yalnız bu oturumun ortamına, güvenli kasadan okunarak konur; diske yazılmaz.
        key_part = (
            f"export {key_env}=\"$({keystore.helper_command(info)})\"; "
            f"[ -n \"${key_env}\" ] || echo 'EVREN anahtarı okunamadı. TuranX Code’da anahtarınızı yeniden ekleyin.'; "
        )
    shell_line = (
        f"cd {shlex.quote(str(workdir))} && "
        f"printf '\\033[36m=== %s ===\\033[0m\\nNe yapmak istediğinizi Türkçe yazıp Enter tuşuna basın.\\n\\n' {shlex.quote(title)} && "
        f"{key_part}{cmd}; rc=$?; if [ $rc -ne 0 ]; then echo ''; echo \"Çıkış kodu: $rc\"; read -r -p 'Kapatmak için Enter...'; fi"
    )

    if info.key == "macos":
        mac_sh = info.config_dir / f"{script_stem}.sh"
        mac_sh.write_text("#!/usr/bin/env bash\n" + shell_line + "\n", encoding="utf-8")
        os.chmod(mac_sh, 0o700)
        escaped_path = str(mac_sh).replace("\\", "\\\\").replace('"', '\\"')
        subprocess.Popen([
            "osascript",
            "-e", f'tell application "Terminal" to do script "bash \\"{escaped_path}\\""',
            "-e", 'tell application "Terminal" to activate',
        ])
        return

    terminal.open_bash_line(shell_line, workdir)


def launch(
    info: PlatformInfo,
    claude: Path,
    settings: Path,
    workdir: Path,
    title: str,
    initial_prompt: str | None = None,
    synced_skills: list[str] | None = None,
    permission_mode: str | None = None,
) -> None:
    """İlk açılış ayarlarını hazırlar ve Claude Code'u yeni bir terminal penceresinde açar."""
    if permission_mode is not None and permission_mode not in PERMISSION_MODES:
        raise ValueError("Geçersiz izin modu.")
    workdir.mkdir(parents=True, exist_ok=True)
    prepare_claude_onboarding(info, workdir)
    ensure_workspace_guide(workdir, synced_skills)
    stem = f"launch_session_{permission_mode}" if permission_mode else "launch_session"
    open_session(
        info, [str(claude), *_claude_args(settings, permission_mode, initial_prompt)], workdir, title, stem,
        tool_name="Claude Code", exit_hint="/exit yazın",
    )


def installed_claude_version(info: PlatformInfo, claude: Path | None) -> str | None:
    if claude is None:
        return None
    try:
        result = subprocess.run(
            [str(claude), "--version"], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=5,
            creationflags=no_window_flags() if info.key == "windows" else 0,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.match(r"\s*(\d+\.\d+\.\d+(?:[-+][\w.-]+)?)", result.stdout)
    return match.group(1) if result.returncode == 0 and match else None


def doctor(info: PlatformInfo) -> list[tuple[bool, str]]:
    """Kurulum sağlık kontrolü."""
    res: list[tuple[bool, str]] = []
    res.append((info.is_64bit_os, f"64 bit işletim sistemi ({info.label}, {info.native_arch})"))
    c = find_claude(info)
    res.append((bool(c), f"Claude Code: {c or 'bulunamadı'}"))
    res.append(((info.config_dir / "settings.json").is_file(), "EVREN bağlantı ayarları yerinde"))
    res.append((keystore.read_key(info) is not None, "Kayıtlı EVREN anahtarı okunuyor"))
    conflicts = competing_credentials(info)
    res.append((not conflicts, conflicts[0] if conflicts else "EVREN anahtarının önüne geçen başka bir Claude girişi yok"))
    skill_ok = (ai_ecosystem.claude_skill_dir(info) / "evren-llm-api" / "SKILL.md").is_file()
    res.append((skill_ok, "EVREN becerisi (evren-llm-api) kurulu"))
    if info.key == "windows":
        gb = pi.find_git_bash(info)
        res.append((True, f"Kabuk modu: {'Git Bash (' + str(gb) + ')' if gb else 'Windows PowerShell'}"))
    return res
