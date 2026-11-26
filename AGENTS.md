# DepoGöz: yapay zekâ yardımcıları için

Depo raflarını kamerayla tarayıp koli etiketlerini okuyan envanter robotu (lisans bitirme projesi). Kullanıcılar Türkçe yazar; yanıtlar, belgeler, arayüz metinleri ve commit mesajları Türkçedir.

**İşe başlamadan önce [docs/DEVIR_NOTU.md](docs/DEVIR_NOTU.md) dosyasını okuyun.** Ne yapıldığını, neyin doğrulanıp neyin doğrulanmadığını ve sıradaki işleri orada bulursunuz. Sonra [docs/DURUM_VE_PLAN.md](docs/DURUM_VE_PLAN.md) (otonomluk durumu, riskler, kod tarafında yapılabilecekler), [docs/GUNCEL_DURUM.md](docs/GUNCEL_DURUM.md) ve [docs/YAZILIM.md](docs/YAZILIM.md).

## Yapı

| Klasör | İçerik |
|---|---|
| `backend/` | Python 3.10 uyumlu FastAPI sunucusu: kimlik, envanter, kod okuma, robot denetimi, simülasyon |
| `web/` | React + TypeScript + three.js arayüzü |
| `pi/` | Raspberry Pi kamera ajanı |
| `firmware/` | Arduino Uno sürüş kartı |
| `jetson/`, `araclar/`, `mekanik/` | Jetson betikleri, yardımcı araçlar, direk tasarımları |
| `docs/` | Belgeler ve proje günlüğü (`veri.js`) |

## Komutlar

```bash
cd backend && .venv/bin/python -m pytest -q && .venv/bin/ruff check envanter tests
```

```bash
cd web && npm run typecheck && npm run build
```

```bash
ENVANTER_DATA_DIR=var.nosync/sim backend/.venv/bin/depogoz serve --port 8000 --sim
```

## Kurallar

- Yazılım ve donanım doğrudan `main`'de ilerler (26 Kasım kararı); mekanik (direk) `ozellik/direk-sigma` dalındadır ve ayrı bir sohbette yürür, `main`'e katmadan önce kullanıcıya sorun.
- Commit biçimi `alan: ne yapıldı`.
- Oturum sonunda `docs/veri.js`'e kayıt ekleyin; commit'ten sonra `python3 araclar/commitleri_guncelle.py` çalıştırıp `docs/commitler.js`'i ayrıca commit'leyin.
- Teknik kararlar `docs/KARARLAR.md`'ye yazılır.
- Parola, anahtar ve benzeri gizli bilgi depoya girmez.
- Jetson Python 3.10 kullanır; yeni bağımlılık eklemeden önce aarch64 paketine bakın.
- Araç çoğu zaman elde değildir: gerçek donanımda denenmemiş şeyi denenmiş gibi yazmayın, `docs/DEVIR_NOTU.md`'deki "Doğrulanmadı" listesini güncel tutun.
- Robotu hareket ettiren kodda bekçi, ölü adam anahtarı ve engel koruması testlerini gevşetmeyin.
