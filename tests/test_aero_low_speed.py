"""A body in a slow stream without rotors (low Reynolds number, a small body, a slow liquid) must still get the free stream at the far field.
Below 1 m/s the case writer used an open boundary at ambient pressure (meant for a hovering rotor craft): nothing drove the flow, it decayed
in the box and the drag came out about 60 times too small, with no warning (found by the cylinder benchmark at Re = 40, U = 0.06 m/s)."""
import json
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import importlib

    import simwb.project as P

    importlib.reload(P)
    yield P


def _wait(job, timeout=600):
    assert job.wait(timeout), "job timed out"
    assert job.status == "done", (job.error, job.log[-20:])


def _box_step(path: Path):
    import gmsh
    gmsh.initialize(["-nopopup"])
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("b")
        gmsh.model.occ.addCylinder(0, 0, 0, 0, 20, 0, 5)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()


@pytest.mark.parametrize("speed", [0.06, 0.5, 5.0])
def test_far_field_is_the_free_stream_at_any_speed_without_rotors(workspace, tmp_path, speed):
    pr = workspace.create_project("Slow", "external_aero")
    _box_step(tmp_path / "cyl.step")
    _wait(pr.import_step(tmp_path / "cyl.step", original_name="cyl.step"))
    pr.set_settings(speed=speed, turbulence="laminar")
    pr.set_mesh(preset="quick")
    _wait(pr.generate_mesh())
    _wait(pr.solve(export_only=True))
    u = (pr.case_dir / "0" / "U").read_text()
    assert "freestreamVelocity" in u and "pressureInletOutletVelocity" not in u
    p = (pr.case_dir / "0" / "p").read_text()
    assert "freestreamPressure" in p
    assert abs(json.loads((pr.case_dir / "simwb_case.json").read_text())["speed"] - speed) < 1e-9
