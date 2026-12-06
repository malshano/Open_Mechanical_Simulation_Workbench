"""Reference runs that isolate the loading effect in the topology optimisation benchmark: the repo's port of the 88-line code (simwb/topopt/literature.py, which reproduces all nine
printed compliances of Andreassen et al. 2011) with the point load and the point roller replaced by a patch load and a patch roller of one cell, as the window's model has them.

    python benchmarks/ui/ref_topopt_patch.py        writes benchmarks/results/topopt_reference_patch.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from simwb.topopt.literature import top88  # noqa: E402

CASES = [(60, 20, 3.2), (60, 20, 1.8), (150, 50, 4.5)]          # cells and filter radius (cells): the runs of the window and the paper's radii


def main():
    out = []
    for nx, ny, r in CASES:
        row = dict(nx=nx, ny=ny, radius_cells=r)
        for name, kw in (("point", {}), ("patch", dict(load_cells=1, support_cells=1))):
            solid = top88(nx, ny, 0.999999, 3.0, 1.01, 2, maxit=1, **kw)["c"]
            heav = top88(nx, ny, 0.5, 3.0, r, 3, **kw)
            row[name] = dict(solid_compliance=solid, heaviside_compliance=heav["c"], ratio=heav["c"] / solid, iterations=heav["iterations"])
            print(nx, ny, r, name, row[name], flush=True)
        out.append(row)
    (ROOT / "benchmarks" / "results" / "topopt_reference_patch.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
