"""The motivating case: topology optimisation of a PLAIN block that has no face for the load or the support. The patches are drawn on it (a load patch on the top, a
support patch at the bottom edge), the conditions go on them, and the compliance must agree with the bundled benchmark whose STEP file has the same patches already
in it (bench_mbb_beam_60x20.step: the half MBB beam of Andreassen et al. 2011, 120 x 2 x 20 mm cut by two symmetry planes).

The mesher is threaded and does not make the same mesh twice, so the comparison is repeated (SIMWB_SLOW_REPEATS, default 5) and the spread is written down.
Takes about 30 s a repeat: runs when SIMWB_RUN_SLOW=1; the result of the last run is in benchmarks/results/face_patch_topopt.json."""
import importlib
import json
import os
import statistics
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
TOL = 0.01                       # every repeat: the two compliances agree within 1 %
REPEATS = int(os.environ.get("SIMWB_SLOW_REPEATS", "5"))

pytestmark = pytest.mark.skipif(os.environ.get("SIMWB_RUN_SLOW") != "1", reason="a few minutes: set SIMWB_RUN_SLOW=1")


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


def one_run(P, tmp_path, k):
    from simwb import benchmark_examples as BE

    ref = P.create_project(f"Reference {k}", "topology_optimization", str(tmp_path / f"ref{k}"))          # (the benchmark with its ready-made patches)
    wait(ref.import_step(EXAMPLES / "bench_mbb_beam_60x20.step"))
    wait(ref.generate_mesh())
    ref_sum = wait(ref.solve())
    ref_c = 2.0 * ref_sum["topopt"]["compliance"]

    pr = P.create_project(f"Drawn {k}", "topology_optimization", str(tmp_path / f"drawn{k}"))              # (the plain block: the load and the support are drawn)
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
    load, roller = pr.patches()[0]["faces"], pr.patches()[1]["faces"]
    assert load and roller
    pr.add_bc("Load at the middle", "force", load, {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -1000.0})
    pr.add_bc("Roller under the end", "frictionless_support", roller)
    wait(pr.generate_mesh())
    s = wait(pr.solve())
    c = 2.0 * s["topopt"]["compliance"]
    return {"reference_compliance": ref_c, "drawn_compliance": c, "difference_percent": 100 * (c / ref_c - 1.0), "cells_reference": ref.data["mesh"]["stats"]["cells"],
            "cells_drawn": pr.data["mesh"]["stats"]["cells"], "stiffness_kept_reference": ref_sum["topopt"]["stiffness_kept"], "stiffness_kept_drawn": s["topopt"]["stiffness_kept"],
            "load_patch_area_mm2_after_the_symmetry_cut": pr.patches()[0]["area_mm2"], "roller_patch_area_mm2_after_the_symmetry_cut": pr.patches()[1]["area_mm2"]}


def test_the_plain_block_with_drawn_patches_agrees_with_the_benchmark_that_has_them_in_its_file(P, tmp_path):
    runs = [one_run(P, tmp_path, k) for k in range(REPEATS)]
    diffs = [r["difference_percent"] for r in runs]
    out = {"reference_file": "bench_mbb_beam_60x20.step", "published_andreassen_2011": 189.14, "repeats": REPEATS, "tolerance_percent": 100 * TOL,
           "difference_percent_each_run": [round(d, 3) for d in diffs], "difference_percent_mean": round(statistics.mean(diffs), 3),
           "difference_percent_worst": round(max(diffs, key=abs), 3),
           "drawn_vs_published_percent_mean": round(100 * (statistics.mean(r["drawn_compliance"] for r in runs) / 189.14 - 1.0), 2),
           "reference_vs_published_percent_mean": round(100 * (statistics.mean(r["reference_compliance"] for r in runs) / 189.14 - 1.0), 2), "runs": runs}
    (ROOT / "benchmarks" / "results" / "face_patch_topopt.json").write_text(json.dumps(out, indent=1))
    assert all(abs(d) < 100 * TOL for d in diffs), out
    assert runs[0]["load_patch_area_mm2_after_the_symmetry_cut"] == pytest.approx(1.0) and runs[0]["roller_patch_area_mm2_after_the_symmetry_cut"] == pytest.approx(1.0)
