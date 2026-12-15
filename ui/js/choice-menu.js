// `<details>` tabanlı açılır seçim menüleri (model, sıralama, AI aracı).

export function selectChoice(menu, option) {
  menu.dataset.value = option?.dataset.choice || "";
  menu.querySelector("[data-choice-label]").textContent = option?.textContent || "Araç seç";
  for (const button of menu.querySelectorAll("button[data-choice]")) {
    button.setAttribute("aria-pressed", String(button === option));
  }
}

export function bindChoiceMenu(menu, onChange) {
  const toggle = menu.querySelector("summary");
  const options = menu.querySelector(".choice-options");
  const scrollPanel = menu.closest(".panel-body, .drawer-body");
  const panel = scrollPanel || menu.closest(".stage");

  // Menü, ekranda daha çok yer olan yöne (yukarı/aşağı) açılır.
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
