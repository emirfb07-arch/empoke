"""Komut satırı: python -m waxjet_studio <komut> ...

  sizes                           ölçü tablosu (TR / ISO / US / iç çap)
  band      --size tr:12 ...      parametrik alyans tasarla
  solitaire --size tr:12 --ct 0.5 tek taş yüzük tasarla
  analyze   model.stl|.3dm        gramaj, ölçü, kalınlık, kapalılık raporu
  prepare   a.stl b.3dm ...       WaxJet 400 tablası hazırla (STL + 3DM + rapor)
  preview   model.stl             PNG önizleme
  printer                         makine profili
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .analysis import analyze
from .geometry.ring import BandParams, RoundBrilliant, SolitaireParams, band, solitaire
from .io import load_mesh, manifold_to_trimesh, save_3dm, save_stl
from .metals import ALLOYS, volume_for_target_weight
from .prepare import prepare_job
from .printer import DEFAULT_PRINTER
from .sizes import parse_size, size_chart


def _band_args(ap):
    ap.add_argument("--size", default="tr:12", help="tr:12 | us:6.5 | iso:52 | d:16.5")
    ap.add_argument("--width", type=float, default=4.0)
    ap.add_argument("--thickness", type=float, default=1.8)
    ap.add_argument("--outer", choices=["flat", "dome"], default="dome")
    ap.add_argument("--inner", choices=["flat", "comfort"], default="comfort")
    ap.add_argument("--edge-thickness", type=float, default=1.2)
    ap.add_argument("--alloy", choices=list(ALLOYS), default="14k_yellow")
    ap.add_argument("--target-gram", type=float, help="kalınlığı bu gramaja göre otomatik ayarla")
    ap.add_argument("--out", default="output")
    ap.add_argument("--name")
    ap.add_argument("--prepare", action="store_true", help="büzülme payı + tabla dosyalarını da üret")


def _band_params(a) -> BandParams:
    return BandParams(inner_diameter=parse_size(a.size), width=a.width, thickness=a.thickness,
                      outer=a.outer, inner=a.inner,
                      edge_thickness=min(a.edge_thickness, a.thickness))


def _fit_thickness(build, p: BandParams, target_g: float, alloy: str):
    """Hedef gramaja ulaşmak için gövde kalınlığını ikiye bölme ile bul."""
    target_v = volume_for_target_weight(target_g, alloy)
    ratio = p.edge_thickness / p.thickness
    lo, hi = 0.8, 6.0
    for _ in range(40):
        mid = (lo + hi) / 2
        p.thickness, p.edge_thickness = mid, mid * ratio
        if build(p).volume() < target_v:
            lo = mid
        else:
            hi = mid
    p.thickness, p.edge_thickness = hi, hi * ratio
    return p


def _emit(name, ring_tm, out, alloy, extra_layers=None, params=None, prepare=False):
    out = Path(out)
    save_stl(ring_tm, out / f"{name}.stl")
    layers = {name: ring_tm}
    layers.update(extra_layers or {})
    save_3dm(layers, out / f"{name}.3dm", notes=json.dumps(params or {}, ensure_ascii=False))
    rep = analyze(ring_tm, name=name, alloys=[alloy, "18k_yellow", "22k", "silver925", "pt950"])
    print(rep.to_text())
    if params:
        (out / f"{name}.params.json").write_text(json.dumps(params, indent=2, ensure_ascii=False))
    print(f"\nTasarım: {out / (name + '.stl')}  |  {out / (name + '.3dm')}")
    if prepare:
        s = prepare_job([(name, ring_tm)], out / f"{name}_waxjet", alloy=alloy)
        print(f"WaxJet tablası: {out / (name + '_waxjet')}  (büzülme %{s['shrink_pct']})")


def cmd_band(a):
    p = _band_params(a)
    if a.target_gram:
        p = _fit_thickness(band, p, a.target_gram, a.alloy)
    tm = manifold_to_trimesh(band(p))
    name = a.name or f"alyans_d{p.inner_diameter:.2f}_w{p.width}"
    _emit(name, tm, a.out, a.alloy, params=p.to_dict(), prepare=a.prepare)


def cmd_solitaire(a):
    bp = _band_params(a)
    d = a.stone_mm if a.stone_mm else RoundBrilliant.from_carat(a.ct).diameter
    sp = SolitaireParams(band=bp, stone_diameter=round(d, 3), head=a.head, prongs=a.prongs,
                         prong_diameter=a.prong_diameter, seat_height=a.seat_height)
    if a.target_gram:
        def build(p):
            sp.band = p
            return solitaire(sp)[0]
        sp.band = _fit_thickness(build, bp, a.target_gram, a.alloy)
    ring, stone = solitaire(sp)
    name = a.name or f"tektas_{sp.head}_{d:.2f}mm_d{bp.inner_diameter:.2f}"
    print(f"Taş: Ø{d:.2f} mm ≈ {RoundBrilliant(d).carat:.2f} ct (yalnızca referans katmanı, basılmaz)")
    _emit(name, manifold_to_trimesh(ring), a.out, a.alloy,
          extra_layers={"TAS_REFERANS": manifold_to_trimesh(stone)},
          params=sp.to_dict(), prepare=a.prepare)


def cmd_analyze(a):
    for f in a.files:
        m = load_mesh(f)
        if a.scale != 1.0:
            m.apply_scale(a.scale)
        rep = analyze(m, name=Path(f).name, alloys=a.alloys or None)
        print(rep.to_text())
        print()


def cmd_prepare(a):
    items = [(Path(f).stem, load_mesh(f)) for f in a.files]
    s = prepare_job(items, a.out, alloy=a.alloy, shrink_pct=a.shrink, orientation=a.orient,
                    copies=a.copies, do_repair=not a.no_repair)
    print(s["text"])
    print(f"\nÇıktılar: {a.out}/ (tek tek STL'ler, tabla_waxjet400.stl, tabla_waxjet400.3dm, rapor.json)")


def cmd_preview(a):
    from .preview import render_png
    for f in a.files:
        out = Path(f).with_suffix(".png")
        render_png(load_mesh(f), out, title=Path(f).name)
        print(out)


def cmd_sizes(a):
    print(f"{'TR':>4} {'ISO çevre':>10} {'iç çap mm':>10} {'US':>6}")
    for r in size_chart():
        print(f"{r['tr']:>4} {r['iso_cevre_mm']:>10} {r['ic_cap_mm']:>10} {r['us']:>6}")


def cmd_printer(a):
    print(json.dumps(DEFAULT_PRINTER.to_dict(), indent=2, ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="waxjet_studio", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("band", help="alyans")
    _band_args(b)
    b.set_defaults(fn=cmd_band)

    s = sub.add_parser("solitaire", help="tek taş")
    _band_args(s)
    g = s.add_mutually_exclusive_group()
    g.add_argument("--ct", type=float, default=0.5, help="pırlanta karatı")
    g.add_argument("--stone-mm", type=float, help="taş çapı (mm)")
    s.add_argument("--head", choices=["prong", "bezel"], default="prong")
    s.add_argument("--prongs", type=int, default=4)
    s.add_argument("--prong-diameter", type=float, default=1.0)
    s.add_argument("--seat-height", type=float, default=2.0)
    s.set_defaults(fn=cmd_solitaire)

    an = sub.add_parser("analyze", help="model analizi")
    an.add_argument("files", nargs="+")
    an.add_argument("--alloys", nargs="*", choices=list(ALLOYS))
    an.add_argument("--scale", type=float, default=1.0, help="inç modeller için 25.4")
    an.set_defaults(fn=cmd_analyze)

    pr = sub.add_parser("prepare", help="WaxJet 400 tablası hazırla")
    pr.add_argument("files", nargs="+")
    pr.add_argument("--alloy", choices=list(ALLOYS), default="14k_yellow")
    pr.add_argument("--shrink", type=float, help="büzülme payı %% (varsayılan alaşıma göre)")
    pr.add_argument("--orient", choices=["flat", "upright", "tall"], default="flat")
    pr.add_argument("--copies", type=int, default=1)
    pr.add_argument("--no-repair", action="store_true")
    pr.add_argument("--out", default="output/tabla")
    pr.set_defaults(fn=cmd_prepare)

    pv = sub.add_parser("preview", help="PNG önizleme")
    pv.add_argument("files", nargs="+")
    pv.set_defaults(fn=cmd_preview)

    sub.add_parser("sizes").set_defaults(fn=cmd_sizes)
    sub.add_parser("printer").set_defaults(fn=cmd_printer)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
