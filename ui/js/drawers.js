// Sağdan açılan çekmeceler (Uzman, Sorun giderme, Gizlilik, Kullanım şartları).

import { $ } from "./core.js";

const DRAWERS = ["termsDrawer", "expertDrawer", "doctorDrawer", "privacyDrawer"];
let lastFocus = null;
const closeListeners = new Set();

export function onDrawersClosed(listener) {
  closeListeners.add(listener);
}

export function openDrawer(id) {
  closeAllDrawers({ restoreFocus: false });
  lastFocus = document.activeElement;
  $("drawerBackdrop").hidden = false;
  const drawer = $(id);
  drawer.hidden = false;
  // Klavye kullanıcısı çekmecenin içinden devam eder.
  const target = drawer.querySelector("h2, [autofocus], button, input");
  if (target) {
    if (target.matches("h2")) target.tabIndex = -1;
    target.focus({ preventScroll: true });
  }
}

export function closeAllDrawers({ restoreFocus = true } = {}) {
  const wasOpen = DRAWERS.some((id) => !$(id).hidden);
  $("drawerBackdrop").hidden = true;
  for (const id of DRAWERS) $(id).hidden = true;
  if (!wasOpen) return;
  for (const listener of closeListeners) listener();
  if (restoreFocus && lastFocus?.isConnected) lastFocus.focus({ preventScroll: true });
  lastFocus = null;
}

export function bindDrawers() {
  $("drawerBackdrop").addEventListener("click", () => closeAllDrawers());
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !document.querySelector("dialog[open]")) closeAllDrawers();
  });
}
