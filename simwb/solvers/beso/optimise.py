"""The Topology optimisation study solved by beso instead of the built-in optimiser.

Same problem (simwb.topopt.problem.Problem: mesh, materials, supports, loads, kept material), same result dictionary as simp.Optimiser.run, so the app
shows, checks and exports the shape the same way. beso removes whole elements, so the density is 1 or 0.

Each design is judged by the workbench's own linear solve (the same one the built-in optimiser uses), so "stiffness kept" means the same for both.

Differences from the built-in optimiser, each said in a note or refused:
  * a tilted or curved frictionless face cannot be passed to beso (refused);
  * the filter of beso does not see the mirror image across a symmetry plane (note);
  * pieces that float at the end are not removed (the connectivity check reports them)."""
from __future__ import annotations

import math
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from ... import memlimit
from ...topopt import simp
from ...topopt.fe import element_energy
from ...topopt.problem import Problem, ProblemError
from ..calculix import installer as ccx
from . import installer, runner

EMIN = 1e-6                # stiffness and mass of a removed element, relative to solid (what runner.config_domains gives beso)
PAIR_BYTES = 170           # beso's filter, plain Python: measured 147-169 bytes per pair of neighbouring elements
ELEMENT_BYTES = 9_000      # beso's per-element dictionaries, one CalculiX solve (1.06 GB at 211,000 tetrahedra) and the judging solve
SECONDS_PER_PAIR, SECONDS_PER_ELEMENT = 1.3e-6, 5e-5      # per iteration (32,400 tetrahedra with 13.5 million pairs: 19 s)


def available() -> bool:
    return installer.available() and ccx.find_ccx() is not None


def estimate(problem: Problem, radius: float) -> dict:
    """What a beso run needs. The links are counted on a sample of elements, as for the built-in optimiser."""
    N = problem.n
    pick = np.random.default_rng(0).choice(N, size=min(N, 300), replace=False)
    per = float(np.mean(cKDTree(problem.centroid).query_ball_point(problem.centroid[pick], radius, return_length=True)))
    pairs = N * max(per - 1.0, 0.0) / 2.0                 # (beso keeps each pair of neighbours once)
    mem = pairs * PAIR_BYTES + N * ELEMENT_BYTES
    free = memlimit.memory()[1]
    from ...solvers.modal_fem import MAX_DOF, MAX_DOF_SUPERLU, _pardiso

    limit = MAX_DOF if _pardiso() is not None else MAX_DOF_SUPERLU
    return {"elements": N, "unknowns": problem.ndof, "filter_pairs": int(pairs), "memory_bytes": int(mem), "free_bytes": int(free),
            "dof_limit": limit, "fits": bool(problem.ndof <= limit and mem < runner.MEMORY_SHARE * free)}


def _to_mass(share: float) -> int:
    """Iterations until beso reaches the mass: each takes off 1.5 % of what is left (its removal minus its addition ratio)."""
    return int(math.ceil(math.log(max(share, 0.01)) / math.log(1.0 - (runner.MASS_REMOVE - runner.MASS_ADD))))


def limit(share: float) -> int:
    """beso's own 'auto' iteration limit: to the mass, then up to 25 while the shape settles. It must not be raised: after the mass is reached the
    shape can cycle between three states that beso does not recognise, and only this limit ends the run."""
    return _to_mass(share) + 25


MIN_LAYERS = 1          # solid layers beso needs round supports and loads: the face cells alone are one cell deep with gaps, and what is removed round them
                        # leaves spikes and loose cells. The layer is not free: on a large supported face it takes much of the mass to keep.


def preflight(pb: Problem, s: simp.Settings) -> dict:
    """As simp.preflight, with beso's limits: {radius, estimate, notes, kept_solid_share, design_share}; raises ProblemError with what to change."""
    if not 0.02 <= s.volume_fraction < 1.0:
        raise ProblemError("The mass to keep must be between 2 % and 99 % of the part.")
    if pb.pen:
        raise ProblemError("beso cannot hold a tilted or curved frictionless face. Use the built-in optimiser, or a fixed support.")
    notes = list(pb.notes)
    r = s.radius if s.radius else simp.default_radius(pb)
    if r < simp.MIN_CELLS * pb.h:
        notes.append(f"The smallest feature size was raised to {simp.MIN_CELLS * pb.h * 1e3:.2g} mm ({simp.MIN_CELLS:g} element sizes). Use a finer mesh for finer members.")
        r = simp.MIN_CELLS * pb.h
    if not s.radius:                                      # (a size nobody chose is shrunk, down to 3 element sizes, until beso's filter fits)
        r0 = r
        while r > simp.MIN_CELLS * pb.h * 1.001 and not estimate(pb, r)["fits"]:
            r = max(simp.MIN_CELLS * pb.h, 0.92 * r)
        if r < r0 * 0.999:
            notes.append(f"The smallest feature size was set to {r * 1e3:.1f} mm, so that beso's filter fits in memory.")
    pb.grow_kept(r)
    notes.append("beso keeps at least one extra solid layer round supports and loads. Without it the shape has spikes and loose bits.")
    est = estimate(pb, r)
    if 0.6 * est["free_bytes"] < est["memory_bytes"] <= runner.MEMORY_SHARE * est["free_bytes"]:
        notes.append(f"beso needs about {est['memory_bytes'] / 2 ** 30:.1f} of the {est['free_bytes'] / 2 ** 30:.1f} GB free. Close other programs. "
                     "The computer can slow down, or the run can stop for lack of memory.")
    if est["unknowns"] > est["dof_limit"]:
        raise ProblemError(f"The mesh gives {est['unknowns']:,} unknowns (limit {est['dof_limit']:,}). Use a coarser mesh for the optimisation.")
    if est["memory_bytes"] > runner.MEMORY_SHARE * est["free_bytes"]:
        raise ProblemError(f"beso needs about {est['memory_bytes'] / 2 ** 30:.1f} GB. A run may use {100 * runner.MEMORY_SHARE:.0f} % of the free memory: {runner.MEMORY_SHARE * est['free_bytes'] / 2 ** 30:.1f} of "
                           f"{est['free_bytes'] / 2 ** 30:.1f} GB. Use a coarser mesh or the built-in optimiser, or close other programs.")
    total = float(pb.weight.sum())
    passive = float(pb.weight[~pb.design].sum())
    kept = passive / total
    if kept >= s.volume_fraction:
        raise ProblemError(f"The material kept solid already weighs {100 * kept:.0f} % of the part, more than the {100 * s.volume_fraction:.0f} % to keep. "
                           "Ask for more, or load and support smaller faces.")
    share = (s.volume_fraction * total - passive) / float(pb.weight[pb.design].sum())
    share = float(min(max(share, 0.0), 1.0))
    n_it = limit(share)
    minutes = n_it * (SECONDS_PER_PAIR * est["filter_pairs"] + SECONDS_PER_ELEMENT * pb.n) / 60.0
    notes.append("beso is the slower optimiser" + (f": up to about {minutes:.0f} min on this mesh." if minutes >= 2 else "."))
    if _to_mass(share) > s.max_iter:
        notes.append(f"beso needs about {_to_mass(share)} iterations to reach this mass. 'Most iterations' is {s.max_iter}: the shape may end heavier.")
    if pb.mirror_planes:
        notes.append("beso's filter does not mirror across the symmetry plane. Members can be thinner there.")
    return {"radius": r, "estimate": est, "notes": notes, "kept_solid_share": kept, "design_share": share, "minutes": minutes}


def deck(pb: Problem, props: dict) -> tuple:
    """The CalculiX model beso works on. Units mm, N, MPa, and coordinates moved clear of zero (beso sorts elements into boxes by rounded coordinates).

    Elements in a keep-empty shape are left out. One element group per part and kind (D: may be removed, F: stays). Returns (deck text, domains for
    runner.config_domains, element index of each deck element)."""
    p = pb.nodes
    span = float(np.ptp(p, axis=0).max())
    xyz = (p - p.min(axis=0) + span) * 1e3
    empty = pb.empty if pb.empty is not None else np.zeros(pb.n, bool)
    parts = pb.body_id if pb.body_id is not None else np.zeros(pb.n, int)
    groups, domains, order = [], [], []
    for k, bid in enumerate(np.unique(parts)):
        mat = props[int(bid)]
        for letter, mask in (("D", pb.design), ("F", ~pb.design)):
            ids = np.flatnonzero((parts == bid) & mask & ~empty)
            if len(ids):
                name = f"{letter}{k}x"
                groups.append((name, ids))
                domains.append({"name": name, "optimised": letter == "D", "E": float(mat["E"]) / 1e6, "nu": float(mat["nu"]), "rho": float(mat["rho"])})
                order.append(ids)
    order = np.concatenate(order)
    t = pb.tets[order].copy()
    q = xyz[t]
    flip = np.einsum("ij,ij->i", np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), q[:, 3] - q[:, 0]) < 0
    t[flip] = t[flip][:, [0, 2, 1, 3]]
    used = np.zeros(len(p), bool)
    used[t] = True
    out = ["*NODE, NSET=Nall"] + [f"{i + 1}, {xyz[i, 0]:.10g}, {xyz[i, 1]:.10g}, {xyz[i, 2]:.10g}" for i in np.flatnonzero(used)]
    e = 0
    for name, ids in groups:
        out.append(f"*ELEMENT, TYPE=C3D4, ELSET={name}")
        for el in t[e: e + len(ids)]:
            e += 1
            out.append(f"{e}, {el[0] + 1}, {el[1] + 1}, {el[2] + 1}, {el[3] + 1}")
    for d in domains:
        if not d["optimised"]:                            # (beso writes the materials of the groups it changes; the others need their own)
            out += [f"*MATERIAL, NAME=M{d['name']}", "*ELASTIC", f"{d['E']:.12g}, {d['nu']:.12g}",
                    f"*SOLID SECTION, ELSET={d['name']}, MATERIAL=M{d['name']}"]
    out += ["*STEP", "*STATIC", "*BOUNDARY"]
    out += [f"{dof // 3 + 1}, {dof % 3 + 1}, {dof % 3 + 1}, {val * 1e3:.12g}" for dof, val in zip(pb.fixed, pb.fixed_val) if used[dof // 3]]
    out.append("*CLOAD")
    out += [f"{dof // 3 + 1}, {dof % 3 + 1}, {pb.f[dof]:.12g}" for dof in np.flatnonzero(pb.f) if used[dof // 3]]
    out += ["*EL FILE", "S", "*END STEP", ""]
    return "\n".join(out), domains, order


class _Judge:
    """The workbench's own linear solve of a solid / empty design."""

    def __init__(self, pb: Problem, s: simp.Settings):
        self.pb, self.an = pb, simp.Optimiser.analysis_only(pb, s)
        self.empty = pb.empty if pb.empty is not None else np.zeros(pb.n, bool)

    def __call__(self, x: np.ndarray):
        pb = self.pb
        E = pb.E0 * (EMIN + (1.0 - EMIN) * x)
        u, _ = self.an.solve(x, pb.asm.matrix(pb.Ke * E[:, None]))
        return float(pb.f @ u), u


def run(pb: Problem, s: simp.Settings, props: dict, workdir: Path, log=print, on_iter=None, should_stop=None) -> dict:
    """The result of simp.Optimiser.run, from beso. props: {part id: {E, nu, rho}} (SI). on_iter(record, density) as for the built-in optimiser."""
    if not available():
        raise ProblemError("beso is not installed: install it in the Solve step.")
    t0 = time.time()
    info = preflight(pb, s)
    r, notes = info["radius"], [n for n in info["notes"] if not n.startswith("beso is the slower")]    # (the time estimate is for before the run)
    log(f"beso: {pb.n:,} elements ({int(pb.design.sum()):,} free to change), member size {r * 1e3:.3g} mm, keep {100 * s.volume_fraction:.0f} % of the mass")
    judge = _Judge(pb, s)
    base = judge.an.baseline()
    c_full = base["compliance"]
    text, domains, order = deck(pb, props)
    exe = ccx.find_ccx()
    conf = runner.config_domains(exe, domains, info["design_share"], r * 1e3, iterations_limit=min(s.max_iter, limit(info["design_share"])))
    weight = pb.weight
    total = float(weight.sum())
    hist = []
    last = {"x": None}

    def density(solid):
        x = np.zeros(pb.n)
        x[order] = solid
        return x

    def on_state(i, solid):
        x = density(solid)
        try:
            c, _ = judge(x)
        except ProblemError:                              # (a state in pieces that cannot be solved: no point in the chart, the run goes on)
            return
        change = float(np.mean(x != last["x"])) if last["x"] is not None else 1.0
        last["x"] = x
        rec = {"iteration": i + 1, "compliance": c, "mass_fraction": float((weight * x).sum()) / total, "change": change, "beta": 1.0, "grey": 0.0,
               "seconds": time.time() - t0}
        hist.append(rec)
        log(f"iteration {rec['iteration']}: compliance {c:.4g}, mass {100 * rec['mass_fraction']:.1f} %")
        if on_iter is not None:
            on_iter(rec, x)

    res = runner.execute(workdir, text, conf, len(order), on_state=on_state, should_stop=should_stop)
    x = density(res["solid"])
    c, u = judge(x)
    mass = float((weight * x).sum()) / total
    n_it = res["iterations"] + 1
    converged = not res["stopped"] and mass <= s.volume_fraction * 1.05
    if res["stopped"] and mass > s.volume_fraction * 1.05:
        notes.append(f"Stopped early: the shape still has {100 * mass:.0f} % of the mass (target {100 * s.volume_fraction:.0f} %).")
    elif not converged and not res["stopped"]:
        notes.append(f"Iteration limit ({s.max_iter}) reached at {100 * mass:.0f} % of the mass. Run more iterations.")
    return {
        "density": x, "design": x[pb.design], "compliance": c, "compliance_solid": c_full, "stiffness_kept": float(c_full / c) if c > 0 else None,
        "mass_fraction": mass, "mass_fraction_threshold": mass, "grey_fraction": 0.0, "iterations": n_it, "converged": converged, "stopped": res["stopped"],
        "history": hist, "seconds": time.time() - t0, "radius_m": r, "settings": asdict(s), "notes": notes, "force_balance_error": base["balance"],
        "n_elements": pb.n, "n_design": int(pb.design.sum()), "n_unknowns": pb.ndof, "kept_solid_fraction": float(weight[~pb.design].sum()) / total,
        "u": u, "element_energy": element_energy(pb.asm.edof, pb.Ke, u), "removed_floating_share": 0.0,
    }
