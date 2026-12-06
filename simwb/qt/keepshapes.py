"""Keep shapes in the Setup step of the topology optimisation: import a closed shape (STEP, STL or OBJ) and say what the optimiser does with it.

  Keep solid   the material inside the shape stays (a boss, a pad, a rib you want, the shape of an earlier run)
  Keep empty   no material goes inside the shape (a clearance, a cable path, the place of a moving part)

The block "Keep shapes" is under the Boundary conditions. The shapes are drawn in the 3D view over the part (green: solid, red: empty), as a translucent solid with an
outline, so they can be seen inside it. The chosen shape has the shared move handles of handles.py (three arrows and a ball): drag them to move the shape, or type the
distances in its card. Each card has Keep solid / Keep empty, a rename, Move, and Remove. The engine is simwb.keepshape and Project.add_keep_shape /
update_keep_shape / remove_keep_shape. A shape does not change the geometry or the mesh: the elements whose centre is inside it are picked when the run starts."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkFiltersCore import vtkFeatureEdges, vtkPolyDataNormals
from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper

from . import mode as ui_mode
from .facepatch import _btn, _item, _swatch
from .ids import wid
from .panels.common import _h, _muted

SOLID_COLOUR = "#3fb98a"        # a shape that stays
EMPTY_COLOUR = "#e5646b"        # a shape that stays empty
SCALES = [(1.0, "×1"), (0.001, "×0.001 (µm → mm)"), (25.4, "inch → mm  ×25.4"), (1000.0, "×1000 (m → mm)")]
FRAMES = [("model", "Same place as the CAD file"), ("view", "Where it is in the 3D view")]
HELP = "• Solid: the material in the shape stays.\n• Empty: no material goes in the shape.\n• Only the part in the design space counts."
FILE_FILTER = "Shapes (*.step *.stp *.stl *.obj);;All files (*)"
FEATURE_ANGLE = 35.0            # the outline of a shape: the edges that turn by more than this
RUN_ANGLE = 70.0                # the shape of a run is made of small flat pieces: only its real corners
M = 1000.0


def _rgb(h: str):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _surface(v, t) -> vtkPolyData:
    pd = vtkPolyData()
    p = vtkPoints()
    p.SetData(numpy_to_vtk(np.ascontiguousarray(v, dtype=float), deep=True))
    pd.SetPoints(p)
    ca = vtkCellArray()
    ids = np.hstack([np.full((len(t), 1), 3), np.asarray(t, np.int64)]).astype(np.int64).ravel()
    ca.ImportLegacyFormat(numpy_to_vtkIdTypeArray(ids, deep=True))
    pd.SetPolys(ca)
    return pd


def _outline(pd, angle: float = FEATURE_ANGLE) -> vtkPolyData:
    """The sharp edges of the shape (and any open boundary), as lines."""
    fe = vtkFeatureEdges()
    fe.SetInputData(pd)
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOn()
    fe.SetFeatureAngle(angle)
    fe.NonManifoldEdgesOff()
    fe.ManifoldEdgesOff()
    fe.ColoringOff()                                       # (else the edges get a colour of their own by kind)
    fe.Update()
    out = vtkPolyData()
    out.DeepCopy(fe.GetOutput())
    return out


class KeepShapes:
    """The shapes of the Setup panel. `mode`, `scale` and `frame` are what the next imported shape gets; `selected` is the shape that has the move handles."""

    def __init__(self, panel):
        self.panel = panel
        self.mode = "solid"
        self.scale = 1.0
        self.frame = "model"
        self.selected: str | None = None
        self.actors: list = []
        self.by_name: dict = {}                 # shape name -> its actors (moved together while a handle is dragged)
        self.showing_handles = False
        self._cache: dict = {}

    # ------------------------------------------------------------------ the pieces around it
    @property
    def view(self):
        return self.panel.view

    def pr(self):
        return self.panel.engine.project()

    def applies(self, st) -> bool:
        return st.get("study") == "topology_optimization"

    def sig(self):
        return (self.mode, self.scale, self.frame, self.selected)

    # ------------------------------------------------------------------ the 3D view
    def show(self):
        """Draw the shapes over the part (translucent, with an outline). Not pickable: a click goes through to the faces."""
        self.hide()
        v = self.view
        if v is None or not self.panel.engine.pid:
            return
        pr = self.pr()
        if pr.study != "topology_optimization":
            return
        for r in pr.data.get("keep_shapes") or []:
            try:
                key = (r["id"], tuple(np.round(np.asarray(r.get("shift") or [0, 0, 0], float), 9)), tuple(np.round(np.asarray(r.get("rot") or np.eye(3), float).ravel(), 9)))
                pd = self._cache.get(key)
                if pd is None:
                    vv, tt = pr._shape_surface(r)
                    nm = vtkPolyDataNormals()
                    nm.SetInputData(_surface(vv, tt))
                    nm.SplittingOff()
                    nm.Update()
                    pd = self._cache[key] = (nm.GetOutput(), _outline(nm.GetOutput(), RUN_ANGLE if r.get("format") == "surface" else FEATURE_ANGLE))
            except (OSError, ValueError):
                continue
            colour = SOLID_COLOUR if r["mode"] == "solid" else EMPTY_COLOUR
            mine = []
            for data, opacity, width in ((pd[0], 0.34, 0.0), (pd[1], 1.0, 2.0)):
                m = vtkPolyDataMapper()
                m.SetInputData(data)
                a = vtkActor()
                a.SetMapper(m)
                pp = a.GetProperty()
                pp.SetColor(*_rgb(colour))
                pp.SetOpacity(opacity)
                if width:
                    pp.SetLineWidth(width)
                    pp.LightingOff()
                a.PickableOff()
                v.ren2.AddActor(a)                                    # (the layer over the part, so a shape inside the part can be seen)
                mine.append(a)
            self.actors += mine
            self.by_name[r["name"]] = mine
        v.render()
        self.sync_handles()

    def hide(self):
        v = self.view
        if v is not None and self.actors:
            v._clear(self.actors)
            v.render()
        self.actors = []
        self.by_name = {}
        self.hide_handles()

    # ------------------------------------------------------------------ the move handles (the shared ones of handles.py)
    def wanted(self) -> dict | None:
        """The shape that has the handles now, or None: in the Setup step only, and not while something else uses the view's clicks (a condition's faces, a patch,
        a symmetry plane): a click near a handle would take it instead of the face under it."""
        p = self.panel
        if not self.selected or p.win is None or p.win.step != "setup" or not p.engine.pid:
            return None
        if p.axis_pick or p.sym.picking or p.sym.draft or p.active or p.patches.active():
            return None
        return next((s for s in p.engine.state().get("keep_shapes") or [] if s["name"] == self.selected and s.get("bbox_mm")), None)

    def sync_handles(self):
        view = self.view
        if view is None:
            return
        s = self.wanted()
        if s is None:
            self.hide_handles()
            return
        bb = np.asarray(s["bbox_mm"], float) / M
        c = ((bb[:3] + bb[3:]) / 2).tolist()
        size = float(max(np.max(bb[3:] - bb[:3]) * 0.6, 0.04 * self._part_size()))
        name = s["name"]
        spec = {"key": "shape.move", "kind": "point", "point": c, "size": size, "fit": True, "color": SOLID_COLOUR if s["mode"] == "solid" else EMPTY_COLOUR,
                "snap_m": 0.001, "callback": lambda key, v, final, n=name, c0=c: self._moved(n, c0, v, final), "on_cancel": lambda key, n=name: self._cancelled(n)}
        view.handles.set([spec])
        self.showing_handles = True

    def hide_handles(self):
        view = self.view
        if self.showing_handles and view is not None:
            view.handles.clear()
            view.handles.label(None)
        self.showing_handles = False

    def _part_size(self) -> float:
        info = (self.panel.engine.state()["geometry"].get("info") or {})
        bb = info.get("parts_bbox") or info.get("bbox")
        return max((bb[k + 3] - bb[k]) for k in range(3)) if bb else 0.1

    def _shift_actors(self, name: str, d):
        for a in self.by_name.get(name, []):
            a.SetPosition(*[float(x) for x in d])
        if self.view is not None:
            self.view.render()

    def _moved(self, name: str, c0, v, final: bool):
        d = np.asarray(v, float) - np.asarray(c0, float)
        if not final:                                                # (cheap: the drawing and a line in the corner follow the drag; nothing is stored)
            self._shift_actors(name, d)
            self.view.handles.label(f"{name}: moved by {d[0] * M:+.1f}, {d[1] * M:+.1f}, {d[2] * M:+.1f} mm")
            return
        self.view.handles.label(None)
        if float(np.abs(d).max()) < 1e-7:
            self._shift_actors(name, np.zeros(3))
            return
        self.move_by(name, (d * M).tolist())

    def _cancelled(self, name: str):
        self._shift_actors(name, np.zeros(3))
        if self.view is not None:
            self.view.handles.label(None)

    # ------------------------------------------------------------------ the actions
    def _fail(self, e):
        """A refusal: a toast, and the line at the top of the panel says it too (it must not keep the text of what was done before)."""
        self.panel._fail(e)
        self.panel.say(f"Cannot do that: {e}")

    def _done(self, text: str = ""):
        if text:
            self.panel.say(text)
        self.panel._sig = None
        self.panel.engine.changed.emit()

    def import_file(self, path: str, mode: str | None = None, scale: float | None = None, frame: str | None = None, name: str | None = None) -> dict:
        """Read the file and add it as a shape (a few seconds for a STEP file). Raises ValueError with the reason when it cannot be used."""
        mode = mode or self.mode
        busy = QGuiApplication.overrideCursor() is None
        if busy:
            QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            sh = self.pr().add_keep_shape(path, mode=mode, name=name, scale=self.scale if scale is None else scale, frame=frame or self.frame)
        finally:
            if busy:
                QApplication.restoreOverrideCursor()
        self.selected = sh["name"]                                    # (the new shape has the move handles)
        self._done(f"Added '{sh['name']}': {'material stays' if sh['mode'] == 'solid' else 'no material'} ({sh['volume_cm3']:g} cm³)."
                   + (f" {sh['note']}" if sh.get("note") else ""))
        return sh

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self.panel, "Import a shape to keep", "", FILE_FILTER)
        if not path:
            return
        try:
            self.import_file(path)
        except Exception as e:  # noqa: BLE001
            self._fail(e)

    def _set_mode(self, shape: str, mode: str):
        try:
            self.pr().update_keep_shape(shape, mode=mode)
            self._done()
        except Exception as e:  # noqa: BLE001
            self._fail(e)

    def _rename(self, shape: str, text: str):
        text = text.strip()
        if not text or text == shape:
            return
        try:
            s = self.pr().update_keep_shape(shape, name=text)
            if self.selected == shape:
                self.selected = s["name"]
            self._done()
        except Exception as e:  # noqa: BLE001
            self._fail(e)
            self._done()

    def move_by(self, shape: str, d_mm):
        """Move a shape by [dx, dy, dz] mm (what the handles and the typed numbers do)."""
        try:
            s = self.pr().update_keep_shape(shape, shift_mm=d_mm)
            self._done(f"Moved '{shape}': {d_mm[0]:+.4g}, {d_mm[1]:+.4g}, {d_mm[2]:+.4g} mm." + (f" {s['note']}" if s.get("note") else ""))
        except Exception as e:  # noqa: BLE001
            self._fail(e)
            self._done()

    def _move(self, shape: str, edits):
        try:
            d = [float(e.text().replace(",", ".") or 0.0) for e in edits]
        except ValueError:
            self._fail(ValueError("Type the move as three numbers in mm (x, y, z)"))
            return
        if any(d):
            self.move_by(shape, d)

    def _select(self, shape: str, on: bool):
        self.selected = shape if on else None
        self.panel._sig = None
        self.panel.redo()

    def _remove(self, shape: str):
        try:
            self.pr().remove_keep_shape(shape)
            if self.selected == shape:
                self.selected = None
            self._done(f"Removed '{shape}'.")
        except Exception as e:  # noqa: BLE001
            self._fail(e)

    # ------------------------------------------------------------------ the panel
    def _seg(self, ids: str, mode: str, on_pick, enabled: bool) -> QWidget:
        row = QWidget()
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        for key, label, tip in (("solid", "Solid", "The material in the shape stays"), ("empty", "Empty", "No material goes in the shape")):
            b = wid(QPushButton(label), f"{ids}.{key}")
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setChecked(mode == key)
            b.setEnabled(enabled)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: on_pick(k))
            hl.addWidget(b, 1)
        return row

    def build(self, st, busy: bool) -> list:
        """The block of the Setup panel (empty for the other studies)."""
        if not self.applies(st):
            return []
        out = [_h("Keep shapes"), _muted(HELP)]
        row0 = QWidget()
        h0 = QHBoxLayout(row0)
        h0.setContentsMargins(0, 0, 0, 0)
        h0.addWidget(wid(_muted("New shape:"), "setup.shape.mode.label"))
        h0.addWidget(self._seg("setup.shape.mode", self.mode, lambda k: self._pick_mode(k), True), 1)
        out.append(row0)
        simple = ui_mode.simple()
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setLabelAlignment(Qt.AlignLeft)
        sc = wid(QComboBox(), "setup.shape.scale")
        for val, label in SCALES:
            sc.addItem(label, val)
        sc.setCurrentIndex(max(sc.findData(self.scale), 0))
        sc.setToolTip("File units. STEP has its own: keep ×1. STL and OBJ: millimetres.")
        sc.currentIndexChanged.connect(lambda _=0, c=sc: setattr(self, "scale", float(c.currentData())))
        sc.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        sc.setMinimumContentsLength(8)
        form.addRow("Units", sc)
        fr = wid(QComboBox(), "setup.shape.frame")
        for key, label in FRAMES:
            fr.addItem(label, key)
        fr.setCurrentIndex(max(fr.findData(self.frame), 0))
        fr.setToolTip("CAD file: the shape uses the coordinates of the model's CAD file. It turns with the model. 3D view: the shape is where it is placed in the view.")
        fr.currentIndexChanged.connect(lambda _=0, c=fr: setattr(self, "frame", str(c.currentData())))
        fr.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        fr.setMinimumContentsLength(8)
        form.addRow("Position", fr)
        row = QWidget()
        row.setLayout(form)
        if not simple:                                              # (Simple mode: STEP units and the place of the CAD file are what nearly everybody needs)
            out.append(row)
        imp = _btn("Import a shape…", "setup.shape.import", "STEP, STL or OBJ file of a closed solid", "primary")
        imp.setEnabled(not busy)
        imp.clicked.connect(self._import)
        out.append(imp)
        shapes = st.get("keep_shapes") or []
        if not shapes:
            out.append(wid(_muted("No shapes."), "setup.shape.none"))
        for i, s in enumerate(shapes):
            out.append(self._card(i, s, busy))
        return out

    def _pick_mode(self, k: str):
        self.mode = k
        self.panel._sig = None
        self.panel.redo()

    def _card(self, i: int, s: dict, busy: bool) -> QWidget:
        card = _item(self.selected == s["name"])
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(_swatch(SOLID_COLOUR if s["mode"] == "solid" else EMPTY_COLOUR, "Green: the material stays. Red: no material goes inside."))
        name = wid(QLineEdit(s["name"]), f"setup.shape.{i}.name")
        name.setToolTip("Rename this shape")
        name.editingFinished.connect(lambda n=s["name"], w=name: self._rename(n, w.text()))
        head.addWidget(name, 1)
        rm = wid(QPushButton("✕"), f"setup.shape.{i}.remove")
        rm.setObjectName("ghost")
        rm.setToolTip("Remove this shape")
        rm.setAccessibleName(f"Remove {s['name']}")
        rm.setEnabled(not busy)
        rm.clicked.connect(lambda _=False, n=s["name"]: self._remove(n))
        head.addWidget(rm)
        v.addLayout(head)
        line = QHBoxLayout()
        line.setSpacing(6)
        seg = self._seg(f"setup.shape.{i}.mode", s["mode"], lambda k, n=s["name"]: self._set_mode(n, k), not busy)
        line.addWidget(seg, 1)
        sel = wid(QPushButton("Arrows"), f"setup.shape.{i}.handles")
        sel.setObjectName("toggle")
        sel.setCheckable(True)
        sel.setChecked(self.selected == s["name"])
        sel.setToolTip("Show arrows on this shape. Drag them to move it.")
        sel.clicked.connect(lambda checked, n=s["name"]: self._select(n, checked))
        line.addWidget(sel)
        v.addLayout(line)
        bb = s.get("bbox_mm")
        size = " × ".join(f"{bb[k + 3] - bb[k]:.4g}" for k in range(3)) + " mm" if bb else "not found"
        info = _muted(f"{size} · {s['volume_cm3']:g} cm³ · {s.get('source') or 'file'}")
        info.setWordWrap(True)
        v.addWidget(info)
        if s.get("note"):
            lab = _muted(s["note"])
            lab.setWordWrap(True)
            v.addWidget(lab)
        if ui_mode.simple():
            return card
        mv = QHBoxLayout()
        mv.setSpacing(4)
        lab = _muted("Move (mm)")
        lab.setWordWrap(False)
        mv.addWidget(lab)
        edits = []
        for k, ax in enumerate("xyz"):
            e = wid(QLineEdit("0"), f"setup.shape.{i}.move.{ax}")
            e.setMinimumWidth(30)
            e.setToolTip(f"Distance along {ax} (mm)")
            edits.append(e)
            mv.addWidget(e)
        b = _btn("Move", f"setup.shape.{i}.move", "Move the shape by these distances")
        b.setEnabled(not busy)
        b.clicked.connect(lambda _=False, n=s["name"], ed=edits: self._move(n, ed))
        mv.addWidget(b)
        v.addLayout(mv)
        return card
