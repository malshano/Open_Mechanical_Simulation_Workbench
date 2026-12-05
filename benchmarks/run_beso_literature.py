"""beso against the published topology optimisation benchmarks (the same two papers as simwb/topopt/literature.py).

    python benchmarks/run_beso_literature.py mbb 60|150|300 hex|tet [--averaging] [--out DIR]
    python benchmarks/run_beso_literature.py cantilever 48 hex [--averaging] [--out DIR]

mbb: half MBB beam, volume fraction 0.5, filter radius of the paper's Heaviside runs (0.03 x cells), printed compliances 189.14 / 191.49 / 193.24
(Andreassen et al. 2011, Fig. 8). cantilever: the 3D cantilever 48 x 24 x 24, volume fraction 0.12, radius sqrt(3) cells, printed 3993.7 (Ferrari and
Sigmund 2020, Fig. 8; that design has grey material, a beso design has none). beso decides which elements to keep; the design is then solved again
with the paper's own element (4-node square or 8-node cube), stiffness density^3, so the number is comparable with the printed one."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import scipy.sparse as sp

from simwb.solvers.beso import runner
from simwb.solvers.static_fem import _factor_solve
from simwb.topopt import benchmarks, literature as lit

PUBLISHED = {("mbb", 60): (189.14, 1.8, 0.5), ("mbb", 150): (191.49, 4.5, 0.5), ("mbb", 300): (193.24, 9.0, 0.5),
             ("cantilever", 48): (3993.7, 3 ** 0.5, 0.12)}


# ---------------------------------------------------------------------------------------------------------------- the judges (the papers' elements)
def quad_compliance(rho: np.ndarray) -> float:
    """The 88-line code's model (E = rho^3, its load and supports) for a density field nely x nelx, row 0 on top."""
    nely, nelx = rho.shape
    nu = 0.3
    A11 = np.array([[12, 3, -6, -3], [3, 12, 3, 0], [-6, 3, 12, -3], [-3, 0, -3, 12]], float)
    A12 = np.array([[-6, -3, 0, 3], [-3, -6, -3, -6], [0, -3, -6, 3], [3, -6, 3, -6]], float)
    B11 = np.array([[-4, 3, -2, 9], [3, -4, -9, 4], [-2, -9, -4, -3], [9, 4, -3, -4]], float)
    B12 = np.array([[2, -3, 4, -9], [-3, 2, 9, -2], [4, 9, 2, 3], [-9, -2, 3, 2]], float)
    KE = 1 / (1 - nu ** 2) / 24 * (np.block([[A11, A12], [A12.T, A11]]) + nu * np.block([[B11, B12], [B12.T, B11]]))
    rr, cc = np.meshgrid(np.arange(nely), np.arange(nelx), indexing="ij")
    rr, cc = rr.ravel("F"), cc.ravel("F")
    node = lambda r, c: r + c * (nely + 1)                                                   # noqa: E731
    n4 = np.stack([node(rr + 1, cc), node(rr + 1, cc + 1), node(rr, cc + 1), node(rr, cc)], 1)
    edof = np.stack([2 * n4, 2 * n4 + 1], 2).reshape(len(rr), 8)
    ndof = 2 * (nelx + 1) * (nely + 1)
    F = np.zeros(ndof)
    F[1] = -1
    fixed = np.union1d(np.arange(0, 2 * (nely + 1), 2), [ndof - 1])
    return _solve(KE, edof, 1e-9 + rho.ravel("F") ** 3 * (1 - 1e-9), F, fixed)


def hex_compliance(rho: np.ndarray) -> float:
    """The top3D125 cantilever (cubes of side 48 / nelx, sine line load, E = rho^3) for a density field nelx x nely x nelz."""
    nelx, nely, nelz = rho.shape
    hc = 48.0 / nelx
    nid = np.arange((nelx + 1) * (nely + 1) * (nelz + 1)).reshape(nelx + 1, nely + 1, nelz + 1)
    c8 = [nid[:-1, :-1, :-1], nid[1:, :-1, :-1], nid[1:, 1:, :-1], nid[:-1, 1:, :-1], nid[:-1, :-1, 1:], nid[1:, :-1, 1:], nid[1:, 1:, 1:], nid[:-1, 1:, 1:]]
    conn = np.stack([c.ravel() for c in c8], axis=1)
    edof = (3 * conn[:, :, None] + np.arange(3)).reshape(len(conn), 24)
    F = np.zeros(3 * nid.size)
    F[3 * nid[nelx, :, 0] + 2] = -hc * np.sin(np.pi * np.arange(nely + 1) * hc / 24.0)
    fixed = (3 * nid[0].ravel()[:, None] + np.arange(3)).ravel()
    return _solve(lit.ke_hex() * hc, edof, 1e-9 + rho.ravel() ** 3 * (1 - 1e-9), F, fixed)


def _solve(KE, edof, E, F, fixed) -> float:
    n, m = len(F), edof.shape[1]
    K = sp.csr_matrix(((KE.ravel()[None, :] * E[:, None]).ravel(), (np.repeat(edof, m, 1).ravel(), np.tile(edof, (1, m)).ravel())), shape=(n, n))
    free = np.setdiff1d(np.arange(n), fixed)
    U = np.zeros(n)
    U[free] = _factor_solve(K[free][:, free].tocsr(), F[free], lambda *_: None)
    return float(F @ U)


def black_and_white(rho: np.ndarray, fraction: float) -> np.ndarray:
    """The densest cells, exactly the volume fraction, solid; the rest empty."""
    flat = rho.ravel()
    out = np.zeros(flat.size)
    out[np.argsort(-flat, kind="stable")[: int(round(fraction * flat.size))]] = 1.0
    return out.reshape(rho.shape)


# ---------------------------------------------------------------------------------------------------------------- the CalculiX models
def _deck(nodes, elements, etype, fixed, loads) -> str:
    """fixed: [(node, dof 1..3)]; loads: [(node, dof, value)]; unit material, nu 0.3."""
    out = ["*NODE, NSET=Nall"] + [f"{i + 1}, {x:.10g}, {y:.10g}, {z:.10g}" for i, (x, y, z) in enumerate(nodes)]
    out.append(f"*ELEMENT, TYPE={etype}, ELSET=Eall")
    out += [", ".join(str(v) for v in [e + 1] + [int(n) + 1 for n in el]) for e, el in enumerate(elements)]
    out += ["*MATERIAL, NAME=unit", "*ELASTIC", "1.0, 0.3", "*SOLID SECTION, ELSET=Eall, MATERIAL=unit", "*STEP", "*STATIC", "*BOUNDARY"]
    out += [f"{n + 1}, {d}, {d}" for n, d in fixed]
    out += ["*CLOAD"] + [f"{n + 1}, {d}, {v:.12g}" for n, d, v in loads]
    out += ["*EL FILE", "S", "*END STEP", ""]
    return "\n".join(out)


def _grid_hex(nx, ny, nz, lx, ly, lz):
    """nodes (x, y, z) and 8-node cubes, element index (i * ny + j) * nz + k"""
    xs, ys, zs = np.linspace(0, lx, nx + 1), np.linspace(0, ly, ny + 1), np.linspace(0, lz, nz + 1)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    nodes = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    nid = np.arange(len(nodes)).reshape(nx + 1, ny + 1, nz + 1)
    c8 = [nid[:-1, :-1, :-1], nid[1:, :-1, :-1], nid[1:, 1:, :-1], nid[:-1, 1:, :-1], nid[:-1, :-1, 1:], nid[1:, :-1, 1:], nid[1:, 1:, 1:], nid[:-1, 1:, 1:]]
    return nodes, np.stack([c.ravel() for c in c8], 1), nid


def mbb_model(nx: int, element: str):
    """The half MBB beam as a slab one cell thick. Returns (deck, number of elements, to_cells(solid) -> nely x nelx densities, row 0 on top)."""
    ny = nx // 3
    nodes, cubes, nid = _grid_hex(nx, 1, ny, nx, 1.0, ny)
    if element == "hex":
        elements, etype = cubes, "C3D8I"
        col, up = np.repeat(np.arange(nx), ny), np.tile(np.arange(ny), nx)
        volume = np.ones(len(elements))
    else:                                                    # (the tetrahedron slab the workbench's own benchmark uses)
        mesh = benchmarks.box_mesh(float(nx), 1.0, float(ny), nx, 1, ny)
        nodes, elements, etype = mesh["nodes"], mesh["tets"].copy(), "C3D4"
        d = np.linalg.det(nodes[elements][:, 1:] - nodes[elements][:, :1])
        elements[d < 0] = elements[d < 0][:, [0, 2, 1, 3]]
        cen = nodes[elements].mean(1)
        col, up = cen[:, 0].astype(int), cen[:, 2].astype(int)
        volume = np.abs(d) / 6.0
    at = lambda x, z: np.flatnonzero((np.abs(nodes[:, 0] - x) < 1e-9) & (np.abs(nodes[:, 2] - z) < 1e-9))      # noqa: E731
    left = np.flatnonzero(np.abs(nodes[:, 0]) < 1e-9)
    corner = at(nx, 0)
    fixed = [(n, 1) for n in left] + [(n, 3) for n in corner] + [(corner[0], 2)]
    top = at(0, ny)
    loads = [(n, 3, -1.0 / len(top)) for n in top]

    def to_cells(solid):
        k = (ny - 1 - up) * nx + col
        return (np.bincount(k, solid * volume, nx * ny) / np.bincount(k, volume, nx * ny)).reshape(ny, nx)
    return _deck(nodes, elements, etype, fixed, loads), len(elements), to_cells


def cantilever_model(nx: int):
    ny = nz = nx // 2
    nodes, cubes, nid = _grid_hex(nx, ny, nz, 48.0, 24.0, 24.0)
    hc = 48.0 / nx
    fixed = [(n, d) for n in nid[0].ravel() for d in (1, 2, 3)]
    loads = [(n, 3, v) for n, v in zip(nid[nx, :, 0], -hc * np.sin(np.pi * np.arange(ny + 1) * hc / 24.0)) if abs(v) > 1e-12]
    return _deck(nodes, cubes, "C3D8I", fixed, loads), len(cubes), lambda solid: solid.astype(float).reshape(nx, ny, nz)


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", choices=["mbb", "cantilever"])
    ap.add_argument("nx", type=int)
    ap.add_argument("element", choices=["hex", "tet"])
    ap.add_argument("--averaging", action="store_true", help="average each element's sensitivity with the last iteration's (beso's default: off)")
    ap.add_argument("--out", default="beso_literature_results")
    a = ap.parse_args(argv)
    published, radius, fraction = PUBLISHED[(a.case, a.nx)]
    if a.case == "mbb":
        deck, n, to_cells = mbb_model(a.nx, a.element)
        judge = quad_compliance
    else:
        assert a.element == "hex", "the cantilever benchmark is run with cubes"
        deck, n, to_cells = cantilever_model(a.nx)
        judge = hex_compliance
    name = f"{a.case}{a.nx}_{a.element}{'_avg' if a.averaging else ''}"
    out = Path(a.out).resolve()
    res = runner.run(out / name, deck, n, 1.0, 0.3, fraction, radius, averaging=a.averaging)
    cells = to_cells(res["solid"])
    row = {"name": name, "published": published, "radius": radius, "elements": n, "iterations": res["iterations"], "seconds": res["seconds"],
           "volume": float(cells.mean()), "compliance": judge(cells), "compliance_bw": judge(black_and_white(cells, fraction))}
    np.save(out / f"{name}.npy", cells)
    (out / f"{name}.json").write_text(json.dumps(row, indent=1))
    print(json.dumps(row))
    return row


if __name__ == "__main__":
    main()
