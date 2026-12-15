// İsteğe bağlı yerel hata kaydı: aç/kapat, raporu göster, kopyala, GitHub'da bildir.

import { $, api, errorText, withBusy } from "./core.js";

let enabled = false;

export async function loadErrorLog() {
  try {
    const res = await api("/api/error-log", "POST", {});
    enabled = Boolean(res.enabled);
    $("errorLogToggle").checked = enabled;
    $("errorLogBox").hidden = !enabled;
    $("errorLogSummary").textContent = !enabled ? ""
      : res.count ? `${res.count} hata kaydı var. En yenileri aşağıda.`
      : "Henüz kayıtlı hata yok. Bir sorun olursa burada görünecek.";
    $("errorLogReport").textContent = res.report || "";
    $("btnCopyErrorLog").disabled = !res.count;
    $("btnReportErrorLog").disabled = !res.count;
    $("btnClearErrorLog").disabled = !res.count;
  } catch (_) {
    // Sorun giderme penceresinin geri kalanı çalışmaya devam eder.
  }
}

/** Arayüzde yakalanmayan hataları (kayıt açıksa) yerel kayda iletir. */
function reportClientError(message, where, detail) {
  if (!enabled || !message) return;
  api("/api/error-log/client", "POST", {
    message: String(message).slice(0, 600),
    where: String(where || "").slice(0, 200),
    detail: String(detail || "").slice(0, 1500),
  }).catch(() => {});
}

async function copyReport() {
  const text = $("errorLogReport").textContent;
  try {
    await navigator.clipboard.writeText(text);
    $("errorLogSummary").textContent = "Rapor panoya kopyalandı.";
  } catch (_) {
    const range = document.createRange();
    range.selectNodeContents($("errorLogReport"));
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    const ok = document.execCommand?.("copy");
    $("errorLogSummary").textContent = ok ? "Rapor panoya kopyalandı." : "Rapor seçildi; Ctrl+C ile kopyalayın.";
  }
}

export function bindErrorLog() {
  loadErrorLog();
  window.addEventListener("error", (event) => {
    const where = event.filename ? `${event.filename.split("/").pop()}:${event.lineno}` : "";
    reportClientError(event.message, where, event.error?.stack);
  });
  window.addEventListener("unhandledrejection", (event) => {
    reportClientError(errorText(event.reason), "promise", event.reason?.stack);
  });
  $("errorLogToggle").addEventListener("change", async (event) => {
    const want = event.target.checked;
    try {
      await api("/api/error-log/settings", "POST", { enabled: want });
    } catch (err) {
      event.target.checked = !want;
      return;
    }
    await loadErrorLog();
  });
  $("btnCopyErrorLog").addEventListener("click", copyReport);
  $("btnReportErrorLog").addEventListener("click", () => withBusy($("btnReportErrorLog"), async () => {
    await api("/api/error-log/report-issue", "POST", {});
    $("errorLogSummary").textContent = "Bildirim sayfası tarayıcıda açıldı. Raporu okuyup kendiniz gönderin.";
  }, "Açılıyor…"));
  $("btnClearErrorLog").addEventListener("click", async () => {
    await api("/api/error-log/clear", "POST", {});
    await loadErrorLog();
  });
}
