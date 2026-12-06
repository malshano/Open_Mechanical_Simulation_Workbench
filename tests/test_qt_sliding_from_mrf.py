"""The Solve step offers the sliding-mesh study after a converged steady MRF run; the button makes it, opens it on the Solve step and sets Start from."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from qt_support import ctl, from_thread  # noqa: F401
from PySide6.QtTest import QTest


@pytest.fixture
def mrf(ctl):
    """An open external aero study with an MRF zone and a converged finished run (its files faked: nothing is solved here)."""
    ctl.do("study.new", {"name": "Prop", "study": "external_aero"})
    pr = ctl.engine.project()
    pr.data["moving_zones"] = [{"name": "prop", "center": [0, 0, 0], "axis": "+z", "radius": 0.1, "length": 0.05, "rpm": 3000.0,
                                "method": "mrf", "cell_size": None}]
    pr.data["mesh"]["status"] = "ready"
    pr.data["solve"] = {"status": "done", "summary": {"convergence": {"converged": True}}}
    pr.case_dir.mkdir(parents=True, exist_ok=True)
    (pr.case_dir / "simwb_case.json").write_text(json.dumps({"app": "simpleFoam"}))
    pr.save()
    ctl.src_id = pr.id
    ctl.engine.changed.emit()
    QTest.qWait(400)
    ctl.do("step.go", {"step": "solve"})
    QTest.qWait(400)
    return ctl


def _visible(c, wid):
    return any(w["id"] == wid and w.get("visible") for w in c.widgets("solve.sliding")["widgets"])


def test_the_button_makes_the_sliding_study_and_starts_from_the_mrf_one(mrf):
    c = mrf
    assert _visible(c, "solve.sliding")
    c.widget_do("solve.sliding", "click")
    QTest.qWait(700)
    st = c.engine.state()
    assert st["id"] != c.src_id and st["name"] == "Prop (sliding mesh)"
    assert c.win.step == "solve"
    assert st["settings"]["analysis"] == "transient" and st["moving_zones"][0]["method"] == "sliding"
    assert c.win.panels["solve"].init_from == c.src_id                              # (Start from is set: press Run)
    combo = c.widget_do("solve.init_from")["value"]
    assert "Prop" in combo["text"] and "Uniform flow" in combo["items"]
    assert not _visible(c, "solve.sliding")                                         # (it is a transient run now: no further offer)


def test_the_api_action_does_the_same(mrf):
    c = mrf
    r = c.do("solve.sliding_from_mrf")["result"]
    assert r["start_from"] == c.src_id and r["analysis"] == "transient" and r["project"] == c.engine.pid
    QTest.qWait(500)
    assert c.win.panels["solve"].init_from == c.src_id


def test_no_offer_before_the_run_has_settled(mrf):
    c = mrf
    pr = c.engine.project()
    pr.data["solve"]["summary"]["convergence"]["converged"] = False
    pr.save()
    c.engine.changed.emit()
    QTest.qWait(400)
    assert not _visible(c, "solve.sliding")
    with pytest.raises(Exception, match="not settled"):
        c.do("solve.sliding_from_mrf")
