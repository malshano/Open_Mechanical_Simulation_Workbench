"""beso for the workbench: set up the workbench's own copy on request.

The copy is six files in <workbench>/beso, downloaded from one fixed commit of github.com/calculix/beso and checked against the checksums below. No admin
rights, no system changes; deleting the folder removes it. It needs numpy and matplotlib (requirements.txt) and CalculiX (simwb.solvers.calculix).

beso is LGPL-3.0 software (the calculix/beso authors): downloaded on request, never shipped in this project.
Run directly:  python -m simwb.solvers.beso.installer
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from pathlib import Path

COMMIT = "5056d301c2675df9ac1af771af4f1cbea642e4ad"          # 2025-04-03
URL = "https://raw.githubusercontent.com/calculix/beso/" + COMMIT + "/"
FILES = {
    "beso_main.py": "f4cf3f65035e9ac00d4957c78f642c0188b06756cfcbdbad5da4a874d9be4d8f",
    "beso_lib.py": "820792f678f96edf5cb034b5488bb394b7f3fb15ade326a5910cd3a3c12e7dab",
    "beso_filters.py": "a95a268f9fd4a567ad4d91f22e64d5c08395cedf161e4543e6dab0ee159af47e",
    "beso_plots.py": "0b030e91ad9ace24a57e5f9a053a4438f7a5fe2afa5e24a8ca24f9255eabdb2f",
    "beso_separate.py": "c0ad3a83084ced92622f109a498742b0a61af5ac7838bdbd5300ceb41e635545",
    "LICENSE": "da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768",
}
BUNDLED_DIR = Path(__file__).resolve().parents[3] / "beso"


def install_dir() -> Path:
    return Path(os.environ.get("SIMWB_BESO_DIR") or BUNDLED_DIR)


def _matches(path: Path, sha256: str) -> bool:
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == sha256


def available() -> bool:
    return all(_matches(install_dir() / f, h) for f, h in FILES.items())


def install(log=print, fetch=None) -> Path:
    """Download the files that are missing or wrong; nothing is kept unless every checksum matches."""
    fetch = fetch or (lambda url: urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "SimWorkbench"}), timeout=60).read())
    d = install_dir()
    got = {}
    for name, want in FILES.items():
        if _matches(d / name, want):
            continue
        log(f"Downloading beso: {name}")
        data = fetch(URL + name)
        if hashlib.sha256(data).hexdigest() != want:
            raise RuntimeError(f"The downloaded {name} does not match its checksum - beso was not installed.")
        got[name] = data
    d.mkdir(parents=True, exist_ok=True)
    for name, data in got.items():
        (d / name).write_bytes(data)
    log(f"beso {COMMIT[:7]} ready in {d}")
    return d


JOB_PROJECT = "_beso"


def install_job(job, jm) -> dict:
    """The app's install: CalculiX if it is missing (beso runs it), then beso."""
    from ..calculix import installer as ccx

    if not ccx.find_ccx():
        ccx.install(job, jm)
    jm.update(job, 0.98, "Downloading beso", log="beso (LGPL-3.0) from github.com/calculix/beso")
    install(log=lambda m: jm.update(job, None, None, log=m, quiet=True))
    return {"version": COMMIT[:7]}


def running_job(jm):
    return next((j for j in jm.jobs.values() if j.project == JOB_PROJECT and j.status == "running"), None)


def start(jm):
    return running_job(jm) or jm.start("install", JOB_PROJECT, install_job, jm)


def main() -> int:
    from ..calculix import installer as ccx

    try:
        install()
        import matplotlib  # noqa: F401 - beso plots its history with it
    except Exception as e:  # noqa: BLE001
        print(f"failed: {e}")
        return 1
    if not ccx.find_ccx():
        print("CalculiX is not installed yet: run  python -m simwb.solvers.calculix.installer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
