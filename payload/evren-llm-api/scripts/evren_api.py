#!/usr/bin/env python3
"""Small EVREN API client that obtains credentials from a local keyring/env."""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://evren-llmapi.ssyz.org.tr/v1"
KEYRING_SERVICE = "evren_llm"
KEYRING_USERNAME = "api_key"


def get_key():
    key = None
    try:
        import keyring

        key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
    except Exception:
        pass

    if not key and sys.platform == "win32":
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~\\AppData\\Roaming")
        reader = os.path.join(appdata, "EvrenCode", "read_key.ps1")
        if os.path.isfile(reader):
            try:
                import subprocess

                out = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", reader],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=15,
                )
                if out.returncode == 0 and out.stdout.strip():
                    key = out.stdout.strip()
            except Exception:
                pass

    if not key and sys.platform != "win32":
        cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        kfile = os.path.join(cfg, "evren-code", "key.txt")
        if os.path.isfile(kfile):
            try:
                with open(kfile, encoding="utf-8") as fh:
                    key = fh.read().strip()
            except OSError:
                pass

    key = key or os.environ.get("EVREN_API_KEY")
    if not key:
        raise RuntimeError(
            "EVREN key not found. Run the TuranX Code setup wizard to store it securely, "
            "add service evren_llm / username api_key to OS keyring, or set EVREN_API_KEY."
        )
    return key


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Do not follow redirects, so the API key is never sent to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def request(path, method="GET", payload=None):
    headers = {"X-API-Key": get_key(), "Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=45) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except ValueError:
            body = {"message": raw[:2000]}
        return exc.code, body


def print_result(status, data):
    print("HTTP", status)
    print(json.dumps(data, ensure_ascii=False, indent=2))


def print_catalog(data):
    """One line per model, with the fields needed to pick one by task."""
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
            f"{m.get('id',''):<26} {str(m.get('task') or '-'):<10} "
            f"{','.join(m.get('modalities') or ['-']):<12} "
            f"{(str(ctx) if ctx else '-'):>9} {(str(out) if out else '-'):>9} "
            f"{str(bool(cap.get('tools'))):>5} {str(bool(cap.get('thinking'))):>6} "
            f"{str(peak):>9} {str(p.get('free_until')):>10}"
        )
    print("\nFiyat (1M token, CR):")
    for m in rows:
        p = m.get("pricing") or {}
        pp, cp, rp = (
            p.get("prompt_token_price"),
            p.get("completion_token_price"),
            p.get("reasoning_token_price"),
        )
        fmt = lambda v: "-" if v is None else f"{v * 1_000_000:.2f}"
        print(f"  {m.get('id',''):<26} girdi={fmt(pp)}  çıktı={fmt(cp)}  düşünme={fmt(rp)}")


def env_doctor():
    """Cross-platform health check for the skill (no secrets printed)."""
    import platform
    import shutil
    import subprocess

    results = []

    def add(level, name, detail):
        results.append((level, name, detail))

    add("OK", "İşletim sistemi", f"{platform.system()} {platform.release()}")
    py = platform.python_version()
    add("OK" if sys.version_info >= (3, 9) else "FAIL", "Python", py + (" (>=3.9 gerekli)" if sys.version_info < (3, 9) else ""))

    key_ok = False
    try:
        import keyring  # noqa: F401

        try:
            key_ok = bool(keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME))
        except Exception as exc:
            add("WARN", "Keyring", f"okunamadı: {type(exc).__name__} (kilitli olabilir)")
        else:
            add("OK" if key_ok else "FAIL", "Keyring anahtarı", "bulundu" if key_ok else "yok (evren_llm/api_key ekle)")
    except ImportError:
        add("WARN", "Keyring", "python-keyring kurulu değil; EVREN_API_KEY kullanılabilir")

    env_key = bool(os.environ.get("EVREN_API_KEY"))
    if not key_ok and not env_key:
        add("FAIL", "Anahtar", "ne keyring ne EVREN_API_KEY var")
    elif env_key and not key_ok:
        add("OK", "Anahtar", "EVREN_API_KEY ortam değişkeninden")

    try:
        status, data = request("/quota")
        if status == 200:
            add("OK", "Ağ / kota", f"HTTP 200, günlük kalan: {data.get('daily_remaining_tokens')}")
        elif status == 401:
            add("FAIL", "Ağ / kota", "HTTP 401 anahtar geçersiz")
        else:
            add("WARN", "Ağ / kota", f"HTTP {status}")
    except Exception as exc:
        add("FAIL", "Ağ / kota", f"{type(exc).__name__}: {exc}")

    claude_bin = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if claude_bin:
        try:
            ver = subprocess.run([claude_bin, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
            add("OK", "claude CLI", f"{claude_bin} -> {ver}")
        except Exception as exc:
            add("WARN", "claude CLI", f"{claude_bin} çalıştırılamadı: {exc}")
    else:
        add("WARN", "claude CLI", "PATH'te yok; aylık otomatik güncelleme atlanır")

    skill_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("SKILL.md", "scripts/evren_api.py", "scripts/refresh_docs.py",
                 "references/model-selection.md", "references/errors.md"):
        path = os.path.join(skill_dir, name)
        add("OK" if os.path.isfile(path) else "FAIL", f"dosya: {name}", "var" if os.path.isfile(path) else "EKSİK")
    snap = os.path.join(skill_dir, "docs", "openapi.snapshot.json")
    add("OK" if os.path.isfile(snap) else "WARN", "OpenAPI snapshot", "var" if os.path.isfile(snap) else "yok (ilk çalıştırmada oluşur)")

    icon = {"OK": "✅", "WARN": "⚠️", "FAIL": "❌"}
    for level, name, detail in results:
        print(f"{icon[level]} {name:<24} {detail}")
    fails = sum(1 for r in results if r[0] == "FAIL")
    print(f"\nSonuç: {len(results) - fails}/{len(results)} sorunsuz.")
    return 0 if fails == 0 else 1


def main():
    parser = argparse.ArgumentParser(description="EVREN LLM API helper")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("overview", help="Fetch live quota and assigned models")
    sub.add_parser("models", help="Fetch assigned models")
    sub.add_parser(
        "catalog",
        help="Compact table of assigned models for choosing one by task",
    )
    sub.add_parser("doctor", help="Cross-platform health check for this skill")
    model = sub.add_parser("model", help="Fetch one model's details")
    model.add_argument("--model-id", required=True)
    quota = sub.add_parser("quota", help="Fetch current account quota")
    quota.add_argument(
        "--model",
        default=None,
        help="Also report your concurrency share on this model",
    )
    sub.add_parser("terms-status", help="Check accepted terms version")
    sub.add_parser("terms-text", help="Read the current terms text")
    accept = sub.add_parser("accept-terms", help="Accept terms after user approval")
    accept.add_argument("--version", required=True, type=int)
    accept.add_argument(
        "--i-have-read-and-accept",
        action="store_true",
        help="Confirm the user reviewed the full terms and explicitly approved them",
    )
    chat = sub.add_parser("chat", help="Send a chat completion")
    chat.add_argument("--model", required=True)
    chat.add_argument("--prompt", required=True)
    chat.add_argument("--max-tokens", type=int, default=2048)
    args = parser.parse_args()

    try:
        if args.command == "doctor":
            return env_doctor()
        if args.command == "overview":
            for path in ("/quota", "/models"):
                status, data = request(path)
                print("\n" + path)
                print_result(status, data)
                if status >= 400:
                    return 1
            return 0
        if args.command == "models":
            status, data = request("/models")
        elif args.command == "catalog":
            status, data = request("/models")
            if status == 200:
                print_catalog(data)
                return 0
        elif args.command == "model":
            status, data = request(
                "/models/" + urllib.parse.quote(args.model_id, safe="")
            )
        elif args.command == "quota":
            path = "/quota"
            if args.model:
                path += "?model=" + urllib.parse.quote(args.model, safe="")
            status, data = request(path)
        elif args.command == "terms-status":
            status, data = request("/terms/status")
        elif args.command == "terms-text":
            status, data = request("/terms/text")
        elif args.command == "accept-terms":
            if not args.i_have_read_and_accept:
                raise RuntimeError(
                    "Read the full terms and get explicit user approval first; "
                    "then pass --i-have-read-and-accept."
                )
            status, data = request(
                "/terms/accept", "POST", {"version": args.version}
            )
        else:
            status, data = request(
                "/chat/completions",
                "POST",
                {
                    "model": args.model,
                    "messages": [{"role": "user", "content": args.prompt}],
                    "max_tokens": args.max_tokens,
                },
            )
        print_result(status, data)
        return 0 if status < 400 else 1
    except Exception as exc:
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
