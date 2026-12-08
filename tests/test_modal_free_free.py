"""Free-free modes on fine meshes (issue #66). The solve of the nearly singular K - sigma M carries round-off along the six rigid-body motions;
the eigen-solver lost accuracy with it, and a free steel bar 200 x 10 x 5 mm was refused ("eigen-solution is inaccurate") above about 8,000 cells.
The rigid-body motions are now taken out of the eigen-problem."""
import math

import numpy as np
import pytest

import test_pipeline as tp
from simwb.results import boundary_from_tets
from simwb.solvers import modal_fem

E, NU, RHO = 210e9, 0.3, 7850.0
STEEL = {1: {"E": E, "nu": NU, "rho": RHO}}
quiet = lambda *a: None  # noqa: E731


def _bar(nx, ny, nz):
    return tp._beam_mesh(0.2, 0.01, 0.005, nx, ny, nz)


def _bending(beta_l, depth):
    """Euler-Bernoulli frequency [Hz] of the 200 mm bar bending in the direction of `depth`."""
    return beta_l ** 2 / (2 * math.pi * 0.2 ** 2) * math.sqrt(E * depth ** 2 / 12 / RHO)


def _mirror(name, face):
    return {"name": name, "type": "symmetry", "faces": [face], "params": {}}


def test_fine_free_bar_solves_and_matches_beam_theory():
    pytest.importorskip("pypardiso")  # (above the size limit of the SuperLU fallback)
    r = modal_fem.solve(_bar(120, 6, 4), STEEL, [], n_modes=4, log=quiet)  # 17,280 cells, 84,591 unknowns
    rep = r["report"]
    assert rep["n_rigid_body_modes"] == 6 and len(rep["modes"]) == 4
    assert max(m["frequency_Hz"] for m in r["modes"] if m["rigid_body"]) < 0.1
    assert rep["max_relative_residual"] < 1e-6
    f = [m["frequency_Hz"] for m in rep["modes"]]
    # first bending (thin direction), first bending (wide direction), second bending (thin): shear lowers them a little
    for got, ref in zip(f, (_bending(4.73004074, 0.005), _bending(4.73004074, 0.01), _bending(7.85320462, 0.005))):
        assert -0.012 < got / ref - 1 < 0.0


def test_free_bar_accuracy_does_not_depend_on_the_mesh():
    first = []
    for dims in ((40, 3, 2), (60, 4, 2), (80, 4, 3)):
        rep = modal_fem.solve(_bar(*dims), STEEL, [], n_modes=6, log=quiet)["report"]
        assert rep["max_relative_residual"] < 1e-7 and rep["n_rigid_body_modes"] == 6
        first.append(rep["first_frequency_Hz"])
    assert first[0] > first[1] > first[2]  # a finer displacement mesh can only soften
    assert abs(first[1] / first[2] - 1) < 2e-3


def test_rigid_body_motions_left_by_the_supports():
    m = tp._beam_mesh(0.06, 0.02, 0.01, 6, 2, 2)
    p10, t10, _ = modal_fem.quadratic_mesh(m["nodes"], m["tets"].astype(np.int64))
    n = len(p10)
    free = np.ones(3 * n, bool)
    assert modal_fem.rigid_body_modes(p10, t10, free).shape == (3 * n, 6)
    left = []
    for ax in range(3):  # one, two, three mirror planes
        free[3 * np.where(p10[:, ax] < 1e-12)[0] + ax] = False
        left.append(modal_fem.rigid_body_modes(p10, t10, free).shape[1])
    assert left == [3, 1, 0]


def test_one_mirror_plane_returns_the_modes_asked_for():
    rep = modal_fem.solve(_bar(40, 3, 2), STEEL, [_mirror("s", 1)], n_modes=5, log=quiet)["report"]
    assert rep["n_rigid_body_modes"] == 3 and len(rep["modes"]) == 5 and rep["max_relative_residual"] < 1e-6


def _two_boxes(offset):
    """Two equal boxes, the second one moved by `offset`; nodes at the same place are shared."""
    base = tp._beam_mesh(0.02, 0.01, 0.01, 4, 2, 2)
    p = np.vstack([base["nodes"], base["nodes"] + offset])
    t = np.vstack([base["tets"], base["tets"] + len(base["nodes"])])
    _, first, inv = np.unique(np.round(p / 1e-7).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    p, t = p[first], inv.ravel()[t]
    tris, _ = boundary_from_tets(t)
    surf = np.where(p[tris].mean(1)[:, 0] < 1e-9, 1, 2).astype(np.int32)
    return {"nodes": p, "tets": t, "tet_vol": np.ones(len(t), np.int32), "tris": tris, "tri_surf": surf}


@pytest.mark.parametrize("faces, left, says", [
    ([], 6, "free-free modes"), ([1], 3, "as a rigid body in 3 ways"), ([1, 4], 1, "as a rigid body in 1 way."),
    ([1, 4, 5], 0, "stop every rigid-body motion")])
def test_the_warning_says_how_the_part_can_still_move(faces, left, says):
    from test_frictionless_faces import _block  # faces 1, 4, 5: the planes x = 0, y = 0, z = 0

    rep = modal_fem.solve(_block(), STEEL, [_mirror(f"m{f}", f) for f in faces], n_modes=3, log=quiet)["report"]
    assert rep["n_rigid_body_modes"] == left and len(rep["modes"]) == 3
    text = " ".join(w for w in rep["warnings"] if w.startswith("No fixed support"))
    assert says in text
    assert ("free-free" in text or "floating" in text) == (not faces) and "first six" not in text


@pytest.mark.parametrize("offset", [[0.02, 0.01, 0], [0.02, 0.01, 0.01], [0.0, 0.05, 0]])  # edge, point, apart
@pytest.mark.parametrize("n_modes", [1, 4])
def test_loose_parts_on_a_mirror_plane_are_refused(offset, n_modes):
    with pytest.raises(ValueError, match="a connected model has 3 with these mirror planes"):
        modal_fem.solve(_two_boxes(offset), STEEL, [_mirror("s", 1)], n_modes=n_modes, log=quiet)


def test_very_slender_part_that_cannot_be_solved_says_why():
    m = tp._beam_mesh(1.0, 0.001, 0.001, 600, 2, 2)  # 1000 : 1 (small enough for the solver without PARDISO)
    clamp = {"name": "c", "type": "fixed_support", "faces": [1], "params": {}}
    with pytest.raises(RuntimeError, match="very slender or thin"):
        modal_fem.solve(m, STEEL, [clamp], n_modes=4, log=quiet)


def test_parts_that_are_not_connected_are_still_refused():
    clamp = {"name": "c", "type": "fixed_support", "faces": [1], "params": {}}
    for offset, n in (([0.05, 0, 0], 12), ([0.02, 0.01, 0], 7)):  # apart; joined along one edge only (a hinge)
        with pytest.raises(ValueError, match=f"{n} rigid-body modes"):
            modal_fem.solve(_two_boxes(offset), STEEL, [], n_modes=4, log=quiet)
        with pytest.raises(ValueError, match="not connected to the fixed supports"):
            modal_fem.solve(_two_boxes(offset), STEEL, [clamp], n_modes=4, log=quiet)
    assert modal_fem.solve(_two_boxes([0.02, 0, 0]), STEEL, [], n_modes=4, log=quiet)["report"]["n_rigid_body_modes"] == 6
