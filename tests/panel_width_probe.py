"""Probe (run by test_qt_side_panels.py, not collected itself): the width each step panel asks for, per study type, and the widgets that force it.

Run with QT_QPA_FONTDIR set to the Windows fonts: the offscreen platform has no fonts of its own and its stand-in font is much wider."""
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from qt_support import ctl, from_thread  # noqa: F401
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from simwb.qt import mode

STUDIES = os.environ.get("PROBE_STUDIES", "static_structural,heat_conduction,vibration_modal,topology_optimization,external_aero,cht_enclosure").split(",")
OUT = os.environ["PROBE_OUT"]


def mw(w):
    return max(w.minimumSizeHint().width(), w.minimumWidth())


def offenders(panel, n=12):
    """Leaf offenders: widgets (hidden stack pages too) asking for more than 400 px that no child explains."""
    rows = []
    for w in panel.findChildren(QWidget):
        m = mw(w)
        if m <= 330:
            continue
        if any(mw(c) >= m - 40 for c in w.findChildren(QWidget, options=__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.FindDirectChildrenOnly)):
            continue
        txt = w.text()[:50] if hasattr(w, "text") and callable(w.text) else ""
        par = w.parentWidget()
        rows.append((m, type(w).__name__, str(w.property("wid") or w.objectName() or ""), txt, type(par).__name__ if par else "", w.minimumWidth(), w.isVisibleTo(panel)))
    rows.sort(reverse=True)
    return rows[:n]


@pytest.mark.parametrize("study", STUDIES)
def test_probe(ctl, study):
    c = ctl
    c.do("study.example", {"study": study})
    assert from_thread(c.app, lambda: c.wait_idle(600), 620)["idle"]
    c.win.resize(1500, 900)
    c.win.default_layout()
    res = {}
    for simple in (False, True):
        mode.set_simple(simple)
        c.engine.changed.emit()
        QTest.qWait(500)
        for step in ("geometry", "setup", "mesh", "solve", "results"):
            c.win.go(step)
            QTest.qWait(400)
            p = c.win.panels[step]
            sa = c.win.stack.currentWidget()
            res[f"{'simple' if simple else 'expert'}/{step}"] = {
                "panel_min": p.minimumSizeHint().width(), "viewport": sa.viewport().width(),
                "top": [list(o) for o in offenders(p)]}
    res["_docks"] = {"tree_min": c.win.tree.minimumSizeHint().width(), "chat_min": c.win.assistant.minimumSizeHint().width(),
                     "log_min": c.win.logdock.minimumSizeHint().width(), "left_w": c.win.dock_panel.width()}
    with open(os.path.join(OUT, f"{study}.json"), "w") as f:
        json.dump(res, f, indent=1)
