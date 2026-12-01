"""Face patches in the Setup step: draw a rectangle, circle or polygon on a flat face of the model; it becomes a face of its own (the rest of the face stays a
face), so a support or a load can go on just that part. The same tool, in the same place, for every study that has conditions on faces.

How it goes (the block "Face patches" under the Boundary conditions of the Setup step):
  1. press "Draw a patch on a face" (the shape is chosen next to it: rectangle, circle, polygon); the face under the pointer is lit;
  2. draw: a rectangle from corner to corner, a circle from its centre out to the rim, a polygon by clicking its corners (click the first one again to close);
  3. the shape is a draft in the face's plane with drag handles (a ball to move it, square-ended arrows to resize it, a ring to turn it) and its numbers in
     the card, which can be typed; nothing is stored until Apply (the card, and the bar under the 3D view); Cancel drops it;
  4. Apply rebuilds the geometry (a background job, like a symmetry plane). The patch is then selected, so the condition of your choice can be added at once.
The patches are listed in the card (and in the Outline under Geometry) with Show, Edit and Remove. A condition keeps its patch when the patch is edited, and
a condition that was on the whole face stays on what is left of it.

The engine is simwb.cad_edit "face_patch" (a CAD edit, replayed from the imported file at every build) and Project.add_patch / update_patch / remove_patch."""
from __future__ import annotations

import copy

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import project as P
from . import patchgeom as G
from . import theme
from .forms import ParamForm, fmt_num
from .gizmo import nice_step_mm
from .ids import wid
from .panels.common import ClickLabel, _h, _muted
from .patchtool import DRAFT_COLOUR, PATCH_COLOUR, PatchHandles, PatchTool

SHAPES = (("rectangle", "Rectangle"), ("circle", "Circle"), ("polygon", "Polygon"))
HELP = ("Draw a rectangle, a circle or a polygon on a flat face. It becomes a face of its own, so you can put a support or a load on just that part of the face. "
        "The rest of the face stays a face (a condition that was on the whole face stays on the rest).")
DRAW_HINT = {"rectangle": "Drag from one corner of the patch to the opposite corner, on a flat face of the model",
             "circle": "Press at the centre of the patch and drag out to its rim, on a flat face of the model",
             "polygon": "Click the corners of the patch on a flat face of the model; click the first corner again (or press Enter) to close the shape"}


def face_words(n, body) -> str:
    """Where a face is, in plain words: 'the top face of Body 1'."""
    n = np.asarray(n, float)
    a = int(np.argmax(np.abs(n)))
    word = ({(0, 1): "right", (0, -1): "left", (1, 1): "back", (1, -1): "front", (2, 1): "top", (2, -1): "bottom"}[(a, 1 if n[a] > 0 else -1)]
            if abs(n[a]) > 0.995 else "sloped")
    return f"the {word} face" + (f" of {body}" if body else "")


def upper(text: str) -> str:
    return text[:1].upper() + text[1:]


def _item(active: bool = False) -> QFrame:
    f = QFrame()
    f.setObjectName("item")
    f.setAttribute(Qt.WA_StyledBackground, True)
    if active:
        f.setProperty("active", True)
    return f


def _swatch(colour: str, tip: str) -> QLabel:
    sw = QLabel("")
    sw.setFixedSize(14, 14)
    sw.setStyleSheet(f"background: {colour}; border: 1px solid {theme.tokens()['line_strong']}; border-radius: 3px;")
    sw.setToolTip(tip)
    return sw


def _btn(text, id, tip, kind="ghostBorder") -> QPushButton:
    b = wid(QPushButton(text), id)
    b.setObjectName(kind)
    b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


class FacePatches:
    """The patches of the Setup panel: `shape` (what the next patch will be), `drawing` (the tool waits for a press on a face), `draft` (the shape drawn, with its
    plane: simwb.qt.patchgeom), `waiting` (the job that makes the draft: {"job", "name", "edit"})."""

    def __init__(self, panel):
        self.panel = panel
        self.shape = "rectangle"
        self.drawing = False
        self.draft: dict | None = None
        self.waiting: dict | None = None
        self._reveal = False
        self._card = None
        self.handles = PatchHandles(self)
        self.tool: PatchTool | None = None
        self.preview = None
        self.form: ParamForm | None = None
        self.problem: QLabel | None = None
        self.apply_btn = None
        self.showing = False
        self._name_edit = None

    # ------------------------------------------------------------------ the pieces around it
    @property
    def view(self):
        return self.panel.view

    def pr(self) -> P.Project:
        return self.panel.engine.project()

    def tool_(self) -> PatchTool | None:
        v = self.view
        if v is None:
            return None
        if getattr(v, "patch_tool", None) is None:
            v.patch_tool = PatchTool(v, self)
        self.tool = v.patch_tool
        self.preview = self.tool.preview
        return self.tool

    def active(self) -> bool:
        """A shape is being drawn or changed: the other handles of the Setup step stay away."""
        return bool(self.drawing or self.draft)

    def size(self) -> float:
        info = (self.panel.engine.state()["geometry"].get("info") or {})
        bb = info.get("parts_bbox") or info.get("bbox")
        return max((bb[k + 3] - bb[k]) for k in range(3)) if bb else 0.1

    @staticmethod
    def snap_m(size: float) -> float:
        return nice_step_mm(max(size, 1e-4)) / 1000.0

    def notice(self, text: str, quiet: bool = False):
        """A plain line for the user. quiet: only in the panel (guidance: what to do next, a running count of corners), not as a toast; the rest (an outcome, a
        refusal) is also a toast."""
        if not text:
            return
        if quiet:
            self.panel.status.setText(text)
            self.panel.status.setVisible(True)
        else:
            self.panel.say(text)

    def _clear_toasts(self):
        """The toasts of what was done before (the patch was dropped, ...) go: a shape is being drawn now."""
        t = getattr(self.panel.win, "toasts", None)
        if t is not None:
            try:
                t.close_all()
            except Exception:  # noqa: BLE001
                pass

    def reveal(self):
        """Scroll the panel to the patch block (the card of the shape being drawn, or the Draw button) so that its numbers and buttons are in view."""
        self._reveal = True

    # ------------------------------------------------------------------ the faces
    def face_for(self, fid: int, point):
        """The plane a patch on this face lies in, or a sentence that says why this face cannot take one."""
        pr = self.pr()
        f = pr.face_map().get(int(fid))
        if f is None:
            return "That face is gone: press the face again."
        if f.get("kind") in ("farfield", "enclosure"):
            return "That is a wall of the air volume. Draw the patch on a face of the model."
        if f.get("interface"):
            return "That face is a contact between two bodies: no condition can go on it, so no patch either. Draw it on an outer face."
        if not f.get("flat", "Plane" in str(f.get("surface_type", ""))):
            return ("That face is curved. A patch goes on a flat face in this version: put the condition on the whole curved face, or add a flat pad "
                    "to the model first (Geometry step).")
        n = G.unit(f["normal"])
        body = f.get("part")
        if not body:
            names = {b["id"]: b["name"] for b in self.panel.engine.state()["body_list"]}
            owners = [names[v] for v in f.get("volumes") or [] if v in names]
            body = owners[0] if len(owners) == 1 else None
        p = np.asarray(point, float)
        return {"n": n.tolist(), "p0": p.tolist(), "at": p.tolist(), "body": body, "face": int(fid), "on": face_words(n, body)}

    def plane_resolver(self, d: dict):
        """The function a handle uses to follow the pointer on the face's plane: (x, y) in device pixels -> a point, or None."""
        n, p0 = np.asarray(d["n"], float), np.asarray(d["p0"], float)

        def resolve(x, y):
            o, dr = self.view.gizmo.ray(x, y)
            return G.ray_plane(o, dr, n, p0)
        return resolve

    # ------------------------------------------------------------------ drawing
    def start(self, shape: str | None = None):
        """The tool is on: a press on a flat face starts the shape."""
        if self.waiting and self.waiting["job"].status == "running":
            raise ValueError("Wait: the geometry is being rebuilt")
        tool = self.tool_()
        if tool is None:
            raise ValueError("Open a study first")
        self.shape = shape or self.shape
        self.draft = None
        self.handles.base = None
        self.drawing = True
        self._clear_toasts()
        self.panel.active = None
        self.panel.axis_pick = None
        self.panel.sym.picking = False
        self.panel.sym.draft = None
        self.view.set_selection([])
        self.panel.last_selection = []
        tool.begin(self.shape)
        self.hide_handles()
        self.notice(DRAW_HINT[self.shape] + ". Esc stops.", quiet=True)
        self.reveal()
        self.panel.redo()

    def stop_drawing(self):
        tool = self.tool_()
        if tool is not None:
            tool.stop()
        self.drawing = False
        self.panel.redo()

    def draw_direct(self, shape: str, face: int, at_mm=None, center_mm=None, size_mm=None, radius_mm=None, points_mm=None, turn_deg=None):
        """The draft of a shape given in numbers (the control layer and the assistant): the same end as drawing with the mouse (drawn). Lengths in mm in model
        coordinates; the centre is the face's own centre unless given; a size or radius is a quarter of the face by default."""
        pr = self.pr()
        f = pr.face_map().get(int(face))
        if f is None:
            raise ValueError(f"Face {face} does not exist")
        mm = lambda v: np.asarray(v, float) / 1000.0  # noqa: E731
        plane = self.face_for(int(face), mm(at_mm) if at_mm is not None else f["centroid"])
        if isinstance(plane, str):
            raise ValueError(plane)
        n = np.asarray(plane["n"], float)
        p0 = np.asarray(plane["p0"], float)
        base = {"n": plane["n"], "p0": plane["p0"], "at": plane["at"], "body": plane["body"], "face": plane["face"], "on": plane.get("on"), "shape": shape}
        c = G.on_plane(mm(center_mm) if center_mm is not None else np.asarray(f["centroid"], float), n, p0)
        ext = float(max(f["bbox"][k + 3] - f["bbox"][k] for k in range(3)))
        if shape == "rectangle":
            size = np.asarray(size_mm if size_mm is not None else [250.0 * ext, 250.0 * ext], float) / 1000.0
            d = {**base, "center": c.tolist(), "w": float(size[0]), "h": float(size[1]), "u": G.u_from_angle(n, float(turn_deg or 0.0)).tolist()}
        elif shape == "circle":
            d = {**base, "center": c.tolist(), "radius": float(radius_mm if radius_mm is not None else 125.0 * ext) / 1000.0, "u": G.frame(n)[0].tolist()}
        elif shape == "polygon":
            if not points_mm or len(points_mm) < 3:
                raise ValueError("A polygon needs at least 3 corners: points_mm = [[x, y, z], ...]")
            d = {**base, "points": [G.on_plane(mm(q), n, p0).tolist() for q in points_mm], "closed": True}
        else:
            raise ValueError("A patch is a rectangle, a circle or a polygon")
        self.drawn(d)
        return self.draft

    def drawn(self, d: dict):
        """The tool finished a shape: it is the draft now, with handles and numbers."""
        tool = self.tool_()
        if tool is not None:
            tool.stop()
        self.drawing = False
        d = copy.deepcopy(d)
        d["name"] = self.free_name()
        d["edit"] = None
        self.draft = d
        self._clear_toasts()
        self.notice("Move, resize or turn the patch with its handles, or type its numbers; then press Apply. Nothing is stored until Apply.", quiet=True)
        self.reveal()
        self.panel.redo()

    def shape_dragged(self, d: dict):
        """The tool drags a shape out: say how big it is (the preview itself is drawn by the tool)."""
        size = (f"{fmt_num(round(d['w'] * 1000, 2))} x {fmt_num(round(d['h'] * 1000, 2))} mm" if d["shape"] == "rectangle"
                else f"radius {fmt_num(round(d['radius'] * 1000, 2))} mm")
        self.notice(f"{d['shape'].capitalize()}: {size}", quiet=True)

    def free_name(self) -> str:
        have = {p["name"].lower() for p in self.panel.engine.state().get("patches") or []}
        k = 1
        while f"patch {k}" in have:
            k += 1
        return f"Patch {k}"

    # ------------------------------------------------------------------ the draft
    def set_draft(self, d: dict, text: str, final: bool):
        """The draft changed (a handle, a typed number): the drawing, the numbers and the line in the corner follow; nothing is stored."""
        self.draft = d
        self.show_preview()
        self.show_numbers()
        self.view.handles.label(None if final else text)
        self.view.handles.set(self.handles.specs(d))
        self.update_problem()

    def show_preview(self):
        tool = self.tool_()
        if tool is None:
            return
        if self.draft:
            tool.preview.show([(self.draft, DRAFT_COLOUR, True)])

    def show(self):
        """Draw what the patches have in the 3D view now (called after every drawing of the Setup step): the draft with its handles."""
        v = self.view
        if v is None:
            return
        if self.draft and self.panel.win is not None and self.panel.win.step == "setup" and self.panel.engine.pid:
            self.tool_()
            self.show_preview()
            v.handles.set(self.handles.specs(self.draft))
            self.showing = True
        else:
            was = self.showing
            self.hide_handles()
            tool = self.tool_()
            if was and tool is not None:
                tool.preview.clear()

    def hide_handles(self):
        v = self.view
        if self.showing and v is not None:
            v.handles.clear()
            v.handles.label(None)
        self.showing = False

    def hide(self):
        """The Setup step is left: the tool is put away and the shape is dropped (it was never stored)."""
        tool = self.tool_() if self.view is not None else None
        if tool is not None:
            tool.stop()
        self.drawing = False
        self.draft = None
        self.hide_handles()

    def cancel(self):
        """Drop the draft (or stop drawing)."""
        if self.waiting and self.waiting["job"].status == "running":
            return
        had = self.draft is not None
        tool = self.tool_()
        if tool is not None:
            tool.stop()
        self.drawing = False
        self.draft = None
        self.waiting = None
        self.hide_handles()
        if tool is not None:
            tool.preview.clear()
        if had:
            self.panel.say("The patch was dropped: nothing was stored.")
        self.panel.redo()

    # ------------------------------------------------------------------ Apply
    def apply(self):
        d = self.draft
        if d is None:
            raise ValueError("There is no patch to apply: draw one first (Draw a patch on a face)")
        why = G.valid(d)
        if why:
            raise ValueError(why)
        if self.waiting and self.waiting["job"].status == "running":
            raise ValueError("Wait: the geometry is being rebuilt")
        name = (self._name_edit.text().strip() if self._name_edit is not None else "") or d.get("name") or self.free_name()
        d["name"] = name
        args = G.to_args(d)
        pr = self.pr()
        if d.get("edit"):
            keep = {k: v for k, v in args.items() if k != "name"}
            job = pr.update_patch(d["edit"], **keep)
        else:
            job = pr.add_patch(name=name, **{k: v for k, v in args.items() if k != "name"})
        self.waiting = {"job": job, "name": name, "edit": bool(d.get("edit"))}
        self.notice(f"Making {name}: the geometry is being rebuilt…", quiet=True)
        self.panel.redo()
        return job

    def after_job(self):
        """Called after every change of the project: the job that makes the patch is done (the patch is selected so a condition can go on it at once) or failed
        (the shape stays, so it can be changed)."""
        w = self.waiting
        if not w or w["job"].status == "running":
            return
        self.waiting = None
        job = w["job"]
        if job.status != "done":
            msg = str(job.error or "the geometry could not be rebuilt").strip()
            self.panel.say(f"The patch could not be made: {msg}" if not msg.lower().startswith("the patch") else msg)
            return
        self.draft = None
        self.hide_handles()
        tool = self.tool_()
        if tool is not None:
            tool.preview.clear()
        ids = self.faces_of(w["name"])
        if ids:
            self.panel.last_selection = list(ids)
            self.view.set_selection(ids)
        notes = [n for n in (self.pr().data.get("notes") or [])[-4:] if n.startswith(w["name"] + " ")]
        self.panel.say((f"{w['name']} changed." if w["edit"] else f"{w['name']} is a face now and it is selected: choose the condition to put on it (Add boundary condition).")
                       + "".join(" " + n for n in notes))

    def faces_of(self, name: str) -> list:
        for q in self.panel.engine.state().get("patches") or []:
            if q["name"].lower() == str(name).lower():
                return list(q["faces"])
        return []

    # ------------------------------------------------------------------ the patches that exist
    def show_patch(self, name: str):
        """Select the faces of the patch in the 3D view (and look at the Setup step)."""
        ids = self.faces_of(name)
        if not ids:
            raise ValueError(f"The patch '{name}' has no face in the geometry now (the model changed after it was drawn): remove it and draw it again")
        self.panel.active = None
        self.panel.last_selection = list(ids)
        self.view.set_selection(ids)
        self.notice(f"{name} is selected in the 3D view.", quiet=True)
        return ids

    def edit_patch(self, name: str):
        q = next((p for p in self.panel.engine.state().get("patches") or [] if p["name"].lower() == str(name).lower()), None)
        if q is None:
            raise ValueError(f"There is no patch '{name}'")
        tool = self.tool_()
        if tool is not None:
            tool.stop()
        self.drawing = False
        self.panel.active = None
        d = G.from_edit(q["edit"], (q["faces"] or [None])[0])
        d["on"] = q.get("on")
        d["edit"] = q["name"]
        d["name"] = q["name"]
        self.draft = d
        self._clear_toasts()
        self.notice(f"Editing {q['name']}: move, resize or turn it with its handles, or type its numbers; then press Apply.", quiet=True)
        self.reveal()
        self.panel.redo()

    def remove_patch(self, name: str):
        job = self.pr().remove_patch(name)
        self.waiting = {"job": job, "name": name, "edit": True, "removing": True}
        self.notice(f"Removing {name}: the face is whole again.", quiet=True)
        self.panel.redo()
        return job

    def rename_patch(self, name: str, new: str):
        self.pr().rename_patch(name, new)
        self.panel.engine.changed.emit()

    # ------------------------------------------------------------------ the numbers of the card
    def keys(self, d: dict) -> list:
        if d["shape"] == "rectangle":
            return ["cx", "cy", "cz", "w", "h", "turn"]
        if d["shape"] == "circle":
            return ["cx", "cy", "cz", "radius"]
        return [f"p{i}{a}" for i in range(len(d["points"])) for a in "xyz"]

    def values(self, d: dict) -> dict:
        m = lambda v: round(float(v) * 1000.0, 3)  # noqa: E731
        out = {}
        if d["shape"] in ("rectangle", "circle"):
            c = d["center"]
            out.update(cx=m(c[0]), cy=m(c[1]), cz=m(c[2]))
            if d["shape"] == "rectangle":
                out.update(w=m(d["w"]), h=m(d["h"]), turn=round(G.angle_deg(d), 2))
            else:
                out.update(radius=m(d["radius"]))
        else:
            for i, p in enumerate(d["points"]):
                out.update({f"p{i}x": m(p[0]), f"p{i}y": m(p[1]), f"p{i}z": m(p[2])})
        return out

    def params(self, d: dict) -> list:
        axis = "xyz"
        p = lambda k, label, unit="mm", help="": {"key": k, "label": label, "unit": unit, "default": 0.0, **({"help": help} if help else {})}  # noqa: E731
        if d["shape"] == "rectangle":
            return [p("cx", "Centre x"), p("cy", "Centre y"), p("cz", "Centre z"),
                    p("w", "Width", help="The side along the arrow's direction before it is turned"), p("h", "Height"),
                    p("turn", "Turn", "°", "How far the rectangle is turned in the plane of the face (positive: right-handed about the face's normal)")]
        if d["shape"] == "circle":
            return [p("cx", "Centre x"), p("cy", "Centre y"), p("cz", "Centre z"), p("radius", "Radius")]
        return [p(f"p{i}{a}", f"Corner {i + 1} {a}") for i in range(len(d["points"])) for a in axis]

    def typed(self, key: str, val):
        """A number of the card was typed: the draft follows (a coordinate off the face is brought back onto its plane)."""
        d = copy.deepcopy(self.draft)
        if d is None:
            return
        n, p0 = np.asarray(d["n"], float), np.asarray(d["p0"], float)
        v = float(val) / 1000.0
        if key in ("cx", "cy", "cz"):
            c = list(d["center"])
            c["xyz".index(key[1])] = v
            d["center"] = G.on_plane(c, n, p0).tolist()
        elif key == "w":
            d["w"] = max(v, 0.0)
        elif key == "h":
            d["h"] = max(v, 0.0)
        elif key == "radius":
            d["radius"] = max(v, 0.0)
        elif key == "turn":
            d["u"] = G.u_from_angle(n, float(val)).tolist()
        elif key.startswith("p") and key[-1] in "xyz":
            i = int(key[1:-1])
            pt = list(d["points"][i])
            pt["xyz".index(key[-1])] = v
            d["points"][i] = G.on_plane(pt, n, p0).tolist()
        self.set_draft(d, "", True)

    def show_numbers(self):
        f = self.form
        if f is None or self.draft is None:
            return
        for k, v in self.values(self.draft).items():
            f.show_value(k, v, force=True)

    def update_problem(self):
        why = G.valid(self.draft) if self.draft else None
        if self.problem is not None:
            try:
                self.problem.setText(why or "")
                self.problem.setVisible(bool(why))
            except RuntimeError:
                self.problem = None
        if self.apply_btn is not None:
            try:
                self.apply_btn.setEnabled(not why and not self._busy())
            except RuntimeError:
                self.apply_btn = None

    def _busy(self) -> bool:
        return bool(self.waiting and self.waiting["job"].status == "running") or self.pr().busy()

    # ------------------------------------------------------------------ the block of the panel
    def sig(self):
        return (self.shape, self.drawing, self.draft, bool(self.waiting))

    def link(self, st):
        """One line at the top of the Setup panel for a model that probably has no face where the load or the support goes (a plain block, or a condition with no
        face): "No face where the load goes? Draw a patch on a face." Pressing it starts the tool. None when it is not needed."""
        faces = [f for f in self.pr().faces() if f.get("kind") not in ("farfield", "enclosure")]
        none_yet = any(not (b.get("faces") or []) for b in st.get("bcs") or [] if not b.get("plane_id"))
        if self.active() or st.get("patches") or not faces or not (len(faces) <= 10 or none_yet):
            return None
        lab = ClickLabel("No face where the load or the support goes? Draw a patch on a face.")
        lab.setObjectName("link")
        lab.setStyleSheet(f"color: {theme.tokens().get('accent_text', theme.tokens()['ink'])}; text-decoration: underline;")      # (it looks like what it is: a link)
        wid(lab, "setup.patch.link")
        lab.setToolTip("A rectangle, circle or polygon drawn on a flat face becomes a face of its own: a condition can go on it. Press here, then draw on the model.")
        lab.clicked.connect(lambda: self._safe(lambda: self.start()))
        return lab

    def build(self, st, busy: bool) -> list:
        out = []
        out.append(_h("Face patches"))
        out.append(_muted(HELP))
        why_busy = "A job is running: wait until it has finished" if busy else ""
        title = QLabel("Draw a patch on a face")
        title.setStyleSheet("font-weight: 600;")
        title.setToolTip("Choose a shape, then draw it on a flat face of the model: it becomes a face of its own, and a condition can go on it")
        self._anchor = title
        out.append(title)
        row = QWidget()
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        for key, label in SHAPES:
            b = wid(QPushButton(label), f"setup.patch.shape.{key}")
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setChecked(self.drawing and self.shape == key)                      # (armed: the shape that will be drawn is lit)
            b.setEnabled(not busy)
            b.setToolTip(why_busy or {"rectangle": "Arm the tool, then drag from one corner to the opposite one on a flat face",
                                      "circle": "Arm the tool, then drag from the centre out to the rim on a flat face",
                                      "polygon": "Arm the tool, then click the corners on a flat face; click the first one again to close"}[key]
                         + (". Press again to stop." if self.drawing and self.shape == key else ""))
            b.clicked.connect(lambda _=False, k=key: self._safe(lambda: self.choose_shape(k)))
            hl.addWidget(b, 1)
        out.append(row)
        if self.drawing:
            line = QWidget()
            lh = QHBoxLayout(line)
            lh.setContentsMargins(0, 0, 0, 0)
            msg = wid(_muted(f"Drawing a {self.shape}. " + DRAW_HINT[self.shape] + ". The face under the pointer is lit. Esc stops."),
                      "setup.patch.drawing")
            lh.addWidget(msg, 1)
            stop = _btn("Stop", "setup.patch.draw", "Stop drawing (the tool is put away; nothing is stored)")
            stop.clicked.connect(lambda: self._safe(self.stop_drawing))
            lh.addWidget(stop)
            out.append(line)
        self._card = None
        if self.draft:
            self._card = self._draft_card(busy)
            out.append(self._card)
        if self._reveal:
            self._reveal = False
            QTimer.singleShot(60, self._scroll_to)
            QTimer.singleShot(350, self._scroll_to)
        patches = st.get("patches") or []
        bc_of = {f: b["name"] for b in st.get("bcs") or [] for f in b.get("faces") or []}
        for i, q in enumerate(patches):
            out.append(self._patch_card(i, q, bc_of, busy))
        if not patches and not self.draft and not self.drawing:
            out.append(_muted("No patches yet."))
        return out

    def _scroll_to(self):
        """Bring the draft's card (else the Draw button) into view in the step's scroll area."""
        w = self._card if self._card is not None else getattr(self, "_anchor", None)
        try:
            p = self.panel.parent()
            while p is not None and not isinstance(p, QScrollArea):
                p = p.parent()
            if p is not None and w is not None:
                p.ensureWidgetVisible(w, 0, 40)
        except RuntimeError:
            pass

    def choose_shape(self, key: str):
        """A shape of the segmented choice was pressed: the tool is armed with it; pressing the armed one again puts the tool away."""
        if self.drawing and self.shape == key:
            self.stop_drawing()
        else:
            self.start(key)

    def _draft_card(self, busy: bool):
        d = self.draft
        card = _item(active=True)
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(_swatch(DRAFT_COLOUR, "The patch being drawn (not stored yet): drawn in the 3D view"))
        nm = wid(QLineEdit(d.get("name") or self.free_name()), "setup.patch.draft.name")
        nm.setToolTip("The name of the patch")
        nm.editingFinished.connect(lambda w=nm: self.draft.update(name=w.text().strip() or self.draft.get("name")) if self.draft else None)
        self._name_edit = nm
        head.addWidget(nm, 1)
        x = _btn("✕", "setup.patch.draft.cancel", "Drop this patch: nothing is stored", "ghost")
        x.setAccessibleName("Drop the patch")
        x.clicked.connect(self.cancel)
        head.addWidget(x)
        v.addLayout(head)
        what = {"rectangle": "rectangle", "circle": "circle", "polygon": "polygon"}[d["shape"]]
        v.addWidget(wid(_muted(f"A {what} on {d.get('on') or 'the face'}. It is the amber shape in the 3D view: drag the ball to move it"
                               + (", the square-ended arrows to resize it, the ring to turn it" if d["shape"] == "rectangle" else
                                  ", the square-ended arrow to change the radius" if d["shape"] == "circle" else ", the balls on the corners to move them, the ring to turn it")
                               + ". Hold Shift for round steps. Or type the numbers. Part of the shape beyond the face is cut off."), "setup.patch.draft.what"))
        self.form = ParamForm(self.params(d), self.values(d), "setup.patch.draft.f")
        self.form.changed.connect(self.typed)
        n = G.unit(d["n"])
        a = int(np.argmax(np.abs(n)))
        if abs(n[a]) > 0.9999 and d["shape"] != "polygon":                      # (a face across an axis: that coordinate is the face's own)
            key = "c" + "xyz"[a]
            if key in self.form.rows:
                self.form.rows[key][1].setEnabled(False)
                self.form.rows[key][1].setToolTip(f"On the face: the {'xyz'[a]} coordinate of the face")
        v.addWidget(self.form)
        self.problem = wid(_muted(G.valid(d) or ""), "setup.patch.draft.problem")
        self.problem.setVisible(bool(G.valid(d)))
        v.addWidget(self.problem)
        br = QHBoxLayout()
        ap = _btn("Apply", "setup.patch.draft.apply", "A job is running: wait until it has finished" if busy else "Make the patch a face of the model (the geometry is rebuilt: a few seconds)",
                  "primary")
        ap.setEnabled(not busy and not G.valid(d))
        ap.clicked.connect(self._apply_clicked)
        self.apply_btn = ap
        br.addWidget(ap, 1)
        ca = _btn("Cancel", "setup.patch.draft.cancel2", "Drop this patch: nothing is stored")
        ca.clicked.connect(self.cancel)
        br.addWidget(ca)
        v.addLayout(br)
        return card

    def _apply_clicked(self):
        try:
            self.apply()
        except Exception as e:  # noqa: BLE001
            self.panel._fail(e)

    def _patch_card(self, i: int, q: dict, bc_of: dict, busy: bool):
        card = _item()
        wid(card, f"setup.patch.{i}.card")
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)
        head = QHBoxLayout()
        head.addWidget(_swatch(PATCH_COLOUR, "A patch: a face of its own"))
        nm = wid(QLineEdit(q["name"]), f"setup.patch.{i}.name")
        nm.setToolTip("Rename this patch (no rebuild; the condition on it stays)")
        nm.editingFinished.connect(lambda w=nm, old=q["name"]: self._rename(old, w.text()) if w.text().strip() and w.text().strip() != old else None)
        head.addWidget(nm, 1)
        v.addLayout(head)
        cond = sorted({bc_of[f] for f in q["faces"] if f in bc_of})
        txt = (f"{upper(q['on'])} · {round(q['area_mm2'], 1):g} mm² · " + ("carries " + ", ".join(cond) if cond else "no condition yet")) if q["found"] else \
            "Its face is not in the model now (the model was changed after it was drawn): remove it and draw it again"
        v.addWidget(wid(_muted(txt + (" · cut to the face" if q.get("clipped") else "")), f"setup.patch.{i}.info"))
        row = QHBoxLayout()
        why = "A job is running: wait until it has finished" if busy else ""
        sh = _btn("Show", f"setup.patch.{i}.show", "Select the patch in the 3D view (then add a condition to it)")
        sh.setEnabled(q["found"])
        sh.clicked.connect(lambda _=False, n=q["name"]: self._safe(lambda: self.show_patch(n)))
        row.addWidget(sh)
        ed = _btn("Edit", f"setup.patch.{i}.edit", why or "Move, resize or turn the patch: its handles appear in the 3D view")
        ed.setEnabled(not busy)
        ed.clicked.connect(lambda _=False, n=q["name"]: self._safe(lambda: self.edit_patch(n)))
        row.addWidget(ed)
        rm = _btn("Remove", f"setup.patch.{i}.remove", why or "Take the patch away: the face is whole again (a condition on the patch is lost)", "ghost")
        rm.setEnabled(not busy)
        rm.clicked.connect(lambda _=False, n=q["name"]: self._safe(lambda: self.remove_patch(n)))
        row.addWidget(rm)
        row.addStretch(1)
        v.addLayout(row)
        return card

    def _rename(self, old: str, new: str):
        self._safe(lambda: self.rename_patch(old, new.strip()))

    def _safe(self, fn):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            self.panel._fail(e)
