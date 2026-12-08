"""Looking at an optimised shape: the part of the mesh whose density is above a threshold, as a result set that the 3D view and the cut tools already draw.
No Qt here, so it can be checked on its own."""
from __future__ import annotations

import numpy as np

from ..results import ResultSet, boundary_from_tets


def subset(rs: ResultSet, keep) -> ResultSet:
    """The elements of rs selected by `keep` (a mask or indices) as a result set of their own, with their outside faces: the shape."""
    idx = np.flatnonzero(keep) if np.asarray(keep).dtype == bool else np.asarray(keep, np.int64)
    tets = rs.tets[idx]
    tris, cells = boundary_from_tets(tets)
    fields = {}
    for k, (loc, arr, unit) in rs.fields.items():
        a = np.asarray(arr)
        fields[k] = (loc, a[idx] if loc == "cell" and len(a) == len(rs.tets) else a, unit)
    return ResultSet(rs.nodes, tets, rs.tet_region[idx], rs.regions, fields, tris, cells, np.zeros(len(tris), np.int32), ["shape"])


def live_base(nodes, tets, density) -> ResultSet:
    """A result set holding only the density of a run that is still going (no faces yet): `subset` of it is the shape so far."""
    n = len(tets)
    return ResultSet(nodes, tets, np.zeros(n, np.int32), ["part"], {"Density": ("cell", np.asarray(density, np.float32), "-")},
                     np.zeros((0, 3), np.int64), np.zeros(0, np.int64), np.zeros(0, np.int32), [])


def volumes(nodes, tets) -> np.ndarray:
    p = np.asarray(nodes, float)[tets]
    return np.abs(np.einsum("ij,ij->i", np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), p[:, 3] - p[:, 0])) / 6.0


def share_above(nodes, tets, density, threshold: float) -> float:
    """The share of the part's volume (so of its mass, for one material) that has a density of at least `threshold`."""
    v = volumes(nodes, tets)
    return float(v[np.asarray(density) >= threshold].sum() / v.sum())


SHARP_EDGE = 30.0          # degrees: where two faces of the part turn by more than this, the edge is a real one and its nodes stay where they are
SMALL_PIECE = 20           # elements: a piece smaller than this is left as it is (smoothing would shrink it to nothing and hide that it is there)
VOLUME_TOL = 0.005         # the smoothed surface of each piece holds the volume of the piece's elements to within this share
RESTORE_PASSES = 3         # neighbour averages of the loss, before it is given back (see _restore)


def _sharp_nodes(v, part_tris) -> np.ndarray:
    """A mask over the nodes: those on a sharp edge (or an open or branching one) of the part's own surface."""
    t = np.asarray(part_tris, np.int64)
    nrm = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-30)[:, None]
    edges = np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    face = np.tile(np.arange(len(t)), 3)
    uniq, inv, count = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    order = np.argsort(inv, kind="stable")
    first = np.concatenate([[0], np.cumsum(count)[:-1]])
    two = count == 2
    bad = ~two
    a, b = face[order[first[two]]], face[order[first[two] + 1]]
    bad[two] = np.abs(np.einsum("ij,ij->i", nrm[a], nrm[b])) < np.cos(np.radians(SHARP_EDGE))
    mask = np.zeros(len(v), bool)
    mask[uniq[bad].ravel()] = True
    return mask


def _onto_surface(points, v, tris) -> np.ndarray:
    """The closest point of the surface (v, tris) to each of the points."""
    import vtk
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    t = np.asarray(tris, np.int64)
    used, inv = np.unique(t.ravel(), return_inverse=True)
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(v[used]), deep=True))
    cells = vtk.vtkCellArray()
    cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * len(t) + 1, 3, dtype=np.int64), deep=True),
                  numpy_to_vtkIdTypeArray(np.ascontiguousarray(inv.ravel().astype(np.int64)), deep=True))
    poly = vtk.vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cells)
    loc = vtk.vtkStaticCellLocator()
    loc.SetDataSet(poly)
    loc.BuildLocator()
    out = np.array(points, float)
    near, cell, part, d2 = [0.0, 0.0, 0.0], vtk.reference(0), vtk.reference(0), vtk.reference(0.0)
    for i, p in enumerate(out):
        loc.FindClosestPoint(p, near, cell, part, d2)
        out[i] = near
    return out


def _node_vectors(v, t) -> np.ndarray:
    """For every node the sum of the area vectors (cross products) of its triangles. Triangles that point outward give outward vectors; one sixth of it is how the
    enclosed volume changes when the node moves."""
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    return np.stack([np.bincount(t.ravel(), weights=np.repeat(fn[:, k], 3), minlength=len(v)) for k in range(3)], axis=1)


def _unit(a) -> np.ndarray:
    return a / np.maximum(np.linalg.norm(a, axis=1), 1e-300)[:, None]


def _restore(v0, v, outward, move) -> np.ndarray:
    """Give back, where it was lost, the material that smoothing took (or take what it added). Taubin keeps the volume of a body that is thick compared with the
    cells, but a member one or two cells thick shrinks to a thread. The movement along the old normal is averaged over the neighbours: the average is the loss of
    the surface there (it is removed), what is left is the removal of the saw teeth (it stays)."""
    import scipy.sparse as sp
    n = len(v0)
    n0 = _unit(_node_vectors(v0, outward))
    e = np.vstack([outward[:, [0, 1]], outward[:, [1, 2]], outward[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    A = ((A + A.T) > 0).astype(float) + sp.identity(n)
    deg = np.asarray(A.sum(axis=1)).ravel()
    loss = np.einsum("ij,ij->i", v - v0, n0)
    for _ in range(RESTORE_PASSES):
        loss = (A @ loss) / deg
    out = v.copy()
    out[move] -= loss[move, None] * n0[move]
    return out


def smooth_shape(nodes, shape_tris, part_tris, hold=None, passes: int = 12, lam: float = 0.5, mu: float = -0.53, outward=None) -> np.ndarray:
    """The node positions with the outside of a shape smoothed (Taubin). Both sets of triangles index `nodes`. outward: the shape's triangles turned to point out of
    the material; with them the volume lost where the shape is thin is given back (see _restore).

    - Nodes inside the part (on faces the optimiser made) move freely.
    - Nodes on the part's own surface where the cut meets it are smoothed along the line of the cut and put back on that surface, so the saw teeth go and
      the surface keeps its form.
    - All other nodes of the part's surface, its sharp edges and the nodes in `hold` (a mask) do not move."""
    import scipy.sparse as sp
    v0 = np.asarray(nodes, float)
    v = v0.copy()
    t = np.asarray(shape_tris, np.int64)
    P = np.asarray(part_tris, np.int64)
    n = len(v)
    if not len(t):
        return v
    keys = np.vstack([np.sort(P, axis=1), np.sort(t, axis=1)])
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()
    is_part = np.isin(inv[len(P):], inv[:len(P)])                # (the faces of the shape that are faces of the part)
    on_part = np.zeros(n, bool)
    on_part[P.ravel()] = True
    on_shape = np.zeros(n, bool)
    on_shape[t.ravel()] = True
    on_cut = np.zeros(n, bool)
    on_cut[t[~is_part].ravel()] = True
    held = np.zeros(n, bool) if hold is None else np.asarray(hold, bool)
    free = on_shape & ~on_part & ~held
    rim = on_part & on_cut & ~held & ~_sharp_nodes(v0, P)

    def edges(tt):
        e = np.sort(np.vstack([tt[:, [0, 1]], tt[:, [1, 2]], tt[:, [2, 0]]]), axis=1)
        return np.unique(e, axis=0) if len(e) else np.zeros((0, 2), np.int64)

    def adjacency(e):
        A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
        return ((A + A.T) > 0).astype(float)

    every = edges(t)
    line = np.zeros((0, 2), np.int64)                             # (the line of the cut: edges between a cut face and a face of the part)
    if is_part.any() and (~is_part).any():
        a, b = edges(t[is_part]), edges(t[~is_part])
        both = np.concatenate([a, b])
        u, c = np.unique(both, axis=0, return_counts=True)
        line = u[c == 2]
    A_all, A_line = adjacency(every), adjacency(line)
    along = rim & (np.asarray(A_line.sum(axis=1)).ravel() >= 2)   # (a node where the shape only touches the surface follows all its neighbours)
    A = sp.diags((~along).astype(float)) @ A_all + sp.diags(along.astype(float)) @ A_line
    deg = np.maximum(np.asarray(A.sum(axis=1)).ravel(), 1.0)
    move = free | rim
    for k in range(int(passes)):
        step = lam if k % 2 == 0 else mu
        mean = (A @ v) / deg[:, None]
        v[move] += step * (mean - v)[move]
    if outward is not None:
        v = _restore(v0, v, np.asarray(outward, np.int64), move)
    if rim.any():
        v[rim] = _onto_surface(v[rim], v0, P)
    return v


def _small_piece_nodes(sub: ResultSet) -> np.ndarray:
    from .check import tet_components
    mask = np.zeros(len(sub.nodes), bool)
    if len(sub.tets):
        lab = tet_components(sub.tets)
        mask[sub.tets[np.bincount(lab)[lab] < SMALL_PIECE].ravel()] = True
    return mask


def _outward(sub: ResultSet) -> np.ndarray:
    """The outside triangles of `sub`, turned to point away from the element each belongs to."""
    v = np.asarray(sub.nodes, float)
    t = np.array(sub.surf_tris, np.int64)
    mid = v[sub.tets[np.asarray(sub.surf_cell, np.int64)]].mean(axis=1)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    flip = np.einsum("ij,ij->i", n, v[t].mean(axis=1) - mid) < 0
    t[flip] = t[flip][:, [0, 2, 1]]
    return t


def _touching_nodes(n_nodes: int, t, lab) -> np.ndarray:
    """A mask over the nodes where the surface touches itself: nodes of two pieces, and the nodes of the triangles on an edge that has more than two triangles of
    one piece. They stay where they are, so smoothing cannot pull the sheets through each other."""
    mask = np.zeros(n_nodes, bool)
    pairs = np.unique(np.stack([t.ravel(), np.repeat(lab, 3)], axis=1), axis=0)
    mask |= np.bincount(pairs[:, 0], minlength=n_nodes) > 1
    e = np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    key = np.column_stack([e, np.tile(lab, 3)])
    _, inv, count = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    bad = count[inv.ravel()] > 2
    mask[t[np.tile(np.arange(len(t)), 3)[bad]].ravel()] = True
    return mask


def smooth_keeping_volume(sub: ResultSet, part_tris) -> np.ndarray:
    """The node positions of `sub` with its outside smoothed and the volume kept: each separate piece encloses the volume of its elements to within VOLUME_TOL, thin
    members included. In turn: Taubin smoothing with the local loss given back (smooth_shape); then a small even offset of the faces the optimiser made; and for a
    piece that is still off, less smoothing (none at all gives the volume of the elements exactly)."""
    from .check import tet_components
    v0 = np.asarray(sub.nodes, float)
    if not len(sub.surf_tris):
        return v0.copy()
    t = _outward(sub)
    plab = tet_components(sub.tets)
    lab = plab[np.asarray(sub.surf_cell, np.int64)]                 # (the piece of each triangle)
    k = int(plab.max()) + 1
    want = np.bincount(plab, weights=volumes(v0, sub.tets), minlength=k)
    hold = _small_piece_nodes(sub) | _touching_nodes(len(v0), t, lab)
    v = smooth_shape(v0, t, part_tris, hold=hold, outward=t)
    piece = np.zeros(len(v0), np.int64)                             # (the piece of each node: only held nodes have more than one)
    piece[t.ravel()] = np.repeat(lab, 3)
    origin = v0[t[:, 0]].mean(axis=0)

    def held_volume(x):
        a, b, c = (x[t[:, i]] - origin for i in range(3))
        return np.bincount(lab, weights=np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0, minlength=k)

    def off(x):
        return np.abs(held_volume(x) - want) > VOLUME_TOL * want

    on_part = np.zeros(len(v0), bool)
    on_part[np.asarray(part_tris, np.int64).ravel()] = True
    free = np.any(v != v0, axis=1) & ~on_part                       # (only these may leave the line they are on: the part's own faces keep their form)
    edge = float(np.median(np.linalg.norm(v0[t[:, 1]] - v0[t[:, 0]], axis=1)))
    for _ in range(3):
        bad = off(v)
        if not bad.any():
            return v
        g = _node_vectors(v, t) / 6.0
        slope = np.bincount(piece[free], weights=np.linalg.norm(g[free], axis=1), minlength=k)
        d = np.where(bad & (slope > 0), (want - held_volume(v)) / np.maximum(slope, 1e-300), 0.0)
        d = np.clip(d, -0.25 * edge, 0.25 * edge)
        v[free] += d[piece[free], None] * _unit(g[free])
    bad = off(v)
    if bad.any():                                                    # (bisection on how much of the smoothing a piece keeps)
        lo, hi = np.where(bad, 0.0, 1.0), np.ones(k)
        for _ in range(8):
            mid = 0.5 * (lo + hi)
            miss = off(v0 + mid[piece, None] * (v - v0))
            lo, hi = np.where(bad & ~miss, mid, lo), np.where(bad & miss, mid, hi)
        v = v0 + lo[piece, None] * (v - v0)
        still = off(v)                                               # (the volume is not monotonic in the share kept: such a piece is not smoothed at all)
        if still.any():
            v = np.where(still[piece, None], v0, v)
    return v


def smoothed(sub: ResultSet, part_tris) -> ResultSet:
    """`sub` (made by `subset`) with its outside smoothed, for drawing. part_tris: the outside triangles of the whole part. The numbers (mass, checks,
    keep shapes) are made from the unsmoothed elements."""
    if not len(sub.surf_tris):
        return sub
    v = smooth_keeping_volume(sub, part_tris)
    return ResultSet(v, sub.tets, sub.tet_region, sub.regions, dict(sub.fields), sub.surf_tris, sub.surf_cell, sub.surf_group, list(sub.groups))


def write_stl(path, verts, tris, name: str = "shape"):
    """A binary STL of a triangle surface (metres are written as millimetres: the unit CAD and slicers expect)."""
    import struct
    v = np.asarray(verts, float) * 1000.0
    t = np.asarray(tris, np.int64)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    nrm = np.cross(b - a, c - a)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-30)[:, None]
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"][:, 0], rec["v"][:, 1], rec["v"][:, 2] = nrm, a, b, c
    with open(path, "wb") as f:
        f.write(name.encode("ascii", "replace")[:80].ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())
    return len(t)


def shape_surface(sub: ResultSet, original: ResultSet, smooth: bool = True):
    """(vertices, triangles outward) of the outside of a shape; with smooth, as `smooth_keeping_volume` makes it (the part's own surface keeps its form)."""
    tris = _outward(sub)
    used, inv = np.unique(tris.ravel(), return_inverse=True)
    t = inv.reshape(-1, 3)
    own = np.asarray(sub.surf_cell, np.int64)                       # (the element each face belongs to)
    v = smooth_keeping_volume(sub, original.surf_tris) if smooth and len(t) else np.asarray(sub.nodes, float)
    return _split_touching(sub, v[used], t, own)


def export_volume(rs: ResultSet, threshold: float, verts, tris) -> dict:
    """The volume of a written surface (verts in metres) against the volume of the elements of rs at or above the threshold: what the file holds against what was kept."""
    keep = np.asarray(rs.fields["Density"][1]) >= threshold
    kept = float(volumes(rs.nodes, rs.tets)[keep].sum()) if keep.any() else 0.0
    vol = surface_volume(verts, tris)
    return {"volume_mm3": vol * 1e9, "kept_volume_mm3": kept * 1e9, "volume_change_percent": 100.0 * (vol / kept - 1.0) if kept > 0 else None}


def export_volume_text(info: dict) -> str:
    """One line for the status bar."""
    text = f"Volume {info['volume_mm3']:,.4g} mm³" if info["volume_mm3"] < 1000 else f"Volume {info['volume_mm3']:,.0f} mm³"
    pct = info.get("volume_change_percent")
    return text if pct is None else f"{text}, {round(pct, 1) + 0.0:+.1f} % from the kept material"


def surface_volume(v, t) -> float:
    """The volume inside a closed surface with outward triangles (a cavity counts as negative), in the cube of the unit of v."""
    v = np.asarray(v, float)
    t = np.asarray(t, np.int64)
    if not len(t):
        return 0.0
    v = v - v[t[:, 0]].mean(axis=0)
    return float(np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum() / 6.0)


def _split_touching(sub: ResultSet, v, t, own):
    """Pieces of the shape that touch only along an edge or at a corner (two tetrahedra that share no face) must not share vertices: the surface would have an edge with four
    triangles, which is not the boundary of a solid that CAD can read. A vertex that belongs to several pieces is copied for each (the copies lie at the same place)."""
    from .check import tet_components
    if not len(t):
        return v, t
    lab = tet_components(sub.tets)[own]                                   # (the piece of the element each face belongs to)
    if lab.max() == lab.min():
        return v, t
    pair = np.stack([t.ravel(), np.repeat(lab, 3)], axis=1)
    uniq, inv = np.unique(pair, axis=0, return_inverse=True)
    return v[uniq[:, 0]], inv.reshape(-1, 3)
