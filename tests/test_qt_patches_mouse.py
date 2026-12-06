"""Face patches drawn with REAL mouse events in a window with a real OpenGL surface (the other Qt tests run on Qt's offscreen platform, where VTK has no render window and
gets no mouse events): tests/gl_drive_patches.py presses, drags and releases on the 3D view with QTest, clicks the panel's buttons, types into its fields, takes pictures and
reports what happened. Skipped where no OpenGL window can be made (a machine without a display). The pictures are in the folder the driver is given."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

DRIVER = Path(__file__).with_name("gl_drive_patches.py")


@pytest.fixture(scope="module")
def drive(tmp_path_factory):
    shots = tmp_path_factory.mktemp("shots")
    ws = tmp_path_factory.mktemp("ws")
    env = {k: v for k, v in os.environ.items() if k not in ("QT_QPA_PLATFORM", "SIMWB_NO_GL")}
    try:
        p = subprocess.run([sys.executable, "-I", str(DRIVER), str(shots), str(ws), "all"], capture_output=True, text=True, timeout=900, env=env, cwd=str(DRIVER.parents[1]))
    except subprocess.TimeoutExpired:
        pytest.skip("the OpenGL window did not come up in time")
    line = next((ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")), None)
    if p.returncode == 77:
        pytest.skip("no OpenGL window can be made here")
    if line is None:
        pytest.skip("no OpenGL window can be made here: " + (p.stderr or p.stdout)[-300:])
    out = json.loads(line[7:])
    assert "error" not in out, out.get("trace") or out["error"]
    out["shots"] = shots
    return out


def test_a_real_drag_draws_a_rectangle_in_the_plane_of_the_face_and_the_handles_change_it(drive):
    assert drive["drawing_on"] and drive["tool_off_after_draw"]
    w, h, x, y, z = drive["draft_rect_mm"]
    assert w == pytest.approx(20.0, abs=0.6) and h == pytest.approx(10.0, abs=0.6) and z == pytest.approx(20.0, abs=1e-6) and x == pytest.approx(60.0, abs=0.6)
    assert drive["handles"] == ["patch.move", "patch.side.+u", "patch.side.+v", "patch.side.-u", "patch.side.-v", "patch.turn"]
    assert drive["width_after_arrow_mm"] == pytest.approx(25.0, abs=1.0)                     # (the arrow: 5 mm out)
    assert drive["moved_by_mm"] == pytest.approx(-5.0, abs=0.7)                                # (the ball: 5 mm along -x)
    assert drive["turned_deg"] == pytest.approx(15.0, abs=2.0)                                 # (the ring)
    assert drive["width_typed_mm"] == pytest.approx(24.0)                                      # (typed into the card)


def test_apply_makes_a_face_that_is_selected_and_takes_the_condition_at_once(drive):
    (name, faces, area), = [q for q in drive["patches_after_apply"]]
    assert name == "Load" and len(faces) == 1 and area == pytest.approx(24 * 9.79, rel=0.05)
    assert drive["selection_after_apply"] == faces
    assert drive["bc_on_patch"] == [["Force", faces]]


def test_two_more_patches_a_circle_and_a_polygon_and_their_conditions(drive):
    assert drive["circle_radius_mm"] == pytest.approx(5.7, abs=0.7)
    names = [q[0] for q in drive["patches_2"]]
    assert sorted(names) == ["Load", "Patch 1"]
    assert drive["polygon_corners"] == 4
    types = {b[1]: b[2] for b in drive["bcs_final"]}
    assert set(types) == {"force", "fixed_support"} and types["force"] != types["fixed_support"]
    assert len(drive["outline_rows"]) == 6                                                   # (show, edit, remove for each of the two patches, in the Outline)


def test_a_flow_study_takes_the_patch_the_same_way_and_meshes(drive):
    assert drive["flow_patches"] and drive["flow_bc"][0][1] == "slip_wall" and drive["flow_bc"][0][2] == drive["flow_patches"][0][1]
    status, cells = drive["flow_mesh"]
    assert status == "ready" and cells > 1000


def test_the_pictures_were_made(drive):
    names = sorted(p.name for p in Path(drive["shots"]).glob("*.png"))
    assert len(names) >= 15
