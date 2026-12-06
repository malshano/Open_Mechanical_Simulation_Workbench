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
        nu_mean = 0.5 * (d["Nu"] + d["Nu_cold"])
        rows.append(dict(Ra=d["Ra"], L_mm=d["L_mm"], dT_K=d["dT_K"], cell_mm=d["cell_mm"], cells=cells(d.get("mesh_stats")), Q_hot_W=d["Q_hot_W"], Q_cold_W=d["Q_cold_W"],
                         Nu_hot=d["Nu"], Nu_cold=d["Nu_cold"], Nu_mean=nu_mean, energy_balance_spread_percent=100 * abs(d["Nu"] - d["Nu_cold"]) / nu_mean,
                         Nu_ref=ref["Nu"], Nu_ref_interpolated=bool(ref.get("interpolated")), Nu_error_percent=100 * (nu_mean - ref["Nu"]) / ref["Nu"],
                         Vmax_midline=d.get("Vmax_midline"), Vmax_ref=ref["Vmax"], Vmax_error_percent=d.get("Vmax_error_percent"),
                         variant=f"L{d['L_mm']} depth {d['depth_mm']}", converged=conv[:120], version=d["version"]))
    rows.sort(key=lambda r: (r["Ra"], r["variant"], -r["cell_mm"]))
    (RES / "cht_enclosure.json").write_text(json.dumps({"benchmark": "cht_enclosure", "runs": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("| Ra | L / depth (mm) | dT (K) | cell (mm) | cells | Q hot plate (W) | Nu, mean of the plates | hot-cold spread | reference | error of Nu | largest speed on the horizontal mid line (u L/alpha) | reference | error of the speed |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        mark = "~" if r["Nu_ref_interpolated"] else ""
        print(f"| {('%.2g' % r['Ra']).replace('e+0', 'e')} | {r['variant'].replace('L', '').replace(' depth ', ' / ')} | {r['dT_K']} | {r['cell_mm']:g} | {r['cells']:,} | {r['Q_hot_W']:.6g} | {r['Nu_mean']:.4f} | "
              f"{r['energy_balance_spread_percent']:.2f} % | {mark}{r['Nu_ref']:.4g} | {r['Nu_error_percent']:+.2f} % | {r['Vmax_midline']:.2f} | {mark}{r['Vmax_ref']:.4g} | {r['Vmax_error_percent']:+.1f} % |")


if __name__ == "__main__":
    main()
