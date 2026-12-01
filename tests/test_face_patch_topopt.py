"""The motivating case: topology optimisation of a PLAIN block that has no face for the load or the support. The patches are drawn on it (a load patch on the top, a
support patch at the bottom edge), the conditions go on them, and the compliance must agree with the bundled benchmark whose STEP file has the same patches already
in it (bench_mbb_beam_60x20.step: the half MBB beam of Andreassen et al. 2011, 120 x 2 x 20 mm cut by two symmetry planes). Takes about 6 minutes (two optimisations):
runs when SIMWB_RUN_SLOW=1; the result of the last run is in benchmarks/results/face_patch_topopt.json."""
import importlib
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
TOL = 0.02                       # the two compliances agree within 2 % (the meshes differ a little where the patch edges cut the faces)

pytestmark = pytest.mark.skipif(os.environ.get("SIMWB_RUN_SLOW") != "1", reason="about 6 minutes: set SIMWB_RUN_SLOW=1")


def wait(job, timeout=1800):
    assert job.wait(timeout) and job.status == "done", (job.error, job.log[-5:])
    return job.result


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import simwb.project as mod

    importlib.reload(mod)
    return mod


def plain_beam(tmp_path):
    import gmsh

    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("b")
    gmsh.model.occ.addBox(0, 0, 0, 120, 2, 20)
    gmsh.model.occ.synchronize()
    p = tmp_path / "plain_beam.step"
    gmsh.write(str(p))
    gmsh.finalize()
    return p


def test_the_plain_block_with_drawn_patches_agrees_with_the_benchmark_that_has_them_in_its_file(P, tmp_path):
    from simwb import benchmark_examples as BE

    # --- the benchmark with its ready-made patches
    ref = P.create_project("Reference", "topology_optimization", str(tmp_path / "ref"))
    wait(ref.import_step(EXAMPLES / "bench_mbb_beam_60x20.step"))
    wait(ref.generate_mesh())
    ref_sum = wait(ref.solve())
    ref_c = 2.0 * ref_sum["topopt"]["compliance"]
    n_ref = ref.data["mesh"]["stats"]["cells"]

    # --- the plain block: the same set-up, but the load and the support are drawn
    pr = P.create_project("Drawn", "topology_optimization", str(tmp_path / "drawn"))
    wait(pr.import_step(plain_beam(tmp_path)))
    assert len(pr.faces()) == 6
    wait(pr.add_patch("rectangle", at=[30, 1, 20], normal=[0, 0, 1], center=[60, 1, 20], size=[2, 2], name="Load"))                 # (2 x 2 mm in the middle of the top, as in the file)
    wait(pr.add_patch("rectangle", at=[30, 1, 0], normal=[0, 0, -1], center=[119.5, 1, 0], size=[1, 2], name="Roller"))             # (1 x 2 mm at the bottom of the far end)
    wait(pr.add_symmetry(axis="x", pos_mm=60.0, keep="+", name="Symmetry plane: middle of the beam"))
    wait(pr.add_symmetry(axis="y", pos_mm=1.0, keep="+", name="Symmetry plane: middle of the thickness"))
    preset = BE.PRESETS["bench_mbb_beam_60x20.step"]
    pr.set_body(next(b["id"] for b in pr.bodies() if b["role"] == "solid"), material=preset["bodies"][0]["material"])
    pr.set_settings(**preset["settings"])
    pr.set_mesh(**preset["mesh"])
    load = pr.patches()[0]["faces"]
    roller = pr.patches()[1]["faces"]
    assert load and roller
    pr.add_bc("Load at the middle", "force", load, {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -1000.0})
    pr.add_bc("Roller under the end", "frictionless_support", roller)
    wait(pr.generate_mesh())
    s = wait(pr.solve())
    c = 2.0 * s["topopt"]["compliance"]
    err = c / ref_c - 1.0
    out = {"reference_file": "bench_mbb_beam_60x20.step", "reference_compliance": ref_c, "drawn_compliance": c, "difference_percent": 100 * err,
           "published_andreassen_2011": 189.14, "drawn_vs_published_percent": 100 * (c / 189.14 - 1.0), "reference_vs_published_percent": 100 * (ref_c / 189.14 - 1.0),
           "tolerance_percent": 100 * TOL, "cells_reference": n_ref, "cells_drawn": pr.data["mesh"]["stats"]["cells"],
           "stiffness_kept_reference": ref_sum["topopt"]["stiffness_kept"], "stiffness_kept_drawn": s["topopt"]["stiffness_kept"],
           "load_patch_area_mm2_after_cut": pr.patches()[0]["area_mm2"], "roller_patch_area_mm2_after_cut": pr.patches()[1]["area_mm2"]}
    (ROOT / "benchmarks" / "results" / "face_patch_topopt.json").write_text(json.dumps(out, indent=1))
    assert abs(err) < TOL, out
