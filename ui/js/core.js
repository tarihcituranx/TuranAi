// Ortak durum, yerel sunucu çağrısı ve küçük yardımcılar.

const TOKEN = document.querySelector('meta[name="evren-token"]')?.content || "";

export const state = {
  step: 1,
  maxReachedStep: 1,
  app: null,
  selectedModelId: null,
  modelFeatures: new Set(),
  modelTask: null,
  termsVersion: 1,
  quotaRequest: 0,
  quotaTimer: null,
  quotaDailyTimer: null,
  lastQuotaCheck: 0,
  live: null,
};

export const $ = (id) => document.getElementById(id);

/** Yerel TuranX Code sunucusuna istek atar. HTTP hatasında anlaşılır bir hata fırlatır. */
export async function api(path, method = "GET", body = null) {
  const opts = {
    method,
    headers: { "X-Evren-Token": TOKEN, "Accept": "application/json" },
  };
  if (body !== null) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  let resp;
  try {
    resp = await fetch(path, opts);
  } catch (_) {
    throw new Error("TuranX Code arka planına ulaşılamadı. Uygulamayı yeniden açın.");
  }
  if (!resp.ok) {
    throw new Error(`İstek başarısız oldu (HTTP ${resp.status}).`);
  }
  return resp.json();
}

/** Hata mesajını ekranda göstermek için düz metne çevirir. */
export const errorText = (err) => (err && err.message) || "Beklenmeyen bir hata oluştu.";

export function showFeedback(elId, text, isError = false) {
  const el = $(elId);
  if (!el) return;
  if (!text) {
    el.hidden = true;
    el.textContent = "";
    return;
  }
  el.hidden = false;
  el.className = `inline-feedback ${isError ? "err" : "ok"}`;
  el.setAttribute("role", isError ? "alert" : "status");
  el.textContent = text;
}

/** Düğmeyi işlem sürerken kilitler; aynı işlemin iki kez başlamasını engeller. */
export async function withBusy(button, task, busyLabel) {
  if (button.disabled) return undefined;
  const label = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  if (busyLabel) button.textContent = busyLabel;
  try {
    return await task();
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    if (busyLabel) button.textContent = label;
  }
}

/** Arka plan işini (kurulum vb.) bitene kadar izler. */
export function pollJob(jobId, onUpdate, interval = 400) {
  return new Promise((resolve, reject) => {
    const tick = async () => {
      try {
        const job = await api(`/api/job/${encodeURIComponent(jobId)}`);
        onUpdate(job);
        if (job.status === "running") {
          setTimeout(tick, interval);
        } else {
          resolve(job);
        }
      } catch (err) {
        reject(err);
      }
    };
    tick();
  });
}

export function openExternal(kind) {
  return api("/api/open-url", "POST", { kind }).catch(() => {});
}
