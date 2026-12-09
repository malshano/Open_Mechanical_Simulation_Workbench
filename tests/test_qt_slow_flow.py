"""A flow too slow for wall functions is said where the user looks: the layer summary, the advisor card, the layer result, and the message of
'Use the recommended setup' (a 60 x 10 x 10 mm bar at 0.05 m/s, k-omega SST, 5 layers)."""
import re

import pytest
from qt_support import ctl  # noqa: F401

import simwb.project as P
from test_qt_layers_mesh import wait

WORDS = "Flow too slow for wall functions"


def _bar_step(path):
    import gmsh

    gmsh.initialize(["-nopopup"])
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.occ.addBox(0, 0, 0, 60, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()


def _text(c, i):
    return re.sub("<[^>]+>", "", c.widget_do(i)["value"] or "")


def test_a_slow_turbulent_flow_is_explained_before_and_after_meshing(ctl, tmp_path, monkeypatch):  # noqa: F811
    from simwb.solvers.openfoam import layermesh

    def nothing_made(self, job, p0=0.0, p1=1.0, cells_before=None, sizes=None):      # (the layer step without OpenFOAM: no layer made)
        warn, fit = layermesh.layer_warnings(0.0, 1350.0, 181.0, 1.2, 5, 10.1, problem=self._wall_layer_problem(181.0))
        return {"made": True, "patches": [], "extruded_percent": 0.0, "cells": 100, "cells_before": 100, "layer_cells": 0, "layers_max": 0,
                "first_mm": 181.0, "total_mm": 1350.0, "types": {"tetrahedra": 100, "prisms": 0}, "warnings": warn, "layers_fit": fit,
                "settings": dict(self.data["mesh"]["layers"]), "stale": False}

    monkeypatch.setattr(P.Project, "_make_layers_inner", nothing_made)
    _bar_step(tmp_path / "bar.step")
    ctl.do("study.new", {"name": "Bar", "study": "external_aero"})
    ctl.do("geometry.import", {"path": str(tmp_path / "bar.step")})
    wait(ctl)
    ctl.engine.project().set_settings(speed=0.05, turbulence="kOmegaSST")
    ctl.engine.project().set_mesh(preset="quick", layers={"n": 5, "growth": 1.2})
    ctl.do("step.go", {"step": "mesh"})
    ctl.do("app.mode", {"mode": "expert"})
    ctl.engine.changed.emit()
    ctl._settle()
    before = _text(ctl, "mesh.layers.summary")
    assert WORDS in before and "181 mm" in before and "more run into each other" not in before
    card = _text(ctl, "mesh.advisor.why")
    assert WORDS in card and "y+ 30 needs" in card and card.count("No layers will be made") == 1 and "Wall layers: none" not in card
    said = []
    ctl.engine.message.connect(lambda m, bad: said.append(m))
    ctl.do("mesh.recipe")
    ctl._settle()
    assert any("your wall layers (5) are kept" in m for m in said), said
    ctl.do("mesh.generate")
    wait(ctl)
    ctl._settle()
    assert "No wall layers were made" in _text(ctl, "mesh.layers.state")
    notes = _text(ctl, "mesh.layers.notes")
    assert WORDS in notes and "finer mesh" not in notes
    assert WORDS in _text(ctl, "mesh.advisor.table")


def test_hand_set_layers_are_kept_and_the_advisor_says_so(ctl, tmp_path):  # noqa: F811
    _bar_step(tmp_path / "bar.step")
    ctl.do("study.new", {"name": "Bar", "study": "external_aero"})
    ctl.do("geometry.import", {"path": str(tmp_path / "bar.step")})
    wait(ctl)
    ctl.engine.project().set_settings(speed=0.05, turbulence="kOmegaSST")
    ctl.engine.project().set_mesh(preset="quick", layers={"n": 3, "growth": 1.2, "first_mm": 0.2})
    ctl.do("step.go", {"step": "mesh"})
    ctl.do("app.mode", {"mode": "expert"})
    ctl.do("mesh.recipe")
    ctl._settle()
    card = _text(ctl, "mesh.advisor.why")
    assert "Your layers are kept: 3, first 0.2 mm." in card and WORDS not in card and "No layers will be made" not in card
    assert WORDS not in ctl.widget_do("mesh.advisor.why")["tooltip"]
    assert WORDS not in _text(ctl, "mesh.layers.summary")
