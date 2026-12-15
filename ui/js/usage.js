// Kullanım özeti: dönem başına en çok kullanılan model ve yıl özeti.

import { $, api, errorText } from "./core.js";
import { closeAllDrawers, openDrawer } from "./drawers.js";

const NUMBER = new Intl.NumberFormat("tr-TR");
const DAY = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long" });
const PERIOD_NAMES = { day: "Bugün", week: "Bu hafta", month: "Bu ay", year: "Bu yıl" };
const EMPTY = {
  day: "Bugün henüz EVREN’le çalışmadınız.",
  week: "Bu hafta henüz EVREN’le çalışmadınız.",
  month: "Bu ay henüz EVREN’le çalışmadınız.",
  year: "Bu yıl henüz EVREN’le çalışmadınız.",
};
const WORDS = { deepseek: "DeepSeek", qwen: "Qwen", glm: "GLM", gemma: "Gemma", llama: "Llama", gpt: "GPT", vl: "VL" };

let usage = null;
let period = "year";

/** "deepseek-v4.1-flash" -> "DeepSeek V4.1 Flash" */
function modelName(id) {
  return String(id).split(/[-_]/).filter(Boolean).map((part) => {
    const low = part.toLowerCase();
    const known = Object.keys(WORDS).find((key) => low.startsWith(key));
    if (known) return WORDS[known] + part.slice(known.length);
    if (/^v\d/.test(low) || /^\d+(\.\d+)?b$/.test(low)) return part.toUpperCase();
    return part.charAt(0).toUpperCase() + part.slice(1);
  }).join(" ");
}

function partOfDay(hour) {
  if (hour < 5) return ["gece", "Gece kuşusunuz."];
  if (hour < 9) return ["sabah", "Erkencisiniz."];
  if (hour < 12) return ["öğleden önce", ""];
  if (hour < 17) return ["öğleden sonra", ""];
  if (hour < 22) return ["akşam", ""];
  return ["gece", "Gece kuşusunuz."];
}

function make(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function renderPeriod() {
  for (const tab of document.querySelectorAll(".usage-period")) {
    const active = tab.dataset.period === period;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-selected", String(active));
  }
  const data = usage?.[period];
  const list = $("usageModels");
  if (!data?.replies) {
    $("usageLead").textContent = EMPTY[period];
    $("usageNumber").textContent = "";
    $("usageSub").textContent = "Claude Code’u TuranX Code ile başlattığınızda kullanımınız burada görünür.";
    list.replaceChildren();
    return;
  }
  $("usageLead").textContent = `${PERIOD_NAMES[period]} en çok ${modelName(data.top_model)} ile çalıştınız`;
  $("usageNumber").textContent = `${NUMBER.format(data.replies)} yanıt`;
  $("usageSub").textContent = `${NUMBER.format(data.tokens)} token işlendi. Bunun ${NUMBER.format(data.output)} tokenini model yazdı, `
    + `${NUMBER.format(data.cached)} tokeni önbellekten okundu.`;
  const top = Math.max(...data.models.map((m) => m.replies), 1);
  list.replaceChildren(...data.models.map((m) => {
    const item = make("li", "usage-model");
    const label = make("span", "usage-model-name", modelName(m.model));
    const bar = make("span", "usage-model-bar");
    bar.style.setProperty("--share", String(m.replies / top));
    const count = make("span", "usage-model-count", `${NUMBER.format(m.replies)} yanıt`);
    item.append(label, bar, count);
    return item;
  }));
}

function renderYear() {
  const h = usage?.highlights;
  $("usageYear").hidden = !h?.active_days;
  if (!h?.active_days) return;
  const facts = [`Yıl içinde ${NUMBER.format(h.active_days)} gün EVREN’le çalıştınız.`];
  if (h.longest_streak > 1) facts.push(`En uzun seriniz ${h.longest_streak} gün üst üste.`);
  facts.push(`En yoğun gününüz ${DAY.format(new Date(`${h.busiest_day}T12:00:00`))}: ${NUMBER.format(h.busiest_day_replies)} yanıt.`);
  const [part, tag] = partOfDay(h.favorite_hour);
  facts.push(`En çok ${part} saatlerinde, ${String(h.favorite_hour).padStart(2, "0")}.00 civarında çalışıyorsunuz. ${tag}`.trim());
  facts.push(`${NUMBER.format(h.projects)} projede ${NUMBER.format(h.sessions)} oturum açtınız.`);
  if (usage.year?.output) facts.push(`Modeller bu yıl sizin için ${NUMBER.format(usage.year.output)} token yazdı.`);
  facts.push(`EVREN’le ilk oturumunuz: ${DAY.format(new Date(`${h.first_day}T12:00:00`))}.`);
  $("usageFacts").replaceChildren(...facts.map((text) => make("li", "", text)));
}

async function load() {
  $("usageLead").textContent = "Yükleniyor…";
  try {
    usage = (await api("/api/usage-summary", "POST", {})).usage;
    renderPeriod();
    renderYear();
  } catch (err) {
    $("usageLead").textContent = `Özet hesaplanamadı: ${errorText(err)}`;
  }
}

export function bindUsage() {
  $("btnOpenUsage").addEventListener("click", () => {
    openDrawer("usageDrawer");
    load();
  });
  $("btnCloseUsage").addEventListener("click", () => closeAllDrawers());
  for (const tab of document.querySelectorAll(".usage-period")) {
    tab.addEventListener("click", () => {
      period = tab.dataset.period;
      renderPeriod();
    });
  }
}
