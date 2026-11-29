"""Prints the heated-cavity runs (benchmarks/results/cht_cavity_*.json) as a markdown table and writes the summary benchmarks/results/cht_enclosure.json.

    python benchmarks/ui/summarise_cht.py
"""
import json
import re
from pathlib import Path

RES = Path(__file__).resolve().parents[2] / "benchmarks" / "results"


def cells(stats):
    m = re.search(r"([\d,]+)\s+cells", stats or "")
    return int(m.group(1).replace(",", "")) if m else None


def main():
    rows = []
    for f in sorted(RES.glob("cht_cavity_Ra*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("ok") or d.get("Nu") is None:
            print("FAILED or incomplete", f.name)
            continue
        ref = d["reference"]
        conv = next((t for t in d.get("summary_labels", []) if "onverged" in t), "")
        rows.append(dict(Ra=d["Ra"], L_mm=d["L_mm"], dT_K=d["dT_K"], cell_mm=d["cell_mm"], cells=cells(d.get("mesh_stats")), Q_hot_W=d["Q_hot_W"], Q_cold_W=d["Q_cold_W"],
                         Nu=d["Nu"], Nu_ref=ref["Nu"], Nu_error_percent=d["Nu_error_percent"], Nu_cold=d["Nu_cold"],
                         max_speed_dimensionless=d.get("max_speed_dimensionless"), Vmax_ref=ref["Vmax"], max_air_speed_m_s=d.get("max_air_speed_m_s"),
                         Vmax_midline=d.get("Vmax_midline"), Vmax_error_percent=d.get("Vmax_error_percent"), variant=f"L{d['L_mm']} depth {d['depth_mm']}", dT_K_used=d["dT_K"],
                         converged=conv[:120], version=d["version"]))
    rows.sort(key=lambda r: (r["Ra"], r["variant"], -r["cell_mm"]))
    (RES / "cht_enclosure.json").write_text(json.dumps({"benchmark": "cht_enclosure", "runs": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("| Ra | L / depth (mm) | dT (K) | cell (mm) | cells | Q hot plate (W) | Nu hot | Nu cold | reference | error | largest speed on the horizontal mid line, u L/alpha | reference Vmax | error |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['Ra']:.0e} | {r['variant'].replace('L', '').replace(' depth ', ' / ')} | {r['dT_K_used']} | {r['cell_mm']:g} | {r['cells']:,} | {r['Q_hot_W']:.6g} | {r['Nu']:.4f} | {r['Nu_cold']:.4f} | {r['Nu_ref']} | {r['Nu_error_percent']:+.2f} % | "
              f"{r['Vmax_midline']:.2f} | {r['Vmax_ref']} | {r['Vmax_error_percent']:+.1f} % |")


if __name__ == "__main__":
    main()
