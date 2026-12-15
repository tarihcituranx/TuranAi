# Gizlilik Politikası, Kurumsal Tanımlar, Bağımsızlık ve Yetkili Kurum İş Birliği (Takedown) Politikası

- **Belge Sürümü:** `v2.6.0` • **İlk Yayın Tarihi:** `08.12.2026` • **Son Güncelleme:** `15.12.2026`
- **Geliştirici:** Turan KAYA — `tarihcituranx@proton.me` — [github.com/tarihcituranx](https://github.com/tarihcituranx)
- **İlgili Hukuki Belgeler:** [KVKK Aydınlatma Metni (`KVKK_AYDINLATMA_METNI.md`)](./KVKK_AYDINLATMA_METNI.md) • [Kullanım Koşulları ve Sorumluluk Reddi (`KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md`)](./KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md)

Bu politika TuranX Code’un veri akışını açıklar. Kullanıcıdan bu politika için kabul veya açık rıza alınmaz. Geliştiriciyle iletişime geçtiğinizde, o faaliyete ilişkin bilgiler ayrı KVKK aydınlatma metninde yer alır.

---

## 1. EVREN Nedir, Hangi Kuruma Bağlıdır ve Bu Proje ile İlişkisi Nedir?

- **EVREN Platformu Kimdir?** **EVREN** (*"EVREN — Yapay Zekâ & Etiketleme Platformu / Savunma Sanayiinin Yapay Zekâ EVREN'i"*, `https://evren.ssyz.org.tr`), **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB, `https://www.ssb.gov.tr`)** bünyesinde ve koordinasyonunda yürütülen **Savunma Sanayii Yapay Zekâ Platformu (SSYZ, `https://ssyz.org.tr`)** ile **Savunma Sanayii Yapay Zekâ Yetenek Kümelenmesi (SAYZEK, `https://www.sayzek.org.tr`)** çatısı altında geliştirilmiş milli yapay zekâ ve Büyük Dil Modeli (LLM) çıkarım platformudur.
- **Claude Code Kimdir?** **Claude Code**, ABD merkezli **Anthropic, PBC** (`https://www.anthropic.com` / `https://claude.ai`) şirketinin geliştirdiği terminal tabanlı yapay zekâ kodlama asistanıdır ve kurumsal geçit (`ANTHROPIC_BASE_URL`) desteği sayesinde farklı API geçitlerine bağlanabilmektedir.
- **TuranX Code (Bu Proje) Nedir?** **TuranX Code**, geliştirici **Turan KAYA** tarafından hiçbir kuruma bağlı olmaksızın tamamen bireysel ve ücretsiz olarak geliştirilmiş açık kaynaklı bir **yerel kurulum ve başlatma sihirbazıdır**. Teknik bilgisi olmayan kullanıcıların bilgisayarlarına Claude Code CLI aracını kurup Türkiye'deki EVREN LLM Geçidine (`https://evren-llmapi.ssyz.org.tr`) bağlamasını kolaylaştırır. **Bu projenin T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB), SSYZ, SAYZEK, EVREN yönetimi, e-Devlet Kapısı veya Anthropic, PBC ile hiçbir resmî, kurumsal veya organik bağı yoktur.**

---

## 2. Tek Bakışta Gizlilik Özeti (Sade Türkçe)

- **Uygulama arayüzü cihazınızda çalışır:** TuranX Code arayüzü `127.0.0.1` üzerinden açılır. Uygulamanın geliştiriciye telemetri gönderen bir özelliği yoktur. Geliştiriciye doğrudan ilettiğiniz başvuru ve yazışmalar için [KVKK Aydınlatma Metni](./KVKK_AYDINLATMA_METNI.md) geçerlidir.
- **e-Devlet şifrenizi görmeyiz ve istemeyiz:** e-Devlet girişi uygulama içinde değil, doğrudan kendi internet tarayıcınızda resmî `https://evren.ssyz.org.tr/` ve `https://giris.turkiye.gov.tr/` adresleri üzerinden yapılır.
- **API anahtarınız cihazınızda saklanır:** TuranX Code geliştiricisi anahtarı görmez, almaz veya saklamaz. TuranX Code, kimlik doğrulaması için anahtarı doğrudan EVREN’e gönderir. Yerel saklama Windows’ta DPAPI, macOS’ta Anahtar Zinciri, Linux’ta Secret Service ile yapılır. Linux’ta güvenli kasa kullanılamazsa anahtar `0600` izinli yerel dosyada tutulur.
- **Hatırlanan seçimler cihazınızda kalır:** Son seçtiğiniz model, çalışma klasörünün yolu ve izin modu ayar klasöründeki `ui_prefs.json` dosyasında; EVREN’in herkese açık model listesi `models-cache.json` dosyasında tutulur. Bunlar geliştiriciye gönderilmez.
- **Ağ testi isteğe bağlıdır:** Sorun giderme’deki **Ağı test et** düğmesine basmadıkça çalışmaz. Basarsanız internet sağlayıcınızı göstermek için IP adresiniz ipinfo.io’ya, ağ girişi denetimi için Google’a, IPv4/IPv6 denetimi için Cloudflare’e görünür. Anahtarınız gönderilmez, sonuç saklanmaz.
- **Hata kaydı isteğe bağlıdır:** Varsayılan olarak kapalıdır. Açarsanız hatalar yalnız bilgisayarınızda, kişisel bilgilerden temizlenerek kaydedilir. Geliştiriciye kendiliğinden hiçbir şey gitmez; raporu görüp isterseniz GitHub’da herkese açık bir sorun bildirimi olarak kendiniz gönderirsiniz.
- **Kullanım özeti cihazınızda hesaplanır:** En çok kullandığınız modeller ve yıl özeti bilgisayarınızdaki Claude Code kayıtlarından hesaplanır; sohbet içeriği okunmaz, sonuç gönderilmez.
- **Codex CLI ve OpenCode isteğe bağlıdır:** Bu araçları kendiniz kurup başlatma ekranında seçerseniz istekleriniz yine EVREN’e gider. Anahtarınız bu araçların ayar dosyalarına yazılmaz; yalnız açılan terminal penceresinin ortamında tutulur. Araçların kendi sunucularına yaptığı bağlantılar için [KVKK Aydınlatma Metni 4.7. bölüm](./KVKK_AYDINLATMA_METNI.md) geçerlidir.
- **Mevcut Claude ayarlarınız bozulmaz:** Kendi `~/.claude/settings.json` dosyanıza dokunulmaz; TuranX Code ayrı bir ayar dosyası (`--settings`) ile çalışır.
- **Cihazınızdaki uygulama kayıtları:** TuranX Code ayarları, kota önbelleği, şifreli anahtar dosyası veya işletim sistemi kasasındaki `evren_llm` kaydı cihazınızda bulunur. Bu kayıtları cihazınızdan kaldırabilirsiniz. Claude Code oturum kayıtları kendi yapılandırma dizininde, dışa aktardığınız sohbet arşivleri ise seçtiğiniz klasörde ayrı tutulur. EVREN’de veya GitHub’da tutulan kayıtlarla ilgili başvuru yolları [KVKK Aydınlatma Metni’nin 6. bölümünde](./KVKK_AYDINLATMA_METNI.md) açıklanır.

---

## 3. Doğrudan Ağ Bağlantıları ve Bağımsız Veri Sorumluları Tablosu

TuranX Code çalışırken bilgisayarınız geliştiriciye hiç uğramadan doğrudan aşağıdaki kurum ve şirketlerin resmî sunucularıyla konuşur:

| Hedef Sunucu | İşletmeci Kurum / Veri Sorumlusu | Ne Zaman Bağlanır ve Hangi Veriler Gider? | İlgili Kurumun KVKK / Gizlilik Metni |
| :--- | :--- | :--- | :--- |
| **`evren.ssyz.org.tr`, `evren-llmapi.ssyz.org.tr` & `api.ssyz.org.tr`** | **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB)** — SSYZ / SAYZEK EVREN Yönetimi (`ssyz@ssb.gov.tr`) | Anahtar doğrulama, şart onayı (`POST /v1/terms/accept`), kota/model sorgusu ve asistana yazdığınız tüm mesaj/kod istemleri; ayrıca anahtarsız olarak platform durumu, model yoğunluğu ve CR kazanma kuralları (`api.ssyz.org.tr/api/v1/public/…`, yalnız IP adresi görünür) *(Türkiye içi egemen altyapı)* | [EVREN Portalı](https://evren.ssyz.org.tr/) • [SSB (`ssb.gov.tr`)](https://www.ssb.gov.tr) • [SSYZ](https://ssyz.org.tr/) • [SAYZEK KVKK](https://www.sayzek.org.tr/) |
| **`turkiye.gov.tr` & `kimlik.ssb.gov.tr`** | **T.C. Cumhurbaşkanlığı Siber Güvenlik Başkanlığı** (e-Devlet Kapısı yönetimi), **Türksat Uydu Haberleşme Kablo TV ve İşletme A.Ş.** (geliştirme ve işletme) ve **SSB** | Kendi tarayıcınızda EVREN’e e-Devlet ile giriş yaparken | [e-Devlet Yasal Bildirimi](https://www.turkiye.gov.tr/bilgilendirme?konu=yasalBildirim) |
| **`downloads.claude.ai` & `claude.ai`** | **Anthropic, PBC** (San Francisco, ABD) | Kurulum adımında resmi `claude.exe` indirilirken ve CLI sürüm kontrolünde (IP adresi, OS/mimari — *Yurt dışı / KVKK m.9*) | [Anthropic Privacy Policy](https://www.anthropic.com/legal/privacy) |
| **`github.com`, `api.github.com` ve GitHub paket dağıtım adresleri** | **GitHub, Inc.** (San Francisco, ABD) | Güncelleme denetiminde ve paket indirmede GitHub bağlantı bilgilerini alır. Depo ziyaretleri ve kullanıcı tarafından başlatılan Git kurulum sorguları da GitHub’a bağlanabilir. *(Yurt dışı / KVKK m.9)* | [GitHub Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) |
| **`ipinfo.io`, `connectivitycheck.gstatic.com`, `1.1.1.1`, `example.com`** | **IPinfo, Inc.**, **Google LLC**, **Cloudflare, Inc.** (ABD), **IANA** | Yalnızca kullanıcı Sorun giderme’de **Ağı test et** düğmesine basarsa: IP adresi ve standart bağlantı bilgileri. Anahtar gönderilmez. *(Yurt dışı / KVKK m.9)* | [IPinfo](https://ipinfo.io/privacy-policy) • [Google](https://policies.google.com/privacy) • [Cloudflare](https://developers.cloudflare.com/1.1.1.1/privacy/public-dns-resolver/) |
| **Microsoft `winget` & `python.org`** | **Microsoft Corporation** ve **Python Software Foundation** (ABD) | Yalnızca kullanıcı **Uzman ve araçlar** çekmecesinden eksik paket kurulumunu kendisi başlatırsa | [Microsoft Gizlilik Bildirimi](https://privacy.microsoft.com/tr-tr/privacystatement) • [Python Privacy Policy](https://www.python.org/privacy/) |

> **İpucu (Maksimum Ağ İzolasyonu):** Claude Code CLI'nin model istekleri dışındaki arka plan Anthropic sürüm/telemetri trafiğini tamamen kapatmak isterseniz TuranX Code `settings.json` içindeki `env` bloğuna `"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"` ekleyebilirsiniz (bu durumda CLI otomatik güncellemeleri kapanır).

---

## 4. Kullanım bilgilerine erişim

Lisans ve kullanım bilgileri ayrı belgede yer alır. [Kullanım bilgileri ve sorumluluğun sınırları](./KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md)

---

## 5. Marka, telif ve içerik bildirimleri

1. **Telif ve Açık Kaynak Lisansı:** Yazılımın tüm özgün kaynak kodları **5846 sayılı Fikir ve Sanat Eserleri Kanunu m.2/1** kapsamında geliştirici **Turan KAYA** tarafından yazılmış olup [MIT Lisansı](./LICENSE) ile açık kaynak olarak paylaşılmıştır.
2. **Tanımlayıcı Ad Kullanımı:** Proje içinde geçen *"EVREN"*, *"SSYZ"* ve *"Claude Code"* ibareleri herhangi bir ticari kazanç veya resmi temsil iddiası taşımaksızın, **6769 sayılı Sınai Mülkiyet Kanunu m.7/5-(b) ve (c)** bentleri çerçevesinde yalnızca yazılımın hangi API geçidi ve hangi CLI aracıyla teknik olarak uyumlu çalıştığını kullanıcıya açıklamak amacıyla kullanılmıştır.
3. **Bildirim usulü.** Yetkili kurum, hak sahibi veya yetkili temsilcisi bildirimi `tarihcituranx@proton.me` adresine iletebilir. Bildirimde gönderenin adı veya kurum unvanı ve dönüş adresi, hak sahipliği ya da temsil yetkisi, ilgili dosya yolu veya URL, iddianın dayanağı ve istenen işlem belirtilir. Bir makam kararına dayanılıyorsa kararın tarih ve sayısı ile ilgili kısmı paylaşılır. İnceleme için gerekli bilgiler eksikse yalnızca eksik bilgiler istenir.
4. **İnceleme ve işlem kapsamı.** Geliştirici, bildirimde belirtilen içeriği ve dayanağı inceler. İhlal tespit edilirse geliştiricinin yönetimindeki ilgili ad, işaret, görsel, dosya veya yayın bakımından ihlali giderecek düzeltme, değiştirme, erişimi sınırlandırma ya da yayından kaldırma işlemi uygulanır. Bağlayıcı karar veya doğrudan uygulanabilir bir yasal yükümlülük varsa işlem, öngörülen kapsamda ve sürede yerine getirilir. Deponun tamamını kapsayan bir işlem, ancak deponun tamamı bakımından böyle bir karar veya yasal yükümlülük varsa bu usul kapsamında uygulanır.
5. **Yönetim sınırı.** Geliştiricinin uygulayabileceği işlemler kendi yönettiği depo ve yayınlarla sınırlıdır. Bağımsız GitHub çatalları, aynalar ve üçüncü kişilerin cihazlarına indirilmiş kopyalar kendi sahiplerinin veya ilgili platformun yönetimindedir. Kişisel verilere ilişkin başvurular [KVKK Aydınlatma Metni’ndeki usule](./KVKK_AYDINLATMA_METNI.md) tabidir. GitHub’a doğrudan iletilen içerik bildirimlerinde [GitHub’ın içerik kaldırma usulleri](https://docs.github.com/en/site-policy/content-removal-policies/submitting-content-removal-requests) geçerlidir.

---

## 6. English Summary (Privacy, Liability Disclaimer & Non-Affiliation)

- **Institutional Context & Non-Affiliation:** **EVREN** (`evren.ssyz.org.tr`) is Türkiye's sovereign AI and LLM inference platform operated under the **Presidency of the Republic of Türkiye — Secretariat of Defense Industries (`SSB`) / Defense Industry Artificial Intelligence Platform (`SSYZ` — Savunma Sanayii Yapay Zekâ Platformu) / `SAYZEK`**. **Claude Code** is a terminal AI coding assistant developed by **Anthropic, PBC**. **TuranX Code** is an **independent, unofficial, non-commercial open-source community wizard** coded by **Turan KAYA** (`tarihcituranx@proton.me`) and has **no official affiliation** with SSB, SSYZ, SAYZEK, e-Devlet, or Anthropic, PBC.
- **Local interface and key storage:** The interface runs at `127.0.0.1`. The application sends authentication credentials directly to EVREN and stores the key on your device. The developer does not receive it. Linux uses a local file restricted to the account if the system keyring is unavailable.
- **MIT license:** The software is provided as is, subject to applicable law. Review AI-generated commands and file changes before running or applying them.
- **Content notices.** Identify the specific material, the asserted right or legal basis, your authority to act, and the action requested. Send the notice to `tarihcituranx@proton.me`. Measures under this policy apply to the identified material in repositories and releases the developer controls. Repository-wide action under this policy requires a binding decision or legal obligation covering the entire repository. Binding decisions and legal duties are handled within their applicable scope and deadlines.
