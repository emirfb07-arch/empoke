"""STL / OBJ / 3DM okuma ve yazma.

.3dm dosyaları McNeel'in resmi ``rhino3dm`` kütüphanesiyle işlenir.
Not: rhino3dm NURBS (Brep) yüzeyleri kendisi mesh'leyemez; Rhino/Matrix
dosyayı kaydederken saklanan *render mesh*'leri kullanılır. Matrix'te
"Save Small" kapalı kaydedin ya da doğrudan STL dışa aktarın.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import rhino3dm
import trimesh


# ---------------------------------------------------------------- trimesh <-> manifold
def manifold_to_trimesh(man) -> trimesh.Trimesh:
    mesh = man.to_mesh()
    verts = np.asarray(mesh.vert_properties)[:, :3]
    faces = np.asarray(mesh.tri_verts)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def trimesh_to_manifold(tm: trimesh.Trimesh):
    from manifold3d import Manifold, Mesh
    m = Mesh(vert_properties=np.asarray(tm.vertices, dtype=np.float32),
             tri_verts=np.asarray(tm.faces, dtype=np.uint32))
    return Manifold(m)


# ---------------------------------------------------------------- 3DM
_UNIT_TO_MM = {
    rhino3dm.UnitSystem.Millimeters: 1.0,
    rhino3dm.UnitSystem.Centimeters: 10.0,
    rhino3dm.UnitSystem.Meters: 1000.0,
    rhino3dm.UnitSystem.Inches: 25.4,
    rhino3dm.UnitSystem.Microns: 0.001,
}


def _rhino_mesh_to_arrays(m: rhino3dm.Mesh):
    v = np.array([[p.X, p.Y, p.Z] for p in m.Vertices], dtype=float)
    tris = []
    for i in range(len(m.Faces)):
        f = m.Faces[i]
        a, b, c, d = f
        tris.append((a, b, c))
        if c != d:
            tris.append((a, c, d))
    return v, np.array(tris, dtype=np.int64)


def _meshes_from_geometry(geo) -> list[rhino3dm.Mesh]:
    if isinstance(geo, rhino3dm.Mesh):
        return [geo]
    out = []
    if isinstance(geo, rhino3dm.Brep):
        for i in range(len(geo.Faces)):
            mm = geo.Faces[i].GetMesh(rhino3dm.MeshType.Any)
            if mm is not None:
                out.append(mm)
    elif isinstance(geo, rhino3dm.Extrusion):
        mm = geo.GetMesh(rhino3dm.MeshType.Any)
        if mm is not None:
            out.append(mm)
    return out


# Bu kelimeleri içeren katmanlar (taş, referans, ölçü) baskıya alınmaz
REFERENCE_LAYER_KEYS = ("REFERANS", "REFERENCE", "TAS", "STONE", "GEM", "DIAMOND")


def is_reference_layer(name: str) -> bool:
    import re
    tokens = set(re.split(r"[^A-Z0-9]+", name.upper().replace("Ş", "S")))
    return bool(tokens & set(REFERENCE_LAYER_KEYS))


def load_3dm(path: str | Path) -> trimesh.Trimesh:
    f = rhino3dm.File3dm.Read(str(path))
    if f is None:
        raise IOError(f"3DM okunamadı: {path}")
    scale = _UNIT_TO_MM.get(f.Settings.ModelUnitSystem, 1.0)
    parts, skipped = [], 0
    ref_layers = {i for i in range(len(f.Layers)) if is_reference_layer(f.Layers[i].Name)}
    for obj in f.Objects:
        if obj.Attributes.LayerIndex in ref_layers:
            continue
        meshes = _meshes_from_geometry(obj.Geometry)
        if not meshes:
            skipped += 1
        for m in meshes:
            v, t = _rhino_mesh_to_arrays(m)
            if len(t):
                parts.append(trimesh.Trimesh(v * scale, t, process=True))
    if not parts:
        raise ValueError(
            "3DM içinde mesh bulunamadı. Rhino/Matrix'te dosyayı render mesh ile "
            "kaydedin (Save Small kapalı) veya STL olarak dışa aktarın.")
    mesh = trimesh.util.concatenate(parts)
    mesh.metadata["skipped_objects"] = skipped
    return mesh


def save_3dm(meshes: dict[str, trimesh.Trimesh] | trimesh.Trimesh, path: str | Path,
             notes: str = "") -> Path:
    """Mesh(ler)i milimetre birimli .3dm dosyasına (Rhino 7 uyumlu) yazar.
    Her parça kendi katmanında (layer) saklanır."""
    if isinstance(meshes, trimesh.Trimesh):
        meshes = {"WaxJet": meshes}
    f = rhino3dm.File3dm()
    f.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Millimeters
    f.Settings.ModelAbsoluteTolerance = 0.001
    for name, tm in meshes.items():
        layer = rhino3dm.Layer()
        layer.Name = name
        idx = f.Layers.Add(layer)
        rm = rhino3dm.Mesh()
        for x, y, z in np.asarray(tm.vertices, dtype=float):
            rm.Vertices.Add(float(x), float(y), float(z))
        for a, b, c in np.asarray(tm.faces):
            rm.Faces.AddFace(int(a), int(b), int(c))
        rm.Normals.ComputeNormals()
        rm.Compact()
        attr = rhino3dm.ObjectAttributes()
        attr.LayerIndex = idx
        attr.Name = name
        if notes:
            attr.SetUserString("waxjet_notes", notes)
        f.Objects.AddMesh(rm, attr)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not f.Write(str(path), 7):
        raise IOError(f"3DM yazılamadı: {path}")
    return path


# ---------------------------------------------------------------- genel
def load_mesh(path: str | Path) -> trimesh.Trimesh:
    path = Path(path)
    if path.suffix.lower() == ".3dm":
        return load_3dm(path)
    mesh = trimesh.load(str(path), force="mesh", process=True)
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError(f"Mesh yüklenemedi: {path}")
    return mesh


def save_stl(mesh: trimesh.Trimesh, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(path), file_type="stl")  # binary STL, birim: mm
    return path
