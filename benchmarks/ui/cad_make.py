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


def mbb(nx, nz, t=1.0, patch=1.0):
    """The half MBB beam: x along the beam (0 = the mid-span plane), y the thickness t, z the height; the top face is split by a patch of width `patch` at x = 0
    (where the load acts) and the bottom face by one at x = nx (the roller under the support). Lengths in mm; one cell is 1 mm."""
    gmsh.clear()
    box = gmsh.model.occ.addBox(0, 0, 0, nx, t, nz)
    pts_top = [gmsh.model.occ.addPoint(x, y, nz) for x, y in ((0, 0), (patch, 0), (patch, t), (0, t))]
    pts_bot = [gmsh.model.occ.addPoint(x, y, 0) for x, y in ((nx - patch, 0), (nx, 0), (nx, t), (nx - patch, t))]
    surfaces = []
    for pts in (pts_top, pts_bot):
        lines = [gmsh.model.occ.addLine(pts[i], pts[(i + 1) % 4]) for i in range(4)]
        surfaces.append((2, gmsh.model.occ.addPlaneSurface([gmsh.model.occ.addCurveLoop(lines)])))
    gmsh.model.occ.fragment([(3, box)], surfaces)
    gmsh.model.occ.synchronize()


def main():
    OUT.mkdir(exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    for nx, nz in ((60, 20), (150, 50), (300, 100)):
        mbb(nx, nz)
        gmsh.write(str(OUT / f"mbb_{nx}x{nz}.step"))
        print("wrote", OUT / f"mbb_{nx}x{nz}.step")
    for name, (x, y, z) in BOXES.items():
        gmsh.clear()
        gmsh.model.occ.addBox(0, 0, 0, x, y, z)
        gmsh.model.occ.synchronize()
        gmsh.write(str(OUT / name))
        print("wrote", OUT / name)
    gmsh.finalize()


if __name__ == "__main__":
    main()
