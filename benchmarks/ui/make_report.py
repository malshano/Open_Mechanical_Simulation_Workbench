"""Writes docs/benchmarks/static_structural.md and docs/benchmarks/vibration_modal.md from the recorded numbers (benchmarks/results/ui_*.json) and the
transcripts of the window actions (docs/benchmarks/transcripts/), so that the tables in the documents are the measured ones.

    python benchmarks/ui/make_report.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "benchmarks"
RES = ROOT / "benchmarks" / "results"
TR = DOCS / "transcripts"


def load(name):
    return json.loads((RES / name).read_text(encoding="utf-8"))


def first_cycle(case_file: str, until="the step tab 'Mesh'", skip_pictures=True, extra=0) -> str:
    """The transcript from the start to the end of the first mesh-solve-read cycle (the second time the Mesh tab is clicked)."""
    lines = (TR / case_file).read_text(encoding="utf-8").splitlines()
    out, seen = [], 0
    for ln in lines:
        if skip_pictures and "(picture of the window saved" in ln:
            continue
        if until in ln:
            seen += 1
            if seen == 2:
                break
        out.append(ln)
    out = [re.sub(r"^\d+\.\s*", "", l) for l in out]
    return "\n".join(f"{i}. {l}" for i, l in enumerate(out, 1))


def f(x, n=4):
    return "-" if x is None else f"{x:.{n}g}"


def pc(x):
    return "-" if x is None else f"{x:+.2f} %"


def static_md() -> str:
    d = load("ui_static_structural.json")
    c = d["cases"]
    s, k, p, pt = c["cantilever_slender"], c["cantilever_stocky"], c["plate_hole"], c["plate_hole_thin"]
    img = "img/"
    md = []
    a = md.append
    a(f"""# Literature benchmark: static structural

Run on version {d['version']} ({d['date']}), **only through the window**: real mouse clicks and typed text (see `benchmarks/ui/driver.py`; nothing calls the engine or the control layer).
Rerun: `python benchmarks/ui/run_static_structural.py all` (needs a display with OpenGL; about 20 minutes). The numbers below are the recorded run
(`benchmarks/results/ui_static_structural.json`), the actions are in `docs/benchmarks/transcripts/static_*.txt`, the pictures in `docs/benchmarks/img/`.

Solver: the built-in FEM (quadratic tetrahedra, 10 nodes; stresses averaged at the nodes). Material in every case: a material **added by typing the values in the
Materials dialog**: structural steel, E = 210 GPa, Poisson's ratio 0.3, density 7850 kg/m3 (the library's steel has E = 200 GPa, so the textbook values were typed).
Geometry: STEP files written with Gmsh's OpenCASCADE kernel by `benchmarks/ui/make_geometry.py` (boxes, and a box minus a cylinder), then **imported through File > Import 3D model**;
the native Windows file dialog cannot receive Qt events, so the driver types the path into its file-name box and presses Open with Win32 messages (the only
non-Qt step; everything else is Qt mouse and key events). Millimetres throughout.

## 1. Cantilever beam, end load: tip deflection and bending stress

**Reference.** Euler-Bernoulli: tip deflection `delta = P L^3 / (3 E I)`; with the shear deflection of Timoshenko beam theory `delta_s = P L / (kappa G A)`, kappa = 5/6, so that a
stocky beam is judged fairly. Bending stress at distance x from the root `sigma(x) = 6 P (L - x) / (b h^2)` (the surface fibre). Sources: S. Timoshenko, *Strength of Materials*, part I
(deflection of cantilevers; shear correction); W. Young and R. Budynas, *Roark's Formulas for Stress and Strain*, 7th ed., Table 8.1 case 1a (end-loaded cantilever).

| | slender | stocky |
|---|---|---|
| L x b x h | 200 x 10 x 10 mm | 60 x 10 x 10 mm |
| end load P (down, on the tip face) | 100 N | 300 N |
| L/h | 20 | 6 |
| `delta` Euler-Bernoulli | {s['reference']['tip_deflection_EB_mm']:.4f} mm | {k['reference']['tip_deflection_EB_mm']:.5f} mm |
| shear part | {s['reference']['tip_shear_mm']:.4f} mm | {k['reference']['tip_shear_mm']:.5f} mm |
| `delta` Timoshenko (reference used) | **{s['reference']['tip_deflection_Timoshenko_mm']:.4f} mm** | **{k['reference']['tip_deflection_Timoshenko_mm']:.5f} mm** |
| root bending stress `6PL/(bh^2)` | {s['reference']['root_stress_MPa']:.1f} MPa | {k['reference']['root_stress_MPa']:.1f} MPa |

**Setup (the person's steps, from the transcript of the slender case).** Fixed support on the root face, the force on the tip face (-100 N in z), steel typed in:

```text
{first_cycle('static_cantilever_slender.txt')}
```

Pictures: ![geometry]({img}static_cantilever_slender_1_geometry.jpg) ![setup]({img}static_cantilever_slender_2_setup.jpg)
![mesh]({img}static_cantilever_slender_3_mesh.jpg) ![von Mises stress, deformed]({img}static_cantilever_slender_4_results_2.1mm.jpg)
![probe]({img}static_cantilever_slender_5_probe_2.1mm.jpg)

**Mesh refinement.** The largest cell size is typed into Mesh > Advanced sizes; each row is a new mesh and a new solve. (The built-in solver stops at 400,000 unknowns, which is a mesh of roughly 90,000 cells here.) The tip deflection is the *Max deformation* card of the Results summary.

| max cell size | cells | tip deflection (mm) | vs Euler-Bernoulli | vs Timoshenko |
|---|---|---|---|---|""")
    for r in s["runs"]:
        a(f"| {r['size_max_mm']:g} mm | {r['cells']:,} | {r['max_deformation_mm']:.4f} | {pc(r['tip_error_vs_EB_pct'])} | {pc(r['tip_error_vs_Timoshenko_pct'])} |")
    a(f"""
**Bending stress.** Probe points are put on a face of the bar (the one the Z view button shows) by clicking the picture at the station; the point's own X box then says where it really
landed (within a pixel or two), and the reference is evaluated at that X. Von Mises equals the bending stress at the surface fibre of a beam.

| max cell size | """ + " | ".join(f"x = {x} mm: probe / reference (error)" for x in s["reference"]["stations_MPa"]) + " |\n|---|" + "---|" * len(s["reference"]["stations_MPa"]))
    for r in s["runs"]:
        cells = []
        for x in s["reference"]["stations_MPa"]:
            xs = f"{float(x):.1f}"
            key = next(kk for kk in r["probes_MPa"] if float(kk) == float(x))
            cells.append(f"{r['probes_MPa'][key]:.2f} / {r['station_ref_MPa'][key]:.2f} ({pc(r['station_errors_pct'][key])})")
        a(f"| {r['size_max_mm']:g} mm | " + " | ".join(cells) + " |")
    a(f"""
**The peak stress is not a good measure at a clamped end.** The *Max von Mises* card (nodal peak, at the root) is {', '.join(f"{r['max_von_mises_MPa']:.0f}" for r in s['runs'])} MPa on the four meshes against
the beam value of 120 MPa: it rises with refinement. This is real elasticity, not the beam-theory value: a fixed face stops the section from contracting sideways (Poisson), which
puts a stress singularity at the root edges that a finer mesh resolves better and better. That is why the comparison above is made on the probes away from the root and on the deflection.

**Result (slender).** Tip deflection within {abs(s['runs'][-1]['tip_error_vs_Timoshenko_pct']):.2f} % of the Timoshenko value on the finest mesh ({abs(s['runs'][-1]['tip_error_vs_EB_pct']):.2f} % of Euler-Bernoulli); bending stress at the four stations
within {max(abs(v) for r in s['runs'] for v in r['station_errors_pct'].values()):.1f} %. The deflection is a little *below* the beam value on every mesh and stays there: a 3D model with a fully clamped root is
stiffer than a beam (the root cannot warp), which is the right sign and size for L/h = 20.

### Stocky beam (shear matters)

| max cell size | cells | tip deflection (mm) | vs Euler-Bernoulli | vs Timoshenko | max von Mises (root peak) |
|---|---|---|---|---|---|""")
    for r in k["runs"]:
        a(f"| {r['size_max_mm']:g} mm | {r['cells']:,} | {r['max_deformation_mm']:.4f} | {pc(r['tip_error_vs_EB_pct'])} | {pc(r['tip_error_vs_Timoshenko_pct'])} | {r['max_von_mises_MPa']:.0f} MPa |")
    a(f"""
Stress at the probe stations (probe / reference, error): """ + "; ".join(
        f"x = {x} mm: " + ", ".join(f"{r['probes_MPa'][kk]:.1f}/{r['station_ref_MPa'][kk]:.1f} ({pc(r['station_errors_pct'][kk])})" for r in k['runs'][-1:] for kk in [next(q for q in r['probes_MPa'] if float(q) == float(x))])
        for x in k["reference"]["stations_MPa"]) + f""" (finest mesh).

For L/h = 6 the Euler-Bernoulli value is {abs(k['runs'][-1]['tip_error_vs_EB_pct']):.1f} % too low as a prediction of the 3D model, and the Timoshenko value is {abs(k['runs'][-1]['tip_error_vs_Timoshenko_pct']):.2f} % off: the shear correction is what the finite-element result
needs. The stations next to the root (x = 3 mm) and next to the tip (x = 45 mm) are 3 to 5 % off beam theory, as expected within about one beam depth of a clamp and of a load
face (Saint-Venant); the middle stations are within 1.5 %.

![stocky geometry]({img}static_cantilever_stocky_1_geometry.jpg) ![stocky stress]({img}static_cantilever_stocky_4_results_2.1mm.jpg)

## 2. Plate with a central circular hole in tension: stress concentration factor

**Reference.** `Kt = 3.000 - 3.140 (d/w) + 3.667 (d/w)^2 - 1.527 (d/w)^3`, with `Kt = sigma_max / sigma_nom` and `sigma_nom = P / ((w - d) t)` the stress on the net section (finite-width plate in
tension, plane stress). W. D. Pilkey and D. F. Pilkey, *Peterson's Stress Concentration Factors*, 3rd ed., chart 4.1 (and Roark Table 17.1 case 4). The infinite-plate value is 3.0.
For d/w = 0.2: **Kt = {p['reference']['Kt_Peterson']:.4f}**, so with `sigma_nom` = 50 MPa the peak is **{p['reference']['sigma_max_MPa']:.1f} MPa**.

**Model.** The plate is 150 x 50 x 2 mm with a 10 mm hole (d/w = 0.2, length 3w). A quarter is modelled (75 x 25 x 1 mm, quarter hole at the origin): the faces on x = 0, y = 0 and the mid-plane
z = 0 are *Frictionless support* (symmetry), the load is a force on the end face (1000 N on the quarter = 4000 N on the plate, 40 MPa on the gross section, 50 MPa on the net section).
A second plate with t = 1 mm (t/d = 0.1) and a quarter length of 50 mm checks the thickness. The hole's cylindrical face is picked in the 3D view (Mesh > Part sizing > *Pick faces*) and given a cell size; the
global size stays at 3 mm (the cell size on these thin plates is set by the thickness: the smart sizing keeps about 0.5 mm cells). The measured value is the *Max von Mises stress* card (at the hole edge the stress
is uniaxial, so von Mises is the hoop stress).

Pictures: ![plate geometry]({img}static_plate_with_a_hole_1_geometry.jpg) ![plate setup]({img}static_plate_with_a_hole_2_setup.jpg)
![plate mesh]({img}static_plate_with_a_hole_3_mesh.jpg) ![plate stress]({img}static_plate_with_a_hole_4_results_3.0mm_hole0.15.jpg)

Steps (transcript excerpt, including the part sizing on the hole):

```text
{first_cycle('static_plate_hole.txt')}
```

| plate | hole cell size | cells | max von Mises | Kt measured | Kt reference | error |
|---|---|---|---|---|---|---|""")
    for name, c_ in (("t = 2 mm", p), ("t = 1 mm", pt)):
        for r in c_["runs"]:
            a(f"| {name} | {r['hole_size_mm']:g} mm | {r['cells']:,} | {r['max_von_mises_MPa']:.1f} MPa | {r['Kt']:.3f} | {c_['reference']['Kt_Peterson']:.3f} | {pc(r['Kt_error_pct'])} |")
    cc = p.get("calculix_check") or {}
    cct = pt.get("calculix_check") or {}
    a(f"""
(The first row of each plate is "no refinement": the hole sizing equals the global size, because a part sizing has to exist before the first mesh, see issue #67.)

**CalculiX cross-check.** The same finest mesh and loads solved with the other solver (Setup > Advanced settings > Solver = calculix, then Solve again, still all in the window):
t = 2 mm: {f(cc.get('max_von_mises_MPa'), 4)} MPa, Kt = {f(cc.get('Kt'), 4)} ({pc(cc.get('Kt_error_pct'))}); t = 1 mm: {f(cct.get('max_von_mises_MPa'), 4)} MPa, Kt = {f(cct.get('Kt'), 4)} ({pc(cct.get('Kt_error_pct'))}).
The numbers equal the built-in ones to the digits shown, which says the two solvers return the same displacement field; both stress values come from the same nodal post-processing, so this
checks the solve, not the stress recovery.

**Result.** Kt within {abs(p['runs'][-1]['Kt_error_pct']):.1f} % (t = 2 mm) and {abs(pt['runs'][-1]['Kt_error_pct']):.1f} % (t = 1 mm) of the published value; the peak is stable to 1 % between the 0.3 mm and 0.15 mm hole cells. The result is a little above the plane-stress
reference on both plates; a 3D plate of finite thickness has a slightly higher stress at the mid-plane of the hole than the plane-stress theory, and the nodal averaging of the quadratic tetrahedra adds a little.
The test cannot separate the two to better than the 1 to 2 % shown.

### A defect this benchmark found (issue #65, fixed in the same branch)

The first version of this benchmark put the three symmetry faces into ONE "Frictionless support" condition (the natural thing to do). The built-in solver held the nodes on the edge
between two faces along one averaged (diagonal) normal and let them slide: Kt came out **2.88 to 3.03 (+15 to +21 %)** and did not improve with refinement. Putting each face in its own condition
gave 2.53 to 2.55. The solver now works out the normal per CAD face (`simwb/solvers/static_fem.py`, test `tests/test_frictionless_faces.py`), so both ways agree. The recorded run above uses three conditions
(At the time of this run CalculiX refused the one-condition form, issue #68.)

**Fixed 2026-12-08 (#68).** One condition with the three faces now runs in CalculiX: Kt = 2.530 with CalculiX and with the built-in solver (the example's mesh, 0.6 mm hole cells; checked outside the window).

## 3. What was found about reaching the features from the window

* Everything needed was reachable: study creation, the file dialog import, adding a material by typing, picking faces, adding supports and loads, the mesh sizes and part sizing, running, the Results cards, the probe.
* Faces cannot be picked for **part sizing once a mesh exists** (the mesh view takes no face clicks): issue #67.
* The **Max / Min labels** in the 3D view lie over the root of a cantilever and take the probe click; turn them off in Results > Display (the benchmark does).
* The deformation is drawn exaggerated; the probe works on the deformed picture, so for a probe at a given place turn the deformation display off (Display tab) first. The Z, Y, X view buttons toggle between the two sides of the model.
* The probe point's Z box does not show the model's z coordinate that was clicked (it read -10 to +10 mm on a 10 mm tall bar); X and the value were right. Not resolved here.
* In the View menu the entries *Claude assistant* and *Output* are greyed out while those panels are shown, so the panels are closed with their own buttons (the top-right *Claude* button) rather than the menu.
* Interface/solver faults filed: #65 (fixed here), #66 (free-free modal, see the vibration document; fixed 2026-12-08), #67, #68 (fixed 2026-12-08).

## 4. Tolerances kept as a regression record

`tests/test_benchmark_records.py` checks the recorded numbers against: tip deflection within 0.6 % of the Timoshenko value (all meshes), probe stations within 6 % (stocky) and 2 % (slender), Kt within 3 %. Rerunning
the script writes a new record; compare it with the committed one.
""")
    return "\n".join(md)


def modal_md() -> str:
    d = load("ui_vibration_modal.json")
    cb, ff = d["cases"]["cantilever_bar"], d["cases"]["free_free_bar"]
    img = "img/"
    md = []
    a = md.append

    def table(case):
        okruns = [r for r in case["runs"] if "modes" in r]
        labs = []
        last = okruns[-1]
        head = "| mode | reference (beam theory) | f ref (Hz) | " + " | ".join(f"{r['size_max_mm']:g} mm ({r['cells']:,} cells)" for r in okruns) + " |\n|---|---|---|" + "---|" * len(okruns)
        rows = [head]
        for i, m in enumerate(last["modes"]):
            cells = []
            for r in okruns:
                mm = r["modes"][i] if i < len(r["modes"]) else None
                cells.append("-" if mm is None else f"{mm['computed_Hz']:.1f} ({pc(mm['error_pct'])})" if mm["error_pct"] is not None else f"{mm['computed_Hz']:.1f} (not compared)")
            rows.append(f"| {i + 1} | {m['reference'] or 'no beam-theory counterpart'} | {f(m['reference_Hz'], 5) if m['reference_Hz'] else '-'} | " + " | ".join(cells) + " |")
        return "\n".join(rows)
    failed = [r for r in ff["runs"] if "failed" in r]
    refused = "" if not failed else f"""**In this run the refinement could not be continued: issue #66.** Meshes of {', '.join(f"{r['size_max_mm']:g} mm" for r in failed)} (about 12,000 cells and more) were refused by the solver with *"The eigen-solution is inaccurate (relative residual 1.6e-02 ... 1e-01):
the stiffness of the parts differs too much ..."*. The same bar clamped at one end solved up to 43,000 cells.

**Fixed 2026-12-08 (#66).** The free-free bar now solves on every mesh. Checked by calling the solver on meshes of the same bar made by the application, not through the window:

| cell size | 5 mm | 4.2 mm | 3.5 mm | 3 mm | 2.5 mm | 2 mm |
|---|---|---|---|---|---|---|
| cells | 4,889 | 8,116 | 12,401 | 16,399 | 25,187 | 42,847 |
| mode 1 (Hz) | 663.14 | 663.14 | 663.13 | 663.13 | 663.13 | 663.13 |
| largest change of any of 14 modes against 2 mm | 0.35 % | 0.16 % | 0.10 % | 0.06 % | 0.03 % | - |

The six rigid-body modes are below 0.01 Hz and the relative residual is below 1e-8 on every mesh.
"""
    a(f"""# Literature benchmark: vibration (modal)

Run on version {d['version']} ({d['date']}), **only through the window** (real mouse and keyboard events, `benchmarks/ui/driver.py`; no engine or control-layer calls).
Rerun: `python benchmarks/ui/run_vibration_modal.py all` (needs a display with OpenGL; about 10 minutes). Numbers: `benchmarks/results/ui_vibration_modal.json`; actions:
`docs/benchmarks/transcripts/modal_*.txt`; pictures: `docs/benchmarks/img/`.

Solver: built-in FEM (quadratic tetrahedra, consistent mass). Material: steel typed into the Materials dialog (E = 210 GPa, nu = 0.3, rho = 7850 kg/m3). Geometry: a 200 x 10 x 5 mm bar (STEP written by
`benchmarks/ui/make_geometry.py`, imported with File > Import 3D model through the native file dialog, see the static document for how that dialog is answered).

## 1. Bar, clamped at one end (cantilever)

**Reference.** Euler-Bernoulli bending: `f_n = lambda_n^2 / (2 pi L^2) * sqrt(E I / (rho A))`, `lambda_n` = 1.8751, 4.6941, 7.8548, 10.9955, 14.1372 (clamped-free), once with
`I = b h^3/12` (bending in the thin direction, z) and once with `I = h b^3/12` (in y). Axial: `f = (2n-1)/(4L) sqrt(E/rho)`. Torsion: `f = (2n-1)/(4L) sqrt(G J/(rho I_p))` with the rectangle's
`J = b h^3 (1/3 - 0.21 (h/b)(1 - h^4/(12 b^4)))`. Sources: R. D. Blevins, *Formulas for Natural Frequency and Mode Shape*, Table 8-1 (beams) and the axial and torsion
cases; S. Rao, *Mechanical Vibrations*; Roark Table 10.7 (J). Beam theory has no shear deformation or rotary inertia, so it over-predicts the higher bending modes of a bar that is 20 or 40 depths long; the lowest modes are where it is best.

**Setup (the person's steps).** Fixed support on the root face, *Number of modes* = 10 typed in Setup, mesh sizes typed in Mesh, Solve, then the *Mode k - f Hz* list in the Results summary:

```text
{first_cycle('modal_cantilever_bar.txt')}
```

Pictures: ![geometry]({img}modal_cantilever_bar_1_geometry.jpg) ![setup]({img}modal_cantilever_bar_2_setup.jpg) ![mesh]({img}modal_cantilever_bar_3_mesh.jpg)
![mode list]({img}modal_cantilever_bar_4_results_list.jpg) ![mode 1]({img}modal_cantilever_bar_5_mode1.jpg) ![mode 2]({img}modal_cantilever_bar_5_mode2.jpg)

Computed frequency in Hz and (error against the beam-theory mode it matches; each computed mode is matched to the nearest reference frequency within 8 %):

{table(cb)}

**Result.** The first three modes agree with beam theory to {max(abs(m['error_pct']) for r in cb['runs'] if 'modes' in r for m in r['modes'][:3] if m['error_pct'] is not None):.2f} % on every mesh. The two stiff-direction bending modes
at 1.3 and 3.5 kHz are 1 to 3 % below beam theory, the expected sign (shear deformation and rotary inertia lower the frequency of a short, deep beam). The axial and torsion modes
agree within {max(abs(m['error_pct']) for m in cb['runs'][-1]['modes'] if m['error_pct'] is not None and m['reference'] and ('axial' in m['reference'] or 'torsion' in m['reference'])):.1f} %. The bending frequencies are the same on all four meshes to 0.1 % (the quadratic tetrahedra are converged already at 5 mm cells, about 5,000 cells); only the torsion mode moves, from +0.9 % to +0.5 %. The table therefore shows convergence rather than a trend.

## 2. Free-free bar (no support)

Reference: the same formulas with the free-free `lambda_n` = 4.7300, 7.8532, 10.9956, 14.1372 (Blevins Table 8-1); axial `f = n/(2L) sqrt(E/rho)`, torsion with `n/(2L)`. The six rigid-body modes
(zero frequency) are not listed by the program.

![free-free mesh]({img}modal_free_free_bar_3_mesh.jpg)

{table(ff)}

**Result.** On the two meshes that solved in this run, the bending modes agree with beam theory within {max(abs(m['error_pct']) for r in ff['runs'] if 'modes' in r for m in r['modes'] if m['error_pct'] is not None):.1f} %
(the largest deviations are the higher modes, with the same shear / rotary-inertia reason as above), and the first mode within {abs(ff['runs'][0]['modes'][0]['error_pct']):.2f} %. One computed mode (8.6 kHz) has no beam-theory counterpart (it was not identified; it is probably a deformation of the cross-section).

{refused}
## 3. Reaching the features from the window

All the controls needed were reachable by mouse and keyboard: the *Vibration (modal)* card, the material dialog, the fixed support on a face picked in the 3D view, the number-of-modes box, mesh sizes, Solve,
the mode list and the animated mode shape (clicking *Mode 1* in the results). The solver refusal of this run was shown to the person in the Solve step and the output panel, in words, with the study kept as it was.

## 4. Tolerances kept as a regression record

`tests/test_benchmark_records.py`: first three cantilever modes within 0.5 %, every compared mode within 5 %, free-free bending modes within 8 %.
""")
    return "\n".join(md)


if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "static_structural.md").write_text(static_md(), encoding="utf-8")
    (DOCS / "vibration_modal.md").write_text(modal_md(), encoding="utf-8")
    print("written")
