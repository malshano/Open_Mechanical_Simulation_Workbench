"""Drawing a face patch in the 3D view: the preview of the shape, the tool that draws it with the mouse, and the drag handles that move, resize and turn it.

| Shape     | How it is drawn                                                  | The handles afterwards (the shared ones of handles.py)                         |
|-----------|------------------------------------------------------------------|--------------------------------------------------------------------------------|
| Rectangle | press on a flat face, drag to the opposite corner, let go         | a ball (move), a square-ended arrow on each side (resize), a ring (turn)       |
| Circle    | press at the centre, drag out to the rim, let go                  | a ball (move), a square-ended arrow on the rim (radius)                        |
| Polygon   | click the corners; click the first corner again (or Enter) to close | a ball on each corner, a ball in the middle (move), a ring (turn)           |

The shape is drawn in the PLANE of the face: every mouse position is a line of sight that is cut with that plane, so it works from any viewing direction.
Nothing is stored until Apply (the card of the Setup step and the bar under the 3D view): the shape is a draft, like a moved refinement region or zone.

The tool and the handles work from pixel positions and the camera alone (as handles.py does), so a test or the control API can drive them without a window; the
view calls `press`, `drag_to`, `release` with device pixels, origin top-left."""
from __future__ import annotations

import copy
import math

import numpy as np
from PySide6.QtCore import Qt
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkFiltersCore import vtkTriangleFilter, vtkTubeFilter
from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper

from . import patchgeom as G
from .forms import fmt_num

DRAFT_COLOUR = "#ffb703"        # the shape being drawn (the amber of a new symmetry plane)
PATCH_COLOUR = "#b794f4"        # a patch that exists and has no condition yet
CLOSE_PX = 14.0                 # a click this close (window pixels) to the first corner of a polygon closes it
MIN_DRAG_PX = 5.0               # a drag shorter than this is a click, not a shape


def _rgb(h: str):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _polydata(pts, polygon: bool) -> vtkPolyData:
    pts = np.ascontiguousarray(np.asarray(pts, float).reshape(-1, 3))
    pd = vtkPolyData()
    p = vtkPoints()
    p.SetData(numpy_to_vtk(pts, deep=True))
    pd.SetPoints(p)
    n = len(pts)
    ca = vtkCellArray()
    if polygon:
        ca.ImportLegacyFormat(numpy_to_vtkIdTypeArray(np.array([n] + list(range(n)), np.int64), deep=True))
        pd.SetPolys(ca)
    else:
        ca.ImportLegacyFormat(numpy_to_vtkIdTypeArray(np.array([n] + list(range(n)), np.int64), deep=True))
        pd.SetLines(ca)
    return pd


class PatchView:
    """The shapes drawn on the faces: a translucent fill and an outline in the shape's colour, lifted a hair off the face towards the camera so that the face
    does not cover them. Added to the view's main layer; PickableOff, so a click goes through to the face."""

    def __init__(self, view):
        self.v = view
        self.actors: list = []

    def clear(self):
        self.v._clear(self.actors)
        self.actors = []

    def _lift(self, n) -> np.ndarray:
        """A small step off the face, on the side the camera is."""
        n = G.unit(n)
        try:
            cam = self.v.ren.GetActiveCamera()
            to_cam = np.array(cam.GetPosition()) - np.array(cam.GetFocalPoint())
            sign = 1.0 if float(to_cam @ n) >= 0 else -1.0
        except Exception:  # noqa: BLE001
            sign = 1.0
        box = self.v._pick_box
        size = float(np.linalg.norm(box[1] - box[0])) if box is not None else 1.0
        return n * sign * 0.0006 * size

    def show(self, items: list):
        """items: [(draft, colour, strong)] and polylines [("line", points, colour)]: what to draw now (an empty list takes everything away)."""
        self.clear()
        for it in items:
            if it[0] == "line":
                self._outline(np.asarray(it[1], float), it[2], False, 0.9)
                continue
            d, colour, strong = it
            pts = G.outline(d)
            if len(pts) < 2:
                continue
            lift = self._lift(d["n"])
            pts = pts + lift
            if d["shape"] != "polygon" or d.get("closed", True) and len(pts) >= 3:
                self._fill(pts, colour, 0.42 if strong else 0.28)
                self._outline(pts, colour, True, 1.0 if strong else 0.8)
            else:
                self._outline(pts, colour, False, 1.0)
        self.v.render()

    def _add(self, pd, colour, opacity):
        m = vtkPolyDataMapper()
        m.SetInputData(pd)
        m.SetResolveCoincidentTopologyToPolygonOffset()
        m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-3, -3)
        a = vtkActor()
        a.SetMapper(m)
        pr = a.GetProperty()
        pr.SetColor(*_rgb(colour))
        pr.SetOpacity(opacity)
        pr.SetAmbient(1.0)
        pr.SetDiffuse(0.0)
        a.PickableOff()
        self.v.ren.AddActor(a)
        self.actors.append(a)

    def _fill(self, pts, colour, opacity):
        if len(pts) < 3:
            return
        tri = vtkTriangleFilter()
        tri.SetInputData(_polydata(pts, True))
        tri.Update()
        self._add(tri.GetOutput(), colour, opacity)

    def _outline(self, pts, colour, closed: bool, opacity: float):
        box = self.v._pick_box
        size = float(np.linalg.norm(box[1] - box[0])) if box is not None else 1.0
        line = np.vstack([pts, pts[:1]]) if closed else pts
        t = vtkTubeFilter()
        t.SetInputData(_polydata(line, False))
        t.SetRadius(0.0016 * size)
        t.SetNumberOfSides(8)
        t.Update()
        self._add(t.GetOutput(), colour, opacity)


class PatchTool:
    """The drawing tool: while `on`, a press on a flat face of the model starts a shape instead of turning the camera. `owner` (the Setup step's patches) says which
    faces can take a patch (owner.face_for(face id, point) -> a plane dict, or a sentence saying why not), receives the finished shape (owner.drawn(draft)) and
    the notes for the user (owner.notice(text))."""

    def __init__(self, view, owner):
        self.v = view
        self.owner = owner
        self.on = False
        self.shape = "rectangle"
        self.plane: dict | None = None               # the plane of the shape being drawn: {n, p0, at, body, face}
        self.start: np.ndarray | None = None
        self.points: list = []                       # the corners of a polygon so far
        self.cursor: np.ndarray | None = None
        self.dragging = False
        self.preview = PatchView(view)
        self._saved_cursor = None

    # ------------------------------------------------------------------ on and off
    def begin(self, shape: str):
        if shape not in ("rectangle", "circle", "polygon"):
            raise ValueError("A patch is a rectangle, a circle or a polygon")
        self.reset()
        self.shape = shape
        self.on = True
        self.v.pick_cursor = Qt.CrossCursor
        self.v.iren.setCursor(Qt.CrossCursor)

    def stop(self):
        self.reset()
        was = self.on
        self.on = False
        if was and getattr(self.v, "pick_cursor", None) == Qt.CrossCursor:
            self.v.pick_cursor = None
            self.v.iren.unsetCursor()

    def reset(self):
        """Forget the shape being drawn (the tool stays on)."""
        self.plane, self.start, self.points, self.cursor, self.dragging = None, None, [], None, False
        self.preview.clear()

    # ------------------------------------------------------------------ the line of sight
    def _segment(self, x: float, y: float):
        o, d = self.v.gizmo.ray(x, y)
        box = self.v._pick_box
        if box is None:
            return None
        reach = float(np.linalg.norm(o - (box[0] + box[1]) / 2) + 2.0 * np.linalg.norm(box[1] - box[0]))
        return o, o + d * reach

    def _face_hit(self, x: float, y: float):
        seg = self._segment(x, y)
        if seg is None:
            return None
        h = self.v.index.pick(*seg, air_pickable=False)
        return h

    def _on_plane(self, x: float, y: float):
        if self.plane is None:
            return None
        o, d = self.v.gizmo.ray(x, y)
        return G.ray_plane(o, d, np.asarray(self.plane["n"], float), np.asarray(self.plane["p0"], float))

    # ------------------------------------------------------------------ the mouse
    def press(self, x: float, y: float) -> bool:
        """True when the press is the tool's (a shape starts or grows) and the camera must not move."""
        if not self.on:
            return False
        if self.shape == "polygon" and self.plane is not None:
            return self._polygon_click(x, y)
        h = self._face_hit(x, y)
        if h is None:
            return False                                     # (nothing under the pointer: the camera turns, as usual)
        plane = self.owner.face_for(h["face"], h["point"])
        if isinstance(plane, str):
            self.owner.notice(plane)
            return True
        self.plane = plane
        p = np.asarray(h["point"], float)
        self.start = G.on_plane(p, np.asarray(plane["n"], float), np.asarray(plane["p0"], float))
        self.cursor = self.start
        self.dragging = True
        if self.shape == "polygon":
            self.points = [self.start]
            self.dragging = False
            self._show_polygon()
        return True

    def _polygon_click(self, x: float, y: float) -> bool:
        p = self._on_plane(x, y)
        if p is None:
            return True
        first = np.asarray(self.points[0], float)
        a, b = self.v.gizmo.project(first), self.v.gizmo.project(p)
        if len(self.points) >= 3 and math.hypot(a[0] - b[0], a[1] - b[1]) <= CLOSE_PX * self.v.gizmo.dpr():
            self.close_polygon()
            return True
        self.points.append(p)
        self.cursor = p
        self._show_polygon()
        return True

    def drag_to(self, x: float, y: float, shift: bool = False):
        if self.plane is None or not self.dragging:
            return None
        p = self._on_plane(x, y)
        if p is None:
            return None
        self.cursor = p
        d = self._draft_now()
        if d is not None:
            self.preview.show([(d, DRAFT_COLOUR, True)])
            self.owner.shape_dragged(d)
        return d

    def release(self, x: float, y: float, shift: bool = False):
        """The button came up: a rectangle or circle is finished (a drag that hardly moved is not a shape: nothing is made)."""
        if self.plane is None or not self.dragging:
            return None
        self.drag_to(x, y, shift)
        d = self._draft_now()
        plane, start = self.plane, self.start
        a, b = self.v.gizmo.project(start), self.v.gizmo.project(self.cursor)
        moved = math.hypot(a[0] - b[0], a[1] - b[1]) / max(self.v.gizmo.dpr(), 1e-9)
        self.reset()
        if d is None or moved < MIN_DRAG_PX or G.valid(d):
            self.owner.notice("Drag from one corner to the opposite one (rectangle), or from the centre out to the rim (circle): that was too short for a shape."
                              if moved < MIN_DRAG_PX else (G.valid(d) or ""))
            return None
        self.owner.drawn(d)
        return d

    def hover(self, x: float, y: float) -> bool:
        """The pointer moved with no button down: a polygon under construction follows it (a line from the last corner)."""
        if not self.on or self.shape != "polygon" or self.plane is None or not self.points:
            return False
        p = self._on_plane(x, y)
        if p is not None:
            self.cursor = p
            self._show_polygon()
        return True

    def key(self, sym: str) -> bool:
        """Return closes a polygon, BackSpace takes the last corner back, Escape drops the shape being drawn (and then the tool)."""
        if not self.on:
            return False
        if sym in ("Return", "KP_Enter") and self.shape == "polygon" and len(self.points) >= 3:
            self.close_polygon()
            return True
        if sym == "BackSpace" and self.points:
            self.points.pop()
            if not self.points:
                self.reset()
            else:
                self._show_polygon()
            return True
        if sym == "Escape":
            if self.plane is not None:
                self.reset()
            else:
                self.owner.stop_drawing()
            return True
        return False

    def cancel_drag(self) -> bool:
        if self.plane is not None and self.dragging:
            self.reset()
            return True
        return False

    # ------------------------------------------------------------------ the shapes
    def _draft_now(self):
        """The draft of the rectangle or circle being dragged now."""
        if self.plane is None or self.start is None or self.cursor is None:
            return None
        n = np.asarray(self.plane["n"], float)
        u, v = G.frame(n)
        base = {"n": n.tolist(), "p0": list(self.plane["p0"]), "at": list(self.plane["at"]), "body": self.plane.get("body"), "face": self.plane.get("face"), "on": self.plane.get("on")}
        a, b = np.asarray(self.start, float), np.asarray(self.cursor, float)
        if self.shape == "rectangle":
            dd = b - a
            return {**base, "shape": "rectangle", "center": ((a + b) / 2).tolist(), "w": abs(float(dd @ u)), "h": abs(float(dd @ v)), "u": u.tolist()}
        return {**base, "shape": "circle", "center": a.tolist(), "radius": float(np.linalg.norm(b - a)), "u": u.tolist()}

    def _show_polygon(self):
        pts = list(self.points) + ([self.cursor] if self.cursor is not None else [])
        self.preview.show([("line", np.asarray(pts, float) + self.preview._lift(self.plane["n"]), DRAFT_COLOUR)])
        self.owner.notice(f"{len(self.points)} corner{'s' if len(self.points) != 1 else ''}: click the next one"
                          + (", or click the first corner again (or press Enter) to close the shape" if len(self.points) >= 3 else ""), quiet=True)

    def close_polygon(self):
        plane, pts = self.plane, [np.asarray(p, float) for p in self.points]
        self.reset()
        d = {"shape": "polygon", "n": list(plane["n"]), "p0": list(plane["p0"]), "at": list(plane["at"]), "body": plane.get("body"), "face": plane.get("face"), "on": plane.get("on"),
             "points": [p.tolist() for p in pts], "closed": True}
        why = G.valid(d)
        if why:
            self.owner.notice(why)
            return None
        self.owner.drawn(d)
        return d

    # ------------------------------------------------------------------ driving it without a mouse (tests, the control API)
    def simulate(self, shape: str, a_px, b_px=None, corners=None, steps: int = 5):
        """Draw a shape the way the mouse does: press at a_px, drag to b_px, release (a polygon: click each of `corners`, then the first one again). Pixels are the
        3D view's device pixels, origin top-left. Returns the finished draft, or None."""
        if not self.on or self.shape != shape:
            self.begin(shape)
        if shape == "polygon":
            pts = [a_px] + list(corners or [])
            for q in pts:
                if not self.press(*q):
                    return None
            self.press(*pts[0])
            return self.owner.draft
        if not self.press(*a_px):
            return None
        a, b = np.asarray(a_px, float), np.asarray(b_px, float)
        for i in range(1, steps + 1):
            self.drag_to(*(a + (b - a) * i / steps))
        return self.release(*b)


class PatchHandles:
    """The drag handles of the draft (kinds of handles.py): what the owner keeps is its draft; a drag changes a copy (the base) and tells the owner
    (owner.set_draft(draft, text, final)); the handles are laid out again from the new draft."""

    def __init__(self, owner):
        self.owner = owner
        self.base: dict | None = None
        self.showing = False

    def _begin(self):
        self.base = copy.deepcopy(self.owner.draft)

    def specs(self, d: dict) -> list:
        L = self.owner.size()
        c = G.centre_of(d)
        n = G.unit(d["n"])
        size = G.size_of(d)
        colour = DRAFT_COLOUR
        snap = self.owner.snap_m(size)
        arrow = float(np.clip(0.4 * size, 0.04 * L, 0.12 * L))
        out = [{"key": "patch.move", "kind": "point", "point": c.tolist(), "size": max(0.5 * size, 0.3 * L), "fit": True, "color": "#f5f5f5", "snap_m": snap,
                "resolver": self.owner.plane_resolver(d),
                "callback": lambda key, v, final: self.on_move(v, final), "on_cancel": lambda key: self.on_cancel()}]
        if d["shape"] == "rectangle":
            u = G.unit(d["u"])
            v = np.cross(n, u)
            for name, dirn, half, ax in (("+u", u, d["w"] / 2, 0), ("-u", -u, d["w"] / 2, 0), ("+v", v, d["h"] / 2, 1), ("-v", -v, d["h"] / 2, 1)):
                limit = -((d["w"] if ax == 0 else d["h"]) - G.MIN_SIZE)
                out.append({"key": f"patch.side.{name}", "kind": "face", "axis": ax, "point": (c + dirn * half).tolist(), "dir": dirn.tolist(), "length": arrow,
                            "fit": True, "value": 0.0, "limits": [limit, None], "snap_m": snap, "color": colour,
                            "callback": (lambda key, val, final, name=name: self.on_side(name, val, final))})
            reach = 0.5 * math.hypot(d["w"], d["h"]) + 1.3 * arrow
            out.append({"key": "patch.turn", "kind": "ring", "normal": n.tolist(), "point": c.tolist(), "radius": reach, "fit": True, "value": 0.0, "snap_deg": 5.0,
                        "color": colour, "callback": lambda key, val, final: self.on_turn(val, final)})
        elif d["shape"] == "circle":
            u = G.unit(d["u"])
            out.append({"key": "patch.radius", "kind": "face", "axis": 0, "point": (c + u * d["radius"]).tolist(), "dir": u.tolist(), "length": arrow, "fit": True,
                        "value": 0.0, "limits": [-(d["radius"] - G.MIN_SIZE / 2), None], "snap_m": snap, "color": colour,
                        "callback": lambda key, val, final: self.on_radius(val, final)})
        else:
            for i, p in enumerate(d["points"]):
                out.append({"key": f"patch.corner.{i}", "kind": "point", "point": list(map(float, p)), "size": max(0.25 * size, 0.2 * L), "fit": True, "color": colour,
                            "snap_m": snap, "resolver": self.owner.plane_resolver(d),
                            "callback": (lambda key, v, final, i=i: self.on_corner(i, v, final)), "on_cancel": lambda key: self.on_cancel()})
            reach = float(max(np.linalg.norm(np.asarray(p, float) - c) for p in d["points"])) + 1.3 * arrow
            out.append({"key": "patch.turn", "kind": "ring", "normal": n.tolist(), "point": c.tolist(), "radius": reach, "fit": True, "value": 0.0, "snap_deg": 5.0,
                        "color": colour, "callback": lambda key, val, final: self.on_turn(val, final)})
        return out

    # ------------------------------------------------------------------ what a handle does
    def on_move(self, point, final: bool):
        if self.base is None:
            self._begin()
        b = self.base
        delta = np.asarray(point, float) - G.centre_of(b)
        d = copy.deepcopy(b)
        if d["shape"] == "polygon":
            d["points"] = [(np.asarray(p, float) + delta).tolist() for p in b["points"]]
        else:
            d["center"] = (np.asarray(b["center"], float) + delta).tolist()
        mm = delta * 1000
        self.owner.set_draft(d, f"Moving the patch: ({mm[0]:+.1f}, {mm[1]:+.1f}, {mm[2]:+.1f}) mm", final)
        if final:
            self.base = None

    def on_side(self, name: str, delta: float, final: bool):
        if self.base is None:
            self._begin()
        b = self.base
        d = copy.deepcopy(b)
        u = G.unit(b["u"])
        dirn = {"+u": u, "-u": -u, "+v": np.cross(G.unit(b["n"]), u), "-v": -np.cross(G.unit(b["n"]), u)}[name]
        key = "w" if name[1] == "u" else "h"
        d[key] = max(b[key] + float(delta), G.MIN_SIZE)
        d["center"] = (np.asarray(b["center"], float) + dirn * (d[key] - b[key]) / 2).tolist()
        self.owner.set_draft(d, f"{'Width' if key == 'w' else 'Height'}: {fmt_num(round(d[key] * 1000, 2))} mm ({float(delta) * 1000:+.1f} mm)", final)
        if final:
            self.base = None

    def on_radius(self, delta: float, final: bool):
        if self.base is None:
            self._begin()
        d = copy.deepcopy(self.base)
        d["radius"] = max(self.base["radius"] + float(delta), G.MIN_SIZE / 2)
        self.owner.set_draft(d, f"Radius: {fmt_num(round(d['radius'] * 1000, 2))} mm ({float(delta) * 1000:+.1f} mm)", final)
        if final:
            self.base = None

    def on_turn(self, angle: float, final: bool):
        if self.base is None:
            self._begin()
        b = self.base
        d = copy.deepcopy(b)
        n = G.unit(b["n"])
        c = G.centre_of(b)
        if b["shape"] == "polygon":
            d["points"] = G.rotate_about(b["points"], c, n, float(angle)).tolist()
        else:
            d["u"] = _turn_dir(b["u"], n, float(angle))
        self.owner.set_draft(d, f"Turned by {math.degrees(float(angle)):+.1f}°", final)
        if final:
            self.base = None

    def on_corner(self, i: int, point, final: bool):
        if self.base is None:
            self._begin()
        d = copy.deepcopy(self.base)
        d["points"][i] = np.asarray(point, float).tolist()
        self.owner.set_draft(d, f"Corner {i + 1} moved", final)
        if final:
            self.base = None

    def on_cancel(self):
        """Escape during the drag of a ball: the shape is as it was when the mouse went down."""
        if self.base is not None:
            self.owner.set_draft(self.base, "", True)
        self.base = None


def _turn_dir(u, n, angle: float) -> list:
    """The direction u turned about the unit normal n (right-handed)."""
    u = np.asarray(u, float)
    n = G.unit(n)
    c, s = math.cos(angle), math.sin(angle)
    return (u * c + np.cross(n, u) * s + n * float(u @ n) * (1 - c)).tolist()
