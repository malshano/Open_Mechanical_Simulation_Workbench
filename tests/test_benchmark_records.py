"""The recorded literature benchmarks (benchmarks/results/ui_*.json, made by benchmarks/ui/run_*.py through the window) stay within the tolerances documented in
docs/benchmarks/. The runs themselves take minutes and need a display with OpenGL, so they are a manual script; this test checks the committed record."""
import json
from pathlib import Path

import pytest

RES = Path(__file__).resolve().parents[1] / "benchmarks" / "results"


def _load(name):
    p = RES / name
    if not p.exists():
        pytest.skip(f"{name} has not been recorded")
    return json.loads(p.read_text(encoding="utf-8"))["cases"]


def test_static_cantilever_deflection_and_stress_stations():
    c = _load("ui_static_structural.json")
    for case, station_tol in (("cantilever_slender", 2.0), ("cantilever_stocky", 6.0)):
        for r in c[case]["runs"]:
            assert abs(r["tip_error_vs_Timoshenko_pct"]) < 0.6, (case, r["size_max_mm"])
            assert all(abs(v) < station_tol for v in r["station_errors_pct"].values()), (case, r["size_max_mm"])


def test_static_stocky_beam_needs_the_shear_correction():
    runs = _load("ui_static_structural.json")["cantilever_stocky"]["runs"]
    assert all(abs(r["tip_error_vs_Timoshenko_pct"]) < abs(r["tip_error_vs_EB_pct"]) for r in runs)


def test_static_plate_with_a_hole_stress_concentration():
    c = _load("ui_static_structural.json")
    for case in ("plate_hole", "plate_hole_thin"):
        for r in c[case]["runs"]:
            assert abs(r["Kt_error_pct"]) < 3.0, (case, r["hole_size_mm"])


def test_modal_cantilever_bar_frequencies():
    runs = _load("ui_vibration_modal.json")["cantilever_bar"]["runs"]
    for r in runs:
        assert all(abs(m["error_pct"]) < 0.5 for m in r["modes"][:3] if m["error_pct"] is not None)
        assert all(abs(m["error_pct"]) < 5.0 for m in r["modes"] if m["error_pct"] is not None)


def test_modal_free_free_bar_frequencies():
    runs = [r for r in _load("ui_vibration_modal.json")["free_free_bar"]["runs"] if "modes" in r]
    assert runs
    for r in runs:
        assert all(abs(m["error_pct"]) < 8.0 for m in r["modes"] if m["error_pct"] is not None)
