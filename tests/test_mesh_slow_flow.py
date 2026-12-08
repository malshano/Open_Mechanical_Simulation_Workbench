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
