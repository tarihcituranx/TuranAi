(() => {
  "use strict";

  const TOKEN = document.querySelector('meta[name="evren-token"]')?.content || "";

  const state = {
    step: 1,
    maxReachedStep: 1,
    app: null,
    selectedModelId: null,
    modelFeatures: new Set(),
    termsVersion: 1,
    quotaRequest: 0,
    quotaTimer: null,
    quotaDailyTimer: null,
    lastQuotaCheck: 0,
  };

  const $ = (id) => document.getElementById(id);

  async function api(path, method = "GET", body = null) {
    const opts = {
      method,
      headers: {
        "X-Evren-Token": TOKEN,
        "Accept": "application/json",
      },
    };
    if (body !== null) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const resp = await fetch(path, opts);
    if (!resp.ok) {
      throw new Error(`İstek başarısız oldu (HTTP ${resp.status})`);
    }
    return resp.json();
  }

  function showFeedback(elId, text, isError = false) {
    const el = $(elId);
    if (!text) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.className = `inline-feedback ${isError ? "err" : "ok"}`;
    el.textContent = text;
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
        showFeedback("keyRevealFeedback", "Anahtar 30 saniye sonra gizlenir.");
        hideTimer = setTimeout(() => dialog.close(), 30000);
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

  function setStep(n, showSystem = false) {
    const previous = state.step;
    state.step = n;
    $("startupStatus").hidden = true;
    if (n > state.maxReachedStep) state.maxReachedStep = n;
    if (previous === 5 && n !== 5) {
      clearTimeout(state.quotaTimer);
      clearTimeout(state.quotaDailyTimer);
    }

    for (let i = 1; i <= 5; i++) {
      const panel = $(`step-${i}`);
      if (panel) panel.hidden = i !== n;
    }
    if (n === 1) setWelcomeView(showSystem);
    $("stepList").hidden = Boolean(state.app?.ready);
    $("btnOpenExpert").hidden = Boolean(state.app?.ready);
    $("btnBackTo3").textContent = state.app?.ready ? "Modellere dön" : "Geri";

    document.querySelectorAll(".step-item").forEach((li) => {
      const s = Number(li.dataset.step);
      li.classList.toggle("active", s === n);
      li.classList.toggle("done", s < n || (state.app?.ready && s < 5));
      const canJump = s <= state.maxReachedStep || (state.app?.ready && s >= 4);
      li.classList.toggle("clickable", canJump);
    });
    if (n === 5 && previous !== 5) refreshQuota();
  }

  function setWelcomeView(showSystem) {
    $("welcomeIntro").hidden = showSystem;
    $("welcomeSystem").hidden = !showSystem;
    $("btnBackToIntro").hidden = !showSystem;
    $("btnReviewSystem").hidden = showSystem;
    $("btnStartSetup").hidden = !showSystem;
  }

  function updateRailSkillPill(eco) {
    const pill = $("skillCountPill");
    const count = eco?.total_skills || 0;
    pill.textContent = count > 0 ? `${count} beceri` : "Hazır";
  }

  function renderWelcome() {
    const a = state.app;
    if (!a) return;
    $("welcomeOs").textContent = a.os_label;
    $("welcomeArch").textContent = `${a.native_arch || a.arch} (${a.is_64bit_os ? "64" : "32"} bit)`;
    $("welcomeBuildRow").hidden = !a.system_build;
    $("welcomeBuildLabel").textContent = a.os_key === "windows" ? "Sistem derlemesi" : "Çekirdek sürümü";
    $("welcomeBuild").textContent = a.system_build || "";
    $("welcomeClaude").textContent = a.claude_installed
      ? (a.claude_version ? `${a.claude_version} kurulu` : "Kurulu ve hazır")
      : "Henüz kurulu değil";
    const totalSkills = a.ecosystem?.total_skills || 0;
    const roots = a.ecosystem?.discovered_roots?.length || 0;
    $("welcomeSkills").textContent = totalSkills > 0
      ? `${totalSkills} beceri hazır`
      : (roots > 0 ? `${roots} mevcut AI beceri klasörü bulundu, eşitlenecek` : "EVREN becerisi yüklenecek");

    const is32 = a.is_64bit_os === false;
    $("warn32Bit").hidden = !is32;
    $("btnStartSetup").disabled = is32;
  }

  const modelFeatures = {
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
  const modelCollator = new Intl.Collator("tr", { numeric: true, sensitivity: "base" });

  function renderModelFilters(models) {
    const filters = $("modelFilters");
    filters.replaceChildren();
    for (const [feature, label] of Object.entries(modelFeatures)) {
      const supported = models.filter((model) => model.capabilities?.[feature] === true).length;
      if (!supported || supported === models.length) {
        state.modelFeatures.delete(feature);
        continue;
      }
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-small model-filter";
      button.dataset.feature = feature;
      button.textContent = label;
      filters.append(button);
    }
  }

  function formatParameters(value) {
    if (!Number.isFinite(value)) return null;
    if (value >= 1e9) return `${quotaCredit.format(value / 1e9)}B`;
    if (value >= 1e6) return `${quotaCredit.format(value / 1e6)}M`;
    return quotaCount.format(value);
  }

  function buildModelDetails(model) {
    const caps = model.capabilities || {};
    const metadata = model.metadata || {};
    const pricing = model.pricing || {};
    const scale = pricing.price_unit === "token" ? 1e6 : 1;
    const unit = pricing.price_unit === "token" ? `${pricing.currency || "CR"} / milyon token` : [pricing.currency, pricing.price_unit].filter(Boolean).join(" / ");
    const price = (value) => {
      const number = quotaNumber(value);
      return number === null ? null : `${quotaCredit.format(number * scale)} ${unit}`.trim();
    };
    const parameters = formatParameters(model.parameter_count);
    const active = formatParameters(model.active_parameters_from_name);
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
    const rows = [
      ["Kaynak model", metadata.source_model],
      ["Yayıncı", metadata.owned_by],
      ["Mimari", metadata.architecture],
      ["Hassasiyet", metadata.precision],
      ["Lisans", metadata.license],
      ["Parametre sayısı", parameters && `${parameters}${model.parameters_from_name ? " (model adından)" : ""}`],
      ["Etkin parametre", active && `${active} (model adından)`],
      ["Kipler", (model.modalities || []).map((item) => ({ text: "Metin", image: "Görsel", audio: "Ses" }[item] || item)).join(", ")],
      ["Akıl yürütme düzeyleri", caps.reasoning_effort_values?.join(", ")],
      ["Düzey eşlemeleri", aliases.join(", ")],
      ...limits.map(([label, value]) => [label, Number.isFinite(value) ? quotaCount.format(value) : null]),
      ["Girdi ücreti", price(pricing.prompt_token_price)],
      ["Önbellekten girdi ücreti", price(pricing.cached_prompt_token_price)],
      ["Çıktı ücreti", price(pricing.completion_token_price)],
      ["Düşünme ücreti", price(pricing.reasoning_token_price)],
    ].filter(([, value]) => value != null && value !== "");
    if (!rows.length) return null;
    const details = document.createElement("details");
    details.className = "model-details";
    const heading = document.createElement("summary");
    heading.textContent = "Teknik ayrıntılar";
    const list = document.createElement("dl");
    for (const [label, value] of rows) {
      const row = document.createElement("div");
      const name = document.createElement("dt");
      const description = document.createElement("dd");
      name.textContent = label;
      description.textContent = value;
      row.append(name, description);
      list.append(row);
    }
    details.append(heading, list);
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
    const menu = $("launchModel");
    const option = [...menu.querySelectorAll("button")].find((button) => button.dataset.choice === state.selectedModelId);
    if (option) selectChoice(menu, option);
    return radios;
  }

  function chooseModel(id) {
    if (!id || state.selectedModelId === id) return;
    state.selectedModelId = id;
    updateModelSelection();
    if (state.step === 5) refreshQuota();
  }

  function updateModelCatalog(models) {
    if (state.app) state.app.models = models;
    const choices = models.map((model) => {
      const option = document.createElement("button");
      option.type = "button";
      option.dataset.choice = model.id;
      option.textContent = model.id;
      return option;
    });
    const menu = $("launchModel");
    $("launchModelOptions").replaceChildren(...choices);
    menu.hidden = !choices.length;
    renderModelFilters(models);
    renderModels(models);
  }

  async function loadStartupModels() {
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

  function renderModels(models = state.app?.models || []) {
    const box = $("modelList");
    box.replaceChildren();
    if (!models.some((model) => model.id === state.selectedModelId)) {
      state.selectedModelId = models[0]?.id || null;
    }
    $("btnLaunchEvren").disabled = !state.selectedModelId;

    const search = $("modelSearch").value.trim().toLowerCase();
    const sort = $("modelSort").dataset.value;
    const value = (model) => ({
      context: model.context_length,
      output: model.default_max_output_tokens,
      parameters: model.parameter_count,
      features: Object.keys(modelFeatures).filter((key) => model.capabilities?.[key] === true).length,
    }[sort] ?? -1);
    const filtered = models.filter((model) => (
      (!search || [model.id, model.metadata?.source_model].some((name) => name?.toLowerCase().includes(search)))
      && [...state.modelFeatures].every((feature) => model.capabilities?.[feature] === true)
    )).sort((first, second) => (sort === "name" ? 0 : value(second) - value(first)) || modelCollator.compare(first.id, second.id));

    $("modelResultCount").textContent = !models.length
      ? "Uyumlu model alınamadı. Anahtarını ve bağlantını kontrol et."
      : filtered.length ? `${quotaCount.format(filtered.length)} model` : "Bu filtrelere uyan model yok.";
    if (state.selectedModelId && !filtered.some((model) => model.id === state.selectedModelId)) {
      $("modelResultCount").textContent += ` Seçili model ${state.selectedModelId}.`;
    }
    $("btnClearModelFilters").hidden = !search && !state.modelFeatures.size;
    for (const button of $("modelFilters").querySelectorAll("button")) {
      button.setAttribute("aria-pressed", String(state.modelFeatures.has(button.dataset.feature)));
    }

    for (const model of filtered) {
      const record = document.createElement("article");
      record.className = "model-record";
      const card = document.createElement("button");
      card.type = "button";
      card.className = "model-card";
      card.dataset.model = model.id;
      card.setAttribute("role", "radio");
      card.setAttribute("aria-label", model.id);

      const radio = document.createElement("span");
      radio.className = "model-radio";
      radio.setAttribute("aria-hidden", "true");
      const info = document.createElement("span");
      const title = document.createElement("strong");
      title.className = "model-title";
      title.textContent = model.id;
      const sub = document.createElement("span");
      sub.className = "model-sub";
      const params = formatParameters(model.parameter_count);
      const specs = [
        Number.isFinite(model.context_length) && `${quotaCount.format(model.context_length)} token bağlam`,
        Number.isFinite(model.default_max_output_tokens) && `${quotaCount.format(model.default_max_output_tokens)} varsayılan çıktı`,
        params && `${params} parametre${model.parameters_from_name ? " (model adından)" : ""}`,
      ];
      sub.textContent = specs.filter(Boolean).join("  /  ");
      const badges = document.createElement("span");
      badges.className = "model-badges";
      for (const [feature, label] of Object.entries(modelFeatures)) {
        if (model.capabilities?.[feature] !== true) continue;
        const badge = document.createElement("span");
        badge.className = "badge";
        badge.textContent = label;
        badges.append(badge);
      }
      if (model.peak_active) {
        const badge = document.createElement("span");
        badge.className = "badge badge-peak";
        badge.textContent = model.peak_multiplier > 1
          ? `Yoğun saat ${quotaCredit.format(model.peak_multiplier)}×` : "Yoğun saat";
        badges.append(badge);
      }
      info.append(title, sub, badges);
      card.append(radio, info);
      card.addEventListener("click", () => chooseModel(model.id));
      record.append(card);
      const details = buildModelDetails(model);
      if (details) record.append(details);
      box.append(record);
    }
    updateModelSelection();
  }

  function selectChoice(menu, option) {
    menu.dataset.value = option?.dataset.choice || "";
    menu.querySelector("[data-choice-label]").textContent = option?.textContent || "Araç seç";
    for (const button of menu.querySelectorAll("button[data-choice]")) {
      button.setAttribute("aria-pressed", String(button === option));
    }
  }

  function bindChoiceMenu(menu, onChange) {
    const toggle = menu.querySelector("summary");
    const options = menu.querySelector(".choice-options");
    const scrollPanel = menu.closest(".panel-body, .drawer-body");
    const panel = scrollPanel || menu.closest(".stage");
    const positionOptions = () => {
      if (!menu.open) return;
      const trigger = toggle.getBoundingClientRect();
      const viewport = panel.getBoundingClientRect();
      const above = trigger.top - Math.max(0, viewport.top) - 8;
      const below = Math.min(window.innerHeight, viewport.bottom) - trigger.bottom - 8;
      const opensUp = below < options.scrollHeight && above > below;
      menu.classList.toggle("opens-up", opensUp);
      options.style.maxHeight = `${Math.max(48, opensUp ? above : below)}px`;
    };

    menu.addEventListener("toggle", positionOptions);
    scrollPanel?.addEventListener("scroll", positionOptions, { passive: true });
    window.addEventListener("resize", positionOptions);
    document.addEventListener("click", (event) => {
      if (menu.open && !menu.contains(event.target)) menu.open = false;
    });
    menu.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !menu.open) return;
      event.stopPropagation();
      menu.open = false;
      toggle.focus({ preventScroll: true });
    });
    options.addEventListener("click", (event) => {
      const option = event.target.closest("button[data-choice]");
      if (!option) return;
      selectChoice(menu, option);
      menu.open = false;
      toggle.focus({ preventScroll: true });
      onChange?.(menu.dataset.value);
    });
  }

  // ---------- Adım 2: Kurulum İş Akışı ----------
  async function runInstallStep() {
    setStep(2);
    showFeedback("installFeedback", "");
    $("btnRetryInstall").hidden = true;
    $("btnAfterInstall").disabled = true;
    $("installLogBox").textContent = "";
    updateInstallProgress(2, "Kurulum başlatılıyor...");

    try {
      const { job_id } = await api("/api/start-install", "POST", {});
      pollInstallJob(job_id);
    } catch (err) {
      showFeedback("installFeedback", `Kurulum başlatılamadı: ${err.message}`, true);
      $("btnRetryInstall").hidden = false;
    }
  }

  function updateInstallProgress(pct, stage) {
    $("installStageText").textContent = stage;
    $("installPctText").textContent = `${pct}%`;
    $("installProgressFill").style.width = `${pct}%`;
    $("installProgressBar").setAttribute("aria-valuenow", String(pct));

    const ms1 = $("msClaude");
    const ms2 = $("msSkills");
    const ms3 = $("msShortcuts");
    ms1.className = `milestone ${pct >= 90 ? "done" : "active"}`;
    ms2.className = `milestone ${pct >= 100 ? "done" : (pct >= 90 ? "active" : "")}`;
    ms3.className = `milestone ${pct >= 100 ? "done" : (pct >= 88 ? "active" : "")}`;
  }

  async function pollInstallJob(jobId) {
    try {
      const job = await api(`/api/job/${jobId}`);
      updateInstallProgress(job.percent, job.stage);
      if (job.logs && job.logs.length) {
        const box = $("installLogBox");
        box.textContent = job.logs.join("\n");
        box.scrollTop = box.scrollHeight;
      }
      if (job.status === "running") {
        setTimeout(() => pollInstallJob(jobId), 350);
        return;
      }
      if (job.status === "error") {
        showFeedback("installFeedback", job.error || "Kurulum tamamlanamadı.", true);
        $("installLogDetails").open = true;
        $("btnRetryInstall").hidden = false;
        return;
      }
      state.app = await api("/api/state");
      updateRailSkillPill(state.app.ecosystem);
      renderWelcome();
      const extra = job.result?.imported_skills > 0
        ? ` (${job.result.imported_skills} mevcut beceri bağlandı)`
        : "";
      showFeedback("installFeedback", `Kurulum tamamlandı${extra}. Devam edebilirsiniz.`);
      $("btnAfterInstall").disabled = false;
      $("btnAfterInstall").focus();
    } catch (err) {
      showFeedback("installFeedback", `Durum okunamadı: ${err.message}`, true);
      $("btnRetryInstall").hidden = false;
    }
  }

  // ---------- Adım 4: Anahtar & Kullanım Şartları ----------
  async function verifyKey() {
    const raw = $("apiKeyInput").value.trim();
    if (!raw) {
      showFeedback("keyFeedback", "Lütfen önce anahtarı kutuya yapıştırın.", true);
      return;
    }
    const btn = $("btnVerifyKey");
    btn.disabled = true;
    showFeedback("keyFeedback", "Anahtar EVREN sunucusunda doğrulanıyor...");

    try {
      const res = await api("/api/verify-key", "POST", { key: raw });
      if (res.status === "error") {
        showFeedback("keyFeedback", res.message, true);
        return;
      }
      if (res.status === "terms_required") {
        state.termsVersion = res.terms_version || 1;
        $("termsContentBox").textContent = res.terms_content || "";
        $("termsAgreeCheck").checked = false;
        $("btnAcceptTerms").disabled = true;
        showFeedback("termsFeedback", "");
        openDrawer("termsDrawer");
        return;
      }
      onKeySaved(res);
    } catch (err) {
      showFeedback("keyFeedback", `Bağlantı hatası: ${err.message}`, true);
    } finally {
      btn.disabled = false;
    }
  }

  async function acceptTerms() {
    if (!$("termsAgreeCheck").checked) return;
    const btn = $("btnAcceptTerms");
    btn.disabled = true;
    try {
      const res = await api("/api/accept-terms", "POST", {
        version: state.termsVersion,
        agreed: true,
      });
      if (res.status !== "ok") {
        showFeedback("termsFeedback", res.message || "Onay tamamlanamadı.", true);
        btn.disabled = false;
        return;
      }
      closeAllDrawers();
      onKeySaved(res);
    } catch (err) {
      showFeedback("termsFeedback", err.message, true);
      btn.disabled = false;
    }
  }

  function onKeySaved(res) {
    $("apiKeyInput").value = "";
    if (state.app) {
      state.app.has_key = true;
      state.app.models = res.models || [];
      state.app.ready = true;
    }
    showFeedback("keyFeedback", `Anahtar güvenle kaydedildi (${res.storage_method}).`);
    renderQuota({});
    $("quotaChecked").hidden = true;
    updateModelCatalog(res.models || []);
    setStep(5);
  }

  const quotaCount = new Intl.NumberFormat("tr-TR");
  const quotaCredit = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 4 });
  const quotaPercent = new Intl.NumberFormat("tr-TR", { style: "percent", maximumFractionDigits: 2 });
  const quotaDate = new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" });

  function quotaNumber(value) {
    if (typeof value !== "number" && !(typeof value === "string" && value.trim())) return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function quotaValue(value, formatter = quotaCount) {
    const number = quotaNumber(value);
    return number === null ? "—" : formatter.format(number);
  }

  function quotaTime(id, value) {
    const element = $(id);
    const timestamp = Date.parse(value);
    if (Number.isFinite(timestamp)) {
      element.dateTime = new Date(timestamp).toISOString();
      element.textContent = quotaDate.format(timestamp);
    } else {
      element.removeAttribute("datetime");
      element.textContent = "—";
    }
    return timestamp;
  }

  function quotaPair(used, limit) {
    if (quotaNumber(used) === null && quotaNumber(limit) === null) return "—";
    return `${quotaValue(used)} / ${quotaValue(limit)}`;
  }

  function renderQuotaWindow(quota) {
    clearTimeout(state.quotaTimer);
    const panel = $("quotaRate");
    const timer = $("quotaCountdown");
    const detail = $("quotaRateDetail");
    const minutes = quotaNumber(quota.window_minutes);
    const cap = quotaNumber(quota.cap);
    const used = quotaNumber(quota.used_tokens);
    const full = cap !== null && cap > 0 && used !== null && used >= cap;
    panel.hidden = !full;
    timer.hidden = true;
    if (!full) return;

    $("quotaRateTitle").textContent = minutes > 0
      ? `${quotaValue(minutes)} dakikalık token sınırı doldu`
      : "Token sınırı doldu";
    const reset = Date.parse(quota.reset_at);
    if (!Number.isFinite(reset) || reset <= Date.now()) {
      detail.textContent = "Güncel yenilenme zamanı için kotayı yenile.";
      return;
    }

    const tick = () => {
      const left = Math.ceil((reset - Date.now()) / 1000);
      if (left <= 0) {
        timer.hidden = true;
        detail.textContent = "Yenilenme zamanı geldi. Kota kontrol ediliyor…";
        if (state.step === 5 && !$("btnRefreshQuota").disabled) refreshQuota();
        return;
      }
      timer.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
      timer.hidden = false;
      if (state.step === 5) state.quotaTimer = setTimeout(tick, Math.min(1000, reset - Date.now()));
    };
    detail.textContent = `İlk yenilenme ${quotaDate.format(reset)}. Kota o anda tekrar kontrol edilir.`;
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

    const pad = (value) => String(value).padStart(2, "0");
    let refreshed = false;
    const tick = () => {
      const left = Math.ceil((resetTs - Date.now()) / 1000);
      if (left <= 0) {
        element.hidden = false;
        element.classList.add("is-done");
        element.textContent = "Yenilenme zamanı geldi";
        if (!refreshed && state.step === 5 && !$("btnRefreshQuota").disabled) {
          refreshed = true;
          refreshQuota();
        }
        return;
      }
      const hours = Math.floor(left / 3600);
      const minutes = Math.floor((left % 3600) / 60);
      const seconds = left % 60;
      element.hidden = false;
      element.classList.remove("is-done");
      element.textContent = `${hours} sa ${pad(minutes)} dk ${pad(seconds)} sn sonra yenilenir`;
      state.quotaDailyTimer = setTimeout(tick, Math.min(1000, resetTs - Date.now()));
    };
    tick();
  }

  function renderQuota(quota) {
    const remaining = quotaNumber(quota.daily_remaining_tokens);
    const limit = quotaNumber(quota.daily_limit_tokens);
    const hasMeter = limit > 0 && remaining !== null;
    const available = Object.values(quota).some((value) => value != null && value !== "");
    $("quotaMetrics").hidden = !available;
    $("btnQuotaDetails").hidden = !available;
    if (!available) setQuotaDetails(false);
    $("quotaRemaining").textContent = quotaValue(remaining);
    $("quotaLimit").hidden = limit === null;
    $("quotaLimit").textContent = `${quotaValue(limit)} günlük limit`;
    $("quotaMeterWrap").hidden = !hasMeter;
    if (hasMeter) $("quotaMeter").value = Math.max(0, Math.min(100, 100 * remaining / limit));
    $("quotaCredit").textContent = quotaValue(quota.remaining_cr, quotaCredit);
    const dailyReset = quotaTime("quotaDailyReset", quota.daily_reset_at);
    quotaTime("quotaWindowReset", quota.reset_at);
    renderDailyCountdown(dailyReset);

    const levels = { ok: "Normal", warn: "Yüksek", critical: "Kritik", unknown: "Bilinmiyor" };
    const details = {
      quotaWindow: quotaNumber(quota.window_minutes) === null ? "—" : `${quotaValue(quota.window_minutes)} dk`,
      quotaWindowUsed: quotaValue(quota.used_tokens),
      quotaWindowCap: quotaValue(quota.cap),
      quotaWindowUsage: quotaValue(quota.usage_ratio, quotaPercent),
      quotaWindowLevel: typeof quota.level === "string" && Object.hasOwn(levels, quota.level) ? levels[quota.level] : "—",
      quotaDailyUsed: quotaValue(quota.daily_used_tokens),
      quotaHeld: quotaNumber(quota.held_cr) === null ? "—" : `${quotaValue(quota.held_cr, quotaCredit)} CR`,
      quotaConcurrent: quotaPair(quota.concurrent_requests, quota.concurrency_limit),
      quotaModel: quota.model || "—",
      quotaModelConcurrent: quotaPair(quota.model_concurrent_requests, quota.model_concurrency_limit),
      quotaFairShare: typeof quota.fair_share_active === "boolean" ? (quota.fair_share_active ? "Etkin" : "Kapalı") : "—",
    };
    for (const [id, value] of Object.entries(details)) $(id).textContent = value;
    renderQuotaWindow(quota);
    return available;
  }

  function setQuotaDetails(expanded) {
    $("btnQuotaDetails").setAttribute("aria-expanded", String(expanded));
    $("quotaDetails").hidden = !expanded;
  }

  async function refreshQuota() {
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
        return;
      }
      status.hidden = renderQuota(res.quota);
      status.textContent = status.hidden ? "" : "EVREN kota bilgisi göndermedi.";
      state.lastQuotaCheck = Date.now();
      quotaTime("quotaCheckedAt", new Date(state.lastQuotaCheck).toISOString());
      $("quotaChecked").hidden = false;
    } catch (_err) {
      if (request === state.quotaRequest) status.textContent = "Kota alınamadı. Yenile düğmesiyle tekrar dene.";
    } finally {
      if (request === state.quotaRequest) btn.disabled = false;
    }
  }

  // ---------- Adım 5: Başlatma ----------
  async function launchEvren() {
    const btn = $("btnLaunchEvren");
    btn.disabled = true;
    showFeedback("launchFeedback", "");
    try {
      const res = await api("/api/launch", "POST", {
        model_id: state.selectedModelId,
        workdir: $("workdirInput").value.trim(),
        permission_mode: document.querySelector('input[name="launchPermission"]:checked').value,
      });
      if (res.status !== "ok") {
        showFeedback("launchFeedback", res.message || "Başlatılamadı.", true);
        return;
      }
      showFeedback("launchFeedback", "Evren Code yeni terminal penceresinde açıldı. Bu pencereyi kapatabilirsiniz.");
    } catch (err) {
      showFeedback("launchFeedback", `Başlatma hatası: ${err.message}`, true);
    } finally {
      btn.disabled = false;
    }
  }

  // ---------- Çekmeceler: Uzman Modu & Sorun Giderme ----------
  function openDrawer(id) {
    closeAllDrawers();
    $("drawerBackdrop").hidden = false;
    $(id).hidden = false;
  }

  function closeAllDrawers() {
    $("drawerBackdrop").hidden = true;
    ["termsDrawer", "expertDrawer", "doctorDrawer", "privacyDrawer"].forEach((id) => {
      $(id).hidden = true;
    });
  }

  function renderExpertDrawer() {
    const a = state.app;
    if (!a) return;
    const eco = a.ecosystem || {};
    const ecoBox = $("ecoSummaryBox");
    ecoBox.textContent = "";

    const line1 = document.createElement("div");
    const strong1 = document.createElement("strong");
    strong1.textContent = `${eco.total_skills || 0} aktif beceri`;
    line1.append(strong1, ` Evren Code içinde kullanıma hazır.`);

    const line2 = document.createElement("div");
    line2.style.marginTop = "4px";
    ecoBox.append(line1);
    if (eco.shared_hub) {
      line2.textContent = `Ortak merkez: ${eco.shared_hub}`;
      ecoBox.append(line2);
    }

    const skillList = $("skillList");
    skillList.replaceChildren();
    const skills = [...(eco.skills || [])].sort((first, second) => modelCollator.compare(first.name, second.name));
    if (!skills.length) {
      const row = document.createElement("li");
      row.textContent = "Yerel beceri bulunamadı.";
      skillList.append(row);
    }
    for (const skill of skills) {
      const row = document.createElement("li");
      const header = document.createElement("div");
      const name = document.createElement("strong");
      const category = document.createElement("span");
      name.textContent = skill.name;
      category.className = "badge";
      category.textContent = skill.category || "Kategorisiz";
      if (skill.inferred_category) category.title = "Beceri adına göre otomatik kategori";
      header.append(name, category);
      row.append(header);
      if (skill.description) {
        const description = document.createElement("p");
        description.textContent = skill.description;
        row.append(description);
      }
      skillList.append(row);
    }

    // Kodlama araçları listesi
    const tbox = $("devToolsList");
    tbox.innerHTML = "";
    (a.dev_tools || []).forEach((t) => {
      const row = document.createElement("div");
      row.className = "tool-item";
      const lbl = document.createElement("label");
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = t.id;
      cb.className = "dev-tool-check";
      cb.checked = !t.installed;
      cb.disabled = t.installed;
      const span = document.createElement("span");
      span.textContent = t.label;
      lbl.append(cb, span);

      const badge = document.createElement("span");
      badge.className = "badge";
      badge.style.color = t.installed ? "var(--ok)" : "var(--warn)";
      badge.textContent = t.installed ? `Kurulu (${t.version || "hazır"})` : "Kurulu değil";
      row.append(lbl, badge);
      tbox.appendChild(row);
    });

    // Bilgisayarda tespit edilen diğer AI CLI araçları
    const otherClis = (eco.clis || []).filter((c) => c.installed && c.id !== "claude");
    const extBox = $("externalCliBox");
    const menu = $("externalCliSelect");
    const options = otherClis.map((cli) => {
      const option = document.createElement("button");
      option.type = "button";
      option.dataset.choice = cli.id;
      option.textContent = cli.name;
      if (cli.path) option.title = cli.path;
      return option;
    });
    $("externalCliOptions").replaceChildren(...options);
    selectChoice(menu, options.find((option) => option.dataset.choice === menu.dataset.value) || options[0]);
    menu.open = false;
    extBox.hidden = !options.length;
  }

  function selectedMissingTools() {
    return Array.from(document.querySelectorAll(".dev-tool-check:checked")).map((el) => el.value);
  }

  async function triggerToolInstall(mode) {
    showFeedback("expertFeedback", "");
    const chosen = selectedMissingTools();
    if (mode === "auto" && chosen.length === 0) {
      showFeedback("expertFeedback", "Kurulacak eksik bir araç seçilmedi (tüm seçili araçlar zaten kurulu).");
      return;
    }

    try {
      const payload = {
        mode,
        tools: chosen,
        workdir: $("workdirInput").value.trim() || state.app?.workdir,
        model_id: state.selectedModelId,
        cli_id: $("externalCliSelect").dataset.value || "",
      };
      const res = await api("/api/install-tools", "POST", payload);
      if (res.status === "error") {
        showFeedback("expertFeedback", res.message, true);
        return;
      }
      if (res.status === "launched") {
        showFeedback("expertFeedback", res.message);
        return;
      }
      if (res.status === "job") {
        $("toolsJobCard").hidden = false;
        $("toolsLogBox").textContent = "";
        pollToolsJob(res.job_id);
      }
    } catch (err) {
      showFeedback("expertFeedback", err.message, true);
    }
  }

  async function pollToolsJob(jobId) {
    const job = await api(`/api/job/${jobId}`);
    $("toolsStageText").textContent = job.stage;
    $("toolsPctText").textContent = `${job.percent}%`;
    $("toolsProgressFill").style.width = `${job.percent}%`;
    if (job.logs) {
      $("toolsLogBox").textContent = job.logs.join("\n");
      $("toolsLogBox").scrollTop = $("toolsLogBox").scrollHeight;
    }
    if (job.status === "running") {
      setTimeout(() => pollToolsJob(jobId), 500);
      return;
    }
    if (job.status === "error") {
      showFeedback("expertFeedback", job.error || "Paket kurulumu tamamlanamadı.", true);
      return;
    }
    if (job.result?.dev_tools && state.app) {
      state.app.dev_tools = job.result.dev_tools;
      renderExpertDrawer();
    }
    showFeedback("expertFeedback", "Paket kurulum adımları tamamlandı.");
  }

  async function refreshDoctor() {
    const list = $("doctorList");
    list.innerHTML = "<li class='doctor-item'>Kontrol ediliyor...</li>";
    try {
      const res = await api("/api/doctor", "POST", {});
      list.innerHTML = "";
      (res.checks || []).forEach((c) => {
        const li = document.createElement("li");
        li.className = "doctor-item";
        const b = document.createElement("span");
        b.className = `doc-badge ${c.ok ? "ok" : "fail"}`;
        b.textContent = c.ok ? "✓" : "✗";
        const t = document.createElement("span");
        t.textContent = c.text;
        li.append(b, t);
        list.appendChild(li);
      });
      if (state.app) {
        state.app.dev_tools = res.dev_tools || state.app.dev_tools;
        state.app.ecosystem = res.ecosystem || state.app.ecosystem;
        updateRailSkillPill(state.app.ecosystem);
      }
    } catch (err) {
      list.innerHTML = "";
      const li = document.createElement("li");
      li.className = "doctor-item";
      li.textContent = `Kontrol hatası: ${err.message}`;
      list.appendChild(li);
    }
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
        showFeedback("historyBackupFeedback", "Parolalar eşleşmiyor.", true);
        confirmation.focus();
        return;
      }
      const body = { password: password.value };
      form.reset();
      save.disabled = true;
      showFeedback("historyBackupFeedback", "Klasörü seç, yedek şifrelenerek kaydedilecek.");
      try {
        const result = await api("/api/export-history", "POST", body);
        if (!dialog.open) return;
        if (result.status === "cancelled") {
          showFeedback("historyBackupFeedback", "");
        } else if (result.status === "ok") {
          showFeedback("historyBackupFeedback", `${result.count} kayıt yedeklendi. ${result.path}`);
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

  function bindLaunchOptions() {
    const descriptions = {
      plan: "Claude Code dosyaları okur, arama yapar ve bir çalışma planı hazırlar; dosyaları değiştirmez ve komut çalıştırmaz. Kodu düzenlemeye başlamak için Onaylı veya Tam yetki moduna geçmeniz gerekir.",
      manual: "Claude Code dosya düzenlemeleri, komutlar ve terminal işlemleri için izin ister; her adımı siz onaylarsınız. Günlük kullanım için önerilen mod budur, ancak onay istemleri işi yavaşlatabilir.",
      bypassPermissions: "Claude Code izin sorularını atlar ve önerdiği işlemleri doğrudan uygular. İş hızlı ilerler; ancak yanlış bir dosya değişikliği veya komut da onay beklemeden çalışır. Yalnızca güvendiğiniz bir klasörde kullanın.",
    };
    const fieldset = document.querySelector(".launch-permissions");
    const remember = $("rememberPermission");
    const radios = [...fieldset.querySelectorAll('input[name="launchPermission"]')];
    const optionLabels = [...fieldset.querySelectorAll(".permission-option")];
    const prefs = state.app?.prefs || {};

    const savePrefs = (body) => {
      api("/api/prefs", "POST", body).catch(() => {});
    };

    const syncSelected = () => {
      optionLabels.forEach((label) => {
        label.classList.toggle("is-selected", Boolean(label.querySelector("input")?.checked));
      });
    };

    const selectMode = (mode) => {
      const input = radios.find((radio) => radio.value === mode) || radios.find((radio) => radio.value === "manual");
      if (input) input.checked = true;
      $("permissionSummary").textContent = descriptions[input?.value] || descriptions.manual;
      syncSelected();
    };

    // Seçim sunucudaki ui_prefs.json dosyasından geri yüklenir; böylece
    // uygulama her açılışta farklı bir yerel port kullansa da korunur.
    remember.checked = prefs.remember_permission !== false;
    selectMode(remember.checked ? (prefs.permission_mode || "manual") : "manual");

    fieldset.addEventListener("change", (event) => {
      if (event.target.name === "launchPermission") {
        $("permissionSummary").textContent = descriptions[event.target.value] || descriptions.manual;
        syncSelected();
        savePrefs({
          permission_mode: event.target.value,
          remember_permission: remember.checked,
        });
      }
      if (event.target.id === "rememberPermission") {
        if (!remember.checked) selectMode("manual");
        savePrefs({
          remember_permission: remember.checked,
          permission_mode: remember.checked
            ? document.querySelector('input[name="launchPermission"]:checked').value
            : "manual",
        });
      }
    });

    $("btnMaximizeDetails").addEventListener("click", async () => {
      try {
        if (state.app.desktop_window) {
          const result = await api("/api/maximize", "POST", {});
          if (result.status !== "ok") throw new Error();
        } else {
          await document.documentElement.requestFullscreen();
        }
      } catch (_) {
        showFeedback("launchFeedback", "Ayrıntılar için pencerenin büyütme düğmesini kullan.");
      }
    });
  }

  async function checkUpdates() {
    const button = $("btnCheckUpdates");
    const download = $("btnDownloadUpdate");
    const status = $("updateStatus");
    if (button.disabled) return;
    button.disabled = true;
    download.hidden = true;
    status.hidden = false;
    status.textContent = "GitHub yayımları denetleniyor…";
    try {
      const result = await api("/api/update-info");
      if (result.status !== "ok") throw new Error();
      if (result.version) {
        status.textContent = result.verified_asset
          ? `v${result.version} indirilebilir.`
          : `v${result.version} yayımlandı. Doğrulanmış paketin durumuna GitHub’dan bak.`;
        download.hidden = !result.verified_asset;
      } else {
        status.textContent = "Daha yeni bir yayımlanmış sürüm bulunamadı.";
      }
    } catch (_) {
      status.textContent = "GitHub yayımları denetlenemedi. Yeniden deneyebilirsin.";
    } finally {
      button.disabled = false;
    }
  }

  // ---------- Başlangıç ve Olay Bağlantıları ----------
  async function init() {
    state.app = await api("/api/state?quick=1");
    $("aboutVersion").textContent = "v" + state.app.app_version;
    $("brandVersion").textContent = "v" + state.app.app_version;
    $("workdirInput").value = state.app.workdir || "";
    updateRailSkillPill(state.app.ecosystem);
    renderWelcome();

    if (state.app.ready) {
      state.maxReachedStep = 5;
      if (state.app.models.length) {
        updateModelCatalog(state.app.models);
      } else {
        $("launchModel").hidden = true;
        $("btnLaunchEvren").disabled = true;
        $("modelResultCount").textContent = "Modeller yükleniyor…";
        loadStartupModels();
      }
      setStep(5);
    } else {
      setStep(1);
    }

    // Sol ray tıklama
    document.querySelectorAll(".step-item").forEach((li) => {
      li.addEventListener("click", () => {
        const target = Number(li.dataset.step);
        if (target === 2) return;
        if (target <= state.maxReachedStep || (state.app?.ready && target >= 4)) {
          setStep(target);
        }
      });
    });

    $("btnReviewSystem").addEventListener("click", () => {
      setWelcomeView(true);
      $("welcomeSystemTitle").focus();
    });
    $("btnBackToIntro").addEventListener("click", () => {
      setWelcomeView(false);
      $("welcomeIntroTitle").focus();
    });
    $("btnStartSetup").addEventListener("click", runInstallStep);
    $("btnRetryInstall").addEventListener("click", runInstallStep);
    $("btnAfterInstall").addEventListener("click", () => setStep(3));

    $("btnOpenEvrenSite").addEventListener("click", () => api("/api/open-url", "POST", { kind: "site" }));
    $("btnBackTo2").addEventListener("click", () => setStep(1, true));
    $("btnDoneEdevlet").addEventListener("click", () => {
      setStep(4);
      $("apiKeyInput").focus();
    });

    $("btnOpenKeysPage").addEventListener("click", () => api("/api/open-url", "POST", { kind: "keys" }));
    $("btnPasteKey").addEventListener("click", async () => {
      try {
        if (navigator.clipboard && navigator.clipboard.readText) {
          const clip = (await navigator.clipboard.readText()).trim();
          if (clip) {
            $("apiKeyInput").value = clip;
            return;
          }
        }
      } catch (_) {
        // Sistem panosu yedeğine düş
      }
      const res = await api("/api/clipboard", "POST", {});
      if (res.text) {
        $("apiKeyInput").value = res.text;
      } else {
        showFeedback("keyFeedback", "Panoda yapıştırılacak metin bulunamadı. Önce anahtarı kopyalayın.", true);
      }
    });

    bindKeyReveal();
    $("btnToggleKey").addEventListener("click", () => {
      const inp = $("apiKeyInput");
      if (!inp.value && state.app?.has_key) {
        $("keyRevealDialog").showModal();
        return;
      }
      const show = inp.type === "password";
      inp.type = show ? "text" : "password";
      $("btnToggleKey").textContent = show ? "Gizle" : "Göster";
    });

    $("apiKeyInput").addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") verifyKey();
    });
    $("btnBackTo3").addEventListener("click", () => setStep(state.app?.ready ? 5 : 3));
    $("btnVerifyKey").addEventListener("click", verifyKey);

    $("termsAgreeCheck").addEventListener("change", (ev) => {
      $("btnAcceptTerms").disabled = !ev.target.checked;
    });
    $("btnAcceptTerms").addEventListener("click", acceptTerms);
    $("btnCloseTerms").addEventListener("click", closeAllDrawers);
    $("btnCancelTerms").addEventListener("click", closeAllDrawers);

    $("btnChangeKey").addEventListener("click", () => {
      setStep(4);
      $("apiKeyInput").focus();
    });
    $("btnRefreshQuota").addEventListener("click", () => refreshQuota());
    $("btnQuotaDetails").addEventListener("click", (event) => {
      setQuotaDetails(event.currentTarget.getAttribute("aria-expanded") !== "true");
    });
    $("modelSearch").addEventListener("input", () => renderModels());
    bindChoiceMenu($("modelSort"), () => renderModels());
    bindChoiceMenu($("externalCliSelect"));
    bindChoiceMenu($("launchModel"), chooseModel);
    bindLaunchOptions();
    bindHistoryBackup();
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
      const current = radios.indexOf(event.target);
      const next = radios[(current + direction + radios.length) % radios.length];
      event.preventDefault();
      next.click();
      next.focus();
    });
    $("btnPickFolder").addEventListener("click", async () => {
      const res = await api("/api/pick-folder", "POST", { current: $("workdirInput").value });
      if (res.path) $("workdirInput").value = res.path;
    });
    $("btnLaunchEvren").addEventListener("click", launchEvren);

    const openExpert = () => {
      renderExpertDrawer();
      openDrawer("expertDrawer");
    };
    $("btnOpenExpert").addEventListener("click", openExpert);
    $("btnOpenExpertFromLaunch").addEventListener("click", openExpert);
    $("btnCloseExpert").addEventListener("click", closeAllDrawers);

    $("btnSyncSkills").addEventListener("click", async () => {
      $("btnSyncSkills").disabled = true;
      try {
        const res = await api("/api/sync-skills", "POST", {});
        if (state.app && res.ecosystem) {
          state.app.ecosystem = res.ecosystem;
          updateRailSkillPill(res.ecosystem);
          renderExpertDrawer();
          showFeedback("expertFeedback", `Beceriler eşitlendi (${res.ecosystem.total_skills} aktif beceri).`);
        }
      } finally {
        $("btnSyncSkills").disabled = false;
      }
    });

    $("btnInstallToolsAuto").addEventListener("click", () => triggerToolInstall("auto"));
    $("btnInstallToolsEvren").addEventListener("click", () => triggerToolInstall("evren"));
    $("btnInstallToolsExternalCli").addEventListener("click", () => triggerToolInstall("cli"));

    $("btnOpenDoctor").addEventListener("click", () => {
      openDrawer("doctorDrawer");
      refreshDoctor();
    });
    $("btnCloseDoctor").addEventListener("click", closeAllDrawers);
    $("btnRefreshDoctor").addEventListener("click", refreshDoctor);

    $("btnOpenPrivacy").addEventListener("click", () => openDrawer("privacyDrawer"));
    $("btnOpenPrivacyInline").addEventListener("click", () => openDrawer("privacyDrawer"));
    $("btnClosePrivacy").addEventListener("click", closeAllDrawers);
    $("btnDismissPrivacy").addEventListener("click", closeAllDrawers);
    $("btnOpenGithubPrivacy").addEventListener("click", () => api("/api/open-url", "POST", { kind: "github" }));
    $("btnOpenAbout").addEventListener("click", () => $("aboutDialog").showModal());
    $("btnCloseAbout").addEventListener("click", () => $("aboutDialog").close());
    $("aboutDialog").addEventListener("click", async (event) => {
      const kind = event.target.closest("button[data-open-url]")?.dataset.openUrl;
      if (!kind) return;
      try {
        await api("/api/open-url", "POST", { kind });
      } catch (_) {
        $("updateStatus").hidden = false;
        $("updateStatus").textContent = "Bağlantı tarayıcıda açılamadı.";
      }
    });
    $("btnCheckUpdates").addEventListener("click", checkUpdates);
    $("btnDownloadUpdate").addEventListener("click", async () => {
      const button = $("btnDownloadUpdate");
      const status = $("updateStatus");
      button.disabled = true;
      status.textContent = "Paket için klasör seç…";
      try {
        const result = await api("/api/download-update", "POST", {});
        status.textContent = result.status === "ok" ? `Paket doğrulandı ve kaydedildi. ${result.path}`
          : result.status === "cancelled" ? "İndirme iptal edildi." : result.message;
      } catch (_) {
        status.textContent = "Paket indirilemedi.";
      } finally {
        button.disabled = false;
      }
    });
    checkUpdates();

    $("drawerBackdrop").addEventListener("click", closeAllDrawers);

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeAllDrawers();
    });

    // Tarayıcı sekmesi yedeği için canlı kalma sinyali
    setInterval(() => {
      api("/api/ping").catch(() => {});
    }, 12000);
    const refreshVisibleQuota = () => {
      if (state.step === 5 && !$("btnRefreshQuota").disabled &&
          Date.now() - state.lastQuotaCheck >= 3600000) refreshQuota();
    };
    setInterval(refreshVisibleQuota, 3600000);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) refreshVisibleQuota();
    });
  }

  init().catch((err) => {
    $("startupStatus").hidden = false;
    $("startupStatus").textContent = `Evren Code başlatılamadı. ${err.message}`;
  });
})();
