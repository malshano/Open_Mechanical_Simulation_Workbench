"""A drop-down opens its whole list.

Qt shows at most 10 entries of a drop-down and hides the rest behind a scroll arrow (a half row at the bottom): to see the 11th you have to
find the arrow and hover over it or scroll. These lists are short (materials, condition types, settings), so every drop-down of the application
shows all its entries. Two things make that so:
  * the limit is raised when a drop-down is first shown (Qt keeps the list inside the screen, so only a list longer than the screen scrolls);
  * the style sheet makes the rows a pixel or two taller than the height Qt works the list out with, which cost a row at the bottom of any
    list, so an opened list is grown to the height its rows need (as far as the screen allows).

One application-wide rule, like wheelguard: no control has to ask for it."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QTimer
from PySide6.QtWidgets import QAbstractItemView, QApplication, QComboBox

MAX_VISIBLE = 100          # (entries; the screen height is the real limit)
CONTAINER = "QComboBoxPrivateContainer"


def fit_popup(container) -> None:
    """Grow the open list of a drop-down to hold all its rows, downwards (upwards when it was opened above the drop-down), inside the screen."""
    combo, view = container.parentWidget(), container.findChild(QAbstractItemView)
    if not isinstance(combo, QComboBox) or view is None or not container.isVisible() or combo.count() == 0:
        return
    extra = min(combo.count(), MAX_VISIBLE) * view.sizeHintForRow(0) + 2 * view.frameWidth() - view.height()
    if extra <= 0:
        return
    g = container.geometry()
    avail = (combo.screen() or QApplication.primaryScreen()).availableGeometry()
    height = min(g.height() + extra, avail.height())
    if g.bottom() <= combo.mapToGlobal(QPoint(0, 0)).y():          # (opened above the drop-down: keep its bottom edge where it is)
        top = g.bottom() + 1 - height
    else:
        top = g.top()
    top = max(avail.top(), min(top, avail.bottom() + 1 - height))
    container.setGeometry(g.x(), top, g.width(), height)


class Dropdowns(QObject):
    def eventFilter(self, obj, ev):  # noqa: N802
        t = ev.type()
        if t in (QEvent.Polish, QEvent.Show) and isinstance(obj, QComboBox) and obj.maxVisibleItems() != MAX_VISIBLE:
            obj.setMaxVisibleItems(MAX_VISIBLE)
        elif t == QEvent.Show and obj.metaObject().className() == CONTAINER:
            QTimer.singleShot(0, lambda c=obj: fit_popup(c))        # (after Qt has placed and filled the list)
        return False


def install(app: QApplication):
    if getattr(app, "_simwb_dropdowns", None) is None:
        app._simwb_dropdowns = Dropdowns(app)
        app.installEventFilter(app._simwb_dropdowns)
