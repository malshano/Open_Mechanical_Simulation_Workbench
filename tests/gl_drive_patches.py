"""Draws face patches with REAL mouse events (QTest press / move / release on the 3D view's VTK widget and on the panel's buttons and fields) in a window with a real
OpenGL surface, takes pictures, and prints what happened as one JSON line. Run by tests/test_qt_patches_mouse.py in its own process (the other Qt tests use Qt's
offscreen platform, where VTK has no render window and gets no mouse events). Exit code 77: no OpenGL window could be made here.

    python tests/gl_drive_patches.py <folder for pictures> [<workspace folder>] [topopt|flow|all]

Not a test by itself: the assertions are in tests/test_qt_patches_mouse.py."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
SHOTS.mkdir(parents=True, exist_ok=True)
WS = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tempfile.mkdtemp())
WS.mkdir(parents=True, exist_ok=True)
WHICH = sys.argv[3] if len(sys.argv) > 3 else "all"
os.environ["SIMWB_HOME"] = str(WS)
os.environ.pop("SIMWB_NO_GL", None)
os.environ["QT_QPA_PLATFORM"] = os.environ.get("SIMWB_DRIVE_PLATFORM", "windows" if sys.platform == "win32" else "xcb")

import numpy as np  # noqa: E402
from PySide6.QtCore import QPoint, QSettings, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

out: dict = {}


def pump(ms=60):
    QTest.qWait(ms)


def main():
    from simwb import agent
    agent.auth_status = lambda: {"loggedIn": True, "authMethod": "api_key"}
    import gmsh
    from simwb.qt import mode, theme
    from simwb.qt.assistant import ChatBridge
    from simwb.qt.control import Control
    from simwb.qt.engine import Engine
    from simwb.qt.main_window import MainWindow
    mode.set_simple(False)
    app = QApplication.instance() or QApplication([])
    theme.apply(app)

    def make_box(name, size):
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("b")
        gmsh.model.occ.addBox(0, 0, 0, *size)
        gmsh.model.occ.synchronize()
        p = WS / name
        gmsh.write(str(p))
        gmsh.finalize()
        return p

    beam = make_box("beam.step", (120, 20, 20))
    eng = Engine(settings=QSettings(str(WS / "s.ini"), QSettings.IniFormat))
    bridge = ChatBridge()
    win = MainWindow(eng, bridge)
    win.resize(1500, 950)
    win.show()
    c = Control(win, eng, bridge, app, debug=True)
    win.control = c
    pump(300)
    view = win.view
    if view.rw is None:
        print(json.dumps({"skip": "no OpenGL window"}))
        return 77
    out["gl"] = True
    iren = view.iren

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
        pump(150)

    def dpr():
        return view.gizmo.dpr()

    def wpos(px):
        return QPoint(int(round(px[0] / dpr())), int(round(px[1] / dpr())))

    def px(p):
        x, y, _ = view.gizmo.project(p)
        return np.array([x, y])

    def move(p):
        QTest.mouseMove(iren, wpos(p))
        pump(80)

    def drag(a, b, steps=8, shot=None):
        QTest.mouseMove(iren, wpos(a))
        pump(40)
        QTest.mousePress(iren, Qt.LeftButton, Qt.NoModifier, wpos(a))
        pump(40)
        for i in range(1, steps + 1):
            QTest.mouseMove(iren, wpos(a + (b - a) * i / steps))
            pump(25)
            if shot and i == steps // 2:
                look(shot)
        QTest.mouseRelease(iren, Qt.LeftButton, Qt.NoModifier, wpos(b))
        pump(200)

    def click_view(p):
        QTest.mouseMove(iren, wpos(p))
        pump(40)
        QTest.mouseClick(iren, Qt.LeftButton, Qt.NoModifier, wpos(p))
        pump(150)

    def look(name):
        pump(150)
        win.screenshot(str(SHOTS / name))

    def press(wid_):
        w = c._w(wid_)
        QTest.mouseClick(w, Qt.LeftButton)
        pump(150)

    def type_into(wid_, text):
        w = c._w(wid_)
        w.setFocus()
        w.selectAll()
        QTest.keyClicks(w, text)
        QTest.keyClick(w, Qt.Key_Return)
        pump(200)

    sp = win.panels["setup"]
    fp = sp.patches

    def study(name, kind, path):
        c.do("study.new", {"name": name, "study": kind})
        c.do("geometry.import", {"path": str(path)})
        settle()
        c.do("step.go", {"step": "setup"})
        settle()
        view.fit()
        pump(400)

    def top_face():
        return next(f for f in eng.project().faces() if f["normal"][2] > 0.9)

    # ---------------------------------------------------------------- topology optimisation: a plain beam, a load patch on the top and a support patch
    if WHICH in ("topopt", "all"):
        study("Beam", "topology_optimization", beam)
        look("01_topopt_plain_beam.png")                       # (the first line of the panel points to the tool)
        out["link_text"] = c.widget_do("setup.patch.link")["text"]
        fp.reveal()
        sp.redo()
        pump(600)
        look("01b_dark_the_segmented_choice.png")
        c.do("theme.set", {"mode": "light"})
        pump(500)
        fp.reveal()
        sp.redo()
        pump(600)
        look("01c_light_the_segmented_choice.png")
        mode.set_simple(True)
        sp.redo()
        fp.reveal()
        pump(600)
        look("01d_simple_the_segmented_choice.png")
        mode.set_simple(False)
        c.do("theme.set", {"mode": "dark"})
        sp.redo()
        pump(400)
        out["faces_before"] = len(eng.project().faces())
        press("setup.patch.shape.rectangle")
        out["drawing_on"] = fp.drawing and view.patch_tool.on
        pump(200)
        f = top_face()
        # the face under the pointer is lit while the tool is on
        move(px([0.03, 0.01, 0.02]))
        if view.hover_id < 0:                                  # (this window gets no mouse-move events from a scripted pointer: the view's own hover call stands in)
            q = px([0.03, 0.01, 0.02])
            view.hover_at(q[0] / dpr(), q[1] / dpr())
            pump(100)
        out["hover_face"] = view.hover_id
        out["hover_is_top"] = view.hover_id == f["id"]
        look("02_hover_lights_the_face.png")
        # a rectangle, corner to corner, on the top face (middle of the beam: 50 .. 70 mm x 5 .. 15 mm)
        a, b = px([0.050, 0.005, 0.02]), px([0.070, 0.015, 0.02])
        drag(a, b, shot="03_drawing_the_rectangle.png")
        d = fp.draft
        out["draft_rect_mm"] = None if d is None else [round(d["w"] * 1000, 2), round(d["h"] * 1000, 2)] + [round(v * 1000, 2) for v in d["center"]]
        out["tool_off_after_draw"] = not view.patch_tool.on
        out["handles"] = sorted(view.handles.specs)
        look("04_the_draft_with_handles.png")
        # resize with the square-ended arrow on the +u side (real drag)
        spec = view.handles.specs["patch.side.+u"]
        start = view.handles.grab_px("patch.side.+u", "face")
        end = start + (px(np.asarray(spec["point"]) + np.asarray(spec["dir"]) * 0.005) - px(spec["point"]))
        drag(start, end, shot="05_resizing_with_an_arrow.png")
        out["width_after_arrow_mm"] = round(fp.draft["w"] * 1000, 2)
        # move with the ball
        c0 = np.asarray(fp.draft["center"])
        start = view.handles.grab_px("patch.move", "ball")
        end = px(c0 + np.array([-0.005, 0.0, 0.0])) + (start - px(c0))
        drag(start, end)
        out["moved_by_mm"] = round((np.asarray(fp.draft["center"]) - c0)[0] * 1000, 2)
        # turn with the ring (a few degrees)
        s_ = view.handles.specs["patch.turn"]
        start = view.handles._px(view.handles._ring_point(s_, 20.0))
        end = view.handles._px(view.handles._ring_point(s_, 20.0 + 15.0))
        drag(start, end, steps=6)
        from simwb.qt import patchgeom as G
        out["turned_deg"] = round(G.angle_deg(fp.draft), 2)
        # type a number into the card: the width is 24 mm
        type_into("setup.patch.draft.f.w", "24")
        out["width_typed_mm"] = round(fp.draft["w"] * 1000, 2)
        look("06_numbers_typed.png")
        type_into("setup.patch.draft.f.turn", "0")
        type_into("setup.patch.draft.name", "Load")
        press("setup.patch.draft.apply")
        settle()
        pump(300)
        out["patches_after_apply"] = [(q["name"], q["faces"], q["area_mm2"]) for q in eng.state().get("patches") or []]
        out["selection_after_apply"] = list(view.selection)
        look("07_applied_selected.png")
        # the condition on it, at once
        c.widget_do("setup.bc.add", "set", "Force")
        settle()
        bcs = eng.state()["bcs"]
        out["bc_on_patch"] = [(b["name"], b["faces"]) for b in bcs]
        c.widget_do("setup.bc.0.param.fz_N", "set", "-1000")
        pump(200)
        look("08_load_patch_condition.png")
        # a circle patch for the support on the same face (left end): draw it with the mouse
        press("setup.patch.shape.circle")
        ctr = np.array([0.012, 0.010, 0.02])
        drag(px(ctr), px(ctr + np.array([0.0, 0.006, 0.0])), shot=None)
        out["circle_radius_mm"] = None if fp.draft is None else round(fp.draft["radius"] * 1000, 2)
        look("09_circle_draft.png")
        press("setup.patch.draft.apply")
        settle()
        out["patches_2"] = [(q["name"], q["faces"], q["area_mm2"]) for q in eng.state().get("patches") or []]
        c.widget_do("setup.bc.add", "set", "Fixed support")
        settle()
        # a polygon: click corners, close by clicking the first
        press("setup.patch.shape.polygon")
        pts = [[0.090, 0.004, 0.02], [0.104, 0.004, 0.02], [0.110, 0.012, 0.02], [0.097, 0.016, 0.02]]
        for p in pts:
            click_view(px(p))
            if p is pts[1]:
                look("10_polygon_in_progress.png")
        click_view(px(pts[0]))
        out["polygon_corners"] = None if fp.draft is None else len(fp.draft["points"])
        look("11_polygon_draft.png")
        press("setup.patch.draft.cancel2")
        pump(200)
        out["outline_rows"] = [w["id"] for w in c.widgets("outline.patch.")["widgets"]]
        look("12_setup_with_two_patches.png")
        out["bcs_final"] = [(b["name"], b["type"], b["faces"]) for b in eng.state()["bcs"]]
        # the same in the light look, and with a draft in Simple mode
        c.do("theme.set", {"mode": "light"})
        pump(500)
        c.widget_do("setup.patch.0.edit", "click")
        pump(400)
        look("13_light_mode_draft.png")
        mode.set_simple(True)
        win.update_view()
        pump(300)
        out["simple_mode_has_numbers"] = c._index().get("setup.patch.draft.f.w") is not None
        look("14_simple_mode_draft.png")
        mode.set_simple(False)
        press("setup.patch.draft.cancel2")
        c.do("theme.set", {"mode": "dark"})
        pump(300)

    # ---------------------------------------------------------------- an external flow: a patch on a face of the body, a wall that slips there
    if WHICH in ("flow", "all"):
        block = make_box("block.step", (80, 40, 30))
        study("Flow", "external_aero", block)
        look("20_flow_block.png")
        view.set_camera(position=[0.17, -0.14, 0.12], focal_point=[0.04, 0.02, 0.015], view_up=[0, 0, 1])      # (close to the body: the air volume is much larger)
        view.ren.ResetCameraClippingRange()
        pump(400)
        press("setup.patch.shape.circle")
        f = top_face()
        ctr = np.array([0.04, 0.02, 0.03])
        drag(px(ctr), px(ctr + np.array([0.0, 0.009, 0.0])))
        look("21_flow_circle_draft.png")
        press("setup.patch.draft.apply")
        settle()
        out["flow_patches"] = [(q["name"], q["faces"], q["area_mm2"]) for q in eng.state().get("patches") or []]
        c.widget_do("setup.bc.add", "set", "Slip wall (frictionless)")
        settle()
        out["flow_bc"] = [(b["name"], b["type"], b["faces"]) for b in eng.state()["bcs"]]
        look("22_flow_patch_with_condition.png")
        c.do("step.go", {"step": "mesh"})
        settle()
        c.do("mesh.generate", {})
        settle(600)
        out["flow_mesh"] = eng.state()["mesh"].get("status"), (eng.state()["mesh"].get("stats") or {}).get("cells")
        look("23_flow_mesh.png")


if __name__ == "__main__":
    try:
        rc = main() or 0
        print("RESULT " + json.dumps(out, default=str))
    except Exception as e:  # noqa: BLE001
        import traceback
        out["error"] = str(e)
        out["trace"] = traceback.format_exc()
        print("RESULT " + json.dumps(out, default=str))
        rc = 1
    sys.stdout.flush()
    os._exit(rc)
