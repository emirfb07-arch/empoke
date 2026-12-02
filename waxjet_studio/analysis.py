"""Model analizi: kapalılık, hacim, gramaj, ölçüler, ince duvar tespiti."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import trimesh

from .metals import ALLOYS, weight_table, wax_weight_g, casting_metal_needed
from .printer import DEFAULT_PRINTER, DEFAULT_RULES, WaxJet400, CastingRules


@dataclass
class Report:
    name: str
    watertight: bool
    winding_consistent: bool
    bodies: int
    triangles: int
    volume_mm3: float
    surface_mm2: float
    size_mm: tuple
    fits_build: bool
    layers: int
    min_thickness_mm: float | None
    thin_area_pct: float | None
    weights_g: dict
    wax_g: float
    warnings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()

    def to_text(self, alloys: list[str] | None = None) -> str:
        sx, sy, sz = self.size_mm
        lines = [
            f"== {self.name} ==",
            f"Kapalı (watertight): {'EVET' if self.watertight else 'HAYIR'} | parça sayısı: {self.bodies} | üçgen: {self.triangles}",
            f"Ölçüler (X×Y×Z): {sx:.3f} × {sy:.3f} × {sz:.3f} mm | katman: {self.layers} × 16 µm",
            f"Hacim: {self.volume_mm3:.2f} mm³ | yüzey: {self.surface_mm2:.1f} mm² | mum: {self.wax_g:.3f} g",
        ]
        if self.min_thickness_mm is not None:
            lines.append(f"En ince kesit: {self.min_thickness_mm:.3f} mm | ince alan: %{self.thin_area_pct:.1f}")
        lines.append("Metal gramajı (net parça / döküme hazırlanacak):")
        for k in alloys or list(self.weights_g):
            g = self.weights_g[k]
            lines.append(f"  {ALLOYS[k].name:<32} {g:8.3f} g   ({casting_metal_needed(g):.2f} g)")
        for w in self.warnings:
            lines.append(f"UYARI: {w}")
        return "\n".join(lines)


def thickness_samples(mesh: trimesh.Trimesh, n: int = 4000, seed: int = 0,
                      max_len: float = 60.0) -> np.ndarray:
    """Yüzey noktalarından içe doğru ışın atarak yerel duvar kalınlığını ölçer (mm).

    manifold3d'nin BVH ışın izleyicisi kullanılır (hızlı); kapalı olmayan
    mesh'lerde trimesh'e düşer.
    """
    if len(mesh.faces) == 0:
        return np.array([])
    rng = np.random.default_rng(seed)
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=int(rng.integers(1 << 31)))
    normals = mesh.face_normals[fidx]
    origins = pts - normals * 1e-4
    out = np.full(len(pts), np.nan)
    try:
        from .io import trimesh_to_manifold
        man = trimesh_to_manifold(mesh)
        if man.is_empty():
            raise ValueError
        for i, (o, nn) in enumerate(zip(origins, normals)):
            hits = man.ray_cast(tuple(o), tuple(o - nn * max_len))
            for h in hits:
                d = h.distance * max_len
                if d > 1e-3:
                    out[i] = d
                    break
        return out
    except Exception:
        locs, ray_idx, _ = mesh.ray.intersects_location(origins, -normals, multiple_hits=False)
        if len(ray_idx):
            out[ray_idx] = np.linalg.norm(locs - origins[ray_idx], axis=1)
        return out


def analyze(mesh: trimesh.Trimesh, name: str = "model",
            printer: WaxJet400 = DEFAULT_PRINTER, rules: CastingRules = DEFAULT_RULES,
            check_thickness: bool = True, alloys: list[str] | None = None) -> Report:
    warnings = []
    ext = mesh.bounding_box.extents
    bodies = len(mesh.split(only_watertight=False)) if len(mesh.faces) else 0
    vol = float(abs(mesh.volume)) if mesh.is_watertight else float(abs(mesh.volume))
    if not mesh.is_watertight:
        warnings.append("Mesh kapalı değil; hacim/gramaj güvenilmez. `prepare --repair` kullanın.")
    if not mesh.is_winding_consistent:
        warnings.append("Yüzey normalleri tutarsız.")
    if bodies > 1:
        warnings.append(f"{bodies} ayrı gövde var; birbirine bağlı olması gerekenleri kontrol edin.")

    fits = (sorted(ext)[:2] <= sorted(printer.usable_xy) and max(ext) <= max(printer.usable_xy)
            and min(ext) <= printer.build_z)
    if not fits:
        warnings.append("Model WaxJet 400 yapı hacmine sığmıyor.")

    tmin = tpct = None
    if check_thickness and mesh.is_watertight:
        t = thickness_samples(mesh)
        t = t[np.isfinite(t)]
        if len(t):
            tmin = float(np.percentile(t, 0.5))  # tek tük gürültüyü at
            tpct = float((t < rules.min_wall_mm).mean() * 100)
            if tmin < rules.min_wire_mm:
                warnings.append(f"En ince kesit {tmin:.2f} mm < {rules.min_wire_mm} mm: dökümde dolmayabilir.")
            elif tpct > 2:
                warnings.append(f"Yüzeyin %{tpct:.1f}'i {rules.min_wall_mm} mm altında.")

    if any(e < printer.voxel_xy_um / 1000 * 3 for e in ext):
        warnings.append("Bir boyut 3 vokselden küçük; detay basılamaz.")

    return Report(
        name=name,
        watertight=bool(mesh.is_watertight),
        winding_consistent=bool(mesh.is_winding_consistent),
        bodies=bodies,
        triangles=int(len(mesh.faces)),
        volume_mm3=round(vol, 4),
        surface_mm2=round(float(mesh.area), 3),
        size_mm=tuple(round(float(e), 4) for e in ext),
        fits_build=bool(fits),
        layers=printer.layers_for_height(float(ext[2])),
        min_thickness_mm=None if tmin is None else round(tmin, 4),
        thin_area_pct=None if tpct is None else round(tpct, 2),
        weights_g=weight_table(vol, alloys),
        wax_g=round(wax_weight_g(vol), 4),
        warnings=warnings,
    )
