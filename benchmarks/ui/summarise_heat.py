"""Prints the measured values of the heat-conduction UI runs (benchmarks/results/heat_*.json) as text tables, and writes the summary file
benchmarks/results/heat_conduction.json (reference, measured, error, code version) that the manuals quote.

    python benchmarks/ui/summarise_heat.py
"""
import json
import re
from pathlib import Path

RES = Path(__file__).resolve().parents[2] / "benchmarks" / "results"


def cells(stats):
    m = re.search(r"([\d,]+)\s+cells", stats or "")
    return int(m.group(1).replace(",", "")) if m else None


def main():
    out = {"benchmark": "heat_conduction", "runs": []}
    for f in sorted(RES.glob("heat_*_*.json")):
        if f.name.startswith("heat_conduction"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("ok"):
            print("FAILED", f.name)
            continue
        row = {"case": d["case"], "mesh": d["mesh"], "cells": cells(d.get("mesh_stats")), "version": d["version"]}
        if "times" in d:
            row["rows"] = [{"t_s": r["t_s"], "T_centre": r["pins"][0]["value"], "T_centre_ref": r["T_centre_ref"], "error_centre_K": r["error_centre_K"],
                            "T_surface": r["pins"][1]["value"], "T_surface_ref": r["T_surface_ref"], "error_surface_K": r["error_surface_K"]} for r in d["times"]]
        else:
            row.update({k: d.get(k) for k in ("measured_q_W", "reference", "error", "measured_T_tip", "measured_T_surface", "profile")})
        out["runs"].append(row)
        print(f.name, json.dumps({k: v for k, v in row.items() if k not in ("version", "profile")}, ensure_ascii=False)[:600])
        for p in row.get("profile") or []:
            print("    x %.2f mm  T %.4f  ref %.4f  err %+.4f K" % (p["x_mm"], p["T"], p["T_ref"], p["error_K"]))
    (RES / "heat_conduction.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
