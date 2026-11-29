"""Literature benchmarks of the Static structural study, run only through the window (real mouse and keyboard events; see benchmarks/ui/driver.py).

    python benchmarks/ui/run_static_structural.py [cantilever_slender | cantilever_stocky | plate_hole | plate_hole_thin | all] [--meshes 5,3.5,2.5,2.1] [--out folder]

Slow (minutes), needs a display with OpenGL: not part of the normal test suite. Writes benchmarks/results/ui_static_structural.json, the pictures
(docs/benchmarks/img/static_*.jpg) and the transcripts of the actions (docs/benchmarks/transcripts/static_*.txt).

References (E = 210 GPa, nu = 0.3):
  cantilever tip deflection   delta = P L^3 / (3 E I)  + P L / (kappa G A)   Euler-Bernoulli + Timoshenko shear (kappa = 5/6)  [Timoshenko, Strength of Materials]
  cantilever bending stress   sigma(x) = 6 P (L - x) / (b h^2)                                                              [Roark, Table 8.1]
  plate with a hole in tension  Kt = 3 - 3.14 (d/w) + 3.667 (d/w)^2 - 1.527 (d/w)^3 on the net section (Peterson, Stress Concentration Factors; Pilkey, 3rd ed., chart 4.1)
"""
from __future__ import annotations

import os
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
RESULTS = ROOT / "benchmarks" / "results" / "ui_static_structural.json"

E_GPA, NU, RHO, CP, K, SY = 210.0, 0.3, 7850.0, 490.0, 45.0, 250.0
MATERIAL = dict(name="Structural steel 210 GPa", rho=RHO, cp=CP, k=K, E_GPa=E_GPA, nu=NU, Sy_MPa=SY)


def beam_refs(L, b, h, P, stations):
    E, G = E_GPA * 1e3, E_GPA * 1e3 / (2 * (1 + NU))          # MPa
    I, A = b * h ** 3 / 12, b * h
    d_eb = P * L ** 3 / (3 * E * I)
    d_sh = P * L / ((5 / 6) * G * A)
    return {"tip_deflection_EB_mm": d_eb, "tip_shear_mm": d_sh, "tip_deflection_Timoshenko_mm": d_eb + d_sh,
            "root_stress_MPa": 6 * P * L / (b * h ** 2), "stations_MPa": {str(x): 6 * P * (L - x) / (b * h ** 2) for x in stations}}


def kt_peterson(d_over_w):
    r = d_over_w
    return 3.0 - 3.14 * r + 3.667 * r ** 2 - 1.527 * r ** 3


def pct(measured, ref):
    return 100.0 * (measured - ref) / ref


def setup_beam(ui, name, cad, P):
    flows.new_study(ui, "static_structural", name)
    flows.import_model(ui, CAD / cad)
    flows.hide_side_panels(ui)
    ui.click("viewbar.iso")
    ui.shot(f"static_{name_key(name)}_1_geometry", folder=IMG)
    ui.click_step("Setup")
    flows.add_material(ui, 1, **MATERIAL)
    root = flows.face_where(ui, 0, 0.0)
    flows.add_condition(ui, [root], "Fixed support", face_names=["root face (x = 0)"])
    tip = flows.face_where(ui, 0, max(f["centroid"][0] for f in ui.engine.project().faces()))
    flows.add_condition(ui, [tip], "Force", {"fz_N": -P}, face_names=["tip face"])
    ui.click("viewbar.iso")
    ui.shot(f"static_{name_key(name)}_2_setup", folder=IMG)


def name_key(name):
    return name.lower().replace(" ", "_")


def read_results(ui, key, stations, z_top_m, shots=False, tag=""):
    """Results step: the Summary cards, then probes on the top face at the given stations (x in mm)."""
    out = {}
    ui.click_step("Results")
    ui.wait_ms(800)
    ui.click("results.tab.summary")
    out["max_deformation_mm"] = flows.kpi(ui, "max_deformation")[0]
    out["max_von_mises_MPa"] = flows.kpi(ui, "max_von_mises_stress")[0]
    out["details"] = flows.label_text(ui.find("results.details"))
    if shots:
        ui.click("viewbar.iso")
        ui.shot(f"static_{key}_4_results_{tag}", folder=IMG)
    ui.click("results.tab.display")
    if ui.find("results.deform").isChecked():
        ui.toggle("results.deform", False)
    ui.toggle("results.minmax", False)                         # (the Max / Min labels sit over the root and would take the click)
    out["probes_MPa"] = {}
    for x in stations:
        v, pos = flows.probe_at(ui, (x / 1000.0, 0.005, z_top_m))
        out["probes_MPa"][str(x)] = v
        out.setdefault("probe_positions_mm", {})[str(x)] = pos
        if shots and x == stations[len(stations) // 2]:
            ui.shot(f"static_{key}_5_probe_{tag}", folder=IMG)
    return out


def run_beam(ui, case, meshes):
    cfg = {"cantilever_slender": dict(name="Cantilever slender", cad="cantilever_slender.step", L=200, P=100.0),
           "cantilever_stocky": dict(name="Cantilever stocky", cad="cantilever_stocky.step", L=60, P=300.0)}[case]
    L, b, h, P = cfg["L"], 10.0, 10.0, cfg["P"]
    stations = [L * 0.05, L * 0.25, L * 0.5, L * 0.75]
    refs = beam_refs(L, b, h, P, stations)
    setup_beam(ui, cfg["name"], cfg["cad"], P)
    runs = []
    for i, size in enumerate(meshes):
        ui.click_step("Mesh")
        flows.set_mesh_size(ui, size)
        st = flows.generate_mesh(ui)
        last = i == len(meshes) - 1
        if last:
            ui.click("mesh.cut.y")
            ui.shot(f"static_{name_key(cfg['name'])}_3_mesh", folder=IMG)
            ui.click("mesh.cut.off")
        ui.click_step("Solve")
        t0 = time.time()
        flows.run_solve(ui)
        r = read_results(ui, name_key(cfg["name"]), stations, h / 1000.0, shots=last, tag=f"{size}mm")
        r.update({"size_max_mm": size, "cells": st["cells"], "nodes": st["nodes"], "solve_seconds": round(time.time() - t0, 1)})
        r["tip_error_vs_EB_pct"] = pct(r["max_deformation_mm"], refs["tip_deflection_EB_mm"])
        r["tip_error_vs_Timoshenko_pct"] = pct(r["max_deformation_mm"], refs["tip_deflection_Timoshenko_mm"])
        r["peak_stress_error_pct"] = pct(r["max_von_mises_MPa"], refs["root_stress_MPa"])
        # (the click lands within a pixel of the station: the reference is worked out at the X the probe box shows)
        r["station_ref_MPa"] = {x: 6 * P * (L - r["probe_positions_mm"][x][0]) / (b * h ** 2) for x in r["probes_MPa"]}
        r["station_errors_pct"] = {x: pct(v, r["station_ref_MPa"][x]) for x, v in r["probes_MPa"].items()}
        runs.append(r)
        print(case, size, {k: v for k, v in r.items() if k != "details"}, flush=True)
    return {"reference": refs, "inputs": {"L_mm": L, "b_mm": b, "h_mm": h, "P_N": P, "E_GPa": E_GPA, "nu": NU}, "runs": runs}


def run_plate(ui, meshes, variant="plate_hole"):
    """Quarter plate with a 10 mm hole (d/w = 0.2): symmetry supports on x = 0, y = 0 and the mid-plane, the load on x = 75."""
    thin = variant == "plate_hole_thin"
    name = "Plate with a hole thin" if thin else "Plate with a hole"
    key = name_key(name)
    sig_net = 50.0                                            # MPa on the net section
    w, d, t_half = 50.0, 10.0, (0.5 if thin else 1.0)
    quarter_len = 50.0 if thin else 75.0
    gross = sig_net * (w - d) / w                             # MPa on the gross section
    force_quarter = gross * (w / 2) * t_half                  # N on the quarter's end face
    kt = kt_peterson(d / w)
    flows.new_study(ui, "static_structural", name)
    flows.import_model(ui, CAD / f"{variant}.step")
    flows.hide_side_panels(ui)
    ui.click("viewbar.iso")
    ui.shot(f"static_{key}_1_geometry", folder=IMG)
    ui.click_step("Setup")
    flows.add_material(ui, 1, **MATERIAL)
    fx0, fy0, fz0 = flows.face_where(ui, 0, 0.0), flows.face_where(ui, 1, 0.0), flows.face_where(ui, 2, 0.0)
    for fid, nm in ((fx0, "symmetry face x = 0"), (fy0, "symmetry face y = 0"), (fz0, "mid-plane face z = 0")):
        flows.add_condition(ui, [fid], "Frictionless support", face_names=[nm])          # (one condition per face: the CalculiX deck needs one normal per condition)
    fend = flows.face_where(ui, 0, quarter_len / 1000.0)
    flows.add_condition(ui, [fend], "Force", {"fx_N": force_quarter, "fz_N": 0}, face_names=[f"loaded end face x = {quarter_len:g}"])
    ui.click("viewbar.iso")
    ui.shot(f"static_{key}_2_setup", folder=IMG)
    refs = {"Kt_Peterson": kt, "sigma_net_MPa": sig_net, "sigma_max_MPa": kt * sig_net, "d_over_w": d / w,
            "Kt_infinite_plate": 3.0}
    runs = []
    for i, (size, hole) in enumerate(meshes):
        ui.click_step("Mesh")
        flows.set_mesh_size(ui, size)
        if hole:
            size_hole(ui, hole)
        st = flows.generate_mesh(ui)
        last = i == len(meshes) - 1
        if last:
            ui.click("viewbar.z")
            ui.shot(f"static_{key}_3_mesh", folder=IMG)
            ui.click("viewbar.iso")
        ui.click_step("Solve")
        t0 = time.time()
        flows.run_solve(ui)
        ui.click_step("Results")
        ui.wait_ms(800)
        ui.click("results.tab.summary")
        r = {"size_max_mm": size, "hole_size_mm": hole, "cells": st["cells"], "nodes": st["nodes"], "solve_seconds": round(time.time() - t0, 1)}
        r["max_von_mises_MPa"] = flows.kpi(ui, "max_von_mises_stress")[0]
        r["details"] = flows.label_text(ui.find("results.details"))
        r["Kt"] = r["max_von_mises_MPa"] / sig_net
        r["Kt_error_pct"] = pct(r["Kt"], kt)
        ui.click("viewbar.z")
        ui.shot(f"static_{key}_4_results_{size}mm_hole{hole or 0}", folder=IMG if last else Path(os.environ.get("TEMP", ".")))
        runs.append(r)
        print("plate", size, hole, {k: v for k, v in r.items() if k != "details"}, flush=True)
    # the same mesh and loads solved by the other solver (CalculiX), chosen in Setup > Advanced settings: an independent check of the stress recovery
    cc = None
    if os.environ.get("SIMWB_CALCULIX_DIR") or (ROOT.parent / "MechanicalSimulationWorkbench" / "calculix" / "env").exists():
        try:
            ui.click_step("Setup")
            ui.choose("setup.setting.structural_solver", "calculix")
            ui.click_step("Solve")
            flows.run_solve(ui, timeout=900)
            ui.click_step("Results")
            ui.wait_ms(800)
            ui.click("results.tab.summary")
            cc = {"max_von_mises_MPa": flows.kpi(ui, "max_von_mises_stress")[0], "mesh_cells": runs[-1]["cells"]}
            cc["Kt"] = cc["max_von_mises_MPa"] / sig_net
            cc["Kt_error_pct"] = pct(cc["Kt"], kt)
            ui.shot(f"static_{key}_6_calculix_check", folder=IMG)
            print("calculix", cc, flush=True)
        except Exception as e:  # noqa: BLE001
            cc = {"failed": str(e)[:600]}
            print("calculix check failed:", e, flush=True)
    return {"calculix_check": cc, "reference": refs, "inputs": {"w_mm": w, "d_mm": d, "t_mm": 2 * t_half, "sigma_net_MPa": sig_net, "force_on_quarter_N": force_quarter}, "runs": runs}


def size_hole(ui, size_mm):
    """Mesh > Part sizing: pick the hole's face in the 3D view, 'Size the selected faces', then type the cell size for it (changed later: just retyped)."""
    if not ui.exists("mesh.part.pick_faces", patience=0.3):
        ui.click("mesh.parts.toggle")
    if not ui.exists("mesh.part.0.size", patience=0.5):
        ui.click("mesh.part.pick_faces")
        cyl = flows.face_of_type(ui, "Cylinder")
        ui.click_face(cyl[0], name="the hole's face")
        ui.click("mesh.part.add_selected")
        ui.wait_ms(600)
        ui.click("Done", note="click 'Done' under the 3D view to stop picking faces")
    ui.type_into("mesh.part.0.size", size_mm)


def main(argv):
    if "SIMWB_CALCULIX_DIR" not in os.environ and (ROOT.parent / "MechanicalSimulationWorkbench" / "calculix" / "env").exists():
        os.environ["SIMWB_CALCULIX_DIR"] = str(ROOT.parent / "MechanicalSimulationWorkbench" / "calculix")     # (the CalculiX copy of the main folder, only read)
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("case", nargs="?", default="all")
    ap.add_argument("--meshes", default=None, help="comma separated maximum cell sizes in mm (beams)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    work = Path(a.out) if a.out else Path(os.environ.get("TEMP", ".")) / "simwb_bench_static"
    import shutil
    shutil.rmtree(work, ignore_errors=True)
    if a.case == "all":                                        # (one window per process)
        import subprocess
        rc = 0
        for c in ("cantilever_slender", "cantilever_stocky", "plate_hole", "plate_hole_thin"):
            rc |= subprocess.call([sys.executable, __file__, c] + (["--meshes", a.meshes] if a.meshes else []) + (["--out", a.out] if a.out else []))
        sys.exit(rc)
    cases = [a.case]
    results = {}
    if RESULTS.exists():
        import json
        results = json.loads(RESULTS.read_text(encoding="utf-8")).get("cases", {})
    code = 0
    for case in cases:
        ui = UI(work / case, work / case / "shots", transcript_title=f"static_{case}")
        try:
            ui.start()
            if case.startswith("cantilever"):
                meshes = [float(x) for x in a.meshes.split(",")] if a.meshes else [5.0, 3.5, 2.5, 2.1]
                results[case] = run_beam(ui, case, meshes)
            else:
                meshes = [(float(p.split(":")[0]), float(p.split(":")[1]) if ":" in p and float(p.split(":")[1]) > 0 else None) for p in a.meshes.split(",")]                     if a.meshes else [(3.0, 3.0), (3.0, 0.6), (3.0, 0.3), (3.0, 0.15)]
                results[case] = run_plate(ui, meshes, case)
            ui.save_transcript(TRANS / f"static_{case}.txt")
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            code = 1
            ui.save_transcript(TRANS / f"static_{case}_FAILED.txt")
            try:
                ui.shot(f"static_{case}_failure", folder=work)
            except Exception:  # noqa: BLE001
                pass
        finally:
            ui.close()
    from simwb import __version__
    flows.save_json(RESULTS, {"module": "static_structural", "version": __version__, "date": time.strftime("%Y-%m-%d"), "cases": results})
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    main(sys.argv[1:])
