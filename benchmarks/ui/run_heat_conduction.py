"""Literature benchmarks of the heat-conduction study, run only through the window (real mouse and keyboard events, see benchmarks/ui/driver.py).

    python benchmarks/ui/run_heat_conduction.py <case> <mesh> [--out DIR]

cases (reference: Incropera, Fundamentals of Heat and Mass Transfer, 7th ed., the sections named in refs_thermal.py):
    slab_fixed    1-D wall, both ends at a fixed temperature: linear profile and heat flow (Incropera 3.1)
    slab_conv     wall, one end at a fixed temperature, convection on the other: heat flow and surface temperature (thermal circuit, 3.1)
    fin_adiabatic straight fin, adiabatic tip (Table 3.4 case B)
    fin_convective straight fin, convective tip (Table 3.4 case A); the material is typed into the material dialog
    plate_cooling plane wall, convection, centre temperature against time (Heisler series, Bi = 1, 5.5)
mesh: 'coarse' | 'medium' | 'fine' (the presets of the Mesh step) or a number (largest cell in mm, typed into 'Advanced sizes').

A slow manual script (about 2 to 4 minutes a run). It writes the pictures (docs/benchmarks/img), the transcript and a json with the measured values
(benchmarks/results/heat_conduction_<case>_<mesh>.json). Nothing in it calls the control layer or an engine function to set a study up.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmarks.ui import helpers as H  # noqa: E402
from benchmarks.ui import refs_thermal as R  # noqa: E402
from benchmarks.ui.driver import UI  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CAD = ROOT / "benchmarks" / "ui" / "cad"
IMG = ROOT / "docs" / "benchmarks" / "img"
RES = ROOT / "benchmarks" / "results"

# ------------------------------------------------------------------------------------------------------------- the cases (data a person would write down)
K_AL6061, K_STEEL, K_SS304 = 167.0, 45.0, 16.2         # W/m/K, as the material library gives them (simwb/materials.py)
SLAB = dict(L=0.100, w=0.020)                          # m
FIN = dict(L=0.050, w=0.005, h=100.0, Tb=100.0, Tinf=25.0)
FIN_MATERIAL = dict(name="Aluminium 2024-T6 (Incropera A.1)", rho=2770.0, cp=875.0, k=177.0, E=73.1, nu=0.33)     # k at 300 K, E in GPa (not used by conduction)
PLATE = dict(L=0.010, h=1620.0, Tinf=20.0, Ti=200.0, t_end=25.0)                                                  # stainless 304: Bi = h L / k = 1.00


def case_slab_fixed(ui, mesh):
    q = R.slab_fixed(K_AL6061, SLAB["w"] ** 2, SLAB["L"], 100.0, 20.0)
    steps = dict(
        cad="slab_100x20x20.step", material=None, study="Wall, two fixed temperatures",
        conditions=[dict(label="Fixed temperature", faces=[("x", "-", (0.0, 0.01, 0.01))], params={"T": 100}),
                    dict(label="Fixed temperature", faces=[("x", "+", (SLAB["L"], 0.01, 0.01))], params={"T": 20})])
    return steps, dict(pins=[(25, 0, 10), (50, 0, 10), (75, 0, 10)], pin_view=("y", "-"), T_ref=lambda x: 100 - 80 * x / 100.0, q_ref=q["q_W"])


def case_slab_conv(ui, mesh):
    h = 450.0
    q = R.slab_convection(K_STEEL, SLAB["w"] ** 2, SLAB["L"], 100.0, h, 20.0)
    steps = dict(
        cad="slab_100x20x20.step", material="Steel (carbon)", study="Wall, convection on one end",
        conditions=[dict(label="Fixed temperature", faces=[("x", "-", (0.0, 0.01, 0.01))], params={"T": 100}),
                    dict(label="Convection to air", faces=[("x", "+", (SLAB["L"], 0.01, 0.01))], params={"h": h, "T_inf": 20})])
    A, L = SLAB["w"] ** 2, SLAB["L"]
    return steps, dict(pins=[(25, 0, 10), (75, 0, 10), (100, 10, 10)], pin_view=("y", "-"), q_ref=q["q_W"],
                       T_ref=lambda x: 100 - q["q_W"] / (K_STEEL * A) * x * 1e-3, Bi=q["Bi"])


def _fin(tip):
    q = R.fin(FIN_MATERIAL["k"], FIN["h"], FIN["w"], FIN["L"], FIN["Tb"], FIN["Tinf"], tip)
    w, L = FIN["w"], FIN["L"]
    sides = [("y", "-", (L / 2, 0.0, w / 2)), ("y", "+", (L / 2, w, w / 2)), ("z", "-", (L / 2, w / 2, 0.0)), ("z", "+", (L / 2, w / 2, w))]
    conv = sides + ([("x", "+", (L, w / 2, w / 2))] if tip == "convective" else [])
    steps = dict(cad="fin_5x5x50.step", material=FIN_MATERIAL, study=f"Straight fin, {tip} tip",
                 conditions=[dict(label="Fixed temperature", faces=[("x", "-", (0.0, w / 2, w / 2))], params={"T": FIN["Tb"]}),
                             dict(label="Convection to air", faces=conv, params={"h": FIN["h"], "T_inf": FIN["Tinf"]})])
    return steps, dict(pins=[(50, 2.5, 2.5)], pin_clicks=[(50, 2.5, 0.7)], pin_view=("x", "+"), q_ref=q["q_W"], T_tip_ref=q["T_tip"], mL=q["mL"], tip=tip)


def case_fin_adiabatic(ui, mesh):
    return _fin("adiabatic")


def case_fin_convective(ui, mesh):
    return _fin("convective")


def case_plate_cooling(ui, mesh):
    h, L = PLATE["h"], PLATE["L"]
    alpha = K_SS304 / (8000.0 * 500.0)
    Bi = h * L / K_SS304
    steps = dict(cad="plate_10x20x20.step", material="Stainless steel 304", study="Plane wall cooling",
                 conditions=[dict(label="Convection to air", faces=[("x", "+", (L, 0.01, 0.01))], params={"h": h, "T_inf": PLATE["Tinf"]})],
                 settings={"analysis": "transient", "end_time": PLATE["t_end"], "T_initial": PLATE["Ti"], "n_frames": 21})
    ref = lambda t, xl=0.0: PLATE["Tinf"] + (PLATE["Ti"] - PLATE["Tinf"]) * R.plate_cooling(Bi, alpha * t / L ** 2, xl)     # noqa: E731
    return steps, dict(pins=[(0, 10, 10), (10, 10, 10)], pin_view=("x", "-"), Bi=Bi, alpha=alpha, T_ref=ref, times=(0.2, 0.5, 1.0))


CASES = {"slab_fixed": case_slab_fixed, "slab_conv": case_slab_conv, "fin_adiabatic": case_fin_adiabatic, "fin_convective": case_fin_convective,
         "plate_cooling": case_plate_cooling}


# ------------------------------------------------------------------------------------------------------------- the recipe a person follows
def type_material(ui, m):
    """Materials... in the Setup step, + Add..., type the numbers, then pick the new material for the body."""
    ui.click("setup.materials.open")
    ui.click("materials.library.add")
    ui.type_into("materials.dialog.name", m["name"], enter=False)
    for key in ("rho", "cp", "k", "E", "nu"):
        ui.type_into(f"materials.dialog.{key}", m[key], enter=False)
    ui.shot(f"heat_material_dialog", folder=IMG) if "fin_convective" in sys.argv else None
    ui.click("materials.dialog.ok")
    ui.wait_ms(400)
    ui.click("materials.library.close")
    ui.wait_ms(300)


def run(case, mesh, out_dir=None):
    work = Path(tempfile.mkdtemp(prefix=f"bench_{case}_"))
    ui = UI(work / "ws", work / "shots", transcript_title=f"heat_{case}_{mesh}")
    result = {"case": case, "mesh": mesh, "version": H.code_version(), "ok": False}
    tag = f"heat_{case}_{mesh}"
    try:
        ui.start()
        steps, meas = CASES[case](ui, mesh)
        H.new_study(ui, "heat_conduction", steps["study"])
        H.import_step(ui, CAD / steps["cad"])
        ui.shot(f"{tag}_1_geometry", folder=IMG)
        ui.click_step("Setup")
        # material
        m = steps["material"]
        if isinstance(m, dict):
            type_material(ui, m)
            ui.choose("setup.material.1", m["name"])
        elif m:
            ui.choose("setup.material.1", m)
        else:
            ui.click("setup.body.1.use_default")
        # conditions: select the faces, then choose the type
        for c in steps["conditions"]:
            for k, (axis, sign, pt) in enumerate(c["faces"]):
                H.select_face(ui, pt, axis, sign, add=k > 0)
            i = H.add_condition(ui, c["label"])
            for key, val in c["params"].items():
                H.set_param(ui, i, key, val)
        for key, val in (steps.get("settings") or {}).items():
            H.setting(ui, key, val)
        result["conditions_read_back"] = H.held_faces(ui)
        ui.click("viewbar.iso")
        ui.shot(f"{tag}_2_setup", folder=IMG)
        # mesh
        arg = float(mesh) if re.fullmatch(r"[0-9.]+", mesh) else None
        result["mesh_stats"] = H.mesh_and_wait(ui, None if arg else mesh, arg)
        ui.shot(f"{tag}_3_mesh", folder=IMG)
        # solve
        result["solver_state"] = H.solve_and_wait(ui)
        result["solve_log_tail"] = ui.text_of("solve.log")[-300:]
        ui.click("solve.results")
        ui.wait_ms(1500)
        result.update(read_results(ui, case, steps, meas, tag))
        result["ok"] = True
    except Exception:  # noqa: BLE001
        result["error"] = traceback.format_exc()
        print(result["error"])
        try:
            ui.shot(f"{tag}_error", folder=work)
        except Exception:  # noqa: BLE001
            pass
    result["transcript"] = ui.transcript().splitlines()
    (RES / "ui_transcripts").mkdir(parents=True, exist_ok=True)
    ui.save_transcript(RES / "ui_transcripts" / f"{tag}.txt")
    H.save_json(Path(out_dir or RES) / f"{tag}.json", result)
    print(ui.transcript())
    sys.stdout.flush()
    os._exit(0 if result["ok"] else 1)


def boundary_lines(ui):
    """'Fixed temperature: -53.44 W out · 100 °C avg' -> {'Fixed temperature': {'W_out': -53.44, 'T_avg': 100}}"""
    out = {}
    for t in H.labels(ui):
        m = re.match(r"^(.+?): (-?[\d.e+-]+) W (out|in)(?: · ([\d.e+-]+) °C avg)?", t)
        if m:
            out[m.group(1)] = {"W": float(m.group(2)) * (1 if m.group(3) == "out" else -1), "T_avg": float(m.group(4)) if m.group(4) else None}
    return out


def pin_values(ui, positions, view, clicks=None):
    """Probe on: click the shown surface at each position, then type the exact position into the probe's boxes."""
    ui.click_step("Results")
    ui.click("results.tab.probe")
    ui.click("viewbar.probe")
    H.look_from(ui, *view)
    for p in (clicks or positions):                       # (where it is clicked may differ a little from where the probe is wanted: the min/max labels can lie over it)
        ui.click_3d(tuple(c * 1e-3 for c in p))
    ui.wait_ms(600)
    for i, p in enumerate(positions):
        H.move_pin(ui, i, *p)
    return H.pins(ui)


def read_results(ui, case, steps, meas, tag):
    out = {}
    ui.wait_ms(500)
    out["boundaries"] = boundary_lines(ui)
    out["summary_labels"] = [t for t in H.labels(ui) if "°C" in t or " W" in t][:30]
    ui.shot(f"{tag}_4_results", folder=IMG)
    if case == "plate_cooling":
        return read_transient(ui, meas, tag, out)
    pv = pin_values(ui, meas["pins"], meas["pin_view"], meas.get("pin_clicks"))
    out["pins"] = pv
    ui.shot(f"{tag}_5_probe", folder=IMG)
    out["reference"], out["error"] = {}, {}
    err = lambda a, b: 100.0 * (a - b) / b                                                                         # noqa: E731
    if case in ("slab_fixed", "slab_conv"):
        out["reference"]["q_W"] = meas["q_ref"]
        cold = "Convection to air" if case == "slab_conv" else "Fixed temperature 2"          # (the face the heat leaves through; the window names the conditions)
        qcold = out["boundaries"][cold]["W"]
        out["measured_q_W"] = qcold
        out["error"]["q_percent"] = err(qcold, meas["q_ref"])
        if case == "slab_conv":
            out["measured_T_surface"] = out["boundaries"][cold]["T_avg"]
            out["reference"]["T_surface"] = 20 + meas["q_ref"] / (450.0 * SLAB["w"] ** 2)
            out["error"]["T_surface_K"] = out["measured_T_surface"] - out["reference"]["T_surface"]
        out["profile"] = [dict(x_mm=p["x"], T=p["value"], T_ref=meas["T_ref"](p["x"]), error_K=p["value"] - meas["T_ref"](p["x"])) for p in pv if "x" in p]
    else:
        qin = out["boundaries"].get("Fixed temperature", {}).get("W")
        out["measured_q_W"] = -qin if qin is not None and qin < 0 else qin
        out["reference"]["q_W"] = meas["q_ref"]
        out["error"]["q_percent"] = err(out["measured_q_W"], meas["q_ref"])
        out["reference"]["T_tip"] = meas["T_tip_ref"]
        if pv:
            out["measured_T_tip"] = pv[0]["value"]
            out["error"]["T_tip_K"] = pv[0]["value"] - meas["T_tip_ref"]
    return out


def place_plate_pins(ui, meas):
    """Probe A at the mid plane (x = 0), probe B on the cooled face (x = L): click, then type the exact position. (Moving the time slider clears the probes: they are
    placed again at every time.)"""
    ui.click("results.tab.probe")
    if not ui.find("results.probe").isChecked():
        ui.click("viewbar.probe")
    H.look_from(ui, *meas["pin_view"])
    ui.click_3d((0.0, 0.01, 0.01))
    H.look_from(ui, "x", "+")
    ui.click_3d((PLATE["L"], 0.005, 0.004))          # (not at the middle: the first probe's ball is behind it on the screen; its position is typed below)
    ui.wait_ms(600)
    for i, p in enumerate(meas["pins"]):
        H.move_pin(ui, i, *p)


def read_transient(ui, meas, tag, out):
    """The centre and the cooled face of the wall at three saved times chosen with the time slider (Display tab), read with the probe (Probe tab)."""
    ui.click_step("Results")
    out["times"] = []
    for frac in meas["times"]:
        ui.click("results.tab.display")                  # (the time slider is on the Display tab, the probe list on the Probe tab)
        ui.drag_slider("results.time.slider", frac)
        ui.wait_ms(900)
        label = re.sub(r"<[^>]+>", "", ui.text_of("results.time.label"))
        m = re.search(r"Time ([\d.]+) s", label)
        t = float(m.group(1)) if m else None
        place_plate_pins(ui, meas)
        pv = H.pins(ui)
        row = {"label": label, "t_s": t, "pins": pv}
        if t is not None and len(pv) >= 2:
            row["T_centre_ref"], row["T_surface_ref"] = meas["T_ref"](t, 0.0), meas["T_ref"](t, 1.0)
            row["error_centre_K"] = pv[0]["value"] - row["T_centre_ref"]
            row["error_surface_K"] = pv[1]["value"] - row["T_surface_ref"]
        out["times"].append(row)
        ui.shot(f"{tag}_5_probe_{int(round(frac * 100)):03d}", folder=IMG)
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 2 or a[0] not in CASES:
        print(__doc__)
        sys.exit(2)
    run(a[0], a[1])
