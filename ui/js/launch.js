// Adım 5: kod asistanı, oturum izni, çalışma klasörü ve başlatma.

import { $, api, errorText, showFeedback, state, withBusy } from "./core.js";

const PERMISSION_TEXT = {
  plan: "Asistan dosyaları okur, inceler ve ne yapılması gerektiğini anlatan bir plan çıkarır. Hiçbir dosyayı değiştirmez, komut çalıştırmaz. Bir projeyi ilk kez tanırken ya da yalnız fikir almak istediğinizde seçin.",
  manual: "Asistan her dosya değişikliğinden ve komuttan önce ne yapacağını gösterip onayınızı bekler. Günlük kullanım için önerilen moddur.",
  bypassPermissions: "Asistan size sormadan dosyaları değiştirir ve komut çalıştırır. Hızlıdır, ama hatalı bir değişiklik de onaysız uygulanır. Yalnız güvendiğiniz ve yedeği olan bir klasörde seçin.",
};

// Her asistanda izin seçeneğinin komuta nasıl yansıdığı.
const PERMISSION_FLAGS = {
  claude: (mode) => `--permission-mode ${mode}`,
  codex: (mode) => ({
    plan: "-s read-only -a on-request",
    manual: "-s workspace-write -a on-request",
    bypassPermissions: "--dangerously-bypass-approvals-and-sandbox",
  })[mode],
  opencode: (mode) => ({
    plan: "plan ajanı · edit: deny · bash: ask",
    manual: "edit: ask · bash: ask",
    bypassPermissions: "edit: allow · bash: allow",
  })[mode],
};

const AGENT_NOTES = {
  claude: "Claude Code (Anthropic) TuranX Code’un varsayılan asistanıdır; kurulumu ve ayarları TuranX Code yapar.",
  codex: "Codex CLI (OpenAI) EVREN’in Responses API’siyle çalışır. Kendi ~/.codex ayarlarınız değişmez; anahtarınız yalnız açılan terminalin ortamına konur.",
  opencode: "OpenCode (açık kaynak) EVREN’e OpenAI uyumlu bağlantıyla bağlanır. Kendi OpenCode ayarlarınız değişmez; anahtarınız yalnız açılan terminalin ortamına konur.",
};

function selectedAgent() {
  return document.querySelector('input[name="launchAgent"]:checked')?.value || "claude";
}

function selectedPermission() {
  return document.querySelector('input[name="launchPermission"]:checked')?.value || "manual";
}

async function launch() {
  await withBusy($("btnLaunchEvren"), async () => {
    showFeedback("launchFeedback", "");
    try {
      const res = await api("/api/launch", "POST", {
        model_id: state.selectedModelId,
        workdir: $("workdirInput").value.trim(),
        permission_mode: selectedPermission(),
        agent: selectedAgent(),
      });
      if (res.status !== "ok") {
        showFeedback("launchFeedback", res.message || "Oturum başlatılamadı.", true);
        return;
      }
      if (res.warnings?.length) {
        showFeedback("launchFeedback", `Oturum açıldı, ancak dikkat: ${res.warnings.join(" ")}`, true);
        return;
      }
      showFeedback("launchFeedback", "Oturum yeni bir terminal penceresinde açıldı. Bu pencereyi kapatabilirsiniz.");
    } catch (err) {
      showFeedback("launchFeedback", errorText(err), true);
    }
  });
}

function bindPermissions() {
  const fieldset = document.querySelector(".launch-permissions");
  const remember = $("rememberPermission");
  const radios = [...fieldset.querySelectorAll('input[name="launchPermission"]')];
  const labels = [...fieldset.querySelectorAll(".permission-option")];
  const prefs = state.app?.prefs || {};
  const save = (body) => api("/api/prefs", "POST", body).catch(() => {});

  const describe = (mode) => {
    $("permissionSummary").textContent = PERMISSION_TEXT[mode] || PERMISSION_TEXT.manual;
    $("permissionFlag").textContent = PERMISSION_FLAGS[selectedAgent()](PERMISSION_TEXT[mode] ? mode : "manual");
    for (const label of labels) label.classList.toggle("is-selected", Boolean(label.querySelector("input")?.checked));
  };
  const select = (mode) => {
    const input = radios.find((radio) => radio.value === mode) || radios.find((radio) => radio.value === "manual");
    if (input) input.checked = true;
    describe(input?.value);
  };

  // Seçim ayar klasöründeki ui_prefs.json'dan gelir; uygulama her açılışta
  // farklı bir yerel port kullansa da korunur.
  remember.checked = prefs.remember_permission !== false;
  select(remember.checked ? (prefs.permission_mode || "manual") : "manual");

  fieldset.addEventListener("change", (event) => {
    if (event.target.name === "launchPermission") {
      describe(event.target.value);
      save({ permission_mode: event.target.value, remember_permission: remember.checked });
    }
    if (event.target.id === "rememberPermission") {
      if (!remember.checked) select("manual");
      save({ remember_permission: remember.checked, permission_mode: remember.checked ? selectedPermission() : "manual" });
    }
  });
}

function bindAgents() {
  const box = $("agentOptions");
  const agents = state.app?.agents?.length ? state.app.agents : [{ id: "claude", label: "Claude Code", maker: "Anthropic", installed: true }];
  const saved = state.app?.prefs?.agent;
  const wanted = agents.find((agent) => agent.id === saved && agent.installed) ? saved : "claude";
  box.replaceChildren(...agents.map((agent) => {
    const label = document.createElement("label");
    label.className = "permission-option" + (agent.installed ? "" : " is-unavailable");
    const input = Object.assign(document.createElement("input"), {
      type: "radio", name: "launchAgent", value: agent.id, checked: agent.id === wanted, disabled: !agent.installed,
    });
    const body = document.createElement("span");
    body.className = "permission-option-body";
    const name = Object.assign(document.createElement("span"), { className: "permission-name", textContent: agent.label });
    const tag = Object.assign(document.createElement("span"), {
      className: "permission-tag",
      textContent: agent.installed ? agent.maker : `${agent.maker} · kurulu değil`,
    });
    body.append(name, tag);
    if (!agent.installed && agent.install_link) {
      const link = Object.assign(document.createElement("button"), {
        type: "button", className: "source-link", textContent: "Nasıl kurulur? ↗",
      });
      link.dataset.openUrl = agent.install_link;
      body.append(link);
    }
    label.append(input, body);
    return label;
  }));

  const apply = () => {
    const id = selectedAgent();
    $("agentNote").textContent = AGENT_NOTES[id] || "";
    for (const label of box.querySelectorAll(".permission-option")) {
      label.classList.toggle("is-selected", Boolean(label.querySelector("input")?.checked));
    }
    for (const el of document.querySelectorAll("[data-agent-only]")) el.hidden = el.dataset.agentOnly !== id;
    $("permissionFlag").textContent = PERMISSION_FLAGS[id](selectedPermission());
  };
  box.addEventListener("change", () => {
    apply();
    api("/api/prefs", "POST", { agent: selectedAgent() }).catch(() => {});
  });
  apply();
}

export function bindLaunch() {
  bindAgents();
  bindPermissions();
  $("btnLaunchEvren").addEventListener("click", launch);
  $("btnPickFolder").addEventListener("click", (event) => withBusy(event.currentTarget, async () => {
    try {
      const res = await api("/api/pick-folder", "POST", { current: $("workdirInput").value });
      if (res.path) $("workdirInput").value = res.path;
    } catch (err) {
      showFeedback("launchFeedback", errorText(err), true);
    }
  }));
}
