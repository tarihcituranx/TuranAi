// Hesap kotası kartı: günlük token, kredi, pencere sınırı ve yenilenme.

import { $, api, state } from "./core.js";
import { closeAllDrawers, openDrawer } from "./drawers.js";
import * as fmt from "./format.js";

const HOUR = 3600000;
const summaryCredit = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function stopQuotaTimers() {
  clearTimeout(state.quotaTimer);
  clearTimeout(state.quotaDailyTimer);
}

function canAutoRefresh() {
  return state.step === 5 && !$("btnRefreshQuota").disabled;
}

function scheduleQuotaRefresh(timestamp, timer) {
  clearTimeout(state[timer]);
  const delay = timestamp - Date.now();
  if (delay > 0 && delay <= 2147483647) {
    state[timer] = setTimeout(() => {
      if (canAutoRefresh()) refreshQuota();
    }, delay);
  }
}

function renderQuotaWindow(quota) {
  const panel = $("quotaRate");
  const detail = $("quotaRateDetail");
  const minutes = fmt.toNumber(quota.window_minutes);
  const cap = fmt.toNumber(quota.cap);
  const used = fmt.toNumber(quota.used_tokens);
  const full = cap !== null && cap > 0 && used !== null && used >= cap;
  panel.hidden = !full;
  const reset = full ? Date.parse(quota.reset_at) : NaN;
  scheduleQuotaRefresh(reset, "quotaTimer");
  if (!full) return;

  $("quotaRateTitle").textContent = minutes > 0
    ? `${fmt.value(minutes)} dakikalık token sınırı doldu`
    : "Token sınırı doldu";
  if (!Number.isFinite(reset) || reset <= Date.now()) {
    detail.textContent = "Güncel yenilenme zamanı için kotayı yenileyin.";
    return;
  }

  detail.textContent = `Sınır ${friendlyDay(reset)} yenilenir.`;
}

/** "Bugün 18.30’da", "Yarın 03.00’te", yoksa "16.12.2026 03.00’te" (İstanbul saati). */
export function friendlyDay(ts, now = Date.now()) {
  const shift = (t) => new Date(t + 3 * 3600000);
  const at = shift(ts);
  const day = (d) => d.toISOString().slice(0, 10);
  const today = shift(now);
  const tomorrow = shift(now + 86400000);
  const hh = String(at.getUTCHours()).padStart(2, "0");
  const mm = String(at.getUTCMinutes()).padStart(2, "0");
  // Saatin okunuşundaki son sözcüğe göre bulunma eki (03.00 üç→te, 18.30 otuz→da, 18.40 kırk→ta).
  const spoken = mm === "00" ? at.getUTCHours() : at.getUTCMinutes();
  const ONES = ["", "de", "de", "te", "te", "te", "da", "de", "de", "da"];
  const TENS = ["da", "da", "de", "da", "ta", "de"];
  const suffix = spoken === 0 ? "da" : spoken % 10 ? ONES[spoken % 10] : TENS[spoken / 10];
  const clock = `${hh}.${mm}’${suffix}`;
  if (day(at) === day(today)) return `Bugün ${clock}`;
  if (day(at) === day(tomorrow)) return `Yarın ${clock}`;
  return `${at.getUTCDate()}.${String(at.getUTCMonth() + 1).padStart(2, "0")}.${at.getUTCFullYear()} ${clock}`;
}

export function setQuotaDetails(expanded) {
  $("btnQuotaDetails").setAttribute("aria-expanded", String(expanded));
  $("quotaDetails").hidden = !expanded;
}

/** Kotayı ekrana yazar. Gösterilecek veri varsa `true` döner. */
let lastPeak = null;

/** Saatin okunuşuna göre yönelme eki: 18.00 on sekiz→e, 17.00 on yedi→ye, 09.00 dokuz→a. */
export function dative(clock) {
  const [h, m] = clock.split(":").map(Number);
  const spoken = m ? m : h;
  const ONES = ["", "e", "ye", "e", "e", "e", "ya", "ye", "e", "a"];
  const TENS = ["a", "a", "ye", "a", "a", "ye"];
  return spoken === 0 ? "a" : spoken % 10 ? ONES[spoken % 10] : TENS[spoken / 10];
}

/** EVREN yoğun saat tarifesi: şu an yoğun saatte miyiz? (İstanbul saati, UTC+3) */
export function peakState(peak, now = Date.now()) {
  if (!peak || !peak.start || !peak.end || !Array.isArray(peak.days)) return null;
  const local = new Date(now + 3 * 3600000);
  const day = local.getUTCDay() || 7;
  const date = local.toISOString().slice(0, 10);
  const minutes = local.getUTCHours() * 60 + local.getUTCMinutes();
  const toMinutes = (text) => Number(text.slice(0, 2)) * 60 + Number(text.slice(3, 5));
  const times = `${peak.start.replace(":", ".")}-${peak.end.replace(":", ".")}`;
  const factor = Number(peak.multiplier);
  const multiplier = factor > 1 ? fmt.credit.format(factor) : null;
  const rate = multiplier ? `${multiplier} kat kredi` : "farklı ücret";
  const workday = peak.days.includes(day) && !(peak.excluded_dates || []).includes(date);
  const weekdays = peak.days.length === 5 && peak.days.every((d) => d >= 1 && d <= 5) ? "hafta içi" : "belirli günlerde";
  const cost = multiplier ? `normalin ${multiplier} katı kredi harcanır` : "farklı ücret uygulanabilir";
  const schedule = `Yoğun saatler ${weekdays} ${times} arasında. Bu saatlerde ${cost}.`;
  if (workday && minutes >= toMinutes(peak.start) && minutes < toMinutes(peak.end)) {
    const end = peak.end.replace(":", ".");
    return { text: `Yoğun saat · ${end}’${dative(peak.end)} kadar ${rate}`, schedule };
  }
  return { schedule };
}

function renderPeak() {
  const peak = peakState(lastPeak);
  const el = $("quotaPeak");
  const text = peak?.text || "";
  const schedule = $("quotaSchedule");
  el.hidden = !text;
  if (el.textContent !== text) el.textContent = text;
  schedule.hidden = !peak;
  if (schedule.textContent !== (peak?.schedule || "")) schedule.textContent = peak?.schedule || "";
}

export function renderQuota(quota) {
  const remaining = fmt.toNumber(quota.daily_remaining_tokens);
  const limit = fmt.toNumber(quota.daily_limit_tokens);
  const hasMeter = limit > 0 && remaining !== null;
  const available = Object.values(quota).some((v) => v != null && v !== "");
  $("quotaMetrics").hidden = !available;
  $("btnQuotaDetails").hidden = !available;
  if (!available) setQuotaDetails(false);
  $("quotaRemaining").textContent = fmt.value(remaining);
  $("quotaLimit").textContent = fmt.value(limit);
  $("quotaMeterWrap").hidden = !hasMeter;
  if (hasMeter) {
    const ratio = Math.max(0, Math.min(1, remaining / limit));
    $("quotaMeter").value = 100 * ratio;
    $("quotaRemainingPercent").textContent = `${fmt.percent.format(ratio)} kaldı`;
  }
  const credit = fmt.toNumber(quota.remaining_cr);
  $("quotaCredit").textContent = fmt.value(credit, summaryCredit);
  $("quotaCreditDetail").textContent = credit === null ? "—" : `${fmt.value(credit, fmt.credit)} CR`;
  const dailyReset = fmt.setTime($("quotaDailyReset"), quota.daily_reset_at);
  $("quotaResetLabel").hidden = !Number.isFinite(dailyReset);
  fmt.setTime($("quotaWindowReset"), quota.reset_at);
  if (Number.isFinite(dailyReset)) $("quotaDailyReset").textContent = friendlyDay(dailyReset);
  scheduleQuotaRefresh(dailyReset, "quotaDailyTimer");

  const levels = { ok: "Normal", warn: "Yüksek", critical: "Kritik", unknown: "Bilinmiyor" };
  const details = {
    quotaWindow: fmt.toNumber(quota.window_minutes) === null ? "—" : `${fmt.value(quota.window_minutes)} dk`,
    quotaWindowUsed: fmt.value(quota.used_tokens),
    quotaWindowCap: fmt.value(quota.cap),
    quotaWindowUsage: fmt.value(quota.usage_ratio, fmt.percent),
    quotaWindowLevel: typeof quota.level === "string" && Object.hasOwn(levels, quota.level) ? levels[quota.level] : "—",
    quotaDailyUsed: fmt.value(quota.daily_used_tokens),
    quotaHeld: fmt.toNumber(quota.held_cr) === null ? "—" : `${fmt.value(quota.held_cr, fmt.credit)} CR`,
    quotaConcurrent: fmt.pair(quota.concurrent_requests, quota.concurrency_limit),
    quotaModel: quota.model || "—",
    quotaModelConcurrent: fmt.pair(quota.model_concurrent_requests, quota.model_concurrency_limit),
    quotaFairShare: typeof quota.fair_share_active === "boolean" ? (quota.fair_share_active ? "Etkin" : "Kapalı") : "—",
  };
  for (const [id, text] of Object.entries(details)) $(id).textContent = text;
  renderQuotaWindow(quota);
  return available;
}

export async function refreshQuota() {
  const request = ++state.quotaRequest;
  const btn = $("btnRefreshQuota");
  const status = $("quotaStatus");
  btn.disabled = true;
  status.hidden = false;
  status.textContent = "Kota alınıyor…";

  try {
    const res = await api("/api/quota", "POST", { model: state.selectedModelId });
    if (request !== state.quotaRequest) return;
    if (res.status !== "ok") {
      status.textContent = res.message;
      // Kayıtlı anahtar şart onayı olmadan kullanılamıyor: onay ekranını aç.
      if (res.terms_required) {
        import("./key.js").then((m) => m.openTermsRequirement());
      }
      return;
    }
    status.hidden = renderQuota(res.quota);
    lastPeak = res.peak || null;
    renderPeak();
    status.textContent = status.hidden ? "" : "EVREN kota bilgisi göndermedi.";
    state.lastQuotaCheck = Date.now();
    fmt.setTime($("quotaCheckedAt"), new Date(state.lastQuotaCheck).toISOString());
    $("quotaChecked").hidden = false;
  } catch (_) {
    if (request === state.quotaRequest) status.textContent = "Kota alınamadı. Yenile düğmesiyle tekrar deneyin.";
  } finally {
    if (request === state.quotaRequest) btn.disabled = false;
  }
}

/** Ekran görünürken kota bir saatten eskiyse yeniler. */
export function refreshQuotaIfStale() {
  if (canAutoRefresh() && Date.now() - state.lastQuotaCheck >= HOUR) refreshQuota();
}

// "CR nasıl kazanılır?" açılınca EVREN'in kuralları bir kez çekilir.
let earnLoaded = false;

async function loadEarningRules() {
  if (earnLoaded) return;
  const note = $("crEarnNote");
  const list = $("crEarnList");
  try {
    const res = await api("/api/earning-rules");
    if (res.status !== "ok" || !res.rules?.length) throw new Error("unavailable");
    earnLoaded = true;
    list.replaceChildren(...res.rules.map((rule) => {
      const item = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = rule.name;
      const extra = [rule.category, rule.description].filter(Boolean).join(" · ");
      if (extra) {
        const small = document.createElement("small");
        small.textContent = extra;
        label.append(small);
      }
      const reward = document.createElement("span");
      reward.className = "cr-earn-reward";
      reward.textContent = `+${fmt.credit.format(rule.cr_reward)} CR${rule.max_daily ? ` · günde en çok ${rule.max_daily} kez` : ""}`;
      item.append(label, reward);
      return item;
    }));
    note.hidden = true;
    list.hidden = false;
  } catch (_) {
    note.textContent = "Kurallar şu an alınamadı. Daha sonra tekrar açmayı deneyin.";
  }
}

export function bindQuota() {
  $("btnOpenHelp").addEventListener("click", () => openDrawer("helpDrawer"));
  $("btnCloseHelp").addEventListener("click", () => closeAllDrawers());
  $("crEarnDetails").addEventListener("toggle", (event) => {
    if (event.target.open) loadEarningRules();
  });
  $("btnRefreshQuota").addEventListener("click", () => refreshQuota());
  $("btnQuotaDetails").addEventListener("click", (event) => {
    setQuotaDetails(event.currentTarget.getAttribute("aria-expanded") !== "true");
  });
  setInterval(refreshQuotaIfStale, HOUR);
  setInterval(renderPeak, 15000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      renderPeak();
      refreshQuotaIfStale();
    }
  });
}
