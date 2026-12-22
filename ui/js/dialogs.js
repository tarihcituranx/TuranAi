// Küçük pencereler: Sohbet yedeği, Hakkında (güncellemeler), Gizlilik.

import { $, api, openExternal, showFeedback } from "./core.js";
import { closeAllDrawers, openDrawer } from "./drawers.js";

const UPDATE_TEXT = {
  waiting: () => "Güncellemeler arka planda denetlenir.",
  scheduled: () => "Bir sonraki güncelleme denetimi arka planda yapılacak.",
  checking: () => "Güncellemeler denetleniyor…",
  installing: (v) => `v${v} arka planda kuruluyor…`,
  ready: (v) => `v${v} kuruldu. TuranX Code’u yeniden açtığınızda kullanılır.`,
  unavailable: (v) => `v${v} için doğrulanmış paket henüz yayımlanmadı.`,
  current: () => "TuranX Code güncel.",
  disabled: () => "Bu kopyada otomatik güncelleme kapalı.",
  error: () => "Güncelleme tamamlanamadı. Arka planda yeniden denenecek.",
};

// Yan menüdeki düğmenin kısa etiketi.
const UPDATE_PILL = {
  waiting: () => "Otomatik",
  scheduled: () => "Otomatik",
  checking: () => "Denetleniyor",
  installing: () => "İndiriliyor",
  ready: (v) => `v${v} hazır`,
  unavailable: () => "Bekliyor",
  current: () => "Güncel",
  error: () => "Hata",
};
const BUSY = ["checking", "installing"];

function renderRailUpdate(result) {
  const button = $("btnRailUpdate");
  const pill = $("railUpdatePill");
  const label = UPDATE_PILL[result.status]?.(result.version) || "…";
  button.hidden = result.status === "disabled";
  button.dataset.updateStatus = result.status;
  if (pill.textContent !== label) pill.textContent = label;
  button.title = UPDATE_TEXT[result.status]?.(result.version) || "Güncellemeleri denetle";
  button.setAttribute("aria-busy", String(BUSY.includes(result.status)));
}

async function refreshUpdateStatus() {
  const button = $("btnCheckUpdates");
  const status = $("updateStatus");
  status.hidden = false;
  try {
    const result = await api("/api/update-info");
    status.textContent = UPDATE_TEXT[result.status]?.(result.version) || "";
    button.hidden = result.status === "disabled";
    button.disabled = BUSY.includes(result.status);
    renderRailUpdate(result);
    return result;
  } catch (_) {
    status.textContent = "Güncelleme durumu alınamadı.";
    return null;
  }
}

function bindRailUpdate() {
  let poll;
  const follow = () => {
    // Denetim sürerken durum izlenir; bitince izleme durur.
    clearInterval(poll);
    poll = setInterval(async () => {
      const result = await refreshUpdateStatus();
      if (!result || !BUSY.includes(result.status)) clearInterval(poll);
    }, 1500);
  };
  $("btnRailUpdate").addEventListener("click", async () => {
    $("railUpdatePill").textContent = "Denetleniyor";
    try {
      await api("/api/check-update", "POST", {});
    } catch (_) {
      $("railUpdatePill").textContent = "Hata";
      return;
    }
    await refreshUpdateStatus();
    follow();
  });
  // Arka plandaki kendiliğinden denetimlerin sonucu da menüde görünür.
  refreshUpdateStatus();
  setInterval(refreshUpdateStatus, 5 * 60 * 1000);
}

function bindHistoryBackup() {
  const dialog = $("historyBackupDialog");
  const form = $("historyBackupForm");
  const password = $("historyBackupPassword");
  const confirmation = $("historyBackupConfirm");
  const save = $("btnSaveHistoryBackup");
  $("btnOpenHistoryBackup").addEventListener("click", () => dialog.showModal());
  $("btnCloseHistoryBackup").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    form.reset();
    showFeedback("historyBackupFeedback", "");
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    if (password.value !== confirmation.value) {
      showFeedback("historyBackupFeedback", "Parolalar aynı değil.", true);
      confirmation.focus();
      return;
    }
    const body = { password: password.value };
    form.reset();
    save.disabled = true;
    showFeedback("historyBackupFeedback", "Yedeğin kaydedileceği klasörü seçin. Yedek parolayla şifrelenir.");
    try {
      const result = await api("/api/export-history", "POST", body);
      if (!dialog.open) return;
      if (result.status === "cancelled") {
        showFeedback("historyBackupFeedback", "");
      } else if (result.status === "ok") {
        showFeedback("historyBackupFeedback", `${result.count} sohbet yedeklendi: ${result.path}`);
      } else {
        showFeedback("historyBackupFeedback", result.message, true);
      }
    } catch (_) {
      if (dialog.open) showFeedback("historyBackupFeedback", "Yedek oluşturulamadı.", true);
    } finally {
      body.password = "";
      save.disabled = false;
    }
  });
}

// data-open-url taşıyan her düğme (Hakkında, Gizlilik, Uzman…) yalnız tıklanınca bağlantıyı açar.
function bindExternalLinks() {
  document.addEventListener("click", (event) => {
    const kind = event.target.closest("button[data-open-url]")?.dataset.openUrl;
    if (kind) openExternal(kind);
  });
}

function bindAbout() {
  let poll;
  const dialog = $("aboutDialog");
  $("btnOpenAbout").addEventListener("click", () => {
    dialog.showModal();
    dialog.scrollTop = 0;
    refreshUpdateStatus();
    // Pencere açıkken durum güncel tutulur; kapanınca denetim durur.
    clearInterval(poll);
    poll = setInterval(refreshUpdateStatus, 2000);
  });
  dialog.addEventListener("close", () => clearInterval(poll));
  $("btnCloseAbout").addEventListener("click", () => dialog.close());
  $("btnCheckUpdates").addEventListener("click", async () => {
    try {
      await api("/api/check-update", "POST", {});
      refreshUpdateStatus();
    } catch (_) {
      $("updateStatus").textContent = "Güncelleme denetimi başlatılamadı.";
    }
  });
}

function bindPrivacy() {
  for (const id of ["btnOpenPrivacy", "btnOpenPrivacyInline"]) {
    $(id).addEventListener("click", () => openDrawer("privacyDrawer"));
  }
  for (const id of ["btnClosePrivacy", "btnDismissPrivacy"]) {
    $(id).addEventListener("click", () => closeAllDrawers());
  }
  $("btnOpenGithubPrivacy").addEventListener("click", () => openExternal("github"));
}

export function bindDialogs() {
  bindHistoryBackup();
  bindExternalLinks();
  bindRailUpdate();
  bindAbout();
  bindPrivacy();
}
