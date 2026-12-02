"""From a converged steady MRF run to a transient sliding-mesh run: one step makes the study (zones sliding, transient, two revolutions) and
the run starts from the MRF solution (Start from), which saves the start-up revolutions."""
import json

import pytest


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    monkeypatch.setenv("SIMWB_AUTO_OPENFOAM", "0")
    import importlib

    import simwb.project as P_

    importlib.reload(P_)
    return P_


def _mrf_study(P, converged=True, rpm=3000.0, status="done", method="mrf"):
    """An external aero study with one MRF zone, a finished run and its case folder (the files the next step looks at)."""
    pr = P.create_project("Prop", "external_aero")
    pr.data["moving_zones"] = [{"name": "prop", "center": [0, 0, 0], "axis": "+z", "radius": 0.1, "length": 0.05, "rpm": rpm,
                                "method": method, "cell_size": None}]
    pr.data["mesh"]["status"] = "ready"
    pr.data["solve"] = {"status": status, "summary": {"convergence": {"converged": converged}}}
    (pr.case_dir).mkdir(parents=True, exist_ok=True)
    (pr.case_dir / "simwb_case.json").write_text(json.dumps({"app": "simpleFoam"}))
    pr.save()
    return pr


def test_the_offer_says_why_it_cannot_be_made(P):
    assert _mrf_study(P).sliding_from_mrf_problem() is None
    assert "Run the steady MRF" in _mrf_study(P, status="none").sliding_from_mrf_problem()
    assert "not settled" in _mrf_study(P, converged=False).sliding_from_mrf_problem()
    assert "no MRF zone" in _mrf_study(P, method="sliding").sliding_from_mrf_problem()
    assert "external aerodynamics" in P.create_project("Plate", "heat_conduction").sliding_from_mrf_problem()
    pr = _mrf_study(P)
    pr.data["settings"]["analysis"] = "transient"
    assert "already a transient" in pr.sliding_from_mrf_problem()
    pr = _mrf_study(P)
    (pr.case_dir / "simwb_case.json").unlink()
    assert "case of the MRF run" in pr.sliding_from_mrf_problem()


def test_the_sliding_study_is_made_from_the_mrf_study_and_the_run_can_start_from_it(P):
    src = _mrf_study(P, rpm=3000.0)
    new = src.sliding_from_mrf()
    assert new.id != src.id and new.data["name"] == "Prop (sliding mesh)"
    z = new.data["moving_zones"][0]
    assert z["method"] == "sliding" and z["rpm"] == 3000.0 and z["radius"] == 0.1          # (the zone is the same one)
    assert new.data["settings"]["analysis"] == "transient"
    assert new.data["settings"]["end_time"] == pytest.approx(0.04)                          # 2 revolutions of 3000 rpm (20 ms each)
    assert new.data["mesh"]["status"] == "ready"                                            # (MRF and sliding zones share the mesh)
    assert new.data["solve"] == {"status": "none"} and not new.case_dir.exists()
    # the MRF study is as it was
    assert src.data["moving_zones"][0]["method"] == "mrf" and src.data["settings"].get("analysis", "steady") == "steady"
    assert src.data["solve"]["status"] == "done"
    # and the new study accepts the MRF study as its start
    assert new.init_source(src.id) == src.case_dir


def test_two_zones_get_two_revolutions_of_the_slower_one(P):
    src = _mrf_study(P)
    src.data["moving_zones"].append({"name": "fan", "center": [0.5, 0, 0], "axis": "+z", "radius": 0.05, "length": 0.03, "rpm": -1500.0,
                                     "method": "mrf", "cell_size": None})
    src.save()
    new = src.sliding_from_mrf("Both")
    assert [z["method"] for z in new.data["moving_zones"]] == ["sliding", "sliding"]
    assert new.data["settings"]["end_time"] == pytest.approx(0.08)                          # 2 x 40 ms (1500 rpm)


def test_it_refuses_a_run_that_has_not_settled_and_makes_nothing(P):
    src = _mrf_study(P, converged=False)
    before = {p["id"] for p in P.list_projects()}
    with pytest.raises(ValueError, match="not settled"):
        src.sliding_from_mrf()
    assert {p["id"] for p in P.list_projects()} == before


def test_the_assistant_tool_makes_the_study_and_says_how_to_run_it(P):
    from simwb import tools as T

    src = _mrf_study(P)
    out = T.call("sliding_from_mrf", src, {"name": "Prop slide"})
    assert "new_project_id" in out and f"init_from='{src.id}'" in out and "transient" in out
    assert T.call("sliding_from_mrf", _mrf_study(P, converged=False), {}).startswith("ERROR")
