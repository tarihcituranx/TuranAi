// Sayı, tarih ve metin biçimlendirme (Türkçe yerel ayar).

export const count = new Intl.NumberFormat("tr-TR");
export const credit = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 4 });
export const percent = new Intl.NumberFormat("tr-TR", { style: "percent", maximumFractionDigits: 2 });
export const dateTime = new Intl.DateTimeFormat("tr-TR", { dateStyle: "short", timeStyle: "short" });
export const collator = new Intl.Collator("tr", { numeric: true, sensitivity: "base" });

/** Sayıya çevrilebilen değeri sayı olarak, değilse `null` döndürür. */
export function toNumber(value) {
  if (typeof value !== "number" && !(typeof value === "string" && value.trim())) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function value(raw, formatter = count) {
  const number = toNumber(raw);
  return number === null ? "—" : formatter.format(number);
}

export function pair(used, limit) {
  if (toNumber(used) === null && toNumber(limit) === null) return "—";
  return `${value(used)} / ${value(limit)}`;
}

export function parameters(raw) {
  if (!Number.isFinite(raw)) return null;
  if (raw >= 1e9) return `${credit.format(raw / 1e9)}B`;
  if (raw >= 1e6) return `${credit.format(raw / 1e6)}M`;
  return count.format(raw);
}

/** `<time>` öğesine tarih yazar; geçersizse "—". Zaman damgasını döndürür. */
export function setTime(element, raw) {
  const timestamp = Date.parse(raw);
  if (Number.isFinite(timestamp)) {
    element.dateTime = new Date(timestamp).toISOString();
    element.textContent = dateTime.format(timestamp);
  } else {
    element.removeAttribute("datetime");
    element.textContent = "—";
  }
  return timestamp;
}
