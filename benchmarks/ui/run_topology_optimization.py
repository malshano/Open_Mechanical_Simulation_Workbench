"""Literature benchmark of the topology optimisation study: the half MBB beam of Andreassen, Clausen, Schevenels, Lazarov and Sigmund, "Efficient topology
optimization in MATLAB using 88 lines of code", Struct Multidisc Optim 43 (2011) 1-16, run only through the window (real mouse and keyboard events, see
benchmarks/ui/driver.py).

    python benchmarks/ui/run_topology_optimization.py <mesh> <radius_mm> [max_iterations] [--cell=<mm>]

mesh: '60x20' | '150x50' | '300x100' (cells along the half beam and in its height; one cell is 1 mm, the STEP file is made by benchmarks/ui/cad_make.py).
radius_mm: the 'Smallest feature size' typed in Setup, the filter radius in mm = cells (the paper uses 0.03 x nx cells for the Heaviside filter, 0.04 x nx for the sensitivity
and density filters; PUBLISHED_MBB in simwb/topopt/literature.py has the printed values).

The STEP file holds the whole beam (2 nx x 2 mm x nz); two symmetry planes of the window cut it at the middle (x = nx, the mid-span, as in the paper) and half way through the
thickness (y = 1 mm): the model that is optimised is the paper's half beam, half of its thickness. The material is a unit-like one typed into the material dialog (E = 2 GPa, nu = 0.3), the load is 1000 N on the model's half, which gives
c = F_full^2 / (E t) * c_paper = (2000 N)^2 / (2 GPa x 2 mm) = 1 times the dimensionless compliance of the paper; the window shows half of it for the half model, so the
dimensionless compliance is twice the value the window reports.

A slow manual script (minutes for 60x20 and 150x50). It writes pictures (docs/benchmarks/img), a transcript and benchmarks/results/topopt_mbb_<mesh>_r<radius>[_cell<mm>].json.
"""
from __future__ import annotations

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

TIMEOUT = float(os.environ.get("BENCH_SOLVE_TIMEOUT", 1800))      # seconds the script waits for the optimisation
MATERIAL = dict(name="Unit stiffness (E = 2 GPa)", rho=1000.0, cp=1000.0, k=1.0, E=2.0, nu=0.3)
FORCE_N = 1000.0                       # on the half model (2000 N on the whole thickness): see the module text
PUBLISHED = {"60x20": {"density": 233.71, "sensitivity": 216.81, "heaviside": 189.14}, "150x50": {"density": 235.73, "sensitivity": 219.52, "heaviside": 191.49},
             "300x100": {"density": 238.31, "sensitivity": 222.29, "heaviside": 193.24}}


def run(mesh, radius, max_iter=None, out_dir=None, cell=1.0):
    nx, nz = (int(v) for v in mesh.split("x"))
    work = Path(tempfile.mkdtemp(prefix=f"bench_mbb_{mesh}_"))
    tag = f"topopt_mbb_{mesh}_r{radius}".replace(".", "p") + ("" if float(cell) == 1.0 else f"_cell{cell}".replace(".", "p"))
    ui = UI(work / "ws", work / "shots", transcript_title=tag)
    result = {"case": "mbb", "mesh": mesh, "radius_mm": float(radius), "cell_mm": float(cell), "version": H.code_version(), "ok": False}
    try:
        ui.start()
        H.new_study(ui, "topology_optimization", f"Half MBB beam {mesh}")
        H.import_step(ui, CAD / f"mbb_{mesh}.step")
        ui.shot(f"{tag}_1_geometry", folder=IMG)
        ui.click_step("Setup")
        # the material, typed in the material dialog
        ui.click("setup.materials.open")
        ui.click("materials.library.add")
        ui.type_into("materials.dialog.name", MATERIAL["name"], enter=False)
        for key in ("rho", "cp", "k", "E", "nu"):
            ui.type_into(f"materials.dialog.{key}", MATERIAL[key], enter=False)
        ui.click("materials.dialog.ok")
        ui.wait_ms(400)
        ui.click("materials.library.close")
        ui.wait_ms(300)
        ui.choose("setup.material.1", MATERIAL["name"])
        # the two mirror planes: across x through the middle of the beam, across y through the middle of its thickness; each keeps the +side
        for key, pos in (("x", nx), ("y", 1)):
            ui.click(f"setup.sym.add_{key}")
            ui.wait_ms(600)
            ui.type_into("setup.sym.draft.pos", str(pos))
            if f"+{key}" not in ui.text_of("setup.sym.draft.keeps"):
                ui.click("setup.sym.draft.flip")
            ui.click("setup.sym.draft.set")
            ui.wait_ms(2000)
            ui.wait_idle(120)
        result["mirror_planes"] = [t for t in H.labels(ui) if t.startswith("keeps")]
        # the load on the patch at the top of the mirror plane, the roller under the far end: small faces, so the view is zoomed to them first
        H.look_from(ui, "z", "+")
        top = ((nx + 0.5) * 1e-3, 1.5e-3, nz * 1e-3)
        H.zoom_to(ui, top)
        ui.click_3d(top)
        ui.wait_ms(500)
        i = H.add_condition(ui, "Force")
        H.set_param(ui, i, "fz_N", -FORCE_N)
        ui.click("viewbar.fit")
        H.look_from(ui, "z", "-")
        bottom = ((2 * nx - 0.5) * 1e-3, 1.5e-3, 0.0)
        H.zoom_to(ui, bottom)
        ui.click_3d(bottom)
        ui.wait_ms(500)
        H.add_condition(ui, "Frictionless support")
        ui.click("viewbar.fit")
        # what to keep and the smallest feature
        H.setting(ui, "mass_percent", 50)
        H.setting(ui, "member_mm", radius)
        if max_iter:
            ui.click("setup.advanced.toggle")
            H.setting(ui, "max_iterations", max_iter)
        result["conditions_read_back"] = H.held_faces(ui)
        ui.click("viewbar.iso")
        ui.shot(f"{tag}_2_setup", folder=IMG)
        # mesh: cells of 1 mm everywhere (largest and smallest cell both 1 mm)
        result["mesh_stats"] = H.mesh_and_wait(ui, None, float(cell), float(cell))
        ui.shot(f"{tag}_3_mesh", folder=IMG)
        ui.click_step("Solve")
        result["preflight"] = " ".join(H.labels(ui, "elements") + H.labels(ui, "Ready"))[:400]
        try:
            ui.wait_until(lambda: ui.find("solve.run").isEnabled(), 90, "the Find the shape button (the check of the run takes a few seconds)")
        except UIError:
            result["preflight_blocked"] = " ".join(H.labels(ui, "cannot start") + H.labels(ui, "Fix before"))[:600]
            raise
        ui.click("solve.run")
        ui.wait_ms(1500)
        wait_for_run(ui)
        result["solve_state_text"] = ui.text_of("solve.state")
        result["solver_state"] = ui.text_of("solve.state")
        ui.shot(f"{tag}_4_solve", folder=IMG)
        ui.click("solve.results")
        ui.wait_ms(2000)
        result.update(read_results(ui, nx, nz, tag))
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


def wait_for_run(ui):
    """Wait for the optimisation, looking at the window every few seconds only (a busy wait that walks all widgets many times a second slows the job thread down), and say
    how far it is: the 'Solve' step shows the iteration in its progress text."""
    t0, last = time.time(), ""
    while time.time() - t0 < TIMEOUT:
        ui.wait_ms(4000)
        state = ui.text_of("solve.state")
        if state != last:
            print(f"[{time.time() - t0:5.0f} s] {state}", flush=True)
            last = state
        if ui.find("solve.results").isEnabled() or "ailed" in state:
            return
    raise UIError(f"waited {TIMEOUT:.0f} s for the optimisation to finish (last state: {last})")


def read_results(ui, nx, nz, tag):
    out = {}
    print("reading the results", flush=True)
    ui.click("results.tab.summary")
    ui.wait_ms(800)
    out["headline"] = " ".join(H.labels(ui, "A stiff shape"))[:300]
    comp = " ".join(H.labels(ui, "Compliance"))
    out["compliance_text"] = comp
    m = re.search(r"([\d.e+-]+) J for this shape, ([\d.e+-]+) J for the solid", comp)
    if m:
        out["window_compliance_J"], out["window_solid_compliance_J"] = float(m.group(1)), float(m.group(2))
        out["compliance_dimensionless"] = 2.0 * out["window_compliance_J"]          # (the window models half the thickness: the paper's number is for the whole slab)
        out["solid_dimensionless"] = 2.0 * out["window_solid_compliance_J"]
    out["tiles"] = [t for t in H.labels(ui) if re.search(r"cells wide|settled|limit reached|of the solid part|g\)", t)][:8]
    ui.shot(f"{tag}_5_results", folder=IMG)
    # the shape from the side (the view bar's Y button), at the usual threshold of 50 % (the slider of the Results step)
    H.look_from(ui, "y", "-")
    ui.drag_slider("results.topopt.threshold", 0.5)
    ui.wait_ms(1000)
    out["threshold_text"] = " ".join(H.labels(ui, "At this threshold"))
    out["threshold_value"] = ui.text_of("results.topopt.threshold.value")
    ui.shot(f"{tag}_6_shape", folder=IMG)
    # the shape as an STL file: the Save as STL button opens the system's save dialog, answered like the import dialog
    stl = Path(tempfile.mkdtemp(prefix="bench_stl_")) / f"{tag}.stl"
    if os.environ.get("BENCH_SKIP_STL"):               # (the save dialog did not open in two runs of the finer meshes: those runs skip this step, the json says so)
        out["stl_status"] = "skipped (BENCH_SKIP_STL)"
    else:
        print("saving the STL", flush=True)
        H.click_and_save_as(ui, "results.topopt.stl", stl, timeout=600.0)
        ui.wait_ms(1500)
        out["stl_status"] = ui.win.statusBar().currentMessage()
    out["stl_bytes"] = stl.stat().st_size if stl.exists() else None
    if stl.exists():
        out["stl_triangles"] = (stl.stat().st_size - 84) // 50
        import shutil
        keep = RES / "shapes"
        keep.mkdir(parents=True, exist_ok=True)
        shutil.copy(stl, keep / stl.name)
    # the check with the quadratic elements of the Static structural study
    print("the check", flush=True)
    ui.click("results.topopt.check")
    ui.wait_ms(1500)
    ui.wait_idle(600)
    try:
        ui.wait_until(lambda: ui.exists("results.topopt.check.result"), 600, "the result of the check")
    except UIError as e:                                  # (the numbers read before are kept; the check of the finer meshes took longer than two minutes)
        out["check_error"] = str(e)
        return out
    out["check_text"] = " ".join(H.labels(ui, "stiff"))[:900]
    out["check_result"] = H.card_text(ui, "results.topopt.check.result") if ui.exists("results.topopt.check.result") else ""
    ui.shot(f"{tag}_7_check", folder=IMG)
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    cell = next((x.split("=")[1] for x in sys.argv[1:] if x.startswith("--cell=")), "1.0")
    if len(a) < 2:
        print(__doc__)
        sys.exit(2)
    run(a[0], a[1], int(a[2]) if len(a) > 2 else None, cell=float(cell))
