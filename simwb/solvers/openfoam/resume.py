"""What a resumed run may start.

Continuing a run, extending it and loading its results read simwb_case.json from the case folder. In a study that came from someone else (a
zip, a folder) that file is theirs: its "app" and "steps" would name the program to run. So nothing that is run is read from it:
the solver is looked up here from the study type and from whether the run is transient, and the step is built from that.
"""
from __future__ import annotations

import re

# (study, transient) -> the solver cases.py writes for it (cases.write_external_aero, cases.write_cht)
SOLVERS = {
    ("external_aero", False): "simpleFoam",
    ("external_aero", True): "pimpleFoam",
    ("cht_enclosure", False): "chtMultiRegionSimpleFoam",
    ("cht_enclosure", True): "chtMultiRegionFoam",
}
_REGION = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,80}\Z")      # (foamio.sanitize makes these: letters, digits, underscores; a _2 may be added)
_TRANSIENT_NUMBERS = ("end_time", "write_interval", "dt", "n_frames", "frame_deg")

MISMATCH = ("The solver case in this study's folder does not belong to it (it names another solver or odd region names): "
            "run the simulation again, which writes a new case.")


def solver_step(app: str) -> dict:
    """The one step that runs the solver, as cases.py writes it (no arguments; the log is named after it)."""
    return {"app": app, "args": [], "log": f"log.{app}"}


def checked_meta(study: str, meta) -> dict:
    """The case's simwb_case.json made fit to act on: the solver and its step come from the table above, region names are plain words and the
    transient numbers are numbers. Raises ValueError for a file that does not describe a case of this study."""
    if not isinstance(meta, dict):
        raise ValueError(MISMATCH)
    tr = meta.get("transient")
    if tr is not None and not isinstance(tr, dict):
        raise ValueError(MISMATCH)
    app = SOLVERS.get((study, bool(tr)))
    if app is None or meta.get("app") != app:
        raise ValueError(MISMATCH)
    regions = meta.get("regions") or []
    if not isinstance(regions, list) or not all(isinstance(r, str) and _REGION.match(r) for r in regions):
        raise ValueError(MISMATCH)
    out = dict(meta, app=app, regions=list(regions), steps=[solver_step(app)])
    if tr:
        for key in _TRANSIENT_NUMBERS:
            v = tr.get(key)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
                raise ValueError(MISMATCH)           # (these are written into controlDict: a number, never text)
        out["transient"] = dict(tr)
    return out
