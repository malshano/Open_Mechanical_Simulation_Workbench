"""The optional beso optimiser: the checksummed install, the written settings and the choice of the result file. and beso as the topology study's second
optimiser. No download; the two tests that run beso are skipped without it. The literature runs are benchmarks/run_beso_literature.py."""
import hashlib

import numpy as np
import pytest

from simwb.solvers.beso import installer, runner
from simwb.solvers.beso.optimise import available as optimise_available


def test_nothing_is_installed_unless_every_checksum_matches(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_BESO_DIR", str(tmp_path / "beso"))
    monkeypatch.setattr(installer, "FILES", {"a.py": hashlib.sha256(b"good").hexdigest(), "b.py": hashlib.sha256(b"also good").hexdigest()})
    with pytest.raises(RuntimeError, match="checksum"):
        installer.install(log=lambda *_: None, fetch=lambda url: b"good" if url.endswith("a.py") else b"tampered")
    assert not (tmp_path / "beso").exists() and not installer.available()
    installer.install(log=lambda *_: None, fetch=lambda url: b"good" if url.endswith("a.py") else b"also good")
    assert installer.available()
    installer.install(log=lambda *_: None, fetch=lambda url: pytest.fail("a file that is right is not downloaded again"))


def test_the_download_is_pinned_to_one_commit():
    assert len(installer.COMMIT) == 40 and installer.COMMIT in installer.URL
    assert all(len(h) == 64 for h in installer.FILES.values())


def test_the_settings_are_python_that_says_what_was_asked(tmp_path):
    text = runner.config(tmp_path / "ccx.exe", 2.0, 0.3, 0.4, 1.5, True)
    got = {k: {} for k in ("domain_optimized", "domain_density", "domain_thickness", "domain_offset", "domain_orientation", "domain_FI",
                           "domain_material", "domain_same_state")}
    exec(compile(text, "beso_conf.py", "exec"), got)                              # noqa: S102 - the file this module writes
    assert got["path"] == "." and got["mass_goal_ratio"] == 0.4 and got["filter_list"] == [["simple", 1.5]] and got["sensitivity_averaging"] is True
    assert got["domain_material"]["Eall"][1] == "*ELASTIC \n2, 0.3" and got["save_iteration_results"] == 1


def test_the_result_is_the_last_file_or_the_one_beso_went_back_to(tmp_path):
    for n in (0, 7, 8, 9):
        (tmp_path / f"file{n:03d}.csv").write_text("x")
    assert runner.final_file(tmp_path, "done").name == "file009.csv"
    assert runner.final_file(tmp_path, "OSCILLATION: model turns back to 7th iteration.").name == "file007.csv"
    with pytest.raises(RuntimeError, match="no final result"):
        runner.final_file(tmp_path, "OSCILLATION: model turns back to 5th iteration.")


# ---------------------------------------------------------------------------------------------------------------- beso as the study's second optimiser
def _problem(**kw):
    from simwb.topopt import benchmarks, problem as tprob

    mesh = benchmarks.box_mesh(0.06, 0.01, 0.02, 16, 3, 6)
    lo, hi = mesh["nodes"].min(0), mesh["nodes"].max(0)
    centres = mesh["nodes"][mesh["tris"]].mean(1)
    left, right = np.abs(centres[:, 0] - lo[0]) < 1e-9, np.abs(centres[:, 0] - hi[0]) < 1e-9
    mesh["tri_surf"] = np.where(left, 1, np.where(right, 2, 3))
    props = {int(b): {"E": 69e9, "nu": 0.33, "rho": 2700.0} for b in np.unique(mesh["tet_vol"])}
    bcs = [{"name": "Wall", "type": "fixed_support", "faces": [1], "params": {}},
           {"name": "Tip", "type": "force", "faces": [2], "params": {"fx_N": 0, "fy_N": 0, "fz_N": -100.0}}]
    return tprob.build(mesh, props, bcs, **kw), props


def test_the_study_chooses_beso_only_when_asked():
    from simwb import software, studies

    assert software.engine_for("topology_optimization", {}) == "builtin"
    assert software.engine_for("topology_optimization", {"optimiser": "beso (slower)"}) == "beso"
    assert software.engine_for("static_structural", {"optimiser": "beso (slower)"}) == "builtin"
    assert studies.default_settings("topology_optimization")["optimiser"] == "built-in"
    rows = software.describe("topology_optimization", {"optimiser": "beso (slower)"})["elements"]
    assert "beso" in next(r for r in rows if r["element"] == "solver")["software"]


def test_the_deck_carries_the_same_loads_supports_and_kept_material():
    from simwb.solvers.beso import optimise

    pb, props = _problem()
    text, domains, order = optimise.deck(pb, props)
    assert sorted(order) == list(range(pb.n)) and [d["optimised"] for d in domains] == [True, False]
    assert domains[0]["E"] == 69e3                                                     # (MPa, the model is in mm)
    load = text.split("*CLOAD\n")[1].split("*EL FILE")[0].strip().splitlines()
    assert sum(float(ln.split(",")[2]) for ln in load) == pytest.approx(-100.0)
    held = text.split("*BOUNDARY\n")[1].split("*CLOAD")[0].strip().splitlines()
    assert len(held) == len(pb.fixed)
    assert "*SOLID SECTION, ELSET=F0x" in text and "ELSET=D0x, MATERIAL" not in text   # (beso writes the sections of the groups it changes)


def test_beso_is_refused_what_it_cannot_do_and_says_it_is_slower():
    from simwb.solvers.beso import optimise
    from simwb.topopt import problem as tprob, simp

    pb, _ = _problem()
    info = optimise.preflight(pb, simp.Settings(volume_fraction=0.4))
    assert any("slower" in n for n in info["notes"]) and 0 < info["design_share"] < 0.4
    assert info["radius"] >= simp.MIN_CELLS * pb.h * 0.999
    pb.pen = [(np.array([0]), np.array([[0.6, 0.8, 0.0]]))]
    with pytest.raises(tprob.ProblemError, match="tilted"):
        optimise.preflight(pb, simp.Settings(volume_fraction=0.4))


@pytest.mark.skipif(not optimise_available(), reason="beso and CalculiX are not installed")
def test_beso_finds_a_shape_of_the_asked_mass(tmp_path):
    from simwb.solvers.beso import optimise
    from simwb.topopt import simp

    pb, props = _problem()
    seen = []
    res = optimise.run(pb, simp.Settings(volume_fraction=0.4, radius=3 * pb.h), props, tmp_path / "run", log=lambda *_: None,
                       on_iter=lambda rec, x: seen.append(rec))
    x = res["density"]
    assert set(np.unique(x)) <= {0.0, 1.0} and x[~pb.design].all()                     # (solid or empty; the kept material stays)
    assert res["mass_fraction"] == pytest.approx(0.4, abs=0.02) and res["converged"]
    assert 0.25 < res["stiffness_kept"] < 1.0 and len(seen) > 5 and seen[-1]["mass_fraction"] < seen[0]["mass_fraction"]


@pytest.mark.skipif(not optimise_available(), reason="beso and CalculiX are not installed")
def test_stop_keeps_the_newest_shape(tmp_path):
    from simwb.solvers.beso import optimise
    from simwb.topopt import simp

    pb, props = _problem()
    res = optimise.run(pb, simp.Settings(volume_fraction=0.4, radius=3 * pb.h), props, tmp_path / "run", log=lambda *_: None, should_stop=lambda: True)
    assert res["stopped"] and not res["converged"] and res["mass_fraction"] > 0.8      # (stopped at the start: nearly all there)


def test_beso_keeps_one_solid_layer_and_the_built_in_optimiser_as_many_as_asked():
    from types import SimpleNamespace

    from simwb.project import Project
    layers = lambda engine, n: Project._topopt_layers(SimpleNamespace(data={"settings": {"keep_layers": n}}), engine)  # noqa: E731
    assert (layers("beso", 0), layers("beso", 2), layers("builtin", 0), layers("builtin", 2)) == (1, 2, 0, 2)


def test_a_mesh_too_large_for_the_built_in_optimiser_is_told_apart_from_other_refusals(monkeypatch):
    from simwb.topopt import problem as tprob, simp

    pb, _ = _problem()
    monkeypatch.setattr(simp, "MAX_PAIRS", 10)
    with pytest.raises(tprob.TooLarge, match="filter links"):
        simp.preflight(pb, simp.Settings(volume_fraction=0.4))


def test_the_run_folder_is_emptied_so_nothing_a_study_brought_is_imported(tmp_path):
    work = tmp_path / "beso_case"
    (work / "__pycache__").mkdir(parents=True)
    (work / "numpy.py").write_text("raise SystemExit('planted')")
    (work / "__pycache__" / "beso_lib.cpython-312.pyc").write_bytes(b"planted")
    runner.empty_folder(work)
    assert work.is_dir() and not list(work.iterdir())
    runner.empty_folder(tmp_path / "new")
    assert (tmp_path / "new").is_dir()


def test_a_link_in_place_of_the_run_folder_is_not_followed(tmp_path):
    import os
    import subprocess
    import sys

    other = tmp_path / "other"
    other.mkdir()
    (other / "keep.txt").write_text("mine")
    work = tmp_path / "beso_case"
    if sys.platform == "win32":                                                      # (a junction needs no admin rights)
        subprocess.run(["cmd", "/c", "mklink", "/J", str(work), str(other)], check=True, capture_output=True)
    else:
        os.symlink(other, work, target_is_directory=True)
    runner.empty_folder(work)
    assert (other / "keep.txt").read_text() == "mine" and not list(work.iterdir())
