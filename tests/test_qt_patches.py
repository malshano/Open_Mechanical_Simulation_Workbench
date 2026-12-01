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


# ------------------------------------------------------------------------------------------------------------ the tool: the mouse path (pixels and the camera)
def px(view, p):
    x, y, _ = view.gizmo.project(p)
    return np.array([x, y])


def oblique(view):
    view.fit()
    cam = view.ren.GetActiveCamera()
    cam.SetPosition(0.15, -0.12, 0.09)                     # (a view from the side and above: the top face is seen at a slant)
    cam.SetFocalPoint(0.05, 0.01, 0.01)
    cam.SetViewUp(0, 0, 1)
    view.ren.ResetCameraClippingRange()


def start(c, shape):
    c._settle()
    c.widget_do(f"setup.patch.shape.{shape}", "click")
    c.widget_do("setup.patch.draw", "click")
    c._settle()
    return c.win.view.patch_tool, c.win.panels["setup"].patches


def test_a_rectangle_is_drawn_corner_to_corner_in_the_plane_of_the_face_from_an_oblique_view(block):
    c = block
    oblique(c.win.view)
    tool, fp = start(c, "rectangle")
    assert tool.on and fp.drawing
    tool.simulate("rectangle", px(c.win.view, [0.040, 0.004, 0.02]), px(c.win.view, [0.060, 0.016, 0.02]))
    d = fp.draft
    assert d is not None and not tool.on
    assert d["shape"] == "rectangle" and d["w"] * 1000 == pytest.approx(20.0, abs=0.3) and d["h"] * 1000 == pytest.approx(12.0, abs=0.3)
    assert d["center"][2] == pytest.approx(0.02, abs=1e-9)                                     # in the plane of the face, whatever the view
    assert d["center"][0] * 1000 == pytest.approx(50.0, abs=0.3) and d["center"][1] * 1000 == pytest.approx(10.0, abs=0.3)
    assert not c.engine.state()["geometry"].get("edits")                                        # nothing is stored until Apply


def test_a_circle_from_the_centre_and_a_polygon_by_clicking_its_corners(block):
    c = block
    v = c.win.view
    tool, fp = start(c, "circle")
    tool.simulate("circle", px(v, [0.030, 0.010, 0.02]), px(v, [0.030, 0.016, 0.02]))
    d = fp.draft
    assert d["shape"] == "circle" and d["radius"] * 1000 == pytest.approx(6.0, abs=0.3) and d["center"][0] * 1000 == pytest.approx(30.0, abs=0.3)
    fp.cancel()
    tool, fp = start(c, "polygon")
    pts = [[0.060, 0.004, 0.02], [0.075, 0.004, 0.02], [0.080, 0.012, 0.02], [0.066, 0.016, 0.02]]
    tool.simulate("polygon", px(v, pts[0]), corners=[px(v, p) for p in pts[1:]])
    d = fp.draft
    assert d["shape"] == "polygon" and len(d["points"]) == 4 and not tool.on
    assert all(p[2] == pytest.approx(0.02, abs=1e-9) for p in d["points"])


def test_a_drag_that_does_not_move_makes_no_shape_and_a_press_beside_the_model_leaves_the_camera_alone(block):
    c = block
    v = c.win.view
    tool, fp = start(c, "rectangle")
    a = px(v, [0.04, 0.01, 0.02])
    assert tool.press(*a) and tool.release(*a) is None and fp.draft is None and tool.on
    assert "too short" in c.win.panels["setup"].status.text()
    assert tool.press(5.0, 5.0) is False                                 # (empty background: the camera takes it)


def test_a_curved_face_is_refused_in_plain_words(ctl, tmp_path):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("c")
    gmsh.model.occ.addCylinder(0, 0, 0, 0, 0, 30, 10)
    gmsh.model.occ.synchronize()
    p = tmp_path / "rod.step"
    gmsh.write(str(p))
    gmsh.finalize()
    ctl.do("study.new", {"name": "Rod", "study": "static_structural"})
    ctl.do("geometry.import", {"path": str(p)})
    wait(ctl)
    ctl.do("step.go", {"step": "setup"})
    fp = ctl.win.panels["setup"].patches
    side = next(f for f in ctl.engine.project().faces() if "Cylinder" in f["surface_type"])
    why = fp.face_for(side["id"], side["centroid"])
    assert isinstance(why, str) and "curved" in why and "flat" in why
    with pytest.raises(ValueError, match="curved"):
        fp.draw_direct("rectangle", side["id"])
    flat = next(f for f in ctl.engine.project().faces() if "Plane" in f["surface_type"])
    assert isinstance(fp.face_for(flat["id"], flat["centroid"]), dict)


# ------------------------------------------------------------------------------------------------------------ the draft: handles and numbers, Apply and Cancel
def drafted(c, shape="rectangle", **kw):
    r = c.do("setup.patch", {"action": "draw", "shape": shape, "face": top(c)["id"], **kw})["result"]
    return c.win.panels["setup"].patches, c.win.view.handles, r


def test_the_handles_move_resize_and_turn_the_draft_and_the_numbers_follow(block):
    c = block
    fp, hs, r = drafted(c, center_mm=[50, 10, 20], size_mm=[20, 10])
    assert sorted(hs.specs) == ["patch.move", "patch.side.+u", "patch.side.+v", "patch.side.-u", "patch.side.-v", "patch.turn"]
    w0 = fp.draft["w"]
    hs.simulate_move("patch.side.+u", 0.004)                              # a square-ended arrow: 4 mm out
    assert fp.draft["w"] - w0 == pytest.approx(0.004, abs=5e-4) and fp.draft["center"][0] == pytest.approx(0.05 + 0.002, abs=5e-4)       # the other side stays
    assert float(fp.form.rows["w"][1].text()) == pytest.approx(fp.draft["w"] * 1000, abs=1e-3)
    hs.simulate_move("patch.move", [0.03, 0.01, 0.02])                    # the ball: to a point on the face
    assert fp.draft["center"][0] == pytest.approx(0.03, abs=1e-3) and fp.draft["center"][2] == pytest.approx(0.02, abs=1e-9)
    from simwb.qt import patchgeom as G
    hs.simulate_move("patch.turn", 30.0)
    assert abs(G.angle_deg(fp.draft)) == pytest.approx(30.0, abs=4.0)
    assert not c.engine.state()["geometry"].get("edits")                  # nothing is stored while it is a draft
    assert c.win.view.handles.describe()["on"]


def test_typed_numbers_change_the_draft_and_the_coordinate_across_the_face_stays_on_it(block):
    c = block
    fp, hs, r = drafted(c, center_mm=[50, 10, 20], size_mm=[20, 10])
    c.widget_do("setup.patch.draft.f.w", "set", "30")
    c.widget_do("setup.patch.draft.f.cx", "set", "40")
    d = fp.draft
    assert d["w"] == pytest.approx(0.03) and d["center"][0] == pytest.approx(0.04) and d["center"][2] == pytest.approx(0.02)
    c.widget_do("setup.patch.draft.f.turn", "set", "90")
    from simwb.qt import patchgeom as G
    assert G.angle_deg(fp.draft) == pytest.approx(90.0, abs=1e-6)
    assert not c.widget_do("setup.patch.draft.f.cz")["enabled"]           # (the face's own coordinate: not for typing)
    c.widget_do("setup.patch.draft.f.w", "set", "0")
    assert not c.widget_do("setup.patch.draft.apply")["enabled"] and "too small" in c.widget_do("setup.patch.draft.problem")["text"]


def test_cancel_and_escape_store_nothing(block):
    c = block
    fp, hs, r = drafted(c, center_mm=[50, 10, 20], size_mm=[20, 10])
    c.widget_do("setup.patch.draft.cancel2", "click")
    assert fp.draft is None and not c.win.view.handles.on and not c.engine.state().get("patches")
    fp, hs, r = drafted(c, center_mm=[50, 10, 20], size_mm=[20, 10])
    before = dict(fp.draft)
    start_px = hs.grab_px("patch.side.+u", "face")
    assert hs.press(*start_px, force=("patch.side.+u", "face"))
    hs.drag_to(*(start_px + np.array([40.0, 0.0])))
    assert fp.draft["w"] != pytest.approx(before["w"])                    # (it moved while dragged)
    assert hs.cancel()                                                    # (Escape in the middle of a drag: it is as it was)
    assert fp.draft["w"] == pytest.approx(before["w"])
    c.do("setup.patch", {"action": "cancel"})
    assert fp.draft is None
    assert len(faces(c)) == 6


def test_apply_makes_the_face_and_the_hint_bar_offers_apply_and_cancel(block):
    c = block
    fp, hs, r = drafted(c, center_mm=[50, 10, 20], size_mm=[20, 10])
    c.win.shell.sync()
    hint = c.do("view.hint")["result"]
    assert hint["text"].startswith("Not stored: Apply / Cancel") and hint["button"] == "Cancel"
    r = c.do("setup.patch", {"action": "apply"})["result"]
    assert r["patches"][0]["faces"] and fp.draft is None
    c.win.shell.sync()
    assert not c.do("view.hint")["result"]["text"].startswith("Not stored")


def test_a_shape_that_cannot_be_made_stays_for_changing(block):
    c = block
    fp, hs, r = drafted(c, center_mm=[500, 10, 20], size_mm=[20, 10])
    r = c.do("setup.patch", {"action": "apply"})["result"]
    assert fp.draft is not None and "not on the face" in r["status"] and r["patches"] == []         # (the reason in words; the shape is still there to move)
    c.widget_do("setup.patch.draft.f.cx", "set", "50")
    r = c.do("setup.patch", {"action": "apply"})["result"]
    assert [q["name"] for q in r["patches"]] == ["Patch 1"] and fp.draft is None


# ------------------------------------------------------------------------------------------------------------ the list, the Outline and the control layer
def test_the_list_show_edit_and_remove_and_the_outline_rows(block):
    c = block
    c.do("setup.patch", {"action": "draw", "shape": "circle", "face": top(c)["id"], "center_mm": [30, 10, 20], "radius_mm": 4, "apply": True, "name": "Pad"})
    ids = {w["id"] for w in c.widgets("")["widgets"]}
    assert {"setup.patch.0.name", "setup.patch.0.show", "setup.patch.0.edit", "setup.patch.0.remove", "outline.patch.0.show", "outline.patch.0.edit", "outline.patch.0.remove"} <= ids
    assert "no condition yet" in c.widget_do("setup.patch.0.info")["value"]
    tints = c.state()["view"]["face_tints"]
    assert str(c.engine.state()["patches"][0]["faces"][0]) in {str(k) for k in tints}                # (a patch with no condition is tinted)
    c.win.view.set_selection([])
    c.widget_do("setup.patch.0.show", "click")
    assert c.win.view.selection == c.engine.state()["patches"][0]["faces"]
    c.widget_do("outline.patch.0.edit", "click")                                                    # (from the Outline: the Setup step takes over)
    fp = c.win.panels["setup"].patches
    assert c.win.step == "setup" and fp.draft and fp.draft["edit"] == "Pad" and fp.draft["radius"] * 1000 == pytest.approx(4.0)
    c.widget_do("setup.patch.draft.f.radius", "set", "6")
    c.widget_do("setup.patch.draft.apply", "click")
    wait(c)
    assert c.engine.state()["patches"][0]["area_mm2"] == pytest.approx(np.pi * 36, rel=1e-3) and len(c.engine.state()["patches"]) == 1
    c.widget_do("setup.patch.0.name", "set", "Support pad")
    assert c.engine.state()["patches"][0]["name"] == "Support pad"
    c.widget_do("outline.patch.0.remove", "click")
    wait(c)
    assert c.engine.state()["patches"] == [] and len(faces(c)) == 6


def test_the_geometry_step_points_to_the_tool(block):
    c = block
    c.do("step.go", {"step": "geometry"})
    c.widget_do("geometry.cad.patch", "click")
    assert c.win.step == "setup" and c.win.panels["setup"].patches.drawing


def test_every_study_with_face_conditions_has_the_same_tool_in_the_same_place(ctl, tmp_path):
    p = make_box(tmp_path)
    for study in ("static_structural", "vibration_modal", "heat_conduction", "topology_optimization", "external_aero", "cht_enclosure"):
        ctl.do("study.new", {"name": study, "study": study})
        ctl.do("geometry.import", {"path": str(p)})
        wait(ctl)
        ctl.do("step.go", {"step": "setup"})
        ids = [w["id"] for w in ctl.widgets("setup.")["widgets"]]
        assert {"setup.patch.draw", "setup.patch.shape.rectangle", "setup.patch.shape.circle", "setup.patch.shape.polygon"} <= set(ids), study
        assert ids.index("setup.bc.add") < ids.index("setup.patch.draw"), study              # (right after the place where a condition is added)
