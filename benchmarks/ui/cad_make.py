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


def main():
    OUT.mkdir(exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    for name, (x, y, z) in BOXES.items():
        gmsh.clear()
        gmsh.model.occ.addBox(0, 0, 0, x, y, z)
        gmsh.model.occ.synchronize()
        gmsh.write(str(OUT / name))
        print("wrote", OUT / name)
    gmsh.finalize()


if __name__ == "__main__":
    main()
