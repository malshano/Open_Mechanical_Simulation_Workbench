"""Picking faces on the Mesh step once a mesh is shown (issue #67). A click is made as the window makes it - a ray into the 3D view, `Viewport.click_at` -
not by naming the face (`view.pick_face` skips the picking and hid the fault)."""
import base64

import numpy as np
import pytest
from qt_support import ctl, from_thread  # noqa: F401
from test_qt_results import solved  # noqa: F401

from simwb.qt.panels.mesh import STALE_MESH


def ray_to(c, kinds_excluded=("farfield", "enclosure"), skip=()):
    """(face id, (p0, p1)): a segment that, on the CAD model, hits that face first; it ends on a face of a part."""
    v = c.win.view
    for f in c.engine.project().faces():
        if f.get("kind") in kinds_excluded or f["id"] in skip:
            continue
        pts, tris = v.index.triangles_of([f["id"]])
        for t in tris:
            a, b, d = pts[t]
            n = np.cross(b - a, d - a)
            if not np.linalg.norm(n):
                continue
            n = n / np.linalg.norm(n)
            mid = (a + b + d) / 3
            for s in (1.0, -1.0):
                seg = ((mid + s * n * 0.05).tolist(), (mid - s * n * 1e-4).tolist())
                h = v.index.pick(*seg)
                if h and h["face"] == f["id"]:
                    return f["id"], seg
    raise AssertionError("no face can be hit")


def click(c, seg, monkeypatch):
    """A click in the 3D view whose pixel looks along `seg`."""
    monkeypatch.setattr(c.win.view, "screen_ray", lambda x, y: seg)
    h = c.win.view.click_at(10, 10)
    c._settle()
    return h


def two_rays(c):
    """Two faces and the rays that hit them; made while the model is in the view's face index (it is before the first mesh and while picking)."""
    a, ra = ray_to(c)
    b, rb = ray_to(c, skip=(a,))
    return (a, ra), (b, rb)


def model_shown(c) -> bool:
    return c.win.view.stats()["geometry_visible"]


def overlay(c):
    return c.state()["view"]["overlay"].get("name")


def hint(c) -> str:
    return c.do("view.hint")["result"]["text"]


@pytest.fixture
def meshed(ctl, solved):
    """The static bracket with its mesh shown (opened from a file: the mesh is there, nothing has been picked before)."""
    ctl.do("study.import", {"path": solved["static"]})
    ctl.do("step.go", {"step": "mesh"})
    ctl.widget_do("mesh.parts.toggle", "click")
    ctl._settle()
    assert overlay(ctl) == "Cell quality" and not model_shown(ctl)
    return ctl


def test_faces_are_picked_once_a_mesh_is_shown(meshed, monkeypatch):
    c = meshed
    c.widget_do("mesh.part.pick_faces", "set", True)
    c._settle()
    assert model_shown(c) and overlay(c) is None                                   # (the model takes the place of the mesh)
    assert hint(c).startswith("Model shown for picking. Click the faces to size")
    (a, ra), (b, rb) = two_rays(c)
    assert click(c, ra, monkeypatch)["face"] == a and click(c, rb, monkeypatch)["face"] == b
    mp = c.win.panels["mesh"]
    assert mp.picked == [a, b] and c.win.view.selection == [a, b]                  # (selected = drawn in orange)
    assert all(m.GetVisibility() for m in c.win.view.mark_actors) and c.win.view.mark_actors
    c.widget_do("mesh.part.add_selected", "click")
    c._settle()
    m = c.engine.state()["mesh"]
    assert sorted(m["refinements"][0]["faces"]) == sorted([a, b]) and m["status"] == "stale"
    assert model_shown(c) and "out of date" in hint(c)                             # (still picking: the next group)
    c.widget_do("mesh.part.pick_faces", "set", False)                              # Done
    c._settle()
    assert overlay(c) == "Cell quality" and not model_shown(c)
    assert hint(c) == STALE_MESH == c.widget_do("mesh.stale")["value"]             # (the old mesh does not pass for current)


def test_done_in_the_bar_and_a_choice_of_view_bring_the_mesh_back(meshed):
    c = meshed
    c.widget_do("mesh.part.pick_faces", "set", True)
    c.do("view.hint_button")
    c._settle()
    assert overlay(c) == "Cell quality" and not model_shown(c) and c.win.view.pick_mode is None
    c.widget_do("mesh.part.pick_faces", "set", True)
    c.widget_do("mesh.color.size", "click")                                        # (asking for a way to look at the mesh ends the picking)
    c._settle()
    assert not c.win.panels["mesh"].picking_faces and overlay(c) == "Cell size"


def test_a_part_is_picked_once_a_mesh_is_shown_and_stays_in_sight(meshed, monkeypatch):
    c = meshed
    c.widget_do("mesh.part.pick_3d", "set", True)
    c._settle()
    assert model_shown(c)
    a, ra = ray_to(c)
    click(c, ra, monkeypatch)
    refs = c.engine.state()["mesh"]["refinements"]
    assert len(refs) == 1 and a in refs[0]["faces"] and not c.win.panels["mesh"].picking_part
    assert model_shown(c) and sorted(c.win.view.selection) == sorted(refs[0]["faces"])
    assert "orange" in hint(c) and "out of date" in hint(c)
    c.do("view.hint_button")
    c.widget_do("mesh.part.pick_3d", "set", True)                                  # the same part again: refused, but still shown in orange
    click(c, ra, monkeypatch)
    assert len(c.engine.state()["mesh"]["refinements"]) == 1 and model_shown(c) and sorted(c.win.view.selection) == sorted(refs[0]["faces"])
    c.do("view.hint_button")                                                       # Show the mesh
    c._settle()
    assert overlay(c) == "Cell quality" and not model_shown(c) and c.win.view.selection == [] and hint(c) == STALE_MESH


def test_the_faces_of_a_sizing_can_be_looked_at_over_a_mesh(meshed):
    c = meshed
    c.widget_do("mesh.part.add", "click")
    c._settle()
    c.widget_do("mesh.part.0.show", "click")
    c._settle()
    assert model_shown(c) and sorted(c.win.view.selection) == sorted(c.engine.state()["mesh"]["refinements"][0]["faces"])
    c.do("step.go", {"step": "setup"})
    c.do("step.go", {"step": "mesh"})
    c._settle()
    assert overlay(c) == "Cell quality" and not model_shown(c)                     # (leaving the step ends it)


def test_a_size_typed_in_says_the_mesh_is_out_of_date_in_the_3d_view(meshed):
    c = meshed
    assert STALE_MESH not in hint(c)
    c.widget_do("mesh.part.add", "click")
    c._settle()
    assert overlay(c) == "Cell quality" and hint(c) == STALE_MESH
    c.do("step.go", {"step": "setup"})
    assert hint(c) != STALE_MESH


def test_a_region_is_lined_up_with_a_face_once_a_mesh_is_shown(meshed, monkeypatch):
    c = meshed
    c.widget_do("mesh.regions.toggle", "click")
    c.widget_do("mesh.region.add_box", "click")
    c._settle()
    c.widget_do("mesh.region.0.xform", "set", True)
    c.widget_do("mesh.region.0.xf.align", "set", True)
    c._settle()
    xf = c.win.panels["mesh"].adv.xform
    assert xf.aligning and model_shown(c)
    c.win.panels["mesh"].draw_marks()                                              # (a redraw while picking must not bring the handles back over the model)
    assert not c.win.view.handles.on
    a, ra = ray_to(c)
    click(c, ra, monkeypatch)
    assert not xf.aligning and f"Face {a} points" in c.widget_do("mesh.region.0.xf.readout")["value"]
    assert overlay(c) == "Cell quality" and not model_shown(c) and c.win.view.handles.on


def test_a_flow_study_with_a_hex_mesh_view_zooms_to_the_object_and_goes_back(ctl, box_step, monkeypatch):
    """A flow study's mesh fills the whole air box and its boundary triangles of a hex-dominant mesh carry one CAD face per patch, not the face
    clicked: so the pick is made on the model, and the camera comes close enough to click it. The mesh here is a stand-in (no OpenFOAM)."""
    c = ctl
    c.do("study.new", {"name": "Flow", "study": "external_aero"})
    c.do("geometry.import", {"path": str(box_step)})
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    c.do("step.go", {"step": "mesh"})
    c._settle()
    pr = c.engine.project()
    bb = np.array(pr.data["geometry"]["info"]["bbox"], float)
    lo, hi = bb[:3], bb[3:]
    corners = np.array([[x, y, z] for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])], np.float32)      # (the outside of the air box)
    tris = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5]], np.uint32)
    b64 = lambda x: base64.b64encode(np.ascontiguousarray(x).tobytes()).decode()  # noqa: E731
    box = {"n_tris": 4, "positions": b64(corners), "indices": b64(tris), "values": b64(np.ones(4, np.float32)), "per": "face", "min": 0.0, "max": 1.0, "unit": "-"}
    monkeypatch.setattr(c.engine, "mesh_payload", lambda *a, **k: dict(box))
    pr.data["mesh"].update({"status": "ready", "method": "hex", "stats": {
        "method": "hex", "cells": 10, "nodes": 20, "sizes": {"near_wall": 0.01, "body": 0.02},
        "quality": {"min": 0.5, "mean": 0.8, "n_poor": 0, "histogram": [0] * 20}}})
    pr.save()
    c.win._refresh_all()
    c._settle()
    assert overlay(c) and not model_shown(c)
    before = c.state()["view"]["camera"]
    c.widget_do("mesh.parts.toggle", "click")
    c.widget_do("mesh.part.pick_faces", "set", True)
    c._settle()
    assert model_shown(c)
    near = c.state()["view"]["camera"]
    assert near["distance"] < before["distance"] / 3                               # (close to the object, not to the 20 x larger air box)
    a, ra = ray_to(c)
    assert click(c, ra, monkeypatch)["face"] == a and c.win.panels["mesh"].picked == [a]
    c.win.chk_air.setChecked(True)                                                 # (the air box shown, as in a cooling study)
    c._settle()
    c.win.view.set_view("iso")                                                     # (Fit and the view buttons stay with the parts)
    assert c.state()["view"]["camera"]["distance"] < before["distance"] / 3
    c.widget_do("mesh.part.pick_faces", "set", False)
    c._settle()
    assert overlay(c) and not model_shown(c)
    assert c.state()["view"]["camera"]["position"] == pytest.approx(before["position"])
    assert c.win.view._focus is None                                               # (the mesh is fitted as a whole again)


def test_before_the_first_mesh_nothing_changes(ctl):
    ctl.do("study.example", {"study": "static_structural"})
    assert from_thread(ctl.app, lambda: ctl.wait_idle(300), 320)["idle"]
    ctl.do("step.go", {"step": "mesh"})
    ctl._settle()
    before = ctl.state()["view"]["camera"]["position"]
    ctl.widget_do("mesh.part.pick_faces", "set", True)
    ctl.widget_do("mesh.color.size", "click")                                      # (no mesh: choosing a colour does not end the picking)
    ctl._settle()
    mp = ctl.win.panels["mesh"]
    assert mp.picking_faces and model_shown(ctl) and hint(ctl).startswith("Click the faces to size")
    assert ctl.state()["view"]["camera"]["position"] == pytest.approx(before)


# ---- a region's Move / turn and picking do not run together
def second_button(c) -> str:
    c.do("view.hint")
    b = c.win.view.banner
    return b.button2.text() if b.button2.isVisibleTo(b) else ""


def main_button(c) -> str:
    return c.do("view.hint")["result"]["button"]


def move_a_region(c):
    c.widget_do("mesh.regions.toggle", "click")
    c.widget_do("mesh.region.add_box", "click")
    c._settle()
    c.widget_do("mesh.region.0.xform", "set", True)
    c._settle()
    xf = c.win.panels["mesh"].adv.xform
    assert xf.active and c.win.view.handles.on
    return xf


def drag(xf):
    from simwb import regions as region_tools
    xf.on_move("ball", region_tools.centre(xf.region()) + np.array([0.01, 0.0, 0.0]), True)
    assert xf.pending()


@pytest.mark.parametrize("button", ["mesh.part.pick_faces", "mesh.part.pick_3d"])
def test_picking_ends_a_region_move_that_changed_nothing(meshed, button):
    c = meshed
    xf = move_a_region(c)
    c.widget_do(button, "set", True)
    c._settle()
    assert not xf.active and not c.win.view.handles.on and model_shown(c)
    assert hint(c).startswith("Model shown for picking. Click") and main_button(c) in ("Done", "Cancel")


def test_picking_and_looking_wait_for_a_region_change_that_is_not_stored(meshed):
    c = meshed
    c.widget_do("mesh.part.add", "click")                                          # (a sizing, to look at)
    c._settle()
    xf = move_a_region(c)
    drag(xf)
    shift = xf.shift.copy()
    mp = c.win.panels["mesh"]
    for button in ("mesh.part.pick_faces", "mesh.part.pick_3d"):
        c.widget_do(button, "set", True)
        c._settle()
        assert not mp.model_wanted() and not c.widget_do(button)["value"]["checked"]
    c.widget_do("mesh.part.0.show", "click")
    c._settle()
    assert not mp.model_wanted() and xf.active and np.allclose(xf.shift, shift) and c.win.view.handles.on
    assert "press Apply or Cancel" in c.win.toasts.items[-1].text
    assert hint(c).startswith("Not stored") and second_button(c) == "Apply"


def test_looking_at_a_sizing_ends_a_region_move(meshed):
    c = meshed
    c.widget_do("mesh.part.add", "click")
    c._settle()
    xf = move_a_region(c)
    c.widget_do("mesh.part.0.show", "click")
    c._settle()
    assert not xf.active and not c.win.view.handles.on and model_shown(c) and main_button(c) == "Show the mesh"


def test_a_region_move_ends_the_picking(meshed, monkeypatch):
    c = meshed
    c.widget_do("mesh.part.pick_faces", "set", True)
    c._settle()
    a, ra = ray_to(c)
    click(c, ra, monkeypatch)
    xf = move_a_region(c)
    mp = c.win.panels["mesh"]
    assert xf.active and not mp.picking_faces and not model_shown(c) and overlay(c) == "Cell quality"
    assert "1 picked face(s) got no sizing" in c.win.toasts.items[-1].text
    assert second_button(c) == "Apply"


# ---- the buttons the bar asks for are in the bar
def test_the_bar_sizes_the_picked_faces(meshed, monkeypatch):
    c = meshed
    c.widget_do("mesh.part.pick_faces", "set", True)
    c._settle()
    assert second_button(c) == ""                                                  # (nothing picked yet)
    (a, ra), (b, rb) = two_rays(c)
    click(c, ra, monkeypatch)
    click(c, rb, monkeypatch)
    assert second_button(c) == "Size them" and "press Size them" in hint(c) and main_button(c) == "Done"
    c.widget_do("view.banner.button2", "click")
    c._settle()
    refs = c.engine.state()["mesh"]["refinements"]
    assert sorted(refs[0]["faces"]) == sorted([a, b]) and c.win.panels["mesh"].picking_faces and second_button(c) == ""


def test_the_out_of_date_note_regenerates_and_esc_does_not(meshed, monkeypatch):
    c = meshed
    c.widget_do("mesh.part.add", "click")
    c._settle()
    assert hint(c) == STALE_MESH and second_button(c) == "Regenerate mesh" and main_button(c) == ""
    made = []
    monkeypatch.setattr(c.engine, "generate_mesh", lambda: made.append(1))
    c.win.shell.escape()
    c._settle()
    assert made == []
    c.widget_do("view.banner.button2", "click")
    c._settle()
    assert made == [1]


def test_simple_mode_ends_the_picking(meshed):
    from simwb.qt import mode
    c = meshed
    c.widget_do("mesh.part.pick_faces", "set", True)
    c._settle()
    try:
        mode.set_simple(True)
        c._settle()
        mp = c.win.panels["mesh"]
        assert not mp.model_wanted() and overlay(c) == "Cell quality" and "Size them" not in hint(c)
    finally:
        mode.set_simple(False)
