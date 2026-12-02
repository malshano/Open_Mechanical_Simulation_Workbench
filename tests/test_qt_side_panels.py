"""The side panels (Outline, Step, Assistant, Output) can be resized, and what is in them fits or can be scrolled to, in every module."""
import json
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from qt_support import ctl, from_thread  # noqa: F401
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMainWindow, QStyle

from simwb.qt import theme

HERE = Path(__file__).resolve().parent
FONTS = Path("C:/Windows/Fonts")
BUDGET = 420          # px: no step panel, in any module or mode, may ask for more than this (the left column starts at 405-430)


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_the_dividers_between_the_panels_are_wide_enough_to_grab(mode):
    app = QApplication.instance() or QApplication([])
    theme.apply(app, mode)
    w = QMainWindow()
    w.ensurePolished()
    assert w.style().pixelMetric(QStyle.PM_DockWidgetSeparatorExtent, None, w) >= 5      # (it was 1 px)


def _open(c, study="heat_conduction"):
    c.do("study.example", {"study": study})
    assert from_thread(c.app, lambda: c.wait_idle(600), 620)["idle"]
    c.win.resize(1500, 900)
    c.win.default_layout()
    QTest.qWait(500)


def test_the_left_column_can_be_dragged_with_the_mouse(ctl):
    """A real drag on the divider (through the window, as a mouse does it): the column follows. The divider was 1 px wide and could hardly be hit."""
    c = ctl
    _open(c)
    w = c.win
    w.resizeDocks([w.dock_tree, w.dock_chat], [400, 360], Qt.Horizontal)
    QTest.qWait(400)
    before = w.dock_panel.width()
    g = w.dock_panel.geometry()
    x, y = g.right() + 3, g.center().y()                                       # (in the middle of the divider, right of the column)
    win = w.windowHandle()
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    QTest.mouseMove(win, QPoint(x + 40, y))
    QTest.mouseMove(win, QPoint(x + 80, y))
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, QPoint(x + 80, y))
    QTest.qWait(300)
    assert w.dock_panel.width() >= before + 60


def test_a_column_narrower_than_a_row_scrolls_sideways_instead_of_cutting_it(ctl):
    c = ctl
    _open(c)
    w = c.win
    w.go("geometry")
    w.resizeDocks([w.dock_tree, w.dock_chat], [260, 360], Qt.Horizontal)
    QTest.qWait(500)
    sa = w.stack.currentWidget()
    assert sa.viewport().width() < w.panels["geometry"].minimumSizeHint().width()
    assert sa.horizontalScrollBar().maximum() > 0 and sa.horizontalScrollBar().isVisibleTo(sa)       # (the rest is one scroll away: the bar is there)


def test_the_default_column_grows_to_its_content_but_leaves_the_3d_view_its_room(ctl):
    from simwb.qt.main_window import MIN_VIEW_W

    c = ctl
    _open(c)
    w = c.win
    for width in (1100, 1366, 1920):
        w.resize(width, 800)
        need = max(p.minimumSizeHint().width() for p in w.panels.values()) + 26
        base = w._base_widths()[0]
        left = w.left_width()
        assert left >= base and left <= max(base, int(width * 0.33))
        assert left == base or (left <= need and width - w.chat_width() - left >= MIN_VIEW_W)      # (wider than before only with room to spare)
    w.resize(1920, 900)
    assert w.left_width() >= min(max(p.minimumSizeHint().width() for p in w.panels.values()) + 26, int(1920 * 0.33))


@pytest.mark.skipif(not FONTS.is_dir(), reason="needs the Windows fonts (the offscreen platform has none of its own)")
def test_no_step_panel_asks_for_more_than_the_budget_in_any_module(tmp_path):
    """Measured with real fonts in a process of its own. A new control with a long fixed-width row fails here, in the module that has it."""
    env = dict(os.environ, QT_QPA_FONTDIR=str(FONTS), PROBE_OUT=str(tmp_path), SIMWB_AUTO_OPENFOAM="0",
               PROBE_STUDIES="static_structural,external_aero,cht_enclosure,topology_optimization")
    r = subprocess.run([sys.executable, "-m", "pytest", str(HERE / "panel_width_probe.py"), "-q", "-p", "no:cacheprovider", "-x"], cwd=HERE.parent,
                       env=env, capture_output=True, text=True, timeout=500)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    wide = []
    for f in sorted(tmp_path.glob("*.json")):
        for k, v in json.loads(f.read_text()).items():
            if not k.startswith("_") and v["panel_min"] > BUDGET:
                wide.append((f.stem, k, v["panel_min"], [t[:4] for t in v["top"][:3]]))
    assert len(list(tmp_path.glob("*.json"))) == 4 and not wide, f"panels wider than {BUDGET} px: {wide}"


def test_a_long_name_in_the_outline_is_reachable_not_cut(ctl):
    c = ctl
    _open(c)
    w = c.win
    c.engine.project().rename("Bracket for the camera gimbal of the long range survey drone, revision C, with the reinforced mounting lugs")
    c.engine.changed.emit()
    w.resizeDocks([w.dock_tree, w.dock_chat], [300, 360], Qt.Horizontal)
    QTest.qWait(700)
    bar = w.tree.horizontalScrollBar()
    assert bar.isVisible() and bar.maximum() > 0                          # (the Outline scrolls sideways to the end of the name)
