"""Literature benchmark of the electronics-cooling (conjugate heat transfer) study: the differentially heated square cavity of de Vahl Davis, run only through the window
(real mouse and keyboard events, see benchmarks/ui/driver.py).

    python benchmarks/ui/run_cht_enclosure.py <Ra> <cell_mm> [--stop-after-setup] [--L=<mm> --depth=<mm> --dT=<K>]

Ra: 1e3 | 1e4 | 1e5 (the cavity of the STEP file `cavity_L<L>.step`, made by cad_make.py, and the temperature difference typed in Setup give that Rayleigh number).
cell_mm: the largest cell typed into 'Advanced sizes' of the Mesh step.

Reference: G. de Vahl Davis, "Natural convection of air in a square cavity: a bench mark numerical solution", Int. J. Numer. Meth. Fluids 3 (1983) 249-264, Pr = 0.71,
walls at T_hot (left) and T_cold (right), the other walls adiabatic, two dimensional, Boussinesq.  Average Nusselt number and the largest velocity on the mid planes
(u L / alpha, v L / alpha):  see REFERENCE below (their Table 1 / the values quoted by every later benchmark).

The model: three bodies in one STEP file, the air (L x depth x L) between a hot and a cold copper plate (3 mm thick, which touch it).  In the window the body 'Air' is chosen as
the air volume, the OUTER faces of the plates are given a fixed temperature (T_mean -/+ dT/2) and the front and back faces of the air are given 'Open side / symmetry (slip,
adiabatic)', which makes the flow two dimensional; the top and bottom are the default adiabatic wall.  The air is a perfect gas of the library (Pr 0.713): its density and
the buoyancy follow from the temperature, so the match with the Boussinesq reference is not exact (see docs/benchmarks/cht_enclosure.md).

A slow manual script (many minutes a run).  It writes the pictures (docs/benchmarks/img), the transcript and benchmarks/results/cht_cavity_Ra<Ra>_<cell>mm[_L<L>d<depth>].json.
"""
from __future__ import annotations

import math
import os
import re
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmarks.ui import helpers as H  # noqa: E402
from benchmarks.ui.driver import UI, UIError  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CAD = ROOT / "benchmarks" / "ui" / "cad"
IMG = ROOT / "docs" / "benchmarks" / "img"
RES = ROOT / "benchmarks" / "results"
LOCK = Path(r"C:\Github\simwb_solver.lock")

PLATE = 3.0                                                    # mm, as in cad_make.cavity
CASES = {1e3: dict(L=17, depth=4), 1e4: dict(L=36, depth=9), 1e5: dict(L=78, depth=20)}
# de Vahl Davis (1983), Pr = 0.71: average Nusselt number, largest horizontal velocity on the vertical mid plane (and its height y/L), largest vertical velocity on
# the horizontal mid plane (and its position x/L); velocities as u L / alpha.
REFERENCE = {1e3: dict(Nu=1.118, Umax=3.649, y_Umax=0.813, Vmax=3.697, x_Vmax=0.178),
             1e4: dict(Nu=2.243, Umax=16.178, y_Umax=0.823, Vmax=19.617, x_Vmax=0.119),
             1e5: dict(Nu=4.519, Umax=34.73, y_Umax=0.855, Vmax=68.59, x_Vmax=0.066)}
# the air of the library, as the solver uses it (simwb/materials.py, simwb/solvers/openfoam/cases.py: perfect gas at p = 1e5 Pa, constant viscosity and Prandtl number)
AIR = dict(mu=1.825e-5, cp=1006.0, Pr=0.713, M=28.96, p=1.0e5)
T_MEAN, G = 20.0, 9.81


def air_props(T_mean_C=T_MEAN):
    T = T_mean_C + 273.15
    rho = AIR["p"] * AIR["M"] * 1e-3 / (8.314462 * T)
    nu = AIR["mu"] / rho
    alpha = nu / AIR["Pr"]
    k = AIR["mu"] * AIR["cp"] / AIR["Pr"]
    return dict(rho=rho, nu=nu, alpha=alpha, k=k, beta=1.0 / T)


def mm(*p):
    return tuple(c * 1e-3 for c in p)


def delta_T_for(Ra, L_mm):
    """The temperature difference (K) that gives the Rayleigh number Ra = g beta dT L^3 / (nu alpha) in the cavity of side L."""
    a = air_props()
    return Ra * a["nu"] * a["alpha"] / (G * a["beta"] * (L_mm * 1e-3) ** 3)


def ref_for(Ra):
    """The benchmark values at Ra: the table's own at 1e3, 1e4, 1e5; between them (a run with another temperature difference) log-log interpolation of Nu and Vmax over the table
    including Ra = 1e6 (Nu 8.800, largest vertical speed 219.36). The interpolated values are marked."""
    if Ra in REFERENCE:
        return REFERENCE[Ra]
    import numpy as np
    pts = {**{k: (v["Nu"], v["Vmax"]) for k, v in REFERENCE.items()}, 1e6: (8.800, 219.36)}
    xs = np.log10(sorted(pts))
    nu = float(10 ** np.interp(np.log10(Ra), xs, [np.log10(pts[k][0]) for k in sorted(pts)]))
    vm = float(10 ** np.interp(np.log10(Ra), xs, [np.log10(pts[k][1]) for k in sorted(pts)]))
    return dict(Nu=nu, Vmax=vm, Umax=None, y_Umax=None, x_Vmax=None, interpolated=True)


def run(Ra, cell_mm, stop_after_setup=False, out_dir=None, L=None, depth=None, dT_override=None):
    Ra = float(Ra)
    case = CASES[Ra]
    default = L is None and depth is None and dT_override is None
    L, depth = int(L or case["L"]), int(depth or case["depth"])
    dT = round(delta_T_for(Ra, L), 4)
    Ra_nominal = Ra
    if dT_override:                      # only the temperature difference changes: the Rayleigh number with it
        Ra = Ra * float(dT_override) / dT
        dT = float(dT_override)
    Th, Tc = T_MEAN + dT / 2, T_MEAN - dT / 2
    tag = f"cht_cavity_Ra{Ra:.0e}_{cell_mm}mm".replace("+0", "").replace("+", "") + ("" if default else f"_L{L}d{depth}" + (f"_dT{dT:g}" if dT_override else ""))
    work = Path(tempfile.mkdtemp(prefix=f"bench_{tag}_"))
    ui = UI(work / "ws", work / "shots", transcript_title=tag)
    result = {"case": "cavity", "Ra": Ra, "Ra_nominal": Ra_nominal, "L_mm": L, "depth_mm": depth, "dT_K": dT, "T_hot_C": Th, "T_cold_C": Tc, "cell_mm": float(cell_mm), "version": H.code_version(), "ok": False,
              "air": air_props()}
    try:
        ui.start()
        H.new_study(ui, "cht_enclosure", f"Heated cavity Ra {int(Ra)}")
        H.import_step(ui, CAD / (f"cavity_L{L}.step" if (L, depth) == (case["L"], case["depth"]) else f"cavity_L{L}_d{depth}.step"))
        ui.wait_ms(1500)
        # the middle body is the air: the Geometry step's 'Air volume' says it is one of the bodies of the file
        ui.choose("geometry.air.mode", "A body in the STEP is the air (duct / enclosure interior)")
        ui.wait_until(lambda: ui.exists("geometry.air.body") and ui.find("geometry.air.body").isEnabled(), 180, "the list of bodies that can be the air")
        body_items = [ui.find("geometry.air.body").itemText(i) for i in range(ui.find("geometry.air.body").count())]
        air = max(body_items, key=lambda t: float(re.search(r"\(([\d.eE+-]+) cm", t).group(1)))
        ui.choose("geometry.air.body", air)
        ui.wait_ms(1500)
        ui.wait_idle(180)
        ui.shot(f"{tag}_1_geometry", folder=IMG)
        result["bodies"] = body_items
        ui.click_step("Setup")
        ui.wait_ms(800)
        # the plates are copper (the air is the 'fluid' of the study: the default, air)
        ui.wait_idle(120)
        mats = []
        for w in ui.all_widgets():
            try:
                wid = str(w.property("wid") or "")
                if re.fullmatch(r"setup\.material\.\d+", wid) and w.isVisible() and w.__class__.__name__ == "QComboBox"                         and any(w.itemText(i) == "Copper" for i in range(w.count())):
                    mats.append(wid)
            except RuntimeError:
                continue
        for wid in mats:
            ui.choose(wid, "Copper")
        # the flow: no fan, gravity down, room temperature = the mean of the two walls, laminar
        H.setting(ui, "air_flow", "natural")
        ui.wait_until(lambda: ui.exists("setup.setting.T_room"), 30, "the room temperature box (it appears with Air flow: natural)")
        H.setting(ui, "T_room", T_MEAN)
        H.setting(ui, "turbulence", "laminar")
        H.setting(ui, "T_initial", T_MEAN)
        H.setting(ui, "iterations", int(os.environ.get("BENCH_ITERATIONS", 8000)))        # (the run stops by itself when the results settle; finer meshes need more than the default 2000)
        # the walls: the outer faces of the plates at the two temperatures
        H.select_face(ui, mm(-PLATE, depth / 2, L / 2), "x", "-")
        i = H.add_condition(ui, "Wall at fixed temperature")
        H.set_param(ui, i, "T", Th)
        H.select_face(ui, mm(L + PLATE, depth / 2, L / 2), "x", "+")
        i = H.add_condition(ui, "Wall at fixed temperature")
        H.set_param(ui, i, "T", Tc)
        # the front and the back of the air: slip, adiabatic (a two dimensional flow)
        H.select_face(ui, mm(L / 2, 0.0, L / 2), "y", "-")
        H.select_face(ui, mm(L / 2, depth, L / 2), "y", "+", add=True)
        H.add_condition(ui, "Open side / symmetry (slip, adiabatic)")
        result["conditions_read_back"] = H.held_faces(ui)
        result["setup_checks"] = [t for t in H.labels(ui) if t.startswith(("Heat", "Total", "Set ", "No ", "Mark", "Body", "Fan"))][:12]
        ui.click("viewbar.iso")
        ui.shot(f"{tag}_2_setup", folder=IMG)
        if stop_after_setup:
            result["stopped"] = "after setup"
            raise KeyboardInterrupt
        result["mesh_stats"] = H.mesh_and_wait(ui, None, float(cell_mm), None)
        ui.shot(f"{tag}_3_mesh", folder=IMG)
        take_lock()
        try:
            result["solver_state"] = solve_and_report(ui, float(os.environ.get("BENCH_SOLVE_TIMEOUT", 5400)))
        finally:
            release_lock()
        ui.shot(f"{tag}_4_solve", folder=IMG)
        ui.click("solve.results")
        ui.wait_ms(2000)
        result.update(read_results(ui, result, tag))
        result["ok"] = True
    except KeyboardInterrupt:
        pass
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


def solve_and_report(ui, timeout):
    """Run, and say what the Solve step shows every minute (the run takes a long time; a run that does not start must be seen)."""
    ui.click_step("Solve")
    ui.click("solve.run")
    t0, last = time.time(), ""
    while time.time() - t0 < timeout:
        ui.wait_ms(3000)
        state = ui.text_of("solve.state")
        if state != last or int(time.time() - t0) % 60 < 3:
            print(f"[{time.time() - t0:5.0f} s] {state} | {ui.text_of('solve.log')[-160:]!r}", flush=True)
            last = state
        if ui.find("solve.results").isEnabled():
            return ui.text_of("solve.state")
        if "ailed" in state:
            raise UIError("the solution failed: " + state)
    raise UIError(f"waited {timeout:.0f} s for the results")


def take_lock(wait_s=float(os.environ.get("BENCH_LOCK_WAIT", 7200))):
    """The other agent runs OpenFOAM too: one solve at a time (a lock file next to the repositories). Waits for it, then creates it (atomically)."""
    t0 = time.time()
    while True:
        try:
            fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"cht benchmark {time.ctime()}".encode())
            os.close(fd)
            return
        except FileExistsError:
            if time.time() - t0 > wait_s:
                raise UIError(f"{LOCK} still exists after {wait_s:.0f} s: another OpenFOAM solve is running")
            time.sleep(20)


def release_lock():
    try:
        LOCK.unlink()
    except FileNotFoundError:
        pass


def read_results(ui, result, tag):
    """The Summary lists the heat each plate gives to the air (hot plate) or takes from it (cold plate) and the largest air speed; the Probe tab reads the speed at the
    places where de Vahl Davis found the largest horizontal speed on the vertical mid plane and the largest vertical speed on the horizontal mid plane."""
    out = {}
    ui.wait_ms(800)
    labels = H.labels(ui)
    out["summary_labels"] = labels[:60]
    ui.shot(f"{tag}_5_results", folder=IMG)
    heat = []
    for t in labels:
        m = re.match(r"^(.+?): ([\d.eE+-]+) W (into the air|taken from the air)$", t)
        if m:
            heat.append(dict(part=m.group(1), W=float(m.group(2)) * (1 if m.group(3) == "into the air" else -1)))
    out["part_heat"] = heat
    vmax = next((float(re.search(r"([\d.]+)\s*m/s", labels[i + 1]).group(1)) for i, t in enumerate(labels) if t.upper() == "MAX AIR SPEED" and i + 1 < len(labels)
                 and re.search(r"([\d.]+)\s*m/s", labels[i + 1])), None)
    out["max_air_speed_m_s"] = vmax
    a, L, depth = air_props(), result["L_mm"] * 1e-3, result["depth_mm"] * 1e-3
    ref = ref_for(result["Ra"])
    out["reference"] = ref
    if heat:
        qh = max(h["W"] for h in heat)
        qc = -min(h["W"] for h in heat)
        out["Q_hot_W"], out["Q_cold_W"] = qh, qc
        out["Nu"] = qh / (a["k"] * result["dT_K"] * depth)
        out["Nu_cold"] = qc / (a["k"] * result["dT_K"] * depth)
        out["Nu_error_percent"] = 100 * (out["Nu"] - ref["Nu"]) / ref["Nu"]
    if vmax is not None:
        out["max_speed_dimensionless"] = vmax * L / a["alpha"]
    # The Probe cannot be used on the air of this study: the drawn result surface has no faces of the air's slip walls (the coloured square is a contour plane, which is not
    # probed), so a click finds nothing. The LINE PLOT can be typed, and its summary line gives the minimum, maximum and mean of the field along it (six digits).
    ui.click("results.tab.probe")
    ui.click("results.line.minmax")                                   # (makes a line on the temperature, which is drawn on the plates; its ends are then typed)
    ui.wait_ms(1500)
    ui.click("results.tab.display")
    ui.choose("results.field", "Velocity")                           # (the line plot follows the field)
    ui.wait_ms(1500)
    if ui.exists("viewbar.section.hide_air") and ui.find("viewbar.section.hide_air").isChecked():      # (the ends of a line slide onto the drawn surface: show the air so that they stay where they are typed)
        ui.click("viewbar.section.hide_air")
        ui.wait_ms(1500)
    ui.click("results.tab.probe")
    lines = {}
    # (Only the horizontal mid line: the ends of a line slide onto the drawn surface, and the air's top and bottom walls are not in it, so a vertical line through the air
    # cannot be typed: the largest horizontal speed on the vertical mid plane is therefore not read.)
    for name, a_, b_ in (("horizontal_midline", (0.0, depth * 500, result["L_mm"] / 2), (result["L_mm"], depth * 500, result["L_mm"] / 2)),):
        for end, pt in (("a", a_), ("b", b_)):
            for ax, v in zip("xyz", pt):
                ui.type_into(f"results.line.{end}.{ax}", f"{v:g}")
        ui.wait_ms(1500)
        ends = [ui.text_of(f"results.line.{e}.{ax}") for e in "ab" for ax in "xyz"]
        lines_ends = ends
        info = ui.text_of("results.line.info")
        m = re.search(r"min ([\d.eE+-]+), max ([\d.eE+-]+), mean ([\d.eE+-]+) (\S+) over ([\d.eE+-]+) mm", info)
        lines[name] = dict(ends_mm=lines_ends, text=info, min=float(m.group(1)), max=float(m.group(2)), mean=float(m.group(3)), unit=m.group(4)) if m else dict(text=info)
        ui.shot(f"{tag}_6_{name}", folder=IMG)
    out["lines"] = lines
    hv = lines["horizontal_midline"].get("max")
    if hv is not None:
        out["Vmax_midline"] = hv * L / a["alpha"]                         # largest speed on the horizontal mid plane (the paper's largest vertical speed, x/L = 0.07 to 0.18)
        out["Vmax_error_percent"] = 100 * (out["Vmax_midline"] - ref["Vmax"]) / ref["Vmax"]
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 2 or float(a[0]) not in CASES:
        print(__doc__)
        sys.exit(2)
    opt = {x.split("=")[0]: x.split("=")[1] for x in sys.argv[1:] if x.startswith("--") and "=" in x}
    run(a[0], a[1], stop_after_setup="--stop-after-setup" in sys.argv, L=opt.get("--L"), depth=opt.get("--depth"), dT_override=opt.get("--dT"))
