// Adım 4: EVREN anahtarı, kullanım şartları ve kayıtlı anahtarı gösterme.

import { $, api, errorText, showFeedback, state, withBusy } from "./core.js";
import { closeAllDrawers, onDrawersClosed, openDrawer } from "./drawers.js";
import { updateModelCatalog } from "./models.js";
import { refreshQuota, renderQuota } from "./quota.js";
import { setStep } from "./steps.js";

const REVEAL_SECONDS = 30;
let termsPending = false;
// Kayıtlı anahtar için (anahtarı yeniden yapıştırmadan) şart onayı açıldı mı?
let savedKeyTerms = false;

function onKeySaved(res) {
  termsPending = false;
  savedKeyTerms = false;
  $("apiKeyInput").value = "";
  if (state.app) {
    state.app.has_key = true;
    state.app.models = res.models || [];
    state.app.ready = true;
  }
  showFeedback("keyFeedback", `Anahtar kaydedildi (${res.storage_method}).`);
  renderQuota({});
  $("quotaChecked").hidden = true;
  updateModelCatalog(res.models || []);
  setStep(5);
}

async function verifyKey() {
  const raw = $("apiKeyInput").value.trim();
  if (!raw) {
    showFeedback("keyFeedback", "Önce anahtarı kutuya yapıştırın.", true);
    $("apiKeyInput").focus();
    return;
  }
  await withBusy($("btnVerifyKey"), async () => {
    showFeedback("keyFeedback", "Anahtar EVREN’de doğrulanıyor…");
    try {
      const res = await api("/api/verify-key", "POST", { key: raw });
      if (res.status === "error") {
        showFeedback("keyFeedback", res.message, true);
        return;
      }
      if (res.status === "terms_required") {
        showInlineTerms(res);
        return;
      }
      onKeySaved(res);
    } catch (err) {
      showFeedback("keyFeedback", errorText(err), true);
    }
  });
}

function showInlineTerms(res) {
  termsPending = true;
  savedKeyTerms = false;
  state.termsVersion = res.terms_version || 1;
  $("termsInlineContent").textContent = res.terms_content || "";
  $("termsInlineAgreeCheck").checked = false;
  $("btnTermsInlineAccept").disabled = true;
  showFeedback("termsInlineFeedback", "");
  showFeedback("keyFeedback", "");
  $("keyEntryPanel").hidden = true;
  $("keyFooter").hidden = true;
  $("termsInlineBox").hidden = false;
  $("termsInlineContent").scrollTop = 0;
  $("termsInlineTitle").focus({ preventScroll: true });
}

function hideInlineTerms() {
  $("termsInlineBox").hidden = true;
  $("keyEntryPanel").hidden = false;
  $("keyFooter").hidden = false;
}

async function acceptTermsInline() {
  if (!$("termsInlineAgreeCheck").checked) return;
  const btn = $("btnTermsInlineAccept");
  btn.disabled = true;
  try {
    const res = await api("/api/accept-terms", "POST", { version: state.termsVersion, agreed: true });
    if (res.status !== "ok") {
      showFeedback("termsInlineFeedback", res.message || "Onay EVREN’e gönderilemedi. Tekrar deneyin.", true);
      return;
    }
    termsPending = false;
    savedKeyTerms = false;
    hideInlineTerms();
    onKeySaved(res);
  } catch (err) {
    showFeedback("termsInlineFeedback", errorText(err), true);
  } finally {
    btn.disabled = !$("termsInlineAgreeCheck").checked;
  }
}

async function cancelInlineTerms() {
  termsPending = false;
  savedKeyTerms = false;
  hideInlineTerms();
  await api("/api/cancel-terms", "POST", {}).catch(() => {});
  showFeedback("keyFeedback", "EVREN’in kullanım şartları onaylanmadığı için anahtar kaydedilmedi.", true);
  $("apiKeyInput").focus();
}

async function acceptTerms() {
  if (!$("termsAgreeCheck").checked) return;
  const btn = $("btnAcceptTerms");
  btn.disabled = true;
  try {
    const res = await api("/api/accept-terms", "POST", { version: state.termsVersion, agreed: true });
    if (res.status !== "ok") {
      showFeedback("termsFeedback", res.message || "Onay kaydedilemedi.", true);
      return;
    }
    const wasSavedKey = savedKeyTerms;
    termsPending = false;
    savedKeyTerms = false;
    closeAllDrawers();
    onKeySaved(res);
    if (wasSavedKey) refreshQuota();
  } catch (err) {
    showFeedback("termsFeedback", errorText(err), true);
  } finally {
    btn.disabled = !$("termsAgreeCheck").checked;
  }
}

/** Kayıtlı anahtar için EVREN şart onayı istiyorsa onay çekmecesini açar. */
export async function openTermsRequirement() {
  try {
    const res = await api("/api/terms-requirement", "POST", {});
    if (res.status !== "terms_required") return false;
    termsPending = true;
    savedKeyTerms = true;
    state.termsVersion = res.terms_version || 1;
    $("termsContentBox").textContent = res.terms_content || "";
    $("termsAgreeCheck").checked = false;
    $("btnAcceptTerms").disabled = true;
    showFeedback("termsFeedback", "");
    openDrawer("termsDrawer");
    return true;
  } catch (_) {
    return false;
  }
}

function bindKeyReveal() {
  const dialog = $("keyRevealDialog");
  const form = $("keyRevealForm");
  const password = $("keyRevealPassword");
  const key = $("revealedApiKey");
  const confirm = $("btnConfirmKeyReveal");
  let request = 0;
  let hideTimer;

  $("btnRevealKey").addEventListener("click", () => dialog.showModal());
  $("btnCloseKeyReveal").addEventListener("click", () => dialog.close());
  $("btnCopyRevealedKey").addEventListener("click", async () => {
    if (!dialog.open || !key.value) return;
    const current = request;
    let copied = false;
    try {
      await navigator.clipboard.writeText(key.value);
      copied = true;
    } catch (_) {
      if (current !== request || !dialog.open) return;
      key.focus();
      key.select();
      try {
        copied = document.execCommand("copy");
      } catch (_) {
        // Seçili metin klavyeyle kopyalanabilir.
      }
    }
    if (current !== request || !dialog.open) return;
    const shortcut = state.app?.os_key === "macos" ? "⌘C" : "Ctrl+C";
    showFeedback("keyRevealFeedback", copied ? "Anahtar panoya kopyalandı." : `Seçili anahtarı ${shortcut} ile kopyalayın.`, !copied);
  });
  dialog.addEventListener("close", () => {
    request++;
    clearTimeout(hideTimer);
    form.reset();
    key.value = "";
    $("keyAuthFields").hidden = false;
    $("keyRevealValue").hidden = true;
    confirm.hidden = false;
    confirm.disabled = false;
    showFeedback("keyRevealFeedback", "");
  });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (confirm.disabled || confirm.hidden) return;
    const current = ++request;
    const body = { password: password.value };
    password.value = "";
    confirm.disabled = true;
    showFeedback("keyRevealFeedback", "Parola doğrulanıyor…");
    try {
      const result = await api("/api/reveal-key", "POST", body);
      if (current !== request || !dialog.open) return;
      if (result.status !== "ok") {
        showFeedback("keyRevealFeedback", result.message, true);
        password.focus();
        return;
      }
      $("keyAuthFields").hidden = true;
      confirm.hidden = true;
      key.value = result.key;
      $("keyRevealValue").hidden = false;
      key.focus();
      showFeedback("keyRevealFeedback", `Anahtar ${REVEAL_SECONDS} saniye sonra gizlenir.`);
      hideTimer = setTimeout(() => dialog.close(), REVEAL_SECONDS * 1000);
    } catch (_) {
      if (current === request && dialog.open) {
        showFeedback("keyRevealFeedback", "Anahtar gösterilemedi. Tekrar deneyin.", true);
        password.focus();
      }
    } finally {
      body.password = "";
      if (current === request) confirm.disabled = false;
    }
  });
}

function bindKeyDelete() {
  const dialog = $("keyDeleteDialog");
  $("btnDeleteKey").addEventListener("click", () => {
    showFeedback("keyDeleteFeedback", "");
    dialog.showModal();
  });
  $("btnCloseKeyDelete").addEventListener("click", () => dialog.close());
  $("btnConfirmKeyDelete").addEventListener("click", () => withBusy($("btnConfirmKeyDelete"), async () => {
    try {
      const res = await api("/api/delete-key", "POST", { confirm: true });
      if (res.status !== "ok") {
        showFeedback("keyDeleteFeedback", res.message || "Anahtar kaldırılamadı.", true);
        return;
      }
      if (state.app) {
        state.app.has_key = false;
        state.app.ready = false;
      }
      dialog.close();
      closeAllDrawers({ restoreFocus: false });
      renderQuota({});
      $("quotaChecked").hidden = true;
      $("apiKeyInput").value = "";
      setStep(4);
      showFeedback("keyFeedback", "Anahtar bu bilgisayardan kaldırıldı. Devam etmek için yeni bir anahtar ekleyin.");
      $("apiKeyInput").focus();
    } catch (err) {
      showFeedback("keyDeleteFeedback", errorText(err), true);
    }
  }, "Kaldırılıyor…"));
}

async function pasteKey() {
  try {
    const clip = (await navigator.clipboard?.readText?.())?.trim();
    if (clip) {
      $("apiKeyInput").value = clip;
      return;
    }
  } catch (_) {
    // Tarayıcı panoyu vermezse sistem panosuna bakılır.
  }
  try {
    const res = await api("/api/clipboard", "POST", {});
    if (res.text) {
      $("apiKeyInput").value = res.text;
      return;
    }
  } catch (_) {
    // Aşağıdaki mesaj gösterilir.
  }
  showFeedback("keyFeedback", "Panoda anahtar bulunamadı. EVREN’deki anahtarı kopyalayıp tekrar deneyin.", true);
}

export function bindKey() {
  bindKeyReveal();
  bindKeyDelete();
  $("btnPasteKey").addEventListener("click", pasteKey);
  $("btnToggleKey").addEventListener("click", () => {
    const input = $("apiKeyInput");
    if (!input.value && state.app?.has_key) {
      $("keyRevealDialog").showModal();
      return;
    }
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    $("btnToggleKey").textContent = show ? "Gizle" : "Göster";
    $("btnToggleKey").setAttribute("aria-pressed", String(show));
  });
  $("apiKeyInput").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") {
      ev.preventDefault();
      verifyKey();
    }
  });
  $("btnVerifyKey").addEventListener("click", verifyKey);
  $("btnBackTo3").addEventListener("click", () => setStep(state.app?.ready ? 5 : 3));
  $("btnOpenAccount").addEventListener("click", () => openDrawer("accountDrawer"));
  $("btnCloseAccount").addEventListener("click", () => closeAllDrawers());
  $("btnChangeKey").addEventListener("click", () => {
    closeAllDrawers({ restoreFocus: false });
    setStep(4);
    $("apiKeyInput").focus();
  });

  $("termsInlineAgreeCheck").addEventListener("change", (ev) => {
    $("btnTermsInlineAccept").disabled = !ev.target.checked;
  });
  $("btnTermsInlineAccept").addEventListener("click", acceptTermsInline);
  $("btnTermsInlineCancel").addEventListener("click", cancelInlineTerms);
  $("termsAgreeCheck").addEventListener("change", (ev) => {
    $("btnAcceptTerms").disabled = !ev.target.checked;
  });
  $("btnAcceptTerms").addEventListener("click", acceptTerms);
  $("btnCloseTerms").addEventListener("click", () => closeAllDrawers());
  $("btnCancelTerms").addEventListener("click", () => closeAllDrawers());
  // Şartlar onaylanmadan kapatılırsa bekleyen anahtar arka planda unutulur.
  onDrawersClosed(() => {
    if (!termsPending) return;
    termsPending = false;
    api("/api/cancel-terms", "POST", {}).catch(() => {});
    showFeedback(
      "keyFeedback",
      savedKeyTerms
        ? "Bu anahtarı kullanmak için EVREN’in güncel kullanım şartlarını onaylayın."
        : "Kullanım şartları onaylanmadığı için anahtar kaydedilmedi.",
      true,
    );
    savedKeyTerms = false;
  });
}
