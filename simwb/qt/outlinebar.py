"""The Outline's title bar with a collapse button.

The Outline (the tree of the study) sits above the Step panel in the left column. A click on its title folds it to the title bar alone, and the
Step panel takes the whole column: more room for the step you are working in. A second click brings the Outline back at the height it had.
The choice is remembered between runs. (The View menu still hides the whole dock.)"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QToolButton, QWidget

from . import theme
from .ids import wid

BIG = 16777215          # (QWIDGETSIZE_MAX: no height limit)
KEY = "outline_collapsed"


class OutlineBar(QWidget):
    def __init__(self, win, settings=None):
        super().__init__()
        self.win, self.settings = win, settings
        self.dock, self.tree = win.dock_tree, win.tree
        self.height_when_open = None
        self.setObjectName("outlineBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.btn = wid(QToolButton(), "outline.collapse")
        self.btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.clicked.connect(lambda _=False: self.set_collapsed(not self.collapsed))
        row.addWidget(self.btn)
        row.addStretch(1)                       # (empty title space: dragging it still moves the dock)
        self.collapsed = False
        self._theme()
        theme.bus.changed.connect(self._theme)
        self.dock.setTitleBarWidget(self)
        self._label()
        if settings is not None and settings.value(KEY, False, type=bool):
            self.set_collapsed(True, remember=False)

    def _theme(self, *_):
        t = theme.tokens()
        self.setStyleSheet(
            f"#outlineBar {{ background: {t['panel2']}; border-bottom: 1px solid {t['line']}; }}"
            f"#outlineBar QToolButton {{ border: 0; border-radius: 0; background: transparent; padding: 8px 12px; font-weight: 600; text-align: left; }}"
            f"#outlineBar QToolButton:hover {{ background: {t['raised']}; }}")

    def _label(self):
        self.btn.setText(("▸" if self.collapsed else "▾") + "  Outline")
        tip = "Show the outline again" if self.collapsed else "Fold the outline away: the step panel takes the whole column"
        self.btn.setToolTip(tip)
        self.btn.setAccessibleName(("Show" if self.collapsed else "Hide") + " the outline")

    def set_collapsed(self, on: bool, remember: bool = True):
        if on == self.collapsed:
            return
        self.collapsed = on
        if on:
            self.height_when_open = self.dock.height() if self.dock.isVisible() else None
            # The tree is NOT hidden: a dock whose content is hidden asks for the title's width only, which shrank the whole left column and, on
            # the real window, made its divider impossible to drag (also with a width pinned). With the tree kept at zero height the dock keeps its
            # width and the divider works; the dock is as high as its title bar and the Step panel takes the rest.
            self.tree.setMinimumHeight(0)
            self.tree.setMaximumHeight(0)
            self.dock.setMaximumHeight(max(self.sizeHint().height(), self.btn.sizeHint().height()))      # (the title bar alone)
        else:
            self.dock.setMaximumHeight(BIG)
            self.tree.setMaximumHeight(BIG)
            h = self.height_when_open
            if h:
                QTimer.singleShot(0, lambda: self._restore(h))
        self._label()
        if remember and self.settings is not None:
            self.settings.setValue(KEY, bool(on))

    def _restore(self, h: int):
        """The Outline back at the height it had; the Step panel gets the rest of the column."""
        if self.collapsed:
            return
        total = self.dock.height() + self.win.dock_panel.height()
        self.win.resizeDocks([self.dock, self.win.dock_panel], [h, max(total - h, 100)], Qt.Vertical)
