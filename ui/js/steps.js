// Adımlar arasında geçiş, sol yörünge rayı ve karşılama ekranı.

import { $, state } from "./core.js";
import { checkWelcomeNetwork } from "./welcome-network.js";
import { refreshQuota, stopQuotaTimers } from "./quota.js";

const LAST_STEP = 5;

export function setWelcomeView(showSystem) {
  $("welcomeIntro").hidden = showSystem;
  $("welcomeSystem").hidden = !showSystem;
  $("btnBackToIntro").hidden = !showSystem;
  $("btnReviewSystem").hidden = showSystem;
  $("btnStartSetup").hidden = !showSystem;
}

export function setStep(n, showSystem = false) {
  const previous = state.step;
  const ready = Boolean(state.app?.ready);
  state.step = n;
  $("startupStatus").hidden = true;
  if (n > state.maxReachedStep) state.maxReachedStep = n;
  if (previous === LAST_STEP && n !== LAST_STEP) stopQuotaTimers();

  for (let i = 1; i <= LAST_STEP; i++) {
    const panel = $(`step-${i}`);
    if (panel) panel.hidden = i !== n;
  }
  if (n === 1) setWelcomeView(showSystem);
  $("stepList").hidden = ready;
  $("btnOpenExpert").hidden = ready;
  $("btnOpenAccount").hidden = !ready;
  const session = $("btnOpenSession");
  session.hidden = !ready;
  if (ready && n === LAST_STEP) session.setAttribute("aria-current", "page");
  else session.removeAttribute("aria-current");
  $("btnBackTo3").textContent = ready ? "Modellere dön" : "Geri";

  // Yörünge çizgisi bulunulan adıma kadar dolar.
  $("stepList").style.setProperty("--orbit-progress", String((n - 1) / (LAST_STEP - 1)));
  document.querySelectorAll(".step-item").forEach((li) => {
    const s = Number(li.dataset.step);
    const canJump = s !== 2 && (s <= state.maxReachedStep || (ready && s >= 4));
    li.classList.toggle("active", s === n);
    li.classList.toggle("done", s < n || (ready && s < LAST_STEP));
    li.classList.toggle("clickable", canJump);
    li.tabIndex = canJump ? 0 : -1;
    li.setAttribute("role", "button");
    li.setAttribute("aria-disabled", String(!canJump));
    if (s === n) li.setAttribute("aria-current", "step");
    else li.removeAttribute("aria-current");
  });

  const panel = $(`step-${n}`);
  panel?.querySelector(".panel-body")?.scrollTo({ top: 0 });
  if (n === LAST_STEP && previous !== LAST_STEP) refreshQuota();
}

export function updateRailSkillPill(eco) {
  const count = eco?.total_skills || 0;
  $("skillCountPill").textContent = count > 0 ? `${count} beceri` : "Hazır";
}

const ANTHROPIC_NOTICE_TEXT = {
  subscription: "Açık Anthropic oturumu varken EVREN anahtarıyla Claude Code oturumu birlikte çalışmıyor. Kurulumdan sonra Kod asistanı olarak Codex CLI ya da OpenCode’u seçmeniz daha iyi olur; ikisi de aynı EVREN anahtarıyla çalışır.",
  api_key: "Claude Code’a Anthropic Console anahtarıyla girmişsiniz. Bu kayıt EVREN anahtarının önüne geçiyor. Kurulumdan sonra Kod asistanı olarak Codex CLI ya da OpenCode’u kullanmanız daha iyi olur; ikisi de aynı EVREN anahtarıyla çalışır.",
};

export function renderAnthropicNotice() {
  const kind = state.app?.claude_anthropic_account;
  const text = ANTHROPIC_NOTICE_TEXT[kind] || "";
  for (const id of ["welcomeAnthropicNotice", "installAnthropicNotice", "agentAnthropicNotice"]) {
    const box = $(id);
    if (!box) continue;
    box.hidden = !text;
    if (text) {
      const p = box.querySelector("[data-anthropic-text]");
      if (p) p.textContent = text;
    }
  }
}

export function renderWelcome() {
  const a = state.app;
  if (!a) return;
  renderAnthropicNotice();
  $("welcomeOs").textContent = a.os_label;
  $("welcomeArch").textContent = `${a.native_arch || a.arch} (${a.is_64bit_os ? "64" : "32"} bit)`;
  $("welcomeBuildRow").hidden = !a.system_build;
  $("welcomeBuildLabel").textContent = a.os_key === "windows" ? "Sistem derlemesi" : "Çekirdek sürümü";
  $("welcomeBuild").textContent = a.system_build || "";
  $("welcomeClaude").textContent = a.claude_installed
    ? (a.claude_version ? `${a.claude_version} kurulu` : "Kurulu ve hazır")
    : "Henüz kurulu değil";
  const totalSkills = a.ecosystem?.total_skills || 0;
  const roots = a.ecosystem?.discovered_roots?.length || 0;
  $("welcomeSkills").textContent = totalSkills > 0
    ? `${totalSkills} beceri hazır`
    : (roots > 0 ? `${roots} mevcut AI beceri klasörü bulundu, eşitlenecek` : "EVREN becerisi yüklenecek");

  const is32 = a.is_64bit_os === false;
  $("warn32Bit").hidden = !is32;
  $("btnStartSetup").disabled = is32;
}

export function bindSteps() {
  const jump = (li) => {
    if (li.classList.contains("clickable")) setStep(Number(li.dataset.step));
  };
  $("btnOpenSession").addEventListener("click", () => setStep(LAST_STEP));
  document.querySelectorAll(".step-item").forEach((li) => {
    li.addEventListener("click", () => jump(li));
    li.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        jump(li);
      }
    });
  });
  $("btnReviewSystem").addEventListener("click", () => {
    setWelcomeView(true);
    checkWelcomeNetwork();
    $("welcomeSystemTitle").focus();
  });
  $("btnBackToIntro").addEventListener("click", () => {
    setWelcomeView(false);
    $("welcomeIntroTitle").focus();
  });
}
