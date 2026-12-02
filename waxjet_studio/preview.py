"""Hızlı PNG önizleme (matplotlib) — tasarımı göz kontrolü için."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh


def render_png(mesh: trimesh.Trimesh, path: str | Path, views=((25, -60), (0, -90), (90, -90)),
               max_faces: int = 40000, title: str = "") -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    m = mesh
    if len(m.faces) > max_faces:
        idx = np.random.default_rng(0).choice(len(m.faces), max_faces, replace=False)
        m = trimesh.Trimesh(m.vertices, m.faces[idx], process=False)
    tris = m.vertices[m.faces]
    light = np.array([0.3, -0.5, 0.8]); light /= np.linalg.norm(light)
    shade = np.clip(m.face_normals @ light, 0, 1) * 0.7 + 0.3
    colors = np.c_[0.55 * shade, 0.25 * shade, 0.75 * shade, np.ones_like(shade)]  # mor mum
    fig = plt.figure(figsize=(5 * len(views), 5))
    lo, hi = mesh.bounds
    c, r = (lo + hi) / 2, (hi - lo).max() / 2
    for k, (el, az) in enumerate(views):
        ax = fig.add_subplot(1, len(views), k + 1, projection="3d")
        ax.add_collection3d(Poly3DCollection(tris, facecolors=colors, linewidths=0))
        for i, s in enumerate("xyz"):
            getattr(ax, f"set_{s}lim")(c[i] - r, c[i] + r)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(el, az)
        ax.set_axis_off()
    if title:
        fig.suptitle(title)
    path = Path(path)
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return path
