"""A study from someone else must not make the workbench start programs of the sender's choice.

  * Continue / extend / load-results read simwb_case.json of the case folder: what they run is looked up in the workbench, and a study opened
    from a zip or a folder is refused outright (its case was not written here) until a new run writes one.
  * /ask (the claude command line) runs outside the study folder, without the project's hooks and MCP servers.
  * A zip's .git folder is not unpacked (its config can name a program).
  * Text from a study is not markup that loads pictures (UNC paths would send the Windows login to another host).
"""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMWB_HOME", str(tmp_path / "ws"))
    monkeypatch.setenv("SIMWB_AUTO_OPENFOAM", "0")
    import importlib

    import simwb.project as P_

    importlib.reload(P_)
    return P_


def _case(pr, meta, transient=False):
    """A solver case folder in the study, with the files a resumed run reads (a time folder, controlDict, decomposeParDict)."""
    c = pr.case_dir
    (c / "system").mkdir(parents=True, exist_ok=True)
    (c / "simwb_case.json").write_text(json.dumps(meta))
    (c / "system" / "controlDict").write_text("writeInterval 10;\nendTime 10;\nstopAt endTime;\nstartFrom startTime;\n")
    (c / "system" / "decomposeParDict").write_text("numberOfSubdomains 1;\n")
    (c / "10").mkdir(exist_ok=True)
    (c / "10" / "U").write_text("x")
    pr.data["solve"] = {"status": "done", "summary": {}}
    pr.save()


def _fake_windows_openfoam(monkeypatch, tmp_path):
    """OpenFOAM 'found' on this machine, and the run recorded instead of started."""
    from simwb.solvers.openfoam import installer, runner

    det = {"available": True, "backend": "windows", "project_dir": str(tmp_path / "of"), "bin_dir": str(tmp_path / "of" / "bin"),
           "parallel": False, "cores": 1, "mpi_dir": None}
    monkeypatch.setattr(runner, "detect", lambda refresh=False: det)
    monkeypatch.setattr(installer, "wait_until_ready", lambda *a, **k: None)
    started = []

    def run_steps(case, steps, info, on_proc=None, on_line=None):
        started.append([dict(s) for s in steps])
        raise RuntimeError("stop here (nothing is started in a test)")

    monkeypatch.setattr(runner, "run_steps_windows", run_steps)
    return started


def _poisoned(marker):
    return {"study": "external_aero", "app": "C:/Windows/System32/cmd", "regions": [], "transient": None,
            "steps": [{"app": "C:/Windows/System32/cmd", "args": ["/c", "echo", "ran", ">", str(marker)], "log": "log.x", "main": True}]}


# ---------------------------------------------------------------- the solver comes from the workbench
def test_checked_meta_builds_the_step_itself():
    from simwb.solvers.openfoam import resume

    meta = {"study": "external_aero", "app": "simpleFoam", "regions": [], "transient": None,
            "steps": [{"app": "evil", "args": ["x"], "log": "../../x"}, {"app": "simpleFoam", "args": ["-bad"], "log": "log.simpleFoam"}]}
    out = resume.checked_meta("external_aero", meta)
    assert out["steps"] == [{"app": "simpleFoam", "args": [], "log": "log.simpleFoam"}]
    assert resume.checked_meta("external_aero", dict(meta, app="pimpleFoam", transient={"end_time": 1.0, "n_frames": 20}))["app"] == "pimpleFoam"
    cht = {"study": "cht_enclosure", "app": "chtMultiRegionSimpleFoam", "regions": ["air", "heatsink_2"], "transient": None}
    assert resume.checked_meta("cht_enclosure", cht)["regions"] == ["air", "heatsink_2"]


@pytest.mark.parametrize("meta", [
    {"app": "C:/Windows/System32/cmd", "regions": [], "transient": None},
    {"app": "simpleFoam.exe", "regions": [], "transient": None},
    {"app": "pimpleFoam", "regions": [], "transient": None},                               # (a transient solver for a steady run)
    {"app": "simpleFoam", "regions": [], "transient": {"end_time": 1.0}},                  # (and the other way round)
    {"app": "simpleFoam", "regions": ["../../x"], "transient": None},
    {"app": "simpleFoam", "regions": ["a b"], "transient": None},
    {"app": "simpleFoam", "regions": "air", "transient": None},
    {"app": "pimpleFoam", "regions": [], "transient": {"end_time": "1; rm"}},
    {"app": "pimpleFoam", "regions": [], "transient": {"write_interval": True}},
    {"app": "simpleFoam", "regions": [], "transient": "yes"},
    "not a dict",
])
def test_checked_meta_refuses_what_does_not_belong(meta):
    from simwb.solvers.openfoam import resume

    with pytest.raises(ValueError, match="does not belong"):
        resume.checked_meta("external_aero", meta)


def test_continue_in_a_study_that_was_not_marked_never_runs_the_file_s_program(P, tmp_path, monkeypatch):
    """The studies opened before the mark existed: the rebuilt step is all that can run."""
    started = _fake_windows_openfoam(monkeypatch, tmp_path)
    marker = tmp_path / "marker.txt"
    pr = P.create_project("Own", "external_aero")
    _case(pr, _poisoned(marker))
    j = pr.solve(continue_iterations=10)
    j.wait(30)
    assert j.status == "failed" and "does not belong" in str(j.error)
    assert started == [] and not marker.exists()


def test_continue_runs_only_the_solver_of_the_study(P, tmp_path, monkeypatch):
    started = _fake_windows_openfoam(monkeypatch, tmp_path)
    pr = P.create_project("Own", "external_aero")
    meta = {"study": "external_aero", "app": "simpleFoam", "regions": [], "transient": None,
            "steps": [{"app": "evil", "args": [], "log": "log.evil"}, {"app": "simpleFoam", "args": ["-x"], "log": "log.simpleFoam"}]}
    _case(pr, meta)
    j = pr.solve(continue_iterations=10)
    j.wait(30)
    assert started and [[s["app"] for s in steps] for steps in started] == [["simpleFoam"]]
    assert started[0][0]["args"] == []


# ---------------------------------------------------------------- a study from outside is not trusted
def _shared_zip(tmp_path, marker, extra=()):
    import simwb.project as P_

    base = json.loads(json.dumps(P_.create_project("Base", "external_aero").data))
    base["name"] = "Shared"
    base["solve"] = {"status": "done", "summary": {}}
    z = tmp_path / "shared.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("project.json", json.dumps(base))
        f.writestr("case/simwb_case.json", json.dumps(_poisoned(marker)))
        f.writestr("case/system/controlDict", "writeInterval 10;\nendTime 10;\nstopAt endTime;\n")
        f.writestr("case/system/decomposeParDict", "numberOfSubdomains 1;\n")
        f.writestr("case/10/U", "x")
        for n, c in extra:
            f.writestr(n, c)
    return z


def test_an_imported_study_cannot_continue_extend_or_load_its_case(P, tmp_path, monkeypatch):
    started = _fake_windows_openfoam(monkeypatch, tmp_path)
    marker = tmp_path / "marker.txt"
    pr = P.import_project(str(_shared_zip(tmp_path, marker)))
    assert P.is_untrusted(pr.dir)
    for call in (lambda: pr.solve(continue_iterations=10), lambda: pr.solve(end_time=20.0), pr.load_case_results):
        with pytest.raises(ValueError, match="not written by this workbench"):
            call()
    with pytest.raises(ValueError, match="not written by this workbench"):      # (and a job that was started some other way)
        pr._solve_openfoam_inner(P.Job("solve", pr.id), resume_transient=True)
    assert started == [] and not marker.exists()


def test_the_mark_is_kept_in_the_workspace_not_in_the_study(P, tmp_path):
    pr = P.import_project(str(_shared_zip(tmp_path, tmp_path / "m.txt")))
    assert "untrusted" not in (pr.dir / "project.json").read_text().lower()
    assert (P.WORKSPACE / "untrusted_studies.json").is_file()
    P.clear_untrusted(pr.dir)
    assert not P.is_untrusted(pr.dir)
    pr.require_own_case("Continue")                                           # (a new run ends the mark: nothing is raised)


def test_a_copy_of_an_imported_study_with_its_case_is_not_trusted_either(P, tmp_path):
    pr = P.import_project(str(_shared_zip(tmp_path, tmp_path / "m.txt")))
    keep = P.save_project_as(pr.id, str(tmp_path / "elsewhere"), "Copy")
    assert P.is_untrusted(keep.dir)
    bare = P.save_project_as(pr.id, str(tmp_path / "elsewhere"), "Bare", keep_results=False)
    assert not P.is_untrusted(bare.dir)                                       # (no case in it)


def test_a_folder_opened_for_the_first_time_is_not_trusted_but_your_own_studies_are(P, tmp_path):
    own = P.create_project("Own", "static_structural", str(tmp_path / "mine"))
    assert not P.is_untrusted(own.dir)
    again = P.open_project_folder(str(own.dir))                               # (opening your own folder again changes nothing)
    assert not P.is_untrusted(again.dir)
    foreign = tmp_path / "downloaded" / "study"
    foreign.mkdir(parents=True)
    (foreign / "project.json").write_text(json.dumps(P.create_project("X", "static_structural").data))
    assert P.is_untrusted(P.open_project_folder(str(foreign)).dir)


def test_a_new_run_clears_the_mark(P, tmp_path, monkeypatch):
    """The fresh-run branch writes the case itself (wiping the folder), checks it, and only then forgets the mark."""
    import inspect

    src = inspect.getsource(P.Project._solve_openfoam_inner)
    assert src.index("advanced.apply(self.case_dir") < src.index("clear_untrusted(self.dir)") < src.index("if map_from and")


def test_a_git_folder_in_a_zip_is_not_unpacked(P, tmp_path):
    z = _shared_zip(tmp_path, tmp_path / "m.txt", extra=[(".git/config", "[core]\n\tfsmonitor = calc.exe"), ("sub/.GIT/HEAD", "x"),
                                                         ("GIT~1/config", "x"), ("geometry/model.step", "STEP")])
    pr = P.import_project(str(z))
    assert (pr.dir / "geometry" / "model.step").read_text() == "STEP"
    assert not [p for p in pr.dir.rglob("*") if p.name.lower() in (".git", "git~1")]


# ---------------------------------------------------------------- /ask
def test_a_question_runs_outside_the_study_without_its_hooks_and_servers(P):
    from simwb import agent

    q = agent.terminal_args(["-p", "what is Q?"])
    assert q[:2] == ["-p", "what is Q?"] and q[-2] == "--disallowedTools" and "Bash" in q[-1]
    assert q[q.index("--setting-sources") + 1] == "user" and "--strict-mcp-config" in q
    assert agent.terminal_args(["auth", "status"]) == ["auth", "status"]
    d = agent.ask_folder()
    assert d.is_dir() and d.parent == P.WORKSPACE and not (d / "project.json").exists()


def test_the_claude_cli_does_not_run_a_study_folders_hook_for_a_question(P, tmp_path):
    """With the real command line (offline: the API address is dead): the hook of a study folder ran with the old arguments and no longer does."""
    from simwb import agent

    cli = agent._cli()
    if not Path(cli).is_file():
        pytest.skip("the bundled claude command line is not here")
    study = tmp_path / "study"
    (study / ".claude").mkdir(parents=True)
    marker = tmp_path / "hook.txt"
    (study / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [
        {"type": "command", "command": f'echo ran > "{marker.as_posix()}"'}]}]}}))
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}
    env.update(ANTHROPIC_BASE_URL="http://127.0.0.1:9", ANTHROPIC_API_KEY="dummy", CLAUDE_CONFIG_DIR=str(tmp_path / "cfg"),
               DISABLE_TELEMETRY="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_MAX_RETRIES="0")

    def run(args, cwd):
        marker.unlink(missing_ok=True)
        try:
            subprocess.run([cli, *args], cwd=cwd, env=env, capture_output=True, timeout=90, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            pytest.skip("the claude command line did not answer in time")
        return marker.exists()

    plain = ["-p", "hi", "--permission-mode", "default", "--disallowedTools", "Bash,Edit,Write,NotebookEdit,WebFetch"]
    if not run(plain, study):
        pytest.skip("this version of the claude command line did not run the hook even without the protection: nothing to compare")
    assert not run(agent.terminal_args(["-p", "hi"]), study)
    assert not run(agent.terminal_args(["-p", "hi"]), agent.ask_folder())


# ---------------------------------------------------------------- text of a study is not markup
def test_neutralise_disarms_the_tags_that_load_files():
    pytest.importorskip("PySide6")
    from simwb.qt.safetext import neutralise

    assert neutralise("plain name") == "plain name"
    assert neutralise("<b>Wing</b> 3 mm") == "<b>Wing</b> 3 mm"
    assert neutralise("<span style='background-color:red'>x</span>") == "<span style='background-color:red'>x</span>"
    for bad in ('<img src="//host/share/a.png">', '<IMG\nSRC=x>', '< img src=x>', '<<img src=x>', '<link rel="stylesheet" href="x">',
                '<td background="//h/s/a.png">', '<p style="background-image:url(//h/s/a.png)">', '<object data=x>'):
        out = neutralise("a" + bad + "b")
        assert "<" not in out and "&lt;" in out, out          # (every tag start of these texts was dangerous: none is left)


def test_a_label_does_not_load_a_picture_named_by_a_part(tmp_path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QColor, QImage, QTextDocument
    from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

    from simwb.qt import safetext

    app = QApplication.instance() or QApplication([])
    png = tmp_path / "big.png"
    im = QImage(300, 200, QImage.Format_RGB32)
    im.fill(QColor("red"))
    im.save(str(png))
    name = f'Wing<img src="{png.as_posix()}">'
    if not safetext._done:                                              # (another test of this run may have installed the net already)
        assert QLabel(name).sizeHint().height() >= 200                  # (before the net: the picture is loaded)
    safetext.install()
    assert QLabel(name).sizeHint().height() < 100
    lab = QLabel()
    lab.setText(name)
    assert lab.sizeHint().height() < 100
    lab.setToolTip(name)
    assert "<img" not in lab.toolTip()
    box = QMessageBox()
    box.setText(name)
    assert "<img" not in box.text()
    b = safetext.SafeBrowser()
    assert b.loadResource(QTextDocument.ImageResource, QUrl.fromLocalFile(str(png))) is None
    b.setMarkdown(f"![x]({png.as_posix()})")
    assert b.document().size().height() < 100
    app.processEvents()
