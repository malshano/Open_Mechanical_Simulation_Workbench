"""Steps a person takes in the window, built on the UI driver (benchmarks/ui/driver.py): new study, import, material, supports and loads, mesh, solve,
reading the result. Every function only clicks, types and reads what is on the screen. Faces of the model are found by where they are (their
position is read to know where to click in the picture) and then clicked in the 3D view."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .driver import UI, UIError


def face_where(ui: UI, axis: int, value_m: float, tol=1e-6, normal_sign=None):
    """The id of the planar face whose centroid lies at coordinate `value_m` (metres) along axis 0/1/2 (reading the model to know which to click)."""
    for f in ui.engine.project().faces():
        if abs(f["centroid"][axis] - value_m) < tol and (f.get("surface_type") == "Plane") and \
                (normal_sign is None or f["normal"][axis] * normal_sign > 0.9):
            return f["id"]
    raise UIError(f"no planar face at {'xyz'[axis]} = {value_m} m")


def face_of_type(ui: UI, surface_type: str):
    return [f["id"] for f in ui.engine.project().faces() if f.get("surface_type") == surface_type]


def hide_side_panels(ui: UI):
    """Hide the assistant (the '✦ Claude' button at the top right) and the output panel (View menu) so the 3D view is as large as it can be (for the pictures)."""
    if ui.win.dock_chat.isVisible():
        ui.click("chrome.claude")
    try:
        ui.menu("View", "Output")
    except UIError:
        ui.key("Escape")


def new_study(ui: UI, kind: str, name: str):
    """From the start screen: the card of the study type, its name, Create."""
    if not ui.exists(f"home.new.{kind}", patience=0.5):
        ui.menu("File", "New study")
        ui.wait_ms(500)
    ui.click(f"home.new.{kind}")
    ui.type_into("newstudy.name", name, enter=False)
    ui.click("newstudy.create")
    ui.wait_idle(60)


def import_model(ui: UI, path):
    ui.import_cad(path)
    ui.wait_until(lambda: "faces" in ui.text_of("geometry.info"), 90, "the face count of the imported model")
    ui.wait_idle(60)


def add_material(ui: UI, body_id: int, name: str, rho, cp, k, E_GPa, nu, Sy_MPa=None):
    """Setup > Material > '＋ Add a material…': the dialog's boxes are typed, then 'Add the material'. The new material is then in use."""
    ui.choose(f"setup.material.{body_id}", "Add a material")
    ui.type_into("materials.dialog.name", name, enter=False)
    for key, val in (("rho", rho), ("cp", cp), ("k", k), ("E", E_GPa), ("nu", nu)):
        ui.type_into(f"materials.dialog.{key}", val, enter=False)
    if Sy_MPa is not None:
        ui.type_into("materials.dialog.Sy", Sy_MPa, enter=False)
    ui.click("materials.dialog.ok")
    ui.wait_until(lambda: name.lower() in ui.text_of(f"setup.material.{body_id}").lower(), 20, "the new material in the material box")


def add_condition(ui: UI, face_ids, kind_text: str, values: dict | None = None, face_names=None):
    """Select the faces in the 3D view (click, Ctrl+click for more), choose the condition type in the add box, type its values."""
    names = face_names or [f"face {i}" for i in face_ids]
    for n, (fid, nm) in enumerate(zip(face_ids, names)):
        ui.click_face(fid, add=n > 0, name=nm)
    before = len(_condition_ids(ui))
    ui.choose("setup.bc.add", kind_text)
    ui.wait_until(lambda: len(_condition_ids(ui)) == before + 1, 20, "the new condition card")
    idx = max(_condition_ids(ui))
    for key, val in (values or {}).items():
        ui.type_into(f"setup.bc.{idx}.param.{key}", val)
    return idx


def _condition_ids(ui: UI):
    out = []
    for w in ui.all_widgets():
        m = re.fullmatch(r"setup\.bc\.(\d+)\.name", str(w.property("wid") or ""))
        if m and w.isVisible():
            out.append(int(m.group(1)))
    return out


def set_mesh_size(ui: UI, size_max_mm: float, preset: str | None = None):
    """Mesh step: the preset button (optional), then the largest cell size typed into the advanced sizes."""
    if preset:
        ui.click(f"mesh.preset.{preset}")
    if ui.exists("mesh.size_max", patience=0.3) is False:
        ui.click("mesh.sizes.toggle")
    ui.type_into("mesh.size_max", size_max_mm)


def generate_mesh(ui: UI, timeout=600):
    ui.click("mesh.generate")
    ui.wait_ms(1500)
    ui.wait_idle(timeout)
    return mesh_stats(ui)


def mesh_stats(ui: UI) -> dict:
    t = re.sub(r"<[^>]+>", " ", ui.text_of("mesh.stats"))
    m = re.search(r"([\d,]+)\s*cells\s*.\s*([\d,]+)\s*nodes", t)
    q = re.search(r"min\s*([\d.]+),\s*mean\s*([\d.]+)", t)
    return {"text": " ".join(t.split()), "cells": int(m.group(1).replace(",", "")) if m else None, "nodes": int(m.group(2).replace(",", "")) if m else None,
            "quality_min": float(q.group(1)) if q else None}


def run_solve(ui: UI, timeout=900):
    ui.click("solve.run")
    ui.wait_ms(1500)
    ui.wait_idle(timeout)
    state = ui.text_of("solve.state")
    if "done" not in state.lower():
        tail = ""
        try:
            tail = ui.find("log.messages", patience=0.5).toPlainText()[-500:]
        except UIError:
            pass
        raise UIError(f"the run did not finish well: {state} | {tail}")
    return state


def label_text(w) -> str:
    from PySide6.QtWidgets import QLabel
    return " ".join(re.sub(r"<[^>]+>", " ", l.text()) for l in w.findChildren(QLabel)).replace("\xa0", " ")


def kpi(ui: UI, key: str) -> tuple[float, str]:
    """The number on a Summary card, e.g. key 'max_deformation' -> (1.5222, 'mm')."""
    w = ui.find(f"results.kpi.{key}")
    txt = label_text(w)
    m = re.search(r"(-?\d[\d,]*\.?\d*(?:e[+-]?\d+)?)\s*([A-Za-z%°·/]*)", txt.split(" ", 1)[1] if " " in txt else txt)
    nums = re.findall(r"-?\d[\d,]*\.?\d*(?:e[+-]?\d+)?", txt)
    if not nums:
        raise UIError(f"no number on the card '{key}': {txt}")
    unit = re.search(r"[\d.]\s+([A-Za-z]+)\s*$", txt.strip())
    return float(nums[0].replace(",", "")), (unit.group(1) if unit else "")


def probe_value(ui: UI) -> float:
    """The last pinned probe's value as the list on the Probe tab shows it ('A  Von Mises stress: 59.99 MPa')."""
    from PySide6.QtWidgets import QLabel
    vals = []
    for w in ui.all_widgets():
        if isinstance(w, QLabel) and w.isVisible():
            t = re.sub(r"<[^>]+>", " ", w.text())
            m = re.match(r"\s*([A-Z])\s+(.+?):\s*(-?[\d.]+(?:e[+-]?\d+)?)\s*(\S*)\s*$", t)
            if m:
                vals.append((m.group(1), m.group(2), float(m.group(3)), m.group(4)))
    if not vals:
        raise UIError("no probe value is shown on the Probe tab")
    return vals[-1][2]


def probe_at(ui: UI, point_m, view="viewbar.z", exact_x_mm=None):
    """Probe tab: turn probing on, look at the model from the given view button, click the result at the point (metres)."""
    ui.click("results.tab.probe")
    while True:                                            # (the points of the last run are removed first: a click on each cross)
        old = [w for w in ui.all_widgets() if w.isVisible() and re.fullmatch(r"results\.pin\.\d+\.delete", str(w.property("wid") or ""))]
        if not old:
            break
        ui.click(old[0], note="click the cross of an old probe point to remove it")
    if ui.text_of("results.probe").startswith("⌖"):
        ui.click("results.probe")
    if view:
        ui.click(view)
        ui.wait_ms(400)
    ui.click_surface_near(point_m)
    ui.wait_ms(500)
    if exact_x_mm is not None:                             # (the point's X typed into its box: it moves to exactly that station)
        ui.type_into("results.pin.0.x", exact_x_mm)
        ui.wait_ms(500)
    ids = sorted(int(str(w.property("wid")).split(".")[2]) for w in ui.all_widgets()
                 if w.isVisible() and re.fullmatch(r"results\.pin\.\d+\.x", str(w.property("wid") or "")))
    if not ids:
        raise UIError("the probe point's position boxes are not on the screen")
    pos = [float(ui.text_of(f"results.pin.{ids[-1]}.{a}")) for a in "xyz"]
    return probe_value(ui), pos


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
