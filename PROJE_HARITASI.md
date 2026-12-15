# Proje haritası

TuranX Code'da hangi işin hangi dosyada yapıldığını gösterir. Yeni bir özellik eklerken önce buraya bakın; her dosyanın tek bir işi var.

## Genel akış

```
main.py
  └─ core/ui_server.py  (EvrenUiServer: durum, modeller, ekosistem)
       ├─ core/web/http.py      yerel HTTP sunucusu ve güvenlik kapısı
       ├─ core/web/routes.py    POST uçlarının kayıt defteri
       └─ core/web/desktop.py   pencereyi açar (pywebview → Edge/Chrome uygulama penceresi → tarayıcı)

Tarayıcı penceresi
  └─ ui/index.html
       ├─ ui/css/*.css   görünüm
       └─ ui/js/main.js  arayüz mantığı (ES modülleri)
```

Bir düğmeye basıldığında olanlar:

1. `ui/js/<bölüm>.js` içindeki işleyici `core.js`'teki `api()` ile `/api/...` adresine istek atar. İstek oturum belirtecini (`X-Evren-Token`) taşır.
2. `core/web/http.py` isteği denetler: yalnız `127.0.0.1`/`localhost` adı, kendi kökeni, en çok 64 KB JSON.
3. GET istekleri `EvrenUiServer.handle_get`, POST istekleri `routes.dispatch` ile `core/web/api/*.py` içindeki işleyiciye gider.
4. Girdiler `core/web/validate.py` ile denetlenir, iş `core/` altındaki modüllerde yapılır, yanıt JSON döner.

## Sunucu (Python)

| Dosya | İşi |
|---|---|
| `main.py` | Komut satırı girişi: arayüz, `--panel-status`, `--install-panel`, `--api`, tepsi |
| `core/platform_info.py` | İşletim sistemi, mimari, klasör yolları |
| `core/ui_server.py` | Uygulama durumu, model listesi, beceri ekosistemi |
| `core/web/http.py` | HTTP işleyici, güvenlik başlıkları (CSP vb.), statik dosyalar |
| `core/web/routes.py` | `@router.post("/api/...")` kayıtları |
| `core/web/api/key.py` | Anahtar doğrulama, kullanım şartları, anahtarı gösterme, pano |
| `core/web/api/session.py` | Oturum başlatma, klasör seçme, tercihler, kota |
| `core/web/api/setup.py` | Claude Code kurulumu, beceri eşitleme, sorun giderme, araç kurulumu |
| `core/web/api/system.py` | Güncelleme, dış bağlantılar, sohbet yedeği |
| `core/web/api/diagnostics.py` | İsteğe bağlı hata kaydı: aç/kapat, liste, temizle, GitHub bildirimi |
| `core/web/api/usage.py` | Kullanım özeti (yalnız EVREN modelleri) |
| `core/web/jobs.py` | Uzun işler (kurulum) için iş kaydı ve günlük |
| `core/web/prefs.py` | `ui_prefs.json` tercih deposu |
| `core/web/models.py` | Model bilgisini arayüze uygun biçime çevirir |
| `core/web/validate.py` | Gelen veriyi denetleyen küçük yardımcılar |
| `core/web/dialogs.py` | Pano okuma, klasör seçme penceresi |
| `core/web/desktop.py` | Masaüstü penceresini açar |
| `core/evren_api.py` | EVREN API istemcisi (yönlendirme izlemez, anahtar sızmaz) |
| `core/keystore.py` | Anahtarı işletim sistemi kasasında saklar; okunan anahtar 5 dk bellekte tutulur |
| `core/claude_setup.py` | Claude Code kurulumu, ayar dosyası, terminalde oturum açma (`open_session`), sorun giderme denetimi |
| `core/agents.py` | Öteki kod asistanları: Codex CLI (`-c` ile EVREN sağlayıcısı, Responses API) ve OpenCode (oturuma özel `OPENCODE_CONFIG`, `--standalone`); izin eşlemesi |
| `core/bootstrap.py` | Git, Python, Node.js gibi araçların tespiti ve kurulumu |
| `core/ai_ecosystem.py` | Bilgisayardaki yapay zekâ araçları ve becerileri |
| `core/terminal.py` | Linux'ta terminal penceresi açma |
| `core/network_check.py` | Sorun giderme ağ testi: internet, ağ girişi, sağlayıcı, IPv4/IPv6, vekil sunucu, hizmet erişimi |
| `core/net_tools.py` | Ağ ölçüm araçları (oyun ağ testinden uyarlandı): TCP kararlılık, DNS, VPN/Wi-Fi, güvenlik cihazı imzaları |
| `core/error_log.py` | İsteğe bağlı yerel hata kaydı; kişisel bilgileri temizler, kendiliğinden göndermez |
| `core/panel_status.py` | Panel göstergesi için kota ve yerel kullanım özeti |
| `core/system_tray.py` | Cinnamon paneli kurulumu, Windows/macOS sistem tepsisi |
| `core/platform_stats.py` | EVREN’in herkese açık durumu (sağlık, bekleme, model yoğunluğu/hızı) ve CR kazanma kuralları; `api.ssyz.org.tr`, anahtarsız, önbellekli |
| `core/launchers.py` | Linux/macOS başlatıcılarını `evren-code` adından `turanx-code` adına taşır (menü ve masaüstü kısayolları dâhil) |
| `core/updates.py` | Otomatik güncelleme (3 saatte bir, boyut ve SHA-256 denetimli); Windows exe adı `TuranXCode.exe`, eski `EvrenCode` adı yalnız geçiş için |
| `core/history_backup.py` | Şifreli sohbet yedeği |

## Arayüz

### `ui/js/`

| Dosya | İşi |
|---|---|
| `main.js` | Giriş noktası; durumu yükler, bölümleri bağlar |
| `core.js` | Ortak durum (`state`), `api()`, `withBusy`, `pollJob`, geri bildirim |
| `format.js` | Sayı, kredi ve parametre biçimleri |
| `steps.js` | Adım geçişleri, sol yörünge çizgisi, karşılama ekranı |
| `install.js` | Adım 2: kurulum ilerlemesi |
| `key.js` | Adım 4: anahtar, kullanım şartları, kayıtlı anahtarı gösterme |
| `models.js` | Model kataloğu: arama, süzgeç, sıralama, seçim |
| `model-fit.js` | "Ne için uygun?" önerileri, iş seçici ve işe özel uyarılar (EVREN verisinden hesaplanır) |
| `quota.js` | Hesap kotası kartı ve geri sayımlar |
| `launch.js` | Adım 5: izin modu, çalışma klasörü, başlatma |
| `expert.js` | Araçlar ve beceriler çekmecesi, sorun giderme |
| `dialogs.js` | Sohbet yedeği, Hakkında, Gizlilik |
| `drawers.js` | Çekmeceleri açma/kapama, odak yönetimi |
| `choice-menu.js` | Açılır seçim menüleri |

### `ui/css/`

| Dosya | İşi |
|---|---|
| `tokens.css` | Yazı tipi (Onest), renkler, yazı ve boşluk ölçeği, temel öğeler |
| `rail.css` | Sol menü ve adım yörüngesi |
| `stage.css` | Sağ alan, kota kartı, alt çubuk |
| `status.css` | İlerleme çubukları, sistem tablosu |
| `guide.css` | Adım adım yönergeler, uyarı kutuları |
| `forms.css` | Giriş alanları, izin seçenekleri, model kartları |
| `buttons.css` | Düğmeler, küçük pencereler |
| `drawers.css` | Sağdan açılan çekmeceler |
| `responsive.css` | Ekran boyutuna göre son ayarlar (en son yüklenir) |

Güvenlik kuralı (CSP) satır içi `style=""` ve `<script>` kabul etmez. Görünüm değişiklikleri CSS sınıflarıyla yapılır.

### Diğer

- `ui/fonts/onest.woff2`: Türkçe karakterleri içeren yazı tipi alt kümesi (OFL lisansı `OFL-Onest.txt`).
- `ui/cinnamon-status/`: Linux Mint Cinnamon panel göstergesi. Veriyi `turanx-code --panel-status` komutundan ve `~/.config/evren-code/panel-status.json` dosyasından alır.
- `payload/`: Kurulumda Claude Code'a eklenen EVREN becerisi.

## Testler

`tests/` altında: `.venv/bin/python -m pytest -q`

- `test_web_security.py`: host/köken denetimi, CSP, yol aşımı, girdi doğrulama, yönlendirmede anahtar sızması
- `test_keystore_cache.py`: anahtar belleği
- `test_network_check.py`: ağ testi sonuçlarının sınıflanması, IP gizleme
- `test_ui_server.py`, `test_claude_setup.py`, `test_agents.py`, `test_core_foundation.py`, `test_ecosystem_bootstrap.py`, `test_local_data.py`

## Sürüm yayımı

`VERSION` dosyası değişip `main` dalına gönderildiğinde `.github/workflows/release.yml` yeni sürümü derleyip yayımlar.

## Yayın

- `scripts/release_notes.py`: Bir önceki yayından bu yana yapılan commit’lerden Türkçe sürüm notu üretir; `release.yml` yayın sayfasına bunu yazar.
