"""The structural problem the optimiser solves, built from the project's tetrahedral mesh, its materials and its boundary conditions.

Supported conditions (the same ones the static study has): fixed support, frictionless support / symmetry plane, prescribed displacement, force and
pressure on faces. Own weight is NOT part of the optimisation (it changes with the shape); the study says so when gravity is on.

The elements next to a support or a loaded face are kept solid (`passive`): material is never removed where the load goes in. Everything else in the
chosen parts is the design space."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

from .fe import Assembler, unit_stiffness

SUPPORTED = ("fixed_support", "frictionless_support", "symmetry", "force", "pressure", "keep_solid", "free")


class ProblemError(ValueError):
    """A set-up the optimiser cannot start from; the message says what to change."""


class TooLarge(ProblemError):
    """The built-in optimiser's filter is too big for this mesh and computer. beso counts its own size and may still run."""


@dataclass
class Problem:
    nodes: np.ndarray
    tets: np.ndarray
    volume: np.ndarray                 # (N,) element volumes, m3
    weight: np.ndarray                 # (N,) element masses at full density, kg (the volume target is a mass target)
    E0: np.ndarray                     # (N,) Young's modulus of the solid material, Pa
    Ke: np.ndarray                     # (N, 144) element stiffness for unit modulus
    asm: Assembler
    f: np.ndarray
    fixed: np.ndarray                  # constrained dofs
    fixed_val: np.ndarray
    pen: list                          # [(nodes, unit normals)] frictionless supports that are not along an axis (penalty)
    passive: np.ndarray                # (N,) kept solid
    design: np.ndarray                 # (N,) free to change
    centroid: np.ndarray               # (N, 3)
    h: float                           # typical element size, m
    applied: np.ndarray                # total applied force, N
    notes: list = field(default_factory=list)
    bc_report: dict = field(default_factory=dict)
    body_id: np.ndarray | None = None
    thickness: float = 0.0                              # a typical wall thickness (m): twice the volume over the surface area
    keep_points: dict = field(default_factory=dict)    # {condition name: centres of its triangles}: the faces that keep material
    passive0: np.ndarray | None = None                  # the kept-solid elements before they were thickened (see grow_kept)
    design0: np.ndarray | None = None
    owners0: dict = field(default_factory=dict)
    owners: dict = field(default_factory=dict)         # {condition name: the elements it keeps solid}
    mirror_planes: list = field(default_factory=list)   # [(axis, position)] flat symmetry planes of a half model: the filter sees the mirrored part
    empty: np.ndarray | None = None                     # (N,) the elements inside a 'keep empty' shape: no material, whatever the load path wants

    @property
    def n(self) -> int:
        return len(self.tets)

    @property
    def ndof(self) -> int:
        return self.asm.ndof

    def grow_kept(self, r: float):
        """Keep the material within half the smallest feature size (r / 2) of every Keep solid face, not only the one layer of cells that owns the face: a skin one cell
        thick is no pad and no boss, it hangs on the rest by its edges. (Supports and loads keep the single layer: thicker kept layers there made the result depend on
        the mesh.) Idempotent; call it with the radius the run uses."""
        from scipy.spatial import cKDTree
        if self.passive0 is None:
            self.passive0, self.design0, self.owners0 = self.passive.copy(), self.design.copy(), {k: v.copy() for k, v in self.owners.items()}
        passive, design = self.passive0.copy(), self.design0.copy()
        owners = {k: v.copy() for k, v in self.owners0.items()}
        for name, pts in self.keep_points.items():
            if not len(pts):
                continue
            d, _ = cKDTree(pts).query(self.centroid)
            near = d <= 0.5 * r
            passive |= near
            design &= ~near
            owners[name] = np.union1d(owners.get(name, np.zeros(0, np.int64)), np.flatnonzero(near))
        self.passive, self.design, self.owners = passive, design, owners

    def penalty_matrix(self, k: float):
        if not self.pen:
            return None
        rows, cols, vals = [], [], []
        for nodes, nn in self.pen:
            for i in range(3):
                for j in range(3):
                    rows.append(3 * nodes + i)
                    cols.append(3 * nodes + j)
                    vals.append(k * nn[:, i] * nn[:, j])
        return sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(self.ndof, self.ndof)).tocsr()


def tri_owners(mesh: dict) -> np.ndarray:
    """A tetrahedron owning each boundary triangle of the CAD faces."""
    if "tri_owner" in mesh:
        return np.asarray(mesh["tri_owner"], np.int64)
    loc = np.array([[1, 2, 3], [0, 3, 2], [0, 1, 3], [0, 2, 1]])
    t = mesh["tets"].astype(np.int64)
    F = np.sort(t[:, loc].reshape(-1, 3), axis=1)
    cells = np.repeat(np.arange(len(t)), 4)
    T = np.sort(mesh["tris"].astype(np.int64), axis=1)
    _, inv = np.unique(np.vstack([F, T]), axis=0, return_inverse=True)
    inv = inv.ravel()
    first = np.full(inv.max() + 1, -1)
    first[inv[: len(F)][::-1]] = cells[::-1]
    own = first[inv[len(F):]]
    own[own < 0] = 0
    return own


def _tri_geometry(p, t, tr, own):
    """(outward unit normals, areas) of boundary triangles; outward = away from the owning tetrahedron."""
    a, b, c = p[tr[:, 0]], p[tr[:, 1]], p[tr[:, 2]]
    nA = 0.5 * np.cross(b - a, c - a)
    out = (a + b + c) / 3 - p[t[own]].mean(axis=1)
    nA *= np.where(np.einsum("ij,ij->i", nA, out) < 0, -1.0, 1.0)[:, None]
    A = np.linalg.norm(nA, axis=1)
    return nA / np.maximum(A, 1e-300)[:, None], A


def build(mesh: dict, body_props: dict, bcs: list, design_bodies=None, keep_layers: int = 0, gravity=None, log=print, keep_conditions_solid: bool = True,
          shapes=None) -> Problem:
    """mesh: nodes, tets, tet_vol, tris, tri_surf. body_props: {id: {E, nu, rho, name}}. bcs: the project's face conditions.
    design_bodies: ids of the parts that may change (None: all). keep_layers: extra layers of elements kept solid round the supports and loads.
    shapes: [{name, mode ('solid' or 'empty'), mask (N booleans: the elements whose centre is inside the shape)}]: a 'solid' shape keeps its material, an 'empty'
    shape takes the material out (see simwb.keepshape)."""
    p = np.asarray(mesh["nodes"], float)
    t = np.asarray(mesh["tets"], np.int64)
    tv = np.asarray(mesh["tet_vol"])
    tris = np.asarray(mesh["tris"], np.int64)
    ts = np.asarray(mesh["tri_surf"])
    N = len(t)
    E, nu, rho = np.zeros(N), np.zeros(N), np.zeros(N)
    for bid, bp in body_props.items():
        m = tv == int(bid)
        E[m], nu[m], rho[m] = float(bp["E"]), float(bp["nu"]), float(bp.get("rho") or 0.0)
    if (E <= 0).any():
        raise ProblemError("Some parts have no material (stiffness) yet: choose their materials in Setup.")
    if (rho <= 0).any():
        raise ProblemError("Some parts have no density: the volume target is a mass target, so every material needs a density.")
    Ke, V = unit_stiffness(p, t, nu)
    asm = Assembler(t, len(p))
    ndof = asm.ndof
    notes = []
    if gravity is not None and np.any(np.asarray(gravity, float)):
        notes.append("Own weight is left out of the optimisation (it changes with the shape): only the loads you set are used. Re-check the result with a static study that includes gravity.")

    own = tri_owners(mesh)
    f = np.zeros(ndof)
    fixed: dict = {}
    pen = []
    planes = []
    owners = {}
    keep_pts = {}
    passive = np.zeros(N, bool)
    applied = np.zeros(3)
    rep = {}
    n_load = n_support = 0
    for bc in bcs:
        kind = bc.get("type")
        if kind == "displacement":
            vals = [bc.get("params", {}).get(k) for k in ("ux_mm", "uy_mm", "uz_mm")]
            if any(v not in (None, "") and float(v) != 0.0 for v in vals):
                raise ProblemError(f"The condition '{bc.get('name', kind)}' moves a face by a given amount. The optimiser makes the part as stiff as possible "
                                   "against FORCES, so a prescribed movement cannot be used: replace it with a force or a pressure, or use a fixed support (a movement of zero).")
        if kind not in SUPPORTED and kind != "displacement":
            raise ProblemError(f"The condition '{bc.get('name', kind)}' ({kind}) cannot be used in a topology optimisation: use fixed or frictionless supports, "
                               "displacements, forces and pressures on faces.")
        if kind == "free":
            continue
        sel = np.isin(ts, [int(x) for x in bc.get("faces", [])])
        tr = tris[sel]
        if not len(tr):
            log(f"warning: condition '{bc.get('name', kind)}' has no mesh faces")
            continue
        n_hat, A = _tri_geometry(p, t, tr, own[sel])
        nodes = np.unique(tr.ravel())
        prm = bc.get("params") or {}
        if (kind != "symmetry" and keep_conditions_solid) or kind == "keep_solid":   # (material is kept where the part is held or loaded, and where the user says; a mirror plane is neither)
            passive[own[sel]] = True
            owners[bc.get("name", kind)] = np.unique(own[sel])
            if kind == "keep_solid":                                  # (a pad or a boss: real thickness; supports and loads keep the single layer of cells that owns the face)
                keep_pts[bc.get("name", kind)] = p[tr].mean(axis=1)
        rep[bc.get("name", kind)] = {"type": kind, "area_m2": float(A.sum())}
        if kind == "fixed_support":
            n_support += 1
            for d in (3 * nodes[:, None] + np.arange(3)).ravel():
                fixed[int(d)] = 0.0
        elif kind == "displacement":
            n_support += 1
            for k, key in enumerate(("ux_mm", "uy_mm", "uz_mm")):
                v = prm.get(key)
                if v is None or v == "":
                    continue
                for nd in nodes:
                    fixed[int(3 * nd + k)] = float(v) * 1e-3
        elif kind in ("frictionless_support", "symmetry"):
            n_support += 1
            # normals are worked out for each CAD face on its own (as the static solver does): a node on the edge between two faces of one condition must be
            # held along BOTH normals; one normal averaged over the two faces (a diagonal) left it free to slide along the edge
            tsel = ts[sel]
            tol = 1e-6 * max(float(np.ptp(p, axis=0).max()), 1e-30)
            for fid in np.unique(tsel):
                mk = tsel == fid
                nodes_f = np.unique(tr[mk].ravel())
                nn = np.zeros((len(p), 3))
                for col in range(3):
                    np.add.at(nn, tr[mk][:, col], n_hat[mk] * A[mk][:, None])
                nn = nn[nodes_f]
                nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-300)[:, None]
                axis = np.argmax(np.abs(nn), axis=1)
                along = np.abs(nn[np.arange(len(nn)), axis]) > 0.999
                if kind == "symmetry" and along.all() and len(set(axis.tolist())) == 1:  # (the project's symmetry plane: the filter sees the mirror image; a roller is not a mirror)
                    ax0 = int(axis[0])
                    coord = p[nodes_f, ax0]
                    at = float(coord.mean())
                    if np.ptp(coord) < tol and not any(a == ax0 and abs(x - at) < tol for a, x in planes):   # (two faces in one plane: one mirror, not two)
                        planes.append((ax0, at))
                for nd, k in zip(nodes_f[along], axis[along]):          # (a plane across an axis: that one displacement is held, exactly)
                    fixed[int(3 * nd + k)] = 0.0
                if (~along).any():                                     # (a tilted or curved face: held by a stiff penalty)
                    pen.append((nodes_f[~along], nn[~along]))
        elif kind == "keep_solid":                                 # (no force, no support: only the material next to these faces stays)
            pass
        else:                                                      # force or pressure
            n_load += 1
            if kind == "force":
                F = np.array([float(prm.get(k) or 0.0) for k in ("fx_N", "fy_N", "fz_N")])
                tri_F = (A / A.sum())[:, None] * F[None, :]
            else:
                tri_F = -float(prm.get("pressure_Pa") or 0.0) * (A[:, None] * n_hat)
            for col in range(3):
                np.add.at(f, (3 * tr[:, col, None] + np.arange(3)).ravel(), (tri_F / 3.0).ravel())
            applied += tri_F.sum(axis=0)
            rep[bc.get("name", kind)]["force_N"] = tri_F.sum(axis=0).tolist()
    if not fixed and not pen:
        raise ProblemError("The part is not supported: add a fixed support (or supports that stop it moving freely) before optimising.")
    if n_load == 0:
        raise ProblemError("There is no load: add a force or a pressure on a face. Without a load there is nothing to carry and nothing to optimise.")
    if np.linalg.norm(f) == 0:
        raise ProblemError("The loads add up to zero force: check the values of the forces and pressures.")
    for _ in range(int(keep_layers)):
        near = np.isin(t, np.unique(t[passive])).any(axis=1)
        passive |= near
    cond_owned = passive.copy()                                          # (the elements a support, a load or a Keep solid face is attached to)
    empty = np.zeros(N, bool)
    empty_masks = {}
    for sh in shapes or []:
        mask = np.asarray(sh["mask"], bool)
        if len(mask) != N:
            raise ProblemError(f"The keep shape '{sh['name']}' was made for another mesh: remove it and add it again, or mesh again.")
        if not mask.any():
            notes.append(f"The shape '{sh['name']}' contains no element of the mesh (it lies outside the part, or is smaller than one cell), so it has no effect.")
            continue
        if sh["mode"] == "solid":
            passive |= mask
            owners[sh["name"]] = np.flatnonzero(mask)
        elif sh["mode"] == "empty":
            hit = [k for k, v in owners.items() if k not in {s2["name"] for s2 in shapes} and np.isin(v, np.flatnonzero(mask)).any()]
            if hit:
                raise ProblemError(f"The empty shape '{sh['name']}' takes away the material that '{hit[0]}' is attached to: move the shape off that face, or move the face.")
            empty |= mask
            empty_masks[sh["name"]] = mask
    design = np.isin(tv, [int(b) for b in design_bodies]) if design_bodies is not None else np.ones(N, bool)
    both = empty & (passive | ~design)
    if both.any():
        notes.append(f"{int(both.sum()):,} element(s) lie in an empty shape and also in material that is kept solid (a part marked 'keep solid', a keep-solid shape, or the material at a support or "
                     "a load): they stay solid.")
    empty &= ~both
    if empty.any():                                                      # (an empty shape that cuts the part in two: the load is then joined to no support)
        from .check import held_pieces, tet_components
        alive = ~empty
        sup = np.zeros(len(p), bool)
        sup[np.unique(np.array(sorted(fixed), np.int64) // 3)] = True if fixed else False
        for pn, _ in pen:
            sup[pn] = True
        loaded = np.abs(f.reshape(-1, 3)).sum(axis=1) > 0
        if not len(held_pieces(t[alive], tet_components(t[alive]), sup, loaded)):
            alone = []                                                   # (the shapes that cut the part by themselves: they are the ones to name)
            for nm_, mk in empty_masks.items():
                ok_ = ~(mk & ~both)
                if not len(held_pieces(t[ok_], tet_components(t[ok_]), sup, loaded)):
                    alone.append(nm_)
            names = ", ".join(f"'{s}'" for s in (alone or list(empty_masks)))
            raise ProblemError(f"The empty shape {names} cuts the part so that no piece of it joins a load to a support. Make the shape smaller or move it, or move the load or the support.")
    design &= ~passive
    passive = ~design                                                    # (kept solid: round the supports and loads, and every part marked 'keep solid')
    passive &= ~empty
    design |= empty                                                      # (an empty element is a design element held at no material: see Optimiser.void)
    if not design.any():
        raise ProblemError("Nothing is left to optimise: the supports, the loaded faces" + (" and the shapes you keep solid" if shapes else "") + " fill the whole design space. "
                           + ("Make the shapes smaller, or choose" if shapes else "Choose") + " a part that is bigger than its supports.")
    fd = np.array(sorted(fixed), np.int64)
    c = p[t].mean(axis=1)
    h = float(np.median((6 * np.sqrt(2) * V) ** (1.0 / 3.0)))
    a_, b_, c_ = p[tris[:, 0]], p[tris[:, 1]], p[tris[:, 2]]
    area = float(0.5 * np.linalg.norm(np.cross(b_ - a_, c_ - a_), axis=1).sum()) or 1e-30
    weight = rho * V
    if empty.any():
        weight = np.where(empty, 0.0, weight)                           # (the share of the mass to keep is a share of what can be material: the part without the empty shapes)
        E = np.where(empty, E * 1e-6, E)                                # (and the solid part used as the reference has no stiffness there either)
    return Problem(p, t, V, weight, E, Ke, asm, f, fd, np.array([fixed[int(d)] for d in fd]), pen, passive, design, c, h, applied, notes, rep, tv,
                   thickness=2.0 * float(V.sum()) / area, owners=owners, mirror_planes=planes, keep_points=keep_pts, empty=empty)
