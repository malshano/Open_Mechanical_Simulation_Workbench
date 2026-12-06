"""Run beso on a CalculiX input deck and read back which elements it kept.

beso has no programming interface: its settings are a Python file (beso_conf.py) next to beso_main.py. So each run gets its own folder with a copy
of the code and a configuration written here. The workbench's Python runs it, with the workbench's CalculiX."""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from ... import memlimit
from ..calculix import installer as ccx
from . import installer

MASS_ADD, MASS_REMOVE = 0.015, 0.03          # beso's shipped step sizes (its beso_conf.py)
MEMORY_SHARE = 0.95                          # of the memory free at the start: what a beso run (with CalculiX) may use


def config(exe: Path, E: float, nu: float, mass_ratio: float, radius: float, averaging: bool, elset: str = "Eall") -> str:
    """beso_conf.py for a model with one material whose elements may all be removed."""
    return config_domains(exe, [{"name": elset, "optimised": True, "E": E, "nu": nu, "rho": 1.0}], mass_ratio, radius, averaging)


def config_domains(exe: Path, domains: list, mass_ratio: float, radius: float, averaging: bool = False, iterations_limit: int | None = None) -> str:
    """The text of beso_conf.py: every value is written with repr, so a path cannot end the string it is in.

    domains: [{name (an element set of the deck), optimised (may its elements be removed?), E, nu, rho}]. mass_ratio is the mass to keep as a share of
    the mass of the OPTIMISED domains. The deck must give a material and section to the domains that are not optimised."""
    lines = [
        "path = '.'",                          # (relative, run from the folder: CalculiX refuses an input name of more than 127 characters)
        f"path_calculix = {Path(exe).as_posix()!r}",
        "file_name = 'model.inp'",
    ]
    for d in domains:
        k, E, nu, rho = repr(d["name"]), float(d["E"]), float(d["nu"]), float(d["rho"])
        material = [f"*ELASTIC \n{e:.12g}, {nu:.12g}" for e in (E * 1e-6, E)]                  # (void, solid)
        lines += [
            f"domain_optimized[{k}] = {bool(d['optimised'])!r}",
            f"domain_density[{k}] = {[rho * 1e-6, rho]!r}",
            f"domain_thickness[{k}] = [1.0, 1.0]",
            f"domain_offset[{k}] = 0.0",
            f"domain_orientation[{k}] = []",
            f"domain_FI[{k}] = []",
            f"domain_material[{k}] = {material!r}",
            f"domain_same_state[{k}] = False",
        ]
    lines += [
        f"mass_goal_ratio = {float(mass_ratio)!r}",
        f"filter_list = [['simple', {float(radius)!r}]]",
        "optimization_base = 'stiffness'",
        f"sensitivity_averaging = {bool(averaging)!r}",
        f"mass_addition_ratio = {MASS_ADD!r}",
        f"mass_removal_ratio = {MASS_REMOVE!r}",
        "compensate_state_filter = True",
        f"iterations_limit = {'auto' if iterations_limit is None else int(iterations_limit)!r}",
        "tolerance = 1e-3",
        "save_iteration_results = 1",          # (when beso stops on an oscillation it goes back to an earlier iteration: that file must exist)
        "save_resulting_format = 'csv'",
    ]
    return "\n".join(lines) + "\n"


def final_file(workdir: Path, output: str) -> Path:
    """The result file of the state beso ended with."""
    back = re.search(r"OSCILLATION: model turns back to (\d+)", output)
    files = numbered(workdir)
    n = int(back.group(1)) if back else max(files, default=0)
    if n == 0 or n not in files:
        raise RuntimeError("beso wrote no final result. Its last output:\n" + output[-1500:])
    return files[n]


def numbered(workdir: Path) -> dict:
    """{iteration: result file} of a run folder."""
    return {int(m.group(1)): f for f in Path(workdir).glob("file*.csv") if (m := re.fullmatch(r"file(\d+)\.csv", f.name))}


def read_state(path: Path, n_elements: int) -> np.ndarray | None:
    """Which elements a result file keeps (elements numbered 1..n_elements); None while the file is still being written."""
    try:
        text = Path(path).read_text()
        if not text.endswith("\n") or text.count("\n") < n_elements + 1:
            return None
        a = np.loadtxt(text.splitlines()[1:], delimiter=",", ndmin=2, usecols=(0, 4))
    except (OSError, ValueError):
        return None
    solid = np.zeros(n_elements, bool)
    solid[a[:, 0].astype(int) - 1] = a[:, 1] > 0.5
    return solid


def _kill(lp: memlimit.LimitedPopen):
    """beso starts CalculiX through a shell: stop the whole tree, or the solver runs on. Windows: all of it is in the job; closing the job ends it."""
    if sys.platform == "win32":
        if lp._job is None and lp.proc.poll() is None:            # (no job could be made)
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(lp.proc.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        lp.close()
    elif lp.proc.poll() is None:
        os.killpg(lp.proc.pid, signal.SIGKILL)
    lp.proc.wait(timeout=30)


def empty_folder(path: Path) -> None:
    """An empty folder at path for a run. beso is started from it and Python imports from it, and a study (with its run folder) can come from someone
    else: nothing that was there may stay. A link in its place is removed, not followed."""
    path = Path(path)
    if os.path.lexists(path):
        if path.resolve() != path.parent.resolve() / path.name:          # (a symbolic link or a junction)
            try:
                os.rmdir(path)
            except OSError:
                os.unlink(path)
        elif path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    path.mkdir(parents=True)


def execute(workdir: Path, deck_text: str, conf_text: str, n_elements: int, on_state=None, should_stop=None, timeout: float | None = None) -> dict:
    """One beso run in workdir (what is in the folder is deleted first). on_state(iteration, solid) is called for new states while it runs (states may be skipped if it is slow); it may raise
    to give up. should_stop() True ends the run and keeps the newest state. Returns {solid, iterations, seconds, stopped, log}."""
    if not installer.available():
        raise RuntimeError("beso is not installed: run  python -m simwb.solvers.beso.installer")
    exe = ccx.find_ccx()
    if not exe:
        raise RuntimeError("CalculiX is not installed: run  python -m simwb.solvers.calculix.installer")
    workdir = Path(workdir)
    empty_folder(workdir)
    for name in installer.FILES:
        shutil.copy(installer.install_dir() / name, workdir / name)
    (workdir / "model.inp").write_text(deck_text, newline="\n")
    (workdir / "beso_conf.py").write_text(conf_text, newline="\n")
    env = ccx._env(exe)
    env["MPLBACKEND"] = "Agg"
    t0 = time.time()
    seen, newest, stopped = -1, None, False
    with open(workdir / "run.out", "w") as log:
        # (a memory cap, and on Windows a job that ends beso and CalculiX if the workbench closes or crashes during the run)
        cap = None if os.environ.get("SIMWB_MEM_LIMIT_GB") else int(MEMORY_SHARE * memlimit.memory()[1])      # (None: the user's own cap)
        lp = memlimit.LimitedPopen([sys.executable, "beso_main.py"], limit=cap, cwd=workdir, env=env, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), start_new_session=sys.platform != "win32")
        p, full = lp.proc, False
        try:
            while True:
                running = p.poll() is None
                files = numbered(workdir)
                for i in sorted((i for i in files if i > seen), reverse=True):
                    solid = read_state(files[i], n_elements)
                    if solid is not None:
                        seen, newest = i, solid
                        if on_state is not None:
                            on_state(i, solid)
                        break
                for i, f in files.items():                          # (an oscillation goes back two iterations: older files only fill the disk)
                    if i < seen - 5:
                        f.unlink(missing_ok=True)
                if not running:
                    break
                if should_stop is not None and newest is not None and should_stop():
                    stopped = True
                    break
                if timeout is not None and time.time() - t0 > timeout:
                    raise RuntimeError(f"beso did not finish in {timeout:.0f} s")
                time.sleep(0.3)
        finally:
            full = lp.hit_limit()
            _kill(lp)
    out = (workdir / "run.out").read_text(errors="replace")
    if stopped:
        solid, n = newest, seen
    else:
        if p.returncode:
            why = f"beso ran out of memory (limit {lp.limit / 2 ** 30:.1f} GB): use a coarser mesh or the built-in optimiser." if full else "beso failed:"
            raise RuntimeError(why + "\n" + out[-1500:])
        last = final_file(workdir, out)
        solid, n = read_state(last, n_elements), int(re.fullmatch(r"file(\d+)\.csv", last.name).group(1))
        if solid is None:
            raise RuntimeError("beso's result file is incomplete:\n" + out[-1500:])
    for f in workdir.glob("resulting_states*"):                     # (every iteration of the whole mesh: large, and not read)
        f.unlink(missing_ok=True)
    return {"solid": solid, "iterations": n, "seconds": time.time() - t0, "stopped": stopped, "log": out}


def run(workdir: Path, deck_text: str, n_elements: int, E: float, nu: float, mass_ratio: float, radius: float, averaging: bool = False,
        timeout: float | None = None) -> dict:
    """deck_text: a linear static CalculiX model whose elements (numbered 1..n_elements) are all in the element set Eall."""
    exe = ccx.find_ccx() or Path("ccx")
    return execute(workdir, deck_text, config(exe, E, nu, mass_ratio, radius, averaging), n_elements, timeout=timeout)
