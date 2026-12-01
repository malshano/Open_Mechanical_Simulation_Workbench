"""Face patches in the Qt window (Setup step): the tool, the draft with its handles and numbers, Apply, the list, the Outline, the control layer. The mouse path
is driven through the tool's pixel methods (the camera does the rest: no OpenGL window is needed); real mouse events in a native window are in
tests/test_qt_patches_mouse.py."""
import numpy as np
import pytest
from qt_support import ctl, from_thread  # noqa: F401


def wait(c):
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    c._settle()


def make_box(tmp_path, size=(100, 20, 20), name="block.step"):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("b")
    gmsh.model.occ.addBox(0, 0, 0, *size)
    gmsh.model.occ.synchronize()
    p = tmp_path / name
    gmsh.write(str(p))
    gmsh.finalize()
    return p


@pytest.fixture
def block(ctl, tmp_path):
    """A static study with a plain 100 x 20 x 20 mm block, on the Setup step."""
    ctl.do("study.new", {"name": "Block", "study": "static_structural"})
    ctl.do("geometry.import", {"path": str(make_box(tmp_path))})
    wait(ctl)
    ctl.do("step.go", {"step": "setup"})
    ctl._settle()
    return ctl


def faces(c):
    return c.engine.project().faces()


def top(c):
    return next(f for f in faces(c) if f["normal"][2] > 0.9)


def test_the_block_has_no_face_for_a_small_load(block):
    assert len(faces(block)) == 6 and not block.engine.state().get("patches")
    ids = {w["id"] for w in block.widgets("setup.patch.")["widgets"]}
    assert {"setup.patch.draw", "setup.patch.shape.rectangle", "setup.patch.shape.circle", "setup.patch.shape.polygon"} <= ids


def test_drawing_by_numbers_applies_and_selects_the_patch(block):
    c = block
    r = c.do("setup.patch", {"action": "draw", "shape": "rectangle", "face": top(c)["id"], "center_mm": [50, 10, 20], "size_mm": [20, 10], "apply": True})["result"]
    assert [q["name"] for q in r["patches"]] == ["Patch 1"] and r["patches"][0]["area_mm2"] == pytest.approx(200.0)
    fs = faces(c)
    assert len(fs) == 7 and sum(f["area"] for f in fs if f["normal"][2] > 0.9) == pytest.approx(2000e-6)       # the top is now two faces, with the same total area
    pf = next(f for f in fs if f.get("patch") == "Patch 1")
    assert r["selection"] == [pf["id"]]                                                                       # selected: the condition can be added at once
    c.widget_do("setup.bc.add", "set", "Force")
    bcs = c.engine.state()["bcs"]
    assert len(bcs) == 1 and bcs[0]["faces"] == [pf["id"]]
