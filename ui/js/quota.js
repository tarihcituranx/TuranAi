// Hesap kotası kartı: günlük token, kredi, pencere sınırı ve geri sayımlar.

import { $, api, state } from "./core.js";
import * as fmt from "./format.js";

const HOUR = 3600000;

export function stopQuotaTimers() {
  clearTimeout(state.quotaTimer);
  clearTimeout(state.quotaDailyTimer);
}

function canAutoRefresh() {
  return state.step === 5 && !$("btnRefreshQuota").disabled;
}

function renderQuotaWindow(quota) {
  clearTimeout(state.quotaTimer);
  const panel = $("quotaRate");
  const timer = $("quotaCountdown");
  const detail = $("quotaRateDetail");
  const minutes = fmt.toNumber(quota.window_minutes);
  const cap = fmt.toNumber(quota.cap);
  const used = fmt.toNumber(quota.used_tokens);
  const full = cap !== null && cap > 0 && used !== null && used >= cap;
  panel.hidden = !full;
  timer.hidden = true;
  if (!full) return;

  $("quotaRateTitle").textContent = minutes > 0
    ? `${fmt.value(minutes)} dakikalık token sınırı doldu`
    : "Token sınırı doldu";
  const reset = Date.parse(quota.reset_at);
  if (!Number.isFinite(reset) || reset <= Date.now()) {
    detail.textContent = "Güncel yenilenme zamanı için kotayı yenileyin.";
    return;
  }

  const tick = () => {
    const left = Math.ceil((reset - Date.now()) / 1000);
    if (left <= 0) {
      timer.hidden = true;
      detail.textContent = "Yenilenme zamanı geldi. Kota kontrol ediliyor…";
      if (canAutoRefresh()) refreshQuota();
      return;
    }
    timer.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
    timer.hidden = false;
    if (state.step === 5) state.quotaTimer = setTimeout(tick, Math.min(1000, reset - Date.now()));
  };
  detail.textContent = `İlk yenilenme ${fmt.dateTime.format(reset)}. Kota o anda tekrar kontrol edilir.`;
  tick();
}

function renderDailyCountdown(resetTs) {
  clearTimeout(state.quotaDailyTimer);
  const element = $("quotaDailyCountdown");
  if (!Number.isFinite(resetTs) || resetTs <= Date.now()) {
    element.hidden = true;
    element.textContent = "";
    element.classList.remove("is-done");
    return;
  }

  const pad = (n) => String(n).padStart(2, "0");
  let refreshed = false;
  const tick = () => {
    const left = Math.ceil((resetTs - Date.now()) / 1000);
    if (left <= 0) {
      element.hidden = false;
      element.classList.add("is-done");
      element.textContent = "Kotanız yenilendi, bilgiler güncelleniyor";
      if (!refreshed && canAutoRefresh()) {
        refreshed = true;
        refreshQuota();
      }
      return;
    }
    const hours = Math.floor(left / 3600);
    const minutes = Math.floor((left % 3600) / 60);
    element.hidden = false;
    element.classList.remove("is-done");
    element.textContent = `${hours} sa ${pad(minutes)} dk ${pad(left % 60)} sn kaldı`;
    state.quotaDailyTimer = setTimeout(tick, Math.min(1000, resetTs - Date.now()));
  };
  tick();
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
  const times = `${peak.start.replace(":", ".")}–${peak.end.replace(":", ".")}`;
  // EVREN’in kendi açıklaması: "Kullanım kredi (CR) bakiyenizden düşülür … yoğun saatlerde fiyatlar ×2 uygulanır."
  const kat = fmt.credit.format(Number(peak.multiplier) || 1);
  const costs = Number(peak.multiplier) > 1 ? `kredi bakiyenizden (CR) normalin ${kat} katı düşülür` : "farklı fiyat uygulanabilir";
  const workday = peak.days.includes(day) && !(peak.excluded_dates || []).includes(date);
  const weekdays = peak.days.length === 5 && peak.days.every((d) => d >= 1 && d <= 5) ? "hafta içi" : "belirli günlerde";
  if (workday && minutes >= toMinutes(peak.start) && minutes < toMinutes(peak.end)) {
    const end = peak.end.replace(":", ".");
    const secondsNow = local.getUTCHours() * 3600 + local.getUTCMinutes() * 60 + local.getUTCSeconds();
    const left = toMinutes(peak.end) * 60 - secondsNow;
    return { active: true, left, text: `Şu an yoğun saat: ${end}’${dative(peak.end)} kadar her istekte ${costs}.` };
  }
  return { active: false, text: `Şu an normal fiyat geçerli. ${weekdays[0].toUpperCase() + weekdays.slice(1)} ${times} arası yoğun saattir; o saatlerde ${costs}.` };
}

function renderPeak() {
  const peak = peakState(lastPeak);
  const el = $("quotaPeak");
  el.hidden = !peak;
  if (!peak) return;
  let text = peak.text;
  if (peak.active && peak.left > 0) {
    const pad = (n) => String(n).padStart(2, "0");
    const h = Math.floor(peak.left / 3600);
    const m = Math.floor((peak.left % 3600) / 60);
    text += ` Normal fiyata dönmesine ${h ? `${h} sa ` : ""}${pad(m)} dk ${pad(peak.left % 60)} sn kaldı.`;
  }
  el.textContent = text;
  el.classList.toggle("is-active", peak.active);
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
  $("quotaLimit").hidden = limit === null;
  const used = limit > 0 && remaining !== null ? Math.max(0, limit - remaining) : null;
  $("quotaLimit").textContent = used === null
    ? `EVREN’in verdiği günlük hak: ${fmt.value(limit)} token`
    : `Bugün ${fmt.value(used)} token kullandınız; EVREN’in verdiği günlük hak ${fmt.value(limit)} token.`;
  $("quotaMeterWrap").hidden = !hasMeter;
  if (hasMeter) $("quotaMeter").value = Math.max(0, Math.min(100, (100 * remaining) / limit));
  $("quotaCredit").textContent = fmt.value(quota.remaining_cr, fmt.credit);
  const dailyReset = fmt.setTime($("quotaDailyReset"), quota.daily_reset_at);
  fmt.setTime($("quotaWindowReset"), quota.reset_at);
  if (Number.isFinite(dailyReset)) $("quotaDailyReset").textContent = friendlyDay(dailyReset);
  renderDailyCountdown(dailyReset);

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
  $("crEarnDetails").addEventListener("toggle", (event) => {
    if (event.target.open) loadEarningRules();
  });
  $("btnRefreshQuota").addEventListener("click", () => refreshQuota());
  $("btnQuotaDetails").addEventListener("click", (event) => {
    setQuotaDetails(event.currentTarget.getAttribute("aria-expanded") !== "true");
  });
  setInterval(refreshQuotaIfStale, HOUR);
  setInterval(renderPeak, 1000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refreshQuotaIfStale();
  });
}
