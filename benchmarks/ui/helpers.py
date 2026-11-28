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
from benchmarks.ui.driver import UI, UIError  # noqa: E402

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
    n = 0
    for w in ui.all_widgets():
        i = str(w.property("wid") or "")
        if i.startswith("setup.bc.") and i.endswith(".name") and w.isVisible():
            n += 1
    return n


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


def mesh_and_wait(ui, preset: str | None = None, size_max_mm: float | None = None):
    ui.click_step("Mesh")
    if size_max_mm is not None:
        if not ui.exists("mesh.size_max"):
            ui.click("mesh.sizes.toggle")
        ui.type_into("mesh.size_max", str(size_max_mm))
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
