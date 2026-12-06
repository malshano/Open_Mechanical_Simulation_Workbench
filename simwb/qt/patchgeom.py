"""The geometry of a face patch that is being drawn, with no window and no VTK: the plane of the face, the point where a line of sight meets it, the
corners of the shapes, and the conversions between the draft the window holds (metres, model coordinates) and the numbers the engine takes
(simwb.cad_edit "face_patch": millimetres).

A draft is one of
    {"shape": "rectangle", "center": [x, y, z], "w": m, "h": m, "u": [ux, uy, uz]}        w along u, h along v = n x u
    {"shape": "circle",    "center": [x, y, z], "radius": m, "u": [...]}
    {"shape": "polygon",   "points": [[x, y, z], ...], "closed": bool}
each with the plane it lies in: "n" (the unit normal), "p0" (a point of the plane), and "at" (the point of the face that was meant: it chooses the face),
and optionally "body" (the part's name), "name", "edit" (the name of the patch it changes), "face" (the face id it was drawn on)."""
from __future__ import annotations

import math

import numpy as np

from .. import cad_edit

M = 1000.0
MIN_SIZE = 1e-4                  # the smallest side or radius a patch can have (0.1 mm)
CORNER_NAMES = ("+u", "-u", "+v", "-v")


def unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) or 1.0)


def frame(n, u_hint=None):
    """(u, v) across the unit normal n: the engine's own choice, so that a patch drawn here is the one the engine makes."""
    u, v = cad_edit.patch_frame(n, u_hint)
    return np.asarray(u, float), np.asarray(v, float)


def ray_plane(origin, direction, n, p0):
    """The point where the line origin + t * direction meets the plane (normal n, through p0), or None when it runs along the plane."""
    d = np.asarray(direction, float)
    den = float(d @ n)
    if abs(den) < 1e-9 * (np.linalg.norm(d) or 1.0):
        return None
    t = float((np.asarray(p0, float) - np.asarray(origin, float)) @ n) / den
    return np.asarray(origin, float) + d * t


def on_plane(p, n, p0) -> np.ndarray:
    p = np.asarray(p, float)
    return p - n * float((p - np.asarray(p0, float)) @ n)


def rect_corners(d: dict) -> np.ndarray:
    n = unit(d["n"])
    u = unit(d["u"])
    v = np.cross(n, u)
    c = np.asarray(d["center"], float)
    a, b = d["w"] / 2, d["h"] / 2
    return np.array([c + u * a + v * b, c - u * a + v * b, c - u * a - v * b, c + u * a - v * b])


def circle_points(d: dict, k: int = 72) -> np.ndarray:
    n = unit(d["n"])
    u = unit(d["u"])
    v = np.cross(n, u)
    t = np.linspace(0.0, 2 * math.pi, k, endpoint=False)
    return np.asarray(d["center"], float) + d["radius"] * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v)


def outline(d: dict) -> np.ndarray:
    """The points of the shape's outline, in order."""
    if d["shape"] == "rectangle":
        return rect_corners(d)
    if d["shape"] == "circle":
        return circle_points(d)
    return np.asarray(d["points"], float).reshape(-1, 3)


def centre_of(d: dict) -> np.ndarray:
    if d["shape"] == "polygon":
        return np.mean(np.asarray(d["points"], float), axis=0)
    return np.asarray(d["center"], float)


def size_of(d: dict) -> float:
    """A length for the handles: the shape's largest extent."""
    if d["shape"] == "rectangle":
        return max(d["w"], d["h"])
    if d["shape"] == "circle":
        return 2 * d["radius"]
    p = np.asarray(d["points"], float)
    return float(np.ptp(p, axis=0).max()) if len(p) else 0.0


def angle_deg(d: dict) -> float:
    """How far u is turned from the engine's default direction, about the normal (degrees, right-handed)."""
    n = unit(d["n"])
    u0, v0 = frame(n)
    u = unit(d["u"])
    return math.degrees(math.atan2(float(u @ v0), float(u @ u0)))


def u_from_angle(n, deg: float) -> np.ndarray:
    n = unit(n)
    u0, v0 = frame(n)
    a = math.radians(deg)
    return u0 * math.cos(a) + v0 * math.sin(a)


def rotate_about(points, centre, n, angle_rad: float) -> np.ndarray:
    """The points (one or many) turned about the axis through `centre` along n (right-handed)."""
    n = unit(n)
    pts = np.asarray(points, float)
    p = np.atleast_2d(pts) - np.asarray(centre, float)
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    q = p * c + np.cross(n, p) * s + n * (p @ n)[:, None] * (1 - c) + np.asarray(centre, float)
    return q[0] if pts.ndim == 1 else q


def valid(d: dict) -> str | None:
    """Why the draft cannot be made (plain words), or None."""
    if d["shape"] == "rectangle" and (d["w"] < MIN_SIZE or d["h"] < MIN_SIZE):
        return "The rectangle is too small: each side must be at least 0.1 mm."
    if d["shape"] == "circle" and d["radius"] < MIN_SIZE / 2:
        return "The circle is too small: its radius must be at least 0.05 mm."
    if d["shape"] == "polygon":
        if len(d["points"]) < 3:
            return "A polygon needs at least 3 corners."
        flat = [(float((np.asarray(q) - np.asarray(d["p0"])) @ frame(d["n"])[0]), float((np.asarray(q) - np.asarray(d["p0"])) @ frame(d["n"])[1]))
                for q in d["points"]]
        if not cad_edit._simple_polygon(flat):
            return "The polygon crosses itself: move a corner so that its sides do not cross."
    return None


def to_args(d: dict) -> dict:
    """What Project.add_patch / update_patch take (millimetres)."""
    mm = lambda p: [round(float(c) * M, 6) for c in p]  # noqa: E731
    out = {"shape": d["shape"], "at": mm(d["at"]), "normal": [round(float(c), 9) for c in unit(d["n"])]}
    if d.get("body"):
        out["body"] = d["body"]
    if d.get("name"):
        out["name"] = d["name"]
    if d["shape"] == "rectangle":
        out.update(center=mm(d["center"]), size=[round(d["w"] * M, 6), round(d["h"] * M, 6)], u=[round(float(c), 9) for c in unit(d["u"])])
    elif d["shape"] == "circle":
        out.update(center=mm(d["center"]), radius_mm=round(d["radius"] * M, 6))
    else:
        out.update(points=[mm(p) for p in d["points"]])
    return out


def from_edit(e: dict, face: int | None = None) -> dict:
    """The draft of a patch that exists (its CAD edit), to change it."""
    m = lambda p: [float(c) / M for c in p]  # noqa: E731
    n = unit(e["normal"])
    at = np.asarray(m(e["at"]), float)
    d = {"shape": e["shape"], "n": n.tolist(), "p0": at.tolist(), "at": at.tolist(), "body": e.get("body"), "name": e.get("name"), "edit": e.get("name"),
         "face": face}
    if e["shape"] == "rectangle":
        u, _ = frame(n, e.get("u"))
        d.update(center=on_plane(m(e["center"]), n, at).tolist(), w=float(e["size"][0]) / M, h=float(e["size"][1]) / M, u=u.tolist())
    elif e["shape"] == "circle":
        u, _ = frame(n, e.get("u"))
        d.update(center=on_plane(m(e["center"]), n, at).tolist(), radius=float(e["radius_mm"]) / M, u=u.tolist())
    else:
        d.update(points=[on_plane(m(p), n, at).tolist() for p in e["points"]], closed=True)
    return d
