"""One frictionless-support condition on several faces that meet at an edge (the three symmetry planes of a quarter model chosen as one support).
A node on the edge between two of the faces has to be held along both normals; the solver once used one normal averaged over the faces, a diagonal,
which left the edge nodes free to slide and made the stress at a hole in a quarter plate 18 to 20 per cent too high (found by the literature benchmark
of the plate with a hole, docs/benchmarks/static_structural.md)."""
import numpy as np

from simwb.solvers import static_fem


def _block(L=0.06, b=0.02, h=0.01):
    import test_pipeline as tp

    m = tp._beam_mesh(L, b, h, 6, 2, 2)
    c = m["nodes"][m["tris"]].mean(1)
    surf = m["tri_surf"].copy()
    surf[(surf == 2) & (c[:, 1] < 1e-9)] = 4          # the face y = 0
    surf[(surf == 2) & (c[:, 2] < 1e-9)] = 5          # the face z = 0
    m["tri_surf"] = surf.astype(np.int32)
    return m


def test_three_symmetry_faces_in_one_condition_equal_three_conditions_and_the_exact_tension():
    L, b, h, E, nu, F = 0.06, 0.02, 0.01, 210e9, 0.3, 4000.0
    props = {1: {"E": E, "nu": nu, "rho": 7850.0, "yield": 250e6, "name": "block"}}
    pull = {"name": "pull", "type": "force", "faces": [3], "params": {"fx_N": F, "fy_N": 0, "fz_N": 0}}
    one = [{"name": "sym", "type": "frictionless_support", "faces": [1, 4, 5]}, pull]
    three = [{"name": f"s{f}", "type": "frictionless_support", "faces": [f]} for f in (1, 4, 5)] + [pull]
    r1 = static_fem.solve(_block(), props, one, log=lambda *a: None)["report"]
    r3 = static_fem.solve(_block(), props, three, log=lambda *a: None)["report"]
    exact = F * L / (E * b * h) * 1e3                   # mm: uniaxial tension, the sides free to contract
    assert abs(r3["max_displacement_mm"] / exact - 1) < 0.01
    assert abs(r1["max_displacement_mm"] / r3["max_displacement_mm"] - 1) < 1e-6
    assert abs(r1["max_von_mises_MPa"] / (F / (b * h) / 1e6) - 1) < 0.01          # a uniform stress, no concentration
