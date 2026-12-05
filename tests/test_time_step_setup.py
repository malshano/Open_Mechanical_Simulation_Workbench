"""Time step below End time, a suggested step, "Save results every N steps" and "Frames to save" (each works out the other), and the Stop button of
studies that do not look for a shape.

Before: the time step was an Expert setting at the end of the Advanced block, with no suggested value; the number of saved results was one field
("Saved time points") that did not say how often that is; the Stop button kept the words of the last topology run ("Stop and keep this shape")."""
import pytest
from qt_support import ctl, from_thread  # noqa: F401

from simwb import timeplan


def wait(c, t=300):
    assert from_thread(c.app, lambda: c.wait_idle(t), t + 20)["idle"]
    c._settle()


def test_every_and_frames_work_each_other_out():
    assert timeplan.every_from_frames(200, 21) == 10 and timeplan.frames_from_every(200, 10) == 21
    assert timeplan.every_from_frames(5, 21) == 1                                         # (never less than every step)
    assert timeplan.frames_from_every(50000, 1) == timeplan.FRAMES_MAX                    # (the setting's limits)
    assert timeplan.frames_from_every(3, 10) == timeplan.FRAMES_MIN
    for steps, frames in ((1000, 21), (333, 7), (20000, 120), (50, 2)):
        e = timeplan.every_from_frames(steps, frames)
        assert timeplan.frames_from_every(steps, e) == frames                              # (back to the frames asked for)


@pytest.fixture
def heat(ctl):
    c = ctl
    c.do("study.example", {"study": "heat_conduction", "example": "heated_plate.step"})
    wait(c)
    c.do("step.go", {"step": "setup"})
    c.widget_do("setup.setting.analysis", "set", "transient")
    c.widget_do("setup.setting.end_time", "set", "100")
    return c


def num(c, id):
    return float(str(c.widget_do(id)["value"]).replace(",", ""))


def test_the_advice_of_a_heat_run(heat):
    pr = heat.engine.project()
    a = pr.time_step_advice()
    assert a["dt"] == 0.5 and a["steps"] == 200 and a["frames"] == 21 and a["every"] == 10 and a["auto"]
    pr.set_settings(time_step=1.0, n_frames=11)
    a = pr.time_step_advice()
    assert a["steps"] == 100 and a["every"] == 10 and not a["auto"] and not a["same"]
    pr.set_settings(analysis="steady")
    assert pr.time_step_advice() is None


@pytest.mark.parametrize("simple", [False, True])
def test_the_time_step_is_below_the_end_time_in_both_modes(heat, simple):
    c = heat
    c.do("app.mode", {"mode": "simple" if simple else "expert"})
    c._settle()
    ys = {}
    for k in ("end_time", "time_step", "save_every", "n_frames"):
        assert c.widget_do(f"setup.setting.{k}")["visible"], k
        w = c._w(f"setup.setting.{k}")
        ys[k] = w.mapTo(w.window(), w.rect().topLeft()).y()
    assert ys["end_time"] < ys["time_step"] < ys["save_every"] < ys["n_frames"], ys        # (right below the end time)


def test_the_suggested_step_is_shown_and_can_be_used(heat):
    c = heat
    note = c.win.findChildren(type(c._w("setup.setting.time_step")))                      # (the form row exists; the suggestion is its note)
    assert note
    assert c.widget_do("setup.setting.time_step.use")["visible"]
    c.widget_do("setup.setting.time_step.use", "click")
    assert c.engine.project().data["settings"]["time_step"] == 0.5
    assert num(c, "setup.setting.time_step") == 0.5
    with pytest.raises(ValueError):                                                       # (the same as the suggestion: nothing to use)
        c.widget_do("setup.setting.time_step.use")


def test_frames_and_every_follow_each_other(heat):
    c = heat
    pr = c.engine.project()
    assert num(c, "setup.setting.save_every") == 10 and num(c, "setup.setting.n_frames") == 21
    c.widget_do("setup.setting.n_frames", "set", "11")                                    # (frames wanted: every N steps is worked out)
    assert pr.data["settings"]["n_frames"] == 11 and num(c, "setup.setting.save_every") == 20
    c.widget_do("setup.setting.save_every", "set", "5")                                   # (every N steps: the frames are worked out)
    assert pr.data["settings"]["n_frames"] == 41 and num(c, "setup.setting.n_frames") == 41
    c.widget_do("setup.setting.time_step", "set", "2")                                    # (a larger step: fewer steps, the same frames)
    assert pr.data["settings"]["n_frames"] == 41 and num(c, "setup.setting.save_every") == 1
    assert "save_every" not in pr.data["settings"]                                        # (only the frames are stored)


def test_a_study_without_a_time_step_has_no_save_every(ctl):
    c = ctl
    c.do("study.example", {"study": "static_structural"})
    wait(c)
    c.do("step.go", {"step": "setup"})
    assert "setup.setting.save_every" not in {w["id"] for w in c.widgets("setup.setting")["widgets"]}


def test_the_stop_button_keeps_no_words_of_a_shape_run(ctl):
    c = ctl
    c.do("study.example", {"study": "topology_optimization", "example": "topology_bracket.step"})
    wait(c)
    c.do("step.go", {"step": "solve"})
    c._settle()
    assert c._w("solve.stop").text() == "Stop and keep this shape"
    c.do("study.example", {"study": "heat_conduction", "example": "heated_plate.step"})
    wait(c)
    c.do("step.go", {"step": "solve"})
    c._settle()
    assert c._w("solve.stop").text() == "Stop and save results"
    assert "shape" not in c._w("solve.stop").toolTip().lower() and "shape" not in c._w("solve.cancel").toolTip().lower()


def test_a_flow_study_without_a_mesh_still_has_a_step_and_many_frames_are_allowed(ctl, box_step):
    c = ctl
    c.do("study.new", {"name": "Flow", "study": "external_aero"})
    c.do("geometry.import", {"path": str(box_step)})
    wait(c)
    c.do("step.go", {"step": "setup"})
    c.widget_do("setup.setting.analysis", "set", "transient")
    c.widget_do("setup.setting.end_time", "set", "1")
    pr = c.engine.project()
    a = pr.time_step_advice()
    assert a["dt"] and a["steps"] and "first step" in a["why"]                              # (no mesh: the solver's own first step)
    n = round(a["steps"] / 10) + 1
    c.widget_do("setup.setting.save_every", "set", "10")                                      # (more than 201 frames: the old limit)
    assert pr.data["settings"]["n_frames"] == min(n, timeplan.FRAMES_MAX) and pr.data["settings"]["n_frames"] > 201


def test_a_flow_study_gets_no_use_it_for_a_fixed_step_and_a_warning_when_one_is_set(ctl, box_step):
    c = ctl
    c.do("study.new", {"name": "Flow", "study": "external_aero"})
    c.do("geometry.import", {"path": str(box_step)})
    wait(c)
    c.do("step.go", {"step": "setup"})
    c.widget_do("setup.setting.analysis", "set", "transient")
    c.widget_do("setup.setting.end_time", "set", "1")
    with pytest.raises(ValueError):                                                       # (a fixed step ignores the smallest cells: no button)
        c.widget_do("setup.setting.time_step.use")
    from PySide6.QtWidgets import QLabel
    texts = [w.text() for w in c.win.findChildren(QLabel) if w.isVisible()]
    assert any("adjusts the step to keep the Courant number" in t for t in texts)
    c.widget_do("setup.setting.time_step", "set", "0.00001")
    texts = [w.text() for w in c.win.findChildren(QLabel) if w.isVisible()]
    assert any("is not adjusted" in t and "Courant number is far above 1" in t for t in texts)
