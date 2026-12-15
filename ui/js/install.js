// Adım 2: Claude Code kurulumu ve ilerleme göstergesi.

import { $, api, errorText, pollJob, showFeedback, state } from "./core.js";
import { renderWelcome, setStep, updateRailSkillPill } from "./steps.js";

function updateInstallProgress(pct, stage) {
  $("installStageText").textContent = stage;
  $("installPctText").textContent = `${pct}%`;
  $("installProgressFill").style.width = `${pct}%`;
  $("installProgressBar").setAttribute("aria-valuenow", String(pct));
  $("msClaude").className = `milestone ${pct >= 90 ? "done" : "active"}`;
  $("msSkills").className = `milestone ${pct >= 100 ? "done" : (pct >= 90 ? "active" : "")}`;
  $("msShortcuts").className = `milestone ${pct >= 100 ? "done" : (pct >= 88 ? "active" : "")}`;
}

function showLogs(job) {
  if (!job.logs?.length) return;
  const box = $("installLogBox");
  const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 24;
  box.textContent = job.logs.join("\n");
  // Kullanıcı yukarı kaydırıp okuyorsa günlük onu aşağı çekmez.
  if (atBottom) box.scrollTop = box.scrollHeight;
}

let running = false;

export async function runInstallStep() {
  if (running) return;
  running = true;
  setStep(2);
  showFeedback("installFeedback", "");
  $("btnRetryInstall").hidden = true;
  $("btnAfterInstall").disabled = true;
  $("installLogBox").textContent = "";
  updateInstallProgress(2, "Kurulum başlatılıyor...");

  try {
    const { job_id: jobId } = await api("/api/start-install", "POST", {});
    const job = await pollJob(jobId, (update) => {
      updateInstallProgress(update.percent, update.stage);
      showLogs(update);
    }, 350);
    if (job.status === "error") {
      showFeedback("installFeedback", job.error || "Kurulum tamamlanamadı.", true);
      $("installLogDetails").open = true;
      $("btnRetryInstall").hidden = false;
      return;
    }
    state.app = await api("/api/state");
    updateRailSkillPill(state.app.ecosystem);
    renderWelcome();
    const imported = job.result?.imported_skills > 0 ? ` (${job.result.imported_skills} mevcut beceri bağlandı)` : "";
    showFeedback("installFeedback", `Kurulum tamamlandı${imported}. Devam edebilirsiniz.`);
    $("btnAfterInstall").disabled = false;
    $("btnAfterInstall").focus();
  } catch (err) {
    showFeedback("installFeedback", `Kurulum izlenemedi: ${errorText(err)}`, true);
    $("btnRetryInstall").hidden = false;
  } finally {
    running = false;
  }
}

export function bindInstall() {
  $("btnStartSetup").addEventListener("click", runInstallStep);
  $("btnRetryInstall").addEventListener("click", runInstallStep);
  $("btnAfterInstall").addEventListener("click", () => setStep(3));
}
