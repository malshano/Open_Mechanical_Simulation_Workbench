"""Helpers shared by the benchmark scripts of the thermal, topology-optimisation and electronics-cooling studies. They are built on benchmarks/ui/driver.py and add only
two things: waiting a moment when the window is still rebuilding a panel (a person waits too), and recipes made of driver actions (pick a face, add a condition, read what is
shown). Nothing here calls the control layer or an engine function to set a study up; reading a value off the window (a label, a field, the camera) is allowed.

Importing this module patches three methods of the driver in this process (find, click, choose) so that they try again for a few seconds when the panel they look for is
being rebuilt after the previous click (every Setup edit rebuilds the panel)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from benchmarks.ui.driver import UI, UIError, shown_path  # noqa: E402

_orig_find, _orig_click, _orig_choose = UI.find, UI.click, UI.choose


def _retry_find(self, target, *a, **k):
    t0 = time.time()
    while True:
        try:
            return _orig_find(self, target, *a, **k)
        except UIError:
            if time.time() - t0 > 8:
                raise
            self.wait_ms(250)


_RETRY_WORDS = ("nothing is under", "covered", "not visible", "disabled")


def _retrying(orig):
    """Run a driver action; when the panel is being rebuilt (the control is gone, covered or not yet shown) wait and do it again, and drop the failed
    attempt's line from the transcript so that it lists each action once."""
    def run(self, *a, **k):
        for i in range(6):
            n, cnt = len(self.lines), self.n
            try:
                return orig(self, *a, **k)
            except UIError as e:
                if i == 5 or not any(s in str(e) for s in _RETRY_WORDS):
                    raise
            except RuntimeError as e:                       # (the widget was deleted by a rebuild between looking it up and using it)
                if "already deleted" not in str(e):
                    raise
                if orig is _orig_choose and len(self.lines) > n:    # (the item of a drop-down list was clicked; the list is gone because the panel rebuilt)
                    return
                if i == 5:
                    raise
            del self.lines[n:]
            self.n = cnt
            self.wait_ms(600)
    return run


_orig_type = UI.type_into
def _wait_ms(self, ms=None):
    """Let the window handle its events for ms milliseconds while sleeping between rounds: QTest.qWait does not let go of Python's global lock, so a job thread (the solver,
    the optimiser) hardly ran while the script waited for it (an optimisation of 10,000 elements: 70 s an iteration instead of 0.15 s)."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication
    end = time.time() + (self.settle_ms if ms is None else ms) / 1000.0
    app = QApplication.instance()
    while True:
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        if time.time() >= end:
            return
        time.sleep(0.004)


UI.wait_ms = _wait_ms
UI.find, UI.click, UI.choose, UI.type_into = _retry_find, _retrying(_orig_click), _retrying(_orig_choose), _retrying(_orig_type)


def code_version() -> dict:
    import simwb
    try:
        rev = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        rev = ""
    return {"simwb": simwb.__version__, "git": rev}


def labels(ui, containing=None) -> list[str]:
    """The text of every visible label (what a person reads off the screen)."""
    from PySide6.QtWidgets import QLabel
    out = []
    for w in ui.all_widgets():
        if isinstance(w, QLabel) and w.isVisible() and w.text():
            t = re.sub(r"<[^>]+>", "", w.text())
            if containing is None or containing in t:
                out.append(t.strip())
    return out


def card_text(ui, target) -> str:
    """The text of a note card (a frame holding labels): what a person reads in it."""
    from PySide6.QtWidgets import QLabel
    w = ui.find(target)
    if isinstance(w, QLabel):
        return re.sub(r"<[^>]+>", " ", w.text())
    return " ".join(re.sub(r"<[^>]+>", " ", x.text()) for x in w.findChildren(QLabel))


def number(text: str) -> float:
    m = re.search(r"[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?", text.replace(",", ""))
    return float(m.group(0))


def new_study(ui, kind: str, name: str):
    ui.click(f"home.new.{kind}")
    ui.type_into("newstudy.name", name, enter=False)
    ui.click("newstudy.create")
    ui.wait_idle()


def import_step(ui, path):
    ui.import_cad(path)
    ui.wait_until(lambda: "faces" in ui.text_of("geometry.info"), 90, "the face count of the imported model")


def look_from(ui, axis: str, sign: str):
    """Look along an axis from the + or - side with the view bar's axis button (pressed again it turns to the other side)."""
    for _ in range(3):
        ui.click(f"viewbar.{axis}")
        cam = ui.view.camera()
        i = "xyz".index(axis)
        if ((cam["position"][i] - cam["focal_point"][i]) > 0) == (sign == "+"):
            return
    raise UIError(f"could not look along {axis} from {sign}")


def select_face(ui, point, axis: str, sign: str, add: bool = False):
    """Look at the face from outside along its axis and click its middle (Ctrl adds to the selection)."""
    look_from(ui, axis, sign)
    ui.click_3d(point, add=add)
    ui.wait_ms(500)


def _condition_cards(ui) -> int:
    """How many condition cards the Setup panel shows now (mirror planes have a card too): the highest 'setup.bc.N.' number plus one."""
    top = -1
    for w in ui.all_widgets():
        m = re.match(r"setup\.bc\.(\d+)\.", str(w.property("wid") or ""))
        if m and w.isVisible():
            top = max(top, int(m.group(1)))
    return top + 1


def add_condition(ui, label: str) -> int:
    """Choose the type in the 'Add boundary condition' list: the condition takes the faces selected in the 3D view. Returns its index."""
    before = _condition_cards(ui)
    ui.choose("setup.bc.add", label)
    ui.wait_until(lambda: ui.exists(f"setup.bc.{before}.name"), 20, "the new condition's card")
    return before


def set_param(ui, bc_index: int, key: str, value):
    ui.type_into(f"setup.bc.{bc_index}.param.{key}", str(value))


def setting(ui, key: str, value):
    from PySide6.QtWidgets import QComboBox
    w = ui.find(f"setup.setting.{key}")
    if isinstance(w, QComboBox):
        ui.choose(f"setup.setting.{key}", str(value))
    else:
        ui.type_into(f"setup.setting.{key}", str(value))


def held_faces(ui) -> list:
    """Reading only: which faces (centre in mm) each condition holds, to check that the clicks hit the faces that were meant."""
    pr = ui.engine.project()
    faces = {f["id"]: f for f in pr.faces()}
    out = []
    for b in ui.engine.state().get("bcs", []):
        out.append((b["name"], [tuple(round(c * 1e3, 3) for c in faces[i]["centroid"]) for i in b["faces"]]))
    return out


def mesh_and_wait(ui, preset: str | None = None, size_max_mm: float | None = None, size_min_mm: float | None = None):
    ui.click_step("Mesh")
    if size_max_mm is not None:
        if not ui.exists("mesh.size_max"):
            ui.click("mesh.sizes.toggle")
        ui.type_into("mesh.size_max", str(size_max_mm))
        if size_min_mm is not None:
            ui.type_into("mesh.size_min", str(size_min_mm))
    elif preset:
        ui.click(f"mesh.preset.{preset}")
    ui.click("mesh.generate")
    ui.wait_ms(800)
    ui.wait_idle(400)
    ui.wait_until(lambda: "cells" in ui.text_of("mesh.stats") and "No mesh" not in ui.text_of("mesh.stats"), 400, "the mesh statistics")
    return re.sub(r"<[^>]+>", " ", ui.text_of("mesh.stats"))


def solve_and_wait(ui, timeout=600):
    ui.click_step("Solve")
    ui.click("solve.run")
    ui.wait_ms(800)
    ui.wait_idle(400)
    ui.wait_until(lambda: ui.find("solve.results").isEnabled(), timeout, "the results to be ready")
    return ui.text_of("solve.state")


def pins(ui) -> list[dict]:
    """The probe list read from the window: [{'name': 'A', 'quantity': 'Temperature', 'value': 83.9, 'unit': '°C', 'x': .., 'y': .., 'z': ..}], positions in mm."""
    out = []
    for t in labels(ui):
        m = re.match(r"^([A-Z])\s+(\S.*?):\s*([-+\d.eE]+)\s*(\S*)", t)
        if m and len(t) < 90:
            out.append({"name": m.group(1), "quantity": m.group(2), "value": float(m.group(3)), "unit": m.group(4)})
    for i, p in enumerate(out):
        try:
            p["x"], p["y"], p["z"] = (float(ui.text_of(f"results.pin.{i}.{a}")) for a in "xyz")
        except UIError:
            pass
    return out


def move_pin(ui, i: int, x: float, y: float, z: float):
    """Type the position (mm) of probe i into its three boxes."""
    for a, v in zip("xyz", (x, y, z)):
        ui.type_into(f"results.pin.{i}.{a}", f"{v:g}")
    ui.wait_ms(500)


def save_json(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def drag_with_shift(ui, start_px, end_px, steps=8, note=None):
    """Shift + left button drag in the 3D view: the camera pans (the model follows the pointer)."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    iren = ui.view.iren
    a, b = start_px, end_px
    ui.log(note or f"drag with Shift held in the 3D view from {tuple(map(int, a))} to {tuple(map(int, b))} (pan)")
    QTest.mouseMove(iren, QPoint(int(a[0]), int(a[1])))
    ui.wait_ms(40)
    QTest.mousePress(iren, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(a[0]), int(a[1])))
    ui.wait_ms(40)
    for i in range(1, steps + 1):
        QTest.mouseMove(iren, QPoint(int(a[0] + (b[0] - a[0]) * i / steps), int(a[1] + (b[1] - a[1]) * i / steps)))
        ui.wait_ms(15)
    QTest.mouseRelease(iren, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(b[0]), int(b[1])))
    ui.wait_ms(250)


def zoom_to(ui, point, px_per_mm=14.0, axis_dir=(1, 0, 0), max_wheel=14):
    """Bring a small face into reach of the mouse: pan so that `point` is in the middle of the 3D view (Shift + drag), then turn the wheel until one millimetre
    along `axis_dir` is at least `px_per_mm` pixels long. Returns the pixels per millimetre reached."""
    iren = ui.view.iren
    cx, cy = iren.width() / 2.0, iren.height() / 2.0

    def scale():
        a = ui.screen_of(point)
        b = ui.screen_of(tuple(p + 1e-3 * d for p, d in zip(point, axis_dir)))
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    for _ in range(3):
        a = ui.screen_of(point)
        if abs(a[0] - cx) < 6 and abs(a[1] - cy) < 6:
            break
        drag_with_shift(ui, (cx, cy), (cx + (cx - a[0]), cy + (cy - a[1])))
    n = 0
    while scale() < px_per_mm and n < max_wheel:
        ui.scroll_3d(1, px=(int(cx), int(cy)))
        n += 1
    return scale()


def _answer_save_dialog(path: str, pid: int, stop, timeout: float) -> bool:
    """Win32, like the driver's answer to the open dialog, for a save dialog: the file-name box is the Edit that holds the suggested name; its text is replaced by
    the path and the Save button (id 1) is pressed."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    WM_SETTEXT, BM_CLICK = 0x000C, 0x00F5
    cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def own_dialogs():
        found = []

        def cb(h, _):
            p = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value == pid and u.IsWindowVisible(h):
                buf = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(h, buf, 64)
                if buf.value == "#32770":
                    found.append(h)
            return True
        u.EnumWindows(cb_t(cb), 0)
        return found

    def kids(h):
        out = []

        def cb(c, _):
            out.append(c)
            return True
        u.EnumChildWindows(h, cb_t(cb), 0)
        return out

    def text(h):
        b = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(h, b, 512)
        return b.value

    def cls(h):
        b = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, b, 64)
        return b.value
    t_end = time.time() + timeout
    while time.time() < t_end and not stop.is_set():
        for dlg in own_dialogs():
            edits = [c for c in kids(dlg) if cls(c) == "Edit" and u.IsWindowVisible(c)]
            if not edits:
                continue
            time.sleep(0.8)
            u.SetForegroundWindow(dlg)
            time.sleep(0.3)
            _send_keys(ctypes, wintypes, u, path)                 # (the keyboard: Ctrl+A, the characters, Enter - a message to the box does not reach the dialog's own state)
            return True
        time.sleep(0.2)
    return False


def _send_keys(ctypes, wintypes, u, text):
    """Real keyboard input (SendInput): Ctrl+A, then every character of text, then Enter, into the window that has the focus."""
    KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x0002, 0x0004
    VK_CONTROL, VK_RETURN, VK_A = 0x11, 0x0D, 0x41

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    def key(vk=0, scan=0, flags=0):
        i = INPUT(1, _U(ki=KEYBDINPUT(vk, scan, flags, 0, 0)))
        u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))
        time.sleep(0.012)
    key(VK_CONTROL)
    key(VK_A)
    key(VK_A, 0, KEYEVENTF_KEYUP)
    key(VK_CONTROL, 0, KEYEVENTF_KEYUP)
    for ch in text:
        key(0, ord(ch), KEYEVENTF_UNICODE)
        key(0, ord(ch), KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
    time.sleep(0.2)
    key(VK_RETURN)
    key(VK_RETURN, 0, KEYEVENTF_KEYUP)


def click_and_save_as(ui, target, path, timeout=40.0):
    """Click a button that opens the system's save dialog, type the file name into the dialog's name box and press Save (with Win32 messages from a helper thread,
    as the driver does for the open dialog)."""
    import os
    import threading
    path = str(Path(path).resolve())
    res: dict = {}
    stop = threading.Event()

    def answer():
        try:
            res["ok"] = _answer_save_dialog(path, os.getpid(), stop, timeout)
        except Exception as e:  # noqa: BLE001
            res["err"] = repr(e)
    th = threading.Thread(target=answer, daemon=True)
    th.start()
    ui.log(f"(the save dialog opens) type the path {shown_path(path)} into the 'File name' box and press Save")
    try:
        ui.click(target)
        t0 = time.time()
        while th.is_alive() and time.time() - t0 < timeout:
            ui.wait_ms(200)
    finally:
        stop.set()
        th.join(5)
    if not res.get("ok"):
        raise UIError(f"the save dialog was not answered: {res.get('err') or 'no dialog found'}")
    ui.wait_ms(500)
