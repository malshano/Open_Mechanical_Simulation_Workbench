"""Writes the STEP files of the benchmark models with Gmsh's OpenCASCADE kernel (the same CAD kernel the workbench itself uses to read
STEP). The benchmarks then IMPORT these files through the window; nothing else about them is prepared outside the interface.

    python benchmarks/ui/make_geometry.py [folder]      (default: benchmarks/ui/cad)

All lengths in mm. Each model sits with its fixed or loaded faces on coordinate planes so a face can be named by where it is:
  cantilever_slender.step  200 x 10 x 10 bar along x, root face at x = 0, tip face at x = 200
  cantilever_stocky.step   60 x 10 x 10 bar (length/depth = 6: the shear deflection is noticeable)
  plate_hole_thin.step     the same with t = 1 mm and a quarter length of 50 mm (t/d = 0.1: closer to plane stress)
  plate_hole.step          quarter of a 150 x 50 x 2 plate with a 10 mm hole (d/w = 0.2): 75 x 25 x 1, hole centre at the origin, loaded on x = 75
  modal bar, plates and cylinder: see MODELS below
"""
import sys
from pathlib import Path

import gmsh

CAD = Path(__file__).resolve().parent / "cad"


def box(name, lx, ly, lz):
    return name, lambda: gmsh.model.occ.addBox(0, 0, 0, lx, ly, lz)


def plate_hole(length=75.0, half_t=1.0):
    """A quarter of the plate with a hole (symmetry about x = 0 and y = 0 through the hole centre, and about the mid-plane z = 0):
    the full plate is 150 x 50 x 2 mm with a 10 mm hole (d/w = 0.2); this model is 75 x 25 x 1 with a quarter hole of radius 5."""
    p = gmsh.model.occ.addBox(0, 0, 0, length, 25, half_t)
    c = gmsh.model.occ.addCylinder(0, 0, -1, 0, 0, 3, 5)
    out, _ = gmsh.model.occ.cut([(3, p)], [(3, c)])
    return out[0][1]


def thick_cylinder():
    a = gmsh.model.occ.addCylinder(0, 0, 0, 0, 0, 40, 20)
    b = gmsh.model.occ.addCylinder(0, 0, -1, 0, 0, 42, 10)
    out, _ = gmsh.model.occ.cut([(3, a)], [(3, b)])
    return out[0][1]


MODELS = dict([
    box("cantilever_slender", 200, 10, 10),
    box("cantilever_stocky", 60, 10, 10),
    ("plate_hole", plate_hole),
    ("plate_hole_thin", lambda: plate_hole(50.0, 0.5)),
    box("beam_modal", 200, 10, 5),
    box("plate_modal", 100, 100, 2),
])


def main(folder=None):
    out = Path(folder) if folder else CAD
    out.mkdir(parents=True, exist_ok=True)
    for name, make in MODELS.items():
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add(name)
        make()
        gmsh.model.occ.synchronize()
        gmsh.write(str(out / f"{name}.step"))
        gmsh.finalize()
        print("wrote", out / f"{name}.step")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
