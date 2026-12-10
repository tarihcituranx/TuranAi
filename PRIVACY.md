# Gizlilik Politikası, Kurumsal Tanımlar, Bağımsızlık ve Yetkili Kurum İş Birliği (Takedown) Politikası

- **Belge Sürümü:** `v2.2.1` • **İlk Yayın Tarihi:** `08.12.2026` • **Son Güncelleme:** `10.12.2026`
- **Geliştirici:** Turan KAYA — `tarihcituranx@proton.me` — [github.com/tarihcituranx](https://github.com/tarihcituranx)
- **İlgili Hukuki Belgeler:** [KVKK Aydınlatma Metni (`KVKK_AYDINLATMA_METNI.md`)](./KVKK_AYDINLATMA_METNI.md) • [Kullanım Koşulları ve Sorumluluk Reddi (`KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md`)](./KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md)

Bu politika Evren Code’un veri akışını açıklar. Kullanıcıdan bu politika için kabul veya açık rıza alınmaz. Geliştiriciyle iletişime geçtiğinizde, o faaliyete ilişkin bilgiler ayrı KVKK aydınlatma metninde yer alır.

---

## 1. EVREN Nedir, Hangi Kuruma Bağlıdır ve Bu Proje ile İlişkisi Nedir?

- **EVREN Platformu Kimdir?** **EVREN** (*"EVREN — Yapay Zekâ & Etiketleme Platformu / Savunma Sanayiinin Yapay Zekâ EVREN'i"*, `https://evren.ssyz.org.tr`), **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB, `https://www.ssb.gov.tr`)** bünyesinde ve koordinasyonunda yürütülen **Savunma Sanayii Yapay Zekâ Platformu (SSYZ, `https://ssyz.org.tr`)** ile **Savunma Sanayii Yapay Zekâ Yetenek Kümelenmesi (SAYZEK, `https://www.sayzek.org.tr`)** çatısı altında geliştirilmiş milli yapay zekâ ve Büyük Dil Modeli (LLM) çıkarım platformudur.
- **Claude Code Kimdir?** **Claude Code**, ABD merkezli **Anthropic, PBC** (`https://www.anthropic.com` / `https://claude.ai`) şirketinin geliştirdiği terminal tabanlı yapay zekâ kodlama asistanıdır ve kurumsal geçit (`ANTHROPIC_BASE_URL`) desteği sayesinde farklı API geçitlerine bağlanabilmektedir.
- **Evren Code (Bu Proje) Nedir?** **Evren Code**, geliştirici **Turan KAYA** tarafından hiçbir kuruma bağlı olmaksızın tamamen bireysel ve ücretsiz olarak geliştirilmiş açık kaynaklı bir **yerel kurulum ve başlatma sihirbazıdır**. Teknik bilgisi olmayan kullanıcıların bilgisayarlarına Claude Code CLI aracını kurup Türkiye'deki EVREN LLM Geçidine (`https://evren-llmapi.ssyz.org.tr`) bağlamasını kolaylaştırır. **Bu projenin T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB), SSYZ, SAYZEK, EVREN yönetimi, e-Devlet Kapısı veya Anthropic, PBC ile hiçbir resmî, kurumsal veya organik bağı yoktur.**

---

## 2. Tek Bakışta Gizlilik Özeti (Sade Türkçe)

- **Geliştirici sunucusu yoktur (%0 veri toplama):** Evren Code yalnızca sizin kendi bilgisayarınızda (`127.0.0.1`) çalışır. Geliştirici Turan KAYA'ya ait hiçbir sunucu, veritabanı, çerez (cookie), reklam veya gizli analitik/telemetri mekanizması **yoktur**.
- **e-Devlet şifrenizi görmeyiz ve istemeyiz:** e-Devlet girişi uygulama içinde değil, doğrudan kendi internet tarayıcınızda resmî `https://evren.ssyz.org.tr/` ve `https://giris.turkiye.gov.tr/` adresleri üzerinden yapılır.
- **API anahtarınız cihazınızda saklanır:** Evren Code geliştiricisi anahtarı görmez, almaz veya saklamaz. Evren Code, kimlik doğrulaması için anahtarı doğrudan EVREN’e gönderir. Yerel saklama Windows’ta DPAPI, macOS’ta Anahtar Zinciri, Linux’ta Secret Service ile yapılır. Linux’ta güvenli kasa kullanılamazsa anahtar `0600` izinli yerel dosyada tutulur.
- **Mevcut Claude ayarlarınız bozulmaz:** Kendi `~/.claude/settings.json` dosyanıza dokunulmaz; Evren Code ayrı bir ayar dosyası (`--settings`) ile çalışır.
- **Yerel verileri bilgisayarınızdan tamamen silme:** Windows'ta `%APPDATA%\EvrenCode` ve `%LOCALAPPDATA%\Programs\EvrenCode` (Linux'ta `~/.config/evren-code`) klasörlerini silerek ve işletim sistemi anahtar kasasından `evren_llm` kaydını kaldırarak tüm yerel kayıtları anında temizleyebilirsiniz.

---

## 3. Doğrudan Ağ Bağlantıları ve Bağımsız Veri Sorumluları Tablosu

Evren Code çalışırken bilgisayarınız geliştiriciye hiç uğramadan doğrudan aşağıdaki kurum ve şirketlerin resmî sunucularıyla konuşur:

| Hedef Sunucu | İşletmeci Kurum / Veri Sorumlusu | Ne Zaman Bağlanır ve Hangi Veriler Gider? | İlgili Kurumun KVKK / Gizlilik Metni |
| :--- | :--- | :--- | :--- |
| **`evren.ssyz.org.tr` & `evren-llmapi.ssyz.org.tr`** | **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB)** — SSYZ / SAYZEK EVREN Yönetimi (`ssyz@ssb.gov.tr`) | Anahtar doğrulama, şart onayı (`POST /v1/terms/accept`), kota/model sorgusu ve asistana yazdığınız tüm mesaj/kod istemleri *(Türkiye içi egemen altyapı)* | [EVREN Portalı](https://evren.ssyz.org.tr/) • [SSB (`ssb.gov.tr`)](https://www.ssb.gov.tr) • [SSYZ](https://ssyz.org.tr/) • [SAYZEK KVKK](https://www.sayzek.org.tr/) |
| **`turkiye.gov.tr` & `kimlik.ssb.gov.tr`** | **T.C. Cumhurbaşkanlığı Siber Güvenlik Başkanlığı** (e-Devlet Kapısı yönetimi), **Türksat Uydu Haberleşme Kablo TV ve İşletme A.Ş.** (geliştirme ve işletme) ve **SSB** | Kendi tarayıcınızda EVREN’e e-Devlet ile giriş yaparken | [e-Devlet Yasal Bildirimi](https://www.turkiye.gov.tr/bilgilendirme?konu=yasalBildirim) |
| **`downloads.claude.ai` & `claude.ai`** | **Anthropic, PBC** (San Francisco, ABD) | Kurulum adımında resmi `claude.exe` indirilirken ve CLI sürüm kontrolünde (IP adresi, OS/mimari — *Yurt dışı / KVKK m.9*) | [Anthropic Privacy Policy](https://www.anthropic.com/legal/privacy) |
| **`github.com` & `api.github.com`** | **GitHub, Inc.** (San Francisco, ABD) | Depo ziyaretinde veya `winget` olmayan eski Windows'ta kullanıcı "Git kur" dediğinde sürüm sorgusunda *(Yurt dışı / KVKK m.9)* | [GitHub Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) |
| **Microsoft `winget` & `python.org`** | **Microsoft Corporation** ve **Python Software Foundation** (ABD) | Yalnızca kullanıcı **Uzman ve araçlar** çekmecesinden eksik paket kurulumunu kendisi başlatırsa | [Microsoft Gizlilik Bildirimi](https://privacy.microsoft.com/tr-tr/privacystatement) • [Python Privacy Policy](https://www.python.org/privacy/) |

> **İpucu (Maksimum Ağ İzolasyonu):** Claude Code CLI'nin model istekleri dışındaki arka plan Anthropic sürüm/telemetri trafiğini tamamen kapatmak isterseniz Evren Code `settings.json` içindeki `env` bloğuna `"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"` ekleyebilirsiniz (bu durumda CLI otomatik güncellemeleri kapanır).

---

## 4. Kullanım bilgilerine erişim

Lisans ve kullanım bilgileri ayrı belgede yer alır. [Kullanım bilgileri ve sorumluluğun sınırları](./KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md)

---

## 5. Marka Hakları ve Yetkili Kurum İş Birliği / Kaldırma (Takedown) Taahhüdü

1. **Telif ve Açık Kaynak Lisansı:** Yazılımın tüm özgün kaynak kodları **5846 sayılı Fikir ve Sanat Eserleri Kanunu m.2/1** kapsamında geliştirici **Turan KAYA** tarafından yazılmış olup [MIT Lisansı](./LICENSE) ile açık kaynak olarak paylaşılmıştır.
2. **Tanımlayıcı Ad Kullanımı:** Proje içinde geçen *"EVREN"*, *"SSYZ"* ve *"Claude Code"* ibareleri herhangi bir ticari kazanç veya resmi temsil iddiası taşımaksızın, **6769 sayılı Sınai Mülkiyet Kanunu m.7/5-(b) ve (c)** bentleri çerçevesinde yalnızca yazılımın hangi API geçidi ve hangi CLI aracıyla teknik olarak uyumlu çalıştığını kullanıcıya açıklamak amacıyla kullanılmıştır.
3. **Yetkili Kurum Taleplerine Derhal Uyum:** **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB)**, **SSYZ / SAYZEK / EVREN yönetimi** veya ilgili diğer hak sahipleri tarafından; proje adının, arayüzdeki logo/ikonların değiştirilmesi ya da bu GitHub deposunun tamamen yayından kaldırılması yönünde **`tarihcituranx@proton.me`** adresine iletilecek herhangi bir talep veya bildirim, geliştirici tarafından **hiçbir ihtilafa mahal bırakmaksızın iyi niyetle ve derhal yerine getirilecektir**.

---

## 6. English Summary (Privacy, Liability Disclaimer & Non-Affiliation)

- **Institutional Context & Non-Affiliation:** **EVREN** (`evren.ssyz.org.tr`) is Türkiye's sovereign AI and LLM inference platform operated under the **Presidency of the Republic of Türkiye — Secretariat of Defense Industries (`SSB`) / Defense Industry Artificial Intelligence Platform (`SSYZ` — Savunma Sanayii Yapay Zekâ Platformu) / `SAYZEK`**. **Claude Code** is a terminal AI coding assistant developed by **Anthropic, PBC**. **Evren Code** is an **independent, unofficial, non-commercial open-source community wizard** coded by **Turan KAYA** (`tarihcituranx@proton.me`) and has **no official affiliation** with SSB, SSYZ, SAYZEK, e-Devlet, or Anthropic, PBC.
- **Local interface and key storage:** The interface runs at `127.0.0.1`. The application sends authentication credentials directly to EVREN and stores the key on your device. The developer does not receive it. Linux uses a local file restricted to the account if the system keyring is unavailable.
- **MIT license:** The software is provided as is, subject to applicable law. Review AI-generated commands and file changes before running or applying them.
- **Good-Faith Takedown Policy:** Any request from SSB / SSYZ / EVREN officials or trademark holders sent to `tarihcituranx@proton.me` regarding naming, visual assets, or repository removal will be honored promptly and unconditionally.
