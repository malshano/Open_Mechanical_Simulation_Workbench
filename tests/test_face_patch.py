"""Face patches (simwb.cad_edit "face_patch" and the Project operations): a rectangle, circle or polygon drawn on a flat face becomes a face of its own, the rest of the
face stays a face, volumes and body names stay, the mesh stays conformal; clipping and refusals say why; patches turn with the model, save and open, and a condition
keeps its face. Every study type with conditions on faces takes a patch and a condition, and the fast ones are solved."""
import importlib
import math
from pathlib import Path

import numpy as np
import pytest

from simwb import cad_edit
from simwb.cad_edit import EditError

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
MM2 = 1e-6
MM3 = 1e-9


@pytest.fixture()
def gm():
    import gmsh

    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("t")
    yield gmsh
    gmsh.finalize()


def bar(gm, size=(100, 20, 20), name="Bar"):
    t = gm.model.occ.addBox(0, 0, 0, *(s * 1e-3 for s in size))
    gm.model.occ.synchronize()
    gm.model.setEntityName(3, t, name)
    return t


def face_table(gm):
    """[(area mm2, centroid mm)] of every face"""
    gm.model.occ.synchronize()
    return [(gm.model.occ.getMass(2, f) / MM2, [c * 1e3 for c in gm.model.occ.getCenterOfMass(2, f)]) for _, f in gm.model.getEntities(2)]


def top_area(gm, z=20.0):
    return sum(a for a, c in face_table(gm) if abs(c[2] - z) < 1e-6)


def patch(shape="rectangle", **kw):
    base = {"op": "face_patch", "at": [50, 10, 20], "normal": [0, 0, 1], "shape": shape}
    return {**base, **kw}


RECT = patch(center=[50, 10, 20], size=[20, 10])


# ------------------------------------------------------------------------------------------------------------ the engine
def test_a_rectangle_inside_a_face_splits_it_and_keeps_the_total(gm):
    bar(gm)
    out = {}
    cad_edit.apply(gm, [RECT], out=out)
    areas = sorted(a for a, c in face_table(gm) if abs(c[2] - 20) < 1e-6)
    assert areas == pytest.approx([200.0, 1800.0])                    # the patch, and the rest of the face (with a hole)
    assert sum(areas) == pytest.approx(2000.0)                        # the total area of the top is unchanged
    assert len(gm.model.getEntities(2)) == 7 and len(gm.model.getEntities(3)) == 1          # one face more, one body
    assert gm.model.occ.getMass(3, gm.model.getEntities(3)[0][1]) / MM3 == pytest.approx(100 * 20 * 20, rel=1e-9)
    assert gm.model.getEntityName(3, gm.model.getEntities(3)[0][1]) == "Bar"                 # the body keeps its name
    rec = out["patches"][0]
    assert rec["area"] / MM2 == pytest.approx(200.0) and not rec["clipped"] and rec["name"] == "Patch 1"


def test_a_circle_and_a_polygon(gm):
    bar(gm)
    cad_edit.apply(gm, [patch("circle", center=[30, 10, 20], radius_mm=5),
                        patch("polygon", at=[80, 10, 20], points=[[70, 4, 20], [90, 4, 20], [80, 16, 20]])])
    assert sorted(a for a, c in face_table(gm) if abs(c[2] - 20) < 1e-6)[:2] == pytest.approx([math.pi * 25, 120.0], rel=1e-6)
    assert top_area(gm) == pytest.approx(2000.0)


def test_a_patch_across_the_whole_width_leaves_two_faces(gm):
    bar(gm)
    cad_edit.apply(gm, [patch(center=[50, 10, 20], size=[10, 20])])           # all the way across: the rest of the face is two faces
    areas = sorted(a for a, c in face_table(gm) if abs(c[2] - 20) < 1e-6)
    assert len(areas) == 3 and areas[0] == pytest.approx(200.0) and sum(areas) == pytest.approx(2000.0)


def test_a_patch_in_a_turned_face_and_on_the_bottom(gm):
    bar(gm)
    cad_edit.apply(gm, [patch(at=[10, 10, 0], normal=[0, 0, -1], center=[10, 10, 0], size=[6, 6]),
                        patch(at=[0, 10, 10], normal=[-1, 0, 0], center=[0, 10, 10], size=[6, 6], u=[0, 1, 1])])      # (a face on the side, the square turned 45 degrees)
    assert sorted(a for a, c in face_table(gm))[:2] == pytest.approx([36.0, 36.0])


def test_the_shape_is_cut_to_the_face_and_the_notice_says_so(gm):
    bar(gm)
    out = {}
    cad_edit.apply(gm, [patch(center=[2, 10, 20], size=[10, 30])], out=out)               # reaches over the left edge and both sides
    rec = out["patches"][0]
    assert rec["clipped"] and rec["area"] / MM2 == pytest.approx(7 * 20) and rec["drawn_area"] / MM2 == pytest.approx(300.0)
    assert top_area(gm) == pytest.approx(2000.0)


@pytest.mark.parametrize("edit, message", [
    (patch(center=[200, 10, 20], size=[10, 5]), "not on the face"),
    (patch(center=[50, 10, 20], size=[500, 500]), "covers the whole face"),
    (patch("polygon", points=[[10, 2, 20], [40, 14, 20], [40, 2, 20], [10, 14, 20]]), "crosses itself"),
    (patch(at=[500, 500, 20], center=[500, 500, 20], size=[5, 5]), "no face of the model"),
    (patch(normal=[1, 0, 0], center=[50, 10, 20], size=[5, 5]), "does not face the way"),
    (patch(center=[50, 10, 25], size=[5, 5]), "away from the plane"),
])
def test_refusals_say_why_and_change_nothing(gm, edit, message):
    bar(gm)
    with pytest.raises(EditError, match=message) as e:
        cad_edit.apply(gm, [edit])
    assert "Nothing was changed" in str(e.value) and "could not be made" in str(e.value)


def test_a_curved_face_is_refused_in_plain_words(gm):
    t = gm.model.occ.addCylinder(0, 0, 0, 0, 0, 0.02, 0.01)
    gm.model.occ.synchronize()
    gm.model.setEntityName(3, t, "Rod")
    with pytest.raises(EditError, match="curved faces are not possible|not flat") as e:
        cad_edit.apply(gm, [patch(at=[10, 0, 10], normal=[1, 0, 0], center=[10, 0, 10], size=[2, 2])])
    assert "curved" in str(e.value).lower() or "not flat" in str(e.value)
    cad_edit.apply(gm, [patch(at=[0, 0, 20], normal=[0, 0, 1], center=[0, 0, 20], radius_mm=3, shape="circle")])       # the flat end of the same rod works


def test_validation_without_a_kernel():
    with pytest.raises(EditError, match="a rectangle needs size"):
        cad_edit.validate(patch(center=[1, 1, 1]))
    with pytest.raises(EditError, match="does not belong to a circle"):
        cad_edit.validate(patch("circle", center=[1, 1, 1], radius_mm=2, size=[1, 1]))
    with pytest.raises(EditError, match="at least 3"):
        cad_edit.validate(patch("polygon", points=[[0, 0, 0], [1, 0, 0]]))
    ok = cad_edit.validate(patch(center=[1, 2, 3], size=[4, 5], name="Load"))
    assert ok["size"] == [4.0, 5.0] and ok["name"] == "Load"
    assert "face_patch" in cad_edit.describe(ok)


def test_the_patch_turns_with_the_model(gm):
    d = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float)           # a quarter turn about z
    t = np.array([0.0, 0.0, 0.0])
    turned = cad_edit.turn([RECT], d, t)[0]
    assert turned["at"] == pytest.approx([-10, 50, 20]) and turned["normal"] == pytest.approx([0, 0, 1]) and turned["center"] == pytest.approx([-10, 50, 20])
    assert turned["size"] == [20.0, 10.0]
    t2 = cad_edit.turn([patch(center=[50, 10, 20], size=[20, 10], u=[1, 0, 0])], d, t)[0]
    assert t2["u"] == pytest.approx([0, 1, 0])                        # the width turns with the model
    bar(gm)
    gm.model.occ.rotate([(3, 1)], 0, 0, 0, 0, 0, 1, math.pi / 2)     # the same turn applied to the body: the turned patch lies on it
    cad_edit.apply(gm, [turned])
    assert sorted(a for a, c in face_table(gm) if abs(c[2] - 20) < 1e-6)[0] == pytest.approx(200.0)


def test_the_mesh_stays_conformal_over_the_patch(gm):
    bar(gm)
    cad_edit.apply(gm, [RECT, patch("circle", at=[20, 10, 20], center=[20, 10, 20], radius_mm=4)])
    gm.model.occ.synchronize()
    gm.option.setNumber("Mesh.MeshSizeMax", 4e-3)
    gm.model.mesh.generate(3)
    tet = gm.model.mesh.getElementsByType(4)[1].reshape(-1, 4)
    faces = set()
    for a, b, c, d in tet:
        for f in ((a, b, c), (a, b, d), (a, c, d), (b, c, d)):
            faces.add(tuple(sorted(f)))
    n_surface = 0
    for _, f in gm.model.getEntities(2):
        _, _, nodes = gm.model.mesh.getElements(2, f)
        for tri in np.asarray(nodes[0]).reshape(-1, 3):
            n_surface += 1
            assert tuple(sorted(tri)) in faces                           # every surface triangle is the face of a tetrahedron: no hanging nodes at the patch
    assert n_surface > 100
    area = sum(gm.model.occ.getMass(2, f) for _, f in gm.model.getEntities(2) if abs(gm.model.occ.getCenterOfMass(2, f)[2] - 0.02) < 1e-9)
    assert area == pytest.approx(2000 * MM2)


def test_later_edits_move_the_record_of_a_patch(gm):
    bar(gm)
    out = {}
    cad_edit.apply(gm, [RECT, {"op": "move", "by": [0, 0, 5]}], out=out)
    c = out["patches"][0]["faces"][0]["centroid"]
    assert c == pytest.approx([0.05, 0.01, 0.025])


# ------------------------------------------------------------------------------------------------------------ scaled faces, shared faces, overlapping patches
def fresh(gm, *boxes):
    """A new model with the bar (and more named boxes: (name, x0, y0, z0, dx, dy, dz) in mm)."""
    gm.clear()
    gm.model.add("x")
    bar(gm)
    for name, *b in boxes:
        t = gm.model.occ.addBox(*(v * 1e-3 for v in b))
        gm.model.occ.synchronize()
        gm.model.setEntityName(3, t, name)


def test_a_scaled_flat_face_is_still_flat_and_takes_a_patch(gm):
    bar(gm)
    cad_edit.apply(gm, [{"op": "scale", "factor": 2.0}])                              # (the kernel makes every face of the scaled body a BSpline surface)
    top_tag = next(f for _, f in gm.model.getEntities(2) if abs(gm.model.occ.getCenterOfMass(2, f)[2] - 0.03) < 1e-9)
    assert gm.model.getType(2, top_tag) != "Plane" and cad_edit.surface_is_flat(gm, top_tag)
    out = {}
    cad_edit.apply(gm, [patch(at=[50, 10, 30], center=[50, 10, 30], size=[40, 20])], out=out)
    assert out["patches"][0]["area"] / MM2 == pytest.approx(800.0)


def test_a_curved_surface_is_not_flat(gm):
    t = gm.model.occ.addCylinder(0, 0, 0, 0, 0, 0.02, 0.01)
    s = gm.model.occ.addSphere(0.1, 0, 0, 0.01)
    gm.model.occ.synchronize()
    curved = [f for _, f in gm.model.getEntities(2) if gm.model.getType(2, f) != "Plane"]
    assert curved and not any(cad_edit.surface_is_flat(gm, f) for f in curved)


def test_a_patch_follows_a_later_scaling_even_when_it_is_not_the_same_in_every_direction(gm):
    bar(gm)
    out = {}
    cad_edit.apply(gm, [RECT, {"op": "scale", "factor": [2.0, 1.0, 3.0], "about": [0, 0, 0]}], out=out)
    rec = out["patches"][0]
    assert rec["faces"][0]["centroid"] == pytest.approx([0.1, 0.01, 0.06])
    assert rec["area"] / MM2 == pytest.approx(200.0 * 2.0)                            # (a face across z grows by the factors along x and y)
    assert rec["normal"] == pytest.approx([0, 0, 1])


def test_a_patch_on_a_face_two_bodies_share_is_refused_and_a_body_name_does_not_help(gm):
    contact = patch(at=[40, 10, 20], center=[40, 10, 20], size=[10, 10])
    for edit in (contact, dict(contact, body="Lower"), dict(contact, body="Block", normal=[0, 0, -1])):
        fresh(gm, ("Block", 20, 0, 20, 40, 20, 10))                                  # (a block standing on the top face of the bar)
        gm.model.setEntityName(3, gm.model.getEntities(3)[0][1], "Lower")
        with pytest.raises(EditError, match="shared by two bodies") as e:
            cad_edit.apply(gm, [edit])
        assert "name the body" not in str(e.value)
    fresh(gm, ("Block", 20, 0, 20, 40, 20, 10))
    gm.model.setEntityName(3, gm.model.getEntities(3)[0][1], "Lower")
    out = {}
    cad_edit.apply(gm, [patch(at=[80, 10, 20], center=[80, 10, 20], size=[10, 10])], out=out)       # (the free part of the same face is fine)
    assert out["patches"][0]["area"] / MM2 == pytest.approx(100.0)


def test_a_patch_over_the_joint_of_two_bodies_side_by_side_goes_on_the_body_that_holds_most_of_it(gm):
    def scene():
        gm.clear()
        gm.model.add("x")
        a = gm.model.occ.addBox(0, 0, 0, 0.05, 0.02, 0.02)
        b = gm.model.occ.addBox(0.05, 0, 0, 0.05, 0.02, 0.02)
        gm.model.occ.synchronize()
        gm.model.setEntityName(3, a, "Left")
        gm.model.setEntityName(3, b, "Right")
    scene()
    out = {}
    cad_edit.apply(gm, [patch(at=[50, 10, 20], center=[52, 10, 20], size=[10, 6])], out=out)        # (3 mm of it lie on Left, 7 mm on Right)
    rec = out["patches"][0]
    assert rec["body"] == "Right" and rec["area"] / MM2 == pytest.approx(7 * 6) and rec["clipped"]
    scene()
    out = {}
    cad_edit.apply(gm, [patch(at=[50, 10, 20], center=[50, 10, 20], size=[10, 6])], out=out)        # (exactly on the joint: no refusal about two bodies)
    assert out["patches"][0]["area"] / MM2 == pytest.approx(5 * 6)


def test_a_second_patch_may_not_overlap_an_earlier_one_and_the_reason_is_named(gm):
    first = dict(RECT, name="Patch A")
    fresh(gm)
    with pytest.raises(EditError, match="overlaps Patch A") as e:
        cad_edit.apply(gm, [first, patch(center=[58, 10, 20], size=[10, 10], name="Patch B")])
    assert str(e.value).startswith("Patch B could not be made") and "edge of the face" not in str(e.value)
    fresh(gm)
    with pytest.raises(EditError, match="lies on Patch A"):
        cad_edit.apply(gm, [first, dict(RECT, name="Patch B")])                             # (the same patch twice)
    fresh(gm)
    with pytest.raises(EditError, match="overlaps Patch A"):
        cad_edit.apply(gm, [first, patch(center=[50, 10, 20], size=[6, 4], name="Patch B")])      # (a small one inside it)
    fresh(gm)
    out = {}
    cad_edit.apply(gm, [first, patch(at=[72, 10, 20], center=[72, 10, 20], size=[10, 10], name="Patch B")], out=out)  # (beside it: fine)
    assert [r["area"] / MM2 for r in out["patches"]] == pytest.approx([200.0, 100.0])


def test_the_refusal_of_an_empty_shape_does_not_say_nothing_is_left(gm):
    bar(gm)
    with pytest.raises(EditError) as e:
        cad_edit.apply(gm, [patch(center=[200, 10, 20], size=[10, 5])])
    assert "not on the face" in str(e.value) and "nothing is left" not in str(e.value)


# ------------------------------------------------------------------------------------------------------------ the project
def wait(job, timeout=900):
    assert job.wait(timeout) and job.status == "done", (job.error, job.log[-5:])
    return job.result


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import simwb.project as mod

    importlib.reload(mod)
    return mod


def make_step(tmp_path, size=(100, 20, 20), name="block.step", more=()):
    import gmsh

    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("b")
    gmsh.model.occ.addBox(0, 0, 0, *size)
    for box in more:
        gmsh.model.occ.addBox(*box)
    gmsh.model.occ.synchronize()
    p = tmp_path / name
    gmsh.write(str(p))
    gmsh.finalize()
    return p


@pytest.fixture
def block(P, tmp_path):
    pr = P.create_project("Block", "static_structural", str(tmp_path / "proj"))
    wait(pr.import_step(make_step(tmp_path)))
    return pr


def top(pr):
    return next(f for f in pr.faces() if f["normal"][2] > 0.9 and f.get("patch") is None and f["area"] > 1e-4)


def test_a_condition_on_the_whole_face_stays_on_what_is_left_and_the_patch_starts_free(block):
    pr = block
    whole = top(pr)["id"]
    pr.add_bc("Pressure on top", "pressure", [whole], {"pressure_Pa": 1e5})
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10]))
    q = pr.patches()[0]
    assert q["name"] == "Patch 1" and q["found"] and q["area_mm2"] == pytest.approx(200.0) and len(q["faces"]) == 1
    bc = pr.data["bcs"][0]
    assert q["faces"][0] not in bc["faces"] and len(bc["faces"]) == 1                       # the patch has no condition
    rest = pr.face_map()[bc["faces"][0]]
    assert rest["area"] == pytest.approx(1800e-6) and rest["normal"][2] > 0.9               # the condition is on the rest of the face
    pr2 = pr.add_bc("Load", "force", q["faces"], {"fz_N": -5})
    assert pr2["faces"] == q["faces"] and len(pr.data["bcs"]) == 2


def test_a_patch_across_the_width_keeps_the_condition_on_both_pieces(block):
    pr = block
    pr.add_bc("Pressure on top", "pressure", [top(pr)["id"]], {"pressure_Pa": 1e5})
    wait(pr.add_patch("rectangle", at=[20, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[10, 20]))
    bc = pr.data["bcs"][0]
    assert len(bc["faces"]) == 2 and sum(pr.face_map()[f]["area"] for f in bc["faces"]) == pytest.approx(1800e-6)


def test_the_condition_keeps_its_patch_when_the_patch_changes_and_is_lost_when_it_goes(block):
    pr = block
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10]))
    pr.add_bc("Load", "force", pr.patches()[0]["faces"], {"fz_N": -5})
    wait(pr.update_patch("Patch 1", center=[30, 10, 20], size=[8, 8]))
    q = pr.patches()[0]
    assert q["area_mm2"] == pytest.approx(64.0) and pr.data["bcs"][0]["faces"] == q["faces"]           # moved and resized: the condition follows
    wait(pr.update_patch("Patch 1", shape="circle", center=[30, 10, 20], radius_mm=3))
    q = pr.patches()[0]
    assert q["shape"] == "circle" and q["area_mm2"] == pytest.approx(math.pi * 9, rel=1e-3) and pr.data["bcs"][0]["faces"] == q["faces"]
    pr.rename_patch("Patch 1", "Load pad")
    assert pr.patches()[0]["name"] == "Load pad" and pr.data["bcs"][0]["faces"] == pr.patches()[0]["faces"] and pr.face_map()[pr.patches()[0]["faces"][0]]["patch"] == "Load pad"
    wait(pr.remove_patch("Load pad"))
    assert pr.patches() == [] and pr.data["bcs"][0]["faces"] == [] and len(pr.faces()) == 6      # the face is whole again; the patch's condition is not moved onto it
    assert any("no faces are left on" in n for n in pr.data.get("notes", []))


def test_a_condition_on_the_rest_of_a_face_covers_it_again_when_the_patch_goes(block):
    pr = block
    wait(pr.add_patch("circle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], radius_mm=4))
    rest = next(f for f in pr.faces() if f["normal"][2] > 0.9 and not f.get("patch"))
    pr.add_bc("Pressure", "pressure", [rest["id"]], {"pressure_Pa": 1e5})
    wait(pr.remove_patch(1))
    bc = pr.data["bcs"][0]
    assert len(bc["faces"]) == 1 and pr.face_map()[bc["faces"][0]]["area"] == pytest.approx(2000e-6)


def test_the_patch_is_saved_and_opened_and_marks_the_mesh_and_solution_out_of_date(block, P):
    pr = block
    pr.add_bc("Fixed", "fixed_support", [next(f["id"] for f in pr.faces() if f["normal"][0] < -0.9)])
    pr.set_mesh(preset="coarse")
    wait(pr.generate_mesh())
    assert pr.data["mesh"]["status"] == "ready"
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10], name="Load"))
    assert pr.data["mesh"]["status"] == "stale" and pr.data["solve"]["status"] == "none"
    again = P.open_project(pr.id)
    q = again.patches()[0]
    assert q["name"] == "Load" and q["found"] and q["faces"] == pr.patches()[0]["faces"]
    assert any(e["op"] == "face_patch" for e in again.data["geometry"]["edits"])
    assert "Face patch 'Load'" in again.summary_text()
    again.reload_if_changed()
    st = again.state()
    assert st["patches"][0]["name"] == "Load" and st["faces"] if "faces" in st else True


def test_the_project_refuses_in_plain_words(block):
    pr = block
    with pytest.raises(ValueError, match="needs"):
        pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20])
    with pytest.raises(ValueError, match="no patch"):
        pr.update_patch("Nope", center=[1, 1, 1])
    j = pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[500, 10, 20], size=[20, 10])
    assert j.wait(300) and j.status == "failed" and "not on the face" in (j.error or "") and pr.patches() == []          # nothing was changed
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10], name="A"))
    with pytest.raises(ValueError, match="exists already"):
        pr.add_patch("circle", at=[50, 10, 20], normal=[0, 0, 1], center=[20, 10, 20], radius_mm=3, name="a")


def test_a_clipped_patch_is_told_in_a_note(block):
    pr = block
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[2, 10, 20], size=[10, 30]))
    q = pr.patches()[0]
    assert q["clipped"] and q["area_mm2"] == pytest.approx(140.0)
    assert any("cut to the face" in n and "47 %" in n for n in pr.data["notes"])


def test_the_model_turned_takes_its_patches_and_conditions_along(block):
    pr = block
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10]))
    pr.add_bc("Load", "force", pr.patches()[0]["faces"], {"fz_N": -5})
    wait(pr.rotate_geometry("x", 90.0))
    q = pr.patches()[0]
    assert q["found"] and q["area_mm2"] == pytest.approx(200.0) and pr.data["bcs"][0]["faces"] == q["faces"]
    f = pr.face_map()[q["faces"][0]]
    assert abs(f["normal"][1]) > 0.99                                    # it was on the top (z); the model turned about x, so it faces along y now


def test_a_patch_and_its_condition_survive_a_later_scaling_and_a_patch_can_be_drawn_after_it(block):
    pr = block
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10]))
    pr.add_bc("Load", "force", pr.patches()[0]["faces"], {"fz_N": -5})
    wait(pr.edit_geometry("add", op={"op": "scale", "factor": 2.0}))
    q = pr.patches()[0]
    assert q["found"] and q["area_mm2"] == pytest.approx(800.0, rel=1e-4)                            # (the patch is 4 times as large; its face is a BSpline surface now)
    assert pr.data["bcs"][0]["faces"] == q["faces"]                                                  # (and it still carries its condition)
    assert pr.face_map()[q["faces"][0]].get("flat") and pr.face_map()[q["faces"][0]]["surface_type"] != "Plane"
    wait(pr.add_patch("circle", at=[20, 10, 30], normal=[0, 0, 1], center=[20, 10, 30], radius_mm=4))      # (after the scaling: the flat top is not refused as 'not flat')
    assert [p["name"] for p in pr.patches()] == ["Patch 1", "Patch 2"] and all(p["found"] for p in pr.patches())


def test_the_scaling_before_the_patch_works_too(block):
    pr = block
    wait(pr.edit_geometry("add", op={"op": "scale", "factor": 3.0}))
    top_ = max((f for f in pr.faces() if f["normal"][2] > 0.9), key=lambda f: f["area"])
    assert top_["surface_type"] != "Plane" and top_["flat"]
    c = [v * 1000 for v in top_["centroid"]]
    wait(pr.add_patch("rectangle", at=c, normal=[0, 0, 1], center=c, size=[30, 10]))
    q = pr.patches()[0]
    assert q["found"] and q["area_mm2"] == pytest.approx(300.0, rel=1e-4)


def test_the_project_names_the_true_reason_for_a_patch_on_a_shared_face_and_for_an_overlap(P, tmp_path):
    pr = P.create_project("Two", "static_structural", str(tmp_path / "two"))
    wait(pr.import_step(make_step(tmp_path, name="two.step", more=[(20, 0, 20, 40, 20, 10)])))        # (a block standing on the bar)
    j = pr.add_patch("rectangle", at=[40, 10, 20], normal=[0, 0, 1], center=[40, 10, 20], size=[10, 10])
    assert j.wait(300) and j.status == "failed" and "shared by two bodies" in (j.error or "") and "name the body" not in (j.error or "")
    wait(pr.add_patch("rectangle", at=[80, 10, 20], normal=[0, 0, 1], center=[80, 10, 20], size=[10, 10], name="Pad"))
    assert pr.patches()[0]["found"]
    j = pr.add_patch("rectangle", at=[80, 10, 20], normal=[0, 0, 1], center=[83, 10, 20], size=[10, 10], name="Second")
    assert j.wait(300) and j.status == "failed" and "overlaps Pad" in (j.error or "") and "edge of the face" not in (j.error or "")
    assert [q["name"] for q in pr.patches()] == ["Pad"] and pr.patches()[0]["area_mm2"] == pytest.approx(100.0)     # (the earlier patch is as it was)


def test_a_tiny_patch_is_warned_about_when_it_is_made_and_in_the_mesh_estimate(block):
    pr = block
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10], name="Pad"))
    assert not any("is small" in n for n in pr.data.get("notes", [])) and not pr.patch_mesh_notes()               # (a sensible patch: no warning)
    wait(pr.add_patch("rectangle", at=[20, 10, 20], normal=[0, 0, 1], center=[20, 10, 20], size=[0.5, 0.5], name="Dot"))
    note = next(n for n in pr.data["notes"] if n.startswith("Dot is small"))
    assert "mm across" in note and "cell count can rise a lot" in note
    est = pr.mesh_estimate()
    assert est["available"] and any(n.startswith("Dot is small") for n in est["notes"]) and not any(n.startswith("Pad is small") for n in est["notes"])


def test_the_readiness_messages_and_the_notes_use_plain_words(block):
    pr = block
    text = " ".join(c["message"] for c in pr.check())
    assert "Add a support" in text and "Draw a patch on a face" in text
    wait(pr.add_patch("rectangle", at=[50, 10, 20], normal=[0, 0, 1], center=[50, 10, 20], size=[20, 10]))
    pr.add_bc("Load", "force", pr.patches()[0]["faces"], {"fz_N": -5})
    wait(pr.remove_patch(1))
    note = [n for n in pr.data["notes"] if n.startswith("The CAD edit")][-1]
    assert "0 face" not in note and "no faces are left on: Load" in note


# ------------------------------------------------------------------------------------------------------------ the tools of the assistant and the MCP server
def test_the_tools(block):
    from simwb import tools

    names = [t[0] for t in tools.TOOLS]
    assert {"add_face_patch", "update_face_patch", "remove_face_patch", "list_face_patches"} <= set(names)
    pr = block
    r = tools.call("add_face_patch", pr, {"shape": "circle", "at_mm": [50, 10, 20], "normal": [0, 0, 1], "center_mm": [50, 10, 20], "radius_mm": 4})
    assert "Patch 1" in r and "add_boundary_condition" in r
    ids = pr.patches()[0]["faces"]
    r = tools.call("add_boundary_condition", pr, {"type": "force", "faces": ids, "params": {"fz_N": -3}})
    assert pr.data["bcs"][0]["faces"] == ids
    r = tools.call("update_face_patch", pr, {"patch": "Patch 1", "radius_mm": 6})
    assert "113" in r or "113.1" in r
    r = tools.call("update_face_patch", pr, {"patch": "Patch 1", "name": "Pad"})
    assert pr.patches()[0]["name"] == "Pad"
    assert "Pad" in tools.call("list_face_patches", pr, {})
    r = tools.call("add_face_patch", pr, {"shape": "rectangle", "at_mm": [50, 10, 20], "normal": [0, 0, 1], "center_mm": [500, 10, 20], "size_mm": [5, 5]})
    assert "not on the face" in r
    assert "missing argument" in tools.call("add_face_patch", pr, {"shape": "circle"})
    r = tools.call("remove_face_patch", pr, {"patch": "Pad"})
    assert pr.patches() == []
    assert "add_face_patch" in tools.SYSTEM_PROMPT and "curved" in tools.SYSTEM_PROMPT


# ------------------------------------------------------------------------------------------------------------ every study with conditions on faces
def study(P, tmp_path, kind, **kw):
    pr = P.create_project(kind, kind, str(tmp_path / kind))
    wait(pr.import_step(make_step(tmp_path, name=kind + ".step", **kw)))
    return pr


def patched(pr, size=(100, 20, 20)):
    wait(pr.add_patch("rectangle", at=[50, 10, size[2]], normal=[0, 0, 1], center=[50, 10, size[2]], size=[16, 10]))
    q = pr.patches()[0]
    assert q["found"] and len(q["faces"]) == 1
    return q["faces"]


def left(pr):
    return [next(f["id"] for f in pr.faces() if f["normal"][0] < -0.9)]


def test_static_structural_solves_with_a_load_on_a_patch(P, tmp_path):
    pr = study(P, tmp_path, "static_structural")
    pr.add_bc("Fixed", "fixed_support", left(pr))
    pr.add_bc("Load", "force", patched(pr), {"fz_N": -200.0})
    pr.set_mesh(preset="coarse")
    wait(pr.generate_mesh())
    rep = wait(pr.solve())
    assert rep["force_balance_error"] < 1e-6 and rep["max_displacement_mm"] > 0               # the 200 N on the 160 mm2 patch is carried by the clamp
    assert np.linalg.norm(rep["applied_force_N"]) == pytest.approx(200.0, rel=1e-6)


def test_vibration_modal_with_a_patch_support(P, tmp_path):
    pr = study(P, tmp_path, "vibration_modal")
    pr.add_bc("Clamp", "fixed_support", left(pr))
    pr.add_bc("Pad mass", "added_mass", patched(pr), {"mass_kg": 0.05})
    pr.set_mesh(preset="coarse")
    wait(pr.generate_mesh())
    rep = wait(pr.solve())
    assert rep["added_mass_kg"] == pytest.approx(0.05) and rep["first_frequency_Hz"] > 100            # the mass of the patch is in the model


def test_heat_conduction_with_a_hot_patch(P, tmp_path):
    pr = study(P, tmp_path, "heat_conduction")
    pr.add_bc("Cold end", "fixed_temperature", left(pr), {"T": 20.0})
    pr.add_bc("Hot spot", "fixed_temperature", patched(pr), {"T": 90.0})
    pr.set_mesh(preset="coarse")
    wait(pr.generate_mesh())
    rep = wait(pr.solve())
    assert rep["T_max"] == pytest.approx(90.0) and rep["T_min"] == pytest.approx(20.0)               # the patch holds its own temperature


def test_topology_optimisation_of_a_plain_block_with_patches(P, tmp_path):
    pr = study(P, tmp_path, "topology_optimization")
    pr.add_bc("Wall", "fixed_support", left(pr))
    pr.add_bc("Load", "force", patched(pr), {"fz_N": -100.0})
    pr.set_mesh(preset="coarse")
    wait(pr.generate_mesh())
    pr.set_settings(mass_percent=40, max_iterations=40)
    rep = wait(pr.solve())
    assert rep["topopt"]["mass_fraction"] == pytest.approx(0.40, abs=1e-6)


def test_external_aero_sets_up_meshes_and_writes_the_patch_as_its_own_wall(P, tmp_path):
    from pathlib import Path

    pr = study(P, tmp_path, "external_aero", size=(60, 30, 20))
    ids = patched(pr, (60, 30, 20))
    assert pr.face_map()[ids[0]]["kind"] == "body"
    pr.add_bc("Slip patch", "slip_wall", ids, {})
    assert pr.data["bcs"][0]["faces"] == ids
    pr.set_mesh(preset="quick")
    wait(pr.generate_mesh())
    assert pr.data["mesh"]["status"] == "ready" and pr.data["mesh"]["stats"]["cells"] > 1000
    try:
        job = pr.solve(export_only=True)                                  # (the OpenFOAM case is written, not run)
    except Exception as e:  # noqa: BLE001 - OpenFOAM is not installed here
        pytest.skip(f"no OpenFOAM to write the case: {e}")
    wait(job)
    case = Path(pr.case_dir)
    boundary = (case / "constant" / "polyMesh" / "boundary").read_text()
    assert "slip_patch" in boundary                                       # the patch is a wall patch of its own in the mesh ...
    u = (case / "0" / "U").read_text()
    assert "slip_patch\n    {\n        type slip;" in u.replace("\r\n", "\n")          # ... that slips, while the rest of the body sticks
    assert "body\n    {\n        type noSlip;" in u.replace("\r\n", "\n")


def test_electronics_cooling_takes_a_patch_on_the_outer_face_of_a_solid_wall(P, tmp_path):
    pr = P.create_project("cht", "cht_enclosure", str(tmp_path / "cht"))
    wait(pr.import_step(EXAMPLES / "bench_cavity_ra1e3.step"))           # (the cavity: a hot plate, the air, a cold plate)
    hot = next(f for f in pr.faces() if f.get("kind") == "solid_outer" and f["normal"][0] < -0.9)
    assert pr.data["bcs"][0]["faces"] == [hot["id"]]                    # (its example setup puts the hot wall condition on that face)
    c = [v * 1000 for v in hot["centroid"]]
    wait(pr.add_patch("circle", at=c, normal=[-1, 0, 0], center=c, radius_mm=1.2))
    q = pr.patches()[0]
    assert q["found"] and q["area_mm2"] == pytest.approx(np.pi * 1.44, rel=1e-3)
    hot_bc = next(b for b in pr.data["bcs"] if b["name"] == "Hot wall")
    assert q["faces"][0] not in hot_bc["faces"] and len(hot_bc["faces"]) == 1                  # the rest of the wall keeps its temperature
    pr.add_bc("Hotter spot", "wall_fixed_temperature", q["faces"], {"T": 60.0})
    pr.set_mesh(preset="quick")
    wait(pr.generate_mesh())
    assert pr.data["mesh"]["status"] == "ready"
