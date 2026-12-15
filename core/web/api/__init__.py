"""`/api/...` uç noktaları. Modüller içe aktarıldığında kendilerini `routes.router`'a kaydeder.

- `key`: EVREN anahtarı, kullanım şartları, pano.
- `session`: Claude Code oturumu başlatma, çalışma klasörü, tercihler, kota.
- `setup`: Kurulum, beceriler, sorun giderme, geliştirici araçları.
- `system`: Güncelleme, pencere, bağlantılar, sohbet yedeği.
"""
from . import diagnostics, key, session, setup, system, usage  # noqa: F401
