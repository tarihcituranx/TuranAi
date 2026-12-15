"""İşletim sisteminin pano ve klasör seçme pencereleri."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .. import keystore
from ..platform_info import PlatformInfo, no_window_flags


def read_clipboard(info: PlatformInfo) -> str:
    """Panodaki metni anahtar olarak temizleyip döndürür; okunamazsa boş metin."""
    try:
        if info.key == "windows":
            ps = str(info.powershell_exe or "powershell.exe")
            proc = subprocess.run(
                [ps, "-NoProfile", "-NonInteractive", "-Command",
                 "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=6, creationflags=no_window_flags(),
            )
            return keystore.clean_key(proc.stdout) if proc.returncode == 0 else ""
        if info.key == "macos":
            proc = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=5)
            return keystore.clean_key(proc.stdout) if proc.returncode == 0 else ""
        for cmd in (["wl-paste", "-n"], ["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"]):
            if shutil.which(cmd[0]):
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if proc.returncode == 0 and proc.stdout:
                    return keystore.clean_key(proc.stdout)
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def pick_folder(info: PlatformInfo, window: Any, initial: Path, title: str) -> str | None:
    """Klasör seçtirir; vazgeçilirse `None` döner."""
    if window is not None:
        try:
            import webview

            chosen = window.create_file_dialog(webview.FOLDER_DIALOG, directory=str(initial))
            if chosen:
                return str(chosen[0] if isinstance(chosen, (list, tuple)) else chosen)
            return None
        except Exception:
            pass  # pywebview penceresi yoksa sistem penceresine düş.

    try:
        if info.key == "windows":
            return _pick_windows(info, initial, title)
        if info.key == "macos":
            proc = subprocess.run(
                ["osascript", "-e", f"POSIX path of (choose folder with prompt {json.dumps(title, ensure_ascii=False)})"],
                capture_output=True, text=True, timeout=120,
            )
            return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
        for cmd in (
            ["zenity", "--file-selection", "--directory", f"--title={title}", f"--filename={initial}/"],
            ["kdialog", "--title", title, "--getexistingdirectory", str(initial)],
        ):
            if shutil.which(cmd[0]):
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if proc.returncode == 0 and proc.stdout.strip():
                    return proc.stdout.strip()
                return None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _pick_windows(info: PlatformInfo, initial: Path, title: str) -> str | None:
    ps = str(info.powershell_exe or "powershell.exe")
    q = keystore.ps_single_quote
    script = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        f"$d.Description = {q(title)}; "
        "$d.ShowNewFolderButton = $true; "
        f"$d.SelectedPath = {q(str(initial))}; "
        "if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.SelectedPath) }"
    )
    proc = subprocess.run(
        [ps, "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, creationflags=no_window_flags(),
    )
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
