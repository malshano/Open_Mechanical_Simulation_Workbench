"""Writes the STEP files of the external-aerodynamics benchmarks (stand-ins for the CAD files a user brings from a CAD program). The benchmarks then import
them through the window's import dialog; nothing else is made here. Millimetres.

    python benchmarks/ui/cad_make_aero.py

  flat_plate_1000x500.step   sharp flat plate along x: 1000 mm long, 500 mm wide (y), 4 mm thick with 50 mm wedges at both ends (half angle 2.3 degrees), as in
                             benchmarks/mesh_benchmark.py, so Blasius applies within a percent or two
  cylinder_d10_span100.step   circular cylinder, diameter 10 mm, axis along y, 100 mm long (the span), centred on the origin
  naca0012_c1000_span50.step  NACA 0012 airfoil, chord 1000 mm, closed trailing edge (the 4-digit formula with the last coefficient -0.1036), 50 mm span (y)
"""
import math
from pathlib import Path

import gmsh

OUT = Path(__file__).resolve().parent / "cad"


def flat_plate(L=1000.0, B=500.0, h=2.0, w=50.0):
    xz = [(0, 0), (w, h), (L - w, h), (L, 0), (L - w, -h), (w, -h)]
    occ = gmsh.model.occ
    pts = [occ.addPoint(x, -B / 2, z) for x, z in xz]
    lines = [occ.addLine(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    s = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    occ.extrude([(2, s)], 0, B, 0)


def cylinder(D=10.0, span=100.0):
    gmsh.model.occ.addCylinder(0, -span / 2, 0, 0, span, 0, D / 2)


def naca0012(c=1000.0, span=50.0, n=150):
    def yt(x):                                   # half thickness for x in 0..1 (closed trailing edge: -0.1036)
        return 0.6 * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)
    xs = [(1 - math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]          # cosine spacing, 0..1
    upper = [(x * c, yt(x) * c) for x in xs]
    lower = [(x * c, -yt(x) * c) for x in xs[1:-1]]
    pts_xy = upper[::-1][:-1] + [(0.0, 0.0)] + lower                          # trailing edge (upper) -> leading edge -> lower side
    occ = gmsh.model.occ
    ids = [occ.addPoint(x, -span / 2, z) for x, z in pts_xy]
    # upper side and lower side as two splines meeting at the leading edge and at the (closed) trailing edge
    n_up = len(upper) - 1
    s_up = occ.addSpline(ids[: n_up + 1])                                    # trailing edge .. leading edge
    s_lo = occ.addSpline(ids[n_up:] + [ids[0]])                           # leading edge .. trailing edge
    s = occ.addPlaneSurface([occ.addCurveLoop([s_up, s_lo])])
    occ.extrude([(2, s)], 0, span, 0)


def main():
    OUT.mkdir(exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    for name, fn in (("flat_plate_1000x500.step", flat_plate), ("cylinder_d10_span100.step", cylinder), ("naca0012_c1000_span50.step", naca0012)):
        gmsh.clear()
        fn()
        gmsh.model.occ.synchronize()
        gmsh.write(str(OUT / name))
        print("wrote", OUT / name)
    gmsh.finalize()


if __name__ == "__main__":
    main()
