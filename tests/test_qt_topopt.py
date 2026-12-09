"""Topology optimisation in the window: the Setup choices, the checks before the run, the shape drawing itself during the Solve step with its chart and
Stop, and a Results summary that explains itself (what is kept, the threshold, what the colours mean, what to do next)."""
import pytest
from qt_support import ctl, from_thread  # noqa: F401


def wait(c, t=900):
    assert from_thread(c.app, lambda: c.wait_idle(t), t + 20)["idle"]
    c._settle()


@pytest.fixture
def topo(ctl):
    """The bundled example (a bulky bracket): two bolt holes held at one end, a pin hole loaded at the other."""
    c = ctl
    c.do("study.example", {"study": "topology_optimization"})
    wait(c)
    pr = c.engine.project()
    cyl = [f for f in pr.faces() if f["surface_type"] == "Cylinder"]
    pr.add_bc("Bolts", "fixed_support", [f["id"] for f in cyl if f["centroid"][0] < 0.03])
    pr.add_bc("Pin load", "force", [f["id"] for f in cyl if f["centroid"][0] > 0.07], {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -300.0})
    c.engine.changed.emit()
    return c


@pytest.fixture
def thin(ctl):
    """The thin camera mount: its walls are thinner than the smallest feature size, which the window says and offers a remedy for."""
    from qt_support import EXAMPLES
    c = ctl
    c.do("study.new", {"name": "Thin", "study": "topology_optimization"})
    c.do("geometry.import", {"path": str(EXAMPLES / "camera_mount.step")})
    wait(c)
    pr = c.engine.project()
    holes = [f["id"] for f in pr.faces() if f["surface_type"] == "Cylinder"]
    front = [f["id"] for f in pr.faces() if abs(f["normal"][0]) > 0.9 and abs(f["centroid"][0] - 3e-3) < 1e-4]
    pr.add_bc("Bolts", "fixed_support", holes)
    pr.add_bc("Camera", "force", front, {"fx_N": -20.0, "fy_N": 0, "fz_N": 0})
    c.engine.changed.emit()
    return c


def _text(c, id_):
    """The text of a widget or of the labels inside a note card."""
    from PySide6.QtWidgets import QLabel
    w = c._index()[id_]
    return w.text() if isinstance(w, QLabel) else " ".join(x.text() for x in w.findChildren(QLabel))


def _mesh(c):
    c.do("step.go", {"step": "mesh"})
    c.do("mesh.preset", {"preset": "coarse"})
    c.do("mesh.generate")
    wait(c)


def test_setup_asks_for_what_to_keep_in_plain_words_and_offers_a_per_part_choice(topo):
    c = topo
    c.do("step.go", {"step": "setup"})
    for wid_ in ("setup.setting.mass_percent", "setup.setting.member_mm"):
        assert c.widget_do(wid_)["visible"] is True
    body = c.engine.state()["body_list"][0]["id"]
    assert c.widget_do(f"setup.body.{body}.param.optimise")["visible"] is True
    tip = c._index()["setup.setting.mass_percent"].toolTip() + c._index()["setup.setting.member_mm"].toolTip()
    assert "stiffest" in tip and "mesh cells" in tip                                       # (each setting says what it does, in the user's words)
    types = [t["key"] for t in c.do("study.types")["result"]["types"]]
    assert "topology_optimization" in types


def test_before_the_run_the_step_says_what_it_will_need_and_what_blocks_it(topo):
    c = topo
    c.do("step.go", {"step": "solve"})
    assert "mesh" in c._index()["solve.run"].toolTip().lower() and c.widget_do("solve.run")["enabled"] is False
    _mesh(c)
    c.do("step.go", {"step": "solve"})
    note = _text(c, "solve.topopt.preflight")
    assert "Ready" in note and "elements" in note and "GB" in note and "kept solid" in note
    assert "Find the shape" in str(c._index()["solve.run"].text())
    # every part kept solid: nothing to optimise, said before the run with the way out
    body = c.engine.state()["body_list"][0]["id"]
    c.engine.project().set_body(body, optimise="keep solid")
    c.engine.changed.emit()
    c._settle()
    assert "cannot start" in _text(c, "solve.topopt.preflight") and "keep solid" in _text(c, "solve.topopt.preflight")
    assert c.widget_do("solve.run")["enabled"] is False
    c.engine.project().set_body(body, optimise="yes")
    c.engine.changed.emit()
    c._settle()
    assert c.widget_do("solve.run")["enabled"] is True


def test_the_shape_is_found_drawn_and_explained(topo):
    c = topo
    _mesh(c)
    c.do("step.go", {"step": "solve"})
    c.do("solve.run")
    wait(c)
    assert c.engine.state()["solve"]["status"] == "done"
    assert c.widget_do("solve.topopt.chart")["visible"] is True                            # (stiffness, mass and sharpness against the iterations)
    assert c.state()["view"]["overlay"]["name"] == "Density"                               # (the shape itself is in the 3D view, not the CAD model)
    assert c.widget_do("solve.stop")["visible"] is False                                   # (only while it runs)
    c.widget_do("solve.results", "click")
    assert c.state()["window"]["step"] == "results"
    head = _text(c, "results.topopt.headline")
    assert "mass" in head and "stiffness" in head
    for wid_ in ("results.topopt.threshold", "results.topopt.chart", "results.topopt.next"):
        assert c.widget_do(wid_)["visible"] is True
    nxt = _text(c, "results.topopt.next")
    assert "finished part" in nxt                                                          # (honest: not a finished part)
    assert "stress" in _text(c, "results.topopt.headline") and "concept" in _text(c, "results.topopt.headline")
    assert len([w for w in c.widgets("results.topopt.")["widgets"] if w["id"] == "results.topopt.check" and w["visible"]]) == 1     # (the buttons were drawn twice)
    comp = _text(c, "results.topopt.compliance")                                                    # (the compliance itself, the number a paper prints: found missing by the UI benchmark)
    t = c.engine.state()["solve"]["summary"]["topopt"]
    assert f"{t['compliance']:.5g} J" in comp and f"{t['compliance_solid']:.5g} J" in comp and t["compliance"] > t["compliance_solid"]
    assert c.widget_do("results.topopt.check")["visible"] and c.widget_do("results.topopt.stl")["visible"]   # (the way on is under the headline)
    assert "Read before you rely" in _text(c, "results.topopt.cautions")
    shown = _text(c, "results.topopt.threshold.text")
    assert "% of the part's volume" in shown
    ov = c.state()["view"]["overlay"]
    assert ov["kind"] == "scalar" and ov["name"] == "Density"
    # a higher threshold leaves less material in the picture
    before = c.engine.topopt_shown()["share"]
    c.widget_do("results.topopt.threshold", "set", 90)
    assert c.engine.topopt_threshold() == pytest.approx(0.9)
    after = c.engine.topopt_shown()["share"]
    assert after < before
    assert c.state()["view"]["overlay"]["triangles"] <= ov["triangles"]
    # the summary numbers come from the run
    t = c.engine.state()["solve"]["summary"]["topopt"]
    assert 0 < t["stiffness_kept"] < 1 and t["mass_fraction"] == pytest.approx(0.3, abs=1e-6)


def test_stop_keeps_the_shape_so_far(topo, monkeypatch):
    c = topo
    _mesh(c)
    from simwb.topopt import simp
    real = simp.Optimiser.run

    def run(self, on_iter=None, should_stop=None):
        def stop_after_a_few(rec, xb):
            on_iter(rec, xb)
            if rec["iteration"] == 4:
                c.engine.project().stop_solve()                                           # (what the Stop button does)
        return real(self, on_iter=stop_after_a_few, should_stop=should_stop)
    monkeypatch.setattr(simp.Optimiser, "run", run)
    c.do("step.go", {"step": "solve"})
    c.do("solve.run")
    wait(c)
    t = c.engine.state()["solve"]["summary"]["topopt"]
    assert c.engine.state()["solve"]["status"] == "done" and t["stopped"] and t["iterations"] == 4
    assert t["mass_fraction"] == pytest.approx(0.3, abs=1e-6)


def test_the_shape_can_be_checked_and_saved_from_the_results(topo, tmp_path, monkeypatch):
    c = topo
    _mesh(c)
    c.do("step.go", {"step": "solve"})
    c.do("solve.run")
    wait(c)
    c.widget_do("solve.results", "click")
    c.widget_do("results.topopt.check", "click")
    wait(c)
    c._settle()
    res = _text(c, "results.topopt.check.result")
    assert "von Mises" in res and "Stiffness kept" in res and "quadratic" in res
    c.widget_do("results.topopt.threshold", "set", 80)                                      # (moved on: the old check no longer describes the picture, and says so)
    assert "Press the button to check this one" in _text(c, "results.topopt.check.result")
    c.widget_do("results.topopt.sweep", "click")                                            # (the same check at several thresholds, in one table)
    wait(c)
    c._settle()
    table = _text(c, "results.topopt.sweep.result")
    assert all(s in table for s in ("30 %", "50 %", "70 %", "80 %", "Stiffness"))
    out = c.engine.topopt_export_stl(str(tmp_path / "shape.stl"))
    assert out["triangles"] > 100 and (tmp_path / "shape.stl").stat().st_size == 84 + 50 * out["triangles"]
    assert abs(out["volume_change_percent"]) <= 0.5 and out["volume_mm3"] == pytest.approx(out["kept_volume_mm3"], rel=0.005)
    # the buttons say the volume of the file, and how far it is from the material kept
    from simwb.qt.panels import results
    for button, name in (("results.topopt.stl", "b.stl"), ("results.topopt.step", "b.step")):
        monkeypatch.setattr(results.QFileDialog, "getSaveFileName", lambda *a, n=name, **k: (str(tmp_path / n), ""))
        c.widget_do(button, "click")
        said = c.win.statusBar().currentMessage()
        assert (tmp_path / name).exists() and "Volume" in said and "mm³" in said and "from the kept material" in said, said
    # a run that ended off its mass target says so in the headline
    assert "target" not in _text(c, "results.topopt.headline")
    pr = c.engine.project()
    pr.data["solve"]["summary"]["topopt"]["mass_fraction"] = 0.278
    c.engine.changed.emit()
    c._settle()
    assert "27.8 % of the mass (target 30 %)" in _text(c, "results.topopt.headline")
    assert "target was missed" in _text(c, "results.topopt.headline")
    # a sharp shape far from the target, in pieces with no stiffness: the headline says so, with the shown mass, not the density's (found by the UI grader, #78)
    top = pr.data["solve"]["summary"]["topopt"]
    top.update(mass_fraction=top["mass_target"], mass_fraction_threshold=0.01, stiffness_kept=0.0)
    c.engine.changed.emit()
    c._settle()
    head = _text(c, "results.topopt.headline")
    assert "not connected" in head and "target was missed" in head and "1.0 % of the mass (target 30 %)" in head and "A stiff shape" not in head, head
    top["optimiser"] = "beso"                                                          # (beso ends near the target, not on it: not called a miss)
    top["mass_fraction_threshold"] = top["mass_target"]
    top["stiffness_kept"] = 0.5
    c.engine.changed.emit()
    c._settle()
    assert "target was missed" not in _text(c, "results.topopt.headline")


def test_the_verdict_on_a_run_against_its_target():
    from simwb.qt.panels.results import topopt_verdict as v
    ok = {"mass_fraction": 0.40, "mass_fraction_threshold": 0.39, "mass_target": 0.4, "stiffness_kept": 0.6}
    assert not v(ok)["missed"] and not v(ok)["disconnected"] and v(ok)["shown"] == 0.40
    scattered = {"mass_fraction": 0.08, "mass_fraction_threshold": 0.01, "mass_target": 0.08, "stiffness_kept": 0.0, "optimiser": "simp"}
    r = v(scattered)
    assert r["missed"] and r["shape_missed"] and r["disconnected"] and r["shown"] == 0.01        # (the mass tile reads the shape that is shown)
    assert not v(dict(scattered, optimiser="beso"))["missed"]
    assert v(dict(ok, mass_fraction=0.30))["missed"] and not v(dict(ok, mass_fraction=0.30))["shape_missed"]
    assert v(dict(ok, connectivity={"loads_joined": False}))["disconnected"]


def test_the_published_comparison_is_not_shown_for_another_setup():
    from simwb import benchmark_examples as B

    class Pr:
        data = {"benchmark": {"compare": "topopt_mbb", "reference": "r", "accuracy": "a", "expected": [{"value": 191.49}]},
                "solve": {"status": "done", "summary": {"topopt": {"mass_target": 0.08, "compliance": 95.0, "stiffness_kept": 0.0}}}}
    with pytest.raises(ValueError, match="not the published one"):
        B.compare(Pr())
    Pr.data["solve"]["summary"]["topopt"].update(mass_target=0.5, stiffness_kept=0.6)
    assert B.compare(Pr())["rows"][0]["measured"] == pytest.approx(190.0)


def test_the_warnings_sit_under_the_headline_and_the_remedy_button_refines_the_mesh(thin):
    c = thin
    _mesh(c)
    c.do("step.go", {"step": "solve"})
    c.do("solve.run")
    wait(c)
    c.widget_do("solve.results", "click")
    lay = c.win.panels["results"].pages["summary"]
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        order.append((w.property("wid") if w is not None else None))
    assert order.index("results.topopt.headline") < order.index("results.topopt.cautions")        # (what looks odd comes straight after the headline)
    assert c.widget_do("results.topopt.refine")["visible"] is True                                  # (the walls are thinner than the smallest feature: the way out is one click)
    before = c.engine.state()["mesh"]["preset"]
    c.widget_do("results.topopt.refine", "click")
    assert c.state()["window"]["step"] == "mesh" and c.engine.state()["mesh"]["preset"] != before


def test_beso_is_an_expert_choice_that_the_solve_step_names_and_offers_to_install(topo, monkeypatch, tmp_path):
    c = topo
    monkeypatch.setenv("SIMWB_BESO_DIR", str(tmp_path / "no-beso"))                     # (a computer without beso)
    _mesh(c)
    c.engine.project().set_settings(optimiser="beso (slower)")
    c.engine.changed.emit()
    c.do("step.go", {"step": "solve"})
    assert "beso" in _text(c, "solve.solver") and "not installed" in _text(c, "solve.beso.status")
    assert c.widget_do("solve.install.beso")["visible"] is True and c.widget_do("solve.run")["enabled"] is False
    assert "install" in _text(c, "solve.topopt.preflight").lower()
    c.engine.project().set_settings(optimiser="built-in")
    c.engine.changed.emit()
    c.do("step.go", {"step": "solve"})
    assert c.widget_do("solve.install.beso")["visible"] is False and c.widget_do("solve.run")["enabled"] is True


def test_a_mesh_too_large_for_the_built_in_optimiser_offers_beso(topo, monkeypatch):
    from simwb.topopt import simp

    c = topo
    monkeypatch.setattr(simp, "MAX_PAIRS", 10)                                           # (every mesh is now too large for the built-in filter)
    _mesh(c)
    c.do("step.go", {"step": "solve"})
    text = _text(c, "solve.topopt.preflight")
    assert "filter links" in text and "beso can run this mesh" in text and "free" in text
    assert c.widget_do("solve.topopt.use_beso")["visible"] is True and c.widget_do("solve.run")["enabled"] is False
    c.widget_do("solve.topopt.use_beso", "click")
    assert c.engine.state()["settings"]["optimiser"] == "beso (slower)"
    assert c.widget_do("solve.topopt.use_beso")["visible"] is False and "filter links" not in _text(c, "solve.topopt.preflight")
