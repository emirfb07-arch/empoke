"""Yüzük ölçü dönüşümleri. Tüm hesaplar iç çap/çevre (mm) üzerinden yapılır."""
from __future__ import annotations

import math


def iso_to_diameter(iso: float) -> float:
    """ISO 8653 / Avrupa ölçüsü = iç çevre (mm)."""
    return iso / math.pi


def us_to_diameter(us: float) -> float:
    """ABD/Kanada ölçüsü (yaygın doğrusal formül): d = 11.63 + 0.8128 * size."""
    return 11.63 + 0.8128 * us


def diameter_to_us(d: float) -> float:
    return (d - 11.63) / 0.8128


def tr_to_diameter(tr: float) -> float:
    """Türkiye'de yaygın kullanılan numara: iç çevre (mm) - 40.

    Örn. 12 numara = 52 mm çevre ≈ 16.55 mm çap. Kullandığınız ölçü
    yüzüklerinin çizelgesiyle bir kez karşılaştırıp doğrulayın.
    """
    return (tr + 40.0) / math.pi


def diameter_to_tr(d: float) -> float:
    return d * math.pi - 40.0


def parse_size(spec: str) -> float:
    """'tr:12', 'us:6.5', 'iso:52', 'd:16.5' -> iç çap (mm)."""
    system, _, value = spec.partition(":")
    if not value:
        system, value = "d", system
    v = float(value.replace(",", "."))
    system = system.lower().strip()
    if system in ("d", "mm", "cap", "çap"):
        return v
    if system == "tr":
        return tr_to_diameter(v)
    if system == "us":
        return us_to_diameter(v)
    if system in ("iso", "eu"):
        return iso_to_diameter(v)
    raise ValueError(f"Bilinmeyen ölçü sistemi: {system}")


def size_chart(start_tr: int = 5, end_tr: int = 30) -> list[dict]:
    rows = []
    for tr in range(start_tr, end_tr + 1):
        d = tr_to_diameter(tr)
        rows.append({"tr": tr, "iso_cevre_mm": tr + 40, "ic_cap_mm": round(d, 2),
                     "us": round(diameter_to_us(d), 2)})
    return rows
