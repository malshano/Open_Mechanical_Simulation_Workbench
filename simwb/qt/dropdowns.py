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
    g = container.geometry()
    avail = (combo.screen() or QApplication.primaryScreen()).availableGeometry()
    # a drop-down is only as wide as its panel (see _narrow): the list is as wide as its longest entry needs, so no entry is cut off
    want_w = view.sizeHintForColumn(0) + 2 * view.frameWidth() + 24
    width = min(max(g.width(), want_w), avail.width())
    if extra <= 0 and width == g.width():
        return
    height = min(g.height() + max(extra, 0), avail.height())
    if g.bottom() <= combo.mapToGlobal(QPoint(0, 0)).y():          # (opened above the drop-down: keep its bottom edge where it is)
        top = g.bottom() + 1 - height
    else:
        top = g.top()
    top = max(avail.top(), min(top, avail.bottom() + 1 - height))
    left = max(avail.left(), min(g.x(), avail.right() + 1 - width))
    container.setGeometry(left, top, width, height)


def _narrow(combo: QComboBox) -> None:
    """A drop-down in a panel takes the width of its row, not of its longest entry (a long entry made the whole panel wider than its column)."""
    from .wheelguard import scroll_area_of

    if combo.sizeAdjustPolicy() != QComboBox.AdjustToMinimumContentsLengthWithIcon and scroll_area_of(combo) is not None:
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        if combo.minimumContentsLength() < 8:
            combo.setMinimumContentsLength(8)


class Dropdowns(QObject):
    def eventFilter(self, obj, ev):  # noqa: N802
        t = ev.type()
        if t in (QEvent.Polish, QEvent.Show) and isinstance(obj, QComboBox):
            if obj.maxVisibleItems() != MAX_VISIBLE:
                obj.setMaxVisibleItems(MAX_VISIBLE)
            _narrow(obj)
        elif t == QEvent.Show and obj.metaObject().className() == CONTAINER:
            QTimer.singleShot(0, lambda c=obj: fit_popup(c))        # (after Qt has placed and filled the list)
        return False


def install(app: QApplication):
    if getattr(app, "_simwb_dropdowns", None) is None:
        app._simwb_dropdowns = Dropdowns(app)
        app.installEventFilter(app._simwb_dropdowns)
