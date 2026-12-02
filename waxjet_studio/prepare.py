"""Baskıya hazırlık: onarım, büzülme telafisi, yönlendirme, tablaya yerleşim, dışa aktarma."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh

from .analysis import analyze
from .io import save_3dm, save_stl, trimesh_to_manifold, manifold_to_trimesh
from .metals import ALLOYS
from .printer import DEFAULT_PRINTER, DEFAULT_RULES, WaxJet400, CastingRules


def repair(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    m = mesh.copy()
    m.merge_vertices()
    m.update_faces(m.nondegenerate_faces())
    m.update_faces(m.unique_faces())
    m.remove_unreferenced_vertices()
    trimesh.repair.fix_winding(m)
    trimesh.repair.fix_inversion(m)
    trimesh.repair.fill_holes(m)
    trimesh.repair.fix_normals(m)
    # Manifold motorundan geçirerek iç içe/üst üste gövdeleri tek katıya birleştir
    try:
        parts = [p for p in m.split(only_watertight=False)]
        if all(p.is_watertight for p in parts):
            from manifold3d import Manifold, OpType
            man = Manifold.batch_boolean([trimesh_to_manifold(p) for p in parts], OpType.Add)
            if not man.is_empty():
                m = manifold_to_trimesh(man)
    except Exception:
        pass
    return m


def shrink_compensate(mesh: trimesh.Trimesh, pct: float) -> trimesh.Trimesh:
    """Metal büzülmesini telafi etmek için mumu `pct` yüzde büyütür (merkez sabit)."""
    m = mesh.copy()
    c = m.bounding_box.centroid
    m.apply_translation(-c)
    m.apply_scale(1.0 + pct / 100.0)
    m.apply_translation(c)
    return m


def orient(mesh: trimesh.Trimesh, mode: str = "flat") -> trimesh.Trimesh:
    """flat: en kısa boyut Z'ye (daha az katman = daha kısa baskı).
    upright: dokunma. tall: en uzun boyut Z'ye."""
    m = mesh.copy()
    if mode == "upright":
        return m
    ext = m.bounding_box.extents
    axis = int(np.argmin(ext) if mode == "flat" else np.argmax(ext))
    if axis == 0:
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    elif axis == 1:
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return m


def place_on_plate(mesh: trimesh.Trimesh, x: float = 0.0, y: float = 0.0) -> trimesh.Trimesh:
    m = mesh.copy()
    lo = m.bounds[0]
    m.apply_translation([x - lo[0], y - lo[1], -lo[2]])
    return m


def nest(meshes: list[trimesh.Trimesh], printer: WaxJet400 = DEFAULT_PRINTER) -> list[trimesh.Trimesh]:
    """Raf (shelf) yöntemiyle parçaları tablaya dizer. Sığmazsa ValueError."""
    ux, uy = printer.usable_xy
    gap, x0 = printer.part_spacing_mm, printer.edge_margin_mm
    order = sorted(range(len(meshes)), key=lambda i: -meshes[i].bounding_box.extents[1])
    placed = [None] * len(meshes)
    x, y, row_h = 0.0, 0.0, 0.0
    for i in order:
        ex, ey, ez = meshes[i].bounding_box.extents
        if ez > printer.build_z:
            raise ValueError(f"Parça {i} çok yüksek ({ez:.1f} mm).")
        if x + ex > ux:
            x, y, row_h = 0.0, y + row_h + gap, 0.0
        if y + ey > uy or ex > ux:
            raise ValueError("Parçalar tek tablaya sığmıyor; iş emrini bölün.")
        placed[i] = place_on_plate(meshes[i], x0 + x, x0 + y)
        x += ex + gap
        row_h = max(row_h, ey)
    return placed


def prepare_job(items: list[tuple[str, trimesh.Trimesh]], out_dir: str | Path,
                alloy: str = "14k_yellow", shrink_pct: float | None = None,
                orientation: str = "flat", copies: int = 1,
                printer: WaxJet400 = DEFAULT_PRINTER, rules: CastingRules = DEFAULT_RULES,
                do_repair: bool = True) -> dict:
    """Modelleri analiz eder, büzülme payı ekler, dizer ve STL + 3DM + rapor üretir.

    Gramajlar *tasarım* (büzülme öncesi) hacminden hesaplanır: dökümden çıkan
    metal parça tasarım ölçüsüne döner.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if shrink_pct is None:
        shrink_pct = rules.metal_shrink_pct[ALLOYS[alloy].shrink_group]

    reports, ready = [], []
    for name, mesh in items:
        m = repair(mesh) if do_repair else mesh
        rep = analyze(m, name=name, printer=printer, rules=rules, alloys=[alloy])
        reports.append(rep)
        wax = orient(shrink_compensate(m, shrink_pct), orientation)
        for c in range(copies):
            ready.append((f"{name}" + (f"_{c + 1}" if copies > 1 else ""), wax))

    placed = nest([m for _, m in ready], printer)
    named = {n: m for (n, _), m in zip(ready, placed)}
    for n, m in named.items():
        save_stl(m, out / f"{n}.stl")
    plate = trimesh.util.concatenate(list(named.values()))
    save_stl(plate, out / "tabla_waxjet400.stl")
    notes = (f"{printer.name} | alaşım: {ALLOYS[alloy].name} | büzülme payı: %{shrink_pct} | "
             f"katman: {printer.layer_um} µm")
    save_3dm(named, out / "tabla_waxjet400.3dm", notes=notes)

    summary = {
        "printer": printer.to_dict(),
        "alloy": alloy,
        "shrink_pct": shrink_pct,
        "orientation": orientation,
        "plate_height_mm": round(float(plate.bounds[1][2]), 3),
        "plate_layers": printer.layers_for_height(float(plate.bounds[1][2])),
        "parts": [r.to_dict() for r in reports],
    }
    (out / "rapor.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    text = "\n\n".join(r.to_text([alloy]) for r in reports)
    text += (f"\n\nTabla: {len(named)} parça, yükseklik {summary['plate_height_mm']} mm, "
             f"{summary['plate_layers']} katman. Büzülme payı %{shrink_pct} uygulandı.")
    (out / "rapor.txt").write_text(text, encoding="utf-8")
    summary["text"] = text
    return summary
