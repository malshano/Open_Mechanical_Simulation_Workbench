"""Literature benchmarks of the External aerodynamics study, run only through the window (real mouse movements, clicks and typed values; see benchmarks/ui/driver.py).

    python benchmarks/ui/run_external_aero.py [plate | cylinder | naca0012 | all] [--meshes coarse,medium] [--re 40,20] [--out folder]

Slow (many minutes), needs a display with OpenGL and OpenFOAM (SIMWB_OPENFOAM_DIR, SIMWB_MPI_DIR): not part of the normal test suite. Writes
benchmarks/results/ui_external_aero.json, the pictures (docs/benchmarks/img/aero_*.jpg) and the transcripts (docs/benchmarks/transcripts/aero_*.txt).
Takes C:\\Github\\simwb_solver.lock around every solve (the OpenFOAM install and the cores are shared with other jobs).

References (air at 20 C as the program has it: rho = 1.204 kg/m3, mu = 1.825e-5 Pa s, nu = 1.516e-5 m2/s):
  laminar flat plate, mean friction coefficient   Cf = 1.328 / sqrt(Re_L)      [Blasius 1908; Schlichting & Gersten, Boundary-Layer Theory, the same law]
  circular cylinder, steady flow, Re = 20 and 40  Cd = 2.045 and 1.522          [Dennis & Chang 1970, J. Fluid Mech. 42, 471]; wind-tunnel: Tritton 1959, J. Fluid Mech. 6, 547
  NACA 0012 at low angle of attack                Cl, Cd of the wind-tunnel data in Abbott & von Doenhoff, Theory of Wing Sections (1959) and Ladson, NASA TM-4074 (1988)
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from benchmarks.ui import flows  # noqa: E402
from benchmarks.ui.driver import UI, UIError  # noqa: E402

CAD = ROOT / "benchmarks" / "ui" / "cad"
IMG = ROOT / "docs" / "benchmarks" / "img"
TRANS = ROOT / "docs" / "benchmarks" / "transcripts"
RESULTS = ROOT / "benchmarks" / "results" / "ui_external_aero.json"
LOCK = Path(r"C:\Github\simwb_solver.lock")
TMP = Path(os.environ.get("TEMP", "."))

RHO, NU = 1.204, 1.516e-5


def pct(measured, ref):
    return 100.0 * (measured - ref) / ref


class SolverLock:
    """The OpenFOAM install and the cores are shared with other agents: hold C:\\Github\\simwb_solver.lock while a solve runs."""

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"external aero benchmark pid {os.getpid()}".encode())
                os.close(fd)
                return self
            except FileExistsError:
                if time.time() - t0 > 14400:
                    raise UIError("the solver lock stayed taken for four hours")
                time.sleep(20)

    def __exit__(self, *a):
        try:
            LOCK.unlink()
        except FileNotFoundError:
            pass


# ----------------------------------------------------------------------------------------------------------------------------- steps in the window
def set_settings(ui, **kv):
    """Setup step: the flow settings are text boxes and lists in the panel."""
    from PySide6.QtWidgets import QComboBox
    ui.click_step("Setup")
    for key, val in kv.items():
        w = ui.find(f"setup.setting.{key}")
        if isinstance(w, QComboBox):
            ui.choose(f"setup.setting.{key}", val)
        else:
            ui.type_into(f"setup.setting.{key}", val)


def open_section(ui, toggle_id, probe_id):
    if not ui.exists(probe_id, patience=0.4):
        ui.click(toggle_id)
        ui.wait_ms(500)


def set_air_volume(ui, sizes_mm: dict):
    """Geometry step > Air volume: type the box sizes (x/y/z from and to, mm), then Apply."""
    ui.click_step("Geometry")
    for key, val in sizes_mm.items():
        ui.type_into(f"geometry.air.size.{key}", val)
    ui.click("geometry.air.apply")
    ui.wait_ms(1500)
    ui.wait_idle(120)


def mesh_options(ui, preset=None, smart=None, layers=None, edge=None):
    """Mesh step. preset: quick/coarse/medium/fine; smart: Smart sizing check box; layers: (n, growth); edge: factor of 'Refine sharp edges'."""
    ui.click_step("Mesh")
    if preset:
        ui.click(f"mesh.preset.{preset}")
    if smart is not None:
        ui.toggle("mesh.smart", smart)
    if layers:
        def layer_block():
            open_section(ui, "mesh.layers.toggle", "mesh.layers.n")
            ui.type_into("mesh.layers.n", layers[0])
            ui.type_into("mesh.layers.growth", layers[1])
        retry(layer_block)
    if edge:
        def edge_block():
            open_section(ui, "mesh.edges.toggle", "mesh.edges.on")
            ui.wait_until(lambda: "Looking for" not in ui.text_of("mesh.edges.estimate") and "Open this group" not in ui.text_of("mesh.edges.estimate"), 90, "the edge search")
            for _ in range(3):
                if ui.find("mesh.edges.on").isChecked():
                    break
                ui.toggle("mesh.edges.on", True)
                ui.wait_ms(800)
            ui.wait_until(lambda: ui.find("mesh.edges.factor").isEnabled(), 30, "the edge factor box to be enabled")
            ui.type_into("mesh.edges.factor", edge)
        retry(edge_block)


def retry(fn, tries=10):
    """A panel that draws itself again deletes the control a step was about to use: look it up again and redo the step."""
    for i in range(tries):
        try:
            return fn()
        except (RuntimeError, UIError) as e:
            if i == tries - 1 or not ("already deleted" in str(e) or "nothing is under" in str(e) or "covered" in str(e)):
                raise
            ui_wait(2.5)


def ui_wait(sec):
    time.sleep(sec)


def plain(ui, target):
    if not ui.exists(target, patience=0.5):
        return None
    from PySide6.QtWidgets import QLabel
    w = ui.find(target)
    t = re.sub(r"<[^>]+>", " ", w.text()) if isinstance(w, QLabel) else flows.label_text(w)
    return " ".join(t.replace(" ", " ").split())


def mesh_tour_before(ui, key, shots_to, budget_mb=None):
    """The mesh features that need no mesh: the planned cell sizes drawn in the 3D view (size preview), the estimate of the cells and the memory, the memory budget."""
    out = {}
    if os.environ.get("AERO_NO_PREVIEW") != "1":
        retry(lambda: open_section(ui, "mesh.sizes.toggle", "mesh.sizes.show"))
        retry(lambda: ui.toggle("mesh.sizes.show", True))
        ui.wait_ms(2500)
        out["size_preview_text"] = plain(ui, "mesh.sizes.text")
        ui.click("viewbar.fit")
        ui.shot(f"aero_{key}_3a_size_preview", folder=shots_to)
        retry(lambda: ui.toggle("mesh.sizes.show", False))
    out["estimate_text"] = plain(ui, "mesh.estimate")
    out["estimate_detail"] = plain(ui, "mesh.estimate.detail")
    if budget_mb:
        ui.click("mesh.budget.mb")
        ui.type_into("mesh.budget.value", budget_mb)
        ui.wait_ms(2500)
        out["budget_mb"] = budget_mb
        out["budget_state"] = plain(ui, "mesh.budget.state")
        out["budget_changes"] = plain(ui, "mesh.budget.changes")
        ui.shot(f"aero_{key}_3b_budget", folder=shots_to)
    return out


def mesh_tour_after(ui, key, shots_to, report_dir=None, cut="y"):
    """After the mesh: the cut through it coloured by cell size (with its histogram) and by quality, the advisor's score card, the wall layers drawn on the part
    (with the cut switched off), the mesh report."""
    out = {}
    retry(lambda: ui.click("viewbar.fit"))
    retry(lambda: ui.click(f"mesh.cut.{cut}"))
    retry(lambda: ui.drag_slider("mesh.cut_position", 0.5))          # (the cut stays where the last one was left: put it back through the middle of the air box)
    retry(lambda: ui.click("mesh.color.size"))
    ui.wait_ms(600)
    ui.shot(f"aero_{key}_4_mesh_cut_size", folder=shots_to)
    retry(lambda: ui.click("mesh.color.quality"))
    ui.wait_ms(600)
    ui.shot(f"aero_{key}_4b_mesh_cut_quality", folder=shots_to)
    out["verdict"] = plain(ui, "mesh.verdict")
    for name in ("mesh.advisor", "mesh.check.verdict", "mesh.check.table", "mesh.advisor.score", "mesh.advisor.table", "mesh.stats"):
        if ui.exists(name, patience=0.3):
            w = ui.find(name)
            out[name.replace("mesh.", "").replace(".", "_")] = plain(ui, name) if name in ("mesh.advisor.score", "mesh.check.verdict", "mesh.stats") else " ".join(flows.label_text(w).split())
    out["log_tail"] = ui.find("log.messages", patience=0.5).toPlainText()[-900:]
    if ui.exists("mesh.layers.summary", patience=0.5):
        out["layers_summary"] = plain(ui, "mesh.layers.summary")
    if ui.exists("mesh.layers.show", patience=0.5) and ui.find("mesh.layers.show").isEnabled():
        retry(lambda: ui.click("mesh.cut.off"))
        retry(lambda: ui.toggle("mesh.layers.show", True))
        if ui.exists("mesh.layers.zoom", patience=0.5):
            retry(lambda: ui.click("mesh.layers.zoom"))
        ui.wait_ms(1500)
        ui.shot(f"aero_{key}_4c_layers", folder=shots_to)
        retry(lambda: ui.toggle("mesh.layers.show", False))
    if report_dir and os.environ.get("AERO_NO_REPORT") != "1" and ui.exists("mesh.export.html", patience=0.5):
        from benchmarks.ui.helpers import click_and_save_as
        path = Path(report_dir) / f"aero_{key}_mesh_report.html"
        save_report(ui, path)
        out["mesh_report"] = str(path) if path.exists() else None
        out["mesh_report_kb"] = round(path.stat().st_size / 1024) if path.exists() else None
    retry(lambda: ui.click("mesh.cut.off"))
    return out


def save_report(ui, path):
    """Mesh > Mesh report (HTML): the save window is answered by the driver's helper thread; a second helper starts 40 s later in case the first one missed the
    window (it happened twice that the window stayed open for hours)."""
    import threading
    from benchmarks.ui import helpers
    stop = threading.Event()

    def second():
        if not stop.wait(40):
            try:
                helpers._answer_save_dialog(str(Path(path).resolve()), os.getpid(), stop, 300)
            except Exception:  # noqa: BLE001
                pass
    th = threading.Thread(target=second, daemon=True)
    th.start()
    try:
        helpers.click_and_save_as(ui, "mesh.export.html", path, timeout=180)
    finally:
        stop.set()


def run_solve_locked(ui, timeout=7200):
    ui.click_step("Solve")
    with SolverLock():
        t0 = time.time()
        flows.run_solve(ui, timeout=timeout)
    return round(time.time() - t0, 1)


def read_aero(ui, key, shots_to, tag, wall_view=True):
    """Results step > Summary: the numbers on the cards, the y+ line, and (the project's own summary, read only) the force split."""
    out = {}
    ui.click_step("Results")
    ui.wait_ms(1200)
    ui.click("results.tab.summary")
    out["drag_N_card"] = flows.kpi(ui, "drag_force")[0]
    cda = flows.label_text(ui.find("results.kpi.drag_area_cda"))
    out["cda_card_text"] = " ".join(cda.split())
    m = re.search(r"Cd\s+(-?[\d.]+)", cda)
    out["Cd_card"] = float(m.group(1)) if m else None
    if ui.exists("results.kpi.lift_force", patience=0.5):
        out["lift_N_card"] = flows.kpi(ui, "lift_force")[0]
    out["force_bars"] = [plain(ui, f"results.force.{i}") for i in range(3) if ui.exists(f"results.force.{i}", patience=0.3)]
    for name in ("results.walls.verdict", "results.walls.0.text", "results.convergence"):
        if ui.exists(name, patience=0.4):
            out[name.replace("results.", "").replace(".", "_")] = plain(ui, name)
    ui.click("viewbar.fit")
    ui.click("results.tab.summary")
    ui._scroll_into_view(ui.find("results.kpi.drag_force"))          # (the panel is scrolled so that the cards are in the picture)
    ui.wait_ms(400)
    ui.shot(f"aero_{key}_5_results_{tag}", folder=shots_to)
    if wall_view and ui.exists("results.walls.show", patience=0.5):
        ui.click("results.walls.show")
        ui.wait_ms(1500)
        ui.shot(f"aero_{key}_6_yplus_{tag}", folder=shots_to)
    sm = ui.engine.project().data["solve"]["summary"]                    # (read only: the split of the drag into pressure and friction, and the exact numbers)
    out["summary"] = {k: sm.get(k) for k in ("drag_N", "pressure_force_N", "viscous_force_N", "aero_force_N", "Cd_ref_projected_area", "ref_area_m2", "yPlus", "speed_m_s")}
    out["summary"]["coefficients"] = sm.get("coefficients")
    out["summary"]["convergence"] = {k: (sm.get("convergence") or {}).get(k) for k in ("converged", "iterations", "residuals_converged", "outputs_stable")}
    return out


def flow_picture(ui, key, shots_to, tag, field="Velocity", view="viewbar.y"):
    ui.click("results.tab.display")
    ui.choose("results.field", field)
    ui.wait_ms(1200)
    ui.click(view)
    ui.click("viewbar.fit")
    ui.shot(f"aero_{key}_7_{field.lower()}_{tag}", folder=shots_to)


# ----------------------------------------------------------------------------------------------------------------------------- the cases
def run_plate(ui, presets):
    """Laminar flat plate, 1 m long and 0.5 m wide, in air at 3 m/s (Re_L = 2.0e5); sharp leading edge (wedge of half-angle 2.3 deg)."""
    L, B, U = 1.0, 0.5, 3.0
    flows.new_study(ui, "external_aero", "Flat plate")
    flows.import_model(ui, CAD / "flat_plate_1000x500.step")
    flows.hide_side_panels(ui)
    ui.click("viewbar.iso")
    ui.shot("aero_plate_1_geometry", folder=IMG)
    ui.toggle("view.air_box", True)
    ui.click("geometry.air.showall")
    ui.shot("aero_plate_1b_air_volume", folder=IMG)
    ui.toggle("view.air_box", False)
    set_settings(ui, turbulence="laminar", speed=U, iterations=1500)
    ui.click("viewbar.iso")
    ui.shot("aero_plate_2_setup", folder=IMG)
    re_l = U * L / NU
    ref = 1.328 / math.sqrt(re_l)
    q = 0.5 * RHO * U * U
    wet = 2 * L * B
    refs = {"Re_L": re_l, "Cf_Blasius": ref, "q_Pa": q, "wetted_area_m2": wet, "viscous_force_Blasius_N": ref * q * wet}
    runs = []
    for i, preset in enumerate(presets):
        last = i == len(presets) - 1
        mesh_options(ui, preset=preset, smart=False, layers=(12, 1.2), edge=6)
        r = {"preset": preset}
        r["before"] = mesh_tour_before(ui, f"plate_{preset}", IMG, budget_mb=6000 if i == 0 else None)
        st = flows.generate_mesh(ui, timeout=3600)
        r.update(cells=st["cells"], nodes=st["nodes"], mesh_text=st["text"])
        r["after"] = mesh_tour_after(ui, f"plate_{preset}", IMG, report_dir=TMP if last else None)
        r["solve_seconds"] = run_solve_locked(ui)
        r.update(read_aero(ui, "plate", IMG, preset, wall_view=True))
        s = r["summary"]
        visc = abs(s["viscous_force_N"][0])
        r["Cf_total_drag"] = r["drag_N_card"] / (q * wet)                    # (from the number on the card, 3 digits)
        r["Cf_total_drag_exact"] = s["drag_N"] / (q * wet)
        r["Cf_viscous"] = visc / (q * wet)
        r["Cf_viscous_error_pct"] = pct(r["Cf_viscous"], ref)
        r["Cf_total_drag_error_pct"] = pct(r["Cf_total_drag_exact"], ref)
        runs.append(r)
        print("plate", preset, {k: v for k, v in r.items() if k in ("cells", "Cf_viscous", "Cf_viscous_error_pct", "Cf_total_drag_error_pct", "solve_seconds")}, flush=True)
    return {"reference": refs, "runs": runs}


CFG = {"box": "std", "budgets": [5000, 8000], "tag": ""}
BOXES = {"std": {"min.0": -200, "max.0": 400, "min.1": -52.5, "max.1": 52.5, "min.2": -200, "max.2": 200},
         "big": {"min.0": -600, "max.0": 600, "min.1": -52.5, "max.1": 52.5, "min.2": -400, "max.2": 400}}


def run_cylinder(ui, res, presets, out=None):
    """Circular cylinder D = 10 mm, steady laminar flow at Re = res. A 100 mm long cylinder in an air box 105 mm wide (the box must enclose the part with a
    gap of 2 % of its largest size): slip walls on the two sides of the box and on the two ends of the cylinder make it a slice of an endless cylinder."""
    D, span = 0.010, 0.100
    out = {} if out is None else out                      # (filled as the runs finish: a later failure keeps the earlier numbers)
    refs = {20: 2.045, 40: 1.522}
    for re_ in res:
        U = re_ * NU / D
        key = f"cylinder_re{re_}{CFG['tag']}"
        keep = CFG["tag"] == ""                              # (the pictures of the larger box are not kept, only its numbers)
        shots = IMG if keep else TMP
        runs = []
        out[str(re_) + CFG["tag"]] = {"box": CFG["box"], "reference_Cd": refs[re_], "Re": re_, "U_m_s": U, "runs": runs}
        started = False
        for i, preset in enumerate(presets):
            last = i == len(presets) - 1
            if not started:
                flows.new_study(ui, "external_aero", f"Cylinder Re {re_}")
                flows.import_model(ui, CAD / "cylinder_d10_span100.step")
                flows.hide_side_panels(ui)
                big = CFG["box"] != "std"
                set_air_volume(ui, BOXES["std"])
                ui.click("viewbar.iso")
                ui.toggle("view.air_box", True)
                ui.click("geometry.air.showall")
                ui.shot(f"aero_{key}_1_geometry_air", folder=shots)
                set_settings(ui, turbulence="laminar", speed=round(U, 6), iterations=1500, turbulence_intensity=0.1, n_procs=int(os.environ.get('AERO_BENCH_PROCS', '0')))
                slip_walls(ui, key, keep)
                if big:                                  # (the end faces of a cylinder are too small to click in a big box: the conditions are set first and the box is made bigger after)
                    set_air_volume(ui, BOXES[CFG["box"]])
                    pr = ui.engine.project()
                    out[str(re_) + CFG["tag"]]["bcs_after_enlarging"] = [{"name": b.get("name"), "faces": b.get("faces")} for b in pr.data["bcs"]]
                    out[str(re_) + CFG["tag"]]["domain_after_enlarging"] = (pr.data["geometry"].get("info") or {}).get("domain", {}).get("spec")
                started = True
            mode = os.environ.get('AERO_BENCH_PLAIN', '2')     # '' smart + layers (crashes the solver here, see the doc), '1' neither, '2' smart without layers
            mesh_options(ui, preset=preset, smart=mode != '1', layers=None if mode else (10, 1.2))
            r = {"preset": preset, "U_m_s": U}
            r["before"] = mesh_tour_before(ui, f"{key}_{preset}", IMG if keep else TMP, budget_mb=CFG["budgets"][min(i, len(CFG["budgets"]) - 1)])
            st = flows.generate_mesh(ui, timeout=3600)
            r.update(cells=st["cells"], nodes=st["nodes"], mesh_text=st["text"])
            r["after"] = mesh_tour_after(ui, f"{key}_{preset}", IMG if keep else TMP, report_dir=TMP if last else None)
            r["solve_seconds"] = run_solve_locked(ui)
            r.update(read_aero(ui, key, IMG if keep else TMP, preset))
            q = 0.5 * RHO * U * U
            A = D * span
            cd = r["summary"]["drag_N"] / (q * A)
            r.update(Cd=cd, Cd_error_pct=pct(cd, refs[re_]), reference_Cd=refs[re_], q_Pa=q, A_ref_m2=A, Re=U * D / NU)
            if last and keep:
                flow_picture(ui, key, IMG, preset, "Velocity", "viewbar.y")
            runs.append(r)
            print(key, preset, {k: v for k, v in r.items() if k in ("cells", "Cd", "Cd_error_pct", "Cd_card", "solve_seconds")}, flush=True)
    return out


def slip_walls(ui, key, keep=True):
    """Setup: the two side faces of the air box and the two end faces of the cylinder get the condition 'Slip wall (frictionless)' (click the faces in the 3D view)."""
    ui.click_step("Setup")
    ui.toggle("view.air_box", True)
    ui.click("viewbar.iso")
    sides = [flows.face_where(ui, 1, -0.0525, tol=1e-4), flows.face_where(ui, 1, 0.0525, tol=1e-4)]
    flows.add_condition(ui, sides, "Slip wall", face_names=["side face y = -52.5 mm of the air box", "side face y = +52.5 mm of the air box"])
    ui.toggle("view.air_box", False)
    ui.click("viewbar.fit")                          # (with the air box hidden the view fits the cylinder: its end faces are big enough to click)
    caps = [flows.face_where(ui, 1, -0.0500, tol=1e-4), flows.face_where(ui, 1, 0.0500, tol=1e-4)]
    flows.add_condition(ui, caps, "Slip wall", face_names=["end face y = -50 mm of the cylinder", "end face y = +50 mm of the cylinder"])
    ui.toggle("view.air_box", True)
    ui.click("viewbar.y")
    ui.click("viewbar.fit")
    ui.shot(f"aero_{key}_2_setup", folder=IMG if keep else TMP)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("case", nargs="?", default="all")
    ap.add_argument("--meshes", default=None, help="comma separated mesh presets (quick, coarse, medium, fine)")
    ap.add_argument("--re", default="40,20")
    ap.add_argument("--out", default=None)
    ap.add_argument("--box", default="std", help="cylinder air box: std (40 d upstream, 20 d downstream, 20 d sides) or big (60 d up and downstream, 40 d sides)")
    ap.add_argument("--budgets", default="5000,8000", help="memory budget (MB) typed for each mesh of the cylinder")
    a = ap.parse_args(argv)
    CFG.update(box=a.box, budgets=[float(x) for x in a.budgets.split(",")], tag="" if a.box == "std" else "_" + a.box + "box")
    work = Path(a.out) if a.out else TMP / "simwb_bench_aero"
    import shutil
    if a.case == "all":
        import subprocess
        rc = 0
        for c in ("plate", "cylinder", "naca0012"):
            rc |= subprocess.call([sys.executable, __file__, c] + (["--meshes", a.meshes] if a.meshes else []) + ["--re", a.re, "--box", a.box, "--budgets", a.budgets] + (["--out", a.out] if a.out else []))
        sys.exit(rc)
    shutil.rmtree(work / a.case, ignore_errors=True)
    results = {}
    if RESULTS.exists():
        results = json.loads(RESULTS.read_text(encoding="utf-8")).get("cases", {})
    ui = UI(work / a.case, work / a.case / "shots", transcript_title=f"aero_{a.case}")
    code = 0
    try:
        ui.start()
        meshes = a.meshes.split(",") if a.meshes else {"plate": ["coarse", "medium"], "cylinder": ["coarse", "medium"], "naca0012": ["coarse", "medium"]}[a.case]
        if a.case == "plate":
            results["plate"] = run_plate(ui, meshes)
        elif a.case == "cylinder":
            new = {}
            try:
                run_cylinder(ui, [int(x) for x in a.re.split(",")], meshes, new)
            finally:                                         # (a rerun of one mesh replaces that mesh's run and keeps the others; a failure keeps what finished)
                for k, v in new.items():
                    old = results.setdefault("cylinder", {}).get(k)
                    if old and old.get("box") == v.get("box"):
                        kept = [r for r in old["runs"] if r["preset"] not in {n["preset"] for n in v["runs"]}]
                        v["runs"] = sorted(kept + v["runs"], key=lambda r: r["cells"])
                    results["cylinder"][k] = v
        else:
            raise SystemExit("naca0012: not implemented yet")
        ui.save_transcript(TRANS / f"aero_{a.case}.txt")
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        code = 1
        ui.save_transcript(TRANS / f"aero_{a.case}_FAILED.txt")
        try:
            ui.shot(f"aero_{a.case}_failure", folder=work)
        except Exception:  # noqa: BLE001
            pass
    finally:
        ui.close()
    from simwb import __version__
    flows.save_json(RESULTS, {"module": "external_aero", "version": __version__, "date": time.strftime("%Y-%m-%d"), "cases": results})
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    main(sys.argv[1:])
