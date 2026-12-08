"""Writes docs/benchmarks/index.html: one readable page for the literature benchmarks (what was benchmarked, how, the result tables with their errors, the limits, the
grader scores, the pictures, the links to the module documents). The numbers in the tables are read from benchmarks/results/*.json when the page is made, they are not typed here.

    python benchmarks/ui/make_index_html.py

The page needs no network: one file, relative links to the module documents (*.md) and the pictures (img/*.jpg), colours that follow the light and dark setting of the browser.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "benchmarks" / "results"
DOCS = ROOT / "docs" / "benchmarks"
OUT = DOCS / "index.html"

E = html.escape


def load(name):
    return json.loads((RES / name).read_text(encoding="utf-8"))


def pct(v, d=2):
    return "-" if v is None else f"{v:+.{d}f} %"


def cell(text, cls=""):
    return f'<td class="{cls}">{text}</td>' if cls else f"<td>{text}</td>"


def tone(v, ok=3.0, warn=8.0):
    if v is None:
        return ""
    return "ok" if abs(v) < ok else "warn" if abs(v) < warn else "bad"


def table(head, rows, caption=""):
    h = "".join(f"<th>{E(c)}</th>" for c in head)
    body = "".join("<tr>" + "".join(r) + "</tr>" for r in rows)
    cap = f"<caption>{E(caption)}</caption>" if caption else ""
    return f'<div class="scroll"><table>{cap}<thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'


# ------------------------------------------------------------------------------------------------------------------ the result tables, from the json records
def static_tables():
    d = load("ui_static_structural.json")["cases"]
    out = []
    for case, label in (("cantilever_slender", "Slender cantilever beam (200 x 10 x 10 mm, 100 N)"), ("cantilever_stocky", "Stocky cantilever beam (60 x 10 x 10 mm, 300 N)")):
        c = d[case]
        ref = c["reference"]["tip_deflection_Timoshenko_mm"]
        rows = []
        for r in c["runs"]:
            worst = max(abs(v) for v in r["station_errors_pct"].values())
            rows.append([cell(f"{r['size_max_mm']:g} mm"), cell(f"{r['cells']:,}"), cell(f"{r['max_deformation_mm']:.4f} mm"),
                         cell(pct(r["tip_error_vs_Timoshenko_pct"]), tone(r["tip_error_vs_Timoshenko_pct"], 1, 3)), cell(pct(r["tip_error_vs_EB_pct"])),
                         cell(f"{worst:.2f} %", tone(worst, 3, 8))])
        out.append(f"<h4>{E(label)}</h4><p>Published tip deflection (Euler-Bernoulli bending plus the Timoshenko shear term): <b>{ref:.5g} mm</b>.</p>"
                   + table(["largest cell", "cells", "tip deflection", "against Timoshenko", "against Euler-Bernoulli", "worst bending-stress station"], rows))
    kt = []
    for case, label in (("plate_hole", "plate 2 mm thick"), ("plate_hole_thin", "plate 1 mm thick")):
        c = d[case]
        for r in c["runs"]:
            kt.append([cell(label), cell(f"{r['hole_size_mm']:g} mm"), cell(f"{r['cells']:,}"), cell(f"{r['max_von_mises_MPa']:.1f} MPa"), cell(f"{r['Kt']:.3f}"),
                       cell(f"{c['reference']['Kt_Peterson']:.4f}"), cell(pct(r["Kt_error_pct"]), tone(r["Kt_error_pct"], 3, 8))])
    out.append("<h4>Plate with a central hole in tension (d/w = 0.2): stress concentration factor</h4>"
               + table(["plate", "cell size at the hole", "cells", "peak stress", "Kt measured", "Kt published", "difference"], kt))
    return "".join(out)


def modal_table():
    d = load("ui_vibration_modal.json")["cases"]["cantilever_bar"]
    runs = d["runs"]
    last = runs[-1]
    head = ["mode", "beam theory", "frequency (Hz)"] + [f"{r['size_max_mm']:g} mm ({r['cells']:,} cells)" for r in runs]
    rows = []
    for i, m in enumerate(last["modes"]):
        if m["reference"] is None:
            continue
        cells = [cell(str(i + 1)), cell(E(m["reference"])), cell(f"{m['reference_Hz']:.1f}")]
        for r in runs:
            mm = r["modes"][i]
            cells.append(cell(f"{mm['computed_Hz']:.1f} ({pct(mm['error_pct'])})", tone(mm["error_pct"], 1, 3)))
        rows.append(cells)
    ff = load("ui_vibration_modal.json")["cases"]["free_free_bar"]["runs"]
    ffl = [r for r in ff if "modes" in r][-1]
    ffrows = [[cell(str(i + 1)), cell(E(m["reference"])), cell(f"{m['reference_Hz']:.1f}"), cell(f"{m['computed_Hz']:.1f} ({pct(m['error_pct'])})", tone(m["error_pct"], 1, 5))]
              for i, m in enumerate(ffl["modes"]) if m["reference"] is not None]
    return ("<h4>Steel bar 200 x 10 x 5 mm, clamped at one end</h4>" + table(head, rows)
            + f"<h4>Free-free bar (finest mesh solved in this run: {ffl['size_max_mm']:g} mm, {ffl['cells']:,} cells)</h4>"
            + table(["mode", "beam theory", "frequency (Hz)", "computed (difference)"], ffrows))


def heat_table():
    runs = load("heat_conduction.json")["runs"]
    rows = []
    names = {"slab_fixed": "wall, both ends at a fixed temperature", "slab_conv": "wall, convection on one end", "fin_adiabatic": "straight fin, insulated tip",
             "fin_convective": "straight fin, convecting tip", "plate_cooling": "plane wall cooling over time (Bi = 1)"}
    for r in sorted(runs, key=lambda r: (list(names).index(r["case"]), r["cells"])):
        if r["case"] == "plate_cooling":
            worst = max(max(abs(x["error_centre_K"]), abs(x["error_surface_K"])) for x in r["rows"])
            res = f"temperatures within {worst:.3f} K of the series solution at 5, 12.5 and 25 s"
            t = tone(worst, 0.2, 1)
        else:
            e = r["error"]
            parts = [f"heat flow {pct(e['q_percent'], 3)}"]
            if e.get("T_tip_K") is not None:
                parts.append(f"tip temperature {e['T_tip_K']:+.3f} K")
            if e.get("T_surface_K") is not None:
                parts.append(f"surface temperature {e['T_surface_K']:+.4f} K")
            res = ", ".join(parts)
            t = tone(e["q_percent"], 0.2, 1)
        rows.append([cell(names[r["case"]]), cell(r["mesh"]), cell(f"{r['cells']:,}"), cell(E(res), t)])
    return table(["case", "mesh preset", "cells", "difference from the closed-form solution"], rows)


def topology_table():
    pub = {(60, 1.8): 189.14, (150, 4.5): 191.49}
    patch = {(r["nx"], r["radius_cells"]): r["patch"]["heaviside_compliance"] for r in load("topopt_reference_patch.json")}
    point = {(r["nx"], r["radius_cells"]): r["point"]["heaviside_compliance"] for r in load("topopt_reference_patch.json")}
    rows = []
    files = [("topopt_mbb_150x50_r4p5.json", 150, 4.5, "1.0 mm"), ("topopt_mbb_150x50_r4p5_cell0p9.json", 150, 4.5, "0.9 mm"),
             ("topopt_mbb_60x20_r3.json", 60, 3.2, "1.0 mm"), ("topopt_mbb_60x20_r1p8_cell0p5.json", 60, 1.8, "0.5 mm")]
    for f, nx, rad, cellmm in files:
        d = load(f)
        w = d["compliance_dimensionless"]
        p = pub.get((nx, rad))
        pa, po = patch.get((nx, rad)), point.get((nx, rad))
        rows.append([cell(f"{nx} x {d['mesh'].split('x')[1]}, {cellmm} cells"), cell(f"{rad:g}"), cell(f"{w:.2f}"),
                     cell("-" if p is None else f"{p:.2f} ({pct(100 * (w - p) / p, 1)})", tone(None if p is None else 100 * (w - p) / p, 3, 8)),
                     cell("-" if po is None else f"{po:.2f} ({pct(100 * (w - po) / po, 1)})"),
                     cell("-" if pa is None else f"{pa:.2f} ({pct(100 * (w - pa) / pa, 1)})", tone(None if pa is None else 100 * (w - pa) / pa, 3, 8))])
    rows.append([cell("300 x 100"), cell("9"), cell("refused by the window (369 million filter links)"), cell("193.24"), cell("-"), cell("-")])
    return table(["model (half MBB beam)", "filter radius (cells)", "window, dimensionless compliance", "published (difference)", "paper's code, point load (difference)",
                  "paper's code, patch load like the window's (difference)"], rows)


def cavity_table():
    runs = load("cht_enclosure.json")["runs"]
    rows = []
    for r in sorted(runs, key=lambda r: (r["Ra"], r["cells"])):
        ref = "~" if r.get("Nu_ref_interpolated") else ""
        rows.append([cell(f"{r['Ra']:.0e}".replace("e+0", "e")), cell(E(r.get("variant") or f"L{r['L_mm']}").replace("L", "L = ", 1).replace(" depth ", " / depth ")), cell(f"{r['cell_mm']:g} mm"), cell(f"{r['cells']:,}"),
                     cell(f"{r['Nu_mean']:.3f}"), cell(f"{ref}{r['Nu_ref']:.3f}"), cell(pct(r["Nu_error_percent"]), tone(r["Nu_error_percent"], 3, 8)),
                     cell(f"{r['energy_balance_spread_percent']:.2f} %"), cell(pct(r["Vmax_error_percent"], 1) if r.get("Vmax_error_percent") is not None else "-")])
    return table(["Rayleigh number", "L / depth (mm)", "largest cell", "cells", "Nusselt (mean of the two walls)", "published", "difference", "hot-cold heat spread",
                  "largest speed, difference"], rows)


def aero_tables():
    d = load("ui_external_aero.json")["cases"]
    ref = d["plate"]["reference"]
    rows = [[cell(r["preset"]), cell(f"{r['cells']:,}"), cell(f"{r['Cf_viscous']:.5f}"), cell(f"{ref['Cf_Blasius']:.5f}"), cell(pct(r["Cf_viscous_error_pct"]), tone(r["Cf_viscous_error_pct"], 3, 8)),
             cell(pct(r["Cf_total_drag_error_pct"]), tone(r["Cf_total_drag_error_pct"], 3, 8)), cell(f"{r['solve_seconds']:.0f} s")] for r in d["plate"]["runs"]]
    t1 = table(["mesh", "cells", "Cf from the friction force", "Blasius", "difference", "difference from the drag card (friction + wedge pressure)", "solve"], rows)
    rows = []
    for key, c in d["cylinder"].items():
        for r in c["runs"]:
            rows.append([cell(f"{c['Re']}" + (" (air box twice as large)" if "big" in key else "")), cell(r["preset"]), cell(f"{r['cells']:,}"), cell(f"{r['Cd']:.3f}"), cell(f"{c['reference_Cd']:.3f}"),
                         cell(pct(r["Cd_error_pct"], 1), tone(r["Cd_error_pct"], 3, 8)), cell(f"{r['solve_seconds']:.0f} s")])
    t2 = table(["Reynolds number", "mesh", "cells", "Cd measured", "Cd published", "difference", "solve"], rows)
    return t1, t2


# ------------------------------------------------------------------------------------------------------------------ the page
def gallery():
    items = [
        ("The examples in the window (end to end)", [
            ("example_cantilever_slender_1_start_screen.jpg", "The start screen: every study card lists its literature benchmarks under the button of its older example."),
            ("example_start_screen_bottom_flutter_coming_soon.jpg", "The bottom of the start screen: the Electronics cooling, External aerodynamics and Topology optimisation benchmarks, and the flutter card marked Flutter: coming soon, with no New or Example button."),
            ("example_cantilever_slender_2_setup_note.jpg", "After pressing the slender cantilever example: the Setup step with the material, the fixed root, the 100 N tip load and the Literature benchmark block (problem, published value, source, accuracy, what to press)."),
            ("example_cantilever_slender_3_mesh.jpg", "Mesh step after Generate mesh (19,705 cells at the 3.5 mm cells the example set)."),
            ("example_cantilever_slender_4_result_card.jpg", "Results summary after Run the simulation: the card of this result against the published value (tip deflection 1.5224 mm against 1.5268 mm, -0.28 %).")]),
        ("Static structural", [
            ("static_cantilever_slender_4_results_2.1mm.jpg", "Slender cantilever: von Mises stress on the deformed beam (2.1 mm cells)."),
            ("static_cantilever_slender_5_probe_2.1mm.jpg", "Slender cantilever: a probe on the top face reads the bending stress at a station, compared with 6 P (L - x) / (b h^2)."),
            ("static_plate_with_a_hole_4_results_3.0mm_hole0.15.jpg", "Plate with a hole: the stress concentrates at the edge of the hole (finest hole cells, 0.15 mm)."),
            ("static_plate_with_a_hole_6_calculix_check.jpg", "The same plate solved with CalculiX: the same values to the digits shown.")]),
        ("Vibration (modal)", [
            ("modal_cantilever_bar_4_results_list.jpg", "Cantilever bar: the list of natural frequencies in the Results summary."),
            ("modal_cantilever_bar_5_mode1.jpg", "Cantilever bar: the first mode shape (bending in the thin direction, 104.6 Hz)."),
            ("modal_free_free_bar_failed_2.5mm.jpg", "Free-free bar on a mesh of 2.5 mm: at the time of this run the eigen-solver refused it with a message (issue #66, fixed 2026-12-08).")]),
        ("Heat conduction", [
            ("heat_slab_conv_fine_4_results.jpg", "Wall with convection on one end: temperature and the heat flow of each boundary."),
            ("heat_fin_convective_fine_5_probe.jpg", "Straight fin with a convecting tip: a probe at the tip reads its temperature."),
            ("heat_plate_cooling_medium_5_probe_050.jpg", "Plane wall cooling: probes at the middle and at the cooled face at half the time.")]),
        ("Topology optimisation", [
            ("topopt_mbb_150x50_r4p5_2_setup.jpg", "Half MBB beam 150 x 50: the setup with the two symmetry planes, the load and the roller."),
            ("topopt_mbb_150x50_r4p5_6_shape.jpg", "The optimised shape at the 50 % density threshold."),
            ("topopt_mbb_60x20_r1p8_cell0p5_6_shape.jpg", "The 60 x 20 beam at the paper's own radius (0.5 mm cells).")]),
        ("Electronics cooling: the heated cavity", [
            ("cht_cavity_Ra1e4_1.5mm_2_setup.jpg", "Cavity at Ra 1e4: the two plates at their temperatures and the slip walls front and back."),
            ("cht_cavity_Ra1e4_1.5mm_5_results.jpg", "Cavity at Ra 1e4: the convergence line, the residuals and the velocity plane."),
            ("cht_cavity_Ra1e4_1.5mm_6_horizontal_midline.jpg", "Cavity at Ra 1e4: the speed along the horizontal middle line."),
            ("cht_cavity_Ra1e5_2.0mm_5_results.jpg", "Cavity at Ra 1e5, where the Nusselt number reads 8 % high.")]),
        ("External aerodynamics", [
            ("aero_plate_2_setup.jpg", "Flat plate: the setup with the air flowing at 3 m/s."),
            ("aero_plate_coarse_4c_layers.jpg", "Flat plate: the wall layers on a cut through the plate."),
            ("aero_plate_6_yplus_coarse.jpg", "Flat plate: the wall y+ block."),
            ("aero_cylinder_re40_7_velocity_medium.jpg", "Cylinder at Re 40: the velocity field with the wake."),
            ("aero_cylinder_re40_5_results_quick.jpg", "Cylinder at Re 40: the drag force and the drag area card.")]),
    ]
    out = []
    for group, imgs in items:
        figs = []
        for name, cap in imgs:
            assert (DOCS / "img" / name).is_file(), name
            figs.append(f'<figure><a href="img/{name}"><img src="img/{name}" alt="{E(cap)}" loading="lazy"></a><figcaption>{E(cap)}</figcaption></figure>')
        out.append(f"<h3>{E(group)}</h3><div class=\"gallery\">{''.join(figs)}</div>")
    return "".join(out)


CSS = """
:root { --bg:#fbfbfa; --fg:#1d2733; --muted:#5c6b7a; --card:#ffffff; --line:#d9dee3; --accent:#1b6ec2; --ok:#17794a; --warn:#9a6700; --bad:#b42318; --okbg:#e7f5ec; --warnbg:#fdf3dc; --badbg:#fde8e6; --code:#eef1f4; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#14181d; --fg:#e3e8ee; --muted:#9aa7b4; --card:#1c222a; --line:#2f3944; --accent:#6db3f2; --ok:#5fd394; --warn:#f0c65a; --bad:#ff8d82; --okbg:#173225; --warnbg:#3a2f12; --badbg:#40201d; --code:#232b34; } }
:root[data-theme="dark"] { --bg:#14181d; --fg:#e3e8ee; --muted:#9aa7b4; --card:#1c222a; --line:#2f3944; --accent:#6db3f2; --ok:#5fd394; --warn:#f0c65a; --bad:#ff8d82; --okbg:#173225; --warnbg:#3a2f12; --badbg:#40201d; --code:#232b34; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1080px; margin: 0 auto; padding: 24px 16px 64px; }
h1 { font-size: 1.9rem; margin: 0 0 6px; } h2 { font-size: 1.35rem; margin: 40px 0 8px; border-bottom: 1px solid var(--line); padding-bottom: 6px; }
h3 { font-size: 1.1rem; margin: 26px 0 6px; } h4 { font-size: 1rem; margin: 22px 0 4px; }
p, li { max-width: 78ch; } a { color: var(--accent); } code { background: var(--code); padding: 1px 5px; border-radius: 4px; font-size: .9em; }
.lead { color: var(--muted); font-size: 1.05rem; max-width: 78ch; }
.callout { border:1px solid var(--line); border-left: 4px solid var(--warn); background: var(--warnbg); padding: 10px 14px; border-radius: 6px; margin: 16px 0; max-width: 90ch; }
.callout.ok { border-left-color: var(--ok); background: var(--okbg); }
.scroll { overflow-x: auto; margin: 8px 0 14px; }
table { border-collapse: collapse; width: 100%; background: var(--card); font-size: .92rem; }
caption { text-align: left; color: var(--muted); padding: 4px 0; }
th, td { border: 1px solid var(--line); padding: 5px 8px; text-align: left; vertical-align: top; }
th { background: var(--code); font-weight: 600; }
td.ok { color: var(--ok); font-weight: 600; } td.warn { color: var(--warn); font-weight: 600; } td.bad { color: var(--bad); font-weight: 600; }
.gallery { display:grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
figure { margin:0; background: var(--card); border:1px solid var(--line); border-radius: 8px; padding: 8px; }
figure img { width:100%; height:auto; display:block; border-radius: 4px; } figcaption { font-size: .85rem; color: var(--muted); margin-top: 6px; }
nav ul { columns: 2; padding-left: 18px; } .small { font-size: .88rem; color: var(--muted); }
@media (max-width: 600px) { nav ul { columns: 1; } h1 { font-size: 1.5rem; } }
"""


def window_check() -> str:
    """What the end-to-end run of an example in the real window showed (benchmarks/results/example_*.json, made by benchmarks/ui/run_example_flow.py)."""
    rows = []
    for f in sorted(RES.glob("example_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if "comparison" not in d:
            continue
        for c in d["comparison"]:
            rows.append([cell(E(d["example"])), cell(E(" ".join(c["label"].split()))), cell(E(c["measured"])), cell(E(c["literature"])), cell(E(c["error"]))])
    if not rows:
        return ""
    return ("<h4>Checked in the real window</h4><p>The example was started with a mouse click on its button on the start screen, then <b>Generate mesh</b> and <b>Run the simulation</b> were pressed, and the card of the Results summary was read "
            "(<code>benchmarks/ui/run_example_flow.py</code>; pictures at the end of this page).</p>"
            + table(["example", "quantity", "this run", "published", "difference"], rows))


def page() -> str:
    t_aero_plate, t_aero_cyl = aero_tables()
    version = load("ui_static_structural.json").get("version", "")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Literature benchmarks</title>
<meta name="description" content="What the Mechanical Simulation Workbench was checked against in the literature, how, and how close it got.">
<style>{CSS}</style></head><body><main>
<h1>Literature benchmarks of the Mechanical Simulation Workbench</h1>
<p class="lead">Each study type (except flutter, which is coming soon) was run on a problem with a published answer, and the result was compared with that answer. This page says what was
done, how, what the numbers are, and where the agreement is poor or unexplained. Recorded on version {E(version)}; the numbers in the tables are read from <code>benchmarks/results/*.json</code>
when this page is made (<code>benchmarks/ui/make_index_html.py</code>).</p>

<div class="callout"><b>Read this first.</b> Agreement within a few percent is the usual result, not a guarantee. Four results are not good: the heated cavity at Rayleigh number 1e5 reads 8 % high
in Nusselt number, the cylinder reads 6 to 8 % high in drag against Dennis and Chang (8 to 10 % against the more accurate values of Fornberg), the optimised topology differs by about 5 % from the paper's own code when the loading is made the same, and the cavity's
speeds are 10 to 13 % low at Ra 1e3. Their causes were looked for and <b>not found</b>. Nothing was benchmarked for flutter, rotating zones, the symmetry mirror and the wall-layer view.</div>

<nav><h2>Contents</h2><ul>
<li><a href="#what">What was benchmarked</a></li><li><a href="#how">How: only through the window</a></li><li><a href="#examples">The benchmarks as examples in the application</a></li>
<li><a href="#static">Static structural</a></li><li><a href="#modal">Vibration (modal)</a></li><li><a href="#heat">Heat conduction</a></li><li><a href="#topology">Topology optimisation</a></li>
<li><a href="#cavity">Electronics cooling: heated cavity</a></li><li><a href="#aero">External aerodynamics</a></li><li><a href="#grades">Independent grading</a></li>
<li><a href="#limits">Limits and unexplained deviations</a></li><li><a href="#gallery">Pictures</a></li><li><a href="#docs">The module documents and the references</a></li></ul></nav>

<h2 id="what">What was benchmarked</h2>
<table><thead><tr><th>Study</th><th>Problem</th><th>Published answer</th><th>Where it comes from</th></tr></thead><tbody>
<tr><td>Static structural</td><td>Cantilever beam, slender and stocky; plate with a central hole in tension</td><td>Tip deflection (beam theory with shear), bending stress, stress concentration factor Kt = 2.5065</td><td>Timoshenko; Roark; Peterson</td></tr>
<tr><td>Vibration (modal)</td><td>Steel bar clamped at one end, and free-free</td><td>Bending, axial and torsion frequencies of beam theory</td><td>Blevins; Rao; Roark</td></tr>
<tr><td>Heat conduction</td><td>Wall, wall with convection, straight fin (two tips), plane wall cooling over time</td><td>Closed-form heat flow and temperatures, series solution in time</td><td>Incropera</td></tr>
<tr><td>Topology optimisation</td><td>Half MBB beam 60 x 20 and 150 x 50</td><td>Printed compliance 189.14 and 191.49 (Heaviside filter)</td><td>Andreassen et al. 2011</td></tr>
<tr><td>Electronics cooling</td><td>Differentially heated square cavity, Ra 1e3, 1e4, 1e5</td><td>Nusselt number 1.118, 2.243, 4.519 (and the speeds)</td><td>de Vahl Davis 1983</td></tr>
<tr><td>External aerodynamics</td><td>Laminar flat plate; circular cylinder at Re 20 and 40</td><td>Cf = 1.328 / sqrt(Re); Cd = 2.045 and 1.522 (Dennis and Chang; Fornberg 1980 gives 2.0001 and 1.4980)</td><td>Blasius; Dennis and Chang 1970; Fornberg 1980</td></tr>
<tr><td>Flutter</td><td colspan="3"><b>Coming soon</b> in the application. No benchmark yet.</td></tr></tbody></table>
<p>The full list of sources with the details that could not be checked is in <a href="REFERENCES.md">REFERENCES.md</a>.</p>

<h2 id="how">How: only through the window</h2>
<p>The benchmarks were run with a driver that sends real mouse clicks and typed text to the native window (<code>benchmarks/ui/driver.py</code>); nothing sets a study up through the engine or the
control layer. The driver reads the faces of the model to know where to click, and the Results cards to read the numbers; the steps of every run are numbered in
<code>docs/benchmarks/transcripts/</code>, the pictures are in <code>docs/benchmarks/img/</code>. Every run is repeatable with <code>benchmarks/ui/run_*.py</code> (a display with OpenGL; minutes to an hour a case).
The geometry is made as STEP files by <code>benchmarks/ui/cad_make.py</code> (boxes, a plate with a hole, a cylinder, a cavity of two plates and air) and imported through <b>File &gt; Import 3D model</b>.</p>

<h2 id="examples">The benchmarks as examples in the application</h2>
<p>Every benchmark (except the flutter one) is a bundled <b>example</b> on the start screen, under <b>Literature benchmarks</b> on the card of its study. Choose it, and the model comes in with
everything the benchmark typed in: the material, the supports and loads, the temperatures, the flow speed, the study settings, the mesh size, the air volume and the mirror planes. The Setup step shows
the problem, the published value, its source and how close the benchmark got; you press <b>Generate mesh</b> and <b>Run the simulation</b>, and the Results summary shows your result next to the published value.
The faces are found by where they are (position, direction, size), not by numbers, so they stay right when the file is read again. The mechanism is in <code>simwb/examplesetup.py</code> (a preset table per
example file) and the data in <code>simwb/benchmark_examples.py</code>.</p>

{window_check()}
<h2 id="static">Static structural</h2>
<p>Built-in finite elements (quadratic tetrahedra), steel with E = 210 GPa. Sources: Timoshenko and Roark (beam), Peterson (hole). Document: <a href="static_structural.md">static_structural.md</a>.</p>
{static_tables()}
<p><b>Peak stress at a clamped end is not a good measure</b>: it rises with refinement (117, 132, 146, 158 MPa on four meshes against the beam value of 120 MPa) because a fully clamped face has a stress singularity at its edges that a finer mesh
resolves better. The comparison is therefore made on the deflection and on probes away from the root. The three-faces-in-one-condition defect that this benchmark found (issue #65) is fixed.</p>

<h2 id="modal">Vibration (modal)</h2>
<p>Built-in finite elements, steel bar 200 x 10 x 5 mm. Beam theory has no shear or rotary inertia, so it over-predicts the higher bending modes of a slender bar; the lowest modes are where it is best.
Sources: Blevins, Rao, Roark. Document: <a href="vibration_modal.md">vibration_modal.md</a>.</p>
{modal_table()}
<p>In this run the free-free bar could not be refined beyond about 8,000 cells (issue #66). Fixed 2026-12-08: it now solves up to 42,847 cells, and no mode changes by more than 0.4 % from 4,889 cells on (checked outside the window).</p>

<h2 id="heat">Heat conduction</h2>
<p>Built-in finite elements (linear tetrahedra). Closed-form references from Incropera. Document: <a href="heat_conduction.md">heat_conduction.md</a>.</p>
{heat_table()}

<h2 id="topology">Topology optimisation</h2>
<p>The half MBB beam of Andreassen et al. (2011), 50 % of the mass kept. The window cannot reproduce the paper's problem exactly: its load and roller act on a 1 mm patch and not on a node, and its mesh is of tetrahedra. So
three references are compared: the printed value, the repository's port of the paper's code with the point load, and the same port with the patch load. The compliance is made dimensionless as the paper does (two times the
window's number, because the window models half the thickness). Document: <a href="topology_optimization.md">topology_optimization.md</a>.</p>
{topology_table()}
<div class="callout"><b>The agreement with the printed value at 150 x 50 (-0.13 %) is not a pass on its own.</b> It compares a point-load number with a patch-loaded model; with the loading matched the window is +4.6 % away from the paper's
code. Three optimised results differ from it by +4.6 %, -5.1 % and +4.1 % (signs differ), so the honest statement is: about 5 %, not better. The cause of the 5 % was not isolated.</div>

<h2 id="cavity">Electronics cooling: the differentially heated cavity</h2>
<p>OpenFOAM <code>chtMultiRegionSimpleFoam</code>, steady and laminar, air as a perfect gas with buoyancy. The cavity is the air between two copper plates in one STEP file, with slip walls front and back to make the flow
two-dimensional. Nu = Q / (k dT depth) from the heat each plate gives to the air. Source: de Vahl Davis (1983); <b>the table values were recalled, not read from the paper</b>. A tilde (~) marks reference values interpolated between the
paper's points. Document: <a href="cht_enclosure.md">cht_enclosure.md</a>.</p>
{cavity_table()}
<p>The error grows with the Rayleigh number (+8 % at 1e5) and was not explained; the largest speed is 10 to 13 % low at Ra 1e3 and does not improve with the mesh. Ra 1e4 is not monotone (+0.1 % on one mesh, -4.3 % on a finer one whose plates differ by 1.2 % in heat): take 4 % as its uncertainty.</p>

<h2 id="aero">External aerodynamics</h2>
<p>OpenFOAM <code>simpleFoam</code>, steady laminar flow. Sources: Blasius (plate), Dennis and Chang and Fornberg (cylinder). Document: <a href="external_aero.md">external_aero.md</a>.</p>
<h4>Laminar flat plate (L = 1 m, 3 m/s, Re = 2.0e5)</h4>
{t_aero_plate}
<p>The friction error changes sign between the two meshes and rebuilding the same mesh scatters it by about 1.5 points, so read it as within 3 %.</p>
<h4>Circular cylinder (10 mm diameter, a 100 mm slice with slip walls)</h4>
{t_aero_cyl}
<div class="callout">The cylinder reads 6.5 to 8 % high in every run against Dennis and Chang, and 8 to 10 % against Fornberg, whose values are the more accurate (Cd 2.0001 at Re 20 and 1.4980 at Re 40, unbounded flow). A larger air box and a finer mesh do not remove it. This is an error bar of the setup, not a pass; the NACA 0012 airfoil was not run (the published data are at chord Reynolds numbers of 3 million and up).</div>

<h2 id="grades">Independent grading</h2>
<p>Each benchmark was judged by a separate reviewer on the method (was it done properly, through the interface) and on the outcome (are the numbers and the claims right), 1 to 7, pass at 6.5. The scores were given to the author of
this page by the project owner; the grader's reports are not stored in the repository.</p>
<table><thead><tr><th>Benchmark</th><th>Method</th><th>Outcome</th></tr></thead><tbody>
<tr><td>Heat conduction</td><td class="ok">6.5</td><td class="ok">6.5</td></tr>
<tr><td>Topology optimisation</td><td class="ok">6.5</td><td class="warn">6.0</td></tr>
<tr><td>Heated cavity</td><td class="ok">6.5</td><td class="bad">5.5</td></tr>
<tr><td>Plate with a hole</td><td class="warn">6.0</td><td class="warn">6.0 (before its caption fix)</td></tr>
<tr><td>Cylinder</td><td class="ok">6.5</td><td class="bad">5.0</td></tr>
<tr><td>Beam bending and modal</td><td colspan="2">not independently graded</td></tr>
<tr><td>Flat plate</td><td colspan="2">no score was given to the author of this page</td></tr></tbody></table>

<h2 id="limits">Limits and unexplained deviations</h2>
<ul>
<li><b>Heated cavity at Ra 1e5: +8 % in Nusselt number</b> on every mesh (3 mm: +8.6 %, 2 mm: +8.0 %), also with a thinner cavity (+8.2 %) and at a halved temperature difference (+7.4 %). Not tested: a Boussinesq run (the study has none), the discretisation, and whether the recalled table value of 4.519 is right.</li>
<li><b>Cylinder: +6.5 to +8 %</b> in drag at Re 20 and 40. Mesh and air box tested; the near field and the wake of the meshes are coarser than the program's own advice, which was not tested as the cause.</li>
<li><b>Topology: about 5 %</b> from the paper's code with the loading matched, in both directions; one finer mesh did not change it. Candidates not separated: the projection, the grey material left, the element, the stopping.</li>
<li><b>Cavity speeds</b> are 10 to 13 % low at Ra 1e3 and about 5 % low at 1e4. The reference value was recalled, not checked.</li>
<li><b>Flat plate</b>: the sign of the friction error changes with the mesh; the warnings of 78 degrees non-orthogonality were not shown to be harmless.</li>
<li><b>Not benchmarked:</b> flutter (coming soon; no example, no benchmark), rotating zones (MRF and sliding meshes), the symmetry mirror of the results, the wall-layer view, the CalculiX solver beyond one plate, the NACA 0012 airfoil, the sensitivity filter and several load cases of the topology study.</li>
<li>The 300 x 100 topology beam is refused (filter-link cap).</li>
<li>Several reference values were recalled from memory and not checked against the publications: see <a href="REFERENCES.md">REFERENCES.md</a>.</li></ul>

<h2 id="gallery">Pictures</h2>
<p class="small">Each picture is a screenshot of the window during a run. Click one for the full size.</p>
{gallery()}

<h2 id="docs">The module documents and the references</h2>
<ul>
<li><a href="static_structural.md">Static structural</a> - cantilever beam, plate with a hole</li>
<li><a href="vibration_modal.md">Vibration (modal)</a> - clamped and free-free bar</li>
<li><a href="heat_conduction.md">Heat conduction</a> - wall, fin, transient cooling</li>
<li><a href="topology_optimization.md">Topology optimisation</a> - half MBB beam</li>
<li><a href="cht_enclosure.md">Electronics cooling (conjugate heat transfer)</a> - heated cavity</li>
<li><a href="external_aero.md">External aerodynamics</a> - flat plate, cylinder</li>
<li><a href="REFERENCES.md">References</a> - every source, with what could not be verified</li>
<li><a href="../USER_MANUAL.md">User manual</a> and <a href="../TECHNICAL_MANUAL.md">technical manual</a> (the section "Benchmark examples")</li></ul>
</main></body></html>
"""


def main():
    OUT.write_text(page(), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
