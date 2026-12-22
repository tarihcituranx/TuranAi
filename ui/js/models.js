// Model kataloğu: arama, süzgeçler, sıralama, seçim ve teknik ayrıntılar.

import { $, api, state } from "./core.js";
import { bindChoiceMenu } from "./choice-menu.js";
import { closeAllDrawers, onDrawersClosed, openDrawer } from "./drawers.js";
import * as fmt from "./format.js";
import { describeFit, rankForTask, TASKS } from "./model-fit.js";
import { refreshQuota } from "./quota.js";

export const FEATURES = {
  thinking: "Derin düşünme",
  vision: "Görsel anlama",
  video: "Video",
  reasoning_effort: "Akıl yürütme düzeyi",
  response_format: "JSON yanıt",
  tools: "Araç çağrısı",
  seed: "Seed",
  top_k: "Top-k",
  stop: "Durdurma dizisi",
};

// EVREN'in verdiği kaynak model adının ilk parçası (ör. "deepseek/...") geliştiriciyi gösterir.
const DEVELOPERS = {
  deepseek: "DeepSeek",
  zai: "Z.ai (Zhipu)",
  "zai-org": "Z.ai (Zhipu)",
  thudm: "Z.ai (Zhipu)",
  qwen: "Qwen (Alibaba)",
  google: "Google",
  meta: "Meta",
  "meta-llama": "Meta",
  mistralai: "Mistral AI",
  microsoft: "Microsoft",
  openai: "OpenAI",
  moonshotai: "Moonshot AI",
  nvidia: "NVIDIA",
};

export function developer(model) {
  const prefix = (model.metadata?.source_model || "").split("/")[0].toLowerCase();
  if (!prefix || prefix === model.metadata?.source_model?.toLowerCase()) return null;
  return DEVELOPERS[prefix] || prefix;
}

const make = (tag, className, text) => {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text != null) el.textContent = text;
  return el;
};

function renderModelFilters(models) {
  const filters = $("modelFilters");
  filters.replaceChildren();
  for (const [feature, label] of Object.entries(FEATURES)) {
    const supported = models.filter((model) => model.capabilities?.[feature] === true).length;
    // Herkesin ya da kimsenin desteklemediği özellik süzgeç olarak işe yaramaz.
    if (!supported || supported === models.length) {
      state.modelFeatures.delete(feature);
      continue;
    }
    const button = make("button", "btn btn-small model-filter", label);
    button.type = "button";
    button.dataset.feature = feature;
    filters.append(button);
  }
}

function buildModelDetails(model) {
  const caps = model.capabilities || {};
  const metadata = model.metadata || {};
  const pricing = model.pricing || {};
  const perToken = pricing.price_unit === "token";
  const scale = perToken ? 1e6 : 1;
  const unit = perToken ? `${pricing.currency || "CR"} / milyon token` : [pricing.currency, pricing.price_unit].filter(Boolean).join(" / ");
  const price = (raw) => {
    const number = fmt.toNumber(raw);
    return number === null ? null : `${fmt.credit.format(number * scale)} ${unit}`.trim();
  };
  const parameters = fmt.parameters(model.parameter_count);
  const active = fmt.parameters(model.active_parameters_from_name);
  const limits = [
    ["İstek başına görsel", caps.max_images_per_request],
    ["İstek başına video", caps.max_videos_per_request],
    ["Video süresi (sn)", caps.max_video_seconds],
    ["Görsel alanı (piksel)", caps.max_image_pixels],
    ["Video kare alanı (piksel)", caps.max_video_pixels],
    ["Görsel boyutu (bayt)", caps.max_image_bytes],
    ["Video boyutu (bayt)", caps.max_video_bytes],
  ];
  const aliases = Object.entries(caps.reasoning_effort_aliases || {}).map(([from, to]) => `${from} → ${to}`);
  const modalities = { text: "Metin", image: "Görsel", audio: "Ses" };
  const rows = [
    ["Geliştirici", developer(model)],
    ["Kaynak model", metadata.source_model],
    ["Sunan", metadata.owned_by === "evren" ? "EVREN" : metadata.owned_by],
    ["Mimari", metadata.architecture],
    ["Hassasiyet", metadata.precision],
    ["Lisans", metadata.license && metadata.license.toUpperCase()],
    ["Parametre sayısı", parameters && `${parameters}${model.parameters_from_name ? " (model adından)" : ""}`],
    ["Etkin parametre", active && `${active} (model adından)`],
    ["Kipler", (model.modalities || []).map((item) => modalities[item] || item).join(", ")],
    ["Akıl yürütme düzeyleri", caps.reasoning_effort_values?.join(", ")],
    ["Düzey eşlemeleri", aliases.join(", ")],
    ...limits.map(([label, raw]) => [label, Number.isFinite(raw) ? fmt.count.format(raw) : null]),
    ["Girdi ücreti", price(pricing.prompt_token_price)],
    ["Önbellekten girdi ücreti", price(pricing.cached_prompt_token_price)],
    ["Çıktı ücreti", price(pricing.completion_token_price)],
    ["Düşünme ücreti", price(pricing.reasoning_token_price)],
  ].filter(([, v]) => v != null && v !== "");
  if (!rows.length) return null;

  const details = make("details", "model-details");
  details.append(make("summary", null, "Teknik ayrıntılar"));
  const list = make("dl");
  for (const [label, text] of rows) {
    const row = make("div");
    row.append(make("dt", null, label), make("dd", "selectable", text));
    list.append(row);
  }
  details.append(list);
  return details;
}

function updateModelSelection() {
  const radios = [...$("modelList").querySelectorAll(".model-card")];
  const selected = radios.find((radio) => radio.dataset.model === state.selectedModelId);
  for (const radio of radios) {
    const isSelected = radio === selected;
    radio.setAttribute("aria-checked", String(isSelected));
    radio.tabIndex = radio === (selected || radios[0]) ? 0 : -1;
    radio.parentElement.classList.toggle("selected", isSelected);
  }
  $("launchModelValue").textContent = state.selectedModelId || "Model seçin";
}

export function chooseModel(id) {
  if (!id || state.selectedModelId === id) return;
  state.selectedModelId = id;
  updateModelSelection();
  renderLiveStatus();
  api("/api/prefs", "POST", { model_id: id }).catch(() => {});
  if (state.step === 5) refreshQuota();
}

// ---------- EVREN'in canlı durumu (herkese açık istatistik ucu) ----------

const LIVE_REFRESH_MS = 2 * 60 * 1000;
const CALM = new Set(["bos", "hafif"]);
const BUSY = new Set(["yogun"]);
let liveTimer;

function liveOf(model) {
  return state.live?.models?.[model.id] || null;
}

function liveBadges(model) {
  const live = liveOf(model);
  if (!live) return [];
  const out = [];
  if (live.online === false) out.push(make("span", "badge badge-offline", "Şu an kapalı"));
  if (live.load_label && live.online !== false) {
    const kind = CALM.has(live.load) ? " badge-load-calm" : BUSY.has(live.load) ? " badge-load-busy" : "";
    out.push(make("span", `badge${kind}`, `Şu an: ${live.load_label}`));
  }
  if (live.speed_tps && live.online !== false) out.push(make("span", "badge", `≈${fmt.count.format(live.speed_tps)} token/sn`));
  return out;
}

// Seçili model yoğun ya da kapalıysa, aynı listedeki daha sakin bir modeli önerir.
function calmerAlternative(models) {
  const selected = models.find((model) => model.id === state.selectedModelId);
  const live = selected && liveOf(selected);
  if (!live || (live.online !== false && !BUSY.has(live.load))) return null;
  const pool = (state.modelTask ? rankForTask(state.modelTask, models) : models)
    .filter((model) => model.id !== selected.id && liveOf(model)?.online !== false);
  // Önce sakin, yoksa orta yoğun bir model önerilir.
  return pool.find((model) => CALM.has(liveOf(model)?.load))
    || pool.find((model) => liveOf(model)?.load === "orta") || null;
}

function renderLiveStatus(models = state.app?.models || []) {
  const line = $("modelLiveStatus");
  const box = $("modelLiveBox");
  const live = state.live;
  if (!live) {
    box.hidden = true;
    return;
  }
  const parts = [];
  if (live.health_label) parts.push(`sağlık ${live.health_label.toLocaleLowerCase("tr")}`);
  if (live.wait_label) parts.push(`bekleme ${live.wait_label.toLocaleLowerCase("tr")}`);
  if (Number.isInteger(live.online_models) && Number.isInteger(live.total_models)) {
    parts.push(`${live.online_models}/${live.total_models} model açık`);
  }
  let text = parts.length ? `EVREN şu an: ${parts.join(" · ")}.` : "";
  const alternative = calmerAlternative(models);
  if (alternative) {
    const selected = liveOf(models.find((model) => model.id === state.selectedModelId));
    const why = selected?.online === false ? "şu an kapalı" : "şu an yoğun";
    text += ` Seçili model ${why}; ${alternative.id} şu an ${liveOf(alternative).load_label.toLocaleLowerCase("tr")}.`;
  }
  line.textContent = text.trim();
  box.hidden = !line.textContent;
  box.title = "Bilgiler EVREN’in herkese açık sayfasından okunur. TuranX Code’un EVREN ile resmî bir bağı yoktur.";
}

export async function refreshLiveStatus() {
  try {
    const res = await api("/api/live-status");
    state.live = res.status === "ok" ? res : null;
  } catch (_) {
    state.live = null;
  }
  if (state.app?.models?.length) renderModels();
  else renderLiveStatus();
  scheduleLiveRefresh();
  return state.live;
}

// Model ekranı açık ve pencere görünürken arada bir yenilenir; sunucu yanıtı zaten 90 sn önbellekte tutar.
function scheduleLiveRefresh() {
  clearTimeout(liveTimer);
  liveTimer = setTimeout(() => {
    if (state.step === 5 && !document.hidden) refreshLiveStatus();
    else scheduleLiveRefresh();
  }, LIVE_REFRESH_MS);
}

function modelCard(model, models, recommended) {
  const record = make("article", "model-record");
  const card = make("button", "model-card");
  card.type = "button";
  card.dataset.model = model.id;
  card.setAttribute("role", "radio");
  card.setAttribute("aria-label", model.id);

  const radio = make("span", "model-radio");
  radio.setAttribute("aria-hidden", "true");
  const info = make("span", "model-info");
  const params = fmt.parameters(model.parameter_count);
  const maker = developer(model);
  const specs = [
    maker && `Geliştirici: ${maker}`,
    Number.isFinite(model.context_length) && `${fmt.count.format(model.context_length)} token bağlam`,
    Number.isFinite(model.default_max_output_tokens) && `${fmt.count.format(model.default_max_output_tokens)} varsayılan çıktı`,
    params && `${params} parametre${model.parameters_from_name ? " (model adından)" : ""}`,
  ].filter(Boolean);
  const sub = make("span", "model-sub");
  for (const spec of specs) sub.append(make("span", null, spec));

  const badges = make("span", "model-badges");
  for (const [feature, label] of Object.entries(FEATURES)) {
    if (model.capabilities?.[feature] === true) badges.append(make("span", "badge", label));
  }
  if (model.peak_active) {
    badges.append(make("span", "badge badge-peak", model.peak_multiplier > 1
      ? `Yoğun saat ${fmt.credit.format(model.peak_multiplier)}×` : "Yoğun saat"));
  }
  badges.append(...liveBadges(model));
  if (liveOf(model)?.online === false) card.classList.add("is-offline");
  const title = make("strong", "model-title", model.id);
  if (recommended) {
    const tag = make("span", "badge badge-pick", "Bu iş için önerilen");
    title.append(" ", tag);
  }
  info.append(title, sub);
  const fit = describeFit(model, models);
  if (fit) info.append(make("span", "model-fit", fit));
  info.append(badges);
  card.append(radio, info);
  card.addEventListener("click", () => chooseModel(model.id));
  record.append(card);
  const details = buildModelDetails(model);
  if (details) record.append(details);
  return record;
}

export function renderModels(models = state.app?.models || []) {
  if (!models.some((model) => model.id === state.selectedModelId)) {
    state.selectedModelId = models[0]?.id || null;
  }
  $("btnLaunchEvren").disabled = !state.selectedModelId;

  const search = $("modelSearch").value.trim().toLocaleLowerCase("tr");
  const sort = $("modelSort").dataset.value;
  const score = (model) => ({
    context: model.context_length,
    output: model.default_max_output_tokens,
    parameters: model.parameter_count,
    features: Object.keys(FEATURES).filter((key) => model.capabilities?.[key] === true).length,
  }[sort] ?? -1);
  const filtered = models.filter((model) => (
    (!search || [model.id, model.metadata?.source_model].some((name) => name?.toLocaleLowerCase("tr").includes(search)))
    && [...state.modelFeatures].every((feature) => model.capabilities?.[feature] === true)
  )).sort((a, b) => (sort === "name" ? 0 : score(b) - score(a)) || fmt.collator.compare(a.id, b.id));
  // İş seçildiyse o işe en uygun model başa gelir.
  let pick = null;
  if (state.modelTask) {
    const ranked = rankForTask(state.modelTask, models);
    pick = ranked[0]?.id || null;
    const order = new Map(ranked.map((model, index) => [model.id, index]));
    filtered.sort((a, b) => order.get(a.id) - order.get(b.id));
  }

  let summary = !models.length
    ? "Uyumlu model alınamadı. Anahtarınızı ve bağlantınızı kontrol edin."
    : filtered.length ? `${fmt.count.format(filtered.length)} model` : "Bu süzgeçlere uyan model yok.";
  if (state.selectedModelId && !filtered.some((model) => model.id === state.selectedModelId)) {
    summary += ` Seçili model: ${state.selectedModelId}.`;
  }
  $("modelResultCount").textContent = summary;
  $("btnClearModelFilters").hidden = !search && !state.modelFeatures.size;
  for (const button of $("modelFilters").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(state.modelFeatures.has(button.dataset.feature)));
  }

  for (const button of $("modelTasks").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.task === state.modelTask));
  }
  const task = TASKS[state.modelTask];
  $("modelTaskHint").textContent = task ? task.hint : "";
  $("modelTaskHint").hidden = !task;
  $("modelTaskWarning").textContent = task?.warning || "";
  $("modelTaskWarning").hidden = !task?.warning;
  const list = $("modelList");
  const focused = list.contains(document.activeElement) ? document.activeElement.dataset.model : null;
  list.replaceChildren(...filtered.map((model) => modelCard(model, models, model.id === pick)));
  updateModelSelection();
  if (focused) {
    const card = [...list.querySelectorAll(".model-card")].find((radio) => radio.dataset.model === focused);
    (card || $("modelSearch")).focus({ preventScroll: true });
  }
  renderLiveStatus(models);
}

export function updateModelCatalog(models) {
  if (state.app) state.app.models = models;
  renderModelFilters(models);
  renderModels(models);
  if (models.length && !state.live) refreshLiveStatus();
}

export async function loadStartupModels() {
  try {
    const res = await api("/api/models");
    if (state.app.models.length) return;
    if (res.status !== "ok") throw new Error(res.message);
    updateModelCatalog(res.models || []);
    if (state.selectedModelId && state.step === 5) refreshQuota();
  } catch (_) {
    if (!state.app.models.length) updateModelCatalog([]);
  }
}

function renderTaskButtons() {
  $("modelTasks").replaceChildren(...Object.entries(TASKS).map(([task, def]) => {
    const button = make("button", "btn btn-small model-task", def.label);
    button.type = "button";
    button.dataset.task = task;
    button.setAttribute("aria-pressed", "false");
    return button;
  }));
}

function bindModelDrawer() {
  const trigger = $("launchModelToggle");
  const drawer = $("modelDrawer");
  const shell = trigger.closest(".app-shell");
  trigger.addEventListener("click", () => {
    trigger.focus({ preventScroll: true });
    openDrawer("modelDrawer", $("modelSearch"));
    trigger.setAttribute("aria-expanded", "true");
    shell.inert = true;
  });
  $("btnCloseModelDrawer").addEventListener("click", () => closeAllDrawers());
  onDrawersClosed(() => {
    if (trigger.getAttribute("aria-expanded") !== "true") return;
    trigger.setAttribute("aria-expanded", "false");
    shell.inert = false;
  });
  drawer.addEventListener("keydown", (event) => {
    if (event.key !== "Tab") return;
    const focusable = [...drawer.querySelectorAll("button, a[href], input, summary")]
      .filter((element) => element.tabIndex >= 0 && !element.disabled && element.getClientRects().length
        && (element.matches("summary") || !element.closest("details:not([open])")));
    const first = focusable[0];
    const last = focusable.at(-1);
    if ((event.shiftKey && event.target === first) || (!event.shiftKey && event.target === last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  });
}

export function bindModels() {
  renderTaskButtons();
  bindModelDrawer();
  $("modelTasks").addEventListener("click", (event) => {
    const task = event.target.closest("button")?.dataset.task;
    if (!task) return;
    state.modelTask = state.modelTask === task ? null : task;
    renderModels();
    // Önerilen model hemen seçilir; kullanıcı isterse başka modele geçer.
    if (state.modelTask) {
      const top = rankForTask(task, state.app?.models || [])[0];
      if (top) chooseModel(top.id);
    }
  });
  // Her tuşta yeniden çizmek yerine yazmayı bitirmeyi kısa süre bekler.
  let searchTimer;
  $("modelSearch").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => renderModels(), 120);
  });
  bindChoiceMenu($("modelSort"), () => renderModels());
  $("modelFilters").addEventListener("click", (event) => {
    const feature = event.target.closest("button")?.dataset.feature;
    if (!feature) return;
    if (!state.modelFeatures.delete(feature)) state.modelFeatures.add(feature);
    renderModels();
  });
  $("btnClearModelFilters").addEventListener("click", () => {
    $("modelSearch").value = "";
    state.modelFeatures.clear();
    renderModels();
    $("modelSearch").focus();
  });
  $("modelList").addEventListener("keydown", (event) => {
    const directions = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 };
    const direction = directions[event.key];
    if (!direction || !event.target.matches(".model-card")) return;
    const radios = [...event.currentTarget.querySelectorAll(".model-card")];
    const next = radios[(radios.indexOf(event.target) + direction + radios.length) % radios.length];
    event.preventDefault();
    next.click();
    next.focus();
  });
}
