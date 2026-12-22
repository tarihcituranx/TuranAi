// Hoş geldiniz ekranı: bağlantı türü ve EVREN erişimi (yalnız kurulumun zaten bağlandığı adresler).

import { $, api } from "./core.js";

let checked = false;

async function showLiveStatus() {
  try {
    const live = await api("/api/live-status");
    if (live.status !== "ok") {
      $("welcomeLive").textContent = "EVREN’in durumu alınamadı";
      return;
    }
    const parts = [];
    if (live.health_label) parts.push(`Sağlık: ${live.health_label}`);
    if (live.wait_label) parts.push(`bekleme: ${live.wait_label.toLocaleLowerCase("tr")}`);
    if (Number.isInteger(live.online_models) && Number.isInteger(live.total_models)) {
      parts.push(`${live.online_models}/${live.total_models} model açık`);
    }
    $("welcomeLive").textContent = parts.join(", ") || "EVREN’in durumu alınamadı";
  } catch (_) {
    $("welcomeLive").textContent = "EVREN’in durumu alınamadı";
  }
}

export async function checkWelcomeNetwork() {
  if (checked) return;
  checked = true;
  showLiveStatus();
  try {
    const { checks = [] } = await api("/api/network-quick", "POST", {});
    const byName = Object.fromEntries(checks.map((c) => [c.name, c]));
    const link = byName["Bağlantı türü"];
    $("welcomeNetwork").textContent = link ? link.text.replace(/\.$/, "") : "Okunamadı";
    const evren = byName["EVREN API"];
    $("welcomeEvren").textContent = evren ? (evren.status === "ok" ? evren.text : `Sorun var: ${evren.text}`) : "Okunamadı";
    const problems = checks.filter((c) => c.status === "fail" || (c.status === "warn" && c.name !== "Bağlantı türü"));
    const warn = $("welcomeNetworkWarn");
    warn.hidden = !problems.length;
    warn.textContent = problems.map((c) => `${c.name}: ${c.text} ${c.detail || ""}`.trim()).join(" ");
  } catch (_) {
    checked = false;
    $("welcomeNetwork").textContent = "Okunamadı";
    $("welcomeEvren").textContent = "Okunamadı";
  }
}

export function bindWelcomeNetwork() {
  $("btnWelcomeNetwork").addEventListener("click", () => {
    $("btnOpenDoctor").click();
    $("btnNetworkCheck").click();
  });
  $("btnReportDetection").addEventListener("click", async () => {
    await api("/api/report-detection", "POST", {}).catch(() => {});
    $("detectionNote").hidden = false;
  });
}
