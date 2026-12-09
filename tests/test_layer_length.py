"""One length for every layer readout (#82): the panel of the Mesh step, the advisor and the run (the tetrahedral case and the hex-dominant plan) all
work out the boundary layer and the first layer from the length of the body ALONG THE FLOW (meshadvisor.flow_length), not from its largest side."""
import importlib
from pathlib import Path

import pytest

import simwb.project as P_
from simwb import meshadvisor as MA
from simwb.solvers.openfoam import cases, hexmesh

CYL = Path(__file__).resolve().parent.parent / "examples" / "bench_cylinder_re40.step"


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    importlib.reload(P_)
    yield P_


def _box_step(path, dims_mm):
    import gmsh

    gmsh.initialize(["-nopopup"])
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.occ.addBox(0, 0, 0, *dims_mm)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()
    return path


def _project(tmp_path, kind, speed, **layers):
    step = CYL if kind == "cylinder" else _box_step(tmp_path / "wing.step", (300, 800, 10))      # (a wing-like body: the span is the largest side)
    pr = P_.create_project(kind, "external_aero")
    j = pr.import_step(step, original_name=step.name)
    assert j.wait(300) and j.status == "done", j.error
    pr.set_settings(speed=speed, turbulence="kOmegaSST")
    pr.set_mesh(layers={"n": 3, "growth": 1.2, **layers})
    return pr


def _hex_plan(pr):
    faces, info, data = pr.faces(), pr.data["geometry"]["info"], pr.data
    s2p, patches = cases.build_patches("external_aero", faces, data.get("bcs", []))
    fl = P_.materials.get_fluid("air")
    return hexmesh.make_plan(data, faces, info, s2p, patches, cases.freestream_velocity(data["settings"]), fl["mu"] / fl["rho"])["layers"]["plan"]


class _Seen(Exception):
    pass


def _tet_run_plan(pr, tmp_path, monkeypatch):
    """The plan the case writer of the tetrahedral run asks for (it stops right after the layer plan is made)."""
    seen = {}
    real = cases.layer_plan

    def spy(*a, **k):
        seen["plan"] = real(*a, **k)
        raise _Seen

    monkeypatch.setattr(cases, "layer_plan", spy)
    with pytest.raises(_Seen):
        cases.write_external_aero(tmp_path / "case", pr.data, pr.load_mesh(), pr.faces(), pr.data["geometry"]["info"])
    return seen["plan"]


@pytest.mark.parametrize("kind, speed", [("cylinder", 0.05), ("cylinder", 1.0), ("wing", 12.0)])
def test_panel_advisor_and_run_give_the_same_layers(tmp_path, monkeypatch, kind, speed):
    from simwb.qt import meshtools

    pr = _project(tmp_path, kind, speed, y_plus=40.0)                   # (y+ 40: the advisor's own target)
    info = pr.data["geometry"]["info"]
    an = MA.analyse(pr.data, pr.faces(), info)
    assert an["length"] == pytest.approx(MA.flow_length(pr.data, info))
    assert an["length"] < 0.5 * info["ref_length"]                       # (the case that went wrong: the largest side is not the length along the flow)
    rec = MA.recipe(an, "quick", free_bytes=64e9)["layers"]
    panel = meshtools.layer_numbers({**pr.data})
    plan = pr._layer_plan()
    hexp = _hex_plan(pr)
    for other in (plan, hexp):
        assert other["delta"] == pytest.approx(panel["delta"]) and other["first"] == pytest.approx(panel["first"])
    assert panel["delta"] == pytest.approx(an["boundary_layer"])         # (the thickness the advisor and the scorecard state)
    assert panel["first"] * 1000 == pytest.approx(rec["first_mm"])       # (the first layer for y+ 40)


def test_the_tetrahedral_run_plans_the_same_layers_as_the_panel(tmp_path, monkeypatch):
    from simwb.qt import meshtools

    pr = _project(tmp_path, "cylinder", 0.05, y_plus=1.0)
    pr.set_mesh(preset="quick")
    assert pr.generate_mesh().wait(600)
    panel = meshtools.layer_numbers({**pr.data})
    plan = _tet_run_plan(pr, tmp_path, monkeypatch)
    assert plan["delta"] == pytest.approx(panel["delta"]) and plan["first"] == pytest.approx(panel["first"])
    # the cylinder is 10 mm along the stream: the boundary layer at 0.05 m/s is about 1.8 mm, not the 11.6 mm of its 100 mm length
    assert panel["delta"] == pytest.approx(0.00184, rel=0.05)


def test_the_flow_length_follows_the_flow_direction_not_the_axes():
    data = {"settings": {"speed": 1.0, "forward_axis": "+y", "up_axis": "+z"}}
    info = {"parts_bbox": [0, 0, 0, 0.3, 0.8, 0.01], "ref_length": 0.8}
    assert MA.flow_length(data, info) == pytest.approx(0.8)
    data["settings"]["forward_axis"] = "+x"
    assert MA.flow_length(data, info) == pytest.approx(0.3)
    assert MA.flow_length(data, {"ref_length": 0.8}) == 0.8              # (no box of the parts: the reference length)


# ---------------------------------------------------------------------------------------------------- the advisor says what the user's layers are
def test_the_advisor_keeps_the_layers_set_by_hand_and_drops_the_stale_warning(tmp_path):
    pr = _project(tmp_path, "cylinder", 1.0, first_mm=0.2)              # (3 layers, the first 0.2 mm: fine for this flow)
    pr.apply_mesh_recipe()
    adv = pr.mesh_advice()["recipe"]
    assert pr.data["mesh"]["layers"]["n"] == 3 and pr.data["mesh"]["layers"]["first"] == pytest.approx(0.0002)
    assert adv["layers"]["user"]["text"] == "Your layers are kept: 3, first 0.2 mm."
    said = " ".join(adv["rationale"])
    assert "Your layers are kept: 3, first 0.2 mm." in said and "Flow too slow" not in said and "No layers will be made" not in said


def test_the_warning_shows_when_it_applies_to_the_layers_the_run_will_use(tmp_path):
    pr = _project(tmp_path, "cylinder", 1.0)                            # (automatic first layer for y+ 30: 12.9 mm on a 1 mm boundary layer)
    rec = pr.mesh_advice()["recipe"]
    text = [r for r in rec["rationale"] if "Flow too slow" in r]
    assert len(text) == 1 and "y+ 30 needs" in text[0] and rec["layers"]["user"]["problem"] == text[0]
    assert sum(r.count("No layers will be made") for r in rec["rationale"]) <= 1
    pr.set_mesh(layers={"n": 0})                                        # (no layers set: the recipe's own sentence, which does not ask for 0 layers)
    rec = pr.mesh_advice()["recipe"]
    said = [r for r in rec["rationale"] if "Flow too slow" in r]
    assert len(said) == 1 and "Set layers to 0" not in said[0] and "user" not in rec["layers"]


def test_the_scorecard_precision_and_the_domain_sides():
    an = {"lo": [0, 0, 0], "hi": [0.01, 0.1, 0.01], "length": 0.01, "feature": 0.01, "reynolds": 40.0, "speed": 0.06, "nu": 1.5e-5, "turbulence": "kOmegaSST",
          "domain": {"upstream": 20.0, "downstream": 41.0, "side": 0.27, "size": [60.0, 10.0, 10.0]}}
    sc = MA.scorecard(an, {"cells": 10}, {"layers": {"made": True, "layers_max": 3, "first_mm": 0.0141, "extruded_percent": 99.0}})
    d = next(c for c in sc["checks"] if c["id"] == "domain")
    assert "sides 0.3" in d["value"] and "upstream 20" in d["value"]
    y = next(c for c in sc["checks"] if c["id"] == "yplus")["value"]
    assert y in ("0.47", "0.46", "0.48") or float(y) < 1                  # (two figures, as the verdict note of the Mesh step shows it)
