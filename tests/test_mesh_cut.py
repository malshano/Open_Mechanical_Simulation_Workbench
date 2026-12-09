"""The flat cut of the Mesh step (#83): the cells are clipped at the plane. On meshes made here (tetrahedra, hexahedra, a polyhedron, wall-layer prisms),
so that the section is known exactly and no OpenFOAM is needed: the cut face lies on the plane, its area is that of the section, each polygon has the value
of its own cell, the outlines are the cells' own, and the whole-cell view stays as a choice."""
import base64
import time

import numpy as np
import pytest

from simwb import meshslice, meshviz
from test_hexmesh import _project, workspace  # noqa: F401
from test_layers_mesh import display as layered_arrays
from test_meshviews import grid_polymesh


def arr(d, key, dtype=np.float32):
    return np.frombuffer(base64.b64decode(d[key]), dtype)


def cut_face(d):
    """(corners (n, 3, 3), value (n)) of the triangles of the cut face."""
    pos = arr(d, "positions").reshape(-1, 3).astype(float)
    idx = arr(d, "indices", np.uint32).reshape(-1, 3)
    n = d["n_cut_tris"]
    return pos[idx[:n]], arr(d, "values")[:n].astype(float)


def outlines(d, axis, at):
    """The outline segments that lie on the cut face."""
    L = arr(d, "edge_lines").reshape(-1, 2, 3).astype(float)
    return L[np.abs(L[:, :, axis] - at).max(1) < 1e-8]


def area_vectors(pos, idx):
    return np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]]) / 2


def area(tris):
    return float(np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1).sum() / 2)


def closed(d):
    """The drawn surface (cut face and what is left of the outside) has no hole: its area vectors add up to nothing."""
    S = area_vectors(arr(d, "positions").reshape(-1, 3).astype(float), arr(d, "indices", np.uint32).reshape(-1, 3).astype(int))
    return float(np.linalg.norm(S.sum(0))) < 1e-6 * float(np.abs(S).sum())


def tet_grid(xs, ys, zs):
    """Nodes and tetrahedra (six per box, one diagonal each) of a box mesh."""
    nx, ny, nz = len(xs), len(ys), len(zs)
    nodes = np.array([[x, y, z] for x in xs for y in ys for z in zs], float)
    pid = lambda i, j, k: (i * ny + j) * nz + k  # noqa: E731
    paths = ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0))
    tets = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            for k in range(nz - 1):
                for path in paths:
                    c = [i, j, k]
                    t = [pid(*c)]
                    for a in path:
                        c[a] += 1
                        t.append(pid(*c))
                    tets.append(t)
    tets = np.array(tets)
    p = nodes
    neg = np.einsum("ij,ij->i", np.cross(p[tets[:, 1]] - p[tets[:, 0]], p[tets[:, 2]] - p[tets[:, 0]]), p[tets[:, 3]] - p[tets[:, 0]]) < 0
    tets[neg] = tets[neg][:, [0, 2, 1, 3]]
    return nodes, tets


XS, YS, ZS = [0, 1e-3, 2e-3, 4e-3, 8e-3], [0, 2e-3, 3e-3, 6e-3], [0, 2e-3, 4e-3]


def tet_project(workspace, tmp_path):
    pr = _project(workspace, tmp_path)
    fluid = next(b["id"] for b in pr.bodies() if b["role"] == "fluid")
    nodes, tets = tet_grid(XS, YS, ZS)
    pr.mesh_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(pr.mesh_dir / "mesh.npz", nodes=nodes, tets=tets.astype(np.int32), tet_vol=np.full(len(tets), fluid),
                        tris=np.zeros((0, 3), np.int32), tri_surf=np.zeros(0, np.int64), quality=np.linspace(0.1, 1.0, len(tets)))
    return pr, nodes, tets


def hex_project(workspace, tmp_path, monkeypatch, pm=None):
    import simwb.solvers.openfoam.foamio as foamio
    from simwb.solvers.openfoam.results_loader import display_mesh, display_points

    pm = pm or grid_polymesh(XS, YS, ZS)
    dm = display_mesh(pm)
    pts, tets = display_points(pm["points"], dm), dm["tets"]
    # the outer surface and the piece each triangle of it belongs to, as hexmesh.display_arrays keeps them
    faces = np.sort(tets[:, :3], axis=1)
    _, inv, cnt = np.unique(faces, axis=0, return_inverse=True, return_counts=True)
    outer = np.flatnonzero(cnt[inv.ravel()] == 1)
    tris = tets[outer][:, [0, 2, 1]]                                   # (face 3 of a tetrahedron, outwards)
    pr = _project(workspace, tmp_path)
    fluid = next(b["id"] for b in pr.bodies() if b["role"] == "fluid")
    pr.mesh_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(pr.mesh_dir / "mesh.npz", nodes=pts, tets=tets.astype(np.int32), tet_vol=np.full(len(tets), fluid), tris=tris.astype(np.int32),
                        tri_surf=np.full(len(tris), pr.faces()[0]["id"]), tri_owner=outer, quality=np.ones(len(tets), np.float32),
                        zone_tris=np.zeros((0, 3), np.int32), zone_tri_zone=np.zeros(0, np.int32), hex=np.array([1]))
    monkeypatch.setattr(foamio, "read_polymesh", lambda _d: pm)
    return pr


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_a_tetrahedral_mesh_is_cut_flat_and_each_polygon_has_its_cells_value(workspace, tmp_path, axis):
    pr, nodes, tets = tet_project(workspace, tmp_path)
    hi = nodes.max(0)
    at = float(0.37 * hi[axis])
    d = pr.mesh_view("xyz"[axis], at, False, None, "size")
    tri, val = cut_face(d)
    assert d["cut_style"] == "flat" and len(tri) > 0
    assert np.abs(tri[:, :, axis] - np.float32(at)).max() == 0                          # every corner of the cut face is on the plane
    assert arr(d, "positions").reshape(-1, 3)[:, axis].max() <= np.float32(at)          # and nothing sticks out past it
    u, v = [a for a in range(3) if a != axis]
    assert area(tri) == pytest.approx(hi[u] * hi[v], rel=1e-6)
    assert closed(d)
    size = meshviz.cell_metrics(nodes, tets, ("size",))["size"]
    c = tri.mean(1)
    A = nodes[tets]
    inv = np.linalg.inv(np.stack([A[:, i] - A[:, 0] for i in (1, 2, 3)], 2))
    for p, value in zip(c, val):                                                        # the cell that holds the polygon, found on its own
        q = p.copy()
        q[axis] = at - 1e-9
        b = np.einsum("nij,nj->ni", inv, q - A[:, 0])
        cell = int(np.argmax(np.minimum(b.min(1), 1 - b.sum(1))))
        assert value == pytest.approx(size[cell], rel=1e-5)
    crossed = ((nodes[tets][:, :, axis] < at).any(1) & (nodes[tets][:, :, axis] > at).any(1)).sum()
    assert d["n_cut_cells"] == crossed


def test_hexahedra_show_one_outline_each_and_not_their_display_pieces(workspace, tmp_path, monkeypatch):
    pr = hex_project(workspace, tmp_path, monkeypatch)
    at = 2.9e-3                                                                         # (in the third layer of cells along x)
    d = pr.mesh_view("x", at, False, None, "size")
    tri, val = cut_face(d)
    assert np.abs(tri[:, :, 0] - np.float32(at)).max() == 0 and closed(d)
    assert area(tri) == pytest.approx(YS[-1] * ZS[-1], rel=1e-6)
    dy, dz = np.diff(YS), np.diff(ZS)
    assert d["n_cut_cells"] == len(dy) * len(dz)
    c = tri.mean(1)
    j, k = np.searchsorted(YS, c[:, 1]) - 1, np.searchsorted(ZS, c[:, 2]) - 1
    assert val == pytest.approx(np.cbrt((XS[3] - XS[2]) * dy[j] * dz[k]) * 1000, rel=1e-5)      # each polygon: the size of its own cell, mm
    L = outlines(d, 0, at)
    along = np.abs(L[:, 1] - L[:, 0])[:, 1:]
    assert (along.min(1) < 1e-8).all()                                                  # only the grid lines: no diagonal of the splitting
    assert along.sum() == pytest.approx(len(YS) * ZS[-1] + len(ZS) * YS[-1], rel=1e-5)   # each of them once


def test_a_plane_along_faces_of_the_mesh_takes_the_cells_below_once(workspace, tmp_path, monkeypatch):
    pr = hex_project(workspace, tmp_path, monkeypatch)
    d = pr.mesh_view("x", XS[2], False, None, "size")
    tri, val = cut_face(d)
    assert area(tri) == pytest.approx(YS[-1] * ZS[-1], rel=1e-6) and closed(d)
    j, k = np.searchsorted(YS, tri.mean(1)[:, 1]) - 1, np.searchsorted(ZS, tri.mean(1)[:, 2]) - 1
    assert val == pytest.approx(np.cbrt((XS[2] - XS[1]) * np.diff(YS)[j] * np.diff(ZS)[k]) * 1000, rel=1e-5)
    L = outlines(d, 0, XS[2])
    assert (np.abs(L[:, 1] - L[:, 0])[:, 1:].min(1) < 1e-8).all()
    assert np.abs(L[:, 1] - L[:, 0]).sum() == pytest.approx(len(YS) * ZS[-1] + len(ZS) * YS[-1], rel=1e-5)


def test_the_whole_cell_view_keeps_whole_cells(workspace, tmp_path, monkeypatch):
    pr = hex_project(workspace, tmp_path, monkeypatch)
    d = pr.mesh_view("x", 2.9e-3, False, None, "size", None, "whole")
    pos = arr(d, "positions").reshape(-1, 3)
    assert d["cut_style"] == "whole" and "edge_lines" not in d
    assert pos[:, 0].max() == pytest.approx(XS[2])          # the cells from 2 to 4 mm have their centre beyond the cut: not drawn, not in part
    assert pr.mesh_view("x", 3.1e-3, False, None, "size", None, "whole")["n_tris"] > d["n_tris"]
    assert pr.mesh_view("x", 2.9e-3, False, None, "size")["cut_style"] == "flat"        # the default (and not the picture kept for "whole")
    with pytest.raises(ValueError, match="cut_style"):
        pr.mesh_view("x", 2.9e-3, False, None, "size", None, "jagged")


def hexagonal_prism(radius=1e-3, height=2e-3):
    a = np.arange(6) * np.pi / 3
    ring = np.c_[radius * np.cos(a), radius * np.sin(a)]
    pts = np.vstack([np.c_[ring, np.zeros(6)], np.c_[ring, np.full(6, height)]])
    faces = [np.arange(6)[::-1], np.arange(6) + 6] + [np.array([i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6]) for i in range(6)]
    return {"points": pts, "faces": None, "poly_faces": faces, "owner": np.zeros(8, int), "neighbour": np.zeros(0, int), "n_cells": 1}


def test_a_polyhedron_is_cut_to_one_outline():
    from simwb.solvers.openfoam.results_loader import display_mesh, display_points

    pm = hexagonal_prism()
    dm = display_mesh(pm)
    pts, tets = display_points(pm["points"], dm), dm["tets"]
    s = meshslice.flat_cut(pts, tets, tets[:, [0, 2, 1]], np.arange(len(tets)), np.ones(len(tets), bool), 2, 0.7e-3)
    tri = s["points"][s["tris"][:s["n_cut"]]]
    assert area(tri) == pytest.approx(1.5 * np.sqrt(3) * 1e-6, rel=1e-9)
    L = s["points"][s["lines"]]
    L = L[np.abs(L[:, :, 2] - 0.7e-3).max(1) < 1e-12]
    assert np.linalg.norm(L[:, 1] - L[:, 0], axis=1).sum() == pytest.approx(6e-3, rel=1e-9)     # the hexagon, no line to the centre


def test_wall_layer_prisms_are_cut_with_the_colour_of_their_layer(workspace, tmp_path, monkeypatch):
    pr = _project(workspace, tmp_path)
    a = layered_arrays(monkeypatch, tmp_path)
    pr.mesh_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(pr.layered_path, **a)
    a["tet_vol"][:] = next(b["id"] for b in pr.bodies() if b["role"] == "fluid")
    np.savez_compressed(pr.layered_path, **a)
    split = meshslice.split_mask(a)
    assert split.sum() == 16 and not split[a["tet_layer"] == 0].any()                   # two prisms of 8 pieces; the tetrahedron is itself
    assert (meshslice.split_mask({k: v for k, v in a.items() if k != "n_points"}) == split).all()     # (a mesh stored before n_points was)
    nodes = a["nodes"]
    lo, hi = nodes[:, 2].min(), nodes[:, 2].max()
    P = nodes[:int(a["n_points"])]
    levels = np.unique(np.round(P[:, 2], 9))
    at = float(0.5 * (levels[0] + levels[1]))                                           # (half way up the first layer)
    d = pr.mesh_view("z", at, False, None, "layers")
    tri, val = cut_face(d)
    assert np.abs(tri[:, :, 2] - np.float32(at)).max() == 0 and lo < at < hi
    assert area(tri) == pytest.approx(0.5, rel=1e-5)                                    # the triangle of the stack
    assert set(val) == {1.0} and d["present"] == [1] and d["n_cut_cells"] == 1
    L = outlines(d, 2, np.float32(at))
    assert np.linalg.norm(L[:, 1] - L[:, 0], axis=1).sum() == pytest.approx(2 + np.sqrt(2), rel=1e-5)  # its three sides only


def test_the_cut_of_the_mesh_report_is_the_flat_one(workspace, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from simwb import meshreport

    app = QApplication.instance() or QApplication([])  # noqa: F841
    pr = hex_project(workspace, tmp_path, monkeypatch)
    seen = []
    real = pr.mesh_view
    monkeypatch.setattr(pr, "mesh_view", lambda *a, **k: seen.append(real(*a, **k)) or seen[-1])
    img = meshreport.render_section(pr, "x", 0.5, "size", at_body=False, zoom=None)
    assert seen[0]["cut_style"] == "flat" and img.width() == 560
    assert len({img.pixel(x, y) for x in range(8, 552, 3) for y in range(8, 330, 3)}) > 3


# ------------------------------------------------------------------------------------------------------------------ the window
from qt_support import ctl, from_thread  # noqa: E402,F401
from test_qt_mesh import open_mesh  # noqa: E402
from test_qt_results import solved  # noqa: E402,F401


def test_the_mesh_step_cuts_flat_and_offers_whole_cells(ctl, solved):  # noqa: F811
    c = open_mesh(ctl, solved)
    pn = c.win.panels["mesh"]
    assert not pn.style_box.isEnabled()                                                 # (a choice about the cut: none without one)
    r = c.do("mesh.view", {"cut": "x", "position": 0.5})["result"]
    assert r["style"] == "flat" and pn.style_btns["flat"].isChecked() and pn.style_box.isEnabled()
    info = c.win.view.overlay_info
    assert info["cut_style"] == "flat" and info["edge_lines"] > 0 and info["cut_cells"] > 0
    until = time.time() + 0.3                                                          # (the fit of a new view is done again once the layout settled)
    while time.time() < until:
        c.app.processEvents()
        time.sleep(0.02)
    camera = c.win.view.camera()
    r = c.do("mesh.view", {"style": "whole"})["result"]
    info = c.win.view.overlay_info
    assert r["style"] == "whole" and info["cut_style"] == "whole" and "edge_lines" not in info
    assert c.win.view.camera() == camera                                                # (another way to cut: the view stays)
    c.widget_do("mesh.cut_style.flat", "click")
    assert c.win.view.overlay_info["cut_style"] == "flat"
    c.do("mesh.view", {"cut": "off"})
    assert "cut_style" not in c.win.view.overlay_info and not pn.style_box.isEnabled()


def test_both_ends_of_the_slider_show_something(workspace, tmp_path, monkeypatch):
    pr = hex_project(workspace, tmp_path, monkeypatch)
    for style in ("flat", "whole"):
        low = pr.mesh_view("x", 0.0, False, None, "size", None, style)
        high = pr.mesh_view("x", XS[-1], False, None, "size", None, style)
        assert low["n_tris"] > 0 and high["n_tris"] > 0 and low["min"] > 0, style
    tri, _ = cut_face(pr.mesh_view("x", 0.0, False, None, "size"))
    assert area(tri) == pytest.approx(YS[-1] * ZS[-1], rel=1e-5) and tri[:, :, 0].max() < XS[1] * 1e-3       # (the first layer of cells, just past the end face)


def test_the_choice_is_in_the_section_bar_in_sight_and_follows_the_panel(ctl, solved):  # noqa: F811
    c = open_mesh(ctl, solved)
    c.do("window.resize", {"width": 1366, "height": 768})
    c.do("mesh.view", {"cut": "x", "position": 0.5})
    c._settle()
    w, bar = c.win, c.win.view.secbar
    assert bar.style_btns["flat"].isEnabled() and bar.style_btns["flat"].isChecked()
    for k, b in bar.style_btns.items():
        assert b.isVisibleTo(w) and b.text() in ("Flat cut", "Whole cells")
        r = b.mapTo(w, b.rect().topLeft())
        assert 0 <= r.y() and r.y() + b.height() <= w.height() and r.x() + b.width() <= w.width(), (k, r, w.size())     # (on the screen, no scrolling)
        assert w.view.rect().contains(b.mapTo(w.view, b.rect().center()))                                                 # (and in the 3D view)
    assert c.do("view.section")["result"]["style"] == "flat"
    c.widget_do("viewbar.section.whole", "click")                                       # (the bar drives the panel and the picture)
    assert w.panels["mesh"].cut_style == "whole" and w.view.overlay_info["cut_style"] == "whole"
    assert bar.style_btns["whole"].isChecked() and w.panels["mesh"].style_btns["whole"].isChecked()
    c.do("mesh.view", {"style": "flat"})                                                # (the panel, or the assistant, drives the bar)
    assert bar.style_btns["flat"].isChecked() and not bar.style_btns["whole"].isChecked()
    w.panels["mesh"].poor_chk.setChecked(True)                                          # (cells below a quality are drawn whole, with no cut)
    c._settle()
    assert not bar.style_btns["flat"].isEnabled() and not w.panels["mesh"].style_box.isEnabled()
    assert "without a cut" in bar.style_btns["flat"].toolTip() and "without a cut" in w.panels["mesh"].style_btns["flat"].toolTip()
    w.panels["mesh"].poor_chk.setChecked(False)
    c._settle()
    assert bar.style_btns["flat"].isEnabled() and w.panels["mesh"].style_box.isEnabled()
    c.do("mesh.view", {"cut": "off"})
    c._settle()
    assert not bar.style_btns["flat"].isEnabled() and "Choose X, Y or Z" in bar.style_btns["flat"].toolTip()


def test_whole_cells_start_with_the_first_full_row_not_one_cell():
    """At the low end of the slider a whole-cell cut on a tetrahedral mesh kept one cell (the lowest centre): a speck. It keeps the first row."""
    nodes, tets = tet_grid(XS, YS, ZS)
    split = meshslice.split_mask({"tets": tets})
    for axis, xs in ((0, XS), (1, YS), (2, ZS)):
        pos = meshslice.inside(nodes, tets, split, axis, 0.0, "whole")
        centres = meshslice.cell_centres(nodes, tets, split, axis)
        first_slab = nodes[tets].mean(1)[:, axis] < xs[1]                                   # (the cells of the first row of the grid)
        kept = centres <= pos
        assert first_slab.sum() > 1 and kept[first_slab].all(), axis                        # (the whole row is there, not one cell)
        assert kept.sum() < 2 * first_slab.sum() and pos < xs[1] * 1.5 + 1e-12              # (and not far into the mesh)
    far = meshslice.inside(nodes, tets, split, 0, XS[-1] * 0.9, "whole")
    assert far == XS[-1] * 0.9                                                              # (a plane inside the mesh is left where it is)
    assert meshslice.inside(nodes, tets, split, 0, 0.0, "flat") == pytest.approx(1e-6 * XS[-1])


def test_whole_cells_at_the_low_end_show_a_row_in_the_view(workspace, tmp_path):
    pr, nodes, tets = tet_project(workspace, tmp_path)
    low = pr.mesh_view("x", 0.0, False, None, "size", None, "whole")
    one = len(tets[meshslice.cell_centres(nodes, tets, meshslice.split_mask({"tets": tets}), 0) <= 0.2e-3])      # (what the first centre alone would keep)
    assert low["n_tris"] > 4 * max(one, 1) and low["n_tris"] > 20
