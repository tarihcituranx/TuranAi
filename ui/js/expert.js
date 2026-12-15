// Uzman çekmecesi (beceriler, geliştirici araçları, diğer AI araçları) ve Sorun giderme.

import { $, api, errorText, pollJob, showFeedback, state, withBusy } from "./core.js";
import { bindChoiceMenu, selectChoice } from "./choice-menu.js";
import { closeAllDrawers, openDrawer } from "./drawers.js";
import { loadErrorLog } from "./error-log.js";
import { collator } from "./format.js";
import { updateRailSkillPill } from "./steps.js";

const make = (tag, className, text) => {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text != null) el.textContent = text;
  return el;
};

function renderSkills(eco) {
  const summary = $("ecoSummaryBox");
  const first = make("div");
  first.append(make("strong", null, `${eco.total_skills || 0} beceri`), " TuranX Code'da kullanılabilir.");
  summary.replaceChildren(first);
  if (eco.shared_hub) summary.append(make("div", "u-mt-1 selectable", `Ortak klasör: ${eco.shared_hub}`));

  const skills = [...(eco.skills || [])].sort((a, b) => collator.compare(a.name, b.name));
  const rows = skills.map((skill) => {
    const row = make("li");
    const header = make("div");
    const category = make("span", "badge", skill.category || "Kategorisiz");
    if (skill.inferred_category) category.title = "Kategori beceri adından tahmin edildi";
    header.append(make("strong", null, skill.name), category);
    row.append(header);
    if (skill.description) row.append(make("p", null, skill.description));
    return row;
  });
  $("skillList").replaceChildren(...(rows.length ? rows : [make("li", null, "Bu bilgisayarda beceri bulunamadı.")]));
}

function renderTools(tools) {
  $("devToolsList").replaceChildren(...tools.map((tool) => {
    const row = make("div", "tool-item");
    const label = make("label");
    const check = make("input", "dev-tool-check");
    check.type = "checkbox";
    check.value = tool.id;
    check.checked = !tool.installed;
    check.disabled = tool.installed;
    label.append(check, make("span", null, tool.label));
    const badge = make("span", `badge ${tool.installed ? "text-ok" : "text-warn"}`,
      tool.installed ? `Kurulu (${tool.version || "hazır"})` : "Kurulu değil");
    row.append(label, badge);
    return row;
  }));
}

function renderExternalClis(eco) {
  const clis = (eco.clis || []).filter((cli) => cli.installed && cli.id !== "claude");
  const menu = $("externalCliSelect");
  const options = clis.map((cli) => {
    const option = make("button", null, cli.name);
    option.type = "button";
    option.dataset.choice = cli.id;
    if (cli.path) option.title = cli.path;
    return option;
  });
  $("externalCliOptions").replaceChildren(...options);
  selectChoice(menu, options.find((option) => option.dataset.choice === menu.dataset.value) || options[0]);
  menu.open = false;
  $("externalCliBox").hidden = !options.length;
}

export function renderExpertDrawer() {
  if (!state.app) return;
  const eco = state.app.ecosystem || {};
  renderSkills(eco);
  renderTools(state.app.dev_tools || []);
  renderExternalClis(eco);
}

async function triggerToolInstall(mode, button) {
  showFeedback("expertFeedback", "");
  const chosen = [...document.querySelectorAll(".dev-tool-check:checked")].map((el) => el.value);
  if (mode === "auto" && !chosen.length) {
    showFeedback("expertFeedback", "Kurulacak araç seçilmedi. Seçili araçların hepsi zaten kurulu.");
    return;
  }
  await withBusy(button, async () => {
    try {
      const res = await api("/api/install-tools", "POST", {
        mode,
        tools: chosen,
        workdir: $("workdirInput").value.trim() || state.app?.workdir,
        model_id: state.selectedModelId,
        cli_id: $("externalCliSelect").dataset.value || "",
      });
      if (res.status === "error") {
        showFeedback("expertFeedback", res.message, true);
        return;
      }
      if (res.status === "launched") {
        showFeedback("expertFeedback", res.message);
        return;
      }
      $("toolsJobCard").hidden = false;
      $("toolsLogBox").textContent = "";
      const job = await pollJob(res.job_id, (update) => {
        $("toolsStageText").textContent = update.stage;
        $("toolsPctText").textContent = `${update.percent}%`;
        $("toolsProgressFill").style.width = `${update.percent}%`;
        if (update.logs) {
          $("toolsLogBox").textContent = update.logs.join("\n");
          $("toolsLogBox").scrollTop = $("toolsLogBox").scrollHeight;
        }
      }, 500);
      if (job.status === "error") {
        showFeedback("expertFeedback", job.error || "Araçlar kurulamadı.", true);
        return;
      }
      if (job.result?.dev_tools && state.app) {
        state.app.dev_tools = job.result.dev_tools;
        renderExpertDrawer();
      }
      showFeedback("expertFeedback", "Araç kurulumu bitti.");
    } catch (err) {
      showFeedback("expertFeedback", errorText(err), true);
    }
  });
}

const clock = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

function stamp() {
  $("doctorCheckedAt").textContent = `Son kontrol: ${clock.format(new Date())}`;
}

const NET_BADGE = { ok: ["✓", "ok", "Sorun yok"], warn: ["!", "warn", "Dikkat"], fail: ["✗", "fail", "Sorun var"] };

async function runNetworkCheck() {
  const list = $("networkList");
  await withBusy($("btnNetworkCheck"), async () => {
    list.replaceChildren(make("li", "doctor-item", "Ağ test ediliyor, birkaç saniye sürebilir…"));
    try {
      const res = await api("/api/network-check", "POST", {});
      list.replaceChildren(...(res.checks || []).map((check) => {
        const [mark, cls, label] = NET_BADGE[check.status] || NET_BADGE.warn;
        const item = make("li", "doctor-item");
        const badge = make("span", `doc-badge ${cls}`, mark);
        badge.setAttribute("aria-label", label);
        const body = make("span", "doctor-body");
        body.append(make("strong", null, check.name), make("span", "selectable", check.text));
        if (check.detail) body.append(make("span", "doctor-detail selectable", check.detail));
        item.append(badge, body);
        return item;
      }));
      stamp();
    } catch (err) {
      list.replaceChildren(make("li", "doctor-item", `Ağ testi yapılamadı: ${errorText(err)}`));
    }
  }, "Test ediliyor…");
}

async function refreshDoctor() {
  const list = $("doctorList");
  const button = $("btnRefreshDoctor");
  button.disabled = true;
  button.textContent = "Kontrol ediliyor…";
  $("doctorCheckedAt").textContent = "";
  list.replaceChildren(make("li", "doctor-item", "Kontrol ediliyor…"));
  try {
    const res = await api("/api/doctor", "POST", {});
    list.replaceChildren(...(res.checks || []).map((check) => {
      const item = make("li", "doctor-item");
      const badge = make("span", `doc-badge ${check.ok ? "ok" : "fail"}`, check.ok ? "✓" : "✗");
      badge.setAttribute("aria-label", check.ok ? "Sorun yok" : "Sorun var");
      item.append(badge, make("span", "selectable", check.text));
      return item;
    }));
    if (state.app) {
      state.app.dev_tools = res.dev_tools || state.app.dev_tools;
      state.app.ecosystem = res.ecosystem || state.app.ecosystem;
      updateRailSkillPill(state.app.ecosystem);
    }
    stamp();
  } catch (err) {
    list.replaceChildren(make("li", "doctor-item", `Kontrol yapılamadı: ${errorText(err)}`));
  } finally {
    button.disabled = false;
    button.textContent = "Yeniden kontrol et";
  }
  loadErrorLog();
  // Ağ testi daha önce yapıldıysa o da yenilenir.
  if ($("networkList").children.length) runNetworkCheck();
}

export function bindExpert() {
  bindChoiceMenu($("externalCliSelect"));
  const openExpert = () => {
    renderExpertDrawer();
    openDrawer("expertDrawer");
  };
  $("btnOpenExpert").addEventListener("click", openExpert);
  $("btnOpenExpertFromLaunch").addEventListener("click", openExpert);
  $("btnCloseExpert").addEventListener("click", () => closeAllDrawers());

  $("btnSyncSkills").addEventListener("click", (event) => withBusy(event.currentTarget, async () => {
    try {
      const res = await api("/api/sync-skills", "POST", {});
      if (state.app && res.ecosystem) {
        state.app.ecosystem = res.ecosystem;
        updateRailSkillPill(res.ecosystem);
        renderExpertDrawer();
        showFeedback("expertFeedback", `Beceriler eşitlendi: ${res.ecosystem.total_skills} beceri.`);
      }
    } catch (err) {
      showFeedback("expertFeedback", errorText(err), true);
    }
  }));

  for (const [id, mode] of [["btnInstallToolsAuto", "auto"], ["btnInstallToolsEvren", "evren"], ["btnInstallToolsExternalCli", "cli"]]) {
    $(id).addEventListener("click", (event) => triggerToolInstall(mode, event.currentTarget));
  }

  $("btnOpenDoctor").addEventListener("click", () => {
    openDrawer("doctorDrawer");
    refreshDoctor();
  });
  $("btnCloseDoctor").addEventListener("click", () => closeAllDrawers());
  $("btnRefreshDoctor").addEventListener("click", refreshDoctor);
  $("btnNetworkCheck").addEventListener("click", runNetworkCheck);
}
