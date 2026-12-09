"""Cut a mesh at a plane for the Mesh step: the flat cut (the cells are clipped at the plane) and what the whole-cell view needs.

The stored mesh is tetrahedra. In a hex-dominant mesh, and in the prism layers of a layered mesh, a cell is drawn as several tetrahedra that share a
point at the centre of the cell (the 4th node of each): the other three nodes of each are on a face of the cell. A real tetrahedral cell is itself."""
from __future__ import annotations

import numpy as np

# the four faces of a tetrahedron, face i opposite node i, normals outwards
FACES = np.array([[1, 2, 3], [0, 3, 2], [0, 1, 3], [0, 2, 1]])


def split_mask(m: dict) -> np.ndarray:
    """Per stored tetrahedron: True when it is a piece of a cell that is split round its centre."""
    tets = np.asarray(m["tets"])
    if "hex" in m:
        return np.ones(len(tets), bool)
    if "tet_layer" not in m or not len(tets):
        return np.zeros(len(tets), bool)
    apex = tets[:, 3].astype(np.int64)
    if "n_points" in m:                             # (the nodes after the mesh points are the cell centres)
        return apex >= int(m["n_points"])
    # a mesh stored before n_points was: the centres follow the mesh points, and a split cell has 8 pieces or more (a prism has 8)
    n = int(tets[:, :3].max()) + 1
    return (apex >= n) & (np.bincount(apex)[apex] >= 8)


def cell_ids(tets: np.ndarray, split: np.ndarray) -> np.ndarray:
    """One number per tetrahedron that is the same for all pieces of one cell."""
    return np.where(split, len(tets) + np.asarray(tets)[:, 3].astype(np.int64), np.arange(len(tets)))


def cell_centres(nodes: np.ndarray, tets: np.ndarray, split: np.ndarray, axis: int) -> np.ndarray:
    """The coordinate along `axis` of the centre of the cell each tetrahedron belongs to."""
    x = np.asarray(nodes)[:, axis]
    t = np.asarray(tets)
    return np.where(split, x[t[:, 3]], x[t].mean(1))


def first_row(nodes, tets, split, axis: int) -> float:
    """The plane that takes in the first full row of whole cells: the lowest cell centre plus the thickness of the cells there (the cells that
    lie lowest along the axis; the middle of their extents). A plane at the lowest centre itself keeps one cell: a speck."""
    nodes, tets = np.asarray(nodes), np.asarray(tets)
    c = cell_centres(nodes, tets, split, axis)
    low = np.argpartition(c, min(len(c) - 1, 63))[:64]
    x = nodes[:, axis]
    thick = float(np.median(np.ptp(x[tets[low]], axis=1)))
    c0 = float(c.min())
    return min(c0 + thick, 0.5 * (c0 + float(x.max())))


def inside(nodes, tets, split, axis: int, pos: float, style: str) -> float:
    """pos moved in to the first cut that shows something: the low end of the slider gives the first cells, as the high end gives the last
    (nothing lies on the low side of the plane at the very end of the mesh). Flat: just past the end face. Whole cells: the first full row of cells."""
    x = np.asarray(nodes)[:, axis]
    if not len(x):
        return pos
    lo, hi = float(x.min()), float(x.max())
    first = first_row(nodes, tets, split, axis) if style == "whole" else lo + 1e-6 * (hi - lo)
    return max(pos, first)


def flat_cut(nodes, tets, tris, tri_cell, split, axis: int, pos: float) -> dict:
    """The part of a mesh on the low side of the plane x[axis] = pos, cut exactly there.

    nodes (N, 3), tets (M, 4): the mesh; tris (B, 3), tri_cell (B): its outer surface and the tetrahedron of each of its triangles; split (M): see
    split_mask. A node on the plane counts as above it, so a face that lies in the plane belongs to the cell below only.

    Returns points (the nodes and then the points made on the plane), tris (the cut face first, then what is left of the outer surface), cells (the
    tetrahedron of each triangle), src (the row of `tris` each came from, -1 on the cut face), n_cut (triangles of the cut face) and lines (index pairs,
    the outlines to draw).
    On the cut face the outlines are the real faces of the cells: a hex or prism cell has one outline, not the lines of its pieces. On the outer
    surface they are the edges of the stored surface triangles, so the diagonals of the quadrilateral faces of hex-dominant and layered meshes show
    there, as in the view without a cut."""
    nodes = np.asarray(nodes, float)
    tets, tris = np.asarray(tets, np.int64), np.asarray(tris, np.int64).reshape(-1, 3)
    tri_cell, split = np.asarray(tri_cell, np.int64), np.asarray(split, bool)
    n = np.int64(len(nodes))
    d = nodes[:, axis] - float(pos)
    if n:
        d[np.abs(d) <= 1e-9 * float(np.ptp(nodes, axis=0).max())] = 0.0             # (a plane along faces of the mesh: rounding must not choose cells)
    below = d < 0

    # a corner is a node (its number) or the point where the edge from a (below) to b (not below) meets the plane
    def point(a, b):
        a = np.where(d[b] == 0.0, b, a)                    # (the edge ends on the plane: that node, the same from every edge)
        return n + a * n + b

    # ---- the cut face: marching tetrahedra
    cnt = below[tets].sum(1)
    crossed = np.flatnonzero((cnt > 0) & (cnt < 4))
    t, cnt = tets[crossed], cnt[crossed]
    ts = np.take_along_axis(t, np.argsort(~below[t], axis=1, kind="stable"), 1)      # (the nodes below first)
    cut, owner = [], []
    for k, corners in ((1, ((0, 1), (0, 2), (0, 3))), (3, ((0, 3), (1, 3), (2, 3))),
                       (2, ((0, 2), (0, 3), (1, 3))), (2, ((0, 2), (1, 3), (1, 2)))):
        r = np.flatnonzero(cnt == k)
        cut.append(np.stack([point(ts[r, i], ts[r, j]) for i, j in corners], 1))
        owner.append(crossed[r])
    cut, owner = np.concatenate(cut), np.concatenate(owner)

    # ---- the outer surface, clipped at the plane
    nb = below[tris].sum(1)
    edges = []

    def outline(poly):
        for i in range(poly.shape[1]):
            edges.append(np.stack([poly[:, i], poly[:, (i + 1) % poly.shape[1]]], 1))

    def turned(rows, first):
        """The rows of `tris` with their corners turned (not reversed) so that corner `first` comes first."""
        return np.take_along_axis(tris[rows], (np.arange(3) + first[:, None]) % 3, 1)

    full = np.flatnonzero(nb == 3)
    outline(tris[full])
    one = np.flatnonzero(nb == 1)
    r = turned(one, np.argmax(below[tris[one]], axis=1))                              # (r0 below, r1 and r2 not)
    tri1 = np.stack([r[:, 0], point(r[:, 0], r[:, 1]), point(r[:, 0], r[:, 2])], 1)
    outline(tri1)
    two = np.flatnonzero(nb == 2)
    r = turned(two, (np.argmin(below[tris[two]], axis=1) + 1) % 3)                    # (r0 and r1 below, r2 not)
    quad = np.stack([r[:, 0], r[:, 1], point(r[:, 1], r[:, 2]), point(r[:, 0], r[:, 2])], 1)
    outline(quad)
    surf = np.concatenate([tris[full], tri1, quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]])
    src = np.concatenate([full, one, two, two])

    # ---- the outlines on the cut face: where the plane meets the faces of the cells (a split cell: only the face away from its centre is one)
    real = np.ones((len(t), 4), bool)
    real[split[crossed], :3] = False
    f = t[:, FACES][real]
    s = below[f].sum(1)
    f, s = f[(s == 1) | (s == 2)], s[(s == 1) | (s == 2)]
    lone = np.where(s == 1, np.argmax(below[f], axis=1), np.argmin(below[f], axis=1))   # (the corner alone on its side)
    ends = []
    for step in (1, 2):
        a = np.take_along_axis(f, lone[:, None], 1)[:, 0]
        b = np.take_along_axis(f, ((lone + step) % 3)[:, None], 1)[:, 0]
        ends.append(point(np.where(s == 1, a, b), np.where(s == 1, b, a)))
    edges.append(np.stack(ends, 1))

    # ---- number the points on the plane
    def proper(a):                       # (a triangle with two corners in one point has no area)
        return (a[:, 0] != a[:, 1]) & (a[:, 1] != a[:, 2]) & (a[:, 2] != a[:, 0])

    keep = proper(cut)
    cut, owner = cut[keep], owner[keep]
    keep = proper(surf)
    surf, src = surf[keep], src[keep]
    lines = np.concatenate(edges).reshape(-1, 2)
    lines = lines[lines[:, 0] != lines[:, 1]]
    codes = np.unique(np.concatenate([a.ravel()[a.ravel() >= n] for a in (cut, surf, lines)]))
    a, b = np.divmod(codes - n, n) if n else (codes, codes)
    w = np.divide(d[a], d[a] - d[b], out=np.zeros(len(codes)), where=a != b)
    new = nodes[a] + (nodes[b] - nodes[a]) * w[:, None]
    new[:, axis] = float(pos)
    points = np.vstack([nodes, new])

    def number(c):
        return np.where(c >= n, n + np.searchsorted(codes, c), c)

    cut, surf, lines = number(cut), number(surf), number(lines)
    nrm = np.cross(points[cut[:, 1]] - points[cut[:, 0]], points[cut[:, 2]] - points[cut[:, 0]])
    cut = np.where((nrm[:, axis] < 0)[:, None], cut[:, [0, 2, 1]], cut)              # (the cut face looks towards the side taken away)
    m = np.int64(len(points))
    lines.sort(axis=1)
    k = np.unique(lines[:, 0] * m + lines[:, 1])                                      # (an edge between two cells once)
    lines = np.stack([k // m, k % m], 1) if len(k) else np.zeros((0, 2), np.int64)
    return {"points": points, "tris": np.concatenate([cut, surf]), "cells": np.concatenate([owner, tri_cell[src]]),
            "src": np.concatenate([np.full(len(cut), -1, np.int64), src]), "n_cut": int(len(cut)), "lines": lines}
