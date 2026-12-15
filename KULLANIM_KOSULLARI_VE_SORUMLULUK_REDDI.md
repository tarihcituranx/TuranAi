# Kullanım Koşulları, Kullanıcı Sorumluluğu ve Geliştirici Sorumluluk Reddi Beyanı (Disclaimer)

| Belge Bilgisi | Değer |
| :--- | :--- |
| **Belge Sürümü** | `v2.3.0` |
| **İlk Yayın Tarihi** | `08 Aralık 2026` |
| **Son Güncelleme** | `15 Aralık 2026` |
| **Geliştirici** | Turan KAYA (`tarihcituranx@proton.me` • `https://github.com/tarihcituranx`) |

---

## 1. Kısaltmaların Açık Karşılıkları

- **SSB:** T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (`https://www.ssb.gov.tr`)
- **SSYZ:** Savunma Sanayii Yapay Zekâ Platformu (`https://ssyz.org.tr`)
- **SAYZEK:** Savunma Sanayii Yapay Zekâ Yetenek Kümelenmesi (`https://www.sayzek.org.tr`)
- **EVREN:** T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB) bünyesindeki Savunma Sanayii Yapay Zekâ Platformu (SSYZ) çatısı altında işletilen *EVREN — Yapay Zekâ & Etiketleme Platformu* (`https://evren.ssyz.org.tr`)
- **KVKK:** 6698 sayılı Kişisel Verilerin Korunması Kanunu
- **TBK:** 6098 sayılı Türk Borçlar Kanunu
- **TCK:** 5237 sayılı Türk Ceza Kanunu
- **FSEK:** 5846 sayılı Fikir ve Sanat Eserleri Kanunu
- **SMK:** 6769 sayılı Sınai Mülkiyet Kanunu

---

## 2. Yazılımın olduğu gibi sunulması ve sorumluluğun sınırları

TuranX Code, [MIT Lisansı](./LICENSE) kapsamında ücretsiz olarak ve olduğu gibi sunulur. Uygulanabilir emredici hükümlerden doğan hak ve yükümlülükler saklıdır. Özellikle ağır kusur için önceden sorumsuzluk öngörülemez. [TBK m.115](https://www.mevzuat.gov.tr/MevzuatMetin/1.5.6098.pdf)

---

## 3. Asistan çıktıları ve komutlar

TuranX Code, kullanıcının bilgisayarındaki **Claude Code CLI** (Anthropic, PBC) aracını **EVREN LLM Geçidine** (`evren-llmapi.ssyz.org.tr`) bağlayan bağımsız bir yerel istemcidir. EVREN’in kendi kullanım şartları, hizmetin kabul istediği durumlarda ayrı ekranda gösterilir. Bu sayfa, uygulamanın kullanımına ilişkin bilgi verir.

1. **İstemler ve çıktılar:** TuranX Code, oturumlardaki istemleri ve model çıktılarını geliştiriciye iletmez. Yapay zekâ çıktıları hatalı veya eksik olabilir. Önemli kararlar ve işlemler için sonucu doğrulayın.
2. **Dosya ve terminal işlemleri:** Claude Code, verilen izinlere göre dosya değiştirebilir ve terminal komutları çalıştırabilir. Çalışma klasörünü seçerken erişim kapsamına dikkat edin, önemli dosyaları yedekleyin ve önerilen işlemleri uygulamadan önce inceleyin.
3. **Model önerileri ve bilgilendirmeler:** Model kartlarındaki “Uygun olduğu işler” satırları, iş seçici ve hız bilgileri EVREN’in verdiği teknik bilgilerden ve belirli bir tarihte yapılan ölçümlerden otomatik çıkarılır; bir modelin o işte başarılı olacağını garanti etmez. Modeller geliştiricilerinin eğitim tercihlerini taşır ve bazı konularda eksik ya da tek yönlü yanıt verebilir.
4. **Akademik kullanım:** Tez ve akademik metinlerde model kaynak, alıntı veya sayfa numarası uydurabilir. Her bilgiyi asıl kaynağından doğrulamak, kurumunuzun yapay zekâ kullanım kurallarına uymak ve kişisel veri içeren belgeleri anonimleştirmek kullanıcının sorumluluğundadır.
5. **Hukuka uygun kullanım:** Geçerli mevzuata, üçüncü kişilerin haklarına ve EVREN’in Kabul Edilebilir Kullanım Politikasına uyun.

---

## 4. API Anahtarı Güvenliği, Kredi/Kota Harcaması ve Üçüncü Taraf Hizmet Kesintileri

1. **Kota ve kredi (`CR`) tüketimi:** Model çağrıları ve Claude Code’un kullanıma bağlı ek istekleri EVREN hesabınıza yansıyabilir. Kota, yoğun saat tarifesi ve ücretlendirme bilgilerini EVREN hesabınızdan kontrol edebilirsiniz.
2. **Cihaz güvenliği:** Anahtarı başka kişilerle paylaşmayın. Yerel saklama yöntemleri ve anahtarın EVREN’e iletimi [Gizlilik Politikası](./PRIVACY.md) içinde açıklanır.
3. **Üçüncü taraf hizmetleri:** EVREN, Anthropic ve paket sağlayıcılarının hizmetlerindeki kesintiler veya değişiklikler uygulamanın işleyişini etkileyebilir.

---

## 5. Resmi Olmama ve Yetkili Kurum Taleplerine Uyum

TuranX Code’un **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB)**, **Savunma Sanayii Yapay Zekâ Platformu (SSYZ)**, **SAYZEK**, **EVREN yönetimi**, **e-Devlet Kapısı** ve **Anthropic, PBC** ile resmî veya kurumsal bağı yoktur. Marka, telif veya içerik bildirimlerinin kanalı, gerekli bilgileri ve işlem kapsamı [Gizlilik Politikası’nın 5. bölümünde](./PRIVACY.md#5-marka-telif-ve-içerik-bildirimleri) yer alır.
