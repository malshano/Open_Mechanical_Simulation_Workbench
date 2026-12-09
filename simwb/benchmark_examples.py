"""The literature benchmarks as bundled examples: each one loads the model of a benchmark (docs/benchmarks/*.md) with the setup the benchmark used, so that the user
presses Generate mesh and Run the simulation, and then compares the result with the published value (``compare`` below, shown next to the literature value).

The data is read by ``examplesetup`` (see its docstring for the keys). The numbers of "measured" and "accuracy" are what the benchmark documents recorded
(``benchmarks/results/*.json``, ``docs/benchmarks/*.md``), written in plain words. Every example's STEP file is in ``examples/bench_*.step``
(the sources are in ``benchmarks/ui/cad/``).
"""
from __future__ import annotations

import math

import numpy as np

from .examplesetup import PRESETS

NEXT = "Press Generate mesh on the Mesh step, then Run the simulation on the Solve step."

# ------------------------------------------------------------------------------------------------------------------ the sources (full citations: docs/benchmarks/REFERENCES.md)
TIMOSHENKO = ("S. P. Timoshenko, Strength of Materials, Part I (Van Nostrand): deflection of a cantilever with the shear correction; "
              "W. C. Young and R. G. Budynas, Roark's Formulas for Stress and Strain, 7th ed. (McGraw-Hill, 2002), Table 8.1 case 1a.")
PETERSON = "W. D. Pilkey and D. F. Pilkey, Peterson's Stress Concentration Factors, 3rd ed. (Wiley, 2008), chart 4.1 (plate with a central hole in tension)."
BLEVINS = ("R. D. Blevins, Formulas for Natural Frequency and Mode Shape (Van Nostrand Reinhold, 1979), Table 8-1 (beams); "
           "S. S. Rao, Mechanical Vibrations (axial modes); Roark Table 10.7 (torsion constant).")
INCROPERA = "F. P. Incropera, D. P. DeWitt, T. L. Bergman and A. S. Lavine, Fundamentals of Heat and Mass Transfer, 7th ed. (Wiley, 2011)"
ANDREASSEN = ("E. Andreassen, A. Clausen, M. Schevenels, B. S. Lazarov and O. Sigmund, 'Efficient topology optimization in MATLAB using 88 lines of code', "
              "Structural and Multidisciplinary Optimization 43 (2011) 1-16, doi 10.1007/s00158-010-0594-7.")
VAHLDAVIS = ("G. de Vahl Davis, 'Natural convection of air in a square cavity: a bench mark numerical solution', International Journal for Numerical Methods "
             "in Fluids 3 (1983) 249-264, doi 10.1002/fld.1650030305.")
BLASIUS = ("H. Blasius, 'Grenzschichten in Fluessigkeiten mit kleiner Reibung', Zeitschrift fuer Mathematik und Physik 56 (1908) 1-37; "
           "H. Schlichting and K. Gersten, Boundary-Layer Theory, 9th ed. (Springer, 2017).")
DENNIS = ("S. C. R. Dennis and G.-Z. Chang, 'Numerical solutions for steady flow past a circular cylinder at Reynolds numbers up to 100', "
          "Journal of Fluid Mechanics 42 (1970) 471-489, doi 10.1017/S0022112070001428 (these two values were not confirmed against the paper). "
          "More accurate for unbounded flow: B. Fornberg, 'A numerical study of steady viscous flow past a circular cylinder', Journal of Fluid Mechanics 98 (1980) 819-855, "
          "doi 10.1017/S0022112080000419: Cd 2.0001 at Re 20 and 1.4980 at Re 40. Wind-tunnel drag: D. J. Tritton, Journal of Fluid Mechanics 6 (1959) 547-567.")

# ------------------------------------------------------------------------------------------------------------------ face rules shared by the presets
ROOT_X = {"type": "Plane", "normal": "-x", "at": {"x": "min"}}
TIP_X = {"type": "Plane", "normal": "+x", "at": {"x": "max"}}


def _bench(problem, reference, expected, accuracy, doc, compare, steps=NEXT, notes=None):
    return {"problem": problem, "reference": reference, "expected": expected, "accuracy": accuracy, "doc": f"docs/benchmarks/{doc}.md",
            "compare": compare, "steps": steps, **({"notes": notes} if notes else {})}


def _add(name, study, title, **kw):
    PRESETS[f"{name}.step"] = {"study": study, "title": title, **kw}


# ================================================================================================================ static structural
def _beam(name, title, L, P, mesh_mm, tip_ref, accuracy):
    _add(name, "static_structural", title,
         bodies=[{"material": "steel_textbook_210"}],
         bcs=[{"name": "Root (fixed)", "type": "fixed_support", "faces": ROOT_X},
              {"name": "Tip load", "type": "force", "faces": TIP_X, "params": {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -P}}],
         mesh={"preset": "medium", "size_max_mm": mesh_mm},
         benchmark=_bench(
             f"Steel cantilever beam {L:g} x 10 x 10 mm, clamped at one end, a {P:g} N end load on the tip face. Tip deflection and bending stress.",
             TIMOSHENKO, [{"label": "Tip deflection (Euler-Bernoulli beam plus the Timoshenko shear term)", "value": tip_ref, "unit": "mm"},
                          {"label": "Bending stress 6 P (L - x) / (b h^2) away from the clamp", "value": None, "unit": "MPa",
                           "text": "read with the Probe on the top face (the peak at the clamped root is a singularity of the 3D model, not the beam value)"}],
             accuracy, "static_structural", "static_beam", notes={"L_mm": L, "P_N": P, "E_GPa": 210.0, "nu": 0.3, "b_mm": 10.0, "h_mm": 10.0}))


_beam("bench_cantilever_slender", "Benchmark: slender cantilever beam (L/h = 20)", 200.0, 100.0, 3.5, 1.5268,
      "The benchmark measured the tip deflection within 0.3 % of the beam value on four meshes (finest 0.27 %) and the bending stress away from the clamp within 1.1 %.")
_beam("bench_cantilever_stocky", "Benchmark: stocky cantilever beam (L/h = 6)", 60.0, 300.0, 2.5, 0.12610,
      "The benchmark measured the tip deflection within 0.5 % of the Timoshenko value (Euler-Bernoulli alone is 1.8 % too stiff for this short beam); "
      "the stress next to the clamp and the load is 3 to 5 % off the beam value, the middle within 1.5 %.")

_add("bench_plate_with_hole", "static_structural", "Benchmark: plate with a hole in tension (Kt)",
     bodies=[{"material": "steel_textbook_210"}],
     bcs=[{"name": "Symmetry x = 0", "type": "frictionless_support", "faces": {"type": "Plane", "normal": "-x", "at": {"x": "min"}}},
          {"name": "Symmetry y = 0", "type": "frictionless_support", "faces": {"type": "Plane", "normal": "-y", "at": {"y": "min"}}},
          {"name": "Symmetry z = 0 (mid-plane)", "type": "frictionless_support", "faces": {"type": "Plane", "normal": "-z", "at": {"z": "min"}}},
          {"name": "Tension on the end face", "type": "force", "faces": TIP_X, "params": {"fx_N": 1000.0, "fy_N": 0.0, "fz_N": 0.0}}],
     part_sizing=[{"name": "Hole edge", "faces": {"type": "Cylinder"}, "size_mm": 0.6}],
     mesh={"preset": "medium", "size_max_mm": 3.0},
     benchmark=_bench(
         "A quarter of a steel plate 50 mm wide and 2 mm thick with a central 10 mm hole (d/w = 0.2), pulled so that the stress on the net section is 50 MPa. "
         "The three symmetry faces are frictionless supports. The peak stress at the hole divided by 50 MPa is the stress concentration factor Kt.",
         PETERSON, [{"label": "Stress concentration factor Kt (3.000 - 3.140 d/w + 3.667 (d/w)^2 - 1.527 (d/w)^3)", "value": 2.5065, "unit": ""},
                    {"label": "Peak stress at the hole edge", "value": 125.3, "unit": "MPa"}],
         "The benchmark measured Kt between +0.9 % and +2.0 % above the published value for hole cells from 0.6 to 0.15 mm (this example uses 0.6 mm, +0.9 %); "
         "a 3D plate of finite thickness is a little stiffer at the hole than the plane-stress chart.", "static_structural", "static_plate_hole",
         notes={"sigma_net_MPa": 50.0, "d_over_w": 0.2}))

# ================================================================================================================ vibration (modal)
for _name, _title, _free in (("bench_cantilever_bar", "Benchmark: cantilever bar frequencies", False),
                             ("bench_free_free_bar", "Benchmark: free-free bar frequencies", True)):
    _add(_name, "vibration_modal", _title,
         bodies=[{"material": "steel_textbook_210"}],
         bcs=[] if _free else [{"name": "Clamped end", "type": "fixed_support", "faces": ROOT_X}],
         settings={"n_modes": 14 if _free else 10},
         mesh={"preset": "medium", "size_max_mm": 5.0},
         benchmark=_bench(
             ("A steel bar 200 x 10 x 5 mm with no supports (free in space): its bending, torsion and axial frequencies. The six rigid-body motions "
              "(zero frequency) are not listed." if _free else
              "A steel bar 200 x 10 x 5 mm clamped at one end: its bending, torsion and axial frequencies."),
             BLEVINS, [{"label": "First bending frequency (in the thin direction)", "value": 664.58 if _free else 104.44, "unit": "Hz"},
                       {"label": "Second mode (bending in the wide direction)", "value": 1329.2 if _free else 208.88, "unit": "Hz"}],
             ("The benchmark measured the first mode within 0.22 % and the other bending modes within 7 % (beam theory leaves out shear and rotary inertia, so "
              "it over-predicts the higher modes of a bar this slender). Finer meshes (to 43,000 cells) change no mode by more than 0.4 %."
              if _free else
              "The benchmark measured the first three bending modes within 0.15 %, the axial and torsion modes within 0.6 %, and the higher bending modes 1 to 3 % "
              "below beam theory (shear and rotary inertia, the expected sign)."),
             "vibration_modal", "modal_bar", notes={"free_free": _free, "L_mm": 200.0, "b_mm": 10.0, "h_mm": 5.0, "E_GPa": 210.0, "nu": 0.3, "rho": 7850.0}))

# ================================================================================================================ heat conduction
_SLAB_FIXED = [{"name": "Hot end (100 C)", "type": "fixed_temperature", "faces": {"type": "Plane", "normal": "-x", "at": {"x": "min"}}, "params": {"T": 100.0}}]
_add("bench_wall_fixed_temperatures", "heat_conduction", "Benchmark: wall between two temperatures",
     bodies=[{"material": "aluminium_6061"}],
     bcs=_SLAB_FIXED + [{"name": "Cold end (20 C)", "type": "fixed_temperature", "faces": {"type": "Plane", "normal": "+x", "at": {"x": "max"}}, "params": {"T": 20.0}}],
     mesh={"preset": "medium"},
     benchmark=_bench("An aluminium wall 100 mm long with a 20 x 20 mm section, one end held at 100 C and the other at 20 C, the sides insulated: a straight "
                      "temperature profile and the heat flow q = k A (T1 - T2) / L.",
                      INCROPERA + ", section 3.1 (eq. 3.2).",
                      [{"label": "Heat flow through the wall", "value": 53.44, "unit": "W"}],
                      "The benchmark's heat flow and temperatures agree with the closed form to the digits shown (0.0 %).", "heat_conduction", "heat_slab_fixed"))
_add("bench_wall_convection", "heat_conduction", "Benchmark: wall with convection on one end",
     bodies=[{"material": "steel"}],
     bcs=_SLAB_FIXED + [{"name": "Cooled end (convection)", "type": "convection", "faces": {"type": "Plane", "normal": "+x", "at": {"x": "max"}},
                         "params": {"h": 450.0, "T_inf": 20.0}}],
     mesh={"preset": "medium"},
     benchmark=_bench("A steel wall 100 mm long, 20 x 20 mm section, one end at 100 C, the other cooled by air at 20 C with h = 450 W/m2K, the sides insulated "
                      "(thermal resistances in series).", INCROPERA + ", section 3.1 (thermal circuit, eq. 3.12 to 3.16).",
                      [{"label": "Heat flow", "value": 7.2, "unit": "W"}, {"label": "Temperature of the cooled end", "value": 60.0, "unit": "C"}],
                      "The benchmark's heat flow and surface temperature agree with the closed form to the digits shown (0.0 %).", "heat_conduction", "heat_slab_conv"))


def _fin(tip):
    sides = [{"type": "Plane", "normal": n} for n in ("+y", "-y", "+z", "-z")]
    faces = sides + ([TIP_X] if tip == "convective" else [])
    _add(f"bench_fin_{tip}_tip", "heat_conduction", f"Benchmark: straight fin, {'convective' if tip == 'convective' else 'insulated'} tip",
         bodies=[{"material": "aluminium_2024_t6"}],
         bcs=[{"name": "Fin base (100 C)", "type": "fixed_temperature", "faces": ROOT_X, "params": {"T": 100.0}},
              {"name": "Fin surface (convection)", "type": "convection", "faces": faces, "params": {"h": 100.0, "T_inf": 25.0}}],
         mesh={"preset": "medium"},
         benchmark=_bench(f"A straight aluminium fin 50 mm long with a 5 x 5 mm section, base at 100 C, cooled by air at 25 C with h = 100 W/m2K, "
                          f"{'tip convecting like the sides' if tip == 'convective' else 'tip insulated'}: heat flow from the base and tip temperature.",
                          INCROPERA + ", table 3.4 (case A, convective tip; case B, adiabatic tip).",
                          [{"label": "Heat flow from the base", "value": 5.6213 if tip == "convective" else 5.5514, "unit": "W"},
                           {"label": "Temperature at the tip", "value": 70.342 if tip == "convective" else 71.290, "unit": "C"}],
                          "The benchmark's heat flow agrees within 0.03 % and the tip temperature within 0.03 K, on three meshes.", "heat_conduction", f"heat_fin_{tip}",
                          notes={"tip": tip}))


_fin("adiabatic")
_fin("convective")
_add("bench_plate_cooling", "heat_conduction", "Benchmark: plate cooling over time",
     bodies=[{"material": "stainless_304"}],
     bcs=[{"name": "Cooled face (convection)", "type": "convection", "faces": TIP_X, "params": {"h": 1620.0, "T_inf": 20.0}}],
     settings={"analysis": "transient", "end_time": 25.0, "T_initial": 200.0, "n_frames": 21},
     mesh={"preset": "coarse"},
     benchmark=_bench("A stainless steel plate 20 mm thick (half of it is modelled: its mid-plane x = 0 is insulated by symmetry) at 200 C is cooled on its "
                      "face by air at 20 C with h = 1620 W/m2K (Biot number 1.0). Temperature of the middle and of the cooled face against time.",
                      INCROPERA + ", section 5.5 (one-term and series solution of the plane wall, the Heisler charts), eq. 5.42 to 5.44.",
                      [{"label": "Temperature of the middle after 25 s", "value": 115.21, "unit": "C"},
                       {"label": "Temperature of the cooled face after 25 s", "value": 82.09, "unit": "C"}],
                      "The benchmark's temperatures agree within 0.06 K at 5, 12.5 and 25 s on two meshes.", "heat_conduction", "heat_plate_cooling"))

# ================================================================================================================ topology optimisation
def _mbb(nx, nz, member, cell, title, expected, accuracy, steps=NEXT):
    _add(f"bench_mbb_beam_{nx}x{nz}", "topology_optimization", title,
         symmetry=[{"axis": "x", "pos_mm": float(nx), "keep": "+", "name": "Symmetry plane: middle of the beam"},
                   {"axis": "y", "pos_mm": 1.0, "keep": "+", "name": "Symmetry plane: middle of the thickness"}],
         bodies=[{"material": "unit_stiffness"}],
         bcs=[{"name": "Load at the middle", "type": "force", "faces": {"type": "Plane", "normal": "+z", "at": {"z": "max"}, "area_mm2": [0.0, 5.0]},
               "params": {"fx_N": 0.0, "fy_N": 0.0, "fz_N": -1000.0}},
              {"name": "Roller under the end", "type": "frictionless_support", "faces": {"type": "Plane", "normal": "-z", "at": {"z": "min"}, "area_mm2": [0.0, 5.0]}}],
         settings={"mass_percent": 50.0, "member_mm": member},
         mesh={"preset": "medium", "size_max_mm": cell, "size_min_mm": cell},
         benchmark=_bench(f"The half MBB beam of the topology optimisation literature, {nx} x {nz} cells of 1 mm, a load at the middle of the top and a roller under "
                          "the far end, 50 % of the material kept. The model is the whole beam cut by two symmetry planes; the compliance of the window times two is the "
                          "paper's dimensionless compliance.", ANDREASSEN, expected, accuracy, "topology_optimization", "topopt_mbb", steps=steps,
                          notes={"nx": nx, "nz": nz, "cell_mm": cell, "member_mm": member}))


_mbb(150, 50, 4.5, 1.0, "Benchmark: half MBB beam 150 x 50 (Andreassen 2011)",
     [{"label": "Compliance with the Heaviside filter (radius 4.5 cells), printed in the paper", "value": 191.49, "unit": "(dimensionless)"}],
     "The benchmark measured 191.25 against the printed 191.49 (-0.13 %), but that is two effects of about 5 % cancelling: loaded like the paper's code "
     "(the load acts on a 1 mm patch here, on one node there) the window is +4.6 % off. Expect the answer within about 5 % of the printed value, not better. "
     "Takes about 25 minutes and 56,000 elements.", steps=NEXT + " About 25 minutes.")
_mbb(60, 20, 3.2, 1.0, "Benchmark: half MBB beam 60 x 20, quick (Andreassen 2011)",
     [{"label": "Compliance with the Heaviside filter, printed in the paper for radius 1.8 cells", "value": 189.14, "unit": "(dimensionless)"}],
     "The paper's radius of 1.8 cells needs finer cells than this quick example has, so the filter radius here is 3.2 cells and the paper's number is only a rough "
     "guide: the benchmark measured 184.76 (-2.3 % from 189.14; -5.1 % from the paper's code loaded the same way). About 3 minutes and 10,000 elements.",
     steps=NEXT + " About 3 minutes.")

# ================================================================================================================ electronics cooling (conjugate heat transfer): de Vahl Davis cavity
def _cavity(ra_tag, ra, L, depth, dT, cell, acc, ref_nu, ref_v):
    hot, cold = 20.0 + dT / 2, 20.0 - dT / 2
    _add(f"bench_cavity_ra{ra_tag}", "cht_enclosure", f"Benchmark: heated cavity, Ra {ra:.0e}".replace("e+0", "e"),
         domain={"enclosure_mode": "body", "enclosure_body": 1},
         bodies=[{"material": "copper", "match": ["Body 1", "Body 3"]}],
         bcs=[{"name": "Hot wall", "type": "wall_fixed_temperature", "faces": {"kind": "solid_outer", "normal": "-x", "at": {"x": "min"}}, "params": {"T": hot}},
              {"name": "Cold wall", "type": "wall_fixed_temperature", "faces": {"kind": "solid_outer", "normal": "+x", "at": {"x": "max"}}, "params": {"T": cold}},
              {"name": "Front and back (2D flow)", "type": "slip_wall", "faces": {"kind": "enclosure", "normal": ["-y", "+y"]}}],
         settings={"air_flow": "natural", "T_room": 20.0, "turbulence": "laminar", "T_initial": 20.0, "iterations": 8000},
         mesh={"preset": "quick", "size_max_mm": cell},
         benchmark=_bench(f"The differentially heated square cavity of de Vahl Davis: air between a hot and a cold wall, the other walls insulated, Rayleigh number "
                          f"{ra:.0e} (air between two copper plates, {L} mm high, {depth} mm deep with slip walls front and back to make the flow two-dimensional, "
                          f"wall temperatures {hot:.4f} and {cold:.4f} C).", VAHLDAVIS,
                          [{"label": "Average Nusselt number (heat through the wall, relative to conduction alone)", "value": ref_nu, "unit": ""},
                           {"label": "Largest vertical speed on the horizontal middle line, u L / alpha", "value": ref_v, "unit": ""}],
                          acc, "cht_enclosure", "cavity", steps=NEXT + " Needs OpenFOAM; allow several minutes.",
                          notes={"Ra": ra, "L_mm": L, "depth_mm": depth, "dT_K": dT, "k_air": 0.02575}))


_cavity("1e4", 1e4, 36, 9, 2.1193, 1.5,
        "The benchmark measured Nu within 0.1 % on a 67,000-cell mesh (but -4.3 % on a finer 195,000-cell mesh whose plates differ by 1.2 % in heat, so take 4 % as the "
        "uncertainty); the largest speed is about 5 % low. Takes about 10 minutes.", 2.243, 19.617)
_cavity("1e3", 1e3, 17, 4, 2.0126, 1.2,
        "The benchmark measured Nu within 0.4 to 1.4 % on three meshes (this example: 0.9 % on 22,000 cells); the largest speed stays 10 to 13 % below the paper "
        "on every mesh and the cause is not explained.", 1.118, 3.697)
_cavity("1e5", 1e5, 78, 20, 2.0836, 3.0,
        "The benchmark measured Nu 8 % above the paper at Ra 1e5 on every mesh (+8.6 % on this 73,000-cell mesh, +8.0 % on a finer one) and the cause was not found: "
        "treat this example as showing the limit of the Electronics cooling solver, not as a pass.", 4.519, 68.59)

# ================================================================================================================ external aerodynamics
_add("bench_flat_plate", "external_aero", "Benchmark: flat plate, laminar skin friction (Blasius)",
     settings={"turbulence": "laminar", "speed": 3.0, "iterations": 1500},
     mesh={"preset": "coarse", "smart": False, "layers": {"n": 12, "growth": 1.2}, "edge_refinement": 6, "budget": 6000},
     benchmark=_bench("A flat plate 1 m long and 0.5 m wide (4 mm thick with 50 mm wedges at both ends) in air at 3 m/s: laminar flow, Reynolds number 2.0e5 on the "
                      "length. The friction force on the two faces gives the mean skin-friction coefficient.", BLASIUS,
                      [{"label": "Mean skin-friction coefficient Cf = 1.328 / sqrt(Re_L)", "value": 0.0029853, "unit": ""},
                       {"label": "Friction force on both faces", "value": 0.016174, "unit": "N"}],
                      "The benchmark measured the friction force -1.9 % (coarse mesh, this example) and +3.1 % (medium mesh) from the Blasius value: the sign changes "
                      "between the meshes and rebuilding the same mesh scatters by about 1.5 points, so read it as within 3 %. The drag card (friction plus the pressure of "
                      "the wedge ends) is +2.5 % and +7 %. About 100,000 cells and 90 s.", "external_aero", "flat_plate", steps=NEXT + " Needs OpenFOAM.",
                      notes={"L_m": 1.0, "B_m": 0.5, "U_ms": 3.0, "rho": 1.204, "nu": 1.516e-5}))


def _cylinder(re_, u, cd_ref, acc):
    _add(f"bench_cylinder_re{re_}", "external_aero", f"Benchmark: circular cylinder, Re {re_}",
         domain={"size": {"min": [-0.2, -0.0525, -0.2], "max": [0.4, 0.0525, 0.2]}},
         bcs=[{"name": "Slip side walls of the air box", "type": "slip_wall", "faces": {"kind": "farfield", "normal": ["-y", "+y"]}},
              {"name": "Slip ends of the cylinder", "type": "slip_wall", "faces": {"kind": "body", "type": "Plane", "normal": ["-y", "+y"]}}],
         settings={"turbulence": "laminar", "speed": u, "iterations": 1500, "turbulence_intensity": 0.1},
         mesh={"preset": "quick", "smart": True, "budget": 5000},
         benchmark=_bench(f"A circular cylinder of 10 mm diameter in steady laminar flow at Reynolds number {re_} (air at {u} m/s), as a 100 mm slice of an endless "
                          "cylinder: the side walls of the air box and the two ends of the cylinder are slip walls. The drag force gives the drag coefficient.",
                          DENNIS, [{"label": f"Drag coefficient Cd at Re = {re_}", "value": cd_ref, "unit": ""}], acc, "external_aero", "cylinder",
                          steps=NEXT + " Needs OpenFOAM; about 600,000 cells, several minutes.", notes={"D_m": 0.010, "span_m": 0.100, "U_ms": u, "rho": 1.204}))


_cylinder(40, 0.06064, 1.522,
          "Measured with this version, one headless run of this example (587,500 cells): Cd 1.610, 5.8 % above the published value, and 7.5 % above the more "
          "accurate value of Fornberg (1.4980). An earlier version, with another wake box and stop rule, read 7.6 % on this mesh size and 6.5 % on a mesh twice "
          "as fine. The mesh is rebuilt slightly differently each time. The cause of the excess is not explained: it is an error bar of this setup, not a pass.")
_cylinder(20, 0.03032, 2.045,
          "Measured with this version, one headless run of this example (586,200 cells): Cd 2.166, 5.9 % above the published value, and 8.3 % above the more "
          "accurate value of Fornberg (2.0001). An earlier version, with another wake box and stop rule, read 7.0 %. "
          "The cause of the excess is not explained: it is an error bar of this setup, not a pass.")


# ================================================================================================================ after the solve: the result next to the literature value
def _row(label, measured, literature, unit, note="", digits=4):
    err = None if measured is None or not literature else 100.0 * (measured - literature) / abs(literature)
    return {"label": label, "measured": None if measured is None else float(measured), "literature": float(literature) if literature is not None else None,
            "unit": unit, "error_pct": err, "digits": digits, "note": note}


def _summary(pr) -> dict:
    s = (pr.data.get("solve") or {})
    if s.get("status") != "done" or not s.get("summary"):
        raise ValueError("The study has no finished result to compare yet: run the simulation first.")
    return s["summary"]


def _nearest(rs, field, point_m, frame=None):
    """The value of a node field at the node nearest to a point (m), and where that node is."""
    f = rs.fields[field]
    i = int(np.argmin(np.linalg.norm(rs.nodes - np.asarray(point_m, float), axis=1)))
    return float(np.asarray(f[1])[i]), rs.nodes[i]


def _cmp_static_beam(pr, b):
    s, n = _summary(pr), b["notes"]
    L, P, bb, h = n["L_mm"] * 1e-3, n["P_N"], n["b_mm"] * 1e-3, n["h_mm"] * 1e-3
    E = n["E_GPa"] * 1e9
    G = E / (2 * (1 + n["nu"]))
    eb = P * L ** 3 / (3 * E * bb * h ** 3 / 12)
    tip = (eb + P * L / ((5 / 6) * G * bb * h)) * 1e3
    rows = [_row("Tip deflection", s["max_displacement_mm"], tip, "mm", "Euler-Bernoulli plus the Timoshenko shear term", 5)]
    rs = pr.results()
    xs = 0.25 * L                                                     # (a station a quarter of the length from the clamp, on the surface fibre)
    sel = np.abs(rs.nodes[:, 0] - xs) < 0.6e-3
    if sel.any():
        vm = np.asarray(rs.fields["Von Mises stress"][1])
        i = int(np.flatnonzero(sel)[np.argmax(vm[sel])])
        x = float(rs.nodes[i][0])
        rows.append(_row(f"Bending stress at the surface, x = {x * 1e3:.1f} mm from the clamp", float(vm[i]), 6 * P * (L - x) / (bb * h ** 2) / 1e6, "MPa",
                         "von Mises = bending stress at the surface fibre away from the ends", 4))
    return rows


def _cmp_plate_hole(pr, b):
    s = _summary(pr)
    kt_ref = b["expected"][0]["value"]
    sig = b["notes"]["sigma_net_MPa"]
    return [_row("Stress concentration factor Kt", s["max_von_mises_MPa"] / sig, kt_ref, "", "peak von Mises stress at the hole / 50 MPa on the net section", 3),
            _row("Peak stress at the hole edge", s["max_von_mises_MPa"], kt_ref * sig, "MPa", "", 1)]


def _modal_refs(n):
    E, nu, rho = n["E_GPa"] * 1e9, n["nu"], n["rho"]
    L, bw, h = n["L_mm"] * 1e-3, n["b_mm"] * 1e-3, n["h_mm"] * 1e-3
    G = E / (2 * (1 + nu))
    A = bw * h
    lam = [4.73004074, 7.85320462, 10.99560783, 14.13716549] if n["free_free"] else [1.87510407, 4.69409113, 7.85475744, 10.99554073, 14.13716839]
    out = {}
    for tag, I in (("bending in the thin direction", bw * h ** 3 / 12), ("bending in the wide direction", h * bw ** 3 / 12)):
        for k, l in enumerate(lam, 1):
            out[f"{tag}, mode {k}"] = l ** 2 / (2 * math.pi * L ** 2) * math.sqrt(E * I / (rho * A))
    J = bw * h ** 3 * (1 / 3 - 0.21 * (h / bw) * (1 - h ** 4 / (12 * bw ** 4)))
    Ip = (bw * h ** 3 + h * bw ** 3) / 12
    f = (1 / (2 * L)) if n["free_free"] else (1 / (4 * L))
    out["axial, mode 1"] = f * math.sqrt(E / rho)
    out["torsion, mode 1"] = f * math.sqrt(G * J / (rho * Ip))
    return out


def _cmp_modal(pr, b):
    s = _summary(pr)
    refs = sorted(_modal_refs(b["notes"]).items(), key=lambda kv: kv[1])
    used, rows = set(), []
    for m in (m for m in s["modes"] if not m.get("rigid_body")):
        f = m["frequency_Hz"]
        best = min((i for i in range(len(refs)) if i not in used), key=lambda i: abs(math.log(f / refs[i][1])), default=None)
        if best is None or abs(100 * (f - refs[best][1]) / refs[best][1]) > 8.0:
            continue
        used.add(best)
        rows.append(_row(f"Mode {m['mode']}: {refs[best][0]}", f, refs[best][1], "Hz", "beam theory", 2))
        if len(rows) >= 6:
            break
    return rows


def _boundary(s, key):
    return (s.get("boundaries") or {}).get(key) or {}


def _cmp_slab_fixed(pr, b):
    s = _summary(pr)
    q = abs(_boundary(s, "Cold end (20 C)")["heat_out_W"])
    rs = pr.results()
    mid, node = _nearest(rs, "Temperature", (0.05, 0.01, 0.01))
    return [_row("Heat flow through the wall", q, 53.44, "W", "k A (T1 - T2) / L", 3),
            _row(f"Temperature at x = {node[0] * 1e3:.0f} mm", mid, 100.0 - 80.0 * node[0] / 0.1, "C", "straight profile", 2)]


def _cmp_slab_conv(pr, b):
    s = _summary(pr)
    c = _boundary(s, "Cooled end (convection)")
    return [_row("Heat flow", abs(c["heat_out_W"]), 7.2, "W", "thermal resistances in series", 3),
            _row("Temperature of the cooled end", c["T_mean"], 60.0, "C", "", 2)]


def _cmp_fin(pr, b):
    s = _summary(pr)
    q = abs(_boundary(s, "Fin base (100 C)")["heat_out_W"])
    rs = pr.results()
    tip, _ = _nearest(rs, "Temperature", (0.05, 0.0025, 0.0025))
    return [_row("Heat flow from the base", q, b["expected"][0]["value"], "W", "fin formula", 4),
            _row("Temperature at the tip", tip, b["expected"][1]["value"], "C", "", 2)]


def _cmp_plate_cooling(pr, b):
    _summary(pr)
    rs = pr.results()
    t_end = rs.times[-1] if rs.times else 25.0
    mid, _ = _nearest(rs, "Temperature", (0.0, 0.01, 0.01))
    face, _ = _nearest(rs, "Temperature", (0.01, 0.01, 0.01))
    return [_row(f"Temperature of the middle after {t_end:g} s", mid, b["expected"][0]["value"], "C", "series solution of the plane wall", 2),
            _row(f"Temperature of the cooled face after {t_end:g} s", face, b["expected"][1]["value"], "C", "", 2)]


def _cmp_topopt(pr, b):
    s = _summary(pr)["topopt"]
    if abs((s.get("mass_target") or 0.0) - 0.5) > 1e-6 or (s.get("stiffness_kept") or 0.0) < 0.01:     # (the published run kept 50 % of the mass: another target is another problem)
        raise ValueError("The setup is not the published one (50 % of the mass): the comparison does not apply.")
    return [_row("Compliance (dimensionless: two times the window's value, which models half the thickness)", 2.0 * s["compliance"], b["expected"][0]["value"], "", "", 2),
            {"label": "Stiffness kept with 50 % of the mass", "measured": s["stiffness_kept"] * 100.0, "literature": None, "unit": "%", "error_pct": None, "digits": 0,
             "note": "the benchmark's own checks gave 62 to 64 %"}]


def _cmp_cavity(pr, b):
    s, n = _summary(pr), b["notes"]
    parts = [x["heat_to_air_W"] for x in (s.get("solids") or {}).values() if x.get("heat_to_air_W") is not None]      # (W each plate gives to the air; negative: takes from it)
    if len(parts) < 2:
        raise ValueError("The summary has no heat of the two walls: run the simulation first.")
    q = float(np.mean([abs(p) for p in parts[:2]]))
    nu = q / (n["k_air"] * n["dT_K"] * n["depth_mm"] * 1e-3)          # Nu = Q L / (k A dT) with A = L x depth, so Nu = Q / (k dT depth)
    spread = abs(abs(parts[0]) - abs(parts[1])) / q * 100.0
    return [_row("Average Nusselt number (mean of the two walls)", nu, b["expected"][0]["value"], "", f"the two walls agree within {spread:.2f} % in heat", 4)]


def _cmp_flat_plate(pr, b):
    s, n = _summary(pr), b["notes"]
    q = 0.5 * n["rho"] * n["U_ms"] ** 2
    wet = 2 * n["L_m"] * n["B_m"]
    f = abs(s["viscous_force_N"][0])
    return [_row("Friction force on both faces", f, b["expected"][1]["value"], "N", "the viscous force of the Results summary", 5),
            _row("Mean skin-friction coefficient Cf", f / (q * wet), b["expected"][0]["value"], "", "friction force / (dynamic pressure x wetted area)", 5)]


def _cmp_cylinder(pr, b):
    s, n = _summary(pr), b["notes"]
    q = 0.5 * n["rho"] * n["U_ms"] ** 2
    cd = s["drag_N"] / (q * n["D_m"] * n["span_m"])
    return [_row("Drag coefficient Cd", cd, b["expected"][0]["value"], "", "total drag force / (dynamic pressure x diameter x length)", 4)]


COMPARE = {"static_beam": _cmp_static_beam, "static_plate_hole": _cmp_plate_hole, "modal_bar": _cmp_modal, "heat_slab_fixed": _cmp_slab_fixed,
           "heat_slab_conv": _cmp_slab_conv, "heat_fin_adiabatic": _cmp_fin, "heat_fin_convective": _cmp_fin, "heat_plate_cooling": _cmp_plate_cooling,
           "topopt_mbb": _cmp_topopt, "cavity": _cmp_cavity, "flat_plate": _cmp_flat_plate, "cylinder": _cmp_cylinder}


def compare(pr) -> dict | None:
    """The finished result of a benchmark example next to the literature value: {"title", "reference", "rows": [{label, measured, literature, unit, error_pct}]},
    or None for a study that is not a benchmark example. Raises ValueError when there is no finished result."""
    b = pr.data.get("benchmark")
    if not b or b.get("compare") not in COMPARE:
        return None
    rows = COMPARE[b["compare"]](pr, b)
    return {"title": b.get("title"), "reference": b["reference"], "accuracy": b["accuracy"], "rows": rows}
