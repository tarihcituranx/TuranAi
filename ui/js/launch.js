// Adım 5: oturum izni, çalışma klasörü ve Claude Code'u başlatma.

import { $, api, errorText, showFeedback, state, withBusy } from "./core.js";

const PERMISSION_TEXT = {
  plan: "Claude Code dosyaları okur, inceler ve ne yapılması gerektiğini anlatan bir plan çıkarır. Hiçbir dosyayı değiştirmez, komut çalıştırmaz. Bir projeyi ilk kez tanırken ya da yalnız fikir almak istediğinizde seçin.",
  manual: "Claude Code her dosya değişikliğinden ve komuttan önce ne yapacağını gösterip onayınızı bekler. Günlük kullanım için önerilen moddur.",
  bypassPermissions: "Claude Code size sormadan dosyaları değiştirir ve komut çalıştırır. Hızlıdır, ama hatalı bir değişiklik de onaysız uygulanır. Yalnız güvendiğiniz ve yedeği olan bir klasörde seçin.",
};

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
    $("permissionFlag").textContent = `--permission-mode ${PERMISSION_TEXT[mode] ? mode : "manual"}`;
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

export function bindLaunch() {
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
  const maxButton = $("btnMaximizeDetails");
  const showMaxLabel = (big) => {
    maxButton.textContent = big ? "Eski boyuta dön" : "Pencereyi büyüt";
    maxButton.setAttribute("aria-pressed", String(big));
  };
  showMaxLabel(Boolean(state.app?.window_maximized));
  document.addEventListener("fullscreenchange", () => showMaxLabel(Boolean(document.fullscreenElement)));
  maxButton.addEventListener("click", async () => {
    try {
      if (state.app?.desktop_window) {
        const result = await api("/api/maximize", "POST", {});
        if (result.status !== "ok") throw new Error();
        state.app.window_maximized = result.maximized;
        showMaxLabel(result.maximized);
      } else if (document.fullscreenElement) {
        await document.exitFullscreen();
      } else {
        await document.documentElement.requestFullscreen();
      }
    } catch (_) {
      showFeedback("launchFeedback", "Pencerenin başlık çubuğundaki büyütme düğmesini kullanabilirsiniz.");
    }
  });
}
