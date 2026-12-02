"""Kuyum alaşımları yoğunlukları ve gram hesapları.

Yoğunluklar g/cm³ cinsindendir ve tipik alaşımlar içindir; alaşımcınızın
bildirdiği değer varsa ``ALLOYS`` sözlüğünü güncelleyin.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Alloy:
    key: str
    name: str
    density: float        # g/cm³
    shrink_group: str     # printer.CastingRules.metal_shrink_pct anahtarı


ALLOYS: dict[str, Alloy] = {a.key: a for a in [
    Alloy("24k", "24 Ayar Altın (999)", 19.32, "gold"),
    Alloy("22k", "22 Ayar Altın (916)", 17.80, "gold"),
    Alloy("18k_yellow", "18 Ayar Sarı Altın (750)", 15.50, "gold"),
    Alloy("18k_white", "18 Ayar Beyaz Altın (750, Pd)", 15.80, "gold"),
    Alloy("18k_rose", "18 Ayar Rose Altın (750)", 15.10, "gold"),
    Alloy("14k_yellow", "14 Ayar Sarı Altın (585)", 13.10, "gold"),
    Alloy("14k_white", "14 Ayar Beyaz Altın (585)", 12.90, "gold"),
    Alloy("14k_rose", "14 Ayar Rose Altın (585)", 13.00, "gold"),
    Alloy("8k", "8 Ayar Altın (333)", 11.20, "gold"),
    Alloy("silver925", "925 Ayar Gümüş", 10.36, "silver925"),
    Alloy("silver999", "999 Saf Gümüş", 10.49, "silver925"),
    Alloy("pt950", "Platin 950", 20.70, "platinum"),
    Alloy("pd950", "Paladyum 950", 12.00, "palladium"),
    Alloy("brass", "Pirinç", 8.50, "brass"),
    Alloy("bronze", "Bronz", 8.80, "bronze"),
]}

# Baskı mumu yoğunluğu (g/cm³). FFWJ1100 için üretici değeri yoksa
# tartılmış bir test parçasından ölçün: yoğunluk = gram / (hacim_mm3/1000)
WAX_DENSITY = 0.95


def weight_g(volume_mm3: float, alloy_key: str) -> float:
    return volume_mm3 / 1000.0 * ALLOYS[alloy_key].density


def weight_table(volume_mm3: float, keys: list[str] | None = None) -> dict[str, float]:
    keys = keys or list(ALLOYS)
    return {k: round(weight_g(volume_mm3, k), 3) for k in keys}


def wax_weight_g(volume_mm3: float, wax_density: float = WAX_DENSITY) -> float:
    return volume_mm3 / 1000.0 * wax_density


def metal_from_wax_weight(wax_g: float, alloy_key: str, wax_density: float = WAX_DENSITY) -> float:
    """Tartılan mum ağırlığından metal ağırlığı tahmini (döküm haneleri yöntemi)."""
    return wax_g * ALLOYS[alloy_key].density / wax_density


def volume_for_target_weight(target_g: float, alloy_key: str) -> float:
    """Hedef gramaj için gereken hacim (mm³)."""
    return target_g / ALLOYS[alloy_key].density * 1000.0


def casting_metal_needed(piece_g: float, sprue_factor: float = 0.35) -> float:
    """Döküm için hazırlanması gereken metal (parça + yolluk/düğme payı)."""
    return piece_g * (1.0 + sprue_factor)
