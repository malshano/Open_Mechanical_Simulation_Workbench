"""Keep shapes of the topology optimisation: a closed solid (STEP, STL, OBJ) in the design space whose material stays ('solid') or stays out ('empty'), and the
optimised shape written as STEP. The module (simwb/keepshape.py), the project methods, the optimiser, the tools. The window is in test_qt_keep_shapes.py."""
import importlib
import json
import os
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SLAB = ROOT / "benchmarks" / "ui" / "cad" / "slab_100x20x20.step"          # 100 x 20 x 20 mm, one body, six faces

from simwb import keepshape as K  # noqa: E402
from simwb.topopt import view as tview  # noqa: E402


def wait(job, timeout=900):
    assert job.wait(timeout) and job.status == "done", (job.error, job.log[-5:])
    return job.result


def cube(lo, hi):
    """(vertices in metres, outward triangles) of a box given in mm."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    v = np.array([[x, y, z] for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])]) * 1e-3
    quads = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    t = np.array([tri for a, b, c, d in quads for tri in ((a, b, c), (a, c, d))])
    mid = v.mean(0)
    for i, (a, b, c) in enumerate(t):
        if np.cross(v[b] - v[a], v[c] - v[a]) @ (v[[a, b, c]].mean(0) - mid) < 0:
            t[i] = (a, c, b)
    return v, t


def write_stl(path, lo, hi):
    v, t = cube(lo, hi)
    tview.write_stl(str(path), v, t)
    return path


def write_obj(path, lo, hi):
    v, t = cube(lo, hi)
    with open(path, "w") as f:
        f.writelines(f"v {x * 1e3} {y * 1e3} {z * 1e3}\n" for x, y, z in v)
        f.writelines(f"f {a + 1} {b + 1} {c + 1}\n" for a, b, c in t)
    return path


def write_step_box(path, lo, size):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("b")
    gmsh.model.occ.addBox(*lo, *size)
    gmsh.model.occ.synchronize()
    gmsh.write(str(path))
    gmsh.finalize()
    return path


# ---------------------------------------------------------------------------- the module
def test_the_three_file_formats_give_the_same_solid(tmp_path):
    a = write_stl(tmp_path / "b.stl", [10, 0, 0], [30, 20, 10])
    b = write_obj(tmp_path / "b.obj", [10, 0, 0], [30, 20, 10])
    c = write_step_box(tmp_path / "b.step", [10, 0, 0], [20, 20, 10])
    for p in (a, b, c):
        v, t = K.read_surface(p)
        assert K.volume(v, t) == pytest.approx(20e-3 * 20e-3 * 10e-3, rel=1e-6), p.name
        assert np.allclose(K.bbox(v), [0.010, 0, 0, 0.030, 0.020, 0.010], atol=1e-9), p.name


def test_a_scale_changes_the_size(tmp_path):
    p = write_step_box(tmp_path / "b.step", [0, 0, 0], [10, 10, 10])
    v, t = K.read_surface(p, 2.0)
    assert K.volume(v, t) == pytest.approx(8e-6, rel=1e-6)                                                    # (a 10 mm cube, twice as large)
    with pytest.raises(K.ShapeError, match="Scale"):
        K.read_surface(p, 0.0)


def test_a_surface_with_a_hole_is_refused_and_says_why(tmp_path):
    v, t = cube([0, 0, 0], [10, 10, 10])
    tview.write_stl(str(tmp_path / "open.stl"), v, t[:-2])
    with pytest.raises(K.ShapeError, match="not a closed solid.*open edges"):
        K.read_surface(tmp_path / "open.stl")


def test_other_files_and_missing_files_are_refused(tmp_path):
    (tmp_path / "x.txt").write_text("no")
    with pytest.raises(K.ShapeError, match="STEP"):
        K.read_surface(tmp_path / "x.txt")
    with pytest.raises(K.ShapeError, match="not found"):
        K.read_surface(tmp_path / "gone.stl")


def test_inside_is_true_only_inside_the_surface():
    v, t = cube([0, 0, 0], [20, 10, 10])
    pts = np.array([[0.010, 0.005, 0.005], [0.030, 0.005, 0.005], [0.001, 0.001, 0.001], [0.010, 0.005, 0.02], [-0.001, 0.005, 0.005]])
    assert K.inside(pts, v, t).tolist() == [True, False, True, False, False]
    assert not K.inside(np.empty((0, 3)), v, t).any()


def test_a_placed_shape_moves_and_turns():
    v, t = cube([0, 0, 0], [20, 10, 10])
    rz = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])             # a quarter turn about z
    w = K.place(v, rz, [0.1, 0, 0])
    assert np.allclose(K.bbox(w), [0.09, 0.0, 0.0, 0.1, 0.02, 0.01], atol=1e-12)
    assert K.inside(np.array([[0.095, 0.01, 0.005]]), w, t).all() and not K.inside(np.array([[0.01, 0.005, 0.005]]), w, t).any()


def test_the_step_file_of_a_shape_reads_back_as_the_same_solid(tmp_path):
    v, t = K.read_surface(write_step_box(tmp_path / "b.step", [0, 0, 0], [20, 20, 10]))
    out = tmp_path / "out.step"
    n = K.write_step(out, v, t, "A shape: with / odd * chars")
    assert n == len(t) and out.read_text().startswith("ISO-10303-21;")
    v2, t2 = K.read_surface(out)
    assert K.volume(v2, t2) == pytest.approx(K.volume(v, t), rel=1e-6)
    assert np.allclose(K.bbox(v2), K.bbox(v), atol=1e-9)


def test_a_shape_that_misses_the_part_is_said_so():
    ok, note = K.overlap_note([0.2, 0, 0, 0.3, 0.01, 0.01], [0, 0, 0, 0.1, 0.02, 0.02], "Boss")
    assert not ok and "outside the part" in note
    ok, note = K.overlap_note([0.05, 0, 0, 0.15, 0.02, 0.02], [0, 0, 0, 0.1, 0.02, 0.02], "Boss")
    assert ok and "outside the part" in note and "50 %" in note
    assert K.overlap_note([0.02, 0, 0, 0.05, 0.01, 0.01], [0, 0, 0, 0.1, 0.02, 0.02], "Boss") == (True, None)


def merge(parts):
    vs, ts, o = [], [], 0
    for v, t in parts:
        vs.append(v)
        ts.append(t + o)
        o += len(v)
    return np.vstack(vs), np.vstack(ts)


def test_a_step_file_has_one_solid_for_each_piece_and_a_void_for_a_cavity(tmp_path):
    inner_v, inner_t = cube([5, 5, 5], [15, 15, 15])
    v, t = merge([cube([0, 0, 0], [20, 20, 20]), (inner_v, inner_t[:, [0, 2, 1]]), cube([30, 0, 0], [40, 10, 10])])        # (a block with a cavity, and a piece apart)
    assert sorted(np.bincount(K.pieces(t)).tolist()) == [12, 12, 12]
    K.write_step(tmp_path / "c.step", v, t, "c")
    v2, t2 = K.read_surface(tmp_path / "c.step")
    assert K.volume(v2, t2) * 1e9 == pytest.approx(8000.0 - 1000.0 + 1000.0, rel=1e-6)            # (the block less its cavity, and the piece)
    assert not K.inside(np.array([[0.010, 0.010, 0.010]]), v2, t2).any() and K.inside(np.array([[0.002, 0.010, 0.010]]), v2, t2).all()
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("r")
    gmsh.model.occ.importShapes(str(tmp_path / "c.step"), highestDimOnly=True)
    gmsh.model.occ.synchronize()
    n = len(gmsh.model.getEntities(3))
    gmsh.finalize()
    assert n == 2                                                                              # (two solids: not one shell with pinch points)


def weld(parts):
    """Cubes whose shared corners are ONE vertex: what the surface of a result has where two pieces touch."""
    idx, vs, ts = {}, [], []
    for v, t in parts:
        loc = []
        for p in np.round(v, 9):
            k = tuple(p)
            if k not in idx:
                idx[k] = len(vs)
                vs.append(p)
            loc.append(idx[k])
        ts.append(np.array(loc)[t])
    return np.array(vs), np.vstack(ts)


def solids_in(path):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("r")
    gmsh.model.occ.importShapes(str(path), highestDimOnly=True)
    gmsh.model.occ.synchronize()
    n = len(gmsh.model.getEntities(3))
    gmsh.finalize()
    return n


def test_pieces_that_touch_along_an_edge_or_at_a_corner_are_written_as_separate_solids(tmp_path):
    for name, hi in (("edge", [20, 20, 10]), ("corner", [20, 20, 20])):
        lo = [10, 10, 0] if name == "edge" else [10, 10, 10]
        v, t = weld([cube([0, 0, 0], [10, 10, 10]), cube(lo, hi)])
        if name == "edge":
            assert len(np.unique(K.pieces(t))) == 1                            # (four triangles on one edge: one piece, and not a solid)
            v2, t2 = K.make_manifold(v, t)
            assert sorted(np.bincount(K.pieces(t2)).tolist()) == [12, 12] and len(v2) == len(v) + 2
        K.write_step(tmp_path / f"{name}.step", v, t, name)
        assert solids_in(tmp_path / f"{name}.step") == 2, name
        v3, t3 = K.read_surface(tmp_path / f"{name}.step")
        assert K.volume(v3, t3) * 1e9 == pytest.approx(2000.0, rel=1e-6), name
    v, t = cube([0, 0, 0], [10, 10, 10])
    assert K.make_manifold(v, t)[0] is v                                       # (a surface with no such edge is returned as it is)


def test_an_inside_out_file_is_turned_round(tmp_path):
    v, t = cube([0, 0, 0], [10, 10, 10])
    tview.write_stl(str(tmp_path / "inside_out.stl"), v, t[:, [0, 2, 1]])
    v2, t2 = K.read_surface(tmp_path / "inside_out.stl")
    assert K.volume(v2, t2) == pytest.approx(1e-6, rel=1e-6)


def test_pieces_that_only_touch_do_not_share_vertices():
    from types import SimpleNamespace

    from simwb.topopt.view import _split_touching

    tets = np.array([[0, 1, 2, 3], [0, 1, 4, 5]])                                              # (two tetrahedra that share only the edge 0-1)
    faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3), (0, 4, 1), (0, 1, 5), (0, 5, 4), (1, 4, 5)]
    own = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    v = np.arange(18, dtype=float).reshape(6, 3)
    v2, t2 = _split_touching(SimpleNamespace(tets=tets), v, np.array(faces), own)
    assert len(v2) == 8 and sorted(np.bincount(K.pieces(t2)).tolist()) == [4, 4]
    assert np.allclose(v2[np.unique(t2[own == 0])].min(axis=0), v[:4].min(axis=0))


# ---------------------------------------------------------------------------- the project
@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import simwb.project as mod

    importlib.reload(mod)
    return mod


@pytest.fixture
def block(P, tmp_path):
    """A topology study of the 100 x 20 x 20 mm slab: fixed at x = 0, loaded at x = 100, meshed coarse."""
    pr = P.create_project("Block", "topology_optimization", str(tmp_path / "p"))
    wait(pr.import_step(SLAB))
    fs = pr.faces()
    pr.add_bc("Wall", "fixed_support", [next(f["id"] for f in fs if f["centroid"][0] < 1e-6)])
    pr.add_bc("Load", "force", [next(f["id"] for f in fs if f["centroid"][0] > 0.0999)], {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -500.0})
    pr.set_mesh(preset="coarse")
    pr.set_settings(mass_percent=40.0, max_iterations=40)
    wait(pr.generate_mesh())
    return pr


def test_a_shape_is_added_listed_renamed_moved_and_removed(block, tmp_path):
    s = block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), mode="solid")
    assert s["name"] == "boss" and s["mode"] == "solid" and s["format"] == "stl" and s["frame"] == "model"
    assert s["volume_cm3"] == pytest.approx(3.2) and s["bbox_mm"] == [40.0, 0.0, 0.0, 60.0, 20.0, 8.0]
    assert (block.shapes_dir / f"{s['id']}.npz").exists() and block.state()["keep_shapes"][0]["name"] == "boss"
    assert "Keep shape 'boss'" in block.summary_text()
    s = block.update_keep_shape("boss", mode="empty", name="Clearance", shift_mm=[10, 0, 0])
    assert s["mode"] == "empty" and s["name"] == "Clearance" and s["bbox_mm"][0] == pytest.approx(50.0)
    with pytest.raises(ValueError, match="mode"):
        block.update_keep_shape("Clearance", mode="soft")
    with pytest.raises(ValueError, match="no keep shape 'x'"):
        block.update_keep_shape("x", mode="solid")
    block.remove_keep_shape("Clearance")
    assert block.keep_shapes() == [] and not list(block.shapes_dir.glob("*.npz")) and "keep_shapes" not in block.data


def test_shapes_are_saved_with_the_study(block, tmp_path, P):
    block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), name="Boss")
    block.save()
    again = P.Project(block.dir)
    assert [s["name"] for s in again.keep_shapes()] == ["Boss"] and again.keep_shapes()[0]["found"]
    z = P.export_project(block.id, str(tmp_path / "study.zip"))
    copy = P.import_project(str(z), str(tmp_path / "copy"))
    assert [s["name"] for s in copy.keep_shapes()] == ["Boss"] and copy.keep_shapes()[0]["found"]


def test_the_rules_for_a_shape(block, P, tmp_path):
    f = write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8])
    block.add_keep_shape(f, name="Boss")
    with pytest.raises(ValueError, match="exists already"):
        block.add_keep_shape(f, name="boss")
    assert block.add_keep_shape(f)["name"] == "boss 2"                       # (no name given: made from the file's, and not the same as another)
    with pytest.raises(ValueError, match="outside the part"):
        block.add_keep_shape(write_stl(tmp_path / "far.stl", [500, 0, 0], [520, 10, 10]))
    with pytest.raises(ValueError, match="mode must be"):
        block.add_keep_shape(f, mode="maybe", name="Other")
    with pytest.raises(ValueError, match="frame"):
        block.add_keep_shape(f, name="Other", frame="sideways")
    (tmp_path / "bad.stl").write_text("nothing")
    with pytest.raises(ValueError):
        block.add_keep_shape(tmp_path / "bad.stl", name="Bad")
    st = P.create_project("Static", "static_structural", str(tmp_path / "s"))
    wait(st.import_step(SLAB))
    with pytest.raises(ValueError, match="Topology optimisation"):
        st.add_keep_shape(f)


def test_a_shape_marks_the_solve_stale_and_follows_a_turn(block, tmp_path):
    block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), name="Boss")
    wait(block.solve())
    assert block.data["solve"]["status"] == "done"
    block.update_keep_shape("Boss", mode="empty")
    assert block.data["solve"]["status"] == "stale"
    c0 = np.mean(np.array(block.keep_shapes()[0]["bbox_mm"]).reshape(2, 3), axis=0)
    wait(block.rotate_geometry("z", 90.0))                                    # (the model turns about its middle: the shape turns with it)
    s = block.keep_shapes()[0]
    c1 = np.mean(np.array(s["bbox_mm"]).reshape(2, 3), axis=0)
    mid_before = np.array([50.0, 10.0, 10.0])
    d0, d1 = c0 - mid_before, c1 - np.array([50.0, 10.0, 10.0])
    assert np.allclose([-d0[1], d0[0], d0[2]], d1, atol=0.5), (c0, c1)
    assert block.keep_shapes()[0]["found"]


def test_the_optimiser_keeps_a_solid_shape_and_empties_an_empty_one(block, tmp_path):
    block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), mode="solid", name="Boss")
    pf = block.topopt_preflight()
    assert pf["ok"] and pf["kept_solid_share"] > 0.07                         # (the boss is 8 % of the block, and the walls at the ends)
    s = wait(block.solve())
    assert {k["name"] for k in s["topopt"]["kept_solid"]} >= {"Boss", "Wall", "Load"}
    rs = block.results()
    c = np.asarray(rs.nodes)[np.asarray(rs.tets)].mean(axis=1)
    d = np.asarray(rs.fields["Density"][1])
    inside = (c[:, 0] > 0.04) & (c[:, 0] < 0.06) & (c[:, 2] < 0.008)
    assert inside.sum() > 50 and d[inside].min() == pytest.approx(1.0)
    block.update_keep_shape("Boss", mode="empty")
    s = wait(block.solve())
    d = np.asarray(block.results().fields["Density"][1])
    assert d[inside].max() == 0.0                                             # (no material at all in an empty shape)
    from simwb import materials
    rho = materials.get_solid("aluminium_6061")["rho"]
    assert s["topopt"]["mass_kg_solid"] == pytest.approx(rho * (40e-6 - 3.2e-6), rel=0.03)      # (the part without the empty shape: the share to keep is of this mass)
    assert 0.35 < s["topopt"]["mass_fraction"] <= 0.41                                          # (it settles on the 40 % asked for; pieces that float and are emptied can leave it a little under in 40 iterations)
    assert s["topopt"]["linear_vs_quadratic"] is None


def test_an_empty_shape_on_a_support_is_refused(block, tmp_path):
    block.add_keep_shape(write_stl(tmp_path / "hole.stl", [0, 0, 0], [8, 20, 20]), mode="empty", name="Hole at the wall")
    pf = block.topopt_preflight()
    assert pf["ok"] is False and "Hole at the wall" in pf["message"] and "Wall" in pf["message"]


def test_the_shape_of_a_run_can_be_written_as_step_and_kept(block, tmp_path):
    wait(block.solve())
    v, t = block.topopt_shape_surface(0.5, smooth=True)
    out = tmp_path / "shape.step"
    n = K.write_step(out, v, t, "run")
    assert n > 100 and out.stat().st_size > 10_000
    v2, t2 = K.read_surface(out)
    assert K.volume(v2, t2) == pytest.approx(K.volume(v, t), rel=1e-4)
    vr, tr = block.topopt_shape_surface(0.5, smooth=False)
    s = block.add_keep_surface(vr, tr, mode="solid", name="Run 1")
    top = block.data["solve"]["summary"]["topopt"]
    assert s["format"] == "surface" and s["frame"] == "view"
    assert s["volume_cm3"] == pytest.approx(40.0 * top["mass_fraction_threshold"], rel=0.03)         # (the surface encloses the elements above the threshold: 40 cm3 is the block)
    block.set_settings(mass_percent=80.0)                                     # (the shape of the run may weigh more than the 40 % of the first run)
    wait(block.solve())                                                       # (the next run keeps what the last one found)
    kept = {k["name"]: k["share"] for k in block.data["solve"]["summary"]["topopt"]["kept_solid"]}
    assert kept["Run 1"] > 0.5 * top["mass_fraction_threshold"]


def test_an_empty_shape_that_cuts_the_part_in_two_is_refused_before_the_run(block, tmp_path):
    block.add_keep_shape(write_stl(tmp_path / "cut.stl", [30, -1, -1], [50, 21, 21]), mode="empty", name="Gap")
    pf = block.topopt_preflight()
    assert pf["ok"] is False and "'Gap'" in pf["message"] and "joins a load to a support" in pf["message"]
    assert any(c["level"] == "error" and "Gap" in c["message"] for c in block.check())                          # (the Setup checklist says it too)
    block.update_keep_shape("Gap", mode="solid")
    assert block.topopt_preflight()["ok"]


def test_a_move_is_checked_against_the_part_again(block, tmp_path):
    block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), name="Boss")
    s = block.update_keep_shape("Boss", shift_mm=[500, 0, 0])
    assert "outside the part" in s["note"]
    assert any(c["level"] == "warning" and "outside the part" in c["message"] for c in block.check())
    assert block.update_keep_shape("Boss", shift_mm=[-500, 0, 0])["note"] is None


def test_a_shape_file_that_is_gone_is_told_in_plain_words(block, tmp_path):
    s = block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), name="Boss")
    (block.shapes_dir / f"{s['id']}.npz").unlink()
    assert block.keep_shapes()[0]["found"] is False
    pf = block.topopt_preflight()
    assert pf["ok"] is False and "file of the shape 'Boss' is missing" in pf["message"]


def test_a_study_from_somebody_else_cannot_make_a_shape_delete_another_file(block, tmp_path, P):
    s = block.add_keep_shape(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8]), name="Boss")
    victim = tmp_path / "VICTIM.txt"
    victim.write_text("keep me")
    block.data["keep_shapes"][0]["file"] = "../../../" + victim.name                    # (what a crafted project.json could say)
    block.data["keep_shapes"][0]["file"] = os.path.relpath(victim, block.shapes_dir).replace("\\", "/")
    assert block.keep_shapes()[0]["found"] is False
    block.remove_keep_shape("Boss")
    assert victim.exists() and block.keep_shapes() == []
    for bad in ("..\\x.npz", "/etc/x.npz", "abc.npz", "0123456789.npz", "01234567.npy", "01234567.npz/../x"):
        with pytest.raises(ValueError, match="not one this program wrote"):
            block._shape_path({"file": bad})
    assert block._shape_path({"file": s["id"] + ".npz"}).name == s["id"] + ".npz"


def test_the_message_for_a_cut_names_the_shape_that_cuts(block, tmp_path):
    block.add_keep_shape(write_stl(tmp_path / "slot.stl", [60, 5, 12], [70, 15, 20]), mode="empty", name="Slot")
    block.add_keep_shape(write_stl(tmp_path / "cut.stl", [30, -1, -1], [50, 21, 21]), mode="empty", name="Gap")
    pf = block.topopt_preflight()
    assert pf["ok"] is False and "'Gap'" in pf["message"] and "'Slot'" not in pf["message"]


def test_inputs_of_the_shape_tools(block, tmp_path):
    f = write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8])
    with pytest.raises(ValueError, match="Scale must be a number"):
        block.add_keep_shape(f, name="A", scale="abc")
    assert block.add_keep_shape(f, name="B", mode="EMPTY")["mode"] == "empty"
    assert block.update_keep_shape("B", mode=" Solid ")["mode"] == "solid"
    with pytest.raises(ValueError, match="100 m"):
        block.update_keep_shape("B", shift_mm=[1e308, 0, 0])


def test_the_names_of_the_shapes_of_a_run_count_up(block):
    wait(block.solve())
    v, t = block.topopt_shape_surface(0.5, smooth=False)
    names = [block.add_keep_surface(v, t, stem="Shape of the run at 50 %")["name"] for _ in range(3)]
    assert names == ["Shape of the run at 50 %", "Shape of the run at 50 % 2", "Shape of the run at 50 % 3"]


def test_names_are_one_line_of_text(block, tmp_path):
    f = write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8])
    assert block.add_keep_shape(f, name="Two\nlines\x00 here")["name"] == "Two lines here"
    with pytest.raises(ValueError, match="1 to 60"):
        block.add_keep_shape(f, name="x" * 61)


def test_the_shape_of_the_last_run_can_be_saved_after_the_setup_changed(block, tmp_path):
    from simwb import tools

    wait(block.solve())
    block.add_keep_surface(*block.topopt_shape_surface(0.5, smooth=False), name="Run 1")                          # (marks the solve stale)
    assert block.data["solve"]["status"] == "stale"
    v, t = block.topopt_shape_surface(0.5)
    assert len(t) > 100
    out = tmp_path / "late.step"
    r = json.loads(tools.call("export_optimised_shape", block, {"path": str(out)}))
    assert r["format"] == "step" and out.exists() and r["faces"] > 100
    v2, t2 = K.read_surface(out)
    assert K.volume(v2, t2) == pytest.approx(K.volume(v, t), rel=1e-3)


def test_the_export_tool_says_what_is_wrong(block, tmp_path):
    from simwb import tools

    wait(block.solve())
    for args, words in (({"path": str(tmp_path / "a.step"), "threshold": "abc"}, "must be a number"), ({"path": str(tmp_path / "a.step"), "threshold": 1.5}, "between 0 and 1"),
                        ({"path": str(tmp_path / "a.stl"), "format": "step"}, "make them the same")):
        assert words in tools.call("export_optimised_shape", block, args)
    assert not list(tmp_path.glob("a.*"))


def test_the_tools_and_the_assistant(block, tmp_path):
    from simwb import tools

    names = [t[0] for t in tools.TOOLS]
    assert {"add_keep_shape", "update_keep_shape", "remove_keep_shape", "list_keep_shapes", "export_optimised_shape"} <= set(names)
    r = json.loads(tools.call("add_keep_shape", block, {"path": str(write_stl(tmp_path / "boss.stl", [40, 0, 0], [60, 20, 8])), "mode": "empty", "name": "Slot"}))
    assert r["shape"]["mode"] == "empty" and json.loads(tools.call("list_keep_shapes", block, {}))["shapes"][0]["name"] == "Slot"
    assert json.loads(tools.call("update_keep_shape", block, {"shape": "Slot", "mode": "solid"}))["shape"]["mode"] == "solid"
    assert "unknown argument" in tools.call("add_keep_shape", block, {"path": "x.stl", "colour": "red"})
    assert json.loads(tools.call("remove_keep_shape", block, {"shape": "Slot"}))["shapes"] == []
    assert "Find the shape first" in tools.call("export_optimised_shape", block, {"path": str(tmp_path / "s.step")})
    assert "add_keep_shape" in tools.SYSTEM_PROMPT
