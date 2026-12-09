"""The main window: menus (cases: new, open, recent, save, save as, export, import), the five steps, the outline, the 3D view and
the Claude assistant dock."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDockWidget, QFileDialog, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                               QStackedWidget, QStatusBar, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import __version__
from .. import project as P
from .. import studies
from .assistant import AssistantPanel, ChatBridge
from . import chrome, shell, theme
from .engine import Engine
from .home import HomePage
from .logdock import LogDock
from .ids import wid
from .panels import GeometryPanel, MeshPanel, ResultsPanel, SetupPanel, SolvePanel
from .viewport import Viewport
from .viewtools import KEYS

# the faces that make up the air box of a study (drawn translucent, with a toggle), and whether it is shown at first (the far field of
# a flow study is big: off; the enclosure of a cooling study is part of the model: on)
AIR_KINDS = {"cht_enclosure": ("enclosure",), "external_aero": ("farfield",)}
SEP_EXTRA = 10            # (px the two wider dividers take from the 3D view: taken from the side docks, so the view keeps the width it had)
MIN_VIEW_W = 560          # (px: the 3D view keeps at least this when the left column grows to fit its content)
STEPS = [("geometry", "Geometry"), ("setup", "Setup"), ("mesh", "Mesh"), ("solve", "Solve"), ("results", "Results")]


class _Shown:
    """Whether a control is offered at all (a flow study has an air box, a solid one does not)."""

    def __init__(self, widget):
        self.w, self.on = widget, False

    def setVisible(self, on: bool):
        self.on = bool(on)
        self.w.setVisible(self.on)

    def isVisible(self) -> bool:
        return self.on


def label_of(key: str) -> str:
    return dict(STEPS)[key]


class MainWindow(QMainWindow):
    def __init__(self, engine: Engine, bridge: ChatBridge):
        from . import safetext
        safetext.install()          # (before any label is made: names from a study's files are shown as text, never as markup that loads files)
        super().__init__()
        self.engine, self.bridge = engine, bridge
        self.step = "geometry"
        from PySide6.QtWidgets import QApplication
        from . import wheelguard
        wheelguard.install(QApplication.instance())     # (scrolling only scrolls: a control takes the wheel after it was clicked)
        from . import dropdowns
        dropdowns.install(QApplication.instance())      # (a drop-down opens its whole list: nothing to scroll to in a short one)
        self.setMinimumSize(1100, 700)
        self.view = wid(Viewport(), "view.canvas")
        wid(self.view.legend, "view.legend")
        self.home = wid(HomePage(), "home.page")
        self.center = QStackedWidget()
        self.center.addWidget(self.home)
        self.center.addWidget(self.view)
        self.setCentralWidget(self.center)
        self._dock_pref: dict = {}
        self._at_home = True
        self._geo_key = None
        self._fit_key = None
        self._mesh_camera = None                 # (the camera of the mesh view, kept while the model is zoomed to for picking faces)
        self._parts_focus = False                # (Fit goes to the parts: set while faces are picked on a model with a large air box)
        self.hidden_bodies: set = set()
        self.hidden_parts: set = set()           # parts (by name) of a flow study hidden in the 3D view

        # ---- the panels of the steps
        self.panels = {"geometry": GeometryPanel(engine), "setup": SetupPanel(engine), "mesh": MeshPanel(engine),
                       "solve": SolvePanel(engine), "results": ResultsPanel(engine)}
        for p in self.panels.values():
            p.bind(self)
        self.stack = QStackedWidget()
        for k, _ in STEPS:
            sc = QScrollArea()
            sc.setWidgetResizable(True)
            sc.setFrameShape(QScrollArea.NoFrame)
            sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)       # (panels wrap their text and fit the column; when the column is made
                                                                        # narrower than a row needs, the panel scrolls sideways: nothing is cut off)
            sc.setWidget(self.panels[k])
            self._keep_scroll(self.panels[k], sc)
            self.stack.addWidget(sc)
            self.panels[k].changed.connect(self.update_view)

        # ---- docks: outline + step panel on the left, assistant on the right, messages below
        self.tree = wid(QTreeWidget(), "outline.tree")
        self.tree.setHeaderHidden(True)
        # a long name is not cut with "..." or at the edge: the column is as wide as its longest row and the Outline scrolls sideways when the panel is narrower
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tree.setTextElideMode(Qt.ElideNone)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.tree.itemClicked.connect(self._tree_clicked)
        self.dock_tree = self._dock("Outline", self.tree, Qt.LeftDockWidgetArea, "outline")
        self.dock_panel = self._dock("Step", self.stack, Qt.LeftDockWidgetArea, "step")
        self.splitDockWidget(self.dock_tree, self.dock_panel, Qt.Vertical)
        from .outlinebar import OutlineBar
        self.outline_bar = OutlineBar(self, engine.settings)     # (a click on the Outline's title folds it: the step panel takes the column)
        self.assistant = AssistantPanel(bridge, settings=engine.settings)
        self.assistant.toolDone.connect(lambda *_: self.engine.changed.emit())
        self.dock_chat = self._dock("Claude assistant", self.assistant, Qt.RightDockWidgetArea, "assistant")
        self.logdock = LogDock()
        self.logdock.setObjectName("dock.log")
        self.logdock.toggleViewAction().setObjectName("dock.log.toggle")
        self.logdock.setFeatures(QDockWidget.DockWidgetMovable)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.logdock)
        self.setCorner(Qt.BottomLeftCorner, Qt.LeftDockWidgetArea)       # (the side panels keep their full height)
        self.setCorner(Qt.BottomRightCorner, Qt.RightDockWidgetArea)
        self.dock_log = self.logdock
        self.resizeDocks([self.logdock], [215], Qt.Vertical)
        self.resizeDocks([self.dock_tree, self.dock_panel], [300, 420], Qt.Vertical)
        self.resizeDocks([self.dock_tree, self.dock_chat], [440, 360], Qt.Horizontal)

        # ---- step bar, status bar
        tb = QToolBar("Steps")
        tb.setObjectName("toolbar.steps")
        tb.toggleViewAction().setObjectName("toolbar.steps.toggle")
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        self.addToolBar(Qt.TopToolBarArea, tb)
        grp = QActionGroup(self)
        self.step_actions = {}
        for i, (k, label) in enumerate(STEPS, 1):
            a = QAction(f"{i}  {label}", self)
            a.setObjectName(f"step.{k}")
            a.setCheckable(True)
            a.setChecked(k == self.step)
            a.setShortcut(QKeySequence(f"Alt+{i}"))
            a.triggered.connect(lambda _=False, k=k: self.go(k))
            grp.addAction(a)
            tb.addAction(a)
            self.step_actions[k] = a
        tb.addSeparator()
        self.chk_air = self.view.viewbar.air                  # (with the other view toggles, in the 3D view's own bar)
        self.chk_air.toggled.connect(self._air_toggled)
        self.act_air = _Shown(self.chk_air)
        self._air_pref: dict = {}
        chrome.install(self, tb)
        sb = shell.ToastStatusBar(self)
        self.setStatusBar(sb)
        self.lbl_saved = wid(QLabel(""), "status.saved")
        self.lbl_path = wid(QLabel(""), "status.path")
        self.progress = wid(QProgressBar(), "status.progress")
        self.progress.setFixedWidth(200)
        self.progress.setRange(0, 1000)
        self.progress.hide()
        sb.addWidget(self.lbl_path, 1)
        sb.addPermanentWidget(self.progress)
        sb.addPermanentWidget(self.lbl_saved)
        shell.install(self)               # (toasts, the job part of the status bar, Probe / section in the 3D view's bar, hover tip, hint bar)

        self._menus()
        self.home.newStudy.connect(lambda k: self._try(lambda: self.new_from_card(k)))
        self.home.exampleStudy.connect(lambda k, e: self._try(lambda: self.new_from_card(k, e)))
        self.home.openFolder.connect(lambda: self._try(self.open_folder))
        self.home.importFile.connect(lambda: self._try(self.import_zip))
        self.home.openRecent.connect(lambda p: self._try(lambda: self.engine.open_folder(p)))
        for d in (self.dock_tree, self.dock_panel, self.dock_chat, self.dock_log):   # (what the user chose to show while working on a study)
            self._dock_pref[d] = True
            d.visibilityChanged.connect(lambda vis, d=d: None if self._at_home else self._dock_pref.__setitem__(d, bool(vis)))
        self.show_home(True)
        engine.opened.connect(self._on_opened)
        engine.changed.connect(self._on_changed)
        engine.job.connect(self._on_job)
        engine.message.connect(lambda t, bad: self.toasts.error(t) if bad else self.statusBar().showMessage(t, 8000))
        engine.saved.connect(lambda t: self.lbl_saved.setText(f"Saved {t}"))
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._refresh_all)
        self._title()

    # ------------------------------------------------------------------ building
    @staticmethod
    def _keep_scroll(panel, scroll):
        """A panel draws itself again from scratch on every change, and what appears above the control you used (a new card, a notice that a
        job is running) pushes it down the screen: you have to scroll to find it again. Like a browser's scroll anchoring, the control you
        just used (the one with the keyboard focus; else the first one in view) is remembered and, once the new layout has settled, the
        panel is scrolled so that the same control is where it was on the screen."""
        from PySide6.QtWidgets import QApplication, QWidget
        orig = panel.refresh
        kinds = ("QPushButton", "QLabel", "QLineEdit", "QComboBox", "QCheckBox", "QRadioButton", "QSlider")

        def key_of(w):
            name = w.objectName()
            text = w.text() if hasattr(w, "text") and callable(w.text) else ""
            return (type(w).__name__, name if "." in name else "", "" if "." in name else str(text)[:60])

        def same(k):
            return [w for w in panel.findChildren(QWidget) if type(w).__name__ == k[0] and key_of(w) == k]

        def top_of(w, vp):
            from PySide6.QtCore import QPoint
            return w.mapTo(vp, QPoint(0, 0)).y()

        def refresh(st, _orig=orig, _scroll=scroll):
            bar, vp = _scroll.verticalScrollBar(), _scroll.viewport()
            keep, anchor = bar.value(), None
            if keep:
                w = QApplication.focusWidget()
                if w is None or not panel.isAncestorOf(w) or type(w).__name__ not in kinds or not w.isVisible():
                    vis = [x for x in panel.findChildren(QWidget) if type(x).__name__ in kinds and x.isVisible() and 0 <= top_of(x, vp) < vp.height()]
                    w = min(vis, key=lambda x: top_of(x, vp)) if vis else None
                if w is not None:
                    k = key_of(w)
                    same_old = same(k)
                    anchor = (k, same_old.index(w) if w in same_old else 0, top_of(w, vp))
            _orig(st)
            reveal = getattr(panel, "reveal", None)      # (a control the panel wants shown after this redraw, by its id: the card just added)
            if not keep and not reveal:
                return

            def settle(b=bar, v=keep, an=anchor):
                rv = getattr(panel, "reveal", None)
                if rv:
                    w = next((x for x in panel.findChildren(QWidget) if x.property("wid") == rv), None)
                    if w is not None:                     # (the new card, not the control used: anchoring that one pushes the card out of view)
                        _scroll.ensureWidgetVisible(w, 0, 140)
                        return
                if not v:
                    return
                if an is not None:
                    ws = same(an[0])
                    if ws:
                        w = ws[min(an[1], len(ws) - 1)]
                        b.setValue(b.value() + top_of(w, vp) - an[2])
                        return
                if b.value() != v and b.maximum() >= v:
                    b.setValue(v)
            for ms in (0, 40, 150, 400):
                QTimer.singleShot(ms, settle)
            if reveal:
                QTimer.singleShot(450, lambda: setattr(panel, "reveal", None) if getattr(panel, "reveal", None) == reveal else None)
        panel.refresh = refresh

    def _dock(self, title, widget, area, name=""):
        d = QDockWidget(title, self)
        d.setObjectName(f"dock.{name}" if name else title)
        d.toggleViewAction().setObjectName(f"dock.{name}.toggle" if name else f"{title}.toggle")
        d.setWidget(widget)
        d.setFeatures(QDockWidget.DockWidgetMovable)
        self.addDockWidget(area, d)
        return d

    def _menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")

        def act(menu, text, fn, shortcut=None, name=""):
            a = QAction(text, self)
            a.setObjectName(name)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(lambda _=False: self._try(fn))
            menu.addAction(a)
            return a
        self.act_new = act(f, "&New study (start screen)", self.new_study, QKeySequence.New, "file.new")
        self.act_importmodel = act(f, "Import &3D model…", self.import_model, "Ctrl+I", "file.import_model")
        self.act_importmodel.setToolTip("Import the CAD file (STEP, STL, OBJ) of the study's model")
        self.act_open = act(f, "&Open study folder…", self.open_folder, QKeySequence.Open, "file.open_folder")
        self.menu_workspace = f.addMenu("Open from the &workspace")
        self.menu_workspace.setObjectName("menu.workspace")
        self.menu_recent = f.addMenu("Open &recent")
        self.menu_recent.setObjectName("menu.recent")
        self.menu_workspace.aboutToShow.connect(self._fill_workspace)
        self.menu_recent.aboutToShow.connect(self._fill_recent)
        f.addSeparator()
        self.act_save = act(f, "&Save", self.save, QKeySequence.Save, "file.save")
        self.act_saveas = act(f, "Save &as…", self.save_as, "Ctrl+Shift+S", "file.save_as")
        f.addSeparator()
        self.act_export = act(f, "&Export study to one file…", self.export_zip, None, "file.export")
        self.act_import = act(f, "&Import study from a file…", self.import_zip, None, "file.import")
        f.addSeparator()
        self.act_close = act(f, "&Close study", self.engine.close_study, None, "file.close")
        act(f, "E&xit", self.close, "Ctrl+Q", "file.exit")
        v = mb.addMenu("&View")
        for name, key, k2 in (("Isometric", "iso", "iso"), ("Look along X (again: from the other side)", "+x", "x"),
                              ("Look along Y (again: from the other side)", "+y", "y"), ("Look along Z (again: from the other side)", "+z", "z")):
            a = QAction(name, self)
            a.setObjectName(f"view.{key}")
            a.setShortcut(QKeySequence(KEYS[k2]))
            a.triggered.connect(lambda _=False, k=k2: self.view.viewbar.look(k))
            v.addAction(a)
        a = QAction("Fit to window", self)
        a.setObjectName("view.fit")
        a.setShortcut("F")
        a.triggered.connect(lambda _=False: self.view.fit())
        v.addAction(a)
        v.addSeparator()
        for d in (self.dock_tree, self.dock_panel, self.dock_chat, self.dock_log):
            v.addAction(d.toggleViewAction())
        tm = v.addMenu("&Theme")
        tm.setObjectName("menu.theme")
        tm.menuAction().setObjectName("menu.theme.open")
        grp = QActionGroup(self)
        self.theme_actions = {}
        for key, label in (("system", "Follow the system"), ("dark", "Dark"), ("light", "Light")):
            a = QAction(label, self)
            a.setObjectName(f"theme.{key}")
            a.setCheckable(True)
            a.setChecked(theme.mode() == key)
            a.triggered.connect(lambda _=False, k=key: self.set_theme(k))
            grp.addAction(a)
            tm.addAction(a)
            self.theme_actions[key] = a
        theme.follow(self, lambda o, _m=None: o._on_theme())
        h = mb.addMenu("&Help")
        act(h, "&About", lambda: self.toasts.show(f"Mechanical Simulation Workbench {__version__} (desktop). Open source, GPLv3.", "info", 9),
            None, "help.about")
        self._gate()

    def _gate(self):
        on = bool(self.engine.pid)
        for a in (self.act_save, self.act_saveas, self.act_export, self.act_close, self.act_importmodel):
            a.setEnabled(on)

    def _try(self, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            self.toasts.error(f"Cannot do that: {e}")                      # (a notice, not a box that waits for a click)

    # ------------------------------------------------------------------ cases
    def _save_dir(self) -> str:
        return self.engine.settings.value("saveDir", "", type=str) or str(P.WORKSPACE)

    def new_study(self):
        """File > New study: back to the start screen, where the type of study is chosen (the open study is saved first)."""
        if self.engine.pid:
            self.engine.save()
        self.engine.close_study()

    def new_from_card(self, key: str, example: str = "", ask: bool = True):
        """A card of the start screen. First it asks where to save the study (its name and the folder; the last folder used at first), makes the
        study there and opens it on the Geometry step, where the 3D model is imported. A bundled example is imported for you. `ask=False`
        (the control API and scripts) makes the study at once in the folder last used, with the default name."""
        spec = studies.STUDIES[key]
        studies.require_available(key)                                       # (flutter: coming soon)
        from .. import examplesetup
        name = (f"{spec['label']} - {example.replace('.step', '').replace('_', ' ')}" if example else spec["label"])
        if example and examplesetup.preset(example):                         # a benchmark: named like it
            name = (examplesetup.preset(example)["title"]).replace("Benchmark: ", "Benchmark - ")

        def create(nm: str, folder: str):
            self.engine.settings.setValue("saveDir", folder)               # (the next study starts in the same folder)
            self.engine.new_study(nm, key, folder)
            if example:
                self.engine.import_step(str(P.EXAMPLES / example))
            else:
                self.go("geometry")

        if not ask:
            create(name, self._save_dir())
            return
        from .newstudy import NewStudyDialog
        d = NewStudyDialog(self, spec["label"], name, self._save_dir(), example)
        d.accepted.connect(lambda: self._try(lambda: create(*d.values())))
        self._new_study_dialog = d                                       # (kept: a dialog with no owner goes away at once)
        d.open()
        return d

    def import_model(self):
        """File > Import 3D model: the CAD chooser of the Geometry step (it replaces the model when there is one)."""
        if not self.engine.pid:
            raise ValueError("Create or open a study first (File > New study)")
        self.go("geometry")
        g = self.panels["geometry"]
        (g._import_replace if (self.engine.state()["geometry"].get("status") == "ready") else g._import)()

    def fit_to_screen(self, width: int | None = None, height: int | None = None):
        """Keep the whole window on the screen it is on: no bigger than the usable area (the taskbar excluded) and moved inside it. A fixed size
        left the bottom and the right edge of the window - the status bar, the chat box, the lower drop-downs of a panel - off a laptop screen."""
        from PySide6.QtGui import QGuiApplication
        scr = self.screen() or QGuiApplication.primaryScreen()
        if scr is None:
            return
        av = scr.availableGeometry()
        fr = self.frameGeometry()
        ex, ey = max(fr.width() - self.width(), 0), max(fr.height() - self.height(), 0)       # (the frame and title bar: known once shown)
        if not self.isVisible():
            ex, ey = ex or 16, ey or 40
        w = min(width or self.width(), av.width() - ex)
        h = min(height or self.height(), av.height() - ey)
        self.setMinimumSize(min(1100, w), min(700, h))                                          # (a small screen may be below the usual minimum)
        self.resize(w, h)
        x = min(max(self.x() if self.isVisible() else av.left() + (av.width() - w - ex) // 2, av.left()), av.right() - w - ex + 1)
        y = min(max(self.y() if self.isVisible() else av.top() + (av.height() - h - ey) // 2, av.top()), av.bottom() - h - ey + 1)
        self.move(x, y)

    def left_width(self) -> int:
        """The width of the left column (Outline and Step): about a quarter of the window, but wider - up to what the widest step panel asks for (and a
        gutter for its scroll bar) - when the window has the room, so no row is cut or scrolled at the start. It never takes more than a third of the
        window, and never what the 3D view needs (MIN_VIEW_W). The person can drag it."""
        w = self.width()
        need = max((p.minimumSizeHint().width() for p in self.panels.values()), default=0) + 26
        left, chat = self._base_widths()
        return max(left, min(need, w - chat - MIN_VIEW_W, int(w * 0.33)))

    def chat_width(self) -> int:
        return self._base_widths()[1]

    def _base_widths(self) -> tuple:
        """(left column, Claude dock) as first asked for: a quarter and a quarter of the window, less what the two dividers take from the 3D view
        more than the 1 px ones did (SEP_EXTRA). The Claude dock has a minimum width and cannot give all of its share: the left column gives the rest."""
        w = self.width()
        left0, chat0 = min(430, int(w * 0.27)), min(380, int(w * 0.25))
        cmin = self.dock_chat.minimumSizeHint().width()
        chat = max(chat0 - SEP_EXTRA // 2, cmin) if chat0 > cmin else chat0
        given = max(chat0, cmin) - max(chat, cmin) if chat0 > cmin else 0
        return left0 - (SEP_EXTRA - given), chat

    def default_layout(self):
        """Sizes the docks sensibly for the window: the 3D view gets the width, the step panel the height."""
        w, h = self.width(), self.height()
        self.resizeDocks([self.dock_tree, self.dock_chat], [self.left_width(), self.chat_width()], Qt.Horizontal)
        self.resizeDocks([self.dock_tree, self.dock_panel], [250, max(h - 250 - 190, 340)], Qt.Vertical)
        self.resizeDocks([self.logdock], [190 - SEP_EXTRA // 2], Qt.Vertical)      # (the divider above it is 5 px wider than it was)

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        if not getattr(self, "_laid_out", False):
            self._laid_out = True
            QTimer.singleShot(0, self.fit_to_screen)                  # (the frame is known now: the window is made to fit it)
            QTimer.singleShot(0, self.default_layout)
            h = self.windowHandle()
            if h is not None:
                h.screenChanged.connect(lambda *_: QTimer.singleShot(0, self.fit_to_screen))       # (moved to another, smaller screen)

    def show_home(self, on: bool):
        """The start screen while no study is open (the working docks and the step bar are put away), the study's views otherwise."""
        self._at_home = on
        docks = (self.dock_tree, self.dock_panel, self.dock_chat, self.dock_log)
        bar = self.findChild(QToolBar, "toolbar.steps")
        if on:
            for d in docks:
                d.hide()
            bar.hide()
            self.center.setCurrentWidget(self.home)
            self.home.set_recent(self.engine.recent())
            self.home.to_top()
        else:
            self.center.setCurrentWidget(self.view)
            QTimer.singleShot(0, self.default_layout)        # (the docks were put away: back to their sizes)
            bar.show()
            for d in docks:
                d.setVisible(self._dock_pref.get(d, True))

    def open_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Open a study folder (the one with project.json)", str(P.WORKSPACE))
        if d:
            self.engine.open_folder(d)

    def _fill_workspace(self):
        self.menu_workspace.clear()
        items = self.engine.workspace_list()
        for p in items[:30]:
            a = QAction(f"{p['name']}   ({p.get('study') or ''})", self)
            a.setObjectName(f"workspace.{p['id']}")
            a.triggered.connect(lambda _=False, pid=p["id"]: self._try(lambda: self.engine.open_id(pid)))
            self.menu_workspace.addAction(a)
        if not items:
            self.menu_workspace.addAction("(no studies yet)").setEnabled(False)

    def _fill_recent(self):
        self.menu_recent.clear()
        rec = self.engine.recent()
        for n, r in enumerate(rec):
            a = QAction(f"{r['name']}   —   {r['path']}", self)
            a.setObjectName(f"recent.{n}")
            a.triggered.connect(lambda _=False, p=r["path"]: self._try(lambda: self.engine.open_folder(p)))
            self.menu_recent.addAction(a)
        if rec:
            self.menu_recent.addSeparator()
            c = QAction("Clear the list", self)
            c.setObjectName("recent.clear")
            c.triggered.connect(self.engine.clear_recent)
            self.menu_recent.addAction(c)
        else:
            self.menu_recent.addAction("(nothing opened yet)").setEnabled(False)

    def save(self):
        t = self.engine.save()
        self.statusBar().showMessage(f"Saved at {t} in {self.engine.project().dir}", 6000)
        self.toasts.ok(f"Saved at {t}")

    def _ask_results(self) -> bool | None:
        b = QMessageBox(self)
        b.setWindowTitle("Include the results?")
        b.setText("Include the solver case, results and videos?\nWithout them the file is much smaller. The mesh stays.")
        yes = b.addButton("Include them", QMessageBox.AcceptRole)
        no = b.addButton("Leave them out", QMessageBox.DestructiveRole)
        b.addButton(QMessageBox.Cancel)
        b.exec()
        if b.clickedButton() is yes:
            return True
        if b.clickedButton() is no:
            return False
        return None

    def save_as(self):
        keep = self._ask_results()
        if keep is None:
            return
        d = QFileDialog.getExistingDirectory(self, "Folder to save a copy in", str(P.WORKSPACE))
        if not d:
            return
        cur = self.engine.state()["name"]
        name, ok = QInputDialog.getText(self, "Save as", "Name of the new study:", text=f"{cur} copy")
        if ok and name.strip():
            self.engine.settings.setValue("saveDir", d)       # (new studies go where the last copy went)
            self.engine.save_as(d, name.strip(), keep)

    def export_zip(self):
        keep = self._ask_results()
        if keep is None:
            return
        cur = self.engine.state()["name"]
        path, _ = QFileDialog.getSaveFileName(self, "Export the study to one file", str(Path.home() / f"{cur}.simwb.zip"), "Study file (*.zip)")
        if path:
            out = self.engine.export_zip(path, keep)
            self.statusBar().showMessage(f"Exported to {out}", 8000)

    def import_zip(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import a study file", "", "Study file (*.zip)")
        if path:
            self.engine.import_zip(path)

    # ------------------------------------------------------------------ events from the engine
    def _on_opened(self, pid: str):
        self.show_home(not pid)
        self._fit_left_pending = bool(pid)
        self.hidden_bodies = set()
        self.hidden_parts = set()
        self.view.set_hidden_bodies(set())
        self.logdock.load(pid)
        self.statusBar().clearMessage()
        self._geo_key = None
        mp = self.panels["mesh"]                 # (faces picked or looked at belong to the study that was open)
        mp.shown_faces = False
        mp.set_picking_part(False, redraw=False)
        mp.set_picking_faces(False, redraw=False)
        self._mesh_camera = None
        self.assistant.set_project(pid)
        self.shell.sync_jobs()
        self._gate()
        self._title()
        self.view.clear_overlay()
        if pid:
            st = self.engine.state()
            self.go("results" if st["solve"].get("status") == "done" else "mesh" if st["mesh"].get("status") == "ready"
                    else "geometry" if st["geometry"].get("status") != "ready" else "setup")
        else:
            self.view.set_geometry([])

    def _on_changed(self):
        self._refresh_timer.start(80)     # (bursts of changes make one redraw)

    def _on_job(self, ev: dict):
        self.panels["solve"].on_job(ev)
        self.logdock.on_job(ev)
        self.shell.job_event(ev)          # (progress, message and Cancel in the status bar; a toast when it finished or failed)

    def set_theme(self, choice: str):
        """Dark, light or the system's theme; remembered for the next start."""
        theme.apply(self.app_ref(), choice)
        self.engine.settings.setValue("theme", choice)

    def app_ref(self):
        from PySide6.QtWidgets import QApplication
        return QApplication.instance()

    def _on_theme(self):
        a = self.theme_actions.get(theme.mode())
        if a is not None and not a.isChecked():
            a.setChecked(True)
        if self.engine.pid:
            self._refresh_all()        # (some text carries its colours: tiles, the legend's hints)
        else:
            self.home.set_recent(self.engine.recent())

    def toggle_body(self, bid: int):
        """Hide or show one part in the 3D view (the eye of the web version)."""
        (self.hidden_bodies.discard if bid in self.hidden_bodies else self.hidden_bodies.add)(bid)
        self.view.set_hidden_bodies(self.hidden_bodies)
        self._refresh_all()

    def toggle_part(self, name: str):
        """Hide or show one part of a flow study in the 3D view (its faces are left out of the drawing)."""
        (self.hidden_parts.discard if name in self.hidden_parts else self.hidden_parts.add)(name)
        self._refresh_all()

    def _air_toggled(self, on: bool):
        if self.engine.pid:
            self._air_pref[self.engine.pid] = bool(on)
        self.view.set_air_visible(on)
        self.panels["results"].vis.air_changed(on)
        if self.step == "results":
            return               # (the result keeps the camera it has: the box is drawn round it, not fitted to)
        self.view.fit()          # (the box is far bigger than the part: fit the view to what is shown now)

    def _step_marks(self, st):
        """A mark on each step of the bar - done, needs attention, not yet - with the same thing in words as its tooltip."""
        if not st:
            marks = {k: ("", f"{label}") for k, label in STEPS}
        else:
            errs = [c for c in (st.get("checks") or []) if c.get("level") == "error"]
            geo, mesh, solved = st["geometry"].get("status") == "ready", st["mesh"].get("status") == "ready", st["solve"].get("status") == "done"
            setup_errs = [c for c in errs if c.get("step") in ("setup",)]
            warns = {}
            for c in (st.get("checks") or []):
                if c.get("level") == "warning":
                    warns[c.get("step")] = warns.get(c.get("step"), 0) + 1
            marks = {
                "geometry": ("✓", "Geometry: done") if geo else ("○", "Geometry: import a CAD file"),
                "setup": (("✓", "Setup: ready") if geo and not setup_errs else ("⚠", f"Setup: {len(setup_errs)} thing(s) missing") if geo else ("○", "Setup: needs the geometry")),
                "mesh": ("✓", "Mesh: done") if mesh else ("○", "Mesh: not generated yet"),
                "solve": ("✓", "Solve: done") if solved else ("○", "Solve: not run yet"),
                "results": ("✓", "Results: ready") if solved else ("○", "Results: run the simulation first"),
            }
        if st:
            for k in ("geometry", "setup", "mesh", "solve"):
                n = warns.get(k, 0)
                if n and marks[k][0] == "✓":
                    first = next((c.get("message") for c in (st.get("checks") or []) if c.get("level") == "warning" and c.get("step") == k), "")
                    marks[k] = ("⚠", f"{label_of(k)}: ready, {n} thing(s) to check. {first}")
        for i, (k, label) in enumerate(STEPS, 1):
            mark, tip = marks[k]
            a = self.step_actions[k]
            a.setText(f"{i}  {label}" + (f"  {mark}" if mark else ""))
            a.setToolTip(f"{tip or label} (Alt+{i})")
            a.setStatusTip(tip or label)

    def _refresh_all(self):
        st = self.engine.state() if self.engine.pid else None
        self._step_marks(st)
        self.act_air.setVisible(bool(st) and st["study"] in AIR_KINDS)
        self._title(st)
        self.logdock.show_checks(st.get("checks") if st else [])
        self._fill_tree(st)
        for p in self.panels.values():
            p.refresh(st)
        self.update_view()
        self.shell.sync(st, force=True)
        if st and getattr(self, "_fit_left_pending", False):          # (a study was just opened: its panels exist now, so their width is known)
            self._fit_left_pending = False
            QTimer.singleShot(200, self._widen_left)

    def _widen_left(self):
        """Once, after a study is opened: the left column grows to what its panels ask for (left_width). The default layout is worked out before
        the panels have their content, and at the window's first size, so on a real screen it left the column too narrow and cut the text. It
        only widens: a column the person already made wider stays as it is."""
        if self._at_home or not self.dock_panel.isVisible():
            return
        want = self.left_width()
        if self.dock_panel.width() < want:
            self.resizeDocks([self.dock_tree, self.dock_chat], [want, self.dock_chat.width()], Qt.Horizontal)

    # ------------------------------------------------------------------ steps
    def go(self, step: str):
        if step != self.step and self.panels.get(self.step) is not None:
            self.panels[self.step].left()
        self.step = step
        self.panels[step].shown()
        self.step_actions[step].setChecked(True)
        self.stack.setCurrentIndex([k for k, _ in STEPS].index(step))
        self.stack.currentWidget().verticalScrollBar().setValue(0)
        self.assistant.set_context(step)
        self._select_step_node()
        self.update_view()
        self.shell.sync()

    def _tree_clicked(self, item, _col=0):
        s = item.data(0, Qt.UserRole)
        if s:
            self.go(s)

    def _title(self, st=None):
        if self.engine.pid:
            st = st or self.engine.state()
            self.setWindowTitle(f"{st['name']} — Simulation Workbench")
            m, sv = st["mesh"], st["solve"].get("status", "none")
            cells = (m.get("stats") or {}).get("cells")
            self.lbl_path.setText(f"{st['name']}  ·  {st['study_spec']['label']}  ·  Mesh: {f'{cells:,} cells' if cells else m.get('status', 'none')}  ·  Solution: {sv}")
            self.lbl_path.setToolTip(str(st.get("path", "")))
        else:
            self.setWindowTitle("Simulation Workbench")
            self.lbl_path.setText("No study open: File > New study, or Open")

    def _patch_row(self, i: int, q: dict):
        """The Outline's row of a patch: its name and area, and Show, Edit and Remove (the same calls as the Setup step's card)."""
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QWidget
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        lab = QLabel(f"{q['name']} · {round(q['area_mm2'], 1):g} mm²" if q.get("found") else f"{q['name']} · not in the model")
        lab.setObjectName("muted")
        lab.setToolTip(f"{q['name']}: a patch on {q.get('on', 'a face')}")
        row.addWidget(lab, 1)
        for key, text, tip, fn in (("show", "Show", "Show the patch: select it in the 3D view", lambda: self._patch_do("show", q["name"])),
                                   ("edit", "Edit", "Edit the patch: its handles appear in the 3D view", lambda: self._patch_do("edit", q["name"])),
                                   ("remove", "Remove", "Remove the patch: the face is whole again", lambda: self._patch_do("remove", q["name"]))):
            b = wid(QToolButton(), f"outline.patch.{i}.{key}")
            b.setText(text)
            b.setToolTip(tip)
            b.setAccessibleName(f"{key.capitalize()} {q['name']}")
            b.setAutoRaise(True)
            b.setEnabled(bool(q.get("found")) or key != "show")
            b.clicked.connect(lambda _=False, fn=fn: fn())
            row.addWidget(b)
        return w

    def _patch_do(self, what: str, name: str):
        """Show, Edit or Remove a patch from the Outline: the Setup step takes over (it holds the patch's tools)."""
        self.go("setup")
        fp = self.panels["setup"].patches
        try:
            {"show": fp.show_patch, "edit": fp.edit_patch, "remove": fp.remove_patch}[what](name)
        except Exception as e:  # noqa: BLE001
            self.panels["setup"]._fail(e)

    def _fill_tree(self, st):
        self.tree.clear()
        if not st:
            return

        tk = theme.tokens()
        tone_col = {"ok": tk["ok_text"], "warn": tk["warn_text"], "bad": tk["bad_text"], "mute": tk["muted"]}

        def node(parent, text, step=None, tone=None, head=False, detail=False):
            it = QTreeWidgetItem(parent, [text])
            if step:
                it.setData(0, Qt.UserRole, step)
            if tone:                                     # (state: green done, amber to check, grey not yet; the mark in the text says it too)
                it.setForeground(0, QBrush(QColor(tone_col[tone])))
            elif detail:                                 # (the second line of an entry: quieter than the entry itself)
                it.setForeground(0, QBrush(QColor(tk["muted"])))
            if head:
                f = it.font(0)
                f.setBold(True)
                it.setFont(0, f)
            return it
        setup_checks = [c for c in (st.get("checks") or []) if c.get("step") == "setup"]
        missing = sum(1 for c in setup_checks if c.get("level") == "error")
        tocheck = sum(1 for c in setup_checks if c.get("level") == "warning")
        root = node(self.tree, f"{st['name']}", head=True)
        root.setExpanded(True)
        g = node(root, f"Geometry ({len(st['body_list'])} bod{'y' if len(st['body_list']) == 1 else 'ies'})", "geometry", head=True)
        for b in st["body_list"]:
            node(g, b["name"], "geometry", detail=True)
        for i, q in enumerate(st.get("patches") or []):        # (a patch is a face of its own: shown, edited or removed from here)
            it = node(g, "", "setup", detail=True)
            self.tree.setItemWidget(it, 0, self._patch_row(i, q))
        m = node(root, "Materials", "setup", head=True)
        for b in st["body_list"]:
            node(m, f"{b['name']} — {b.get('material_label') or b.get('material') or 'default'}", "setup", detail=True)
        s = node(root, "Supports & loads" + (f" — ⚠ {missing} missing" if missing else ""), "setup", tone="warn" if missing else None, head=True)
        if not st.get("bcs"):
            node(s, "none yet: the study's defaults apply" if st["study"] in AIR_KINDS else "none yet", "setup", detail=True)
        for b in st.get("bcs") or []:
            n = len(b.get("faces") or [])
            node(s, f"{b['name']} — {b['type'].replace('_', ' ')}" + (f" · {n} face{'s' if n != 1 else ''}" if n else " · no faces yet"), "setup",
                 tone=None if n else "warn", detail=bool(n))
        ms = st["mesh"]
        node(root, (f"✓ Mesh — {ms['stats']['cells']:,} cells" if ms.get("stats") and ms.get("status") == "ready"
                    else f"⚠ Mesh — {ms['stats']['cells']:,} cells (out of date)" if ms.get("stats") and ms.get("status") == "stale" else "○ Mesh — none"),
             "mesh", tone="ok" if ms.get("status") == "ready" else "warn" if ms.get("status") == "stale" else "mute", head=True)
        sv = st["solve"].get("status", "none")
        node(root, f"{'✓' if sv == 'done' else '⚠' if sv in ('stale', 'failed') else '○'} Solution — {sv}", "solve",
             tone="ok" if sv == "done" else "warn" if sv in ("stale", "failed") else "mute", head=True)
        done = st["solve"].get("status") == "done"
        r = node(root, "Results" if done else "Results — run the simulation first", "results", tone=None if done else "mute", head=done)
        if done:
            try:
                for f in self.engine.result_fields():
                    node(r, f"{f['name']} ({f['unit']})", "results", detail=True)
            except Exception:  # noqa: BLE001
                pass
        self.tree.expandAll()
        self._select_step_node()

    def _select_step_node(self):
        """The row of the step being worked on is the selected one (programmatic: it does not change the step)."""
        root = self.tree.topLevelItem(0)
        if root is None:
            return
        self.tree.blockSignals(True)
        try:
            for i in range(root.childCount()):
                it = root.child(i)
                if it.data(0, Qt.UserRole) == self.step and not (self.step == "setup" and it.text(0).startswith("Supports")):
                    self.tree.setCurrentItem(it)
                    break
            else:
                self.tree.setCurrentItem(None)
        finally:
            self.tree.blockSignals(False)
        self.tree.verticalScrollBar().setValue(0)                  # (the root first; then just enough to keep the current row in view)
        if self.tree.currentItem() is not None:
            self.tree.scrollToItem(self.tree.currentItem(), QAbstractItemView.EnsureVisible)

    # ------------------------------------------------------------------ the 3D view
    def _fit_once(self, key, look=None):
        """Fit the camera to what is drawn the first time a view (study, step) is shown, not on every change. look: a view
        direction name (+x, +y, +z) to turn to, for a cut that should be seen straight on."""
        saved, self._mesh_camera = self._mesh_camera, None
        if key != self._fit_key:
            self._fit_key = key
            self.view.set_view(look) if look else self.view.fit()
        elif saved and saved[0] == self.engine.pid and self.step == "mesh":       # (back from the model: the mesh as it was looked at)
            c = saved[1]
            self.view.set_camera(c["position"], c["focal_point"], c["view_up"])
            self.view._autofit = saved[2]

    def _zoom_to_model(self):
        """The model took the place of the mesh so that faces can be picked. The camera stays, unless the parts would be too small to click (the mesh
        of a flow study fills the whole air box): then it zooms to them, and the camera of the mesh is kept for the way back."""
        v = self.view
        v.set_focus(None)
        box = v.model_box()
        if box is None or not v.looks_small(box):
            return
        self._mesh_camera = (self.engine.pid, v.camera(), v._autofit)
        v.fit_box(box)

    def _focus_parts(self):
        """While faces are picked on the model: if the parts are small in their air box (a cooling duct, a flow domain), Fit and the view
        buttons go to the parts, so that their faces can still be clicked."""
        v = self.view
        box, whole = v.model_box(), v.whole_box()
        if box is None or whole is None:
            return
        lo, hi = np.array(box[:3]), np.array(box[3:])
        size = float(np.linalg.norm(hi - lo))
        if size < 0.5 * float(np.linalg.norm(np.subtract(whole[3:], whole[:3]))):
            pad = 0.15 * size                           # (room round them: the near corners of a box are wider than its outline)
            v.set_focus([*(lo - pad).tolist(), *(hi + pad).tolist()])
            self._parts_focus = True

    def update_view(self):
        if not self.engine.pid:
            return
        st = self.engine.state()
        try:
            model = self.step == "mesh" and self.panels["mesh"].model_wanted()        # (faces are picked on the CAD model, not on the mesh)
            covered = model and self.view.overlay_info.get("kind") not in (None, "none")      # (a mesh or the planned sizes are drawn right now)
            if self._parts_focus and not model:
                self._parts_focus = False
                self.view.set_focus(None)
            if self.step == "mesh" and not model and self.panels["mesh"].sizes.active() and self._draw_size_preview():
                return                                  # (the cell sizes the mesher would use: no mesh needed)
            if self.step == "mesh" and not model and st["mesh"].get("status") in ("ready", "stale"):
                axis, frac, color, poor = self.panels["mesh"].request()
                band = self.panels["mesh"].mv.request() if poor is None else None
                if band is not None:                # only the cells of a clicked histogram bar or budget band, on the model
                    p = self.engine.mesh_payload(None, 0.0, color, None, band)
                    self.view.show_geometry(False)
                    self.panels["mesh"].mv.set_shown(p.get("n_cells_in_band"))
                    self.view.show_surface(p, name=p.get("label") or "Cell size", unit=p.get("unit") or "-", edges=True, vrange=p.get("range"), deform=0)
                    self._fit_once((self.engine.pid, "mesh", "band"))
                    return
                p = self.engine.mesh_payload(axis, frac, color, poor, cut_style=self.panels["mesh"].cut_style)
                self.view.show_geometry(False)
                if poor is not None:                # only the cells below the threshold, on the model
                    self.view.show_surface(p, name="Cell quality (poorest cells)", unit="-", edges=True, fixed_quality=True, vrange=(0, poor), deform=0)
                    n = p.get("n_poor", 0)
                    self.panels["mesh"].poor_info.setText(f"{n:,} cells below {poor:g}" + (f", the worst {p['worst']['quality']:.2f}" if p.get("worst") else " (none)"))
                    self._fit_once((self.engine.pid, "mesh", "poor", poor))
                    return
                self.view.set_focus(self.panels["mesh"].layers_focus() if color == "layers" else None)    # (the layers are looked at close to the edge of the object)
                self.view.show_surface(p, name={"region": "Region", "layers": "Wall layers"}.get(color) or p.get("label") or "Cell quality",
                                       unit=p.get("unit") or "-", edges=True, fixed_quality=color == "quality",
                                       vrange=(0, 1) if color == "quality" else p.get("range"), deform=0)
                self._fit_once((self.engine.pid, "mesh", axis, color == "layers"), f"+{axis}" if axis else None)
                self._draw_error = None
                return
            if self.step == "results" and st["solve"].get("status") in ("done", "stale"):
                r = self.panels["results"].request()
                names = [f["name"] for f in self.engine.result_fields()]
                if names and r["field"] not in names:         # (the field of the study opened before this one: draw this study's first;
                    r = {**r, "field": names[0]}               #  the panel's own list follows when it refreshes)
                if r["field"]:
                    show = r.get("show") or {}
                    self.view.air_over_results = bool(show)
                    if show:
                        self._air_for_results(st)
                    p = self.engine.result_surface(r["field"], time_index=r.get("time", -1), section=r.get("section"), hide=r.get("hide"),
                                                   groups=show.get("groups"))
                    info = next((f for f in self.panels["results"].fields if f["name"] == r["field"]), {})
                    flow = st["study"] in AIR_KINDS
                    if flow and r.get("flow") and (any(r["flow"][k]["on"] for k in ("iso", "volume", "vectors", "streams")) or r["flow"].get("planes")):
                        self.view.show_geometry(False)    # (the CAD model must not stay drawn beside the object of the result: a turning propeller showed twice)
                        self._draw_flow_tools(r, info)
                        self._mark_mirror()
                        return
                    rng = r["range"]
                    if rng is None and st["study"] == "topology_optimization" and r["field"] == "Density":
                        rng = (0.0, 1.0)              # (0 is empty and 1 is solid, whatever part of the range is shown)
                    if rng is None and flow and info.get("p99", 0) > info.get("p01", 0):   # (the extremes of a flow sit at one wall point: the colours use the range of nearly all of it)
                        rng = (info["p01"], info["p99"])
                    self.view.show_geometry(False)
                    self.view.show_surface(p, name=r["field"], unit=info.get("unit", ""), cmap=r["cmap"], reverse=r["reverse"],
                                           bands=r["bands"], edges=r["edges"], deform=r["deform"], animate=r["animate"], vrange=rng,
                                           contours=r.get("contours"), opacity=r.get("opacity", 1.0), outline=r.get("outline", False))
                    sec = r.get("section")
                    self.view.set_focus(self.engine.flow_focus(sec) if sec and flow else None)
                    mir = bool(self.engine.mirror_planes())
                    if sec and st["study"] in AIR_KINDS:      # a flow cut open: seen straight on, from the side that is kept
                        self._fit_once((self.engine.pid, "results", sec[0], mir), f"+{sec[0]}")
                    else:
                        self._fit_once((self.engine.pid, "results", mir), "iso" if flow else None)
                    self._mark_mirror()
                    self.panels["results"].draw_marks()
                    return
            self.view.air_over_results = False
            if self.step == "solve" and st["study"] == "topology_optimization":
                p = self.engine.topopt_live_payload()
                if not p and st["solve"].get("status") == "done":      # (a study opened again: the saved shape)
                    try:
                        p = self.engine.result_surface("Density")
                    except Exception:  # noqa: BLE001
                        p = None
                if p:                             # (the shape found so far, drawn again every second or so while the run goes on)
                    self.view.show_geometry(False)
                    self.view.show_surface(p, name="Density", unit="", cmap="viridis", vrange=(0.0, 1.0))
                    self._fit_once((self.engine.pid, "solve-topopt"))
                    return
            self.view.clear_overlay()
            try:                                  # (the geometry is rebuilt in place by a turn, a move or a CAD edit: the file it is drawn from changes)
                built = (self.engine.project().geo_dir / "faces.json").stat().st_mtime_ns
            except OSError:
                built = 0
            key = (self.engine.pid, st["geometry"].get("status"), st["geometry"].get("updated"), built, tuple(sorted(self.hidden_parts)))
            if key != self._geo_key:
                self._geo_key = key
                kinds = AIR_KINDS.get(st["study"], ())
                on = self._air_pref.get(self.engine.pid, st["study"] == "cht_enclosure")
                faces = self.engine.project().faces() if st["geometry"].get("status") == "ready" else []
                if self.hidden_parts:
                    faces = [f for f in faces if f.get("part") not in self.hidden_parts]
                self.view.set_geometry(faces, kinds, on)
                self.chk_air.blockSignals(True)
                self.chk_air.setChecked(on)
                self.chk_air.blockSignals(False)
                self.view.show_geometry(True)       # (shown first: the camera is fitted to what is visible)
                if not covered:
                    self.view.set_view("iso")
            self.view.show_geometry(True)
            if covered:
                self._zoom_to_model()
            if model and self.panels["mesh"].model_covered():
                self._focus_parts()
            self.panels[self.step].draw_marks()
        except Exception as e:  # noqa: BLE001
            self._draw_failed(e)

    def _draw_failed(self, e: Exception):
        """The 3D view could not draw what the step shows (the mesh, a result): say so where it is seen (a notice, once for each cause), and show the
        model instead of leaving an empty or half-changed view. The old message was a ten-second line in the status bar, easy to miss."""
        what = "the mesh" if self.step == "mesh" else "this view"
        text = f"Cannot draw {what}: {e}"
        if text != getattr(self, "_draw_error", None):
            self._draw_error = text
            self.toasts.error(text)
        try:
            self.view.clear_overlay()
            self.view.show_geometry(True)
        except Exception:  # noqa: BLE001 - the view itself is the problem: nothing more to do
            pass

    def _draw_size_preview(self) -> bool:
        """The planned cell sizes (simwb/sizefield.py) on the walls and in the open cut; False when there is none to draw (the view then shows what it did)."""
        import numpy as np

        from .. import sizefield
        pn = self.panels["mesh"]
        try:
            d = sizefield.combined(self.engine.project().size_preview(pn.axis or None, pn.frac))
        except Exception as e:  # noqa: BLE001
            self.statusBar().showMessage(f"No size preview: {e}", 8000)
            return False
        if not d.get("n_tris"):
            return False
        self.view.show_geometry(False)
        bb = np.asarray(self.engine.project().data["geometry"]["info"]["parts_bbox"], float)
        pad = float((bb[3:] - bb[:3]).max())
        self.view.set_focus([*(bb[:3] - pad), *(bb[3:] + pad)] if pn.axis else None)      # (a cut through a domain many body lengths wide: the camera fits to the body and the air close to it)
        self.view.show_surface(d, name="Planned cell size", unit="mm", edges=False, vrange=d["range"], deform=0)
        self._fit_once((self.engine.pid, "mesh", "plan", pn.axis), f"+{pn.axis}" if pn.axis else None)
        pn.draw_marks()
        return True

    def _air_for_results(self, st):
        """The Air box switch works on the Results step too (it is also a tick box of the list there): make sure the box is built, and show it or not."""
        from .. import mirrorview
        v = self.view
        planes = self.engine.mirror_planes()
        key = repr(planes) if planes else None            # (the air box is the whole one when the result is drawn whole: its images, without the cut)
        if (not v.air_actors or v.air_mirror_key != key) and st["geometry"].get("status") == "ready":
            on = self._air_pref.get(self.engine.pid, False)
            faces = self.engine.project().faces()
            v.set_geometry(mirrorview.mirror_faces(faces, planes) if planes else faces, AIR_KINDS.get(st["study"], ()), on)
            v.air_mirror_key = key
            v.show_geometry(False)                     # (only the air box is wanted here: the result is the model)
            self._geo_key = None                       # (the other steps build their own drawing again)
            self.chk_air.blockSignals(True)
            self.chk_air.setChecked(on)
            self.chk_air.blockSignals(False)
        for a in v.air_actors:
            a.SetVisibility(self.chk_air.isChecked())

    def _draw_flow_tools(self, r: dict, info: dict):
        """The flow tools that are on (vortex surfaces, cloud, arrows, particle paths) over the object. With vortex surfaces the object takes the
        colour field of the surfaces; otherwise it is grey and the first tool names the colour bar."""
        from ..results import merge_payloads
        from . import flowdraw
        t = r["flow"]
        ti = r.get("time", -1)
        groups = (r.get("show") or {}).get("groups")
        L = self.engine.flow_layers(t, ti)
        ft = self.panels["results"].flow
        fields = {f["name"]: f for f in self.panels["results"].fields}
        tab = flowdraw.table(r["cmap"], r["reverse"], r["bands"])
        legend = None
        self.view.set_focus(None)
        if "iso" in L:
            cf = t["iso"]["color"] if t["iso"]["color"] in fields else r["field"]
            f = fields.get(cf, {})
            polished, sm = self.engine.smooth_iso(L["iso"], t["iso"].get("surface_smooth", 0))     # (a display filter: the data is not changed)
            surf = self.engine.mirror_surface(merge_payloads(polished, self.engine.flow_object(cf, ti, groups=groups, mirror=False)))     # (smoothed and merged, then mirrored: the smoothing does not cross the plane)
            rng = (f["p01"], f["p99"]) if f.get("p99", 0) > f.get("p01", 0) else None
            self.view.show_surface(surf, name=f"Vortex surfaces{' (smoothed)' if sm['passes'] else ''}, coloured by {cf}", unit=f.get("unit", ""),
                                   cmap=r["cmap"], reverse=r["reverse"], bands=r["bands"], vrange=rng, smooth_shading=bool(sm["passes"]))
            self.view.overlay_info["iso_smoothing"] = sm
            ft.show_smoothing(sm, L["iso"].get("n_tris", 0))
            legend = True
        else:
            one = L.get("planes", [])
            mode = t.get("plane_model", "ghost")
            cut = None
            if one and mode == "cut":        # (only on request: a plane never clips the model by itself - Fixes #60)
                cut = ("xyz".index(one[0]["axis"]), one[0]["pos"])
            # (the model is whole; with a plane it is drawn see-through, so the part of the plane behind its near half still shows)
            ghost = 0.35 if one and mode == "ghost" else 1.0
            self.view.show_surface(self.engine.flow_object(r["field"], ti, cut=cut, groups=groups), name="Object", unit="", edges=r["edges"], solid=(0.66, 0.70, 0.76),
                                   opacity=ghost)
        if "volume" in L:
            f = fields.get(t["volume"]["field"], {})
            win = t["volume"].get("range") or flowdraw.volume_window(L["volume"], t["volume"]["field"], L["free_stream"])
            ft.show_range("volume", *win)
            for vol in [L["volume"]] + list(L.get("volume_mirrors") or []):
                flowdraw.add_volume(self.view, vol, tab, win, t["volume"]["density"], t["volume"]["style"])
            if L.get("volume_skipped"):
                self.statusBar().showMessage(f"The cloud shows the solved part and its mirror images across planes normal to an axis. {L['volume_skipped']} image(s) across a slanted plane are not drawn.", 8000)
            if not legend:
                self.view.legend.set_scalar(t["volume"]["field"], f.get("unit", ""), win[0], win[1], tab, log=bool(L["volume"].get("log")))
                legend = True
        n_lines = 0
        for k, pl in enumerate(L.get("planes", [])):
            f = fields.get(pl["field"], {})
            lo, hi = pl.get("range") or ((f["p01"], f["p99"]) if f.get("p99", 0) > f.get("p01", 0) else (f.get("min", 0.0), f.get("max", 1.0)))
            ft.show_range(k, lo, hi)
            n_lines += flowdraw.add_plane(self.view, pl["payload"], tab, lo, hi, pl["opacity"], r.get("contours"))
            if not legend:
                self.view.legend.set_scalar(pl["field"], f.get("unit", ""), lo, hi, tab)
                legend = True
        if L.get("planes"):
            self.view.overlay_info["planes"] = [{"field": p["field"], "axis": p["axis"], "pos_m": p["pos"], "opacity": p["opacity"]} for p in L["planes"]]
            self.view.overlay_info["plane_contour_levels"] = n_lines
        self.panels["results"].flow.set_box(L.get("box"))
        if "vectors" in L and L["vectors"]["n"]:
            v = L["vectors"]
            vlo, vhi = t["vectors"].get("range") or (v["min"], v["max"])
            ft.show_range("vectors", vlo, vhi)
            flowdraw.add_arrows(self.view, v, tab, vlo, vhi, 1.2 * v["h"] / (v["p95"] or v["max"] or 1.0))
            if not legend:
                self.view.legend.set_scalar("Speed", v.get("unit", ""), vlo, vhi, tab)
                legend = True
        if "paths" in L:
            pth = L["paths"]
            plo, phi = t["streams"].get("range") or (pth["min"], pth["max"])
            ft.show_range("streams", plo, phi)
            flowdraw.add_paths(self.view, pth, tab, plo, phi, width=1.2 if t["streams"].get("animate") else 2.2)
            if getattr(self, "_dots", None) is not None:
                self._dots.stop()
                self._dots = None
            if t["streams"].get("animate"):
                self._dots = flowdraw.ParticleDots(self.view, pth, tab, plo, phi, t["streams"].get("speed", 1.0))
                self.view.overlay_info["particles"] = {"dots": len(self._dots.cnt), "animated": True}
            if not legend:
                self.view.legend.set_scalar("Speed", pth.get("unit", ""), plo, phi, tab)
                legend = True
        self.view.overlay_info["flow_tools"] = [k for k in ("planes", "iso", "volume", "vectors", "paths") if k in L]
        only_planes = L.get("planes") and not any(k in L for k in ("iso", "volume", "vectors", "paths"))
        if only_planes:                                   # planes alone: looked at straight on, close round the object at the first one
            first = L["planes"][0]
            self.view.set_focus(self.engine.flow_focus_at(first["axis"], first["pos"]))
            self._fit_once((self.engine.pid, "results", "plane", first["axis"], bool(self.engine.mirror_planes())), f"+{first['axis']}")
        else:
            self._fit_once((self.engine.pid, "results", "tools", bool(self.engine.mirror_planes())), "iso")
        self.view.render()
        self.panels["results"].draw_marks()

    def _mark_mirror(self):
        """After a result is drawn: when it is the whole model made of the solved part and its mirror images, say so in the legend and draw a faint outline of
        each symmetry plane (the solved part is on one side of it, its copy on the other)."""
        from . import mirrormarks
        info = self.engine.mirror_info()
        planes = self.engine.mirror_planes()
        mirrormarks.mark(self.view, planes)
        self.view.overlay_info["mirror_planes"] = info["planes"] if info["on"] else []
        self.view.render()

    # ------------------------------------------------------------------ pictures (for checking the look)
    def screenshot(self, path: str):
        """The whole window, with the 3D view put in (a widget grab leaves the GL surface out)."""
        img = self.grab().toImage()
        if self.view.isVisible():
            vp = self.view.image()
            p = QPainter(img)      # (a painter on a high-DPI image works in logical coordinates)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(QRect(self.view.iren.mapTo(self, QPoint(0, 0)), self.view.iren.size()), vp)
            p.end()
        img.save(path, "PNG")

    # ------------------------------------------------------------------ closing
    SHUTDOWN_GRACE_S = 10.0     # how long closing waits for the running work to stop before it goes on without it

    def closeEvent(self, e):  # noqa: N802
        """Closing the window (the X, Alt+F4, File > Quit, the Close button) ends the process within a few seconds: running jobs are
        stopped (a flow run is kept as far as it got and can be resumed), the study is saved, the assistant is shut down, the memory of
        the results is let go. If that takes more than a moment a "Closing" notice says so; nothing is left running unseen."""
        state = getattr(self, "_shutdown", None)
        if state == "done":
            super().closeEvent(e)
            return
        e.ignore()                       # (the window closes itself, once the work has stopped)
        if state == "closing":
            return
        running = chrome.running()
        if running and not self._confirm_close(len(running)):
            return
        self._begin_shutdown(running)

    def _confirm_close(self, n: int) -> bool:
        r = QMessageBox.question(self, "Close the workbench", f"{n} job(s) are still running and will be stopped. Close anyway?")
        return r == QMessageBox.Yes

    def _begin_shutdown(self, running):
        import threading
        import time

        self._shutdown = "closing"
        self._shutdown_t0 = time.time()
        self._shutdown_notice = None
        for j in running:
            P.JOBS.cancel(j.id)          # (kills the solver and its children; the job thread ends and marks the run interrupted)
        self._bridge_down = threading.Event()   # (the assistant's sessions are closed off the window's thread: each may take a few seconds)

        def bridge_down():
            try:
                self.bridge.shutdown()
            finally:
                self._bridge_down.set()

        if self.bridge.sessions:
            threading.Thread(target=bridge_down, daemon=True, name="simwb-bridge-down").start()
        else:                            # (no assistant session: nothing to wait for)
            bridge_down()
        self._shutdown_timer = QTimer(self)
        self._shutdown_timer.timeout.connect(self._shutdown_poll)
        self._shutdown_timer.start(100)
        QTimer.singleShot(0, self._shutdown_poll)    # (not inside the close event: closing the window again from there does nothing)

    def _shutdown_poll(self):
        import time

        if self._shutdown != "closing":
            return
        waited = time.time() - self._shutdown_t0
        busy = chrome.running() or not self._bridge_down.is_set()
        if busy and waited < self.SHUTDOWN_GRACE_S:
            if waited > 0.4 and self._shutdown_notice is None:      # (a quick close shows nothing)
                what = "stopping the running work" if chrome.running() else "closing the assistant"
                self._shutdown_notice = self.toasts.show(f"Closing: {what} ...", "info", 60)
                self.statusBar().showMessage("Closing the workbench ...")
                self.setWindowTitle("Closing ... - Simulation Workbench")
                self.setEnabled(False)
            return
        self._shutdown_timer.stop()
        self._shutdown = "finishing"
        self._finish_shutdown()

    def _finish_shutdown(self):
        import gc

        try:
            if self.engine.pid:
                self.engine.save()
        except Exception:  # noqa: BLE001 - closing must not be stopped by a save that fails (a read-only folder)
            pass
        finally:
            if getattr(self, "control", None) is not None:
                self.control.close()
            self.view.close()
            self._release_memory()
            self._shutdown = "done"
            self.close()
        gc.collect()

    def _release_memory(self):
        """Let go of what the open studies hold in memory (the results of a transient run are gigabytes) before the process ends."""
        try:
            self.engine.pid = None
            with P._LOCK:
                for pr in list(P._OPEN.values()):
                    pr._results = None
                P._OPEN.clear()
        except Exception:  # noqa: BLE001
            pass
