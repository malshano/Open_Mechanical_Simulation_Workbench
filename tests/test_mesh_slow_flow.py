"""A slow stream without rotors must still give the mesh advisor its direction (issue 82). Below 0.1 m/s it took the stream for the downwash of a hovering
craft and put the wake box under the body: for the cylinder benchmark (0.06 m/s along -x) the fine cells lay below the cylinder, not behind it."""
import numpy as np
import pytest

from simwb import meshadvisor as ma

SETTINGS = {"speed": 0.06064, "forward_axis": "+x", "up_axis": "+z", "turbulence": "laminar", "fluid": "air"}
INFO = {"parts_bbox": [-0.005, -0.05, -0.005, 0.005, 0.05, 0.005], "ref_length": 0.1}


@pytest.mark.parametrize("speed", [0.001, 0.06064, 0.1, 0.5, 5.0])
def test_without_rotors_the_free_stream_gives_the_direction_at_any_speed(speed):
    u, V = ma.flow_direction({**SETTINGS, "speed": speed})
    assert np.allclose(u, [-1, 0, 0]) and V == pytest.approx(speed)


@pytest.mark.parametrize("speed, rotors", [(0.0, False), (0.0, True), (0.05, True)])
def test_no_speed_or_a_hovering_rotor_craft_gives_the_downwash(speed, rotors):
    u, _ = ma.flow_direction({**SETTINGS, "speed": speed}, rotors)
    assert np.allclose(u, [0, 0, -1])


def test_the_wake_box_of_a_slow_flow_lies_behind_the_body():
    an = ma.analyse({"settings": SETTINGS}, [], INFO)
    assert an["axis"] == 0 and an["sign"] == -1
    assert an["length"] == pytest.approx(0.01)                       # (the diameter, along the stream)
    assert an["reynolds"] == pytest.approx(40, rel=0.02)
    assert an["boundary_layer"] > 0
    wake = ma.recipe(an, "quick")["boxes"][-1]
    assert wake["name"] == "Wake"
    assert wake["max"][0] == pytest.approx(-0.005)                   # (it starts at the rear of the body and goes on along -x)
    assert wake["min"][0] < -0.03
    assert wake["min"][2] > -0.011 and wake["max"][2] < 0.011        # (not below the body)


NU = 1.516e-5


def test_slow_turbulent_flow_gets_the_first_layer_of_the_wall_functions_not_the_fallback():
    """The text of the recipe says 'y+ about 40': the thickness must be the one for that y+, not 1 % of the length."""
    from simwb.solvers.openfoam import cases

    an = ma.analyse({"settings": {**SETTINGS, "turbulence": "kOmegaSST"}}, [], INFO)
    first = ma.recipe(an, "quick")["layers"]["first_mm"] / 1000
    cf = 0.058 * (SETTINGS["speed"] * an["length"] / an["nu"]) ** -0.2
    assert first == pytest.approx(2 * ma.WALL_FUNCTION_Y_PLUS * an["nu"] / (SETTINGS["speed"] * (cf / 2) ** 0.5))
    assert first != pytest.approx(0.01 * an["length"])
    assert cases.layer_first_thickness(SETTINGS["speed"], an["length"], an["nu"], (), ma.WALL_FUNCTION_Y_PLUS) == pytest.approx(first)


def test_slow_flow_the_scorecard_judges_the_first_layer_y_plus():
    an = ma.analyse({"settings": {**SETTINGS, "turbulence": "kOmegaSST"}}, [], INFO)
    sc = ma.scorecard(an, {"cells": 1000}, {"layers": {"made": True, "first_mm": 1.0, "extruded_percent": 99.0}})
    assert "yplus" in [c["id"] for c in sc["checks"]]


def test_slow_laminar_layer_plan_comes_from_the_boundary_layer():
    from simwb.solvers.openfoam import cases

    V, L, n, g = SETTINGS["speed"], 0.01, 5, 1.2
    p = cases.layer_plan(V, L, NU, "laminar", n, g)
    delta = 5.0 * L / (V * L / NU) ** 0.5
    assert p["delta"] == pytest.approx(delta)
    assert p["first"] == pytest.approx(1.3 * delta / sum(g ** i for i in range(n)))
    assert p["cells_across_delta"] > 1


@pytest.mark.parametrize("zones, rotors", [((), True), (({"rpm": 3000, "radius": 0.1},), False)])
def test_a_hovering_rotor_craft_gets_the_layers_it_got_before(zones, rotors):
    from simwb.solvers.openfoam import cases

    L = 0.4
    p = cases.layer_plan(0.05, L, NU, "kOmegaSST", 5, 1.2, zones, rotors=rotors)
    assert p["delta"] == 0 and p["cells_across_delta"] == 0
    assert p["first"] == pytest.approx(cases.layer_first_thickness(0.0, L, NU, zones))
    if not zones:
        assert p["first"] == pytest.approx(0.01 * L)


def test_a_hovering_rotor_craft_gets_the_analysis_it_got_before():
    data = {"settings": {**SETTINGS, "speed": 0.05, "turbulence": "kOmegaSST"}, "rotors": [{"radius": 0.05}]}
    an = ma.analyse(data, [], INFO)
    assert an["axis"] == 2 and an["sign"] == -1 and an["reynolds"] == 0 and an["boundary_layer"] == 0
    assert ma.recipe(an, "quick")["layers"]["first_mm"] is None


@pytest.mark.parametrize("rotors, axis", [([], 0), ([{"radius": 0.05}], None)])
def test_the_flow_axis_hint_of_a_slow_flow(rotors, axis):
    from types import SimpleNamespace

    from simwb import edgepreview

    pr = SimpleNamespace(study="external_aero", data={"settings": SETTINGS, "rotors": rotors})
    assert edgepreview.flow_axis_hint(pr) == axis


# ---------------------------------------------------------------------------------------------------- a flow too slow for wall functions
BAR = {"parts_bbox": [0.0, 0.0, 0.0, 0.06, 0.01, 0.01], "ref_length": 0.06}
BAR_SETTINGS = {"speed": 0.05, "turbulence": "kOmegaSST", "fluid": "air", "forward_axis": "+x", "up_axis": "+z"}


def _state(layers, **settings):
    return {"study": "external_aero", "settings": {**BAR_SETTINGS, **settings}, "geometry": {"info": BAR}, "mesh": {"layers": layers},
            "rotors": [], "moving_zones": []}


def test_the_layer_summary_says_the_flow_is_too_slow_for_wall_functions():
    from simwb.qt import meshtools

    ln = meshtools.layer_numbers(_state({"n": 5, "growth": 1.2}))
    assert ln["problem"] == ("Flow too slow for wall functions: y+ 30 needs a 181 mm first layer; the body is 10 mm. No layers will be made. "
                             "Set layers to 0, use the laminar model, or set the first layer.")
    # thicker than the boundary layer but not than the body: layers may still be made, so it does not say that none will be
    p = meshtools.layer_numbers(_state({"n": 5, "growth": 1.2}, speed=1.85))["problem"]
    assert "boundary layer is only" in p and "No layers" not in p


@pytest.mark.parametrize("layers, settings", [({"n": 5}, {"speed": 20.0}), ({"n": 5}, {"turbulence": "laminar"}), ({"n": 5, "first": 0.001}, {})],
                         ids=["fast", "laminar", "first set by the user"])
def test_no_wall_function_warning_where_it_does_not_apply(layers, settings):
    from simwb.qt import meshtools

    assert meshtools.layer_numbers(_state(layers, **settings))["problem"] is None


def test_the_recipe_recommends_no_layers_and_says_why():
    an = ma.analyse({"settings": BAR_SETTINGS}, [], BAR)
    rc = ma.recipe(an, "quick")
    assert rc["layers"]["n"] == 0 and "No layers will be made" in rc["layers"]["problem"] and "y+ 40" in rc["layers"]["problem"]
    said = [r for r in rc["rationale"] if "Flow too slow" in r]
    assert len(said) == 1 and said[0].count("No layers will be made") == 1                 # (said once)
    assert "Set layers to 0" not in said[0] and "Wall layers: none" not in said[0]          # (the recipe sets 0 layers: it does not ask for them)
    assert "laminar model or set the first layer" in said[0]


def test_the_layer_result_gives_the_flow_as_the_reason_not_the_mesh():
    from simwb.solvers.openfoam import layermesh

    warn, _fit = layermesh.layer_warnings(0.0, 1350.0, 181.0, 1.2, 5, 10.1, problem="Flow too slow for wall functions: x.")
    assert warn == ["Only 0% of the wall got layers. Flow too slow for wall functions: x."]


def test_the_y_plus_readouts_use_the_same_speed_and_constant():
    """The mesh verdict computed y+ at 1 m/s for any slower flow (440 where the scorecard said 30)."""
    from simwb.qt import meshtools

    an = ma.analyse({"settings": BAR_SETTINGS}, [], BAR)
    first = meshtools.layer_numbers(_state({"n": 5, "growth": 1.2}))["first"]
    yp = meshtools.plate_y_plus(_state({}), 0.5 * first)
    assert yp == pytest.approx(30.0)
    sc = ma.scorecard(an, {"cells": 1000}, {"layers": {"made": True, "layers_max": 5, "first_mm": first * 1000, "extruded_percent": 99.0}})
    row = next(c for c in sc["checks"] if c["id"] == "yplus")
    assert row["value"] == "30" and row["level"] == "ok"
    assert meshtools.plate_y_plus({**_state({}, speed=0.05), "rotors": [{"radius": 0.1}]}, 0.001) is None          # (hover: no stream to judge by)


def test_the_scorecard_of_a_layer_step_that_made_nothing():
    an = ma.analyse({"settings": BAR_SETTINGS}, [], BAR)
    ly = {"made": True, "layers_max": 0, "first_mm": 181.0, "extruded_percent": 0.0, "warnings": ["the reason"]}
    sc = ma.scorecard(an, {"cells": 1000}, {"layers": ly})
    row = next(c for c in sc["checks"] if c["id"] == "layers")
    assert row["advice"] == "the reason" and "yplus" not in [c["id"] for c in sc["checks"]]


@pytest.mark.parametrize("speed, rescored", [(0.06, True), (5.0, False)])
def test_a_scorecard_judged_along_the_wrong_axis_is_made_again(tmp_path, monkeypatch, box_step, speed, rescored):
    import importlib

    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import simwb.project as P

    importlib.reload(P)
    pr = P.create_project("Old", "external_aero")
    j = pr.import_step(box_step, original_name="box.step")
    assert j.wait(600) and j.status == "done", j.error
    pr.set_settings(speed=speed, turbulence="laminar")
    pr.data["mesh"].update(status="ready", stats={"recipe": {"h_surf": 1e-3}, "advice": {"score": 1.0, "checks": [], "ok": 0, "warn": 0, "bad": 0}})
    pr.mesh_dir.mkdir(parents=True, exist_ok=True)
    (pr.mesh_dir / "mesh.npz").write_bytes(b"")
    monkeypatch.setattr(P.Project, "_score_mesh", lambda self, stats: {"score": 0.5, "checks": [], "ok": 0, "warn": 0, "bad": 0, "flow": [-1, 0, 0]})
    sc = pr.mesh_advice()["scorecard"]
    assert [c["id"] for c in sc["checks"]] == (["direction"] if rescored else [])
    assert sc["score"] == (0.5 if rescored else 1.0)
