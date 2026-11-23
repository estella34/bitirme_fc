# Veri biçimleri (CSV)

DepoGöz'ün depo yönetim sistemiyle (WMS) ve raporlarla alışverişi düz CSV dosyalarıyla yapılır. Tanımların tek kaynağı `backend/envanter/services/veri_bicimleri.py`'dir; arayüzdeki "Envanter → Dışa aktar → Biçimler ve sütunlar" penceresi ve `GET /api/formats` aynı tanımı gösterir.

## Ortak kurallar

- Dosya UTF-8'dir; dışa aktarılanlarda Excel'in Türkçe ayarı doğru açsın diye başında BOM vardır.
- İlk satır başlıktır. Sütun adları İngilizce ve sabittir (`location_code`, `code`, `quantity`…). Otomasyon bu adlara güvenebilir; arayüzdeki Türkçe yazılar dosyanın içini değiştirmez.
- Durumlar sabit kodlarla yazılır (aşağıda). Birden çok kod tek hücrede `|` ile ayrılır.
- Ayraç varsayılan `;` (Excel Türkçe). Otomasyon için adrese `&ayrac=,` ya da `&ayrac=tab` eklenir. İçe aktarmada ayraç (`;` ya da `,`) kendiliğinden bulunur.
- Zaman ISO 8601, UTC (`2026-11-23T10:15:00+00:00`).

Bu düzen WMS'lerde yaygın olan yaklaşımdır: lokasyon (bin) bazlı düz liste, bir satır = bir lokasyon + bir ürün/koli kodu (SKU, LPN ya da barkod) + adet. Sayım sonucu WMS'e "sayım farkı" (cycle count variance) olarak döner ve orada düzeltme kaydına çevrilir.

## Biçimler

| Biçim | Yön | Ne için | Adres |
|---|---|---|---|
| `stok` | içe ve dışa | Beklenen stok: robot her gözde neyi arayacak | `GET /api/export/stok.csv?warehouse_id=1`, `POST /api/stock/import?warehouse_id=1` |
| `goz_durumu` | dışa | Her gözün son tarama sonucu | `GET /api/export/goz_durumu.csv?warehouse_id=1` |
| `sayim_farki` | dışa | Yalnız farkı olan satırlar: beklenen, sayılan, fark | `GET /api/export/sayim_farki.csv?warehouse_id=1` |
| `tarama` | dışa | Tek bir taramanın göz sonuçları | `GET /api/scans/{scan_id}/export.csv` |

### stok

| Sütun | Zorunlu | Anlamı | Örnek |
|---|---|---|---|
| `location_code` | evet | Göz adresi (Ayarlar → Depo düzeni'ndeki kod) | `A01-2-3` |
| `code` | evet | Koli etiketindeki kod (SKU, LPN ya da barkod) | `KOLI-000123` |
| `quantity` | hayır | Adet; yoksa 1 | `1` |
| `description` | hayır | Ürün açıklaması | `Vida M6 kutu` |

İçe aktarmada WMS'lerin yaygın başlıkları da tanınır: `location / bin / loc / lokasyon / adres → location_code`, `sku / barcode / barkod / item / lpn → code`, `qty / adet / miktar → quantity`, `desc / product / name → description`. "Mevcut stok kaydının yerine geçsin" açıkken deponun bütün beklenen stoku dosyadakiyle değiştirilir.

### goz_durumu

`location_code; rack; level; position; status; expected_count; read_count; missing; unexpected; review_status; scan_id; updated_at`

### sayim_farki

`location_code; code; expected_qty; counted_qty; variance; result; review_status; scan_id`

- `result`: `missing` (stokta var, okunmadı; `variance` negatif), `unexpected` (stokta yok, okundu; `+1`), `unreadable` (göz okunamadı; sayılamadığı için `counted_qty` boş).

## Durum kodları

| Kod | Anlamı |
|---|---|
| `verified` | Okunan koliler stok kaydıyla aynı |
| `conflict` | Eksik ya da fazla koli var |
| `unreadable` | Görüntüde kod çözülemedi |
| `empty` | Gözde koli görülmedi |
| `observed` | Kod okundu ama stok kaydı yok |
| `pending` | Taranmadı |

İnceleme durumu (`review_status`): `none`, `pending` (inceleme bekliyor), `approved` (robotun sonucu doğru), `corrected` (sahada düzeltildi).

## Otomasyon örneği

Gece taramasından sonra farkları WMS'e almak için (API anahtarı Ayarlar → API anahtarları'ndan):

```bash
curl -H "Authorization: Bearer $DEPOGOZ_ANAHTAR" \
  "http://depogoz.local:8000/api/export/sayim_farki.csv?warehouse_id=1&ayrac=," -o farklar.csv
```
