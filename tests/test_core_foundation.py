from __future__ import annotations

import io
import os
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import pytest

from core import evren_api, keystore
from core import platform_info as pi


def test_wow64_windows_detection_and_paths(tmp_path: Path):
    fake_home = tmp_path / "Çağrı O'Neil"
    fake_home.mkdir()
    appdata = fake_home / "AppData" / "Roaming"
    local = fake_home / "AppData" / "Local"
    sysroot = tmp_path / "Windows"
    sysnative_ps = sysroot / "Sysnative" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    sysnative_ps.parent.mkdir(parents=True)
    sysnative_ps.write_text("", encoding="utf-8")

    env = {
        "APPDATA": str(appdata),
        "LOCALAPPDATA": str(local),
        "SystemRoot": str(sysroot),
        "PROCESSOR_ARCHITECTURE": "x86",
        "PROCESSOR_ARCHITEW6432": "AMD64",
    }
    with mock.patch("platform.system", return_value="Windows"), \
         mock.patch("platform.release", return_value="11"), \
         mock.patch("platform.machine", return_value="x86"), \
         mock.patch("pathlib.Path.home", return_value=fake_home), \
         mock.patch.dict(os.environ, env, clear=False):
        info = pi.detect()

    assert info.key == "windows"
    assert info.is_64bit_os is True
    assert info.native_arch == "x64"
    assert info.claude_platform == "win32-x64"
    assert info.install_dir == local / "Programs" / "EvrenCode"
    assert info.installed_exe == local / "Programs" / "EvrenCode" / "TuranXCode.exe"
    assert info.legacy_installed_exe == local / "Programs" / "EvrenCode" / "EvrenCode.exe"
    assert info.powershell_exe == sysnative_ps


def test_windows_32bit_os_detected(tmp_path: Path):
    env = {
        "PROCESSOR_ARCHITECTURE": "x86",
        "PROCESSOR_ARCHITEW6432": "",
    }
    with mock.patch("platform.system", return_value="Windows"), \
         mock.patch("platform.release", return_value="10"), \
         mock.patch("platform.machine", return_value="x86"), \
         mock.patch("pathlib.Path.home", return_value=tmp_path), \
         mock.patch.dict(os.environ, env, clear=False):
        info = pi.detect()

    assert info.is_64bit_os is False
    assert info.claude_platform is None


def test_windows_keystore_uses_read_key_script_with_tricky_username(tmp_path: Path):
    cfg = tmp_path / "Çağrı O'Neil" / "AppData" / "Roaming" / "EvrenCode"
    ps_bin = Path("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
    info = pi.PlatformInfo(
        key="windows",
        label="Windows 11",
        arch="AMD64",
        native_arch="x64",
        is_64bit_os=True,
        home=tmp_path / "Çağrı O'Neil",
        config_dir=cfg,
        cache_dir=tmp_path / "cache",
        install_dir=tmp_path / "install",
        claude_dirs=(),
        powershell_exe=ps_bin,
    )
    secret = "evren_llm_super_secret_token_123456"

    with mock.patch("subprocess.run") as mrun, \
         mock.patch("core.keystore._try_keyring", return_value=True):
        mrun.return_value = mock.Mock(returncode=0, stdout="", stderr="")
        method = keystore.save_key(info, secret)

    assert "DPAPI" in method
    script_file = cfg / "read_key.ps1"
    assert script_file.is_file()
    script_body = script_file.read_text(encoding="utf-8")
    # Secret must NEVER appear inside read_key.ps1!
    assert secret not in script_body
    # Single quote in Çağrı O'Neil must be properly doubled in PowerShell single-quoted string
    assert "O''Neil" in script_body

    cmd = keystore.helper_command(info)
    assert "-File" in cmd
    assert str(script_file) in cmd
    assert secret not in cmd


def test_linux_helper_command_has_python_keyring_fallback(tmp_path: Path):
    info = pi.PlatformInfo(
        key="linux",
        label="Linux",
        arch="x86_64",
        native_arch="x64",
        is_64bit_os=True,
        home=tmp_path,
        config_dir=tmp_path / ".config" / "evren-code",
        cache_dir=tmp_path / ".cache" / "evren-code",
        install_dir=tmp_path / ".local" / "share" / "evren-code",
        claude_dirs=(),
    )
    cmd = keystore.helper_command(info)
    assert "secret-tool" in cmd
    assert "keyring" in cmd


def test_embedded_api_cli_catalog_and_accept_terms_guard(tmp_path: Path):
    info = pi.detect()
    fake_models = {
        "data": [
            {
                "id": "deepseek-v4.1-flash",
                "task": "chat",
                "modalities": ["text"],
                "context_length": 131072,
                "default_max_output_tokens": 8192,
                "capabilities": {"tools": True, "thinking": True},
                "pricing": {
                    "prompt_token_price": 0.000001,
                    "completion_token_price": 0.000002,
                    "peak": {"active_now": False},
                },
            }
        ]
    }
    secret = "evren_llm_test_secret_987654321"
    with mock.patch("core.keystore.read_key", return_value=secret), \
         mock.patch("core.evren_api.call") as mcall:
        mcall.return_value = evren_api.ApiResult(200, fake_models)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = evren_api.run_cli(["catalog"], info)

    out = buf.getvalue()
    assert rc == 0
    assert "deepseek-v4.1-flash" in out
    assert secret not in out

    # accept-terms without explicit confirmation flag must fail and NOT call API
    with mock.patch("core.keystore.read_key", return_value=secret), \
         mock.patch("core.evren_api.call") as mcall2:
        rc2 = evren_api.run_cli(["accept-terms", "--version", "2"], info)
        assert rc2 == 1
        mcall2.assert_not_called()
