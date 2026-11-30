"""Bundled examples that come with their whole setup, so that the user only has to mesh and solve.

An example is a STEP file in ``examples/`` (listed in ``studies.STUDIES[...]["examples"]``). When it is imported, the project looks it up in ``PRESETS``
(this module: the mechanism; the data of the literature benchmarks is in ``benchmark_examples.py``) and, once the geometry is read, sets up what the preset
says: the air volume and the symmetry planes (before the geometry is built, because they change it), then the materials, the boundary conditions, the
study settings and the mesh settings (after it).

A preset is a plain dictionary (every key is optional except ``study``):

    study      the study type the preset is for (a preset is only applied to a study of that type)
    title      the short name on the example's button
    domain     options of the air volume, as ``Project.set_domain`` takes them, e.g. {"enclosure_mode": "body", "enclosure_body": 1}
    symmetry   mirror planes cut at the import: [{"axis": "x", "pos_mm": 150, "keep": "+", "name": "..."}]
    bodies     [{"material": key, "heat_W": 0, "match": "all" | "Body 2" | ["Body 1", "Body 3"]}]  (only solid bodies)
    bcs        [{"name": ..., "type": <boundary condition type>, "faces": FACE RULE or [FACE RULE, ...], "params": {...}}]
    settings   {key: value} of the study settings
    mesh       keyword arguments of ``Project.set_mesh`` (preset, size_max_mm, smart, layers, edge_refinement, budget, ...)
    part_sizing [{"name": ..., "faces": FACE RULE, "size_mm": ...}]  cell sizes on chosen faces
    benchmark  what to say about the literature value (see benchmark_examples.py)

A FACE RULE picks faces by where they are and how they point, never by their number (the numbers change when the file is read again):

    {"normal": "+x", "at": {"x": "min"}}          flat faces pointing along +x, lying at the lowest x of the model
    kind          "boundary" | "farfield" | "enclosure" | "solid_outer" | "body" | "interface" (one or a list)
    type          "Plane" | "Cylinder" ... (part of the surface type)
    normal        "+x" .. "-z" (or a list of them): the face points that way (within 10 degrees)
    at            {"x": "min" | "max" | <mm>} : the face's centre lies at the lowest / highest coordinate of the model's solids (or at this value)
    area_mm2      [lowest, highest]
    part          the part name (bodies of the model)
"""
from __future__ import annotations

import math

import numpy as np

PRESETS: dict = {}

_AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def preset(name: str | None) -> dict | None:
    """The preset of a bundled example file (None for a file without one)."""
    _load()
    return PRESETS.get(name) if name else None


def _load():
    if not PRESETS:
        from . import benchmark_examples  # noqa: F401  (fills PRESETS)


def titles(study: str) -> dict:
    """{example file: short name} of the examples of a study that have a preset."""
    _load()
    return {k: v["title"] for k, v in PRESETS.items() if v["study"] == study}


# ---------------------------------------------------------------------------------------------------------------- faces by rule
def select_faces(project, rule: dict | list, what: str = "faces") -> list:
    """The ids of the faces a rule describes (or the union of a list of rules). Raises when a rule finds none."""
    if isinstance(rule, list):
        out = []
        for r in rule:
            out += select_faces(project, r, what)
        return sorted(set(out))
    faces = project.faces()
    info = project.data["geometry"].get("info") or {}
    bb = info.get("parts_bbox") or info.get("bbox") or [0.0] * 6
    ref = float(info.get("ref_length") or 1.0)
    tol = max(1e-4 * ref, 1e-7)
    kinds = rule.get("kind")
    kinds = [kinds] if isinstance(kinds, str) else kinds
    keep = []
    for f in faces:
        if kinds and f.get("kind") not in kinds:
            continue
        if rule.get("type") and rule["type"].lower() not in str(f.get("surface_type", "")).lower():
            continue
        if rule.get("part") and f.get("part") != rule["part"]:
            continue
        if rule.get("normal"):
            fn = np.asarray(f.get("normal") or [0, 0, 0], float)
            if np.linalg.norm(fn) < 1e-9:
                continue
            dirs = [rule["normal"]] if isinstance(rule["normal"], str) else rule["normal"]
            if not any(float(fn @ np.asarray(_AXES[d], float)) / np.linalg.norm(fn) >= math.cos(math.radians(10.0)) for d in dirs):
                continue
        if rule.get("area_mm2"):
            lo, hi = rule["area_mm2"]
            if not lo <= f["area"] * 1e6 <= hi:
                continue
        ok = True
        for ax, where in (rule.get("at") or {}).items():
            i = "xyz".index(ax)
            target = bb[i] if where == "min" else bb[i + 3] if where == "max" else float(where) * 1e-3
            if abs(f["centroid"][i] - target) > tol:
                ok = False
        if ok:
            keep.append(f["id"])
    if not keep:
        raise ValueError(f"The example's setup looks for {what} ({rule}) and the model has none: the STEP file is not the one the example was made for.")
    return sorted(keep)


# ---------------------------------------------------------------------------------------------------------------- the two stages
def pre_import(project, name: str) -> dict | None:
    """Before the geometry is read: the air volume options go into the project, the mirror planes are made. Returns {"symmetry": planes} or None."""
    p = preset(name)
    if not p or p["study"] != project.study:
        return None
    if p.get("domain"):
        project.data["domain"] = {**project.data.get("domain", {}), **p["domain"]}
    if p.get("symmetry"):
        from . import symmetry as sym

        planes = [sym.axis_plane(s["axis"], s["pos_mm"] * 1e-3, s.get("keep", "+") != "-", s.get("name")) for s in p["symmetry"]]
        return {"symmetry": sym.validate(planes)}
    return None


def apply_after_import(project, name: str):
    """After the geometry is read (called inside the import job, with the project's lock held): materials, conditions, settings, mesh settings and the
    benchmark note. Nothing here starts a job."""
    p = preset(name)
    if not p or p["study"] != project.study:
        return
    d = project.data
    bodies = [b for b in project.bodies() if b["role"] == "solid"]
    for spec in p.get("bodies") or []:
        match = spec.get("match", "all")
        for b in bodies:
            nm = (d["bodies"].get(str(b["id"])) or {}).get("name") or b["name"]
            if match == "all" or nm == match or (isinstance(match, list) and nm in match):
                project.set_body(b["id"], material=spec.get("material"), heat_W=spec.get("heat_W"), optimise=spec.get("optimise"))
    d["bcs"] = [b for b in d["bcs"] if b.get("plane_id")]            # (the mirror planes' own conditions stay)
    for spec in p.get("bcs") or []:
        ids = select_faces(project, spec["faces"], f"the faces of '{spec['name']}'")
        project.add_bc(spec["name"], spec["type"], ids, dict(spec.get("params") or {}))
    if p.get("settings"):
        project.set_settings(**p["settings"])
    mesh = dict(p.get("mesh") or {})
    if p.get("part_sizing"):
        mesh["refinements"] = [{"faces": select_faces(project, r["faces"], f"the faces of '{r['name']}'"), "size_mm": r["size_mm"], "name": r["name"]}
                               for r in p["part_sizing"]]
    if mesh:
        project.set_mesh(**mesh)
    if p.get("benchmark"):
        d["benchmark"] = dict(p["benchmark"], example=name, title=p["title"])
    d.pop("edited_during_run", None)
