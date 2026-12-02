"""A drop-down opens its whole list (no scrolling to the 11th entry), and a boundary condition just added is where the person can see it."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from qt_support import ctl, from_thread  # noqa: F401
from test_qt_setup import bracket, pick  # noqa: F401
from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QWidget

from simwb.qt import dropdowns


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_a_drop_down_opens_all_its_entries(mode):
    """With the application's own theme: its style sheet makes the rows taller than the height Qt works the list out with (a row was lost)."""
    from PySide6.QtWidgets import QVBoxLayout

    from simwb.qt import theme

    app = QApplication.instance() or QApplication([])
    theme.apply(app, mode)
    dropdowns.install(app)
    w, c = QWidget(), QComboBox()
    c.addItems([f"Material number {i}" for i in range(14)])
    QVBoxLayout(w).addWidget(c)
    w.resize(300, 120)
    w.show()
    app.processEvents()
    assert c.maxVisibleItems() >= 14
    c.showPopup()
    app.processEvents()
    app.processEvents()
    view = c.view()
    assert view.verticalScrollBar().maximum() == 0                      # (all 14 rows fit: nothing to scroll to)
    assert view.height() >= 14 * view.sizeHintForRow(0)
    c.hidePopup()
    w.close()


def _combo(c):
    return next(w for w in c.win.findChildren(QComboBox) if w.property("wid") == "setup.bc.add")


def _where(c, widget_id):
    vp = c.win.stack.currentWidget().viewport()
    w = next(x for x in c.win.findChildren(QWidget) if x.property("wid") == widget_id)
    return w.mapTo(vp, QPoint(0, 0)).y(), vp.height()


def test_the_condition_just_added_is_shown_not_pushed_out_of_view(bracket):
    """It was added above the drop-down used, and the panel kept the drop-down where it was: the new card slid up out of the window."""
    c = bracket
    c.win.resize(1400, 650)
    QTest.qWait(900)
    for n in range(4):
        scroller = c.win.stack.currentWidget()
        scroller.ensureWidgetVisible(_combo(c), 0, 100)
        pick(c, c.holes[:1] if n == 0 else c.front)
        scroller.ensureWidgetVisible(_combo(c), 0, 100)
        QTest.qWait(200)
        _combo(c).setFocus()
        _combo(c).setCurrentIndex(1 + n % 3)
        QTest.qWait(900)
        y, height = _where(c, f"setup.bc.{n}.name")
        assert 0 <= y < height - 30, f"the new condition {n + 1} is at y={y} of a {height} px view"
