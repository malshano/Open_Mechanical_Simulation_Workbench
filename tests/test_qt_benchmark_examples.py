"""The window and the literature benchmark examples: the start screen lists them (and shows flutter as coming soon, with no way to make or run it), an example opens with its
note in Setup, and after the solve the Results summary shows the result next to the published value."""
import pytest
from qt_support import ctl, from_thread  # noqa: F401


def wait(c, t=600):
    assert from_thread(c.app, lambda: c.wait_idle(t), t + 20)["idle"]
    c._settle()


def test_the_start_screen_lists_the_benchmarks_and_says_flutter_is_coming_soon(ctl):
    ids = {w["id"]: w for w in ctl.widgets("home.")["widgets"]}
    assert "home.soon.aeroelastic_flutter" in ids and "coming soon" in ids["home.soon.aeroelastic_flutter"]["text"].lower()
    assert "home.new.aeroelastic_flutter" not in ids and not [i for i in ids if i.startswith("home.example.aeroelastic_flutter")]
    for study, n_bench in (("static_structural", 3), ("vibration_modal", 2), ("heat_conduction", 5), ("cht_enclosure", 3), ("external_aero", 3), ("topology_optimization", 2)):
        examples = [i for i in ids if i.startswith(f"home.example.{study}.")]
        assert len(examples) == n_bench + 1, (study, examples)            # (the benchmarks and the example that was there before)
    types = {t["key"]: t for t in ctl.do("study.types")["result"]["types"]}
    assert types["aeroelastic_flutter"]["coming_soon"] is True and types["aeroelastic_flutter"]["examples"] == []
    with pytest.raises(ValueError, match="coming soon"):
        ctl.do("study.example", {"study": "aeroelastic_flutter"})
    with pytest.raises(ValueError, match="coming soon"):
        ctl.do("study.new", {"name": "F", "study": "aeroelastic_flutter"})


def test_a_benchmark_example_opens_with_its_note_and_the_result_is_shown_against_the_published_value(ctl):
    ctl.do("study.example", {"study": "static_structural", "example": "bench_cantilever_slender.step"})
    wait(ctl)
    st = ctl.state()["study"]
    assert st["study"] == "static_structural" and st["geometry"] == "ready"
    ids = {w["id"]: w for w in ctl.widgets("")["widgets"]}
    assert "geometry.benchmark" in ids                                  # (the Geometry step says the model is set up)
    ctl.do("step.go", {"step": "setup"})
    ids = {w["id"]: w for w in ctl.widgets("setup.benchmark")["widgets"]}
    text = " ".join(w["text"] or "" for w in ids.values())
    assert "Timoshenko" in text and "1.5268" in text and "Generate mesh" in text and "0.3 %" in text
    assert [b["name"] for b in ctl.engine.state()["bcs"]] == ["Root (fixed)", "Tip load"]
    ctl.do("step.go", {"step": "mesh"})
    ctl.do("mesh.generate")
    wait(ctl)
    ctl.do("step.go", {"step": "solve"})
    ctl.do("solve.run")
    wait(ctl)
    assert ctl.engine.state()["solve"]["status"] == "done"
    ctl.widget_do("solve.results", "click")
    ctl.do("results.tab", {"name": "summary"})
    ids = {w["id"]: w for w in ctl.widgets("results.benchmark")["widgets"]}
    assert "results.benchmark.0.error" in ids, sorted(ids)
    err = ids["results.benchmark.0.error"]["text"]
    assert err.endswith("%") and abs(float(err.replace("%", ""))) < 0.6, err
    assert "1.5268" in ids["results.benchmark.0.literature"]["text"]


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_the_benchmark_note_is_legible_in_both_themes(ctl, theme):
    ctl.do("theme.set", {"mode": theme})
    ctl.do("study.example", {"study": "heat_conduction", "example": "bench_fin_convective_tip.step"})
    wait(ctl)
    ctl.do("step.go", {"step": "setup"})
    from test_qt_theme import best_contrast, visible_controls

    weak = [(i, round(best_contrast(o)[2], 2)) for i, o in visible_controls(ctl) if i.startswith("setup.benchmark") and best_contrast(o)[1] is not None and best_contrast(o)[2] < 3.0]
    assert not weak, weak
    assert ctl.coverage()["complete"]
