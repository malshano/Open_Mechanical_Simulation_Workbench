"""One benchmark example, end to end in the real native window, with real mouse clicks: press the example's button on the start screen, look at the Setup step (the
literature note), Generate mesh, Run the simulation, read the card that compares the result with the published value. Nothing sets the study up through the engine.

    python benchmarks/ui/run_example_flow.py <study> <example file> [--shots DIR]
    e.g. python benchmarks/ui/run_example_flow.py static_structural bench_cantilever_slender.step

Needs a display with OpenGL. Writes pictures example_<name>_*.jpg (default: docs/benchmarks/img), the numbered actions (docs/benchmarks/transcripts/example_<name>.txt) and
benchmarks/results/example_<name>.json with what the window showed. The solver lock (C:\\Github\\simwb_solver.lock) is taken for a flow study.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from benchmarks.ui import flows  # noqa: E402
from benchmarks.ui.driver import UI  # noqa: E402

LOCK = Path(r"C:\Github\simwb_solver.lock")


def start_screen(argv):
    """Pictures of the start screen only: the top (the benchmark buttons) and the bottom (the flutter card, 'Flutter: coming soon'). The page is scrolled with its own scroll bar."""
    shots = Path(argv[argv.index("--shots") + 1]) if "--shots" in argv else ROOT / "docs" / "benchmarks" / "img"
    work = Path(tempfile.mkdtemp(prefix="example_start_"))
    ui = UI(work / "ws", work / "shots", transcript_title="example_start_screen")
    try:
        ui.start()
        ui.win.resize(1500, 1100)
        ui.wait_ms(600)
        bar = ui.win.home.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        ui.wait_ms(600)
        ui.shot("example_start_screen_bottom_flutter_coming_soon", folder=shots)
        res = {"flutter_label": ui.text_of("home.soon.aeroelastic_flutter"), "new_buttons": sum(1 for w in ui.all_widgets() if str(w.property("wid") or "").startswith("home.new."))}
        print(res)
        flows.save_json(ROOT / "benchmarks" / "results" / "example_start_screen.json", res)
    finally:
        sys.stdout.flush()
        os._exit(0)


def main(argv):
    if argv[0] == "start":
        return start_screen(argv)
    study, example = argv[0], argv[1]
    shots = Path(argv[argv.index("--shots") + 1]) if "--shots" in argv else ROOT / "docs" / "benchmarks" / "img"
    name = example.replace(".step", "").replace("bench_", "")
    from simwb import studies

    index = studies.STUDIES[study]["examples"].index(example)
    work = Path(tempfile.mkdtemp(prefix=f"example_{name}_"))
    ui = UI(work / "ws", work / "shots", transcript_title=f"example_{name}")
    res = {"study": study, "example": example, "ok": False}
    flow = study in ("external_aero", "cht_enclosure")
    try:
        ui.start()
        ui.shot(f"example_{name}_1_start_screen", folder=shots)
        ui.click(f"home.example.{study}.{index}", note=f"click the example button '{example}' on the card of the study")
        ui.click("newstudy.create")                                         # (the dialog that asks where to save the study: its default name and folder)
        ui.wait_ms(1500)
        ui.wait_idle(120)
        flows.hide_side_panels(ui)
        ui.click_step("Setup")
        ui.wait_ms(600)
        res["setup_note"] = ui.text_of("setup.benchmark.problem")
        res["setup_expected"] = [ui.text_of(f"setup.benchmark.expected.{i}") for i in range(3) if ui.exists(f"setup.benchmark.expected.{i}", patience=0.2)]
        res["setup_steps"] = ui.text_of("setup.benchmark.steps")
        ui.shot(f"example_{name}_2_setup_note", folder=shots)
        ui.click_step("Mesh")
        ui.wait_ms(500)
        st = flows.generate_mesh(ui, timeout=3600)
        res["mesh"] = st
        ui.shot(f"example_{name}_3_mesh", folder=shots)
        ui.click_step("Solve")
        if flow:
            LOCK.write_text("example flow run", encoding="utf-8")
        try:
            t0 = time.time()
            res["solve_state"] = flows.run_solve(ui, timeout=3600)
            res["solve_seconds"] = round(time.time() - t0, 1)
        finally:
            if flow:
                LOCK.unlink(missing_ok=True)
        ui.click_step("Results")
        ui.wait_ms(1200)
        ui.click("results.tab.summary")
        ui.wait_ms(800)
        rows = []
        for i in range(4):
            if ui.exists(f"results.benchmark.{i}.error", patience=0.4):
                rows.append({k: ui.text_of(f"results.benchmark.{i}.{k}") for k in ("label", "measured", "literature", "error")})
        res["comparison"] = rows
        ui.shot(f"example_{name}_4_result_card", folder=shots)
        res["ok"] = bool(rows)
    except Exception:  # noqa: BLE001
        res["error"] = traceback.format_exc()
        print(res["error"])
        try:
            ui.shot(f"example_{name}_failure", folder=work)
        except Exception:  # noqa: BLE001
            pass
    (ROOT / "docs" / "benchmarks" / "transcripts").mkdir(parents=True, exist_ok=True)
    ui.save_transcript(ROOT / "docs" / "benchmarks" / "transcripts" / f"example_{name}.txt")
    flows.save_json(ROOT / "benchmarks" / "results" / f"example_{name}.json", res)
    print(json.dumps(res, indent=1, default=str))
    sys.stdout.flush()
    os._exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
