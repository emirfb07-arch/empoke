# WaxJet Studio — Flashforge WaxJet 400 mum kuyum tasarım ve baskı hazırlığı

Matrix / Rhino ile çizilen veya burada parametrik olarak üretilen kuyum modellerini
**ölçü, gram ve mikron hassasiyetinde** kontrol edip **WaxJet 400**'e hazır STL + .3dm
tablalarına dönüştüren araç seti.

## Makine profili (`waxjet_studio/printer.py`)

| Değer | WaxJet 400 |
|---|---|
| Yapı hacmi | 289 × 218 × 150 mm (kenar payı 5 mm, parça arası 3 mm) |
| Çözünürlük (XHD) | 1200 × 1200 × 1600 dpi → XY voksel 21.2 µm, Z 15.9 µm |
| Katman | 16 µm |
| Hassasiyet | ±0.04 mm / 20 mm |
| Malzeme | FFWJ1100 döküm mumu + FFMS3100 çözünür destek |

Parametrik geometri 1 µm kiriş toleransıyla üretilir (voksel boyutunun ~1/20'si).

## Kurulum

```bash
./setup.sh
```

## Komutlar

```bash
. .venv/bin/activate
python -m waxjet_studio sizes                     # TR / ISO / US ölçü tablosu
python -m waxjet_studio printer                   # makine profili
```

**Alyans** (dome/flat dış, comfort/flat iç; hedef gramdan kalınlık hesabı):
```bash
python -m waxjet_studio band --size tr:12 --width 4 --thickness 1.8 --alloy 14k_yellow --out output
python -m waxjet_studio band --size us:7 --width 5 --outer flat --target-gram 6 --alloy 14k_yellow
```

**Tek taş** (tırnaklı veya kasalı; karat veya mm ile taş; taş .3dm'de ayrı `TAS_REFERANS` katmanında, basılmaz):
```bash
python -m waxjet_studio solitaire --size tr:13 --ct 0.5 --prongs 4 --alloy 18k_white --prepare
python -m waxjet_studio solitaire --size tr:13 --stone-mm 6 --head bezel --alloy 22k
```

**Matrix/Rhino'dan gelen model analizi** (kapalılık, ölçü, hacim, en ince kesit, tüm ayarlarda gram):
```bash
python -m waxjet_studio analyze model.3dm model.stl
```

**Baskı tablası hazırlığı** (onarım → gram raporu → büzülme payı → yönlendirme → yerleşim → STL + 3DM):
```bash
python -m waxjet_studio prepare yuzuk1.3dm kolye.stl --alloy 14k_yellow --copies 5 --out output/tabla
```
Çıktılar: her parçanın STL'i, tek parça `tabla_waxjet400.stl` (WaxJet yazılımına), katmanlı
`tabla_waxjet400.3dm` (Rhino/Matrix'te kontrol için), `rapor.txt`, `rapor.json`.

## Matrix → WaxJet iş akışı

1. Matrix'te birimi **mm** tutun, taşları/kesicileri `TAS`, `STONE`, `GEM`, `REFERANS` adlı katmanlara koyun (bu katmanlar baskıdan otomatik çıkarılır).
2. Kaydederken **Save Small kapalı** olsun (rhino3dm NURBS'ü kendisi mesh'leyemez, kayıtlı render mesh'i okur). Daha güvenlisi: Matrix'ten doğrudan **STL** (tolerans 0.001 mm) dışa aktarın.
3. `analyze` ile kapalılık, en ince kesit ve gramı kontrol edin; uyarı yoksa `prepare`.
4. Gramaj **tasarım hacminden** hesaplanır; büzülme payı sadece basılan muma uygulanır.

## Döküm kuralları ve gram (`printer.py`, `metals.py`)

- Minimumlar: duvar 0.60 mm, gövde 1.20 mm, tırnak Ø0.80 mm, tel 0.50 mm, kabartma 0.30 mm.
- Büzülme payı: gümüş %1.8, altın %1.5, platin %2.0 (alaşım seçimine göre otomatik).
- Yoğunluklar: 24K 19.32 · 22K 17.80 · 18K 15.1–15.8 · 14K 12.9–13.1 · 925 10.36 · Pt950 20.70 g/cm³.
- "Döküme hazırlanacak" gram = parça + %35 yolluk/düğme payı.

## Atölyede bir kez yapılacak kalibrasyon

1. **Mum yoğunluğu**: bir test küpünü basın, tartın; `metals.WAX_DENSITY = gram / (hacim_mm³/1000)`.
2. **Büzülme**: 20 mm'lik ölçü parçasını dökün, kumpasla ölçün; `CastingRules.metal_shrink_pct` güncelleyin.
3. **Ölçü numarası**: `sizes` tablosunu (TR = iç çevre − 40) kullandığınız ölçü yüzükleriyle karşılaştırın.
4. **Alaşım yoğunluğu**: alaşım tedarikçinizin değerini `ALLOYS` içine girin.

## Kullanılan açık kaynak projeler (GitHub)

- [mcneel/rhino3dm](https://github.com/mcneel/rhino3dm) — .3dm okuma/yazma (Rhino/Matrix dosyaları)
- [elalish/manifold](https://github.com/elalish/manifold) — kapalı katı boolean/revolve motoru
- [mikedh/trimesh](https://github.com/mikedh/trimesh) — mesh analizi, onarım, örnekleme
- [WoLpH/numpy-stl](https://github.com/WoLpH/numpy-stl) — STL işlemleri

Not: Gemvision **Matrix** ticari bir Rhino eklentisidir; bu repo onun yerine geçmez, çıktılarını
alıp baskıya hazırlar ve temel parçaları parametrik üretir.

## Testler

```bash
python -m pytest -q tests
```
