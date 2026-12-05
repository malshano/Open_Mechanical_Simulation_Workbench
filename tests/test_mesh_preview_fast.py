"""The mesh preview is ready the moment the mesh job ends, in every study type, and a failure to draw it is said where it is seen.

Before: the window worked the picture out on its own thread after the job (the outside of the mesh by sorting every cell face twice), which froze it
for seconds on a large mesh, did it again at every redraw, and showed a failure only as ten seconds of small text in the status bar."""
import time

import numpy as np
import pytest
from qt_support import EXAMPLES, ctl, from_thread  # noqa: F401

import simwb.project as P
from simwb.results import boundary_from_tets


def _grid_tets(n=10, seed=1):
    """A cube of n^3 cells cut into six tetrahedra each (they fit together across cells), node numbers and cells in random order (as a mesher leaves them)."""
    import itertools

    g = np.arange((n + 1) ** 3).reshape(n + 1, n + 1, n + 1)
    tets = []
    for perm in itertools.permutations(range(3)):               # (the six paths along the edges from one corner of a cell to the opposite one)
        step = [np.zeros(3, int)]
        for ax in perm:
            nxt = step[-1].copy()
            nxt[ax] = 1
            step.append(nxt)
        tets.append(np.stack([g[s[0]:n + s[0], s[1]:n + s[1], s[2]:n + s[2]].ravel() for s in step], axis=1))
    tets = np.vstack(tets).astype(np.int32)
    rng = np.random.default_rng(seed)
    tets = rng.permutation(tets.max() + 1)[tets].astype(np.int32)
    return tets[rng.permutation(len(tets))], rng


def _old_boundary(tets):
    loc = np.array([[1, 2, 3], [0, 3, 2], [0, 1, 3], [0, 2, 1]])
    F = tets[:, loc].reshape(-1, 3)
    cells = np.repeat(np.arange(len(tets)), 4)
    _, inv, cnt = np.unique(np.sort(F, axis=1), axis=0, return_inverse=True, return_counts=True)
    once = cnt[inv.ravel()] == 1
    return F[once], cells[once]


def _old_owner(m):
    loc = np.array([[1, 2, 3], [0, 3, 2], [0, 1, 3], [0, 2, 1]])
    F = np.sort(m["tets"][:, loc].reshape(-1, 3).astype(np.int64), axis=1)
    cells = np.repeat(np.arange(len(m["tets"])), 4)
    T = np.sort(m["tris"].astype(np.int64), axis=1)
    _, inv = np.unique(np.vstack([F, T]), axis=0, return_inverse=True)
    inv = inv.ravel()
    first = np.full(inv.max() + 1, -1)
    first[inv[: len(F)][::-1]] = cells[::-1]
    own = first[inv[len(F):]]
    own[own < 0] = 0
    return own


def test_the_faster_outside_of_the_mesh_is_the_same_as_the_old_one():
    tets, rng = _grid_tets()
    new, old = boundary_from_tets(tets), _old_boundary(tets)
    assert len(old[0]) == 6 * 2 * 10 * 10 and np.array_equal(new[0], old[0]) and np.array_equal(new[1], old[1])       # (the six sides, two triangles a square)
    m = {"tets": tets, "tris": old[0][rng.permutation(len(old[0]))][:300]}
    assert np.array_equal(P._owner_of_tris(m), _old_owner(m))
    m["tris"] = np.vstack([m["tris"], [[0, 1, 2]]])                                           # (a triangle no cell has: owner 0 as before)
    assert np.array_equal(P._owner_of_tris(m), _old_owner(m))


def test_node_numbers_too_large_to_pack_still_work():
    tets, _ = _grid_tets(4)
    big = tets.astype(np.int64) + (1 << 22)                                                   # (more than 21 bits each: the old way)
    assert np.array_equal(boundary_from_tets(big)[1], boundary_from_tets(tets)[1])


def _wait(job, timeout=300):
    assert job.wait(timeout) and job.status == "done", (job.error, job.log[-5:])


@pytest.fixture
def bracket(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import importlib

    importlib.reload(P)
    pr = P.create_project("Bracket", "static_structural")
    _wait(pr.import_step(EXAMPLES / "camera_mount.step"))
    pr.set_mesh(preset="coarse")
    return pr


def test_the_mesh_job_prepares_the_picture_and_the_cells(bracket):
    pr = bracket
    assert not pr.__dict__.get("_view_cache")
    _wait(pr.generate_mesh())
    assert pr.__dict__["_view_cache"] and pr.__dict__["_metrics_cache"]                       # (made on the job's own thread, before it ended)
    t = time.time()
    d = pr.mesh_view(None, None, False, None, "quality")
    assert time.time() - t < 0.05 and d["n_tris"] > 0
    assert pr.mesh_metrics() is pr.mesh_metrics()


def test_the_picture_is_ready_before_the_status_says_ready(bracket):
    pr = bracket
    job = pr.generate_mesh()
    seen = None
    t = time.time()
    while time.time() - t < 300 and job.status not in ("done", "failed"):
        if pr.data["mesh"].get("status") == "ready" and seen is None:
            seen = bool(pr.__dict__.get("_view_cache")) and bool(pr.__dict__.get("_metrics_cache"))
        time.sleep(0.002)
    _wait(job)
    if seen is None:
        seen = bool(pr.__dict__.get("_view_cache")) and bool(pr.__dict__.get("_metrics_cache"))
    assert seen                                                                              # (the window redraws the moment it sees "ready")
    assert any("Mesh ready" in str(x) for x in job.log[-3:])                                 # (the log ends with the result, not with the preparing line)


def test_the_topology_check_is_made_by_the_mesh_job_not_the_window(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    import importlib

    importlib.reload(P)
    pr = P.create_project("Topo", "topology_optimization")
    _wait(pr.import_step(EXAMPLES / "topology_bracket.step"))
    pr.set_mesh(preset="coarse")
    assert getattr(pr, "_topo_pf", None) is None
    _wait(pr.generate_mesh())
    assert pr._topo_pf is not None                                                           # (made before "ready", on the job's thread)
    t = time.time()
    pf = pr.topopt_preflight()
    assert time.time() - t < 0.05 and pf is pr._topo_pf[1]


def test_a_new_mesh_is_not_drawn_from_the_old_picture(bracket):
    pr = bracket
    _wait(pr.generate_mesh())
    first = pr.mesh_view(None, None, False, None, "quality")
    pr.set_mesh(preset="medium")
    _wait(pr.generate_mesh())
    second = pr.mesh_view(None, None, False, None, "quality")
    assert second["n_tris"] != first["n_tris"] and second["positions"] != first["positions"]


def test_a_kept_picture_is_not_changed_by_the_caller(bracket):
    pr = bracket
    _wait(pr.generate_mesh())
    d = pr.mesh_view(None, None, False, None, "size")
    d["range"] = "changed by a caller"
    d.pop("positions")
    assert pr.mesh_view(None, None, False, None, "size")["range"] != "changed by a caller"


def wait(c, t=600):
    assert from_thread(c.app, lambda: c.wait_idle(t), t + 20)["idle"]
    c._settle()


@pytest.mark.parametrize("study,example", [("heat_conduction", "heated_plate.step"), ("static_structural", "camera_mount.step"),
                                           ("vibration_modal", "camera_mount.step"), ("external_aero", "bench_flat_plate.step"),
                                           ("topology_optimization", "topology_bracket.step")])
def test_the_preview_is_there_when_the_mesh_is_done_in_every_study_type(ctl, study, example):
    c = ctl
    c.do("study.example", {"study": study, "example": example})
    wait(c)
    c.do("step.go", {"step": "mesh"})
    c.do("mesh.generate")
    wait(c)
    ov = c.state()["view"]["overlay"]
    assert ov["kind"] == "scalar" and ov["name"] == "Cell quality" and ov["triangles"] > 100, ov
    t = time.time()
    c.win.update_view()
    assert time.time() - t < 1.0                                                            # (drawn from the kept picture)
    assert c.win.view.stats()["bounds"] is not None


def test_a_mesh_that_cannot_be_drawn_says_so_and_shows_the_model(ctl, monkeypatch):
    c = ctl
    c.do("study.example", {"study": "static_structural", "example": "camera_mount.step"})
    wait(c)
    c.do("step.go", {"step": "mesh"})
    c.do("mesh.generate")
    wait(c)
    assert c.state()["view"]["overlay"]["kind"] == "scalar"

    def broken(*a, **k):
        raise ValueError("the mesh file is damaged")

    real = c.engine.mesh_payload
    monkeypatch.setattr(c.engine, "mesh_payload", broken)
    c.win.update_view()
    notes = [t for t in c.win.toasts.history if t["kind"] == "error"]
    assert notes and "Cannot draw the mesh: the mesh file is damaged" in notes[-1]["text"]
    assert c.state()["view"]["overlay"]["kind"] == "none" and c.win.view.stats()["geometry_visible"]      # (the model, not a blank or half-changed view)
    n = len(c.win.toasts.history)
    c.win.update_view()
    assert len(c.win.toasts.history) == n                                                   # (the same cause: not shown again at every redraw)
    monkeypatch.setattr(c.engine, "mesh_payload", real)
    c.win.update_view()
    assert c.state()["view"]["overlay"]["kind"] == "scalar" and c.win._draw_error is None


def test_unique_rows_is_np_unique_with_axis_0_only_faster():
    from simwb import rowsets

    rng = np.random.default_rng(3)
    rows = np.sort(rng.integers(0, 40, (5000, 3)), axis=1)
    for big in (0, 1 << 22):                                                              # (small numbers: packed; large ones: the general way)
        r = rows + big
        a = np.unique(r, axis=0, return_inverse=True, return_counts=True)
        b = rowsets.unique_rows(r, return_inverse=True, return_counts=True)
        assert np.array_equal(a[0], b[0]) and np.array_equal(np.ravel(a[1]), b[1]) and np.array_equal(a[2], b[2])
        assert np.array_equal(np.unique(r, axis=0), rowsets.unique_rows(r))
    assert rowsets.unique_rows(rows[:0]).shape == (0, 3)
