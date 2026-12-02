"""Parametrik yüzük üreticileri (alyans/band ve tek taş).

Koordinat sistemi (mm): parmak ekseni = Y, taş/üst kısım = +Z,
yüzük merkezi orijinde. Tüm geometri manifold3d ile kapalı (watertight)
katı olarak üretilir; bu, WaxJet yazılımının hatasız dilimlemesi için şarttır.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

import numpy as np
from manifold3d import CrossSection, Manifold

# Kiriş sapması (chord error) hedefi: makinenin XY voksel boyutunun (~21 µm)
# çok altında kalmalı ki yüzeyde poligon izi görünmesin.
CHORD_TOL_MM = 0.001


def segments_for_radius(r: float, tol: float = CHORD_TOL_MM, lo: int = 48, hi: int = 1024) -> int:
    if r <= tol:
        return lo
    n = math.ceil(math.pi / math.acos(1.0 - tol / r))
    return int(min(hi, max(lo, n)))


# ------------------------------------------------------------------ band
@dataclass
class BandParams:
    inner_diameter: float = 17.0   # iç çap (mm)  -> sizes.parse_size
    width: float = 4.0             # parmak boyunca genişlik (mm)
    thickness: float = 1.8         # en kalın radyal kalınlık (mm)
    outer: str = "dome"            # "flat" | "dome"
    inner: str = "comfort"         # "flat" | "comfort"
    edge_thickness: float = 1.2    # dome profilde kenar kalınlığı
    comfort_depth: float = 0.25    # comfort-fit iç bombe miktarı
    edge_radius: float = 0.25      # kenar yuvarlatma

    def to_dict(self):
        return asdict(self)


def _band_profile(p: BandParams, samples: int = 64) -> CrossSection:
    ri, w, t = p.inner_diameter / 2.0, p.width, p.thickness
    zs = np.linspace(-w / 2, w / 2, samples)
    u = (2 * zs / w)  # -1..1

    if p.outer == "dome":
        te = min(p.edge_thickness, t)
        outer_r = ri + te + (t - te) * np.sqrt(np.clip(1 - u ** 2, 0, 1))
    else:
        outer_r = np.full_like(zs, ri + t)

    if p.inner == "comfort":
        # iç çap ortada tam ölçüde; kenarlara doğru açılır
        inner_r = ri + p.comfort_depth * u ** 2
    else:
        inner_r = np.full_like(zs, ri)

    pts = [(float(r), float(z)) for r, z in zip(outer_r, zs)]
    pts += [(float(r), float(z)) for r, z in zip(inner_r[::-1], zs[::-1])]
    cs = CrossSection([pts])
    if p.edge_radius > 0:
        er = p.edge_radius
        cs = cs.offset(-er, circular_segments=32).offset(er, circular_segments=32)
    return cs


def band(p: BandParams) -> Manifold:
    ro = p.inner_diameter / 2 + p.thickness
    n = segments_for_radius(ro)
    m = _band_profile(p).revolve(n, 360.0)       # eksen Z
    return m.rotate((90.0, 0.0, 0.0))            # parmak ekseni Y


# ------------------------------------------------------------------ taş
@dataclass
class RoundBrilliant:
    diameter: float                 # rondiz çapı (mm)
    table_pct: float = 57.0
    crown_pct: float = 15.0
    girdle_pct: float = 3.0
    pavilion_pct: float = 43.0

    @classmethod
    def from_carat(cls, ct: float) -> "RoundBrilliant":
        # yuvarlak pırlanta: ct ≈ 0.0061 * D² * derinlik, derinlik ≈ %61 D
        return cls(diameter=(ct / (0.0061 * 0.61)) ** (1 / 3))

    @property
    def carat(self) -> float:
        d = self.diameter
        depth = d * (self.crown_pct + self.girdle_pct + self.pavilion_pct) / 100
        return 0.0061 * d * d * depth

    def solid(self, z_girdle: float, clearance: float = 0.0) -> Manifold:
        d = self.diameter + 2 * clearance
        r = d / 2
        g = d * self.girdle_pct / 100 / 2
        crown = d * self.crown_pct / 100
        pav = d * self.pavilion_pct / 100
        tr = d * self.table_pct / 100 / 2
        pts = [(0.0, -g - pav), (r, -g), (r, g), (tr, g + crown), (0.0, g + crown)]
        n = segments_for_radius(r)
        return CrossSection([pts]).revolve(n, 360.0).translate((0, 0, z_girdle))


# ------------------------------------------------------------------ tek taş
@dataclass
class SolitaireParams:
    band: BandParams
    stone_diameter: float = 6.5
    head: str = "prong"             # "prong" | "bezel"
    prongs: int = 4
    prong_diameter: float = 1.0
    seat_height: float = 2.0        # gövde üstü ile rondiz arası boşluk
    bezel_wall: float = 0.8
    stone_clearance: float = 0.03   # taş yuvası boşluğu (oturma toleransı)

    def to_dict(self):
        d = asdict(self)
        d["band"] = self.band.to_dict()
        return d


def _finger_hole(p: BandParams) -> Manifold:
    r = p.inner_diameter / 2
    return (Manifold.cylinder(p.width * 4, r, circular_segments=segments_for_radius(r), center=True)
            .rotate((90.0, 0.0, 0.0)))


def solitaire(p: SolitaireParams) -> tuple[Manifold, Manifold]:
    """(yüzük, referans taş) döndürür. Taş baskıya gönderilmez, sadece kontrol içindir."""
    b = p.band
    stone = RoundBrilliant(p.stone_diameter)
    ro = b.inner_diameter / 2 + b.thickness
    rg = stone.diameter / 2
    pav = stone.diameter * stone.pavilion_pct / 100
    g_half = stone.diameter * stone.girdle_pct / 200
    crown = stone.diameter * stone.crown_pct / 100
    zg = ro + p.seat_height + pav * 0.5   # rondiz yüksekliği
    body = band(b)

    if p.head == "bezel":
        wall_r = rg + p.bezel_wall
        z0 = ro - b.thickness * 0.5
        top = zg + g_half + crown * 0.45
        tube = Manifold.cylinder(top - z0, wall_r, circular_segments=segments_for_radius(wall_r)).translate((0, 0, z0))
        rc = rg + p.stone_clearance
        culet = zg - g_half - pav
        # taş yuvası: pavyon konisi + rondizden yukarı düz düşüş (tek profil -> çakışan yüzey yok)
        cavity = CrossSection([[(0.0, culet - 0.05), (rc, zg - g_half), (rc, top + 1.0), (0.0, top + 1.0)]]
                              ).revolve(segments_for_radius(rc), 360.0)
        cut_seat = Manifold.cylinder(top - z0 + 2, rg - 0.4,
                                     circular_segments=segments_for_radius(rg)).translate((0, 0, z0 - 1))
        head = tube - cavity - cut_seat
    else:
        pr = p.prong_diameter / 2
        sph = segments_for_radius(pr, lo=32, hi=96)
        z_culet = zg - g_half - pav
        prongs = []
        z_top = zg + g_half + crown * 0.55     # tırnak ucu taçın üstüne biner
        z_mid = zg - pav * 0.6                 # rondiz altı, pavyonun dışında
        z_bot = ro - 0.3                       # gövdeye gömülü
        r_mid = rg + pr * 0.4                  # tırnak çapının ~%30'u kadar yuva kesilir
        r_bot = rg * 0.75
        for i in range(p.prongs):
            a = 2 * math.pi * (i + 0.5) / p.prongs
            ca, sa = math.cos(a), math.sin(a)
            top = Manifold.sphere(pr, sph).translate((r_mid * ca, r_mid * sa, z_top))
            mid = Manifold.sphere(pr, sph).translate((r_mid * ca, r_mid * sa, z_mid))
            bot = Manifold.sphere(pr * 1.15, sph).translate((r_bot * ca, r_bot * sa, z_bot))
            prongs += [Manifold.batch_hull([top, mid]), Manifold.batch_hull([mid, bot])]
        # galeri halkası: tırnakları bağlar, pavyon konisine 0.15 mm boşlukla
        gh, gw = 0.4, 0.45                     # yarı yükseklik / yarı genişlik
        zgal = zg - pav * 0.55
        r_cone = rg * (zgal + gh - z_culet) / pav
        rgal = max(r_cone + 0.15 + gw, r_bot)
        gal_cs = CrossSection([[(rgal - gw, -gh), (rgal + gw, -gh), (rgal + gw, gh), (rgal - gw, gh)]])
        gallery = gal_cs.revolve(segments_for_radius(rgal + gw), 360.0).translate((0, 0, zgal))
        head = Manifold.batch_boolean(prongs + [gallery], _op_add()) - stone.solid(zg, p.stone_clearance)

    ring = (body + head) - _finger_hole(b)
    return ring, stone.solid(zg)


def _op_add():
    from manifold3d import OpType
    return OpType.Add
