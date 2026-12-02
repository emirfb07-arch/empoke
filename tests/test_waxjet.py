import math

import pytest

from waxjet_studio.analysis import analyze
from waxjet_studio.geometry.ring import BandParams, RoundBrilliant, SolitaireParams, band, solitaire
from waxjet_studio.io import load_mesh, manifold_to_trimesh, save_3dm, save_stl
from waxjet_studio.metals import volume_for_target_weight, weight_g
from waxjet_studio.prepare import prepare_job, shrink_compensate
from waxjet_studio.printer import DEFAULT_PRINTER
from waxjet_studio.sizes import parse_size, tr_to_diameter


def test_printer_voxels():
    assert DEFAULT_PRINTER.voxel_xy_um == pytest.approx(21.17, abs=0.01)
    assert DEFAULT_PRINTER.layers_for_height(1.6) == 100


def test_sizes():
    assert tr_to_diameter(12) == pytest.approx(52 / math.pi)
    assert parse_size("iso:52") == pytest.approx(parse_size("tr:12"))
    assert parse_size("d:17") == 17


def test_flat_band_volume_matches_analytic():
    p = BandParams(inner_diameter=17, width=4, thickness=2, outer="flat", inner="flat", edge_radius=0)
    v = band(p).volume()
    exact = math.pi * (10.5 ** 2 - 8.5 ** 2) * 4
    assert v == pytest.approx(exact, rel=3e-4)  # poligon yaklaşımı: 1 µm kiriş sapması


def test_inner_diameter_exact():
    p = BandParams(inner_diameter=16.55)
    tm = manifold_to_trimesh(band(p))
    r = ((tm.vertices[:, 0] ** 2 + tm.vertices[:, 2] ** 2) ** 0.5).min()
    assert 2 * r == pytest.approx(16.55, abs=0.005)


def test_carat_roundtrip():
    assert RoundBrilliant.from_carat(1.0).diameter == pytest.approx(6.43, abs=0.1)
    assert RoundBrilliant.from_carat(0.5).carat == pytest.approx(0.5, rel=0.02)


@pytest.mark.parametrize("head", ["prong", "bezel"])
def test_solitaire_watertight_and_roundtrip(tmp_path, head):
    ring, _ = solitaire(SolitaireParams(band=BandParams(inner_diameter=17), stone_diameter=6, head=head))
    tm = manifold_to_trimesh(ring)
    rep = analyze(tm, check_thickness=True)
    assert rep.watertight and rep.bodies == 1
    assert rep.min_thickness_mm >= 0.5
    save_stl(tm, tmp_path / "r.stl")
    save_3dm({"ring": tm, "TAS_REFERANS": tm}, tmp_path / "r.3dm")
    for f in ("r.stl", "r.3dm"):
        back = load_mesh(tmp_path / f)
        assert back.is_watertight
        assert back.volume == pytest.approx(tm.volume, rel=1e-5)


def test_weight_and_target():
    v = volume_for_target_weight(5.0, "14k_yellow")
    assert weight_g(v, "14k_yellow") == pytest.approx(5.0)


def test_shrink_scale():
    tm = manifold_to_trimesh(band(BandParams()))
    big = shrink_compensate(tm, 1.5)
    assert big.volume == pytest.approx(tm.volume * 1.015 ** 3, rel=1e-6)


def test_prepare_job(tmp_path):
    tm = manifold_to_trimesh(band(BandParams()))
    s = prepare_job([("a", tm)], tmp_path, alloy="silver925", copies=3)
    assert (tmp_path / "tabla_waxjet400.3dm").exists()
    assert s["shrink_pct"] == 1.8
    assert len(list(tmp_path.glob("a_*.stl"))) == 3
