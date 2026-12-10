# EVREN model seçim rehberi (resmi sayfadan)

Görevinize uyan modeller kataloğun task ve capabilities alanlarından süzülür; liste filo değiştikçe kendiliğinden güncellenir. Önce görevi seçin, ardından parametre desteğini ve medya sınırlarını model ayrıntı penceresinden kontrol edin, en sonda bağlam penceresini ve fiyatı karşılaştırın. Taç simgesi amiral modeli gösterir.

## Genel sohbet ve akıl yürütme

Soru-cevap, analiz, çok adımlı akıl yürütme ve uzun belge özetleme. Uzun geçmiş için bağlam penceresi en büyük olanı, en zor görevler için amiral modeli seçin; düşünen modellerde max_tokens en az 2048 olmalıdır.

## Kod üretimi ve ajan döngüsü

Kod yazma, araç çağırma (tools) ve JSON şemasıyla yapılandırılmış çıktı. Araç çağrısını yalnız capabilities.tools değeri true olan modeller kabul eder; diğerleri isteği 400 ile reddeder.

## Görüntü anlama

Ekran görüntüsü, fatura, grafik, el yazısı ve birden çok görseli birlikte yorumlama. Görseli base64 data URI olarak gömün; istek başına görsel sınırı aşılırsa en eski görseller bir notla değiştirilir ve X-Evren-Images-Dropped başlığıyla bildirilir.

## Video anlama

Videodaki olayları zaman sırasıyla anlatma ve sahne sorgulama. Videoyu data:video/mp4;base64 olarak gömün ve ffmpeg -movflags +faststart ile hazırlayın; süre ve çözünürlük sınırı model ayrıntı penceresinde yazar.

## Belge OCR

Taranmış belge ve PDF'ten metin, tablo ve düzen kutuları çıkarma. Sohbet ucu yerine OCR ucu kullanılır; görsel ya da PDF gömülü gönderilir, uzak URL kabul edilmez.

## Gömme (vektörleştirme)

RAG ve anlamsal arama için metni vektöre çevirme. Vektör boyutu dimensions parametresiyle ayarlanabilir.

## Yeniden sıralama

Arama sonuçlarını sorguya göre alaka düzeyine dizme; belgeler metin olarak gönderilir.

## İçerik güvenliği

Metni güvenli, tartışmalı veya güvensiz olarak sınıflandırma ve risk kategorilerini bildirme; yanıt OpenAI moderasyon biçimindedir.

## Ses tanıma (ASR)

Ses kaydını metne çevirme ve altyazı üretme; dosya multipart/form-data ile file alanında gönderilir, srt ve verbose_json biçimleri desteklenir.

## Ses üretimi (TTS)

Metni doğal sese çevirme. Hazır seslerden birini voice alanında seçin; akışlı yanıt yalnız pcm biçiminde döner.

## Tipli karar ve sınıflandırma

Metin (görsel destekli modellerde görsel de) için choice, score ve noul sorularını tek geçişte olasılıklarıyla yanıtlama; bu modeller metin üretmez.
