"""Literature benchmarks of the Vibration (modal) study, run only through the window (real mouse and keyboard events; see benchmarks/ui/driver.py).

    python benchmarks/ui/run_vibration_modal.py [cantilever_bar | free_free_bar | all] [--meshes 5,3.5,2.7,2.2] [--out folder]

Slow (minutes), needs a display with OpenGL: not part of the normal test suite. Writes benchmarks/results/ui_vibration_modal.json, the pictures
(docs/benchmarks/img/modal_*.jpg) and the transcripts (docs/benchmarks/transcripts/modal_*.txt).

References (E = 210 GPa, nu = 0.3, rho = 7850 kg/m3):
  Euler-Bernoulli beam, bending:  f_n = (lambda_n)^2 / (2 pi L^2) * sqrt(E I / (rho A)),
      clamped-free lambda_n = 1.8751, 4.6941, 7.8548, 10.9955, 14.1372;  free-free lambda_n = 4.7300, 7.8532, 10.9956, 14.1372   [Blevins, Formulas for Natural Frequency and Mode Shape, Table 8-1]
  axial (clamped-free):  f_n = (2n - 1) / (4 L) sqrt(E / rho)                                                                   [Blevins, Table 8-?; Rao, Mechanical Vibrations]
  torsion (clamped-free, rectangular section): f_n = (2n - 1) / (4 L) sqrt(G J / (rho Ip)),  J = b h^3 (1/3 - 0.21 (h/b) (1 - h^4 / (12 b^4)))   [Roark, Table 10.7]
"""
from __future__ import annotations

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
RESULTS = ROOT / "benchmarks" / "results" / "ui_vibration_modal.json"

E, NU, RHO = 210e9, 0.3, 7850.0
G = E / (2 * (1 + NU))
MATERIAL = dict(name="Structural steel 210 GPa", rho=RHO, cp=490.0, k=45.0, E_GPa=210.0, nu=NU, Sy_MPa=250.0)
LAM_CF = [1.87510407, 4.69409113, 7.85475744, 10.99554073, 14.13716839]
LAM_FF = [4.73004074, 7.85320462, 10.99560783, 14.13716549]


def bar_refs(L, b, h, free_free):
    """Reference frequencies (Hz) of a bar L x b (y) x h (z), as {label: f}."""
    A = b * h
    out = {}
    for tag, I in (("bending about y (in the z direction)", b * h ** 3 / 12), ("bending about z (in the y direction)", h * b ** 3 / 12)):
        for n, lam in enumerate(LAM_FF if free_free else LAM_CF, 1):
            out[f"{tag}, mode {n}"] = lam ** 2 / (2 * math.pi * L ** 2) * math.sqrt(E * I / (RHO * A))
    J = b * h ** 3 * (1 / 3 - 0.21 * (h / b) * (1 - h ** 4 / (12 * b ** 4)))
    Ip = (b * h ** 3 + h * b ** 3) / 12
    if free_free:
        out["axial, mode 1"] = 1 / (2 * L) * math.sqrt(E / RHO)
        out["torsion, mode 1"] = 1 / (2 * L) * math.sqrt(G * J / (RHO * Ip))
    else:
        out["axial, mode 1"] = 1 / (4 * L) * math.sqrt(E / RHO)
        out["torsion, mode 1"] = 1 / (4 * L) * math.sqrt(G * J / (RHO * Ip))
    return out


def plate_refs(a, t):          # (not run through the window yet: kept for a later cantilever-plate case; lambda^2 of Leissa 1973 / Blevins Table 11-4 as remembered, to be checked against the book)
    D = E * t ** 3 / (12 * (1 - NU ** 2))
    return {f"plate mode {i + 1} (lambda^2 = {l2})": l2 / (2 * math.pi * a ** 2) * math.sqrt(D / (RHO * t)) for i, l2 in enumerate((3.494, 8.547, 21.44))}


def read_modes(ui) -> list[float]:
    """The 'Mode k - f Hz' lines of the Results summary."""
    from PySide6.QtWidgets import QLabel
    found = {}
    for w in ui.all_widgets():
        if w.isVisible() and isinstance(w, QLabel) or (w.isVisible() and hasattr(w, "text") and callable(w.text)):
            try:
                t = re.sub(r"<[^>]+>", " ", w.text())
            except Exception:  # noqa: BLE001
                continue
            m = re.search(r"Mode\s+(\d+)\s*[-–—]\s*[^\d]*?([\d,]*\.?\d+)\s*Hz", t)
            if m and "Show" not in t[:5]:
                found[int(m.group(1))] = float(m.group(2).replace(",", ""))
    return [found[k] for k in sorted(found)]


def match(freqs, refs, tol_pct=8.0):
    """Each computed frequency against the nearest reference one that was not taken yet (both lists in ascending order)."""
    items = sorted(refs.items(), key=lambda kv: kv[1])
    rows, used = [], set()
    for f in freqs:
        best = min((i for i in range(len(items)) if i not in used), key=lambda i: abs(math.log(f / items[i][1])), default=None)
        if best is None:
            break
        lab, ref = items[best]
        if abs(100 * (f - ref) / ref) > tol_pct:
            rows.append({"computed_Hz": f, "reference": None, "reference_Hz": None, "error_pct": None})      # (no beam-theory mode of this frequency: not compared)
            continue
        used.add(best)
        rows.append({"computed_Hz": f, "reference": lab, "reference_Hz": ref, "error_pct": 100 * (f - ref) / ref})
    return rows


def run_bar(ui, case, meshes):
    free = case == "free_free_bar"
    L, b, h = 200.0, 10.0, 5.0
    refs = bar_refs(L / 1000, b / 1000, h / 1000, free)
    name = "Free-free bar" if free else "Cantilever bar"
    key = case
    flows.new_study(ui, "vibration_modal", name)
    flows.import_model(ui, CAD / "beam_modal.step")
    flows.hide_side_panels(ui)
    ui.click("viewbar.iso")
    ui.shot(f"modal_{key}_1_geometry", folder=IMG)
    ui.click_step("Setup")
    flows.add_material(ui, 1, **MATERIAL)
    if not free:
        flows.add_condition(ui, [flows.face_where(ui, 0, 0.0)], "Fixed support", face_names=["root face (x = 0)"])
    ui.type_into("setup.setting.n_modes", 14 if free else 10)
    ui.click("viewbar.iso")
    ui.shot(f"modal_{key}_2_setup", folder=IMG)
    runs = []
    for i, size in enumerate(meshes):
        ui.click_step("Mesh")
        flows.set_mesh_size(ui, size)
        st = flows.generate_mesh(ui)
        last = i == len(meshes) - 1
        if last:
            ui.click("mesh.cut.y")
            ui.shot(f"modal_{key}_3_mesh", folder=IMG)
            ui.click("mesh.cut.off")
        ui.click_step("Solve")
        t0 = time.time()
        try:
            flows.run_solve(ui)
        except UIError as e:                                   # (a solver refusal is a result too: it is recorded and the next mesh is tried)
            runs.append({"size_max_mm": size, "cells": st["cells"], "nodes": st["nodes"], "failed": str(e)[:400]})
            print(case, size, "FAILED", str(e)[:300], flush=True)
            if last:
                ui.shot(f"modal_{key}_failed_{size}mm", folder=IMG)
            continue
        ui.click_step("Results")
        ui.wait_ms(800)
        ui.click("results.tab.summary")
        freqs = read_modes(ui)
        if last:
            ui.shot(f"modal_{key}_4_results_list", folder=IMG)
            for k in (1, 2):
                if ui.exists(f"results.mode.{k}", patience=0.5):
                    ui.click(f"results.mode.{k}")
                    ui.wait_ms(1200)
                    ui.click("viewbar.iso")
                    ui.shot(f"modal_{key}_5_mode{k}", folder=IMG)
        rows = match(freqs[:10], refs)
        runs.append({"size_max_mm": size, "cells": st["cells"], "nodes": st["nodes"], "solve_seconds": round(time.time() - t0, 1), "modes": rows})
        print(case, size, st["cells"], [(round(r["computed_Hz"], 1), r["reference_Hz"] and round(r["reference_Hz"], 1), r["error_pct"] and round(r["error_pct"], 2)) for r in rows], flush=True)
    return {"reference": refs, "inputs": {"L_mm": L, "b_mm": b, "h_mm": h, "E_GPa": 210, "nu": NU, "rho": RHO, "free_free": free}, "runs": runs}


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("case", nargs="?", default="all")
    ap.add_argument("--meshes", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    work = Path(a.out) if a.out else Path(os.environ.get("TEMP", ".")) / "simwb_bench_modal"
    import shutil
    shutil.rmtree(work, ignore_errors=True)
    if a.case == "all":
        import subprocess
        rc = 0
        for c in ("cantilever_bar", "free_free_bar"):
            rc |= subprocess.call([sys.executable, __file__, c] + (["--meshes", a.meshes] if a.meshes else []) + (["--out", a.out] if a.out else []))
        sys.exit(rc)
    results = {}
    if RESULTS.exists():
        import json
        results = json.loads(RESULTS.read_text(encoding="utf-8")).get("cases", {})
    ui = UI(work / a.case, work / a.case / "shots", transcript_title=f"modal_{a.case}")
    code = 0
    try:
        ui.start()
        meshes = [float(x) for x in a.meshes.split(",")] if a.meshes else ([5.0, 4.2, 3.5, 3.0, 2.5] if a.case == "free_free_bar" else [5.0, 3.5, 2.7, 2.2])
        results[a.case] = run_bar(ui, a.case, meshes)
        ui.save_transcript(TRANS / f"modal_{a.case}.txt")
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        code = 1
        ui.save_transcript(TRANS / f"modal_{a.case}_FAILED.txt")
    finally:
        ui.close()
    from simwb import __version__
    flows.save_json(RESULTS, {"module": "vibration_modal", "version": __version__, "date": time.strftime("%Y-%m-%d"), "cases": results})
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    main(sys.argv[1:])
