"""A UI driver that works like a person: real mouse and keyboard events on the real window, nothing else.

It starts the desktop window in its own process (native Windows platform with a real OpenGL surface, never offscreen) and then only
  * finds a widget by its visible text or its object/"wid" name and reads where it is on the screen (reading is allowed),
  * moves the mouse to the middle of that widget and presses and releases the left button (QTest.mouseMove / mouseClick, sent to the
    widget that is really under the pointer, so a widget that is hidden behind another one is an error, as it would be for a person),
  * types text with key clicks (select all, characters, Enter or Tab), chooses a combo item by opening the list and clicking the item,
  * picks faces and edges in the 3D view by projecting a 3D point to a screen position and clicking there, drags handles and sliders
    with press, moves and release,
  * switches the step tabs, waits by polling what the window shows (never by calling the engine),
  * takes pictures of the window and writes a plain text transcript of every action ("click Setup", "type 210000 into ...").
It never calls the control layer (simwb/qt/control.py do / widget_do) or an engine function.

Importing a CAD file: the File menu's "Import 3D model..." opens the operating system's own file dialog (native on Windows). It cannot be
driven with Qt events, so import_cad() opens it with a real mouse click on the menu and then answers it with Win32 messages (the file name is
put into the dialog's own name box and its Open button is pressed), from a helper thread: the same thing a person does, one level lower
than the keyboard. Other dialogs of the app (Qt's own) are driven with the normal mouse and key events.

    from benchmarks.ui.driver import UI
    ui = UI(workspace, shots_dir); ui.start()
    ui.click("Setup"); ui.type_into("setup.material.E", "210000"); ui.shot("setup")
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class UIError(RuntimeError):
    """A thing a person could not do in the window (a control that is not there, hidden, disabled, or a wait that ran out)."""


def _prepare_env(workspace: Path):
    os.environ["SIMWB_HOME"] = str(workspace)
    os.environ.pop("SIMWB_NO_GL", None)
    os.environ.pop("QT_QPA_PLATFORM", None)
    os.environ["QT_QPA_PLATFORM"] = os.environ.get("SIMWB_DRIVE_PLATFORM", "windows" if sys.platform == "win32" else "xcb")


def shown_path(path) -> str:
    """The path as the transcript shows it: inside the repository relative to it, anywhere else only its folder's role (<temp>) and file name, so that no machine path is written."""
    from pathlib import Path
    p = Path(str(path))
    root = Path(__file__).resolve().parents[2]
    try:
        return str(p.resolve().relative_to(root))
    except (ValueError, OSError):
        return "<temp>\\" + p.name


class UI:
    def __init__(self, workspace, shots, size=(1500, 950), settle_ms=60, transcript_title="benchmark"):
        self.workspace = Path(workspace)
        self.shots = Path(shots)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.shots.mkdir(parents=True, exist_ok=True)
        self.size = size
        self.settle_ms = settle_ms
        self.lines: list[str] = []
        self.title = transcript_title
        self.win = self.app = self.engine = None
        self.n = 0
        self.t0 = time.time()

    # ------------------------------------------------------------------ start / stop
    def start(self):
        _prepare_env(self.workspace)
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        from simwb import agent
        agent.auth_status = lambda: {"loggedIn": True, "authMethod": "api_key"}      # (no assistant login prompt in the way)
        from simwb.qt import mode, theme
        from simwb.qt.assistant import ChatBridge
        from simwb.qt.engine import Engine
        from simwb.qt.main_window import MainWindow
        self.app = QApplication.instance() or QApplication([])
        theme.apply(self.app)
        mode.set_simple(False)
        self.engine = Engine(settings=QSettings(str(self.workspace / "ui.ini"), QSettings.IniFormat))
        self.win = MainWindow(self.engine, ChatBridge())
        self.win.resize(*self.size)
        self.win.show()
        self.win.raise_()
        self.win.activateWindow()
        self.wait_ms(400)
        if self.win.view.rw is None:
            raise UIError("no OpenGL window could be made (the 3D view has no render window)")
        self.log("Start the Simulation Workbench window")
        return self

    def close(self):
        try:
            self.win.close()
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ the transcript
    def log(self, text: str):
        self.n += 1
        self.lines.append(f"{self.n}. {text}")

    def transcript(self) -> str:
        return "\n".join(self.lines)

    def save_transcript(self, path=None):
        p = Path(path) if path else self.shots / f"{self.title}_transcript.txt"
        p.write_text(self.transcript() + "\n", encoding="utf-8")
        return p

    # ------------------------------------------------------------------ events and waiting
    def wait_ms(self, ms=None):
        """Let the window work for ms milliseconds. Events are processed in short slices with real sleeps between them: QTest.qWait spins the
        event loop and, in Python, starves the solver and mesher threads of the interpreter lock (a solve that takes a second ran for minutes)."""
        from PySide6.QtWidgets import QApplication
        end = time.time() + (self.settle_ms if ms is None else ms) / 1000.0
        while True:
            QApplication.processEvents()
            if time.time() >= end:
                break
            time.sleep(0.01)

    def wait_until(self, cond, timeout=60.0, what="the window to show it", poll_ms=100):
        t = time.time()
        while time.time() - t < timeout:
            try:
                if cond():
                    return True
            except RuntimeError:                  # (a widget deleted while the panel redraws: look again)
                pass
            self.wait_ms(poll_ms)
        raise UIError(f"waited {timeout:.0f} s for {what}")

    def busy(self) -> bool:
        """Whether the window shows work in progress: a running job in the Jobs counter, the progress bar in the status bar."""
        from simwb.qt import chrome
        return bool(chrome.running()) or self.win.progress.isVisible()

    def wait_idle(self, timeout=300.0, quiet_ms=600):
        """Wait until the window shows no job and no progress bar for quiet_ms (the screen is what is watched)."""
        t_end = time.time() + timeout
        quiet_since = None
        while time.time() < t_end:
            self.wait_ms(100)
            if self.busy():
                quiet_since = None
            else:
                quiet_since = quiet_since or time.time()
                if (time.time() - quiet_since) * 1000 >= quiet_ms:
                    return True
        raise UIError(f"the window still showed a running job after {timeout:.0f} s: {self.status_text()}")

    def status_text(self) -> str:
        return self.win.statusBar().currentMessage() or ""

    def wait_text(self, widget_id_or_text, contains, timeout=120.0):
        self.wait_until(lambda: contains.lower() in self.text_of(widget_id_or_text).lower(), timeout, f"'{contains}' in {widget_id_or_text}")

    # ------------------------------------------------------------------ finding widgets (reading only)
    def _tops(self):
        from PySide6.QtWidgets import QApplication
        tops = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
        modal = QApplication.activeModalWidget()
        if modal is not None:
            return [modal]
        pop = QApplication.activePopupWidget()
        if pop is not None:
            return [pop] + tops
        return tops

    def all_widgets(self):
        from PySide6.QtWidgets import QWidget
        out = []
        for t in self._tops():
            out.append(t)
            out.extend(t.findChildren(QWidget))
        return out

    @staticmethod
    def _label(w) -> str:
        from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QLineEdit, QTabBar
        if isinstance(w, QAbstractButton):
            t = w.text()
            if not t and hasattr(w, "defaultAction") and w.defaultAction() is not None:
                t = w.defaultAction().text()
            return (t or "").replace("&", "")
        if isinstance(w, QLabel):
            return w.text() or ""
        if isinstance(w, QLineEdit):
            return w.text()
        if isinstance(w, QComboBox):
            return w.currentText()
        return ""

    def find(self, target, cls=None, nth=0, visible=True, near=None, patience=3.0):
        """target: a "wid"/objectName ('geometry.import'), or visible text ('Setup', matched exactly, then at the start, then inside).
        cls limits to a widget class; nth takes the nth match (top to bottom); near=(widget) prefers matches inside that widget."""
        from PySide6.QtWidgets import QWidget
        if isinstance(target, QWidget):
            return target
        t_end = time.time() + patience
        while True:                       # (a panel draws itself again after most actions: look again for a moment before giving up)
            try:
                return self._find_now(target, cls, nth, visible, near)
            except UIError:
                if time.time() > t_end:
                    raise
                self.wait_ms(150)

    def _find_now(self, target, cls, nth, visible, near):
        cand = []
        want = str(target).replace("&", "").strip().lower()
        for w in self.all_widgets():
            if visible and not w.isVisible():
                continue
            if cls is not None and not isinstance(w, cls):
                continue
            ids = {str(w.property("wid") or ""), w.objectName()}
            if target in ids:
                cand.append((0, w))
                continue
            t = self._label(w).strip().lower()
            if not t:
                continue
            if t == want:
                cand.append((1, w))
            elif t.startswith(want):
                cand.append((2, w))
            elif want in t:
                cand.append((3, w))
        if not cand:
            raise UIError(f"no visible control '{target}' is on the screen")
        best = min(c[0] for c in cand)
        ws = [w for r, w in cand if r == best]
        if near is not None:
            inside = [w for w in ws if near.isAncestorOf(w)]
            ws = inside or ws
        ws.sort(key=lambda w: (w.mapToGlobal(w.rect().topLeft()).y(), w.mapToGlobal(w.rect().topLeft()).x()))
        if nth >= len(ws):
            raise UIError(f"only {len(ws)} controls match '{target}', asked for number {nth}")
        return ws[nth]

    def exists(self, target, **kw) -> bool:
        try:
            self.find(target, **kw)
            return True
        except UIError:
            return False

    def text_of(self, target, **kw) -> str:
        from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QLineEdit
        w = self.find(target, **kw)
        if isinstance(w, QAbstractSpinBox):
            return w.text()
        if isinstance(w, QLineEdit):
            return w.text()
        if isinstance(w, QComboBox):
            return w.currentText()
        return self._label(w)

    def field_near_label(self, label, cls=None, below=False):
        """The input control standing right of (or below) a label with this text: how a person reads a form."""
        from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QLineEdit
        lab = self.find(label)
        lg = lab.mapToGlobal(lab.rect().center())
        best = None
        for w in self.all_widgets():
            if not w.isVisible() or w is lab:
                continue
            if cls is not None:
                ok = isinstance(w, cls)
            else:
                ok = isinstance(w, (QLineEdit, QAbstractSpinBox, QComboBox)) and not (isinstance(w.parentWidget(), (QAbstractSpinBox, QComboBox)))
            if not ok:
                continue
            g = w.mapToGlobal(w.rect().center())
            dx, dy = g.x() - lg.x(), g.y() - lg.y()
            if below:
                d = dy if dy > 0 and abs(dx) < 400 else None
            else:
                d = dx if dx > 0 and abs(dy) < 14 else None
            if d is not None and (best is None or d < best[0]):
                best = (d, w)
        if best is None:
            raise UIError(f"no input control next to the label '{label}'")
        return best[1]

    # ------------------------------------------------------------------ the mouse
    def _scroll_into_view(self, w):
        """A person scrolls the panel until the control is in view."""
        from PySide6.QtWidgets import QScrollArea
        p = w.parentWidget()
        while p is not None:
            if isinstance(p, QScrollArea) and p.widget() is not None and p.widget().isAncestorOf(w):
                p.ensureWidgetVisible(w, 20, 60)
                self.wait_ms(120)
            p = p.parentWidget()

    def _aim(self, w, need_enabled=True, refind=None):
        """Scroll the control into view and find the pointer position at its middle where it really is the widget under the pointer
        (the panels draw themselves again and scroll for a moment after an action: look again until it is steady). Returns (widget, pos, under):
        the widget may be a newer one when the panel was drawn again meanwhile."""
        err = None
        for _ in range(10):
            try:
                self._scroll_into_view(w)
                self._usable(w, need_enabled)
                pos = self._centre(w)
                return w, pos, self._check_hit(w, pos)
            except RuntimeError as e:                     # (the control was deleted by a redraw of the panel: find its successor)
                err = e
                if refind is None:
                    raise
                self.wait_ms(250)
                w = refind()
            except UIError as e:
                err = e
                self.wait_ms(250)
        raise err

    def _centre(self, w):
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QCheckBox, QRadioButton
        r = w.rect()
        if isinstance(w, (QCheckBox, QRadioButton)):      # (a check box only takes clicks on its box and its text, not on the empty width to the right)
            return QPoint(min(12, r.center().x()), r.center().y())
        return QPoint(r.center().x(), r.center().y())

    def _check_hit(self, w, pos):
        """The control must really be what is under the pointer (not hidden by another widget)."""
        top = w.window()
        g = w.mapToGlobal(pos)
        under = top.childAt(top.mapFromGlobal(g)) or (top if top.rect().contains(top.mapFromGlobal(g)) else None)
        if under is None:
            raise UIError(f"nothing is under the pointer at the middle of '{self._describe(w)}' (is it on screen?)")
        if under is w or w.isAncestorOf(under) or under.isAncestorOf(w):
            return under
        raise UIError(f"'{self._describe(w)}' is covered by '{self._describe(under)}' at the pointer position")

    def _describe(self, w) -> str:
        """How a person would call the control: its text, or its accessible name ('Force z [N]'), with the id in brackets for the transcript."""
        from PySide6.QtWidgets import QAbstractButton, QLabel
        wid = str(w.property("wid") or "") or w.objectName()
        name = self._label(w) if isinstance(w, (QAbstractButton, QLabel)) else ""
        name = name or w.accessibleName() or ""
        name = " ".join(name.replace("▼", "").replace("▶", "").split())[:60]
        if name and wid and name != wid:
            return f"{name} ({wid})"
        return name or wid or type(w).__name__

    def _usable(self, w, need_enabled=True):
        if not w.isVisible():
            raise UIError(f"'{self._describe(w)}' is not visible")
        if need_enabled and not w.isEnabled():
            raise UIError(f"'{self._describe(w)}' is disabled")

    def click(self, target, cls=None, nth=0, note=None, double=False, button=None, log=True):
        """Move the mouse to the widget and click it with the left button."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = self.find(target, cls=cls, nth=nth)
        w, pos, under = self._aim(w, refind=lambda: self.find(target, cls=cls, nth=nth))
        if log:
            self.log(note or f"click '{self._describe(w)}'")
        QTest.mouseMove(under, under.mapFromGlobal(w.mapToGlobal(pos)))
        self.wait_ms(30)
        if double:
            QTest.mouseDClick(under, button or Qt.LeftButton, Qt.NoModifier, under.mapFromGlobal(w.mapToGlobal(pos)))
        else:
            QTest.mouseClick(under, button or Qt.LeftButton, Qt.NoModifier, under.mapFromGlobal(w.mapToGlobal(pos)))
        self.wait_ms()
        return w

    def hover(self, target):
        from PySide6.QtTest import QTest
        w = self.find(target)
        self._scroll_into_view(w)
        pos = self._centre(w)
        under = self._check_hit(w, pos)
        QTest.mouseMove(under, under.mapFromGlobal(w.mapToGlobal(pos)))
        self.wait_ms(80)

    def click_step(self, step):
        """The step tabs of the tool bar: Geometry, Setup, Mesh, Solve, Results."""
        from PySide6.QtWidgets import QToolButton
        w = self.find(step, cls=QToolButton)
        self.click(w, note=f"click the step tab '{step}'")
        self.wait_ms(300)
        return w

    def toggle(self, target, on=True):
        """Check or uncheck a check box / toggle button by clicking it only when it is not in that state already."""
        w = self.find(target)
        if w.isChecked() != on:
            self.click(w, note=f"click '{self._describe(w)}' to turn it {'on' if on else 'off'}")
        return w

    def menu(self, *path):
        """Open a menu of the menu bar and click through the items: menu('File', 'Import 3D model')."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QMenu
        mb = self.win.menuBar()
        top = path[0].replace("&", "").lower()
        act = next((a for a in mb.actions() if a.text().replace("&", "").lower().startswith(top)), None)
        if act is None:
            raise UIError(f"no menu '{path[0]}'")
        c = mb.actionGeometry(act).center()
        self.log(f"click the menu '{path[0]}'")
        QTest.mouseMove(mb, c)
        self.wait_ms(30)
        QTest.mouseClick(mb, Qt.LeftButton, Qt.NoModifier, c)
        self.wait_ms(200)
        for i, name in enumerate(path[1:]):
            m = QApplication.activePopupWidget()
            if not isinstance(m, QMenu):
                raise UIError(f"the menu '{path[i]}' did not open")
            want = name.replace("&", "").replace("…", "").lower()
            it = next((a for a in m.actions() if not a.isSeparator() and want in a.text().replace("&", "").replace("…", "").lower()), None)
            if it is None:
                raise UIError(f"no menu item '{name}' (items: {[a.text() for a in m.actions()]})")
            if not it.isEnabled():
                raise UIError(f"the menu item '{name}' is disabled")
            self.log(f"click the menu item '{name}'")
            c = m.actionGeometry(it).center()
            QTest.mouseMove(m, c)
            self.wait_ms(60)
            QTest.mouseClick(m, Qt.LeftButton, Qt.NoModifier, c)
            self.wait_ms(250)

    # ------------------------------------------------------------------ the keyboard
    def type_into(self, target, text, enter=True, label=None, below=False, cls=None):
        """Click the text box (or spin box), select all, type the text key by key, press Enter (a person then tabs or presses Enter)."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QAbstractSpinBox, QLineEdit
        w = self.field_near_label(label, cls=cls, below=below) if label else self.find(target, cls=cls)
        nm = label or self._describe(w)
        self.log(f"type {text} into '{nm}'")
        edit = w.lineEdit() if isinstance(w, QAbstractSpinBox) else w
        if not isinstance(edit, QLineEdit) and not isinstance(w, QLineEdit):
            raise UIError(f"'{nm}' is not a text box")
        w, pos, _ = self._aim(w, refind=lambda: self.find(target, cls=cls) if not label else self.field_near_label(label, cls=cls, below=below))
        edit = w.lineEdit() if isinstance(w, QAbstractSpinBox) else w
        QTest.mouseMove(w, pos)
        QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, pos)
        self.wait_ms(30)
        QTest.keyClick(edit, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(edit, str(text))
        self.wait_ms(30)
        QTest.keyClick(edit, Qt.Key_Return if enter else Qt.Key_Tab)
        self.wait_ms(200)
        return w

    def choose(self, target, item, label=None, below=False):
        """Click a combo box, then click the item in the list that drops down."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QComboBox
        w = self.field_near_label(label, cls=QComboBox, below=below) if label else self.find(target, cls=QComboBox)
        nm = label or self._describe(w)
        idx = w.findText(str(item))
        if idx < 0:
            idx = next((i for i in range(w.count()) if str(item).lower() in w.itemText(i).lower()), -1)
        if idx < 0:
            raise UIError(f"'{nm}' has no item '{item}'; its items: {[w.itemText(i) for i in range(w.count())]}")
        self.log(f"choose '{w.itemText(idx)}' in the box '{nm}'")
        for attempt in range(3):                      # (a click that arrives while the panel is being drawn again opens nothing: click again)
            w, pos, _ = self._aim(w, refind=lambda: self.find(target, cls=QComboBox) if not label else self.field_near_label(label, cls=QComboBox, below=below))
            QTest.mouseMove(w, pos)
            QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, pos)
            self.wait_ms(300)
            view = w.view()
            if view.isVisible():
                break
            self.wait_ms(400)
        else:
            raise UIError(f"'{nm}' did not open its list")
        view.scrollTo(view.model().index(idx, 0))
        self.wait_ms(80)
        rc = view.visualRect(view.model().index(idx, 0))
        QTest.mouseMove(view.viewport(), rc.center())
        self.wait_ms(40)
        QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, rc.center())
        self.wait_ms(250)
        try:
            if view.isVisible():
                QTest.keyClick(view, Qt.Key_Return)
                self.wait_ms(150)
        except RuntimeError:                       # (the choice rebuilt the panel and the list went with it: it was chosen)
            pass
        return w

    def key(self, key_name, target=None):
        """A single key press (e.g. 'Escape', 'Return', 'Tab') on the focused widget (or the given one)."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        w = self.find(target) if target else (QApplication.focusWidget() or self.win)
        self.log(f"press {key_name}")
        QTest.keyClick(w, getattr(Qt, f"Key_{key_name}"))
        self.wait_ms()

    def drag_slider(self, target, fraction):
        """Press on the slider's handle, move to the position (0..1 of the groove) and release."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider
        w = self.find(target, cls=QSlider)
        self._scroll_into_view(w)
        opt = QStyleOptionSlider()
        w.initStyleOption(opt)
        st = w.style()
        groove = st.subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderGroove, w)
        handle = st.subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, w)
        horiz = w.orientation() == Qt.Horizontal
        lo = (groove.left() + handle.width() / 2, groove.right() - handle.width() / 2) if horiz else (groove.top() + handle.height() / 2, groove.bottom() - handle.height() / 2)
        pos_to = lo[0] + (lo[1] - lo[0]) * (fraction if horiz else 1 - fraction)
        a = handle.center()
        b = QPoint(int(pos_to), a.y()) if horiz else QPoint(a.x(), int(pos_to))
        self.log(f"drag the slider {self._describe(w)} to {fraction * 100:.0f} %")
        QTest.mouseMove(w, a)
        QTest.mousePress(w, Qt.LeftButton, Qt.NoModifier, a)
        for i in range(1, 9):
            QTest.mouseMove(w, QPoint(int(a.x() + (b.x() - a.x()) * i / 8), int(a.y() + (b.y() - a.y()) * i / 8)))
            self.wait_ms(15)
        QTest.mouseRelease(w, Qt.LeftButton, Qt.NoModifier, b)
        self.wait_ms(200)

    # ------------------------------------------------------------------ the 3D view
    @property
    def view(self):
        return self.win.view

    def screen_of(self, point):
        """Where a 3D point (world coordinates) is on the 3D view's pixels: what a person reads off the picture."""
        x, y = self.view.world_to_screen(point)
        return int(round(x)), int(round(y))

    def click_3d(self, point=None, px=None, add=False, note=None):
        """Click the 3D view at the screen position of a 3D point (or at pixel px). add=True holds Ctrl (add to the selection)."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        x, y = px if px is not None else self.screen_of(point)
        iren = self.view.iren
        mod = Qt.ControlModifier if add else Qt.NoModifier
        self.log(note or f"click the 3D view at screen ({x}, {y})" + (" with Ctrl" if add else ""))
        QTest.mouseMove(iren, QPoint(x, y))
        self.wait_ms(40)
        QTest.mouseClick(iren, Qt.LeftButton, mod, QPoint(x, y))
        self.wait_ms(200)
        return x, y

    def face_screen_point(self, face_id, tries=7):
        """A screen position inside the face that the picture shows (a ray through it hits this face first), or None when the face is
        not visible from the current camera. The faces' centroids and boxes are read only to know where on the picture to look."""
        import itertools
        f = next(f for f in self.engine.project().faces() if f["id"] == face_id)
        lo, hi = f["bbox"][:3], f["bbox"][3:]
        c = f["centroid"]
        fr = [0.5, 0.25, 0.75, 0.1, 0.9, 0.4, 0.6]
        pts = [c] + [[lo[k] + (hi[k] - lo[k]) * u[k] for k in range(3)] for u in itertools.product(fr[:tries], repeat=3)]
        for p in pts:
            try:
                x, y = self.screen_of(p)
            except Exception:  # noqa: BLE001
                continue
            if not (2 <= x < self.view.iren.width() - 2 and 2 <= y < self.view.iren.height() - 2):
                continue
            if all((lambda h: bool(h) and h.get("kind") == "face" and h.get("face") == face_id)(self.view.pick_ray(*self.view.screen_ray(x + ox, y + oy)))
                   for ox, oy in ((0, 0), (-2, 0), (2, 0), (0, -2), (0, 2))):       # (a spot with some room round it: a sliver of a few pixels is missed by a hand)
                return x, y
        return None

    def click_face(self, face_id, add=False, name=None):
        """Click a face of the model in the 3D view. When it is on the far side the view buttons (Iso, X, Y, Z; again = the other side) are
        pressed, as a person turns the model, until the face can be clicked."""
        label = name or f"face {face_id}"
        for look in (None, "viewbar.iso", "viewbar.x", "viewbar.x", "viewbar.y", "viewbar.y", "viewbar.z", "viewbar.z"):
            if look:
                self.click(look, note=f"click the view button '{self._label(self.find(look)) or look}' to turn the model")
                self.wait_ms(300)
            pt = self.face_screen_point(face_id)
            if pt is not None:
                self.click_3d(px=pt, add=add, note=f"click the {label} in the 3D view" + (" with Ctrl held" if add else ""))
                return pt
        # (a small face: zoom in on it with the mouse wheel)
        for _ in range(4):
            f = next(f for f in self.engine.project().faces() if f["id"] == face_id)
            try:
                px = self.screen_of(f["centroid"])
            except Exception:  # noqa: BLE001
                break
            self.scroll_3d(2, px=px)
            pt = self.face_screen_point(face_id)
            if pt is not None:
                self.click_3d(px=pt, add=add, note=f"click the {label} in the 3D view" + (" with Ctrl held" if add else ""))
                return pt
        # (still hidden: turn the model with the mouse, as a person does, from the isometric view, until the face can be clicked)
        self.click("viewbar.iso", note="click the view button 'Iso'")
        iren = self.view.iren
        cx, cy = iren.width() // 2, iren.height() // 2
        for dx, dy in ((-160, 0), (-320, 0), (160, 0), (320, 0), (0, -120), (0, 120), (-200, -100), (200, -100), (-200, 100), (200, 100)):
            self.drag_3d((cx, cy + 60), (cx + dx, cy + 60 + dy), note=f"turn the model: drag the mouse in the 3D view by ({dx}, {dy}) pixels")
            self.wait_ms(300)
            pt = self.face_screen_point(face_id)
            if pt is not None:
                self.click_3d(px=pt, add=add, note=f"click the {label} in the 3D view" + (" with Ctrl held" if add else ""))
                return pt
            self.click("viewbar.iso", note="click the view button 'Iso'")
        raise UIError(f"the face {face_id} cannot be seen from the standard views or by turning the model")

    def click_surface_near(self, point, radius_px=60, step=2, note=None):
        """Click the drawn result at the spot closest to a 3D point (world coordinates): the picture may be drawn deformed, so the pixels around the
        point's screen position are searched for the hit that is nearest to it, as a person aims at the part of the picture they mean."""
        import numpy as np
        cx, cy = self.screen_of(point)
        pt = np.asarray(point, float)
        best = None
        for dy in range(-radius_px, radius_px + 1, step):
            for dx in range(-radius_px, radius_px + 1, step):
                x, y = cx + dx, cy + dy
                if not (2 <= x < self.view.iren.width() - 2 and 2 <= y < self.view.iren.height() - 2):
                    continue
                h = self.view.pick_ray(*self.view.screen_ray(x, y))
                if h and h.get("kind") == "surface":
                    d = float(np.linalg.norm(np.asarray(h["point"], float) - pt))
                    if best is None or d < best[0]:
                        best = (d, x, y)
        if best is None:
            raise UIError(f"no result surface near the screen position of {tuple(point)}")
        return self.click_3d(px=(best[1], best[2]), note=note or f"click the result in the 3D view at screen ({best[1]}, {best[2]})")

    def drag_3d(self, start_px, end_px, steps=10, note=None):
        """Press at start, move in steps, release at end (a handle, or the camera)."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        iren = self.view.iren
        a, b = start_px, end_px
        self.log(note or f"drag in the 3D view from {tuple(map(int, a))} to {tuple(map(int, b))}")
        QTest.mouseMove(iren, QPoint(int(a[0]), int(a[1])))
        self.wait_ms(40)
        QTest.mousePress(iren, Qt.LeftButton, Qt.NoModifier, QPoint(int(a[0]), int(a[1])))
        self.wait_ms(40)
        for i in range(1, steps + 1):
            QTest.mouseMove(iren, QPoint(int(a[0] + (b[0] - a[0]) * i / steps), int(a[1] + (b[1] - a[1]) * i / steps)))
            self.wait_ms(15)
        QTest.mouseRelease(iren, Qt.LeftButton, Qt.NoModifier, QPoint(int(b[0]), int(b[1])))
        self.wait_ms(200)

    def scroll_3d(self, clicks=1, px=None):
        """The mouse wheel over the 3D view (zoom)."""
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication
        iren = self.view.iren
        p = QPoint(*(px or (iren.width() // 2, iren.height() // 2)))
        self.log(f"turn the mouse wheel {clicks:+d} over the 3D view")
        ev = QWheelEvent(QPointF(p), QPointF(iren.mapToGlobal(p)), QPoint(0, 0), QPoint(0, 120 * clicks), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(iren, ev)
        self.wait_ms(200)

    # ------------------------------------------------------------------ pictures
    def shot(self, name, scale_width=1400, quality=82, folder=None):
        """A picture of the whole window (the 3D view put in) as a JPEG of limited size; returns its path."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage
        self.wait_ms(250)
        d = Path(folder) if folder else self.shots
        d.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp()) / "w.png"
        self.win.screenshot(str(tmp))
        img = QImage(str(tmp))
        if img.width() > scale_width:
            img = img.scaledToWidth(scale_width, Qt.SmoothTransformation)
        out = d / f"{name}.jpg"
        img.save(str(out), "JPG", quality)
        try:
            tmp.unlink()
            tmp.parent.rmdir()
        except OSError:
            pass
        self.log(f"(picture of the window saved: {out.name})")
        return out

    # ------------------------------------------------------------------ importing a CAD file through the native dialog
    def import_cad(self, path, menu=("File", "Import 3D model"), timeout=40.0):
        """File > Import 3D model... opens the operating system's file dialog. Native dialogs are not Qt widgets, so the name is put into the
        dialog's own file-name box and its Open button is pressed with Win32 messages from a helper thread; everything before (the click on the
        menu) and after is the same as a person's. On a system that is not Windows this is not possible and an error says so."""
        if sys.platform != "win32":
            raise UIError("the native file dialog can only be answered on Windows")
        path = str(Path(path).resolve())
        res: dict = {}
        stop = threading.Event()

        def answer():
            try:
                res["ok"] = _answer_native_dialog(path, os.getpid(), stop, timeout)
            except Exception as e:  # noqa: BLE001
                res["err"] = repr(e)
        th = threading.Thread(target=answer, daemon=True)
        th.start()
        self.log(f"(the file dialog opens) type the path {shown_path(path)} into the 'File name' box and press Open")
        try:
            self.menu(*menu)
        finally:
            stop.set()
            th.join(5)
        if not res.get("ok"):
            raise UIError(f"the native file dialog was not answered: {res.get('err') or 'no dialog found'}")
        self.wait_ms(500)

    def import_cad_in_panel(self, path, timeout=40.0):
        """The Geometry step's own 'Import CAD file' button (the same native dialog, answered as in import_cad)."""
        self.import_cad_button("geometry.import", path, timeout)

    def import_cad_button(self, target, path, timeout=40.0):
        if sys.platform != "win32":
            raise UIError("the native file dialog can only be answered on Windows")
        path = str(Path(path).resolve())
        res: dict = {}
        stop = threading.Event()

        def answer():
            try:
                res["ok"] = _answer_native_dialog(path, os.getpid(), stop, timeout)
            except Exception as e:  # noqa: BLE001
                res["err"] = repr(e)
        th = threading.Thread(target=answer, daemon=True)
        th.start()
        self.log(f"(the file dialog opens) type the path {shown_path(path)} into the 'File name' box and press Open")
        try:
            self.click(target)
        finally:
            stop.set()
            th.join(5)
        if not res.get("ok"):
            raise UIError(f"the native file dialog was not answered: {res.get('err') or 'no dialog found'}")
        self.wait_ms(500)


def _answer_native_dialog(path: str, pid: int, stop: threading.Event, timeout: float) -> bool:
    """Win32: find the open dialog of this process (class #32770), set its file-name edit box, press the Open button (id 1)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    WM_SETTEXT, BM_CLICK = 0x000C, 0x00F5
    EnumWindows = u.EnumWindows
    cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def own_dialogs():
        found = []

        def cb(h, _):
            p = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value == pid and u.IsWindowVisible(h):
                buf = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(h, buf, 64)
                if buf.value == "#32770":
                    found.append(h)
            return True
        EnumWindows(cb_t(cb), 0)
        return found

    def descendants(h):
        out = []

        def cb(c, _):
            out.append(c)
            return True
        u.EnumChildWindows(h, cb_t(cb), 0)
        return out

    def cls(h):
        b = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, b, 64)
        return b.value

    t_end = time.time() + timeout
    while time.time() < t_end and not stop.is_set():
        for dlg in own_dialogs():
            kids = descendants(dlg)
            edits = [c for c in kids if cls(c) == "Edit" and u.IsWindowVisible(c)]
            if not edits:
                continue
            time.sleep(0.6)                                        # (let the dialog finish drawing)
            u.SendMessageW(edits[0], WM_SETTEXT, 0, ctypes.c_wchar_p(path))
            time.sleep(0.3)
            ok = u.GetDlgItem(dlg, 1)
            if not ok:
                continue
            u.SendMessageW(ok, BM_CLICK, 0, 0)
            return True
        time.sleep(0.2)
    return False
