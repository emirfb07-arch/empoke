"""Flashforge WaxJet 400 yazıcı profili ve mum döküm tasarım kuralları.

Değerler üretici/bayi teknik sayfalarından alınmıştır; makinenizin
kalibrasyon sonuçlarına göre ``WaxJet400`` alanlarını güncelleyin.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

INCH_MM = 25.4


@dataclass(frozen=True)
class WaxJet400:
    name: str = "Flashforge WaxJet 400"
    # Net yapı hacmi (mm)
    build_x: float = 289.0
    build_y: float = 218.0
    build_z: float = 150.0
    # XHD baskı modu çözünürlüğü (dpi)
    dpi_x: int = 1200
    dpi_y: int = 1200
    dpi_z: int = 1600
    layer_um: float = 16.0
    # Üretici boyutsal hassasiyeti: ±0.04 mm / 20 mm
    accuracy_mm_per_20mm: float = 0.04
    build_material: str = "FFWJ1100 (döküm mumu)"
    support_material: str = "FFMS3100 (çözünür destek mumu)"
    # Parçalar ve plaka kenarı arasında bırakılacak boşluk (mm)
    part_spacing_mm: float = 3.0
    edge_margin_mm: float = 5.0

    @property
    def voxel_xy_um(self) -> float:
        return INCH_MM / self.dpi_x * 1000.0

    @property
    def voxel_z_um(self) -> float:
        return INCH_MM / self.dpi_z * 1000.0

    @property
    def usable_xy(self) -> tuple[float, float]:
        m = 2 * self.edge_margin_mm
        return self.build_x - m, self.build_y - m

    def layers_for_height(self, height_mm: float) -> int:
        import math
        return math.ceil(height_mm * 1000.0 / self.layer_um)

    def tolerance_for(self, length_mm: float) -> float:
        """Belirli bir uzunluk için beklenen ± sapma (mm)."""
        return max(self.accuracy_mm_per_20mm, self.accuracy_mm_per_20mm * length_mm / 20.0)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["voxel_xy_um"] = round(self.voxel_xy_um, 2)
        d["voxel_z_um"] = round(self.voxel_z_um, 2)
        return d


@dataclass(frozen=True)
class CastingRules:
    """Mumdan metal dökümü için minimum ölçüler (mm) ve büzülme payları.

    Varsayılanlar altın/gümüş yatırım (investment) dökümü için yaygın atölye
    değerleridir. Kendi döküm hanenizin sonuçlarına göre ayarlayın.
    """
    min_wall_mm: float = 0.60          # genel duvar / kasa kalınlığı
    min_band_thickness_mm: float = 1.20 # yüzük gövdesi radyal kalınlık
    min_prong_diameter_mm: float = 0.80 # tırnak çapı
    min_wire_mm: float = 0.50           # tel / filigran
    min_emboss_mm: float = 0.30         # kabartma / gravür derinliği-yüksekliği
    min_gap_mm: float = 0.30            # iki yüzey arası açıklık (yatırım dolabilsin)
    # Metal soğurken büzülür; mum bu oranda büyütülür (%)
    metal_shrink_pct: dict = field(default_factory=lambda: {
        "silver925": 1.8,
        "gold": 1.5,
        "platinum": 2.0,
        "palladium": 1.8,
        "brass": 1.6,
        "bronze": 1.6,
    })
    # Döküm sonrası zımpara/cila ile kaybedilen yüzey (mm)
    polish_allowance_mm: float = 0.05


DEFAULT_PRINTER = WaxJet400()
DEFAULT_RULES = CastingRules()
