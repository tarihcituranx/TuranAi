<div align="center">

<img src="assets/evren-128.png" alt="" width="96" height="96">

# TuranX Code

**EVREN hesabınızla yapay zekâ kod asistanı kullanmanın en kolay yolu.**
Kurulumu yapar, modeli seçtirir, kotanızı gösterir. Komut ezberlemeniz gerekmez.

[![Son sürüm](https://img.shields.io/github/v/release/tarihcituranx/TuranAi?label=son%20s%C3%BCr%C3%BCm&color=3EE0F5)](https://github.com/tarihcituranx/TuranAi/releases/latest)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-A68BFF)](LICENSE)
![Windows · Linux · macOS](https://img.shields.io/badge/Windows%20%C2%B7%20Linux%20%C2%B7%20macOS-desteklenir-4ADE9F)

</div>

> [!IMPORTANT]
> **Bağımsız bir projedir.** TuranX Code, [Turan Kaya](https://github.com/tarihcituranx) tarafından gönüllü olarak geliştirilir. SSB, SSYZ, SAYZEK, EVREN yönetimi, e-Devlet ve Anthropic ile resmî ya da kurumsal bir bağı yoktur; bu kuruluşlar adına sunulmaz. EVREN’in resmî sitesi: [evren.ssyz.org.tr](https://evren.ssyz.org.tr/)

---

## ⬇️ İndir

| Bilgisayarınız | Ne indireceksiniz? | Bağlantı |
| :-- | :-- | :-- |
| 🪟 **Windows 10 / 11** (64 bit) | Tek dosyalık uygulama | **[TuranXCode-windows-x64.exe](https://github.com/tarihcituranx/TuranAi/releases/latest/download/TuranXCode-windows-x64.exe)** |
| 🐧 **Linux** (Mint, Ubuntu, Pardus…) | Kaynak paketi (zip) | **[evren-code-source.zip](https://github.com/tarihcituranx/TuranAi/releases/latest/download/evren-code-source.zip)** |
| 🍎 **macOS** | Kaynak paketi (zip) | **[evren-code-source.zip](https://github.com/tarihcituranx/TuranAi/releases/latest/download/evren-code-source.zip)** |

Hangisini seçeceğinizden emin değilseniz: bilgisayarınızda **Başlat** menüsü ve Windows logosu varsa **Windows** dosyasını indirin.

Tüm sürümler ve değişiklik notları: [Sürümler sayfası](https://github.com/tarihcituranx/TuranAi/releases)

## 🚀 Kurulum

### Windows

1. Yukarıdaki **TuranXCode-windows-x64.exe** dosyasını indirin.
2. İndirilenler klasöründe dosyaya çift tıklayın.
3. *“Windows bilgisayarınızı korudu”* uyarısı çıkarsa **Ek bilgi → Yine de çalıştır**’a basın. Uygulama imzasız olduğu için bu uyarı normaldir; kaynak kodun tamamı bu sayfada açıktır.
4. Açılan pencerede adımları izleyin. Claude Code bilgisayarınızda yoksa uygulama onu sizin için kurar.

Uygulama kendini kalıcı bir klasöre yerleştirir; sonraki açılışlarda **Masaüstündeki** ya da **Başlat menüsündeki** **TuranX Code** kısayolunu kullanın.

### Linux

1. **evren-code-source.zip** dosyasını indirin ve **Buraya çıkar** diyerek açın. `evren-code` adında bir klasör oluşur.
2. Klasörün içinde sağ tıklayıp **Terminalde aç**’ı seçin ve şu satırları sırayla yapıştırın:

   ```sh
   sudo apt install python3-venv python3-gi gir1.2-webkit2-4.1
   python3 -m venv --system-site-packages .venv
   .venv/bin/python -m pip install -r requirements.txt
   .venv/bin/python main.py
   ```

3. Uygulama açılır. Bundan sonra **Uygulamalar menüsünde** **TuranX Code** görünür; terminalde `turanx-code` yazarak da açabilirsiniz.

> [!TIP]
> Linux Mint’te saatin yanına kota göstergesi eklemek için terminale `turanx-code --install-panel` yazın.

### macOS

Linux’taki 1. ve 2. adımları uygulayın; yalnız ilk satır (`sudo apt …`) yerine Python 3.12’yi [python.org](https://www.python.org/downloads/) adresinden kurun. Uygulama, kendi penceresini açamazsa tarayıcıda açılır.

### İlk açılışta neler olur?

1. **Hoş geldiniz:** Bilgisayarınız, internet bağlantınız ve EVREN’in o anki durumu kontrol edilir.
2. **Claude Code kurulumu:** Eksikse tek tıkla kurulur.
3. **EVREN hesabı:** [evren.ssyz.org.tr](https://evren.ssyz.org.tr/) adresinde e-Devlet ile giriş yaparsınız.
4. **Anahtar:** EVREN’in [anahtar sayfasından](https://evren.ssyz.org.tr/api-keys) aldığınız API anahtarını yapıştırırsınız. Anahtar yalnız bu bilgisayarın güvenli kasasında saklanır.
5. **Başlat:** Asistanı (varsayılan Claude Code), modeli ve çalışma klasörünü seçip **Oturumu aç** düğmesine basarsınız. Asistan yeni bir terminal penceresinde açılır.

## ✨ Neler yapabilirsiniz?

| | |
| :-- | :-- |
| 🤖 **Asistan seçimi** | Varsayılan **Claude Code**’dur. Bilgisayarınızda **Codex CLI** ya da **OpenCode** kuruluysa onları da EVREN’e bağlı açabilirsiniz. [Ayrıntılar](#-hangi-asistanla) |
| 🧠 **Model seçimi** | Kod asistanlarıyla çalışan EVREN modelleri listelenir. Ne yapacağınızı seçin (küçük düzeltme, büyük proje, ekran görüntüsü…), uygun model öne çıksın. |
| 🚦 **Canlı yoğunluk** | Her modelin o anki yoğunluğu ve hızı görünür. Seçtiğiniz model yoğunsa daha sakin olanı önerilir. *(Bilgiler EVREN’in herkese açık sayfasından okunur.)* |
| 📊 **Kota ve kredi** | Günlük token hakkınız, kalan krediniz (CR), yoğun saat fiyatı ve **CR’yi nasıl kazanacağınız** tek ekranda. |
| 📈 **Kullanım özeti** | Bugün, bu hafta, bu ay ve bu yıl hangi modelle ne kadar çalıştığınız (Claude Code oturumları). Bilgisayarınızda hesaplanır, hiçbir yere gönderilmez. |
| 🔐 **İzin modları** | **Plan** (yalnız inceler), **Onaylı** (önemli işlemlerde size sorar), **Tam yetki** (sormadan çalışır). [Ayrıntılar](https://code.claude.com/docs/en/permissions) |
| 💾 **Sohbet yedeği** | Claude Code sohbetlerinizi parolalı, şifreli (AES-256) bir ZIP dosyasına kaydedin. |
| 🔄 **Otomatik güncelleme** | Yeni sürümler arka planda birkaç saatte bir denetlenir, doğrulanıp kurulur. İsterseniz menüdeki **Güncellemeler** düğmesiyle hemen denetleyin. |
| 🩺 **Sorun giderme** | İnternet, ağ engelleri ve EVREN bağlantısı tek tıkla test edilir. |

## 15 Aralık 2026 model hız ölçümü

Üç kısa görevde saniyede üretilen yaklaşık token sayısını ölçtük. Hız, göreve ve ölçüm sırasındaki EVREN yoğunluğuna göre değişebilir.

| Model | Token/sn |
| :-- | --: |
| qwen3-vl-30b | 95-140 |
| gemma-4-31b | 20-80 |
| deepseek-v4.1-flash | 5-30 |
| qwen3.8-flash-next | 12-14 |
| glm-5.3 | 5-7 |

glm-5.3 ilk denemede 503 hatası verdi. Daha sonra yanıt verdi.

## 🤖 Hangi asistanla?

TuranX Code, Claude Code’u kendisi kurar ve varsayılan olarak onu açar. Başka bir asistanı tercih ediyorsanız, kendiniz kurduktan sonra başlatma ekranındaki **Kod asistanı** bölümünden seçebilirsiniz. Kendi ayar dosyalarınız değişmez ve anahtarınız bu araçların ayarlarına yazılmaz.

| Asistan | Yapımcı | EVREN’e nasıl bağlanır? | Nasıl kurulur? |
| :-- | :-- | :-- | :-- |
| **Claude Code** *(varsayılan)* | Anthropic | Anthropic mesaj protokolü (`/v1/messages`) | TuranX Code kurar |
| **Codex CLI** | OpenAI | Responses API (`/v1/responses`) | [Resmî kurulum sayfası](https://developers.openai.com/codex/cli) |
| **OpenCode** | açık kaynak | OpenAI uyumlu (`/v1/chat/completions`) | [Resmî kurulum sayfası](https://opencode.ai/docs/) |

**Bu araçları nasıl denedik?** 15 Aralık 2026’da üç aracı da gerçek EVREN anahtarıyla aynı görevle sınadık. Görev şuydu: bir Python dosyası oluştur, çalıştır, sonra düzenleyip yeniden çalıştır. Sonucu her seferinde dosyayı kendimiz çalıştırarak kontrol ettik.

| | deepseek-v4.1-flash | qwen3.8-flash-next | glm-5.3 |
| :-- | :-: | :-: | :-: |
| Codex CLI 0.177 | ✅ | ✅ | ✅ |
| OpenCode 2.5 | ✅ | ✅ | ✅ |

İnceleme modunda OpenCode dosya oluşturmadı, yalnız plan çıkardı; yani izin seçimi gerçekten uygulanıyor. **Aider** aynı testte komut çalıştıramadığı için listeye alınmadı. Süreler EVREN’in o anki yoğunluğuna göre bir ile üç dakika arasında değişti.

## 🔒 Gizlilik, kısaca

- **Anahtarınız bilgisayarınızdan çıkmaz**; yalnız doğrulama için doğrudan EVREN’e gönderilir. Geliştirici anahtarınızı görmez.
- Asistana yazdıklarınız **EVREN’in Türkiye’deki sunucularına** gider; Claude Code’da Anthropic’e, Codex CLI’da OpenAI’ye gitmez.
- Bilgisayarınızda başka bir Anthropic anahtarı ya da Claude aboneliği varsa TuranX Code oturumlarında kullanılmaz; aboneliğinize ve öteki oturumlarınıza dokunulmaz.
- Model yoğunluğu ve CR kuralları, anahtar gönderilmeden EVREN’in herkese açık sayfasından (`api.ssyz.org.tr`) okunur.

Tam metinler: [Gizlilik politikası](PRIVACY.md) · [KVKK aydınlatma metni](KVKK_AYDINLATMA_METNI.md) · [Kullanım koşulları](KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md) · [MIT lisansı](LICENSE)

## ❓ Sık sorulanlar

<details>
<summary><b>Ücretli mi?</b></summary>

TuranX Code ücretsizdir. Model kullanımı EVREN hesabınızdaki günlük token hakkından ve kredinizden (CR) düşer. CR, EVREN sitesindeki etkinliklerle kazanılır; uygulamadaki **CR nasıl kazanılır?** bölümüne bakın.
</details>

<details>
<summary><b>Evren Code ile aynı şey mi?</b></summary>

Evet, projenin eski adı Evren Code idi. Eski kurulumlar yeni ada kendiliğinden geçer: Windows’ta uygulama dosyası `TuranXCode.exe` olur, kısayollar güncellenir; Linux ve macOS’ta yeni komut `turanx-code` olur (eski `evren-code` komutu da çalışmaya devam eder). Ayarlarınız ve anahtarınız korunur. v2.3.3’ten eski bir sürüm kullanıyorsanız güncel paketi bir kez elle kurun.
</details>

<details>
<summary><b>Bir sorun yaşadım, ne yapayım?</b></summary>

Önce uygulamadaki **Sorun giderme** bölümünü deneyin. Çözülmezse [buradan bildirin](https://github.com/tarihcituranx/TuranAi/issues); hata kaydını uygulama içinden tek tıkla ekleyebilirsiniz.
</details>

<details>
<summary><b>Claude Pro/Max aboneliğim var, bozulur mu?</b></summary>

Hayır. TuranX Code yalnız kendi açtığı oturumlarda EVREN anahtarını kullanır. Normal `claude` komutunuz aboneliğinizle çalışmaya devam eder. Yalnız Claude Code’a **Anthropic Console anahtarıyla** giriş yaptıysanız uygulama sizi uyarır, çünkü bu kayıt EVREN anahtarının önüne geçer.
</details>

---

<details>
<summary><b>🛠️ Geliştiriciler için</b></summary>

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q
.venv/bin/python main.py --selftest
```

- Kodun hangi işi nerede yaptığı: [Proje haritası](PROJE_HARITASI.md)
- Git kopyalarında otomatik güncelleme kapalıdır; sürümler `VERSION` değişip `main`’e gönderildiğinde GitHub Actions ile derlenir.
- Teknik ayrıntı: Windows’ta ayar ve kurulum klasörleri eski adla (`%APPDATA%\EvrenCode`, `%LOCALAPPDATA%\Programs\EvrenCode`), Linux’ta `~/.config/evren-code` ve `~/.local/share/evren-code` olarak kalır; böylece eski kurulumların ayarları korunur.
- Kaynaklar: [EVREN API belgesi](https://evren-llmapi.ssyz.org.tr/docs) · [OpenAPI şeması](https://evren-llmapi.ssyz.org.tr/openapi.json) · [Claude Code belgeleri](https://code.claude.com/docs/en/overview)
</details>

<div align="center">

[Sorun bildir](https://github.com/tarihcituranx/TuranAi/issues) · [Sürümler](https://github.com/tarihcituranx/TuranAi/releases) · [Geliştirici](https://github.com/tarihcituranx)

</div>
