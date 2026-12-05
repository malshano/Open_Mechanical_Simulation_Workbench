"""Writes the three STEP files of the heat-conduction benchmarks (stand-ins for the CAD files a user brings from a CAD program).
The benchmarks then import them through the window's import dialog; nothing else is made here.

    python benchmarks/ui/cad_make.py
"""
from pathlib import Path

import gmsh

OUT = Path(__file__).resolve().parent / "cad"
BOXES = {                       # name: (x, y, z) size in mm, lowest corner at the origin
    "slab_100x20x20.step": (100.0, 20.0, 20.0),    # steady slab, with and without convection
    "fin_5x5x50.step": (50.0, 5.0, 5.0),           # straight fin of square section, along x
    "plate_10x20x20.step": (10.0, 20.0, 20.0),     # half of a plate of thickness 20 mm (Heisler), x = 0 is the mid plane
}


def mbb(nx, nz, t=2.0, patch=1.0):
    """The MBB beam, whole: 2 nx mm long (x), t mm thick (y) and nz mm high (z); one cell is 1 mm. The top face is split by a patch of width 2 x `patch` at the
    middle (x = nx), where the load acts, and the bottom face by a patch of width `patch` under each end (the rollers). The window cuts it at the middle plane (x = nx)
    and at the plane half way through the thickness (y = t / 2) with its symmetry planes, which leaves the half MBB beam of the paper, half of its thickness."""
    gmsh.clear()
    box = gmsh.model.occ.addBox(0, 0, 0, 2 * nx, t, nz)
    pts_top = [gmsh.model.occ.addPoint(x, y, nz) for x, y in ((nx - patch, 0), (nx + patch, 0), (nx + patch, t), (nx - patch, t))]
    pts_bot = [[gmsh.model.occ.addPoint(x, y, 0) for x, y in ((x0, 0), (x0 + patch, 0), (x0 + patch, t), (x0, t))] for x0 in (0, 2 * nx - patch)]
    surfaces = []
    for pts in [pts_top] + pts_bot:
        lines = [gmsh.model.occ.addLine(pts[i], pts[(i + 1) % 4]) for i in range(4)]
        surfaces.append((2, gmsh.model.occ.addPlaneSurface([gmsh.model.occ.addCurveLoop(lines)])))
    gmsh.model.occ.fragment([(3, box)], surfaces)
    gmsh.model.occ.synchronize()


CAVITIES = ((17, 4), (36, 9), (78, 20), (78, 10), (98, 25))     # (side L, depth) in mm: the first three give Rayleigh numbers about 1e3, 1e4, 1e5 for a temperature difference of about 2 K in air; (78, 10) is the thinner and (98, 25) the larger cavity of the Ra 1e5 checks


def cavity(L=50.0, depth=10.0, plate=3.0):
    """A differentially heated square cavity as the electronics-cooling study can take it: the air between two copper plates (x: the hot plate -plate..0, the air 0..L, the cold
    plate L..L+plate), L high (z) and `depth` deep (y). Three solids that touch (the window fragments them, so the faces are shared)."""
    gmsh.clear()
    gmsh.model.occ.addBox(-plate, 0, 0, plate, depth, L)
    gmsh.model.occ.addBox(0, 0, 0, L, depth, L)
    gmsh.model.occ.addBox(L, 0, 0, plate, depth, L)
    gmsh.model.occ.synchronize()


def main():
    OUT.mkdir(exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    for nx, nz in ((60, 20), (150, 50), (300, 100)):
        mbb(nx, nz)
        gmsh.write(str(OUT / f"mbb_{nx}x{nz}.step"))
        print("wrote", OUT / f"mbb_{nx}x{nz}.step")
    for L, depth in CAVITIES:
        name = f"cavity_L{L}.step" if (L, depth) in CAVITIES[:3] else f"cavity_L{L}_d{depth}.step"
        cavity(float(L), float(depth))
        gmsh.write(str(OUT / name))
        print("wrote", OUT / name)
    for name, (x, y, z) in BOXES.items():
        gmsh.clear()
        gmsh.model.occ.addBox(0, 0, 0, x, y, z)
        gmsh.model.occ.synchronize()
        gmsh.write(str(OUT / name))
        print("wrote", OUT / name)
    gmsh.finalize()


if __name__ == "__main__":
    main()
