---
name: evren-llm-api
description: Use when the user asks to use EVREN LLM, check EVREN API quota or available models, send prompts to EVREN, or troubleshoot EVREN API authentication, terms, rate limits, and model errors.
---

# EVREN LLM API

Use the live EVREN API for current account quota and model availability. Do not treat model names, prices, free periods, or quota values in old notes as current; fetch them each time.

## Connection

- Base URL: `https://evren-llmapi.ssyz.org.tr/v1`
- OpenAI-compatible chat endpoint: `POST /chat/completions`
- Current official references: [EVREN model/API page](https://evren.ssyz.org.tr/llm/models), [OpenAPI schema](https://evren-llmapi.ssyz.org.tr/openapi.json)
- Local keyring entry: service `evren_llm`, username `api_key` (GNOME Keyring / Secret Service).
- For a portable installation, read `EVREN_API_KEY` from the user's secret manager. Never put a real key in this skill, a script, shell history, logs, or a shared config file. Never print the key.

## Resmi şema ile gerçek davranış arasındaki farklar

Bunlar canlı çıktılarla doğrulanmıştır; OpenAPI şeması bu noktalarda eksik:

- Şemada `components.securitySchemes` **boştur**. Gerçekte her istek `X-API-Key: <anahtar>` başlığı ister; yoksa `401` döner.
- Hata gövdesi şemada tanımlı değildir. Gerçek biçim:
  `{"error":{"message":"...","type":"...","param":null,"code":"...","request_id":"..."}}`
  Mesajlar Türkçedir (ör. `"API anahtarı eksik"`, `"Geçersiz API anahtarı"`).
- Şema hata kodlarını listelemez; `code` alanı gerçek yanıttan okunmalıdır (ör. `unauthorized`).

## Kurulum ve platformlar (Linux / macOS / Windows)

Script saf Python 3.9+ ve standart kütüphane ile çalışır; `bash` gerektirmez.

- Anahtar kaynağı (öncelik sırası): işletim sistemi keyring'i (`evren_llm` / `api_key`) → `EVREN_API_KEY` ortam değişkeni.
  - Linux: GNOME Keyring / Secret Service (kilitliyse `doctor` uyarır).
  - macOS: Keychain (`keyring` paketi).
  - Windows: Windows Credential Manager (`keyring` paketi).
- `keyring` yoksa/erişilemiyorsa anahtarı oturumluk `EVREN_API_KEY` ile ver; dosyaya yazma.
- Çalıştırma:
  - **Windows (Python kurulu olmasa bile çalışır):** `scripts\evren_api.cmd <komut>` (arka planda `%LOCALAPPDATA%\Programs\EvrenCode\TuranXCode.exe --api <komut>` (eski kurulumlarda `EvrenCode.exe`) gömülü motorunu, yoksa Python'u çağırır). Windows'ta doğrudan `python3` yazma (Microsoft Store penceresi açabilir).
  - **Linux / macOS:** `python3 scripts/evren_api.py <komut>`.
- Aylık bakım: Linux/macOS'ta `python3 scripts/refresh_docs.py` (cron/systemd timer/launchd), Windows'ta Görev Zamanlayıcı ile aynı komut. `scripts/refresh_docs.sh` yalnızca ince bir sarmalayıcıdır.

## Sağlık kontrolü ve kendini onarma

- `python3 scripts/evren_api.py doctor` → OS, Python sürümü, keyring/anahtar, ağ+`/quota`, `claude` CLI sürümü ve skill dosyalarını kontrol eder; sorun varsa çözüm ipucu verir. Yeni bir makinede ilk adım budur.
- `scripts/refresh_docs.py` iki şeyi izler:
  1. Resmi OpenAPI şeması değişti mi (uç nokta/şema diff'i).
  2. `claude --version` değişti mi (Claude Code güncellemesi).
  İkisinden biri değiştiyse `claude -p` headless ile skill'i kendi kendine gözden geçirir: yeni uçları ekler, kalkanları temizler, CLI argümanlarını (`-p`, `--add-dir`, `--permission-mode`, `--allowedTools`) ve dosya yollarını yeni sürüme göre doğrular/onarır.
- Elle çalıştırma: `python3 scripts/refresh_docs.py` (gerekirse `CLAUDE_BIN=/yol/claude`).
- Log ve raporlar: `docs/refresh.log`, `docs/changelog-YYYY-MM-DD.md`, `docs/claude-version.txt`.

## Claude Code'u EVREN modeliyle çalıştırma

Claude Code, `~/.config/claude-evren/settings.json` içindeki `env` bloğuyla EVREN geçidine bağlanır (bu makinede doğrulandı):

- `ANTHROPIC_BASE_URL` = `https://evren-llmapi.ssyz.org.tr`
- `ANTHROPIC_MODEL` = kullanılacak model id (ör. `deepseek-v4.1-flash`)
- `ANTHROPIC_DEFAULT_OPUS_MODEL` / `..._SONNET_MODEL` / `..._HAIKU_MODEL` = `/model` menüsündeki takma adların yönlendiği model; hepsi aynı id'ye de tanımlanabilir.
- `CLAUDE_CODE_MAX_CONTEXT_TOKENS` modelin `context_length` değerini aşmamalı.
- Değişiklik **yeni oturumda** geçerli olur (env açılışta okunur); `/model` menüsü yalnızca takma adı seçer, arka plandaki id'yi değiştirmez.
- Claude Code araç çağırma kullandığı için seçilen modelde `capabilities.tools=true` olmalı; uzun oturumlar için `context_length` büyük model tercih edilir (`catalog` ile kontrol et).

## Model seçimi (kullanıcı hangi modeli ne için kullanacağını seçer)

Model listesi sık değişir; SKILL.md'ye model adı, sayısı veya fiyatı yazma. Kullanıcı "hangi modeli kullanayım", "modelleri göster" ya da bir iş için model sorduğunda:

1. `python3 scripts/evren_api.py catalog` çalıştır (canlı `/models` verisinden tablo üretir).
2. Tabloyu Türkçeleştirerek sun. API'de Türkçe açıklama alanı yoktur; açıklamayı canlı alanlardan türet:
   - `task`: `chat` sohbet/metin, `vision_chat` görsel+metin sohbeti, `ocr` görselden yazı çıkarma, `embedding` vektör/arama, `rerank` sıralama, `audio_transcription` ses→yazı, `tts` yazı→ses, `guard` içerik güvenliği, `decision` sınıflandırma/karar, `auto` otomatik yönlendirme.
   - `modalities`: hangi girdiyi kabul ettiği (text, image, audio).
   - `context_length` / `default_max_output_tokens`: uzun belge kapasitesi.
   - `capabilities.tools` (araç çağırma), `capabilities.thinking` (derin düşünme).
   - `pricing` (1M token başına CR) ve `peak.active_now` (yoğun saat 2x).
3. Kullanıcıya "hangi iş için" sorusunu sor ve tablodaki uygun seçenekleri işaretle; **seçimi kullanıcı yapsın**. Fiyat/limit karşılaştırması istenirse `model --model-id <id>` ile ayrıntı çek.
4. Seçilen modeli `chat --model <id>` ile kullan.

## Uç nokta envanteri

Skill; chat, kota, model ve terms akışlarına odaklanır. Aynı taban ve `X-API-Key` başlığıyla şu uçlar da mevcuttur: `/completions`, `/embeddings`, `/rerank`, `/moderations`, `/responses`, `/messages`, `/ocr`, `/audio/speech`, `/audio/transcriptions`, `/media`, `/requests/{request_id}`, `/models/{model_id}`, `/quota?model=...`. Bir görev bu uçlardan birini gerektiriyorsa önce şemadan gövdeyi doğrula; script'te komutu yoksa `request()` yardımcısıyla çağır.

## Gerçek çıktı alanları

- `GET /models/{model_id}`: `context_length`, `default_max_output_tokens`, `capabilities` (`tools`, `thinking`, `reasoning_effort` ve takma adları), `modalities`, `pricing`.
- `pricing.free_until`: promosyon bitiş tarihi; `null` ise **aktif promosyon yoktur** ve günlük limit kalıcı hesap limitidir. Fiyatlar `currency: CR` (kredi defteri) birimindedir.
- `pricing.peak`: **yoğun saat çarpanı**. Şu anki canlı değer: Pazartesi–Cuma (günler `1–5`) **09:00–18:00 Europe/Istanbul** arası **2.0x** fiyat; `active_now` o anki durumu söyler, `excluded_dates` normal tarifeli istisna günlerdir. Kullanıcıya maliyet/kota konuşurken bu 2x pencereyi mutlaka belirt; değeri her seferinde `/models/{id}` yanıtından doğrula.
- `GET /quota?model=<id>`: temel alanlara ek olarak `model_concurrent_requests`, `model_concurrency_limit` ve `fair_share_active` döner.
- `GET /terms/status`: `current_version`, `is_material`, `doc_path`, `accepted`.

## Kredi, token ve kota terimleri (SSS)

Kullanıcı "CR nedir, token ne demek, held CR / ayrılmış kredi ne, kullanım penceresi ne?" gibi sorular sorduğunda bu sabit açıklamaları kullan; canlı değerleri her zaman `overview`/`quota` çıktısından ver.

- **CR (kredi):** EVREN platformunun kaynak kullanım ve ödüllendirme birimidir; faturalandırma yerine katkı odaklı çalışır. Veri seti yükleme, veri etiketleme, model paylaşma ve düzenli aktiviteyle CR kazanılır; model eğitimi (GPU), çıkarım/API istekleri ve veri işlemlerinde CR harcanır. Başlangıç kredisi e-Devlet kaydıyla tanımlanır.
- **Token:** Modelin işlediği en küçük metin parçasıdır. Giriş (istek) ve çıkış (yanıt) tokenları hem modelin `context_length` bağlam penceresini hem de günlük token kotasını tüketir. `default_max_output_tokens` tek yanıtta üretilebilecek en yüksek çıkış tokenıdır.
- **Günlük kalan token / günlük limit:** Günlük yenileme anına kadar kullanılabilen kota. `daily_reset_at` yenilenme zamanıdır; günlük kullanım `daily_used_tokens` ile izlenir.
- **Kalan kredi (CR):** Hesaptaki harcanabilir bakiye (`remaining_cr`). Her istek, modelin 1M token başına CR fiyatına ve varsa yoğun saat çarpanına göre CR düşürür.
- **Ayrılmış kredi (held CR):** Devam eden istek için geçici kilitlenen kredidir (`held_cr`); istek bitince gerçek maliyete göre mahsup edilir, bu yüzden anlık bakiyeden düşmüş görünebilir.
- **Kullanım penceresi:** Kısa vadeli (ör. dakikalık) token sınırıdır (`window_minutes`, `used_tokens`, `cap`, `reset_at`). Dolduğunda pencere yenilenene kadar istekler sınırlanır; HTTP 429/503 yanıtındaki yenilenme zamanını kullanıcıya bildir.
- **Eşzamanlı istek ve adil paylaşım:** `concurrent_requests`/`concurrency_limit` aynı anda açılabilecek istek sayısıdır; `fair_share_active` yoğun saatlerde kaynakların kullanıcılar arasında dengeli dağıtıldığını gösterir.
- **Yoğun saat çarpanı:** `pricing.peak` yoğun saatlerde normal ücretin katını uygular (canlı örnekte hafta içi 09:00–18:00 Europe/Istanbul arası 2x). Güncel değeri her seferinde `/models/{id}` yanıtından doğrula.
- **Not:** Güncel kredi oranları, başlangıç miktarları ve kota limitleri EVREN platformu kurallarına göre değişebilir.

## Current information workflow

Whenever the user asks about current availability, quota, models, limits, or pricing, run `python3 scripts/evren_api.py overview`. This fetches `/v1/quota` and `/v1/models` and reports the account's live values. Do not rely on a previous response for current state.

The API changes independently of this skill. Refresh live quota/model data on each relevant request; keep stable usage instructions here and do not write transient quota values into `SKILL.md`. If model IDs, API shapes, or errors change, check the official OpenAPI schema and update this skill/script accordingly. This gives a fresh check on every use without a stale scheduled snapshot.

## Requests

Use `python3 scripts/evren_api.py models` to list assigned models, `quota` for account limits, and `chat --model MODEL --prompt TEXT` to send a prompt. The script reads the key from the local keyring first, then `EVREN_API_KEY` from the process environment. It never prints the credential.

Before sending substantive prompts, confirm the user wants that content sent to EVREN. Avoid sending sensitive personal, confidential, or account data unless the user explicitly asks. For a simple connectivity check, use a short, non-sensitive prompt.

The service may require terms acceptance. Check `terms-status`; if not accepted, retrieve and show the full text with `terms-text`. Only call `accept-terms` after the user has reviewed the terms and explicitly approves acceptance. Acceptance is an account-level action. Never accept terms implicitly as part of a chat request.

If a chat response has no visible text, inspect its usage and finish reason: reasoning models can consume a small `max_tokens` budget in reasoning. Use a higher budget when appropriate and report actual usage. On HTTP 429/503, show the returned error/reset time and retry only when useful; do not loop retries.

## Commands

```sh
python3 scripts/evren_api.py overview
python3 scripts/evren_api.py catalog
python3 scripts/evren_api.py models
python3 scripts/evren_api.py model --model-id glm-5.3
python3 scripts/evren_api.py quota
python3 scripts/evren_api.py quota --model glm-5.3
python3 scripts/evren_api.py chat --model glm-5.3 --prompt 'Merhaba, kısaca yanıt ver.'
python3 scripts/evren_api.py terms-status
python3 scripts/evren_api.py terms-text
python3 scripts/evren_api.py accept-terms --version 1  # only after explicit user approval
```

## Görev → model eşlemesi

Resmi "Model seçim rehberi" (canlı listenin task/capabilities alanlarından süzülür) `references/model-selection.md` dosyasındadır. Kullanıcı bir iş için model sorduğunda bu rehberdeki kategoriyi bul, `catalog` çıktısıyla eşleştir ve seçimi kullanıcıya bırak:

| Görev | Göstergesi | Uç nokta |
|---|---|---|
| Sohbet / akıl yürütme / uzun belge | `task=chat`, büyük `context_length`, `thinking` | `/chat/completions` |
| Kod / araç çağırma / JSON şema | `capabilities.tools=true` | `/chat/completions` |
| Görsel anlama | `modalities` içinde `image` | `/chat/completions` |
| Belge OCR | `task=ocr` | `/ocr` |
| Vektör (RAG/arama) | `task=embedding` | `/embeddings` |
| Sıralama | `task=rerank` | `/rerank` |
| İçerik güvenliği | `task=guard` | `/moderations` |
| Ses → yazı | `task=audio_transcription` | `/audio/transcriptions` |
| Yazı → ses | `task=tts` | `/audio/speech` |
| Sınıflandırma / karar | `task=decision` | `/systemone` |

Yanlış uca gönderilen görev modelleri `ocrEndpoint`, `taskEndpoint`, `ttsEndpoint`, `decisionEndpoint` gibi hata kodları döndürür.

## Common errors

Tam resmi Türkçe hata kataloğu `references/errors.md` dosyasındadır (her kodun nedeni ve çözümü). Otomatik karar için **her zaman `error.code` alanını** kullan; `error.message` değişebilir.

Gerçek yanıt gövdesi: `{"error":{"message","type","param","code","request_id"}}`.

| HTTP / `code` | Anlamı |
|---|---|
| `401` / `unauthorized` | Anahtar eksik/geçersiz (`"API anahtarı eksik"`, `"Geçersiz API anahtarı"`). |
| `403` / `terms` | Kullanım şartları kabul edilmemiş; `terms-text` oku, onay almadan `accept-terms` çağırma. |
| `429` / `rateLimit`, `tokenRate` | Dakikalık istek/token sınırı; `Retry-After` bekle. |
| `429` / `dailyTokens` | Günlük kotanın tamamı bitti; `error.evren.resets_at` zamanını göster. |
| `429` / `concurrency`, `fairShare` | Eşzamanlı istek payı doldu; `error.evren.concurrency_limit` altına in. |
| `503` / `capacity` | Model filosu geçici dolu (kotadan bağımsız); `Retry-After` bekle veya `auto` kullan. |
| `400` / `notFound` | Model adı yanlış; `error.evren.suggested_models` veya `/models`. |
| `400` / `deprecated` | Model emekli; `error.evren.replacement_model`'e geç. |
| `400` / `unsupportedParam` | Seçilen model bu parametreyi desteklemiyor; `capabilities` kontrol et. |
| `400` / `reasoningBudget` | Düşünme bütçesi max_tokens'ı yedi; en az 2048 (önerilen 4096) ver. |
