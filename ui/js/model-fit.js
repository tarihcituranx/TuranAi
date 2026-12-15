// "Ne için uygun?" önerileri ve iş seçici.
//
// Öneriler elle yazılmış iddialara değil, EVREN'in her model için verdiği
// bilgiye (bağlam, çıktı, özellikler, ücret) dayanır ve o anki listeye göre
// karşılaştırılır. EVREN listeyi değiştirse de öneriler kendiliğinden güncellenir.

import * as fmt from "./format.js";

const BIG_CONTEXT = 500_000;
const LONG_OUTPUT = 32_000;

const has = (model, feature) => model.capabilities?.[feature] === true;

// İstek başına ortalama ücret: girdi ve çıktı token fiyatının toplamı.
export function unitPrice(model) {
  const p = model.pricing || {};
  const prompt = fmt.toNumber(p.prompt_token_price);
  const completion = fmt.toNumber(p.completion_token_price);
  if (prompt === null && completion === null) return null;
  return (prompt || 0) + (completion || 0);
}

function cheapest(models) {
  const prices = models.map(unitPrice).filter((v) => v !== null && v > 0);
  return prices.length ? Math.min(...prices) : null;
}

export const TASKS = {
  quick: {
    label: "Küçük düzeltme",
    hint: "Ucuz ve hızlı modeller öne çıkar.",
    warning: "Küçük modeller büyük değişikliklerde hata yapabilir. Değişikliği onaylamadan önce okuyun.",
    score: (m, all) => {
      const low = cheapest(all);
      const price = unitPrice(m);
      return (low && price ? low / price : 0.5) * 10 + (has(m, "thinking") ? 0 : 1);
    },
  },
  project: {
    label: "Büyük projeyi incele",
    hint: "Bağlamı en geniş modeller öne çıkar: proje bir kerede okunur.",
    warning: "Bütün projeyi okutmak çok token harcar. Günlük kotanızı yukarıdaki karttan izleyin.",
    score: (m) => (m.context_length || 0) / 1e5 + (m.default_max_output_tokens || 0) / 1e5,
  },
  screen: {
    label: "Ekran görüntüsünden hata bul",
    hint: "Görsel ve video anlayan modeller öne çıkar.",
    warning: "Görseller EVREN’e gönderilir. Ekranda parola, anahtar ya da kişisel bilgi varsa göndermeden önce gizleyin.",
    score: (m, all) => (has(m, "vision") ? 10 : 0) + (has(m, "video") ? 3 : 0) + TASKS.quick.score(m, all) / 10,
  },
  thesis: {
    label: "Tez ve akademik yazı",
    hint: "Çok kaynağı birden okuyup uzun bölüm yazabilen, düşünerek çalışan modeller öne çıkar.",
    warning: "Model kaynak, alıntı ve sayfa numarası uydurabilir; her birini asıl kaynaktan doğrulayın. Üniversitenizin ve enstitünüzün yapay zekâ kurallarına uyun, yapay zekâ kullandığınızı gerektiği yerde belirtin. Model metnini olduğu gibi teslim etmeyin. Görüşme ve anket gibi kişisel veri içeren belgeleri anonimleştirmeden yüklemeyin (KVKK).",
    score: (m) => (m.context_length || 0) / 1e5 + (m.default_max_output_tokens || 0) / 1e4
      + (has(m, "thinking") ? 4 : 0) + (has(m, "vision") ? 1 : 0),
  },
  hard: {
    label: "Zor bir sorunu çöz",
    hint: "Derin düşünen, düşünme düzeyi ayarlanabilen modeller öne çıkar.",
    warning: "Derin düşünme daha yavaştır ve düşünme tokenları da kotadan düşer.",
    score: (m) => (has(m, "thinking") ? 10 : 0) + (has(m, "reasoning_effort") ? 4 : 0)
      + (m.default_max_output_tokens || 0) / 1e5 + (m.context_length || 0) / 1e7,
  },
};

export function rankForTask(task, models) {
  const def = TASKS[task];
  if (!def) return [];
  return [...models].sort((a, b) => def.score(b, models) - def.score(a, models));
}

// Kartta gösterilecek kısa öneri cümleleri.
export function describeFit(model, models) {
  const uses = [];
  const notes = [];
  const maxContext = Math.max(...models.map((m) => m.context_length || 0));

  if ((model.context_length || 0) >= BIG_CONTEXT && model.context_length === maxContext) {
    uses.push("büyük projeleri bir kerede okumak");
  } else if ((model.context_length || 0) >= BIG_CONTEXT) {
    uses.push("büyük projeler");
  }
  if (has(model, "video")) uses.push("ekran kaydından ya da videodan hata anlamak");
  else if (has(model, "vision")) uses.push("ekran görüntüsünden arayüz hatası bulmak");
  if (has(model, "thinking") && has(model, "reasoning_effort")) uses.push("zor hatalar ve tasarım kararları");
  else if (has(model, "thinking")) uses.push("adım adım düşünerek çözülen işler");
  if ((model.default_max_output_tokens || 0) >= LONG_OUTPUT) {
    uses.push("uzun dosyaları ve tez bölümlerini tek seferde yazmak");
  }
  if (has(model, "vision") && (model.context_length || 0) >= BIG_CONTEXT) {
    uses.push("taranmış kaynakları ve tabloları okumak");
  }

  const low = cheapest(models);
  const price = unitPrice(model);
  if (low && price) {
    const ratio = price / low;
    if (ratio <= 1.05) notes.push("Listedeki en ekonomik model.");
    else if (ratio >= 2.5) notes.push(`Ücreti en ucuz modelin yaklaşık ${Math.round(ratio)} katı.`);
  }
  if (!has(model, "thinking")) notes.push("Derin düşünme yok; kısa işlerde hızlı yanıt verir.");
  if (!has(model, "vision")) notes.push("Görsel anlamaz.");

  if (!uses.length && !notes.length) return "";
  // Kart kalabalıklaşmasın: en belirgin üç iş yeter.
  const lead = uses.length
    ? `Uygun olduğu işler: ${uses.slice(0, 3).join(", ")}.`
    : "Genel kodlama işleri için uygun.";
  return [lead, ...notes].join(" ");
}
