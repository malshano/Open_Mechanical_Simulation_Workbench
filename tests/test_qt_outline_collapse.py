"""A click on the Outline's title folds it to the title bar and the Step panel takes the whole left column; a second click brings it back."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from qt_support import ctl, from_thread  # noqa: F401
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


def _sizes(c):
    QTest.qWait(500)
    w = c.win
    return w.dock_tree.height(), w.dock_panel.height(), w.dock_panel.y()


def test_the_outline_folds_and_the_step_fills_the_column(ctl):
    c = ctl
    c.do("study.example", {"study": "static_structural"})
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    c.win.resize(1500, 900)
    c.win.default_layout()
    open_outline, open_step, open_y = _sizes(c)
    open_width = c.win.dock_panel.width()
    assert c.win.tree.height() > 100 and open_outline > 150
    bar = c.win.outline_bar
    assert "Fold" in bar.btn.toolTip() and bar.btn.text().startswith("▾")

    c.widget_do("outline.collapse", "click")                      # fold it
    shut_outline, shut_step, shut_y = _sizes(c)
    assert c.win.tree.height() == 0 and bar.collapsed and bar.btn.text().startswith("▸")
    assert shut_outline < 60                                       # (the title bar alone)
    assert shut_step >= open_step + open_outline - 60 and shut_y < open_y - 150      # (the Step panel took the freed height, from the top)
    assert c.engine.settings.value("outline_collapsed", False, type=bool) is True
    assert abs(c.win.dock_panel.width() - open_width) <= 6          # (the column keeps its width: it must not shrink to the title)

    c.widget_do("outline.collapse", "click")                      # and back
    back_outline, back_step, _ = _sizes(c)
    assert c.win.tree.height() > 100 and not bar.collapsed
    assert abs(back_outline - open_outline) <= 25 and abs(back_step - open_step) <= 25
    assert c.engine.settings.value("outline_collapsed", True, type=bool) is False


def test_a_folded_outline_stays_folded_when_the_layout_is_reset(ctl):
    c = ctl
    c.do("study.example", {"study": "static_structural"})
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    c.win.resize(1500, 900)
    c.widget_do("outline.collapse", "click")
    QTest.qWait(300)
    c.win.default_layout()
    outline, step, _ = _sizes(c)
    assert outline < 60 and step > 700


def _drag_divider(w, dx):
    from PySide6.QtCore import QPoint
    g = w.dock_panel.geometry()
    x, y = g.right() + 3, g.center().y()
    win = w.windowHandle()
    before = w.dock_panel.width()
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    for k in range(1, 9):
        QTest.mouseMove(win, QPoint(x + dx * k // 8, y))
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, QPoint(x + dx, y))
    QTest.qWait(300)
    return w.dock_panel.width() - before


def test_the_divider_still_drags_when_the_outline_is_folded(ctl):
    """On the real window a folded Outline (its content hidden) locked the whole left column: the divider did nothing, whichever way it was dragged."""
    c = ctl
    c.do("study.example", {"study": "static_structural"})
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    w = c.win
    w.resize(1500, 900)
    w.resizeDocks([w.dock_tree, w.dock_chat], [440, 360], Qt.Horizontal)
    QTest.qWait(400)
    c.widget_do("outline.collapse", "click")
    QTest.qWait(500)
    assert abs(w.dock_panel.width() - 440) <= 6                          # (folding does not shrink the column)
    assert _drag_divider(w, +60) >= 50                                   # wider
    assert _drag_divider(w, -80) <= -70                                  # and narrower
    c.widget_do("outline.collapse", "click")                              # unfolded: still draggable
    QTest.qWait(500)
    assert _drag_divider(w, +40) >= 30


def test_the_left_column_grows_to_its_content_once_a_study_is_open(ctl):
    """The default layout is worked out before the panels have content (and at the window's first size): on a real screen the column came out
    too narrow and cut the text. After a study opens the column is widened to what its panels ask for."""
    c = ctl
    w = c.win
    w.resize(1456, 843)
    c.do("study.example", {"study": "static_structural"})
    assert from_thread(c.app, lambda: c.wait_idle(300), 320)["idle"]
    QTest.qWait(1200)
    assert w.dock_panel.width() >= w.left_width() - 4
