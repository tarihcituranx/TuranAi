"""Kurulum, beceri eşitleme, sorun giderme ve geliştirici araçları uç noktaları."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ... import ai_ecosystem, bootstrap, claude_setup, network_check
from ... import platform_info as pi
from .. import validate
from ..jobs import Log, Progress
from ..routes import Response, error, router

if TYPE_CHECKING:
    from ...ui_server import EvrenUiServer


def tools_payload(info: pi.PlatformInfo) -> list[dict]:
    return [
        {"id": t.id, "label": t.label, "installed": t.installed, "version": t.version, "winget_id": t.winget_id}
        for t in bootstrap.detect_dev_tools(info)
    ]


@router.post("/api/start-install")
def start_install(server: "EvrenUiServer", payload: dict) -> Response:
    def work(log: Log, progress: Progress) -> dict:
        progress(3, "Sistem ve mevcut kurulum kontrol ediliyor...")
        claude_path = claude_setup.install_claude(server.info, log=log, progress=progress)
        progress(92, "Ortak beceri kütüphanesi eşitleniyor...")
        log("EVREN becerisi ve bilgisayardaki ortak beceriler eşitleniyor...")
        report = server.ecosystem_report(force_sync=True)
        if report.imported_skills:
            log(f"{len(report.imported_skills)} mevcut beceri TuranX Code'a bağlandı.")
        log(f"Toplam aktif beceri sayısı: {len(report.all_claude_skills)}")
        progress(100, "Kurulum tamamlandı")
        return {
            "claude_path": str(claude_path),
            "total_skills": len(report.all_claude_skills),
            "imported_skills": len(report.imported_skills),
        }

    return 200, {"job_id": server.jobs.spawn(work)}


@router.post("/api/sync-skills")
def sync_skills(server: "EvrenUiServer", payload: dict) -> Response:
    return 200, {"status": "ok", "ecosystem": server.ecosystem(force_sync=True)}


@router.post("/api/doctor")
def doctor(server: "EvrenUiServer", payload: dict) -> Response:
    checks = [{"ok": ok, "text": text} for ok, text in claude_setup.doctor(server.info)]
    return 200, {"status": "ok", "checks": checks, "dev_tools": tools_payload(server.info), "ecosystem": server.ecosystem()}


@router.post("/api/network-quick")
def network_quick(server: "EvrenUiServer", payload: dict) -> Response:
    return 200, {"status": "ok", "checks": network_check.quick()}


@router.post("/api/network-check")
def network(server: "EvrenUiServer", payload: dict) -> Response:
    return 200, {"status": "ok", "checks": network_check.run()}


@router.post("/api/install-tools")
def install_tools(server: "EvrenUiServer", payload: dict) -> Response:
    mode = payload.get("mode") or "auto"
    if mode not in ("auto", "cli", "evren"):
        return error("Geçersiz kurulum yöntemi.")
    workdir = validate.workdir(payload.get("workdir"), server.workdir)
    if workdir is None:
        return error("Çalışma klasörü geçersiz. Var olan bir klasör seçin.")
    server.workdir = workdir
    info = server.info
    tools_now = bootstrap.detect_dev_tools(info)

    if mode == "auto":
        known = {t.id for t in tools_now}
        requested = payload.get("tools")
        if requested is None:
            wanted = [t.id for t in tools_now if not t.installed]
        else:
            wanted = validate.string_list(requested)
            if wanted is None or not set(wanted) <= known:
                return error("Kurulacak araç listesi geçersiz.")

        def work(log: Log, progress: Progress) -> dict:
            outcomes = bootstrap.install_missing_tools(info, wanted, log=log, progress=progress)
            return {"outcomes": outcomes, "dev_tools": tools_payload(info)}

        return 200, {"status": "job", "job_id": server.jobs.spawn(work)}

    report = server.ecosystem_report()
    clis = ai_ecosystem.detect_ai_clis(info)
    md_path = bootstrap.write_bootstrap_md(info, workdir, report, tools_now, clis)

    if mode == "cli":
        cli_id = payload.get("cli_id") or ""
        chosen = next((c for c in clis if c.id == cli_id and c.installed), None)
        if not chosen:
            return error("Seçilen yapay zekâ aracı bu bilgisayarda bulunamadı.")
        bootstrap.launch_external_ai_bootstrap(info, chosen, workdir, md_path)
        return 200, {"status": "launched", "message": f"{chosen.name} yeni bir pencerede açıldı ve eksik araçları kuruyor."}

    claude_bin = pi.find_claude(info)
    if not claude_bin:
        return error("Önce Claude Code kurulum adımını tamamlayın.")
    model = server.pick_model(payload.get("model_id"))
    if not model:
        return error("Önce EVREN anahtarınızı ekleyip bir model seçin.")
    claude_setup.launch(
        info, claude_bin, claude_setup.build_settings(info, model), workdir,
        f"TuranX Code — Ortam Kurulumu ({model['id']})",
        initial_prompt=bootstrap.build_evren_bootstrap_prompt(md_path),
        synced_skills=report.all_claude_skills,
    )
    return 200, {"status": "launched", "message": "Claude Code yeni bir pencerede açıldı ve eksik araçları kuruyor."}
