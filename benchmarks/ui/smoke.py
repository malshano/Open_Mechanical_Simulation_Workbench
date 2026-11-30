"""Manual smoke test of the UI driver (not in the normal test suite): new static study, import a STEP through the File menu, open Setup.
    python benchmarks/ui/smoke.py <work folder>"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmarks.ui.driver import UI  # noqa: E402

work = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
work.mkdir(parents=True, exist_ok=True)
import gmsh  # noqa: E402
gmsh.initialize()
gmsh.option.setNumber("General.Terminal", 0)
gmsh.model.occ.addBox(0, 0, 0, 100, 10, 10)
gmsh.model.occ.synchronize()
gmsh.write(str(work / "box.step"))
gmsh.finalize()
ui = UI(work / "ws", work / "shots", transcript_title="smoke")
code = 0
try:
    ui.start()
    ui.click("home.new.static_structural")
    ui.type_into("newstudy.name", "Smoke beam", enter=False)
    ui.click("newstudy.create")
    ui.wait_idle()
    ui.import_cad(work / "box.step")
    ui.wait_until(lambda: "faces" in ui.text_of("geometry.info"), 60, "the face count")
    ui.click_step("Setup")
    ui.shot("setup")
    print("OK:", ui.text_of("geometry.info") if ui.exists("geometry.info") else "")
except Exception:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    code = 1
print(ui.transcript())
ui.save_transcript()
sys.stdout.flush()
os._exit(code)
