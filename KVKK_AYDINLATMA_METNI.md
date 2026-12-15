# 6698 Sayılı Kişisel Verilerin Korunması Kanunu (KVKK) Kapsamında Kurumsal Tanımlar, Teknik Veri Akışı ve İhtiyati Aydınlatma Metni

| KVKK Aydınlatma Metni Sürüm Bilgisi | Değer |
| :--- | :--- |
| **KVKK Metin Sürümü** | `v2.6.0` |
| **İlk Yayın Tarihi** | `08 Aralık 2026` (`08.12.2026`) |
| **Son Güncelleme Tarihi** | `15 Aralık 2026` (`15.12.2026`) |
| **Açık Kaynak Proje Deposu** | `https://github.com/tarihcituranx/TuranAi` |
| **İlişkili Sorumluluk Reddi Belgesi** | [`KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md`](./KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md) |

> **Önemli Ön Bilgilendirme (Tam Bağımsızlık ve Gayriresmî Topluluk Projesi Beyanı):**
> **TuranX Code**, bağımsız yazılım geliştiricisi **Turan KAYA** tarafından bireysel ve ticari olmayan açık kaynaklı bir topluluk aracı olarak sıfırdan kodlanmış **yerel (client-side)** bir kurulum ve başlatma sihirbazıdır.
>
> TuranX Code’un EVREN yönetimi, SSB, SSYZ, SAYZEK, e-Devlet Kapısı ve Anthropic, PBC ile resmî veya kurumsal bağı yoktur. Proje bu kuruluşlar adına yürütülmez ve onaylarını taşımaz.
>
> TuranX Code, Claude Code’u SSB bünyesinde geliştirilen EVREN hizmetine bağlayan yerel bir istemcidir. Geliştirici EVREN platformunu işletmez. TuranX Code, API anahtarını kimlik doğrulaması için doğrudan EVREN’e gönderir ve geliştiriciye iletmez. Bu belgenin 5. ve 6. bölümleri geliştiriciyle doğrudan iletişime ilişkin aydınlatmayı içerir. Belge bilgilendirme amacıyla sunulur. Kabul veya açık rıza istenmez.

---

## 1. Kısaltmalar ve İlgili Kurumların Açık Tanımları

Bu metinde geçen kısaltmaların tam açılımları ve sistemlerin bağlı oldukları kurum/kuruluşların hukuki kimlikleri aşağıdadır:

| Kısaltma | Tam Açılımı |
| :--- | :--- |
| **SSB** | **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı** (`https://www.ssb.gov.tr`) |
| **SSYZ** | **Savunma Sanayii Yapay Zekâ Platformu** (`https://ssyz.org.tr`) |
| **SAYZEK** | **Savunma Sanayii Yapay Zekâ Yetenek Kümelenmesi** (`https://www.sayzek.org.tr`) |
| **EVREN** | SSB ve SSYZ bünyesinde işletilen **EVREN — Yapay Zekâ & Etiketleme Platformu** (`https://evren.ssyz.org.tr`) |
| **KVKK** | **6698 sayılı Kişisel Verilerin Korunması Kanunu** |
| **DPAPI** | **Windows Data Protection API** *(Windows Kullanıcı Verisi Koruma Şifreleme Arayüzü)* |

1. **EVREN (`evren.ssyz.org.tr` / `evren-llmapi.ssyz.org.tr`):**
   - **Bağlı Olduğu Kurum:** **T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı ("SSB", `https://www.ssb.gov.tr`)** bünyesinde ve koordinasyonunda yürütülen **Savunma Sanayii Yapay Zekâ Platformu ("SSYZ", `https://ssyz.org.tr`)** ile **Savunma Sanayii Yapay Zekâ Yetenek Kümelenmesi ("SAYZEK", `https://www.sayzek.org.tr`)** ekosistemi altında işletilen uçtan uca milli yapay zekâ, veri etiketleme, dağıtık GPU model eğitimi ve Büyük Dil Modeli (LLM) çıkarım platformudur (*resmî portal tanımıyla: "EVREN — Yapay Zekâ & Etiketleme Platformu / Savunma Sanayiinin Yapay Zekâ EVREN'i"*).
   - **EVREN Kurumsal İletişim Bilgileri (Resmî Portal Kayıtlarına Göre):** T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı, Devlet Mah. Süleyman Emin Caddesi No: 6–7, 06420 Çankaya / Ankara — E-posta: `ssyz@ssb.gov.tr` — Web: `https://evren.ssyz.org.tr/` ve `https://www.ssb.gov.tr`.
   - **Teknik İşlevi:** Türkiye sınırları içerisindeki egemen yüksek başarımlı hesaplama (HPC / GPU) altyapısı üzerinden `evren-llmapi.ssyz.org.tr/v1` adresinde OpenAI ve Anthropic mesaj protokolleriyle uyumlu LLM API geçidi (*EVREN LLM Gateway*) sunar.

2. **Claude Code CLI (`claude.exe` / `claude`):**
   - **Bağlı Olduğu Şirket:** Amerika Birleşik Devletleri (San Francisco, California) merkezli **Anthropic, PBC** (*Public Benefit Corporation*, `https://www.anthropic.com` / `https://claude.ai`) tarafından geliştirilen komut satırı tabanlı yapay zekâ kodlama ve dosya düzenleme asistanı yazılımıdır.
   - **TuranX Code İçindeki Rolü:** Normal şartlarda Anthropic'in kendi bulutuna bağlanan Claude Code CLI aracı, kendi resmi `ANTHROPIC_BASE_URL` ve `apiKeyHelper` kurumsal geçit ayarları sayesinde **Anthropic bulutu yerine doğrudan Türkiye'deki EVREN LLM Geçidine (`https://evren-llmapi.ssyz.org.tr`)** bağlanacak şekilde yapılandırılır.

3. **TuranX Code (Bu Açık Kaynak Yazılım):**
   - **Geliştiricisi:** **Turan KAYA** (`tarihcituranx@proton.me`, `https://github.com/tarihcituranx`).
   - **Teknik İşlevi:** Teknik bilgisi olmayan kullanıcıların kendi bilgisayarlarına resmi Claude Code CLI aracını indirmesini, kendi EVREN API anahtarlarını işletim sisteminin şifreli kasasına kaydetmesini ve Claude Code'u EVREN geçidine bağlı olarak tek tıkla başlatmasını sağlayan **ücretsiz, sunucusuz, açık kaynaklı yerel kurulum sihirbazıdır**.

---

## 2. Geliştirici / Muhatap Kimliği ve Hukuki Statü (KVKK m.3/1-ı ve m.10/1-a)

Uygulamanın EVREN ile kurduğu bağlantı geliştiricinin sunucusundan geçmez. E-posta veya GitHub üzerinden proje hakkında doğrudan iletişime geçildiğinde, geliştiriciye ulaşan yazışmalar bakımından veri sorumlusu Turan Kaya’dır.

- **Geliştirici / Muhatap:** Turan KAYA *(Bağımsız Açık Kaynak Yazılım Geliştiricisi — Gerçek Kişi)*
- **Ülke:** Türkiye
- **KVKK ve Resmi İletişim E-Posta Adresi:** `tarihcituranx@proton.me`
- **Açık Kaynak Depo Adresi:** `https://github.com/tarihcituranx`

KVKK başvuru usulü ve iletişim kanalları 6. bölümde açıklanır.

---

## 3. Kaynak Kodlara Göre Cihaz İçinde Kalan Veriler ve Teknik Tedbirler (KVKK m.12)

Bu tablo cihazda yapılan işlemleri ve geliştiriciye veri aktarımı olup olmadığını gösterir. Üçüncü taraf hizmetleriyle ağ bağlantıları 4. bölümde açıklanır.

| Yerel İşlem / Veri | Kaynak Kod Modülü | Cihaz İçindeki Korunma Biçimi | Geliştiriciye Aktarım |
| :--- | :--- | :--- | :--- |
| **EVREN API anahtarı** | `core/keystore.py` | Windows’ta DPAPI, macOS’ta Anahtar Zinciri, Linux’ta Secret Service kullanılır. Linux’ta güvenli kasa kullanılamazsa anahtar yalnızca hesap sahibinin erişebildiği `0600` izinli yerel dosyada saklanır. | Yok |
| **Yerel Masaüstü Arayüzü** | `core/ui_server.py` | Sunucu yalnızca `127.0.0.1` adresini dinler. API çağrılarında uygulama açılışında oluşturulan ve oturum boyunca kullanılan yerel oturum belirteci doğrulanır. | Yok |
| **e-Devlet / SSB Kimlik Girişi** | `core/web/api/system.py`, `ui/js/main.js` | Uygulama kendi içinde e-Devlet penceresi açmaz ve kimlik bilgisi istemez; yalnızca kullanıcının kendi varsayılan internet tarayıcısında `https://evren.ssyz.org.tr/` adresini açar. | **Yoktur (%0)** |
| **İzole Claude Ayarları** | `core/claude_setup.py` | Kullanıcının mevcut `~/.claude/settings.json` dosyasına dokunulmaz; `%APPDATA%\EvrenCode\settings.json` (Unix'te `~/.config/evren-code/settings.json`) dosyası `0600` erişim izniyle yerel diskte üretilir. | **Yoktur (%0)** |
| **Yerel tercihler ve önbellekler** | `core/web/prefs.py`, `core/ui_server.py`, `core/panel_status.py` | Ayar klasöründe (`~/.config/evren-code`, Windows’ta `%APPDATA%\EvrenCode`) yalnız bu cihazda tutulur: `ui_prefs.json` (izin modu, son seçilen model adı, çalışma klasörünün yolu), `models-cache.json` (EVREN’in herkese açık model kataloğu; anahtar içermez), `panel-status.json` (kota özeti ve bu bilgisayardaki Claude Code kullanım sayıları). Okunan API anahtarı uygulama açıkken en çok 5 dakika yalnız bellekte tutulur, diske yazılmaz. | **Yoktur (%0)** |
| **Ağ testi** | `core/network_check.py` | Kurulumun “Bilgisayarınızın kurulum durumu” ekranında yalnız bağlantı türü cihazdan okunur ve kurulumun zaten bağlandığı EVREN, `downloads.claude.ai` ve `api.github.com` adreslerine erişim denetlenir; bu hızlı denetimde üçüncü taraf ağ hizmeti kullanılmaz. Ayrıntılı test yalnız kullanıcı Sorun giderme’de **Ağı test et** düğmesine bastığında çalışır. Sonuç ekranda gösterilir, kaydedilmez. IP adresi ekranda kısmen gizlenir; şehir bilgisi gösterilmez. API anahtarı hiçbir test isteğine eklenmez. Bağlanılan hizmetler 4.6 bölümünde yazılıdır. | **Yoktur (%0)** |
| **İsteğe bağlı hata kaydı** | `core/error_log.py` | Varsayılan olarak **kapalıdır**; yalnız kullanıcı Sorun giderme’de “Hataları bu bilgisayarda kaydet” kutusunu işaretlerse çalışır. Uygulamada oluşan hatalar ayar klasöründeki `errors.jsonl` dosyasına (`0600` izinli, en çok 200 kayıt) yazılır. Yazılmadan önce kullanıcı adı, ev klasörü yolu, API anahtarı ve parola benzeri diziler, e-posta ve IP adresleri silinir veya maskelenir. Kayıt kapatıldığında dosya silinir. Kayıtlar kendiliğinden hiçbir yere gönderilmez. Kullanıcı “GitHub’da bildir” düğmesine basarsa tarayıcıda raporla doldurulmuş bir GitHub sorun bildirimi sayfası açılır; bildirim yalnız kullanıcı kendisi gönderirse ve herkese açık olarak yayımlanır (bkz. 4.4). | **Yalnız kullanıcı kendisi gönderirse** |
| **Kullanım özeti** | `core/panel_status.py`, `ui/js/usage.js` | Bu bilgisayardaki Claude Code oturum kayıtlarından yalnız EVREN modelleriyle yapılan kullanım (yanıt ve token sayıları, en çok kullanılan modeller, etkin gün sayısı, en yoğun gün ve saat, proje ve oturum sayısı) cihaz içinde hesaplanır ve gösterilir. Sohbet içeriği okunmaz; hesaplanan özet saklanmaz ve gönderilmez. | **Yoktur (%0)** |
| **Ortak Beceri ve Araç Tespiti** | `core/ai_ecosystem.py`, `core/bootstrap.py` | Bilgisayardaki `~/.agents/skills`, `~/.codex/skills`, `~/.gemini/config/skills` vb. klasörler ile `Git / Python / Node.js` varlığı yalnızca yerel diskte taranır ve Windows Junction / Unix Symlink ile bağlanır. | **Yoktur (%0)** |

---

## 4. Kullanıcının Bilgisayarından Doğrudan Bağlanılan Bağımsız Veri Sorumluları (KVKK m.8, m.9 ve m.10/1-c)

TuranX Code çalıştırıldığında, kullanıcının bilgisayarından geliştirici sunucusuna uğramaksızın **doğrudan** aşağıdaki kurum ve kuruluşların sunucularına HTTPS bağlantısı kurulur. Bu kurum ve kuruluşların her biri kendi sistemlerine ulaşan veriler bakımından **KVKK m.3/1-ı uyarınca ayrı ve bağımsız veri sorumlusudur**:

### 4.1. T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB) — SSYZ / EVREN Platformu *(Yurt İçi)*
- **Bağlanılan Sunucular:** `https://evren.ssyz.org.tr` (ve `kimlik.ssb.gov.tr`) ile `https://evren-llmapi.ssyz.org.tr/v1` (`core/evren_api.py` ve `core/claude_setup.py`). Ayrıca EVREN’in kendi sitesinin de kullandığı herkese açık `https://api.ssyz.org.tr/api/v1/public/llm-stats` ve `…/earning-rules` uçlarından platform durumu, model yoğunluğu/hızı ve CR kazanma kuralları okunur (`core/platform_stats.py`). Bu isteklere API anahtarı ya da kişisel veri eklenmez; yalnız bağlantı IP adresi karşı sunucuya görünür. Uygulamada bu bilgilerin yanında EVREN’in resmî sitesine giden kaynak bağlantısı ve TuranX Code’un EVREN ile resmî bağı olmadığı notu gösterilir.
- **İletilen Veriler:** Kullanıcının kendi ürettiği EVREN API anahtarı (`X-API-Key` / `Authorization`), kullanım şartları sürüm kabulü (`POST /v1/terms/accept`), model ve kota sorguları (`/v1/models`, `/v1/quota`), Claude Code oturumunda asistana gönderilen tüm sohbet/kod istemleri (`/v1/messages`, `/v1/chat/completions`), çalışma klasöründe asistanın okumasına izin verilen dosya içerikleri ve bağlantı IP adresi.
- **EVREN Tarafındaki Veri İşleme ve KVKK Mekanizması:** EVREN'in resmi *EVREN LLM Gateway — Kullanım Şartları ve Kabul Edilebilir Kullanım Politikası* (`GET /v1/terms/text`, Madde 2–4) uyarınca; istem ve yanıt verileri Türkiye içerisindeki egemen sunucularda 6698 sayılı KVKK kapsamında işlenmekte, içerik güvenliği (`content_guard`, `content_policy`), kredi muhasebesi (`CR`), organizasyon rızası (`llm_corpus_consent`) ve kullanıcı unutulma/silme hakkı (`llm_privacy_tombstone`) mekanizmaları bizzat EVREN / SSB altyapısı tarafından yürütülmektedir. TuranX Code, kullanım şartlarını kullanıcı adına gizlice onaylamaz; metni canlı çekip kullanıcıya okutarak açık onayla iletir.
- **İlgili Resmi Metinler:**
  - EVREN Portalı ve Kullanım Şartları: `https://evren.ssyz.org.tr/` (`https://evren.ssyz.org.tr/terms`)
  - T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB) KVKK ve Kurumsal Sayfası: `https://www.ssb.gov.tr`
  - SSYZ ve SAYZEK KVKK Aydınlatma Metinleri: `https://ssyz.org.tr` ve `https://www.sayzek.org.tr`

### 4.2. e-Devlet Kapısı *(Yurt İçi)*

T.C. Cumhurbaşkanlığı Siber Güvenlik Başkanlığı e-Devlet Kapısı’nın kurulması ve yönetilmesinden sorumludur. Sistemin geliştirilmesi ve işletilmesi Türksat Uydu Haberleşme Kablo TV ve İşletme A.Ş. tarafından yürütülür. [e-Devlet Yasal Bildirimi](https://www.turkiye.gov.tr/bilgilendirme?konu=yasalBildirim)
- **Bağlanılan Sunucular:** Kullanıcının kendi tarayıcısında EVREN portalına giriş yaparken yönlendirildiği `https://giris.turkiye.gov.tr` / `https://www.turkiye.gov.tr` kimlik doğrulama altyapısı (1 TCKN = 1 Hesap doğrulaması).
- **İlgili Resmi Metinler:** e-Devlet Kapısı Gizlilik ve KVKK Aydınlatma Metni (`https://www.turkiye.gov.tr/bilgilendirme?konu=gizlilik`).

### 4.3. Anthropic, PBC — Claude Code CLI Dağıtım Altyapısı *(Yurt Dışı — ABD / KVKK m.9)*
- **Bağlanılan Sunucular:** `https://downloads.claude.ai/claude-code-releases/...` ve yedek kurulum durumunda `https://claude.ai/install.ps1` veya `install.sh` (`core/claude_setup.py`).
- **İletilen Veriler ve KVKK m.9 (7499 s. Kanun Değişikliği) Bilgilendirmesi:** Kurulum adımında resmi `claude.exe` / `claude` ikili dosyasının ve SHA-256 doğrulama manifestosunun indirilmesi sırasında standart teknik HTTPS bağlantı verileri (IP adresi, işletim sistemi ve işlemci mimarisi) ABD merkezli Anthropic, PBC sunucularına iletilir. Oturum başladıktan sonra yapay zekâ model çağrıları `ANTHROPIC_BASE_URL` ile Türkiye'deki EVREN geçidine yönlendirilir (`CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1` uygulanır). Bununla birlikte Claude Code CLI yazılımı varsayılan olarak arka planda kendi sürüm güncelleme ve çalışma sağlığı kontrolleri için Anthropic sunucularına bağlanabilir *(bu arka plan trafiğini tamamen kapatmak isteyen kullanıcılar ayar ortamına `"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"` ekleyebilir)*.
- **İlgili Resmi Metinler:** Anthropic Gizlilik Politikası (`https://www.anthropic.com/legal/privacy`) ve Kullanım Şartları (`https://www.anthropic.com/legal/consumer-terms`).

### 4.4. GitHub, Inc. *(Yurt Dışı — ABD / KVKK m.9)*
- **Bağlantı ve veriler:** TuranX Code, sürüm denetimi ve paket indirme için GitHub API’sine ve GitHub’ın paket sunucularına doğrudan bağlanır. GitHub bu bağlantılarda IP adresi ve HTTP istek bilgilerini alır. Depo ziyaretleri, herkese açık hata bildirimleri ve katkılar GitHub üzerinden yürütülür. Kullanıcının başlattığı bazı Git kurulumları da GitHub yayınlarını sorgulayabilir.
- **İlgili Resmi Metin:** GitHub Genel Gizlilik Beyanı (`https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement`).

### 4.5. Microsoft Corporation (`winget`) ve Python Software Foundation (`python.org`) *(Yurt Dışı / KVKK m.9 — İsteğe Bağlı)*
- **Bağlanılan Sunucular:** Varsayılan kurulumda **çalışmaz**. Yalnızca kullanıcı **Uzman ve araçlar** çekmecesinden eksik geliştirici paketlerini (`Git`, `Python 3.12`, `Node.js LTS`) kurmayı bizzat tetiklerse Windows Paket Yöneticisi (`winget`) veya `https://www.python.org/ftp/python/...` resmi paket depolarına teknik indirme bağlantısı kurulur.
- **İlgili Resmi Metinler:** Microsoft Gizlilik Bildirimi (`https://privacy.microsoft.com/tr-tr/privacystatement`) ve Python Software Foundation Gizlilik Politikası (`https://www.python.org/privacy/`).

### 4.6. Ağ testi hizmetleri: IPinfo, Inc., Google LLC ve Cloudflare, Inc. *(Yurt Dışı — ABD / KVKK m.9 — İsteğe Bağlı)*
- **Ne zaman bağlanılır:** Varsayılan kullanımda **hiç bağlanılmaz**. Yalnız kullanıcı Sorun giderme’de **Ağı test et** düğmesine bastığında, o test için bir kez bağlanılır.
- **Bağlanılan adresler ve amaç:** `https://ipinfo.io/json` (IPinfo, Inc.) internet sağlayıcısını ve ülkeyi göstermek için; `http://connectivitycheck.gstatic.com/generate_204` (Google LLC) ağın oturum açma sayfası isteyip istemediğini anlamak için; `1.1.1.1` ve `2606:4700:4700::1111` (Cloudflare, Inc.) IPv4/IPv6 desteğini ve DNS yanıtını sınamak için; `http://example.com` (IANA) ağın engel sayfası döndürüp döndürmediğini görmek için. DNS yönlendirmesi denetiminde yönlendirilemeyen belge adreslerine (`192.0.2.53`, RFC 5737) yanıt beklenmeyen birer sorgu gönderilir. Bağlantı türü (Wi-Fi, kablolu, VPN) ile Wi-Fi ağının adı, güvenlik türü (WPA2/WPA3), Wi-Fi kuşağı, bandı ve sinyal gücü yalnız bilgisayarın kendi ağ araçlarından (`nmcli`/`iw`, `netsh`, `system_profiler`) okunur, ekranda gösterilir ve hiçbir yere gönderilmez. Aynı testte EVREN, `downloads.claude.ai` ve `api.github.com` adreslerine de yalnız erişim denetimi için bağlanılır.
- **Aktarılan veriler:** Bu hizmetler, her internet bağlantısında olduğu gibi IP adresini ve standart HTTP/TCP bağlantı bilgilerini görür. API anahtarı, e-Devlet bilgisi veya sohbet içeriği gönderilmez. TuranX Code test sonucunu saklamaz ve geliştiriciye iletmez.
- **İlgili Resmi Metinler:** IPinfo Gizlilik Politikası (`https://ipinfo.io/privacy-policy`), Google Gizlilik Politikası (`https://policies.google.com/privacy`), Cloudflare 1.1.1.1 Gizlilik Politikası (`https://developers.cloudflare.com/1.1.1.1/privacy/public-dns-resolver/`).


### 4.7. OpenAI, L.L.C. (Codex CLI) ve OpenCode projesi *(İsteğe Bağlı — Kullanıcının Kendi Kurduğu Araçlar)*
- **Ne zaman devreye girer:** Varsayılan asistan Claude Code’dur. TuranX Code, Codex CLI’ı ve OpenCode’u **kurmaz ve indirmez**. Kullanıcı bu araçları kendisi kurmuşsa ve başlatma ekranında **Kod asistanı** olarak seçerse, TuranX Code yalnız aracı EVREN’e bağlı olarak yeni bir terminal penceresinde açar.
- **Model istekleri:** Asistana yazılan istemler ve asistanın okuduğu dosya içerikleri Codex CLI’da `https://evren-llmapi.ssyz.org.tr/v1/responses`, OpenCode’da `https://evren-llmapi.ssyz.org.tr/v1/chat/completions` adresine, yani Türkiye’deki EVREN geçidine gider. Bu istekler için 4.1. bölüm geçerlidir.
- **Anahtarın tutulması:** API anahtarı bu araçların ayar dosyalarına yazılmaz. Oturum açılırken işletim sistemi kasasından okunur ve yalnız açılan terminal penceresinin ortam değişkenine (`EVREN_API_KEY`) konur; pencere kapanınca silinir. Kullanıcının kendi `~/.codex` ve OpenCode ayar dosyaları değiştirilmez. OpenCode için TuranX Code ayar klasöründe anahtar içermeyen `opencode-evren.json` dosyası oluşturulur.
- **Araçların kendi bağlantıları:** Bu araçlar, model istekleri dışında kendi sürüm denetimi, eklenti/paket indirme ya da kullanım ölçümü için geliştiricilerinin sunucularına bağlanabilir. Bu bağlantılar TuranX Code’un denetiminde değildir; ilgili aracın kendi gizlilik metinleri geçerlidir. OpenCode oturumlarında paylaşım (`share`) ve otomatik güncelleme ayarları kapalı açılır.
- **İlgili Resmi Metinler:** OpenAI Gizlilik Politikası (`https://openai.com/policies/privacy-policy`), OpenCode belgeleri (`https://opencode.ai/docs/`).
---

## 5. Geliştiriciyle İletişim Halinde İşlenebilecek Sınırlı Veriler ve Hukuki Sebepler (KVKK m.4, m.5 ve m.10/1-b, ç)

**Toplama yöntemi ve veriler:** Adınız veya kullanıcı adınız, e-posta adresiniz ve mesaj içeriğiniz, geliştiriciye gönderdiğiniz e-posta veya GitHub üzerinden yaptığınız bildirim, katkı ve yorumlar yoluyla elektronik ortamda elde edilir.

**Amaç ve hukuki sebep:** Teknik geri bildirimi değerlendirmek, hataları gidermek ve size cevap vermek için gerekli veriler, temel hak ve özgürlüklerinize zarar verilmemesi şartıyla geliştiricinin meşru menfaati kapsamında işlenir (KVKK m.5/2-f). Kanuni başvuru ve bildirimlere cevap vermek için gerekli veriler hukuki yükümlülük kapsamında işlenir (KVKK m.5/2-ç). Somut bir marka, telif veya içerik iddiasının incelenmesi ve bir hakkın tesisi, kullanılması veya korunması için zorunlu olan bildirim ve dayanak bilgileri bu amaçla işlenir (KVKK m.5/2-e).

**Alıcılar ve aktarım amacı:** İletişim ve yanıtlar, seçtiğiniz kanala göre e-posta hizmet sağlayıcısı (geliştiricinin posta kutusu için Proton Mail) veya GitHub üzerinden iletilir. Herkese açık GitHub bildirim ve yorumları diğer kullanıcılar da görebilir. Kanunen gerekli olduğunda ilgili veriler, yasal yükümlülüğü yerine getirmek için yetkili makamlara iletilebilir.

**Saklama.** Teknik destek yazışmaları, bildirimi incelemek ve yanıtlamak için gerekli süreyle tutulur. Kanunen saklanması gereken kayıtlar ilgili yükümlülüğün öngördüğü süreyle tutulur. Somut bir uyuşmazlıkta bir hakkın kullanılması veya korunması için zorunlu yazışma ve belgeler, yalnızca o uyuşmazlık için gerekli olduğu sürece ve erişimi bu amaçla sınırlandırılarak muhafaza edilir. İlgili veriyi işlemeyi gerektiren şartların tamamı sona erdiğinde geliştiricinin sorumluluğundaki kayıtlar KVKK m.7 ve ilgili yönetmelik uyarınca silinir, yok edilir veya anonim hâle getirilir.

---

## 6. İlgili Kişinin Hakları (KVKK m.11) ve Başvuru Kanalları (KVKK m.13 – m.14)

**6698 sayılı KVKK m.11** uyarınca herkes ilgili veri sorumlusuna başvurarak kendisiyle ilgili:
- **a)** Kişisel veri işlenip işlenmediğini öğrenme,
- **b)** Kişisel verileri işlenmişse buna ilişkin bilgi talep etme,
- **c)** Kişisel verilerin işlenme amacını ve bunların amacına uygun kullanılıp kullanılmadığını öğrenme,
- **ç)** Yurt içinde veya yurt dışında kişisel verilerin aktarıldığı üçüncü kişileri bilme,
- **d)** Kişisel verilerin eksik veya yanlış işlenmiş olması hâlinde bunların düzeltilmesini isteme,
- **e)** KVKK m.7'de öngörülen şartlar çerçevesinde kişisel verilerin silinmesini veya yok edilmesini isteme,
- **f)** (d) ve (e) bentleri uyarınca yapılan işlemlerin, kişisel verilerin aktarıldığı üçüncü kişilere bildirilmesini isteme,
- **g)** İşlenen verilerin münhasıran otomatik sistemler vasıtasıyla analiz edilmesi suretiyle kişinin kendisi aleyhine bir sonucun ortaya çıkmasına itiraz etme,
- **ğ)** Kişisel verilerin kanuna aykırı olarak işlenmesi sebebiyle zarara uğraması hâlinde zararın giderilmesini talep etme

haklarına sahiptir.

### Doğru Muhataba Başvuru Rehberi
1. **EVREN hesabınız, e-Devlet kimlik doğrulamanız, krediniz (CR) veya yapay zekâya gönderdiğiniz mesaj kayıtlarıyla (`llm_privacy_tombstone` silme talepleri dâhil) ilgili başvurular için:** Bu veriler TuranX Code geliştiricisinde bulunmadığından başvurunuzu doğrudan ilgili bağımsız veri sorumlusuna (**T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı / SSYZ EVREN Yönetimi — `ssyz@ssb.gov.tr` / `https://evren.ssyz.org.tr`**) iletmeniz gerekmektedir.
2. **Anthropic (Claude Code CLI) veya GitHub hesap/indirme kayıtlarıyla ilgili başvurular için:** İlgili platformların yukarıda bağlantı verilen resmi gizlilik kanallarına başvurmanız gerekmektedir.
3. **Geliştiriciyle e-posta veya GitHub yazışmalarına ilişkin başvurular:** Başvuru kanalı hakkında `tarihcituranx@proton.me` adresinden bilgi alabilirsiniz. Resmî başvurular için [Tebliğ’in 5. maddesindeki yöntemler](https://www.kvkk.gov.tr/Icerik/6938/Kurumumuza-Yapilan-Sikayetlerin-Usul-Sartlarina-Iliskin-Kamuoyu-Duyurusu) geçerlidir. E-posta yönteminde daha önce veri sorumlusuna bildirdiğiniz ve kayıtlı olan adresinizi kullanın. Usulüne uygun başvurular KVKK m.13 uyarınca en geç 30 gün içinde yanıtlanır. Kanunda belirtilen ücret istisnası ve m.14 kapsamındaki şikâyet hakkı saklıdır.

### Silme veya yok etme talebi nasıl değerlendirilir?

Başvuru, talebe konu veriler ve her veri için geçerli işleme şartları bakımından incelenir. Şartların tamamı sona ermişse mevzuata uygun imha işlemi yapılır. Geçerli bir işleme şartı devam ediyorsa ilgili veriler açısından gerekçesi açıklanır. Geliştiricinin aktardığı ve imha koşulları oluşan kişisel veriler için, aktarım yapılan üçüncü kişiye bildirim yapılır ve mevzuatın gerektirdiği işlemlerin yerine getirilmesi sağlanır. Sonuç, talebin niteliğine göre en kısa sürede ve en geç 30 gün içinde bildirilir. [Kişisel verilerin silinmesi, yok edilmesi veya anonim hâle getirilmesi hakkında yönetmelik](https://www.kvkk.gov.tr/Icerik/5441/KISISEL-VERILERIN-SILINMESI-YOK-EDILMESI-VEYA-ANONIM-HALE-GETIRILMESI-HAKKINDA-YONETMELIK)

---

## 7. KVKK Aydınlatma Metni Sürüm ve Güncelleme Geçmişi

| KVKK Sürümü | Yayın / Güncelleme Tarihi | Değişiklik Özeti |
| :--- | :--- | :--- |
| `v2.6.0` | `15.12.2026` | İsteğe bağlı kod asistanları OpenAI Codex CLI ve OpenCode ile açılan oturumların veri akışı (EVREN’e giden istekler, anahtarın yalnız oturum ortamında tutulması, araçların kendi bağlantıları) açıklandı. |
| `v2.5.0` | `15.12.2026` | EVREN’in herkese açık durum ve CR kazanma kuralları uçlarına (`api.ssyz.org.tr`, anahtarsız) yapılan okuma istekleri açıklandı. |
| `v2.4.0` | `15.12.2026` | İsteğe bağlı yerel hata kaydı ve kullanıcının kendi göndereceği GitHub hata bildirimi, cihaz içinde hesaplanan kullanım özeti açıklandı. |
| `v2.3.0` | `15.12.2026` | İsteğe bağlı ağ testi (IPinfo, Google, Cloudflare bağlantıları), yerel tercih ve model kataloğu önbelleği, API anahtarının yalnız bellekte kısa süreli tutulması açıklandı. |
| `v2.2.2` | `15.12.2026` | Saklama ve imha koşulları, içerik bildirimlerine ilişkin hukuki sebep ve GitHub güncelleme bağlantısı açıklandı. |
| `v2.2.1` | `10.12.2026` | Geliştiriciyle iletişime ilişkin aydınlatmanın kapsamı, veri akışı ve başvuru yolları açıklığa kavuşturuldu. |
| `v2.2.0` | `08.12.2026` | Tam kısaltmalar sözlüğü (`SSB`, `SSYZ = Savunma Sanayii Yapay Zekâ Platformu`, `SAYZEK`), KVKK sürüm/yürürlük bilgi tablosu ve kullanıcı sorumluluğu / geliştirici sorumsuzluk kaydı (`TCK m.20/1`, `TBK m.294`) eklendi. |
| `v2.1.0` | `08.12.2026` | EVREN Platformunun bağlı olduğu T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB), SSYZ ve SAYZEK kurumsal kimlikleri, resmi EVREN LLM Gateway Kullanım Şartları (`v1`) veri işleme mekanizmaları ve tüm üçüncü taraf kurum unvanları açıkça eklendi. |
| `v2.0.0` | `08.12.2026` | Evren Code v2 yerel WebView2 mimarisi ve DPAPI anahtar kasası doğrultusunda ilk yayım. |
