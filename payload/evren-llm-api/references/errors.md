# EVREN hata kataloğu (resmi sayfadan)

Hata gövdesi OpenAI biçimindedir: error.message ekranda gördüğünüz metin, error.code ise kalıcı hata kodudur. Gördüğünüz metni ya da kodu arama kutusuna yapıştırın; model adı ve sayılar farklı olsa da ilgili satır bulunur.

<ad>, <n> gibi alanlar istekteki gerçek değerle dolar. Metin platform hata kataloğunda özelleştirilebilir; kodunuzda kararı her zaman error.code ile verin. 429 ve bazı 503 yanıtlarında Retry-After başlığı döner, bu süre kadar bekleyin.

## Kimlik doğrulama ve erişim

- **missingKey** — İstekte Authorization veya X-API-Key başlığı yok. Çözüm: Authorization: Bearer evren_llm_... başlığını ekleyin.
- **invalidKey** — Anahtar hatalı, iptal edilmiş ya da süresi dolmuş. Çözüm: API Anahtarları sayfasından yeni anahtar üretin; önekin evren_llm_ olduğunu doğrulayın (evren_plt_ bu geçitte geçmez).
- **keyConflict** — İki kimlik başlığı farklı anahtar taşıyor. Çözüm: Yalnız bir başlık gönderin.
- **suspended** — Hesap durumu çağrıya izin vermiyor. Çözüm: Platform yönetimiyle iletişime geçin.
- **orgMember** — Anahtar, üyeliğiniz sona eren bir organizasyonun kredi hesabına bağlı. Çözüm: Kendi hesabınıza bağlı yeni bir anahtar üretin.
- **terms** — Kullanım şartlarının güncel sürümü kabul edilmemiş. Çözüm:
- **termsVersion** — Kabul isteğindeki sürüm güncel değil. Çözüm: GET /v1/terms/status yanıtındaki current_version değerini gönderin.
- **keyModel** — Model, anahtarın izinli model listesinde değil. Çözüm: API Anahtarları sayfasında anahtarın izinli modellerini genişletin ya da izinli bir model seçin.
- **apiClosed** — Hizmet bakım nedeniyle geçici olarak kapalı. Çözüm: Duyuruları izleyin, bakım bitince tekrar deneyin.

## Model adı ve uç nokta

- **notFound** — Model adı kayıtlı değil ya da yazım hatası var. Çözüm: error.evren.suggested_models içindeki adı kullanın; geçerli adları GET /v1/models ile listeleyin.
- **deprecated** — Model yayından kaldırıldı. Çözüm: error.evren.replacement_model içindeki modele geçin.
- **notPublic** — Model henüz genel kullanıma açılmadı. Çözüm: Katalogdaki başka bir model seçin.
- **ocrEndpoint** — OCR modeli sohbet ucundan çağrıldı. Çözüm: POST /v1/ocr ucunu kullanın.
- **decisionEndpoint** — Karar modeli sohbet ucundan çağrıldı. Çözüm: POST /v1/systemone ucunu kullanın.
- **ttsEndpoint** — Ses üretim modeli sohbet ucundan çağrıldı. Çözüm: POST /v1/audio/speech ucunu kullanın.
- **taskEndpoint** — Gömme, sıralama veya ses tanıma modeli sohbet ucundan çağrıldı. Çözüm: Göreve ait ucu kullanın: /v1/embeddings, /v1/rerank ya da /v1/audio/transcriptions.
- **autoTokens** — Token sayma ucunda model olarak auto verildi. Çözüm: Somut bir model adı verin.

## Parametre, yetenek ve bağlam

- **unsupportedParam** — tools, response_format, seed, top_k, stop, reasoning_effort veya thinking bu modelde kapalı. Çözüm: İlgili capabilities alanı true olan bir model seçin ya da parametreyi kaldırın.
- **reasoningValues** — Geçersiz akıl yürütme düzeyi gönderildi. Çözüm: Hata metninde listelenen değerlerden birini kullanın (capabilities.reasoning_effort_values).
- **nParam** — n parametresi 1'den büyük. Çözüm: n göndermeyin; birden çok yanıt için ayrı istekler atın.
- **maxTokensCtx** — max_tokens modelin bağlam penceresinden büyük. Çözüm: max_tokens değerini modelin context_length değerinin altına indirin.
- **promptCtx** — Konuşma geçmişi ile çıktı tavanı birlikte pencereye sığmıyor. Çözüm: Geçmişi kısaltın, max_tokens değerini düşürün ya da bağlam penceresi daha büyük bir model seçin.
- **utf8** — İstek gövdesi UTF-8 ile kodlanmamış. Çözüm: Gövdeyi UTF-8 olarak gönderin.
- **prevResponse** — previous_response_id zinciri kırık: kayıt süresi dolmuş, silinmiş ya da başka hesaba ait. Çözüm: Tam geçmişle yeni bir zincir başlatın.
- **chainTooLong** — Yanıt zinciri azami tur sayısını aştı. Çözüm: Tam geçmişle yeni bir zincir başlatın.
- **validation** — Gövde şemaya uymuyor (örneğin karar modeline uzak URL ya da fazla görsel). Çözüm: error.param alanında adı geçen alanı düzeltin.
- **featureOff** — Bu girdi türü (görsel, video, ses, dosya) seçilen modelde kapalı. Çözüm: Model seçim rehberinde Görüntü anlama ya da Video anlama satırındaki bir modeli seçin.
- **aliasMedia** — Emekli bir model adını medya ile kullandınız; ad, medyayı desteklemeyen bir modele yönleniyor. Çözüm: Medyayı destekleyen modeli kendi adıyla çağırın.

## Görsel, video ve dosya girdileri

- **mediaUrl** — Uzak URL geçit tarafından indirilemedi (özel IP, zaman aşımı, boyut sınırı ya da yanlış Content-Type). Çözüm: Medyayı data:image/...;base64 ya da data:video/...;base64 olarak gömülü gönderin.
- **anthropicUrl** — /v1/messages isteğinde görsel URL kaynağıyla gönderildi. Çözüm:
- **imagePixels** — Görsel alanı modelin piksel sınırını aşıyor; platform görseli küçültmez. Çözüm: Görseli istemcide yeniden boyutlandırıp tekrar gönderin.
- **imageBytes** — Görsel dosyası modelin bayt sınırını aşıyor. Çözüm: Görseli sıkıştırın ya da çözünürlüğünü düşürün.
- **videoCount** — İstekteki video sayısı modelin sınırını aşıyor. Çözüm: Videoları ayrı isteklere bölün.
- **videoSeconds** — Video süresi modelin sınırını aşıyor; platform videoyu kırpmaz. Çözüm: Videoyu kısaltın (ffmpeg -t <sn>).
- **videoPixels** — Video kare çözünürlüğü modelin sınırını aşıyor. Çözüm: Çözünürlüğü düşürün (ffmpeg -vf scale=-2:720).
- **videoBytes** — Video dosyası modelin bayt sınırını aşıyor. Çözüm: Bit hızını düşürün ya da videoyu kısaltın.
- **payload** — İstek gövdesi geçidin boyut sınırını aşıyor (base64 kodlama yükü yaklaşık 4/3 oranında büyütür). Çözüm: Gömülü medyayı küçültün ya da birden çok isteğe bölün.
- **noImage** — Görsel kabul etmeyen bir karar modeline görsel gönderildi. Çözüm: Görselli karar için görsel destekli bir karar modeli seçin.
- **imageTokens** — Görsellerin token karşılığı modelin bağlam penceresine sığmıyor. Çözüm: Görsellerin uzun kenarını 1.024 piksele indirin ya da görsel sayısını azaltın.
- **ocrSize** — OCR dosyası boyut sınırını aşıyor. Çözüm: Dosyayı küçültün ya da sayfalara bölün.
- **pdfPages** — PDF sayfa sınırından uzun. Çözüm: PDF'i parçalara bölüp ayrı isteklerle gönderin.
- **ocrInvalid** — Dosya bozuk ya da data: öneki/biçim yanlış. Çözüm: Geçerli PNG, JPEG ya da PDF dosyasını doğru data: önekiyle gönderin.
- **imagesDropped** — İstek başına görsel sınırı aşıldı; en eski görseller bir notla değiştirildi (istek reddedilmedi). Çözüm: Konuşmadaki eski görselleri azaltın; ayrıntı usage.evren.input_reductions alanındadır.

## Kredi, kota ve kapasite

- **credits** — İsteğin tahmini tutarı kredi bakiyesini aşıyor. Çözüm: Bakiye ekleyin ya da max_tokens değerini düşürün; kalan bakiye error.evren.remaining_credits_cr alanındadır.
- **rateLimit** — Anahtarın dakikalık istek sınırı doldu. Çözüm: Retry-After süresi kadar bekleyin; X-RateLimit-* başlıklarını izleyin.
- **tokenRate** — Hesabın dakikalık token penceresi doldu. Çözüm: error.evren.resets_at zamanına kadar bekleyin.
- **dailyTokens** — Tüm anahtarlarınızın paylaştığı günlük token kotası doldu. Çözüm: error.evren.resets_at zamanında kota sıfırlanır; o zamana kadar bekleyin.
- **concurrency** — Hesabın tüm modellerdeki eşzamanlı istek sınırı doldu. Çözüm: Paralel istek sayısını error.evren.concurrency_limit altına indirin; durumu GET /v1/quota ile izleyin.
- **fairShare** — Model yoğunken hesabınızın o modeldeki eşzamanlı istek payı doldu. Çözüm: Paralel istek sayısını hata metnindeki değerin altına indirin; devam eden bir istek bitince tekrar deneyin.
- **fairShareTotal** — Yoğunlukta hesabınızın tüm modellerdeki toplam eşzamanlı istek payı doldu. Çözüm: Toplam paralel istek sayısını hata metnindeki değerin altına indirin.
- **capacity** — Model filosu geçici olarak dolu; kotanızdan bağımsızdır. Çözüm: Retry-After süresi kadar bekleyin ya da model alanına auto yazın.
- **autoPool** — auto yönlendirmesinin tüm adayları dolu ya da erişilemez. Çözüm: Retry-After sonrasında tekrar deneyin ya da error.evren.alternative_models içinden bir model seçin.
- **reasoningBudget** — max_tokens bütçesi düşünme aşamasında tükendi; yanıt metni üretilemedi. Çözüm: max_tokens değerini en az 2048'e (önerilen 4096) çıkarın.

## Akış, boş yanıt ve sunucu hataları

- **emptyReply** — Model içerik üretmeden bitirdi (web sohbet portalı). Çözüm: Tekrar deneyin; sürerse çıktı tavanını artırın ya da başka bir model seçin.
- **streamCut** — İstemci : keep-alive yorum satırlarını bozuk olay sanıyor ya da okuma zaman aşımı kısa. Çözüm: SSE yorum satırlarını yok sayın ve okuma zaman aşımını en az 120 sn yapın.
- **executionUnknown** — İstek modele ulaşmış olabilir ama yanıt alınamadı. Çözüm: Aynı Idempotency-Key ile otomatik yeniden denemeyin; durumu GET /v1/requests/{id} ile sorgulayın.
- **serviceBusy** — Geçici sunucu yoğunluğu. Çözüm: Retry-After süresi kadar bekleyip tekrar deneyin.
- **queryCanceled** — İşlem sunucu tarafında iptal edildi. Çözüm: İsteği tekrar gönderin.
- **internal** — Beklenmeyen sunucu hatası. Çözüm: X-Request-Id değeriyle Sorun Panosu'nda kayıt açın.
