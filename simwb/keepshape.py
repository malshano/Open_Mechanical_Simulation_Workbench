"""Keep shapes: a closed solid (STEP, STL or OBJ) that is put in the design space of a topology optimisation. Its mode says what the optimiser does with it:

  solid   the material inside the shape stays (a boss, a bolt pad, a rib you want, the shape of an earlier run)
  empty   no material goes inside the shape (a clearance, a cable path, a part that moves there)

The shape is taken as a closed triangle surface. An element of the mesh belongs to the shape when its centre is inside the surface, so no CAD boolean is made, the
geometry and the mesh stay as they are, and the same code serves STEP, STL and OBJ. Only the part of the shape that lies in the design space has an effect.

The same module writes the optimised shape as a STEP file (a solid with one planar face for each triangle).
No Qt here, so it can be checked on its own. A STEP file is read in a small subprocess (`python -m simwb.keepshape --step in.step out.npz scale`): the CAD kernel is kept
out of the process of the application, as for the geometry import."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

MODES = ("solid", "empty")
FRAMES = ("model", "view")
FORMATS = {".step": "step", ".stp": "step", ".stl": "stl", ".obj": "obj"}
MAX_TRIANGLES = 400_000
STEP_TIMEOUT_S = 300


class ShapeError(ValueError):
    """A shape that cannot be used (the message says why and what to do)."""


# ---------------------------------------------------------------------------- reading
def _polydata(v, t):
    import vtk
    from vtk.util import numpy_support as ns

    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(np.ascontiguousarray(v, dtype=np.float64), deep=True))
    cells = vtk.vtkCellArray()
    ids = np.hstack([np.full((len(t), 1), 3), np.asarray(t, np.int64)]).astype(np.int64).ravel()
    cells.ImportLegacyFormat(ns.numpy_to_vtkIdTypeArray(ids, deep=True))
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    return pd


def _read_mesh_file(path: Path, fmt: str):
    """(vertices, triangles) of an STL or OBJ file, the duplicate vertices merged, in the units of the file."""
    import vtk
    from vtk.util import numpy_support as ns

    rd = vtk.vtkSTLReader() if fmt == "stl" else vtk.vtkOBJReader()
    rd.SetFileName(str(path))
    vtk.vtkObject.GlobalWarningDisplayOff()                          # (a file that is not a mesh is refused below in plain words: no VTK error text on the console)
    try:
        rd.Update()
    finally:
        vtk.vtkObject.GlobalWarningDisplayOn()
    tri = vtk.vtkTriangleFilter()
    tri.SetInputConnection(rd.GetOutputPort())
    tri.PassVertsOff()
    tri.PassLinesOff()
    cl = vtk.vtkCleanPolyData()
    cl.SetInputConnection(tri.GetOutputPort())
    cl.ToleranceIsAbsoluteOff()
    cl.SetTolerance(1e-7)
    cl.ConvertPolysToLinesOff()
    cl.Update()
    out = cl.GetOutput()
    if out.GetNumberOfPoints() == 0 or out.GetNumberOfCells() == 0:
        raise ShapeError(f"{path.name} holds no triangles")
    v = ns.vtk_to_numpy(out.GetPoints().GetData()).astype(float).copy()
    c = ns.vtk_to_numpy(out.GetPolys().GetConnectivityArray()).astype(np.int64).reshape(-1, 3).copy()
    return v, c


def _read_step(path: Path, scale: float):
    """(vertices in metres, triangles) of the solids of a STEP file, by the CAD kernel in a subprocess."""
    import tempfile

    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="simwb_shape_") as d:
        out = Path(d) / "shape.npz"
        try:
            r = subprocess.run([sys.executable, "-u", "-m", "simwb.keepshape", "--step", str(path), str(out), repr(float(scale))], cwd=root,
                               capture_output=True, text=True, timeout=STEP_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise ShapeError(f"Reading {path.name} took more than {STEP_TIMEOUT_S // 60} minutes: use a simpler file (a coarser STL of the shape works too).") from None
        if r.returncode != 0 or not out.exists():
            tail = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
            raise ShapeError(f"{path.name} could not be read as a solid ({tail[0][:200]}). Export the shape from your CAD tool as a STEP file with a closed solid, or as an STL.")
        with np.load(out) as z:                                   # (closed before the folder goes: Windows will not delete an open file)
            return z["v"].astype(float), z["t"].astype(np.int64)


def step_surface(path: str, scale: float = 1.0):
    """(vertices in metres, triangles) of the surface of the solids in a STEP file; what the subprocess does."""
    import gmsh

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setString("Geometry.OCCTargetUnit", "M")
        gmsh.model.add("shape")
        gmsh.model.occ.importShapes(str(path), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        if not gmsh.model.getEntities(3):                                    # (faces only: sewn into solids, as the geometry import does)
            gmsh.clear()
            gmsh.model.add("shape")
            gmsh.option.setNumber("Geometry.OCCSewFaces", 1)
            gmsh.option.setNumber("Geometry.OCCMakeSolids", 1)
            gmsh.model.occ.importShapes(str(path), highestDimOnly=True)
            gmsh.model.occ.synchronize()
        if not gmsh.model.getEntities(3):
            raise ShapeError("The file holds no closed solid")
        bb = gmsh.model.getBoundingBox(-1, -1)
        diag = float(np.linalg.norm(np.array(bb[3:]) - np.array(bb[:3])))
        size = diag / 50.0
        for _ in range(6):                                                    # (fine enough to follow curves, and not more than the inside test can use)
            gmsh.model.mesh.clear()
            gmsh.option.setNumber("Mesh.MeshSizeMax", size)
            gmsh.option.setNumber("Mesh.MeshSizeMin", size / 4.0)
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
            gmsh.model.mesh.generate(2)
            _, _, tri = gmsh.model.mesh.getElements(2)
            if sum(len(c) // 3 for c in tri) <= MAX_TRIANGLES:
                break
            size *= 2.0
        nt, nc, _ = gmsh.model.mesh.getNodes()
        coords = np.asarray(nc, float).reshape(-1, 3)
        index = {int(k): i for i, k in enumerate(nt)}
        tris = []
        for _, ent in gmsh.model.getEntities(2):
            types, _, conn = gmsh.model.mesh.getElements(2, ent)
            for ty, cc in zip(types, conn):
                if ty == 2:
                    tris.append(np.array([index[int(c)] for c in cc], np.int64).reshape(-1, 3))
        if not tris:
            raise ShapeError("The surface of the shape could not be meshed")
        return coords * float(scale), np.vstack(tris)
    finally:
        gmsh.finalize()


def read_surface(path, scale: float = 1.0):
    """(vertices in metres, triangles) of the file. STEP files carry their units; STL and OBJ files do not (read as millimetres, like the model import).
    scale: a factor on top (0.001 for a shape drawn in micrometres, 25.4 for inches)."""
    p = Path(path)
    fmt = FORMATS.get(p.suffix.lower())
    if fmt is None:
        raise ShapeError("A shape is a STEP (.step, .stp), STL (.stl) or OBJ (.obj) file")
    if not p.is_file():
        raise ShapeError(f"File not found: {p}")
    scale = float(scale)
    if not 1e-6 < scale <= 1e6:
        raise ShapeError("Scale must be a positive factor (0.001 for a shape drawn in micrometres, 25.4 for inches)")
    if fmt == "step":
        v, t = _read_step(p, scale)
    else:
        v, t = _read_mesh_file(p, fmt)
        v = v * 1e-3 * scale
    if len(t) > MAX_TRIANGLES:
        raise ShapeError(f"The shape has {len(t):,} triangles; at most {MAX_TRIANGLES:,}. Use a coarser export of the shape.")
    t = _outward(v, t, p.name)
    check_closed(v, t, p.name)
    return v, t


def _outward(v, t, name: str):
    """The triangles of a closed surface that point inward (a file that was written inside-out) are turned round; an open surface is left for check_closed to refuse."""
    import vtk

    fe = vtk.vtkFeatureEdges()
    fe.SetInputData(_polydata(v, t))
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOff()
    fe.NonManifoldEdgesOff()
    fe.ManifoldEdgesOff()
    fe.Update()
    if fe.GetOutput().GetNumberOfCells() == 0 and volume(v, t) < 0:
        return np.asarray(t, np.int64)[:, [0, 2, 1]]
    return t


def check_closed(v, t, name: str = "The shape"):
    """Refuse a surface that has holes or edges shared by more than two triangles: 'inside' means nothing for it."""
    import vtk

    fe = vtk.vtkFeatureEdges()
    fe.SetInputData(_polydata(v, t))
    fe.BoundaryEdgesOn()
    fe.NonManifoldEdgesOff()                                                   # (two pieces that touch along a line are still the boundary of a region: inside has a meaning)
    fe.FeatureEdgesOff()
    fe.ManifoldEdgesOff()
    fe.Update()
    n = fe.GetOutput().GetNumberOfCells()
    if n:
        raise ShapeError(f"{name} is not a closed solid: its surface has {n:,} open edges (holes). "
                         "Close the holes in your CAD tool or mesh editor, then import it again.")
    if volume(v, t) <= 0:
        raise ShapeError(f"{name} has no volume (the triangles may point inward, or lie in one plane)")


def volume(v, t) -> float:
    """The volume inside a closed triangle surface (m3); positive when the triangles point outward."""
    v = np.asarray(v, float)
    t = np.asarray(t, np.int64)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def bbox(v) -> list:
    v = np.asarray(v, float)
    return [*v.min(axis=0).tolist(), *v.max(axis=0).tolist()]


# ---------------------------------------------------------------------------- placing and testing
def place(v, rot=None, shift=None):
    """The vertices where the shape is: x' = R x + shift (metres)."""
    v = np.asarray(v, float)
    if rot is not None and not np.allclose(rot, np.eye(3)):
        v = v @ np.asarray(rot, float).T
    if shift is not None and np.any(np.asarray(shift, float)):
        v = v + np.asarray(shift, float)
    return v


def inside(points, v, t) -> np.ndarray:
    """Which of the points lie inside the closed surface (v, t): a boolean for each point."""
    import vtk
    from vtk.util import numpy_support as ns

    pts = np.asarray(points, float)
    out = np.zeros(len(pts), bool)
    lo, hi = np.asarray(v, float).min(axis=0), np.asarray(v, float).max(axis=0)
    cand = np.flatnonzero(((pts >= lo) & (pts <= hi)).all(axis=1))            # (only the points in the box of the shape need the test)
    if not len(cand):
        return out
    pp = vtk.vtkPolyData()
    p = vtk.vtkPoints()
    p.SetData(ns.numpy_to_vtk(np.ascontiguousarray(pts[cand]), deep=True))
    pp.SetPoints(p)
    sel = vtk.vtkSelectEnclosedPoints()
    sel.SetInputData(pp)
    sel.SetSurfaceData(_polydata(v, t))
    sel.CheckSurfaceOff()
    sel.SetTolerance(1e-6)
    sel.Update()
    out[cand] = ns.vtk_to_numpy(sel.GetOutput().GetPointData().GetArray("SelectedPoints")).astype(bool)
    return out


def overlap_note(shape_bbox, part_bbox, name: str):
    """(ok, note): whether a shape touches the part's box at all, and a plain sentence when it sticks out."""
    s, p = np.asarray(shape_bbox, float), np.asarray(part_bbox, float)
    lo, hi = np.maximum(s[:3], p[:3]), np.minimum(s[3:], p[3:])
    if (hi <= lo).any():
        return False, f"{name} lies outside the part. Move it, or check its units."
    ext = np.maximum(s[3:] - s[:3], 1e-30)
    share = float(np.prod((hi - lo) / ext))
    if share < 0.999:
        return True, f"About {100 * (1 - share):.0f} % of {name} is outside the part. Only the inside counts."
    return True, None


# ---------------------------------------------------------------------------- writing a STEP file
def make_manifold(v, tris):
    """(vertices, triangles) of the same surface where no edge has more than two triangles: where two sheets of the surface touch along an edge (four triangles on it), the
    triangles are paired by the material between them and the vertices of the edge are copied for each pair, so the surface becomes one solid for each piece that touches.
    The triangles must point outward. A surface that has no such edge is returned as it is."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    v = np.asarray(v, float)
    t = np.asarray(tris, np.int64)
    n = len(t)
    if not n:
        return v, t
    he = np.stack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], axis=1).reshape(-1, 2)       # directed edges: 3 for each triangle, in order
    key = np.sort(he, axis=1)
    order = np.lexsort((key[:, 1], key[:, 0]))
    ks = key[order]
    start = np.flatnonzero(np.r_[True, (ks[1:] != ks[:-1]).any(axis=1)])
    end = np.r_[start[1:], len(ks)]
    counts = end - start
    if not (counts > 2).any():
        return v, t
    pairs = []                                                         # (half-edge, half-edge) that stay joined
    for s, e in zip(start, end):
        idx = order[s:e]
        if e - s == 2:
            pairs.append((idx[0], idx[1]))
        elif (e - s) > 2 and (e - s) % 2 == 0:
            lo, hi = ks[s]
            ax = v[hi] - v[lo]
            ax = ax / max(float(np.linalg.norm(ax)), 1e-30)
            u = np.cross(ax, [1.0, 0.0, 0.0] if abs(ax[0]) < 0.9 else [0.0, 1.0, 0.0])
            u /= np.linalg.norm(u)
            w = np.cross(ax, u)
            ang, fwd = [], []
            for h in idx:
                tri = h // 3
                c = [x for x in t[tri] if x != lo and x != hi][0]
                d = v[c] - v[lo]
                d = d - ax * (d @ ax)
                ang.append(float(np.arctan2(d @ w, d @ u)))
                fwd.append(bool(he[h][0] == lo))
            o = np.argsort(ang)
            ring = [(idx[i], fwd[i]) for i in o]
            ok = len(ring) % 2 == 0
            for k in range(len(ring)):                                 # (a triangle that runs lo -> hi is joined to the one before it round the edge: the material lies between them)
                (h, f), (hp, fp) = ring[k], ring[k - 1]
                if f and not fp:
                    pairs.append((hp, h))
                elif f == fp:
                    ok = False
            if not ok:                                                 # (not the boundary of a solid: left as it is)
                pairs = [p for p in pairs if not (key[p[0]] == ks[s]).all()]
                pairs += [(idx[i], idx[i + 1]) for i in range(0, len(idx) - 1, 2)]
    # a copy of a vertex for each fan of triangles that stay joined round it: the corners of the triangles are the nodes
    corner = lambda h, x: (h // 3) * 3 + int(np.flatnonzero(t[h // 3] == x)[0])           # noqa: E731
    a, b = [], []
    for h1, h2 in pairs:
        for x in key[h1]:
            a.append(corner(h1, x))
            b.append(corner(h2, x))
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(3 * n, 3 * n)), directed=False)
    orig = t.ravel()
    new_of = {}
    verts, out = [], np.zeros(3 * n, np.int64)
    for c in range(3 * n):
        k = (int(orig[c]), int(lab[c]))
        if k not in new_of:
            new_of[k] = len(verts)
            verts.append(v[orig[c]])
        out[c] = new_of[k]
    return np.asarray(verts), out.reshape(-1, 3)


def pieces(tris) -> np.ndarray:
    """A piece number for each triangle: triangles that share an edge are in the same piece (a surface that is closed has one number for each separate solid or cavity)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    t = np.asarray(tris, np.int64)
    n = len(t)
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    key = np.sort(e, axis=1)
    order = np.lexsort((key[:, 1], key[:, 0]))
    ks = key[order]
    same = (ks[1:] == ks[:-1]).all(axis=1)
    a, b = order[:-1][same] % n, order[1:][same] % n
    return connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)[1]


def write_step(path, v_m, tris, name: str = "shape") -> int:
    """A STEP file (AP214) of a closed triangle surface, in millimetres: for each separate piece one solid with one planar face for each triangle and shared edges. A
    cavity inside a piece (a surface that encloses nothing but air) is written as a void of that piece. CAD programs read it; it is a faceted solid and not a smooth one.
    Returns the number of faces."""
    v, t = make_manifold(np.asarray(v_m, float) * 1000.0, np.asarray(tris, np.int64))
    nm = "".join(c if c.isalnum() or c in " _-" else "_" for c in str(name))[:60] or "shape"
    lab = pieces(t)
    solids, cavities = [], []
    for k in np.unique(lab):
        tk = t[lab == k]
        (solids if volume(v, tk) > 0 else cavities).append(tk)
    if not solids:
        raise ShapeError("There is no surface to write")
    holder = {}                                                            # (each cavity goes to the smallest solid that contains it)
    for ci, tc in enumerate(cavities):
        p0 = v[tc[0, 0]]
        best = None
        for si, ts in enumerate(solids):
            vs = v[np.unique(ts)]
            if (p0 >= vs.min(axis=0)).all() and (p0 <= vs.max(axis=0)).all() and inside(p0[None, :] * 1e-3, vs * 1e-3, np.searchsorted(np.unique(ts), ts)).any():
                if best is None or volume(v, ts) < volume(v, solids[best]):
                    best = si
        if best is not None:
            holder.setdefault(best, []).append(ci)
    lines: list = []
    n = [0]

    def add(s: str) -> int:
        n[0] += 1
        lines.append(f"#{n[0]}={s};")
        return n[0]

    cp = [add(f"CARTESIAN_POINT('',({x:.6f},{y:.6f},{z:.6f}))") for x, y, z in v]
    vp = [add(f"VERTEX_POINT('',#{c})") for c in cp]
    edges: dict = {}

    def edge(a: int, b: int):
        key = (a, b) if a < b else (b, a)
        if key not in edges:
            lo, hi = key
            d = v[hi] - v[lo]
            ln = float(np.linalg.norm(d))
            u = d / ln if ln > 0 else np.array([1.0, 0.0, 0.0])
            di = add(f"DIRECTION('',({u[0]:.9f},{u[1]:.9f},{u[2]:.9f}))")
            ve = add(f"VECTOR('',#{di},{ln:.6f})")
            li = add(f"LINE('',#{cp[lo]},#{ve})")
            edges[key] = add(f"EDGE_CURVE('',#{vp[lo]},#{vp[hi]},#{li},.T.)")
        return edges[key], a < b

    count = 0

    def shell(tk, flip: bool) -> int:
        nonlocal count
        faces = []
        for a, b, c in tk:
            if flip:
                b, c = c, b
            p0, p1, p2 = v[a], v[b], v[c]
            nrm = np.cross(p1 - p0, p2 - p0)
            ln = float(np.linalg.norm(nrm))
            if ln <= 0.0:
                continue
            nrm /= ln
            ref = (p1 - p0) / max(float(np.linalg.norm(p1 - p0)), 1e-30)
            oes = []
            for x, y in ((a, b), (b, c), (c, a)):
                e, fwd = edge(int(x), int(y))
                oes.append(add(f"ORIENTED_EDGE('',*,*,#{e},{'.T.' if fwd else '.F.'})"))
            loop = add("EDGE_LOOP('',(" + ",".join(f"#{o}" for o in oes) + "))")
            fb = add(f"FACE_OUTER_BOUND('',#{loop},.T.)")
            nd = add(f"DIRECTION('',({nrm[0]:.9f},{nrm[1]:.9f},{nrm[2]:.9f}))")
            rd = add(f"DIRECTION('',({ref[0]:.9f},{ref[1]:.9f},{ref[2]:.9f}))")
            ax = add(f"AXIS2_PLACEMENT_3D('',#{cp[int(a)]},#{nd},#{rd})")
            pl = add(f"PLANE('',#{ax})")
            faces.append(add(f"ADVANCED_FACE('',(#{fb}),#{pl},.T.)"))
            count += 1
        return add("CLOSED_SHELL('',(" + ",".join(f"#{f}" for f in faces) + "))")

    items = []
    o = add("CARTESIAN_POINT('',(0.,0.,0.))")
    zd = add("DIRECTION('',(0.,0.,1.))")
    xd = add("DIRECTION('',(1.,0.,0.))")
    items.append(add(f"AXIS2_PLACEMENT_3D('',#{o},#{zd},#{xd})"))
    for si, ts in enumerate(solids):
        label = nm if len(solids) == 1 else f"{nm} {si + 1}"
        outer = shell(ts, False)
        if si in holder:                                                    # (a cavity's triangles point out of the material: turned round they enclose the cavity)
            voids = [add(f"ORIENTED_CLOSED_SHELL('',*,#{shell(cavities[ci], True)},.F.)") for ci in holder[si]]
            items.append(add(f"BREP_WITH_VOIDS('{label}',#{outer},(" + ",".join(f"#{x}" for x in voids) + "))"))
        else:
            items.append(add(f"MANIFOLD_SOLID_BREP('{label}',#{outer})"))
    lu = add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    au = add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    su = add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    un = add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-04),#{lu},'distance_accuracy_value','')")
    ctx = add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{un}))GLOBAL_UNIT_ASSIGNED_CONTEXT((#{lu},#{au},#{su}))REPRESENTATION_CONTEXT('',''))")
    rep = add("ADVANCED_BREP_SHAPE_REPRESENTATION('',(" + ",".join(f"#{x}" for x in items) + f"),#{ctx})")
    app = add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    pc = add(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    pr = add(f"PRODUCT('{nm}','{nm}','',(#{pc}))")
    add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{pr}))")
    pf = add(f"PRODUCT_DEFINITION_FORMATION('','',#{pr})")
    dc = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    pd = add(f"PRODUCT_DEFINITION('design','',#{pf},#{dc})")
    ps = add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")
    add(f"SHAPE_DEFINITION_REPRESENTATION(#{ps},#{rep})")
    head_ = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('Simulation Workbench shape'),'2;1');\n"
             f"FILE_NAME('{nm}.step','2026-01-01T00:00:00',('Simulation Workbench'),(''),'Simulation Workbench','Simulation Workbench','');\n"
             "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 3 1 1 }'));\nENDSEC;\nDATA;\n")
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write(head_ + "\n".join(lines) + "\nENDSEC;\nEND-ISO-10303-21;\n")
    return count


def main(argv: list) -> int:
    if len(argv) == 5 and argv[1] == "--step":
        v, t = step_surface(argv[2], float(argv[4]))
        np.savez(argv[3], v=v, t=t)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except ShapeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
