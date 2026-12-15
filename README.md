# TuranX Code

Kendi EVREN hesabınızla Claude Code oturumları açabileceğiniz bağımsız, açık kaynaklı bir masaüstü uygulaması. Modeli, çalışma klasörünü ve oturum izinlerini seçebilir, kotanızı takip edebilir ve sohbetlerinizi cihazınızda yedekleyebilirsiniz.

[Son sürümü indir](https://github.com/tarihcituranx/TuranAi/releases/latest) · [Sorun bildir veya öneri gönder](https://github.com/tarihcituranx/TuranAi/issues)

> **Bağımsızlık beyanı.** TuranX Code, [Turan Kaya (tarihcituranx)](https://github.com/tarihcituranx) tarafından geliştirilir. T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı (SSB), Savunma Sanayii Yapay Zekâ Platformu (SSYZ), Savunma Sanayii Yapay Zekâ Yetenek Kümelenmesi (SAYZEK), EVREN platformu ve yönetimi, e-Devlet Kapısı ve Claude Code’u geliştiren Anthropic, PBC ile resmî veya kurumsal bağı yoktur. Uygulama bu kuruluşlar adına sunulmaz ve onaylarını taşımaz.

## Kurulum

**Windows x64** için [son sürümün](https://github.com/tarihcituranx/TuranAi/releases/latest) **TuranX Code Windows x64** paketini çalıştırın. Claude Code CLI eksikse uygulama sizi kurulum adımına yönlendirir.

**Linux ve macOS** için aynı sayfadaki **TuranX Code kaynak paketi** arşivini açın. Arşivdeki uygulama dizininde Python 3.12 ile şu komutları çalıştırın.

```sh
python3.12 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Linux’ta PyGObject ve WebKitGTK varsa uygulama yerel pencere açar. Bu bileşenler bulunmadığında yerel arayüz tarayıcıda açılır.

## Neler yapabilirsiniz?

- **Model ve oturum seçin.** EVREN kataloğundan Claude Code’un araç çağrılarını destekleyen bir sohbet modeli seçin. **Plan** inceleme ve planlama içindir. **Onaylı** modda Claude Code izin isteyen işlemleri sorabilir. **Tam yetki** bu izin sorularını atlar. [Claude Code izin belgeleri](https://code.claude.com/docs/en/permissions)
- **Kotayı takip edin.** Uygulama hesap ve model limitlerini gösterir. Cinnamon’da saatin yanındaki gösterge kalan günlük kotayı sayı ve yüzde olarak gösterir. Açılır menüde seçili model, sıfırlanmaya kalan süre ve yerel Claude Code kullanımı görünür. Göstergeyi kurmak için `~/.local/bin/turanx-code` başlatıcısı mevcutken `turanx-code --install-panel` çalıştırın.
- **Sohbetleri yedekleyin.** Claude Code oturum kayıtlarını kendi seçtiğiniz klasöre AES-256 şifreli ZIP olarak aktarın. Yerel kullanım istatistikleri bu kayıtlardan hesaplanır. Faturalama ve hesap geçmişi EVREN üzerinden yönetilir.

## Otomatik güncellemeler

TuranX Code, GitHub sürümlerini arka planda denetler. Yeni bir paket bulunduğunda indirme başlar. Uygulama paketin boyutunu ve SHA-256 özetini doğrulayıp kurulumu tamamlar. İndirme başladığında ve kurulum bittiğinde masaüstü bildirimi gösterilir. Yeni sürüm, TuranX Code’u bir sonraki açışınızda devreye girer. Kurulum artıkları ve kullanımdan çıkan eski otomatik kurulumlar temizlenir.

**Evren Code’dan geçiş.** Projenin yeni adı TuranX Code. v2.3.3 ve sonraki dağıtım paketleri otomatik güncellenebilir. Daha eski sürümlerden geçmek için güncel paketi bir kez kurun. Windows’ta uygulama dosyası artık `TuranXCode.exe` adını taşır. Eski `EvrenCode.exe` kurulumları ilk açılışta yeni ada kendiliğinden geçer ve kısayollar güncellenir. Mevcut ayarların kaybolmaması için ayar ve kurulum klasörleri (`EvrenCode`, `evren-code`) korunur. Linux ve macOS’ta başlatıcının yeni adı `turanx-code`; eski `evren-code` komutu yeni komuta yönlendiren bir köprü olarak kalır, menü ve masaüstü kısayolları “TuranX Code” adına geçer. Git geliştirme kopyalarında otomatik güncelleme kapalıdır.

## Bağlantı ve gizlilik

TuranX Code, bilgisayarınızdaki Claude Code CLI’yi bir ayar dosyasıyla EVREN API’ye yönlendirir. Yanıtları seçtiğiniz EVREN modeli üretir. Terminali, araç çağrılarını ve izinleri Claude Code yönetir. API anahtarı kimlik doğrulaması için doğrudan EVREN’e gönderilir ve cihazınızda saklanır. Linux’ta işletim sistemi kasası kullanılamazsa anahtar, yalnızca hesabınıza açık bir yerel dosyada tutulur.

- [Gizlilik politikası](PRIVACY.md)
- [KVKK aydınlatma metni](KVKK_AYDINLATMA_METNI.md)
- [Proje haritası (geliştiriciler için)](PROJE_HARITASI.md)
- [Kullanım koşulları ve sorumluluk sınırları](KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md)
- [MIT lisansı ve üçüncü taraf marka notu](LICENSE)

## Geliştirme

Kurulum bölümündeki sanal ortamı oluşturduktan sonra şu komutlarla yerel kontrolleri çalıştırabilirsiniz.

```sh
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest -q
.venv/bin/python main.py --selftest
.venv/bin/python main.py --version
```

Teknik kaynaklar için [EVREN API şeması](https://evren-llmapi.ssyz.org.tr/openapi.json) ve [Claude Code belgeleri](https://code.claude.com/docs/en/overview) kullanılabilir.
