# DepoGöz

**Depo raflarını gezip koli etiketlerini okuyan ve sonucu stok kaydıyla karşılaştıran robot.**

*An autonomous mobile robot that reads box labels on warehouse shelves and checks them against the stock list. Graduation project, Department of Computer Engineering, Yıldız Technical University.*

[![Tanıtım filmi](tanitim_videosu/cikti/DepoGoz_Cover_v2.jpg)](https://youtu.be/Nlo7P7mAObs)

**[Tanıtım filmini izle (2:31, İngilizce)](https://youtu.be/Nlo7P7mAObs)** · [Poster](docs/gorseller/poster.jpg) · [Belgeler](docs/README.md)

| | |
|---|---|
| Ekip | Emre Erçin, Ömerhan Sancak |
| Danışman | Dr. Öğr. Üyesi Furkan Çakmak |
| Bölüm | Yıldız Teknik Üniversitesi, Bilgisayar Mühendisliği |
| Dönem | 2026, bitirme projesi |

## Nasıl çalışır

1. **Haritala:** LiDAR ile koridorların haritasını çıkarır. Tekerlek enkoderi yoktur.
2. **Yerini bul:** haritadaki konumunu lazer taramasıyla bulur ve izler.
3. **İlerle:** rafa giden yolu planlar, önüne biri çıkınca durur.
4. **Yüksel:** direk, etiket kamerasını raf yüksekliğine kaldırır.
5. **Oku:** QR ve Code 128 etiketlerini çözer, her okumanın görüntüsünü saklar.
6. **Karşılaştır:** eksik, fazla ya da yanlış yerdeki koliyi 3B dijital ikizde gösterir.

## Sonuçlar

| Ne | Sonuç | Nerede |
|---|---|---|
| Kendi başına ilk tam tur | 30 Kasım 2026'da rafa gitti ve kodu okudu; başlangıca dönüş tamamlanmadı | Gerçek robot |
| Çarpışmasız tur | 20 / 20 senaryo | Simülasyon, tek kamera |
| Bulunan değişmiş göz | 140 / 140 | Simülasyon, tek kamera |
| Otomatik test | 422 | Her push'ta GitHub Actions |

Simülasyon deneyi: [`araclar/tek_kamera_deneyi.py`](araclar/tek_kamera_deneyi.py).

**Sınırlar:** Basılı etiketlerle dolu gerçek bir rafta okuma oranı ve sayım doğruluğu ölçülmedi. Direğin limit anahtarı yok ve yüksekliğini operatör ayarlıyor. Bilinen yazılım sorunları [inceleme notunda](docs/INCELEME_2026-12-25.md).

## Donanım

| Parça | Model |
|---|---|
| Ana bilgisayar | NVIDIA Jetson Orin Nano |
| Etiket kamerası | Arducam IMX519 (16 MP), Raspberry Pi 4 üzerinden |
| LiDAR | Hokuyo UTM-30LX |
| Derinlik kamerası | Intel RealSense D435 |
| Sürüş | 4 motor, Pololu VNH5019, Arduino Uno |
| Direk | Tek hareketli kat, 12 V sonsuz vidalı motor, BTS7960, ayrı Arduino Uno; kamera yaklaşık 3 m'ye çıkar |

Tam liste: [donanım envanteri](docs/donanim/DONANIM_ENVANTERI.md).

## Robot olmadan deneyin

Python 3.10+ ve Node gerekir. Depoyu indirdikten sonra kök klasörde:

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

```bash
cd web && npm install && npm run build
```

```bash
cd backend && .venv/bin/depogoz serve --port 8000 --sim
```

http://localhost:8000 adresini açın; ilk açılışta yönetici hesabınızı oluşturursunuz. `--sim` sanal robotu, LiDAR'ı ve kameraları başlatır.

Testler:

```bash
cd backend && .venv/bin/python -m pytest -q
```

## Klasörler

| Klasör | İçerik |
|---|---|
| [`backend/`](backend) | Sunucu (Python, FastAPI): haritalama, gezinme, kod okuma, envanter, simülasyon |
| [`web/`](web) | Arayüz (React, TypeScript, three.js): sürüş kabini, harita, dijital ikiz |
| [`firmware/`](firmware) | Sürüş ve direk Arduino kodları |
| [`pi/`](pi) | Raspberry Pi kamera ajanı |
| [`jetson/`](jetson) | Jetson kurulum betikleri ve servisleri |
| [`mekanik/`](mekanik) | Direk tasarımları (OpenSCAD) |
| [`tanitim_videosu/`](tanitim_videosu) | Filmin kaynak kodu |
| [`docs/`](docs/README.md) | Belgeler, kararlar ve proje günlüğü |
| [`araclar/`](araclar) | Yardımcı betikler |
| [`prototipler/`](prototipler) | Kabin ekranının görsel kaynakları |
| [`ros2/`](ros2), [`pico/`](pico) | Denenen ama son robotta kullanılmayan yollar (ROS 2 köprüsü, enkoder) |
