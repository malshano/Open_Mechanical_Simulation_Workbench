"""Keep shapes in a window with a real OpenGL surface: imports a solid and an empty shape into a topology study, presses the real buttons of the cards, takes pictures
(dark, light) and prints what happened as one JSON line. Exit code 77: no OpenGL window could be made here.

    python tests/gl_drive_shapes.py <folder for pictures> [<workspace folder>]

Not a test by itself (the assertions are in tests/test_qt_keep_shapes.py): a way to look at the block and the drawn shapes."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
SHOTS.mkdir(parents=True, exist_ok=True)
WS = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tempfile.mkdtemp())
WS.mkdir(parents=True, exist_ok=True)
os.environ["SIMWB_HOME"] = str(WS)
os.environ.pop("SIMWB_NO_GL", None)
os.environ["QT_QPA_PLATFORM"] = os.environ.get("SIMWB_DRIVE_PLATFORM", "windows" if sys.platform == "win32" else "xcb")

from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

out: dict = {}


def pump(ms=80):
    QTest.qWait(ms)


def main():
    from simwb import agent
    agent.auth_status = lambda: {"loggedIn": True, "authMethod": "api_key"}
    from simwb.qt import mode, theme
    from simwb.qt.assistant import ChatBridge
    from simwb.qt.control import Control
    from simwb.qt.engine import Engine
    from simwb.qt.main_window import MainWindow
    from test_keep_shapes import SLAB, write_stl
    mode.set_simple(False)
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    eng = Engine(settings=QSettings(str(WS / "s.ini"), QSettings.IniFormat))
    bridge = ChatBridge()
    win = MainWindow(eng, bridge)
    win.resize(1500, 950)
    win.show()
    c = Control(win, eng, bridge, app, debug=True)
    win.control = c
    pump(300)
    if win.view.rw is None:
        print(json.dumps({"skip": "no OpenGL window"}))
        return 77
    out["gl"] = True

    def settle(limit=300):
        t0 = time.time()
        while time.time() - t0 < limit:
            pump(50)
            try:
                if c.wait_idle(1.0).get("idle"):
                    break
            except Exception:  # noqa: BLE001
                pass
        c._settle()
        pump(200)

    def scroll_to(wid_):
        from PySide6.QtWidgets import QScrollArea
        w = c._w(wid_)
        p = w.parent()
        while p is not None and not isinstance(p, QScrollArea):
            p = p.parent()
        if p is not None:
            p.ensureWidgetVisible(w, 0, 200)
        pump(200)

    def look(name):
        pump(250)
        win.screenshot(str(SHOTS / name))

    c.do("study.new", {"name": "Slab", "study": "topology_optimization"})
    c.do("geometry.import", {"path": str(SLAB)})
    settle()
    c.do("step.go", {"step": "setup"})
    settle()
    win.view.fit()
    pump(400)
    look("shapes_0_empty.png")
    a = write_stl(WS / "boss.stl", [40, 0, 0], [60, 20, 8])
    b = write_stl(WS / "slot.stl", [15, 5, 12], [35, 15, 20])
    c.do("setup.shapes", {"action": "import", "path": str(a), "mode": "solid", "name": "Boss"})
    c.do("setup.shapes", {"action": "import", "path": str(b), "mode": "empty", "name": "Cable slot"})
    settle()
    look("shapes_1_two.png")
    out["actors"] = len(win.panels["setup"].shapes.actors)
    scroll_to("setup.shape.import")
    look("shapes_1b_panel.png")
    w = c._w("setup.shape.0.mode.empty")
    QTest.mouseClick(w, Qt.LeftButton)                                   # (a real press on the card's button)
    settle()
    out["mode_after_press"] = eng.state()["keep_shapes"][0]["mode"]
    scroll_to("setup.shape.import")
    look("shapes_2_pressed.png")
    win.toggle_theme() if hasattr(win, "toggle_theme") else None
    pump(400)
    scroll_to("setup.shape.0.name")
    look("shapes_3_light.png")
    win.close()
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
