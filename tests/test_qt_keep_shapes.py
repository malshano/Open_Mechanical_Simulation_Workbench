"""Keep shapes in the Qt window (Setup step of a topology optimisation): the block, import, the mode, rename, move, remove, the drawing in the 3D view, the control layer,
and the buttons under the result (Save as STEP, Keep this shape)."""
import numpy as np
import pytest
from PySide6.QtCore import Qt
from qt_support import ctl, from_thread  # noqa: F401

from test_keep_shapes import SLAB, write_step_box, write_stl


def wait(c):
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    c._settle()


@pytest.fixture
def topo(ctl):
    """A topology study of the slab on the Setup step."""
    ctl.do("study.new", {"name": "Slab", "study": "topology_optimization"})
    ctl.do("geometry.import", {"path": str(SLAB)})
    wait(ctl)
    ctl.do("step.go", {"step": "setup"})
    ctl._settle()
    return ctl


def ids(c, prefix="setup.shape."):
    return {w["id"] for w in c.widgets(prefix)["widgets"]}


def test_the_block_is_there_for_the_topology_study_only(topo, tmp_path):
    assert {"setup.shape.mode.solid", "setup.shape.mode.empty", "setup.shape.scale", "setup.shape.frame", "setup.shape.import", "setup.shape.none"} <= ids(topo)
    topo.do("study.new", {"name": "Static", "study": "static_structural"})
    topo.do("geometry.import", {"path": str(SLAB)})
    wait(topo)
    topo.do("step.go", {"step": "setup"})
    topo._settle()
    assert not ids(topo)


def test_import_change_the_mode_rename_move_and_remove(topo, tmp_path):
    f = write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8])
    topo.do("setup.shapes", {"action": "import", "path": str(f), "mode": "solid", "name": "Boss"})
    assert {"setup.shape.0.name", "setup.shape.0.mode.solid", "setup.shape.0.mode.empty", "setup.shape.0.move", "setup.shape.0.remove"} <= ids(topo)
    assert "setup.shape.none" not in ids(topo)
    s = topo.engine.state()["keep_shapes"][0]
    assert (s["name"], s["mode"], s["volume_cm3"]) == ("Boss", "solid", pytest.approx(3.2))
    r = topo.do("setup.shapes", {"action": "mode", "shape": "Boss", "mode": "empty"})
    assert r["result"]["shapes"][0]["mode"] == "empty"
    topo.do("setup.shapes", {"action": "rename", "shape": "0", "name": "Slot"})
    assert topo.engine.state()["keep_shapes"][0]["name"] == "Slot"
    topo.do("setup.shapes", {"action": "move", "shape": "Slot", "shift_mm": [10, 0, 2]})
    assert topo.engine.state()["keep_shapes"][0]["bbox_mm"][:3] == [50.0, 0.0, 2.0]
    assert topo.win.panels["setup"].shapes.selected == "Slot"                  # (the shape just worked on has the move handles)
    topo.do("setup.shapes", {"action": "remove", "shape": "Slot"})
    assert not topo.engine.state().get("keep_shapes") and "setup.shape.none" in ids(topo)


def test_a_refused_file_is_told_in_plain_words(topo, tmp_path):
    (tmp_path / "bad.stl").write_text("solid nothing\nendsolid\n")
    with pytest.raises(Exception) as e:
        topo.do("setup.shapes", {"action": "import", "path": str(tmp_path / "bad.stl")})
    assert "triangles" in str(e.value) or "closed" in str(e.value)
    far = write_step_box(tmp_path / "far.step", [900, 0, 0], [10, 10, 10])
    with pytest.raises(Exception) as e:
        topo.do("setup.shapes", {"action": "import", "path": str(far)})
    assert "outside the part" in str(e.value)
    assert not topo.engine.state().get("keep_shapes")


def test_the_shapes_are_drawn_in_the_view_and_go_when_the_step_is_left(topo, tmp_path):
    ks = topo.win.panels["setup"].shapes
    topo.do("setup.shapes", {"action": "import", "path": str(write_stl(tmp_path / "a.stl", [40, 0, 0], [60, 20, 8])), "mode": "solid", "name": "A"})
    topo.do("setup.shapes", {"action": "import", "path": str(write_stl(tmp_path / "b.stl", [10, 0, 12], [30, 20, 20])), "mode": "empty", "name": "B"})
    assert len(ks.actors) == 4 and set(ks.by_name) == {"A", "B"}                         # (a translucent solid and an outline for each, in the layer over the part)
    cols = {tuple(round(c, 2) for c in a.GetProperty().GetColor()) for a in ks.actors}
    assert len(cols) == 2                                                                # (green for solid, red for empty)
    assert all(not a.GetPickable() for a in ks.actors)
    assert all(a in list(topo.win.view.ren2.GetActors()) for a in ks.actors)
    topo.do("step.go", {"step": "mesh"})
    topo._settle()
    assert ks.actors == [] and not topo.win.view.handles.on
    topo.do("step.go", {"step": "setup"})
    topo._settle()
    assert len(ks.actors) == 4


def test_a_shape_is_moved_with_the_arrows(topo, tmp_path):
    topo.do("setup.shapes", {"action": "import", "path": str(write_stl(tmp_path / "a.stl", [40, 0, 0], [60, 20, 8])), "name": "A"})
    h = topo.win.view.handles
    assert h.on and "shape.move" in h.specs and "setup.shape.0.handles" in ids(topo)
    c = np.asarray(h.specs["shape.move"]["point"], float)
    h.simulate_move("shape.move", (c + np.array([0.010, 0.0, 0.0])).tolist(), part="axis0")             # (a whole press, drag and release on the x arrow)
    topo._settle()
    assert topo.engine.state()["keep_shapes"][0]["bbox_mm"][:3] == pytest.approx([50.0, 0.0, 0.0], abs=0.6)
    c = np.asarray(h.specs["shape.move"]["point"], float)
    h.simulate_move("shape.move", (c + np.array([0.0, 0.0, 0.004])).tolist(), part="axis2")             # (and on the z arrow)
    topo._settle()
    assert topo.engine.state()["keep_shapes"][0]["bbox_mm"][:3] == pytest.approx([50.0, 0.0, 4.0], abs=0.6)
    assert topo.engine.project().data["solve"]["status"] == "none"
    topo.do("setup.shapes", {"action": "move", "shape": "A", "shift_mm": [500, 0, 0]})
    assert "outside the part" in topo.engine.state()["keep_shapes"][0]["note"]
    assert "outside the part" in topo.win.panels["setup"].status.text()


def test_a_refused_move_says_so_in_the_line_at_the_top(topo, tmp_path):
    topo.do("setup.shapes", {"action": "import", "path": str(write_stl(tmp_path / "a.stl", [40, 0, 0], [60, 20, 8])), "name": "A"})
    topo.do("setup.shapes", {"action": "move", "shape": "A", "shift_mm": [1, 0, 0]})
    assert "Moved" in topo.win.panels["setup"].status.text()
    topo.win.panels["setup"].shapes.move_by("A", [1e9, 0, 0])
    assert "Cannot do that" in topo.win.panels["setup"].status.text() and "100 m" in topo.win.panels["setup"].status.text()


def test_simple_mode_keeps_only_what_most_people_need(topo, tmp_path):
    from simwb.qt import mode
    topo.do("setup.shapes", {"action": "import", "path": str(write_stl(tmp_path / "a.stl", [40, 0, 0], [60, 20, 8])), "name": "A"})
    assert {"setup.shape.scale", "setup.shape.frame", "setup.shape.0.move.x"} <= ids(topo)
    mode.set_simple(True)
    topo.win.panels["setup"].redo()
    topo._settle()
    got = ids(topo)
    assert {"setup.shape.import", "setup.shape.mode.solid", "setup.shape.0.handles", "setup.shape.0.mode.empty", "setup.shape.0.remove"} <= got
    assert not ({"setup.shape.scale", "setup.shape.frame", "setup.shape.0.move.x"} & got)
    mode.set_simple(False)


def test_the_choice_for_new_shapes_has_a_label(topo):
    assert "setup.shape.mode.label" in ids(topo, "setup.shape.mode")

def test_the_buttons_under_a_result(topo, tmp_path):
    from PySide6.QtTest import QTest
    pr = topo.engine.project()
    fs = pr.faces()
    pr.add_bc("Wall", "fixed_support", [next(f["id"] for f in fs if f["centroid"][0] < 1e-6)])
    pr.add_bc("Load", "force", [next(f["id"] for f in fs if f["centroid"][0] > 0.0999)], {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -500.0})
    pr.set_mesh(preset="coarse")
    pr.set_settings(mass_percent=40.0, max_iterations=30)
    assert pr.generate_mesh().wait(600)
    assert pr.solve().wait(600)
    topo.do("step.go", {"step": "results"})
    topo._settle()
    assert {"results.topopt.step", "results.topopt.keep", "results.topopt.stl"} <= ids(topo, "results.topopt.")
    out = tmp_path / "shape.step"
    n = topo.engine.topopt_export_step(str(out))
    assert n["faces"] > 100 and out.exists()
    QTest.mouseClick(topo._w("results.topopt.keep"), Qt.LeftButton)                  # (a real press)
    topo._settle()
    s = topo.engine.state()["keep_shapes"]
    assert len(s) == 1 and s[0]["mode"] == "solid" and s[0]["frame"] == "view" and s[0]["name"].startswith("Shape of the run")
    assert "Keep shapes" in topo.win.statusBar().currentMessage()
