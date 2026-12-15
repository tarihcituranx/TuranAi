# Evren Code

Evren Code, **Turan Kaya** tarafından geliştirilen bağımsız bir model ve oturum yöneticisidir. Uygulama Claude Code CLI’yi kullanıcının kendi EVREN hesabıyla başlatır. Model seçimi, izin modu, kota ve yerel sohbet yedekleri için bir masaüstü arayüzü sunar.

Evren Code, Claude Code’u MCP üzerinden çalıştırmaz. Resmî Claude Code CLI’sini bir ayar dosyasıyla EVREN API adresine yönlendirir: yanıtları EVREN kataloğundan seçilen model üretir; komutlar, terminal arayüzü ve izin bayrakları Claude Code’e aittir. Anthropic’in resmî modelleri kullanılmaz.

Evren Code gayriresmî bir topluluk projesidir. EVREN, SSYZ, SAYZEK, Savunma Sanayii Başkanlığı ve Anthropic ile kurumsal ilişkisi veya bu kuruluşlardan alınmış bir onayı yoktur. Ürün adları ilgili hak sahiplerine aittir.

## Kurulum

- **Windows x64** için doğrulanmış paketleri [GitHub yayımlarından](https://github.com/tarihcituranx/TuranAi/releases) edinin. Uygulama, gerekirse Claude Code CLI kurulumuna yönlendirir.
- **Linux ve macOS** için yayımdaki kaynak paketini açıp Python 3.12 ile aşağıdaki komutları çalıştırın. Linux’ta yerel GTK penceresi için PyGObject ve WebKitGTK gerekir. Bu bileşenler bulunamadığında uygulama yerel arayüzü tarayıcıda açar.
- Desteklenen ortamlarda Claude Code’u ayrıca [resmî Anthropic talimatlarıyla](https://code.claude.com/docs/en/overview) kurabilirsiniz.

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

## Model, kota ve oturumlar

- Model seçicisinde araç çağrısını destekleyen sohbet modelleri bulunur. Özellikler EVREN model kataloğundan okunur. Parametre sayısı kayıtta yoksa model adında açıkça belirtilen değer ayrıca işaretlenir.
- Kota paneli hesap ve model limitlerini gösterir. Pencere dolduğunda sayaç görünür. Uygulama açılışta ve açıkken saatte bir kota sorgular.
- **Plan** modu dosyaları incelemek ve çalışma planı hazırlamak içindir. **Onaylı** modda Claude Code izin isteyen işlemleri kullanıcıya sorabilir. **Tam yetki** Claude Code izin sorularını atlar. Komutlar işletim sistemi hesabının erişimiyle çalışır. [Claude Code izin belgeleri](https://code.claude.com/docs/en/permissions)
- Sistem tepsisinde son seçili model, günlük kota ve son sorgulama zamanı görünür. Yerel kullanım istatistikleri Claude Code sohbet kayıtlarından hesaplanır. EVREN’in faturalama veya hesap geçmişiyle bire bir eşleşmeyebilir. Windows ve macOS tepsi konumunu işletim sistemi yönetir.
- Cinnamon panel göstergesini etkinleştirmek için `evren-code --install-panel` çalıştırılabilir. Bunun için Evren Code’un `~/.local/bin/evren-code` yolunda bir başlatıcısı olmalıdır.
- **Sohbet yedeği**, Claude Code’un etkin yapılandırma dizinindeki JSONL kayıtlarını AES-256 şifreli ZIP’e alır. Arşivdeki `sohbetler.tar.gz` dosyası sohbetleri ve dizin yapısını içerir. Yedek dosyası seçilen yerel klasöre yazılır.

## Sürümler ve güvenlik

Evren Code açılışta ve açık kaldığı sürece GitHub sürümlerini arka planda denetler. Evren Code veya panel göstergesi çalışırken yeni sürüm bulunduğunda ve kurulum tamamlandığında masaüstü bildirimi gösterilir. Uygulama yeni paketin boyutunu ve SHA-256 özetini doğrular, paketi kullanıcı hesabına ait bir dizinde kurar. Uygulamayı bir sonraki açışınızda yeni sürüm devreye girer. Açık oturumlar çalışmaya devam eder. İndirme dosyaları kurulum tamamlandığında silinir. Kullanımdan çıkan eski otomatik kurulumlar sonraki denetimde temizlenir. İlerleme ve kurulu sürüm **Hakkında** bölümünde görünür.

Otomatik güncelleme v2.3.3 ve sonraki dağıtım paketlerinde çalışır. Daha eski bir sürüm kullanıyorsanız otomatik güncellemeye geçmek için güncel paketi bir kez kurun. Git geliştirme kopyalarında otomatik güncelleme kapalıdır.

API anahtarı işletim sisteminin güvenli kasasında tutulur. Linux’ta kasa kullanılamazsa uygulama yalnızca kullanıcıya açık bir dosyaya geçebilir. Kayıtlı anahtarı görüntülemek için işletim sistemi parolası doğrulanır. EVREN anahtarını ve sohbet içeriğini GitHub yedeğine, hata raporuna veya yerel ayar dosyalarını içeren bir commit’e eklemeyin. `.gitignore` anahtar, günlük, sohbet, yedek, sanal ortam ve derleme dosyalarını dışarıda tutar.

```sh
python main.py --version
python main.py --selftest
python main.py --api doctor
python -m pytest -q
```

## Tam metinler

- [Kullanım koşulları ve sorumluluk reddi](KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md)
- [KVKK aydınlatma metni](KVKK_AYDINLATMA_METNI.md)
- [Gizlilik politikası](PRIVACY.md)
- [MIT lisansı ve marka istisnası](LICENSE)

## Resmî kaynaklar

- [EVREN portalı](https://evren.ssyz.org.tr/) ve [EVREN API şeması](https://evren-llmapi.ssyz.org.tr/openapi.json)
- [Savunma Sanayii Başkanlığı’nın EVREN tanıtım duyurusu](https://www.ssb.gov.tr/haber/turk-savunma-sanayiinde-bu-hafta-neler-oldu-2026-07-07)
- [Anthropic Claude Code belgeleri](https://code.claude.com/docs/en/overview)
- [Kişisel Verileri Koruma Kurumu](https://www.kvkk.gov.tr/)

## Geliştirici

Turan Kaya, tarih araştırmalarının yanı sıra açık kaynak projeleriyle ilgileniyor. 3x-ui ve EasyEffects’e Türkçe çeviri katkısı yapıyor. Hakkında daha fazla bilgi ve diğer çalışmaları için [GitHub profiline](https://github.com/tarihcituranx) bakabilirsiniz.

[GitHub](https://github.com/tarihcituranx) / [X](https://x.com/turanka1919) / [Instagram](https://www.instagram.com/tarihcituranx) / [Sorun bildir veya öneri yaz](https://github.com/tarihcituranx/TuranAi/issues)
