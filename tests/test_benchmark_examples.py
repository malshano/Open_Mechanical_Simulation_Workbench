"""The literature benchmarks as bundled examples: every example loads through the project API with its whole setup (the project's own check has nothing left but the
mesh), and the fast ones (built-in solver) give the value documented in docs/benchmarks/ when the user only meshes and solves. The CFD examples are checked for a
complete setup and a case that can be written; one real flow solve is run on request (SIMWB_RUN_CFD_BENCHMARK=1, one at a time with the solver lock)."""
import importlib
import json
import os
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import simwb.project as mod

    importlib.reload(mod)
    return mod


def _wait(job, timeout=900):
    assert job.wait(timeout) and job.status == "done", (job.error, job.log[-5:])
    return job.result


def _load(P, example, study=None):
    from simwb import examplesetup, studies

    study = study or examplesetup.preset(example)["study"]
    pr = P.create_project(example[:-5], study)
    _wait(pr.import_step(EXAMPLES / example))
    return pr


def _mesh_and_solve(pr, timeout=900):
    _wait(pr.generate_mesh())
    _wait(pr.solve(), timeout)
    return pr


def _examples():
    from simwb import benchmark_examples  # noqa: F401
    from simwb.examplesetup import PRESETS

    return sorted(PRESETS)


# ------------------------------------------------------------------------------------------------------------ the catalogue
def test_every_benchmark_example_is_listed_in_its_study_and_has_its_step_file():
    from simwb import studies
    from simwb.examplesetup import PRESETS

    assert len(PRESETS) == 18
    for name, p in PRESETS.items():
        assert (EXAMPLES / name).is_file(), name
        assert name in studies.STUDIES[p["study"]]["examples"], name
        b = p["benchmark"]
        assert b["problem"] and b["reference"] and b["expected"] and b["accuracy"] and b["steps"], name
        assert (ROOT / b["doc"]).is_file(), b["doc"]
    for study in ("static_structural", "vibration_modal", "heat_conduction", "cht_enclosure", "external_aero", "topology_optimization"):
        assert any(p["study"] == study for p in PRESETS.values()), study
    # the first example of every study is the old one: scripts that ask for 'the example' keep getting it
    assert studies.STUDIES["cht_enclosure"]["examples"][0] == "heatsink_duct.step"


@pytest.mark.parametrize("example", _examples())
def test_an_example_loads_with_its_whole_setup(P, example):
    from simwb import examplesetup

    pr = _load(P, example)
    p = examplesetup.preset(example)
    errs = [c["message"] for c in pr.check() if c["level"] == "error"]
    assert errs == ["Generate the mesh"], errs                       # (the mesh is the one step that is left, and the example says so)
    assert pr.data["benchmark"]["example"] == example and pr.data["benchmark"]["reference"]
    assert pr.data["geometry"]["status"] == "ready"
    for k, v in (p.get("settings") or {}).items():
        assert pr.data["settings"][k] == v, k
    wanted = [b["name"] for b in p.get("bcs") or []]
    have = [b["name"] for b in pr.data["bcs"]]
    for n in wanted:
        assert n in have, (n, have)
    assert all(b["faces"] for b in pr.data["bcs"]), "a condition without faces"
    for b in pr.bodies():
        if b["role"] == "solid":
            cfg = pr.data["bodies"][str(b["id"])]
            assert not cfg.get("material_is_default") or p.get("bodies") is None, cfg
    assert pr.data["mesh"].get("preset") == (p.get("mesh") or {}).get("preset", pr.data["mesh"].get("preset"))
    if p.get("part_sizing"):
        assert pr.data["mesh"]["refinements"] and pr.data["mesh"]["refinements"][0]["faces"]


def test_the_faces_are_found_by_where_they_are_not_by_number(P, tmp_path):
    """The same example loaded from a STEP file whose faces come out in another order (the model mirrored in x) gets the conditions on the corresponding faces."""
    import gmsh

    ex = "bench_cantilever_slender.step"
    pr = _load(P, ex)
    fm = {b["name"]: [pr.face_map()[f]["centroid"][0] for f in b["faces"]] for b in pr.data["bcs"]}
    assert fm["Root (fixed)"][0] == pytest.approx(0.0, abs=1e-9) and fm["Tip load"][0] == pytest.approx(0.2, abs=1e-9)
    # a file with the bar built in the other direction of x (the root at the top of the range): the rules look at the model's own extent, so shifting the bar moves nothing
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.clear()
    gmsh.model.occ.addBox(25.0, 3.0, 4.0, 200.0, 10.0, 10.0)
    gmsh.model.occ.synchronize()
    moved = tmp_path / "moved.step"
    gmsh.write(str(moved))
    gmsh.finalize()
    shutil.copy(moved, EXAMPLES / "bench_zz_moved_test.step")
    try:
        from simwb.examplesetup import PRESETS

        PRESETS["bench_zz_moved_test.step"] = PRESETS[ex]
        pr2 = P.create_project("moved", "static_structural")
        _wait(pr2.import_step(EXAMPLES / "bench_zz_moved_test.step"))
        c = {b["name"]: [pr2.face_map()[f]["centroid"][0] for f in b["faces"]] for b in pr2.data["bcs"]}
        assert c["Root (fixed)"][0] == pytest.approx(0.025, abs=1e-6) and c["Tip load"][0] == pytest.approx(0.225, abs=1e-6)
    finally:
        PRESETS.pop("bench_zz_moved_test.step", None)
        (EXAMPLES / "bench_zz_moved_test.step").unlink(missing_ok=True)


def test_an_example_survives_saving_and_opening_the_study(P):
    pr = _load(P, "bench_plate_cooling.step")
    again = P.open_project(pr.id)
    assert again.data["benchmark"]["compare"] == "heat_plate_cooling" and again.data["settings"]["analysis"] == "transient"


def test_the_note_and_the_comparison_say_so_before_a_solve(P):
    from simwb import benchmark_examples

    pr = _load(P, "bench_cantilever_slender.step")
    with pytest.raises(ValueError, match="run the simulation"):
        benchmark_examples.compare(pr)


# ------------------------------------------------------------------------------------------------------------ static structural
def test_cantilever_tip_deflection_and_stress_within_the_documented_band(P):
    from simwb import benchmark_examples

    for ex, band, stress_band in (("bench_cantilever_slender.step", 0.6, 2.0), ("bench_cantilever_stocky.step", 0.6, 6.0)):
        pr = _mesh_and_solve(_load(P, ex))
        rows = benchmark_examples.compare(pr)["rows"]
        assert abs(rows[0]["error_pct"]) < band, (ex, rows[0])        # docs: within 0.3 % (slender) and 0.5 % (stocky) of Timoshenko
        assert abs(rows[1]["error_pct"]) < stress_band, (ex, rows[1])


def test_plate_with_a_hole_kt_within_the_documented_band(P):
    from simwb import benchmark_examples

    pr = _mesh_and_solve(_load(P, "bench_plate_with_hole.step"))
    rows = benchmark_examples.compare(pr)["rows"]
    assert rows[0]["literature"] == pytest.approx(2.5065, abs=1e-4)
    assert 0.0 < rows[0]["error_pct"] < 3.0, rows[0]                  # docs: +0.9 % with 0.6 mm cells at the hole, never above +2.0 %


# ------------------------------------------------------------------------------------------------------------ vibration
def test_cantilever_bar_modes_within_the_documented_band(P):
    from simwb import benchmark_examples

    pr = _mesh_and_solve(_load(P, "bench_cantilever_bar.step"))
    rows = benchmark_examples.compare(pr)["rows"]
    assert len(rows) >= 5 and "thin direction, mode 1" in rows[0]["label"]
    assert all(abs(r["error_pct"]) < 0.5 for r in rows[:3]), rows[:3]  # docs: the first three modes within 0.15 % (0.2 % here: 104.64 against 104.44)
    assert all(abs(r["error_pct"]) < 5.0 for r in rows), rows


def test_free_free_bar_modes_within_the_documented_band(P):
    from simwb import benchmark_examples

    pr = _load(P, "bench_free_free_bar.step")
    assert any("floating free" in c["message"] for c in pr.check()), "the example says the part floats free"
    _mesh_and_solve(pr)
    rows = benchmark_examples.compare(pr)["rows"]
    assert abs(rows[0]["error_pct"]) < 0.5 and all(abs(r["error_pct"]) < 8.0 for r in rows), rows


# ------------------------------------------------------------------------------------------------------------ heat
@pytest.mark.parametrize("example,band", [("bench_wall_fixed_temperatures.step", 0.1), ("bench_wall_convection.step", 0.1), ("bench_fin_adiabatic_tip.step", 0.2),
                                          ("bench_fin_convective_tip.step", 0.2), ("bench_plate_cooling.step", 0.5)])
def test_heat_examples_within_the_documented_band(P, example, band):
    from simwb import benchmark_examples

    pr = _mesh_and_solve(_load(P, example))
    rows = benchmark_examples.compare(pr)["rows"]
    assert abs(rows[0]["error_pct"]) < band, rows[0]
    for r in rows[1:]:                                                # temperatures: within 0.1 K (docs: 0.03 K on the fins, 0.06 K plate)
        assert abs(r["measured"] - r["literature"]) < 0.1 + (0.15 if "plate" in example else 0.0), r


# ------------------------------------------------------------------------------------------------------------ topology optimisation
def test_the_quick_mbb_beam_within_the_documented_band(P):
    from simwb import benchmark_examples

    pr = _load(P, "bench_mbb_beam_60x20.step")
    assert pr.data["settings"]["mass_percent"] == 50.0 and len(pr.data["symmetry"]) == 2
    _mesh_and_solve(pr, 1800)
    rows = benchmark_examples.compare(pr)["rows"]
    c = rows[0]
    assert c["measured"] == pytest.approx(184.79, rel=0.02), c        # docs: 184.76 (-2.3 % from the printed 189.14; -5.1 % from the port loaded the same way)
    assert abs(c["error_pct"]) < 5.0, c


def test_the_half_mbb_beam_150x50_is_set_up_as_the_benchmark_document_says(P):
    pr = _load(P, "bench_mbb_beam_150x50.step")
    s = pr.data["settings"]
    assert s["mass_percent"] == 50.0 and s["member_mm"] == 4.5
    assert pr.data["mesh"]["size_max"] == pytest.approx(1e-3) and pr.data["mesh"]["size_min"] == pytest.approx(1e-3)
    assert [round(p["point"][0], 6) for p in pr.data["symmetry"]][0] == pytest.approx(0.150)
    force = next(b for b in pr.data["bcs"] if b["type"] == "force")
    assert force["params"]["fz_N"] == -1000.0 and len(force["faces"]) == 1


# ------------------------------------------------------------------------------------------------------------ flow examples: setup, the case is written
def _have_openfoam():
    from simwb import software

    try:
        return bool(software.openfoam_status().get("installed"))
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.parametrize("example,mesh", [("bench_cavity_ra1e4.step", {"size_max_mm": 3.0}), ("bench_cavity_ra1e3.step", {"size_max_mm": 3.0}),
                                          ("bench_cavity_ra1e5.step", {"size_max_mm": 6.0}), ("bench_flat_plate.step", {"preset": "quick", "budget": None}),
                                          ("bench_cylinder_re40.step", {"preset": "quick"})])
def test_a_flow_example_writes_its_case(P, example, mesh):
    pr = _load(P, example)
    kw = dict(mesh)
    if kw.get("budget", 1) is None:
        kw.pop("budget")
    if example == "bench_cylinder_re40.step":
        pytest.skip("a 600,000-cell mesh: run by test_one_real_flow_solve")
    pr.set_mesh(**kw)
    _wait(pr.generate_mesh(), 1800)
    assert not [c for c in pr.check() if c["level"] == "error"], pr.check()
    _wait(pr.solve(export_only=True), 600)
    case = pr.case_dir
    assert (case / "system" / "controlDict").exists() or any(case.rglob("controlDict")), "no case was written"


def test_the_cylinder_example_has_the_slip_walls_and_the_air_box_of_the_benchmark(P):
    pr = _load(P, "bench_cylinder_re40.step")
    info = pr.data["geometry"]["info"]
    bb = pr.bodies()[0]["bbox"]
    assert [round(x * 1e3, 1) for x in bb] == [-200.0, -52.5, -200.0, 400.0, 52.5, 200.0]
    fm = pr.face_map()
    sides = next(b for b in pr.data["bcs"] if b["name"].startswith("Slip side"))
    ends = next(b for b in pr.data["bcs"] if b["name"].startswith("Slip ends"))
    assert {fm[f]["kind"] for f in sides["faces"]} == {"farfield"} and {fm[f]["kind"] for f in ends["faces"]} == {"body"}
    assert abs(pr.data["settings"]["speed"] - 40 * 1.516e-5 / 0.01) < 1e-9 and info["ref_length"] > 0
    re20 = _load(P, "bench_cylinder_re20.step")
    assert abs(re20.data["settings"]["speed"] - 20 * 1.516e-5 / 0.01) < 1e-9


@pytest.mark.skipif(os.environ.get("SIMWB_RUN_CFD_BENCHMARK") != "1", reason="a real OpenFOAM run (minutes, several GB): set SIMWB_RUN_CFD_BENCHMARK=1 and hold the solver lock")
def test_one_real_flow_solve(P):
    from simwb import benchmark_examples

    pr = _load(P, os.environ.get("SIMWB_CFD_EXAMPLE", "bench_flat_plate.step"))
    _wait(pr.generate_mesh(), 3600)
    _wait(pr.solve(), 7200)
    c = benchmark_examples.compare(pr)
    r = c["rows"][0]
    out = os.environ.get("SIMWB_CFD_RESULT")
    if out:
        Path(out).write_text(json.dumps(c, indent=1))
    assert abs(r["error_pct"]) < 10.0, r


def test_the_flow_comparisons_read_the_solve_summary(P):
    """The comparison rows of the flow examples, on summaries of the shape the solver writes (no OpenFOAM run needed)."""
    from simwb import benchmark_examples as b

    class Fake:
        def __init__(self, ex, summary):
            self.data = {"benchmark": {**__import__("simwb.examplesetup", fromlist=["x"]).PRESETS[ex]["benchmark"], "example": ex, "title": "t"},
                         "solve": {"status": "done", "summary": summary}}

    plate = Fake("bench_flat_plate.step", {"viscous_force_N": [-0.01617, 0, 0]})
    r = b.compare(plate)["rows"]
    assert r[0]["literature"] == pytest.approx(0.016174) and abs(r[0]["error_pct"]) < 0.1 and abs(r[1]["error_pct"]) < 0.1
    cyl = Fake("bench_cylinder_re40.step", {"drag_N": 1.522 * 0.5 * 1.204 * 0.06064 ** 2 * 0.01 * 0.1})
    assert abs(b.compare(cyl)["rows"][0]["error_pct"]) < 1e-6
    cav = Fake("bench_cavity_ra1e4.step", {"solids": {"solid_1": {"heat_to_air_W": 2.243 * 0.02575 * 2.1193 * 0.009}, "solid_3": {"heat_to_air_W": -2.243 * 0.02575 * 2.1193 * 0.009}}})
    r = b.compare(cav)["rows"][0]
    assert abs(r["error_pct"]) < 1e-6 and "agree" in r["note"]
    with pytest.raises(ValueError):
        b.compare(Fake("bench_cavity_ra1e4.step", {"solids": {}}))


def test_the_user_manual_and_the_beta_notes_name_every_example():
    manual = (ROOT / "docs" / "USER_MANUAL.md").read_text(encoding="utf-8")
    beta = (ROOT / "docs" / "BETA_0.4.md").read_text(encoding="utf-8")
    for name in _examples():
        assert name in manual, name
    assert "Version 0.4.0 beta 6" in beta and "Flutter: coming soon" in manual and "docs/benchmarks/SimWB_verification_benchmarks.pdf" in manual
    assert (ROOT / "docs" / "benchmarks" / "SimWB_verification_benchmarks.pdf").is_file()


def test_the_heat_benchmarks_are_not_told_that_they_have_no_heat_source(P):
    """A wall held at 100 C and cooled by air at 20 C is driven by the temperature difference: the check must not say 'No heat source' (it did, on the wall, fin and cooling examples).
    A single temperature with no source still gets the warning."""
    for ex in ("bench_wall_convection.step", "bench_fin_convective_tip.step", "bench_plate_cooling.step", "bench_wall_fixed_temperatures.step"):
        pr = _load(P, ex)
        assert not [c for c in pr.check() if "No heat source" in c["message"]], ex
    pr = _load(P, "bench_wall_convection.step")
    pr.update_bc(pr.data["bcs"][0]["id"], params={"T": 20.0})                     # (the hot end now at the air temperature: nothing drives the heat)
    assert [c for c in pr.check() if "No heat source" in c["message"]]
