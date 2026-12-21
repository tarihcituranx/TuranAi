// TuranX Code arayüzünün giriş noktası: durumu yükler ve bütün bölümleri bağlar.
//
//   core.js         ortak durum, sunucu çağrısı, yardımcılar
//   format.js       sayı ve tarih biçimleri
//   steps.js        adım geçişleri ve sol yörünge
//   install.js      Adım 2: kurulum
//   key.js          Adım 4: anahtar ve kullanım şartları
//   models.js       model kataloğu
//   quota.js        hesap kotası
//   launch.js       Adım 5: oturumu başlatma
//   expert.js       Uzman ve Sorun giderme çekmeceleri
//   dialogs.js      yedek, hakkında, gizlilik
//   drawers.js      çekmece açma/kapama
//   choice-menu.js  açılır seçim menüleri

import { $, api, errorText, openExternal, state } from "./core.js";
import { bindDialogs } from "./dialogs.js";
import { bindDrawers } from "./drawers.js";
import { bindErrorLog } from "./error-log.js";
import { bindExpert } from "./expert.js";
import { bindInstall } from "./install.js";
import { bindKey, openTermsRequirement } from "./key.js";
import { bindLaunch } from "./launch.js";
import { bindModels, loadStartupModels, updateModelCatalog } from "./models.js";
import { bindQuota } from "./quota.js";
import { bindUsage } from "./usage.js";
import { bindWelcomeNetwork } from "./welcome-network.js";
import { bindSteps, renderWelcome, setStep, updateRailSkillPill } from "./steps.js";

// Tarayıcı sekmesi yedeğinde uygulamanın açık olduğunu bildirir.
const HEARTBEAT_MS = 12000;

function bindStaticLinks() {
  $("btnOpenEvrenSite").addEventListener("click", () => openExternal("site"));
  $("btnOpenKeysPage").addEventListener("click", () => openExternal("keys"));
  $("btnBackTo2").addEventListener("click", () => setStep(1, true));
  $("btnDoneEdevlet").addEventListener("click", () => {
    setStep(4);
    $("apiKeyInput").focus();
  });
}

async function init() {
  state.app = await api("/api/state?quick=1");
  const version = `v${state.app.app_version}`;
  $("aboutVersion").textContent = version;
  $("brandVersion").textContent = version;
  $("workdirInput").value = state.app.workdir || "";
  // Son seçilen model listede hâlâ varsa seçili gelir.
  state.selectedModelId = state.app.prefs?.model_id || null;
  updateRailSkillPill(state.app.ecosystem);
  renderWelcome();

  bindSteps();
  bindInstall();
  bindKey();
  bindModels();
  bindQuota();
  bindLaunch();
  bindExpert();
  bindErrorLog();
  bindUsage();
  bindWelcomeNetwork();
  bindDialogs();
  bindDrawers();
  bindStaticLinks();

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
    // Anahtar kayıtlı olsa da EVREN şart onayı eksik olabilir; sessizce denetle.
    openTermsRequirement();
  } else {
    setStep(1);
  }
  document.body.classList.add("is-ready");

  setInterval(() => api("/api/ping").catch(() => {}), HEARTBEAT_MS);
}

init().catch((err) => {
  $("startupStatus").hidden = false;
  $("startupStatus").textContent = `TuranX Code açılamadı. ${errorText(err)}`;
});
