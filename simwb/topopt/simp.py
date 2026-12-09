"""Topology optimisation by SIMP: the stiffest shape for a given mass.

Minimise the compliance c = f . u (how much the loads bend the part: small is stiff) with the mass held at the target. Each element has a density
x between 0 (empty) and 1 (solid) and a stiffness E0 (x^p) with p = 3, which makes grey elements poor value so the design turns black and white.

    density filter   x~ = P x       P averages the densities within a radius (metres) with a cone weight: no checkerboards, and members no thinner
                                    than the radius, whatever the mesh
    projection       xb = H(x~)     a smooth step (tanh) that grows sharper in stages (beta 1, 2, 4, 8): a crisp black-and-white shape
    sensitivity      dc/dxb = -p xb^(p-1) E0 u_e^T Ke u_e   (u_e: element displacements); the chain rule through projection and filter follows
    update           optimality criteria: x <- x sqrt(-dc/(lambda dm)) with limits on the move, lambda found by bisection so the mass is exact

Solid elements next to supports and loads stay solid. Linear tetrahedra (see fe.py); the result is a concept shape to re-check with a static study.
The density filter, projection and OC update follow the standard formulation (Bendsoe-Sigmund 2003; Wang, Lazarov, Sigmund 2011; Andreassen et al. 2011)."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass

import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree

from .. import memlimit
from ..solvers.modal_fem import MAX_DOF, MAX_DOF_SUPERLU, _pardiso
from ..solvers.static_fem import _factor_solve
from .fe import element_energy
from .problem import Problem, ProblemError, TooLarge

MAX_PAIRS = 40_000_000
TARGET_PAIRS = 35_000_000          # a default feature size is shrunk (towards 3 cells) until the filter has no more links than this
MASS_TOL = 1e-3                    # the final mass meets the target to within this share of the part's mass, or the notes and the headline say what it is
MASS_STEPS = 20                    # extra iterations at the end, at most, to bring the mass back to the target


@dataclass
class Settings:
    volume_fraction: float = 0.3         # the mass to keep, as a share of the whole part
    radius: float | None = None          # minimum member size / filter radius, m (None: chosen from the part and the mesh)
    penal: float = 3.0
    max_iter: int = 200
    stage_iters: int = 30                # at most this many iterations at each sharpness (beta) before it is doubled
    move: float = 0.2
    projection: bool = True
    beta_max: float = 8.0
    tol: float = 2e-3                    # the largest change of the filtered density between two iterations that counts as settled
    xmin: float = 1e-3
    emin: float = 1e-9                   # stiffness of empty material, relative to solid
    cleanup_islands: bool = True         # at the end, empty the pieces that float (joined to no support) and let the freed mass go where it works


MIN_CELLS = 3.0          # the smallest member size, in element sizes: below this the shape and its stiffness depend on the mesh (14 % at 2, 6 % at 2.5)
GOOD_CELLS = 4.0


def default_radius(problem: Problem) -> float:
    """4 % of the part's largest size, but never less than four element sizes (a member must be several cells wide to be described, and the result
    then no longer depends on the mesh)."""
    size = float(np.ptp(problem.nodes, axis=0).max())
    return max(0.04 * size, GOOD_CELLS * problem.h)


def estimate(problem: Problem, radius: float) -> dict:
    """What a run needs: memory (bytes), filter links, unknowns, and whether the machine can do it. The links are counted on a sample of elements
    (a thin part has far fewer neighbours than a ball of the same radius would)."""
    N = problem.n
    rng = np.random.default_rng(0)
    pick = rng.choice(N, size=min(N, 300), replace=False)
    tree = cKDTree(problem.centroid)
    per = float(np.mean(tree.query_ball_point(problem.centroid[pick], radius, return_length=True)))
    pairs = N * per
    mem = N * 144 * (8 + 8 + 8) + pairs * 20 + problem.ndof * 400
    free = memlimit.memory()[1]
    limit = MAX_DOF if _pardiso() is not None else MAX_DOF_SUPERLU
    return {"elements": N, "unknowns": problem.ndof, "filter_pairs": int(pairs), "memory_bytes": int(mem), "free_bytes": int(free),
            "dof_limit": limit, "fits": bool(problem.ndof <= limit and pairs <= MAX_PAIRS and mem < 0.6 * free)}


def _proj(x, beta, eta=0.5):
    a, b = np.tanh(beta * eta), np.tanh(beta * (1 - eta))
    t = np.tanh(beta * (x - eta))
    return (a + t) / (a + b), beta * (1 - t * t) / (a + b)


def preflight(pb: Problem, s: Settings) -> dict:
    """Everything that can be refused or noted before a run, without building the filter: the share of the mass to keep, the smallest feature size
    against the mesh, the size of the problem against the memory that is free, the material kept solid round supports and loads.
    Returns {"radius", "estimate", "notes", "kept_solid_share"}; raises ProblemError with what to change."""
    if not 0.02 <= s.volume_fraction < 1.0:
        raise ProblemError("The mass to keep must be between 2 % and 99 % of the part.")
    notes = list(pb.notes)
    r = s.radius if s.radius else default_radius(pb)
    if not s.radius:                                                             # (a feature size nobody chose: as large as is wise, as small as the filter can afford)
        r0 = r
        while r > MIN_CELLS * pb.h * 1.001 and estimate(pb, r)["filter_pairs"] > TARGET_PAIRS:
            r = max(MIN_CELLS * pb.h, 0.92 * r)
        if r < r0 * 0.999:
            notes.append(f"The smallest feature size was set to {r * 1e3:.1f} mm ({r / pb.h:.1f} mesh cells), below the {r0 * 1e3:.1f} mm that would suit this mesh best, so that the filter fits in memory "
                         "and the iterations stay quick. A coarser mesh allows a larger one.")
    if r < MIN_CELLS * pb.h:
        if r < MIN_CELLS * pb.h * 0.995:                                         # (a rounding gap is not a change: nothing to say)
            a, b = r * 1e3, MIN_CELLS * pb.h * 1e3
            nd = 2 if f"{a:.2g}" != f"{b:.2g}" else 3
            notes.append(f"The smallest feature size was raised from {a:.{nd}g} mm to {b:.{nd}g} mm ({MIN_CELLS:g} element sizes): a member "
                         "must be several cells wide, or the shape and its stiffness depend on the mesh. Use a finer mesh for finer members.")
        r = MIN_CELLS * pb.h
    elif r < GOOD_CELLS * pb.h:
        notes.append(f"The smallest feature size is {r / pb.h:.1f} element sizes. The stiffness can change by several per cent with the mesh. Use {GOOD_CELLS:g} or more ({GOOD_CELLS * pb.h * 1e3:.2g} mm) for a result that does not.")
    if pb.thickness > 0 and r > 0.9 * pb.thickness:
        notes.append(f"Walls are about {pb.thickness * 1e3:.1f} mm thick. The smallest feature is {r * 1e3:.1f} mm: the optimiser cannot thin them. Use a finer mesh and a smaller feature.")
    pb.grow_kept(r)                                                              # (kept material gets real thickness before the share of the mass kept solid is judged)
    est = estimate(pb, r)
    if est["unknowns"] > est["dof_limit"]:
        raise ProblemError(f"The mesh gives {est['unknowns']:,} unknowns (limit {est['dof_limit']:,}"
                           + ("" if est["dof_limit"] == MAX_DOF else "; 400,000 with the optional 'pypardiso' package") + "). Use a coarser mesh for the optimisation.")
    if est["filter_pairs"] > MAX_PAIRS:
        less = "Use a coarser mesh." if r <= MIN_CELLS * pb.h * 1.001 else "Reduce the feature size or use a coarser mesh."      # (3 cells is the smallest)
        raise TooLarge(f"The smallest feature size ({r * 1e3:.3g} mm) is large for a mesh with {pb.n:,} elements ({est['filter_pairs'] / 1e6:.0f} million filter links). "
                       + less)
    if est["memory_bytes"] > 0.6 * est["free_bytes"]:
        raise TooLarge(f"This run needs about {est['memory_bytes'] / 2 ** 30:.1f} GB and only {est['free_bytes'] / 2 ** 30:.1f} GB is free: use a coarser mesh, "
                           "a larger smallest feature size, or close other programs.")
    total = float(pb.weight.sum())
    kept = float(pb.weight[~pb.design].sum()) / total
    if kept >= s.volume_fraction:
        raise ProblemError(f"The material kept solid (round the supports and loads, and the parts you marked 'keep solid') already weighs {100 * kept:.0f} % of the part, which is "
                           f"more than the {100 * s.volume_fraction:.0f} % to keep. Ask for more, load and support smaller faces, or let more parts change.")
    return {"radius": r, "estimate": est, "notes": notes, "kept_solid_share": kept}


class Optimiser:
    def __init__(self, problem: Problem, settings: Settings | None = None, log=print):
        self.pb, self.s, self.log = problem, settings or Settings(), log
        s, pb = self.s, problem
        info = preflight(pb, s)
        self.notes = info["notes"]
        r = self.radius = info["radius"]
        self.estimate = info["estimate"]
        self.P = self._filter(r)
        self.PT = self.P.T.tocsr()
        w = pb.weight
        self.m_total = float(w.sum())
        self.m_target = s.volume_fraction * self.m_total
        self.m_passive = float(w[~pb.design].sum())
        self.free = np.ones(pb.ndof, bool)
        self.free[pb.fixed] = False
        K1 = pb.asm.matrix(pb.Ke * pb.E0[:, None])
        self.kpen = 1e4 * float(K1.diagonal().max())
        self.Kpen = pb.penalty_matrix(self.kpen)
        self._solid = K1
        self.idx = np.flatnonzero(pb.design)
        self.void = (np.asarray(pb.empty, bool)[self.idx].copy() if pb.empty is not None else np.zeros(len(self.idx), bool))   # (design elements emptied for good: the pieces that float, and the elements in a 'keep empty' shape)
        self.sup_mask = np.zeros(len(pb.nodes), bool)
        self.sup_mask[np.unique(pb.fixed // 3)] = True
        self.load_mask = np.abs(pb.f.reshape(-1, 3)).sum(axis=1) > 0
        self.removed_share = 0.0
        self.removed_pieces = 0
        self.log(f"Topology optimisation: {pb.n:,} elements ({len(self.idx):,} free to change), {pb.ndof:,} unknowns, member size {r * 1e3:.3g} mm, "
                 f"keep {100 * s.volume_fraction:.0f} % of the mass")

    def _filter(self, r: float) -> sp.csr_matrix:
        """Density filter: each element's density is the average of its neighbours within r (cone weight, weighted by their volume, so a refined or graded
        mesh gives the same shape). Next to a symmetry plane of a half model the mirror image of the part counts as neighbours too."""
        pb = self.pb
        n, c = pb.n, pb.centroid
        tree = cKDTree(c)
        W = tree.sparse_distance_matrix(tree, r, output_type="coo_matrix")
        W.data = r - W.data                                   # (cone weight; the distance of an element to itself is 0, but sparse output drops zeros)
        W = (W + sp.identity(n) * r).tocsr()
        for axis, pos in pb.mirror_planes:
            near = np.flatnonzero(np.abs(c[:, axis] - pos) < r)
            if not len(near):
                continue
            g = c[near].copy()
            g[:, axis] = 2 * pos - g[:, axis]
            Wg = tree.sparse_distance_matrix(cKDTree(g), r, output_type="coo_matrix").tocoo()
            Wg = sp.coo_matrix((r - Wg.data, (Wg.row, near[Wg.col])), shape=(n, n))
            W = W + Wg.tocsr()
        W = (W @ sp.diags(pb.volume)).tocsr()
        hs = np.asarray(W.sum(axis=1)).ravel()
        return (sp.diags(1.0 / hs) @ W).tocsr()

    @classmethod
    def analysis_only(cls, problem: Problem, settings: Settings):
        """solve() and baseline() without the filter or the optimiser's state: for another optimiser (beso) that wants its designs judged the same way."""
        self = cls.__new__(cls)
        self.pb, self.s, self.log, self.notes = problem, settings, lambda *_: None, []
        self.free = np.ones(problem.ndof, bool)
        self.free[problem.fixed] = False
        self._solid = problem.asm.matrix(problem.Ke * problem.E0[:, None])
        self.Kpen = problem.penalty_matrix(1e4 * float(self._solid.diagonal().max()))
        return self

    # ------------------------------------------------------------------ the analysis
    def solve(self, xb: np.ndarray, K=None):
        pb = self.pb
        if K is None:
            E = pb.E0 * (self.s.emin + (1 - self.s.emin) * xb ** self.s.penal)
            K = pb.asm.matrix(pb.Ke * E[:, None])
        if self.Kpen is not None:
            K = K + self.Kpen
        u = np.zeros(pb.ndof)
        u[pb.fixed] = pb.fixed_val
        fr = self.free
        Kc = K.tocsr()
        Kr = Kc[fr]
        Kff = Kr[:, fr]
        rhs = pb.f[fr] - Kr[:, ~fr] @ u[~fr]
        loose = ("The supports do not hold the part in place (it could move or turn freely): add a fixed support, or supports that stop it moving and turning "
                 "in every direction.")
        try:
            uf = _factor_solve(Kff, rhs, lambda *_: None)
        except Exception as e:  # noqa: BLE001
            raise ProblemError(loose) from e
        if not np.all(np.isfinite(uf)):
            raise ProblemError(loose)
        rel = float(np.linalg.norm(Kff @ uf - rhs) / max(np.linalg.norm(rhs), 1e-300))
        for _ in range(2):                                           # (a thin slab is badly conditioned: the first solution can be good to only 4 or 5 digits, one or two
            if rel <= 1e-5:                                          # steps of iterative refinement make it good, where a part that really is free stays far off)
                break
            try:
                uf = uf + _factor_solve(Kff, rhs - Kff @ uf, lambda *_: None)
            except Exception:  # noqa: BLE001
                break
            rel = float(np.linalg.norm(Kff @ uf - rhs) / max(np.linalg.norm(rhs), 1e-300))
        if rel > 1e-5:
            raise ProblemError(loose + f" (the equations could only be solved to {rel:.0e})")
        u[fr] = uf
        return u, K

    def baseline(self) -> dict:
        """The part left solid: its compliance, and how well the equations are solved (the residual at the free unknowns, relative to the load).
        It says how stiff the design could be at best, which is what "stiffness kept" is measured against."""
        pb = self.pb
        u, K = self.solve(np.ones(pb.n), self._solid)
        c = float(pb.f @ u)
        res = self._solid @ u - pb.f
        if self.Kpen is not None:
            res = res + self.Kpen @ u
        rel = float(np.linalg.norm(res[self.free]) / max(np.linalg.norm(pb.f), 1e-30))
        if rel > 1e-6:
            self.notes.append(f"The equations of the solid part are solved only to {rel:.1e} (relative): the supports may leave the part free to move.")
        self.balance = rel
        return {"compliance": c, "balance": rel, "u": u}

    # ------------------------------------------------------------------ one evaluation: compliance, mass and their gradients
    def evaluate(self, xd: np.ndarray, beta: float, penal: float | None = None):
        pb, s = self.pb, self.s
        p = penal if penal is not None else s.penal
        x = np.ones(pb.n)
        x[self.idx] = xd
        xt = self.P @ x
        xt[pb.passive] = 1.0
        if pb.empty is not None:
            xt[pb.empty] = 0.0                                   # (no material in a keep-empty shape, whatever the filter carries into it)
        xb, dxb = _proj(xt, beta) if s.projection else (xt, np.ones_like(xt))
        E = pb.E0 * (s.emin + (1 - s.emin) * xb ** p)
        u, _ = self.solve(xb, pb.asm.matrix(pb.Ke * E[:, None]))
        ce = element_energy(pb.asm.edof, pb.Ke, u)
        c = float(pb.f @ u)
        dc_dxb = -p * (1 - s.emin) * xb ** (p - 1) * pb.E0 * ce
        dxt = dxb.copy()
        dxt[pb.passive] = 0.0
        if pb.empty is not None:
            dxt[pb.empty] = 0.0
        dc = (self.PT @ (dc_dxb * dxt))[self.idx]
        dm = (self.PT @ (pb.weight * dxt))[self.idx]
        m = float((pb.weight * xb).sum())
        return {"c": c, "dc": dc, "m": m, "dm": dm, "xb": xb, "u": u, "ce": ce}

    def mass_of(self, xd: np.ndarray, beta: float) -> float:
        x = np.ones(self.pb.n)
        x[self.idx] = xd
        xt = self.P @ x
        xt[self.pb.passive] = 1.0
        if self.pb.empty is not None:
            xt[self.pb.empty] = 0.0
        xb = _proj(xt, beta)[0] if self.s.projection else xt
        return float((self.pb.weight * xb).sum())

    def oc(self, xd, dc, dm, beta):
        """Optimality-criteria step; lambda by bisection so that the mass after filtering and projection is the target."""
        s = self.s
        B = np.maximum(-dc / np.maximum(dm, 1e-30), 1e-30)
        mv = s.move if beta <= 2.0 else s.move * 2.0 / beta       # (smaller steps as the shape sharpens: the designs stops flipping between its limits)
        lo = np.maximum(s.xmin, xd - mv)
        hi = np.minimum(1.0, xd + mv)
        lo[self.void] = hi[self.void] = s.xmin
        l1, l2 = np.log(B.min() * 1e-6), np.log(B.max() * 1e6)
        xn = xd
        for _ in range(60):
            lm = 0.5 * (l1 + l2)
            xn = np.clip(xd * np.sqrt(B / np.exp(lm)), lo, hi)
            if self.mass_of(xn, beta) > self.m_target:
                l1 = lm
            else:
                l2 = lm
            if l2 - l1 < 1e-9:
                break
        return xn

    # ------------------------------------------------------------------ the loop
    def run(self, on_iter=None, should_stop=None) -> dict:
        from . import check as tcheck
        pb, s = self.pb, self.s
        t0 = time.time()
        base = self.baseline()
        c_full = base["compliance"]
        self.c_full = c_full
        self.log(f"Solid part: compliance {c_full:.4g} J x 2; equation residual {base['balance']:.1e}")
        xd = np.where(self.void, s.xmin, np.full(len(self.idx), min(max(s.volume_fraction, 0.05), 0.95)))
        beta = 1.0
        hist, since = [], 0
        stopped = converged = False
        wd = pb.weight[self.idx]

        def step(xd, beta):
            ev = self.evaluate(xd, beta)
            xn = self.oc(xd, ev["dc"], ev["dm"], beta)
            df = np.zeros(pb.n)
            df[self.idx] = xn - xd
            change = float(np.abs(self.P @ df)[self.idx].max())      # (how much the filtered density, the shape itself, changes)
            des = ev["xb"][self.idx]
            grey = float((wd * ((des > 0.1) & (des < 0.9))).sum() / wd.sum())
            rec = {"iteration": len(hist) + 1, "compliance": ev["c"], "mass_fraction": ev["m"] / self.m_total, "change": change, "beta": beta, "grey": grey,
                   "seconds": time.time() - t0}
            hist.append(rec)
            self.log(f"iteration {rec['iteration']}: compliance {ev['c']:.4g}, mass {100 * rec['mass_fraction']:.1f} %, change {change:.3f}, beta {beta:g}, grey {100 * grey:.0f} %")
            if on_iter is not None:
                on_iter(rec, ev["xb"])
            return xn, change

        for it in range(1, s.max_iter + 1):
            xd, change = step(xd, beta)
            since += 1
            last = [h["compliance"] for h in hist[-10:] if h["beta"] == beta]
            stalled = len(last) >= 10 and (max(last) - min(last)) < 4e-3 * float(np.mean(last))
            # (never sharpen after the last iteration: the design was brought to the mass target with the old sharpness, and with the new one it weighs something else)
            if s.projection and beta < s.beta_max and it < s.max_iter and (change < 0.01 or stalled or since >= s.stage_iters):
                beta, since = beta * 2.0, 0
                continue
            if (change < s.tol or stalled) and (not s.projection or beta >= s.beta_max):
                converged = True
                break
            if should_stop is not None and should_stop():
                stopped = True
                break
        # pieces that float carry nothing: empty them and let the mass they held go to the load path (two rounds at most)
        if s.cleanup_islands and not stopped:
            for _ in range(2):
                xb = self.evaluate(xd, beta)["xb"]
                keep = np.flatnonzero(xb >= 0.5)
                if not len(keep):
                    break
                t = pb.tets[keep]
                tlab = tcheck.tet_components(t)
                good = tcheck.held_pieces(t, tlab, self.sup_mask, self.load_mask)
                if not len(good):
                    break
                island = np.zeros(pb.n, bool)
                island[keep[~np.isin(tlab, good)]] = True
                cand = island[self.idx] & ~self.void
                share = float(wd[cand].sum() / self.m_total)
                if not cand.any() or share < 0.002:
                    break
                self.void |= cand
                xd = np.where(self.void, s.xmin, xd)
                self.removed_share += share
                self.removed_pieces += int(len(np.unique(tlab[~np.isin(tlab, good)])))
                for _k in range(40):
                    xd, change = step(xd, beta)
                    if change < s.tol or (should_stop is not None and should_stop()):
                        break
        # a run that ends off the mass target (a step that could not move far enough after the shape was sharpened or pieces were emptied) goes on until it is met
        if not stopped:
            for _ in range(MASS_STEPS):
                if abs(self.mass_of(xd, beta) - self.m_target) <= MASS_TOL * self.m_total or (should_stop is not None and should_stop()):
                    break
                xd, _change = step(xd, beta)
        # the shape that goes with the last design variables: one more evaluation, so density and numbers agree
        fin = self.evaluate(xd, beta)
        xb = fin["xb"]
        wt = pb.weight
        mass_sharp = float((wt * (xb >= 0.5)).sum() / self.m_total)
        out = {
            "density": xb, "design": xd, "compliance": fin["c"], "compliance_solid": c_full,
            "stiffness_kept": float(c_full / fin["c"]) if fin["c"] > 0 else None,
            "mass_fraction": float((wt * xb).sum() / self.m_total), "mass_fraction_threshold": mass_sharp,
            "grey_fraction": float((wd * ((xb[self.idx] > 0.1) & (xb[self.idx] < 0.9))).sum() / wd.sum()),
            "iterations": len(hist), "converged": converged, "stopped": stopped, "history": hist, "seconds": time.time() - t0,
            "radius_m": self.radius, "settings": asdict(s), "notes": self.notes, "force_balance_error": getattr(self, "balance", None),
            "n_elements": pb.n, "n_design": int(len(self.idx)), "n_unknowns": pb.ndof, "kept_solid_fraction": self.m_passive / self.m_total,
            "u": fin["u"], "element_energy": fin["ce"], "removed_floating_share": self.removed_share,
        }
        if not converged and not stopped:
            self.notes.append(f"Iteration limit ({s.max_iter}) reached. The shape may still change: run more iterations.")
        missed = abs(out["mass_fraction"] - s.volume_fraction) > MASS_TOL
        if missed:
            self.notes.append(f"The final mass is {100 * out['mass_fraction']:.1f} % of the part, not the {100 * s.volume_fraction:.0f} % asked for. Run more iterations.")
        if self.removed_share > 0:
            self.notes.append(f"{self.removed_pieces} floating piece(s) removed ({100 * self.removed_share:.1f} % of the mass)."
                              + ("" if missed else " The mass went to the load path."))
        if out["grey_fraction"] > 0.25:
            self.notes.append(f"{100 * out['grey_fraction']:.0f} % of the material is grey (not solid, not empty). The threshold changes the shape. Use a larger feature, a finer mesh or more iterations.")
        return out
