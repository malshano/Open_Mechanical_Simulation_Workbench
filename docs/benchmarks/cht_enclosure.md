# Literature benchmark: electronics cooling (conjugate heat transfer), the differentially heated square cavity

Run on version 0.4.0b5 (2026-11-29, code of `staging` plus the four fixes listed in section 5), **only through the window** (real mouse and keyboard events, `benchmarks/ui/driver.py`; no control-layer calls, no engine calls
to set a study up). Rerun one case: `python benchmarks/ui/run_cht_enclosure.py <Ra> <cell_mm>` with Ra `1e3 | 1e4 | 1e5` (needs a display with OpenGL and OpenFOAM: `SIMWB_OPENFOAM_DIR=C:/SimWB/openfoam`, `SIMWB_MPI_DIR=C:/SimWB/mpi`;
5 to 60 minutes a case). Numbers: `benchmarks/results/cht_cavity_Ra*_*mm.json` (one file per run) and the summary `benchmarks/results/cht_enclosure.json` (`benchmarks/ui/summarise_cht.py`); the numbered actions of every run:
`docs/benchmarks/transcripts/cht_cavity_*.txt`; pictures: `docs/benchmarks/img/cht_cavity_*`. The STEP models are written by `benchmarks/ui/cad_make.py` (`cavity_L17.step`, `cavity_L36.step`, `cavity_L78.step`).

Solver: OpenFOAM `chtMultiRegionSimpleFoam` (steady, laminar, air as a perfect gas with buoyancy, no radiation), as the Electronics cooling study writes it.

## Reference

G. de Vahl Davis, "Natural convection of air in a square cavity: a bench mark numerical solution", *Int. J. Numer. Methods Fluids* 3 (1983) 249-264. Square cavity, left wall hot, right wall cold, top and bottom adiabatic, Pr = 0.71, two
dimensional, Boussinesq fluid. Values used (the benchmark table; velocities as `u L / alpha`, the largest horizontal speed on the vertical mid plane and the largest vertical speed on the horizontal mid plane):

| Ra | average Nusselt number | largest vertical speed (x/L of the maximum) | largest horizontal speed (y/L) |
|---|---|---|---|
| 1e3 | 1.118 | 3.697 (0.178) | 3.649 (0.813) |
| 1e4 | 2.243 | 19.617 (0.119) | 16.178 (0.823) |
| 1e5 | 4.519 | 68.59 (0.066) | 34.73 (0.855) |

`Ra = g beta dT L^3 / (nu alpha)`; `Nu = Q L / (k A dT)` with Q the heat through a wall of area A. I could not check the table against the paper itself in this environment; the values are the ones quoted by later benchmark papers and codes, which I recalled.

## How the cavity is made in the window

The Electronics cooling study needs a solid next to the air, so the cavity is **the air between two copper plates** (3 mm thick) in one STEP file: three touching boxes, the air L x depth x L (L = 17, 36, 78 mm for Ra about 1e3, 1e4, 1e5 with a temperature difference
of about 2 K; the depth is L/4, small because the flow is made two dimensional with slip walls front and back). The temperature of the plates' outer faces is the wall temperature (the plate drop is below 1e-4 K).

The person's steps (`transcripts/cht_cavity_Ra1e4_1.5mm.txt`):

1. **New study** on the **Electronics cooling** card, import the STEP.
2. Geometry step, **Air volume**: choose **A body in the STEP is the air**, then the body **Body 2 (11.664 cm3)**, the big one (the file's air layer; see section 5, fix 1).
3. Setup: **Copper** for the two plates; **Air flow = natural**, **Room temperature** 20, **Flow model = laminar**, **Initial temperature** 20, **Max iterations** 8000 (the run stops by itself when the results settle; the default 2000 is too few for the fine meshes).
4. Click the outer face of one plate (view buttons **X**), **Add boundary condition > Wall at fixed temperature**, type T_mean + dT/2; the same on the other plate with T_mean - dT/2. dT is typed with four digits so that the Rayleigh number is the target value (`run_cht_enclosure.delta_T_for`: Ra = g beta dT L^3 / (nu alpha) with the solver's own air: perfect gas at 1e5 Pa and 20 C, mu = 1.825e-5, Pr = 0.713, beta = 1/T).
5. Click the air's front face, Ctrl-click the back face (view buttons **Y**), **Open side / symmetry (slip, adiabatic)**: the flow is two dimensional (the top and bottom are the default adiabatic wall).
6. Mesh: **Advanced sizes**, type the largest cell; **Generate mesh**. Solve: **Run the simulation**. Results.
7. Read: the **Summary** now lists under **Parts** the heat each plate gives to the air ("Body 1: 0.001103 W into the air") and the **Max air speed** tile. Nu = Q / (k dT depth), k = 0.02575 W/(m K) (the solver's air); velocities `u L / alpha` with alpha = 2.154e-5 m2/s.

![geometry](img/cht_cavity_Ra1e4_1.5mm_1_geometry.jpg) ![setup](img/cht_cavity_Ra1e4_1.5mm_2_setup.jpg) ![mesh](img/cht_cavity_Ra1e4_1.5mm_3_mesh.jpg)

## Results

| Ra | cell (mm) | cells | Nu hot plate | Nu cold plate | reference | error | max speed u L/alpha | reference Vmax | error |
|---|---|---|---|---|---|---|---|---|---|
| 1e3 | 1.7 | 9,468 | 1.134 | 1.133 | 1.118 | +1.4 % | 3.4 (0.0043 m/s) | 3.697 | -8.2 % |
| 1e3 | 1.2 | 22,013 | 1.129 | 1.129 | 1.118 | +1.0 % | 3.3 (0.0042 m/s) | 3.697 | -10.4 % |
| 1e4 | 1.5 | 67,384 | 2.246 | 2.234 | 2.243 | +0.1 % | 18.4 (0.011 m/s) | 19.617 | -6.3 % |
| 1e4 | 1 | 193,792 | 2.172 | 2.152 | 2.243 | -3.1 % | 18.4 (0.011 m/s) | 19.617 | -6.3 % |
| 1e5 | 3 | 72,699 | 4.876 | 4.888 | 4.519 | +7.9 % | 72.4 (0.02 m/s) | 68.59 | +5.6 % |
| 1e5 | 2 | 214,077 | 4.894 | 4.895 | 4.519 | +8.3 % | 72.4 (0.02 m/s) | 68.59 | +5.6 % |

Nu hot and cold plate are the heat into the air from the hot plate and out of the air into the cold plate: they agree to 0.0 to 1 %, which is a check of the energy balance. "Max speed" is the Summary tile "Max air speed" (the 99.9th percentile of the speed over all cells,
printed with two significant digits) made dimensionless; it is compared with the largest vertical speed on the horizontal mid plane (the overall maximum is on that plane to within a few per cent at these Ra, and the paper's value is a maximum, so the comparison is made like for like only roughly).

![Ra 1e4 results](img/cht_cavity_Ra1e4_1.5mm_5_results.jpg) ![Ra 1e5 results](img/cht_cavity_Ra1e5_2.0mm_5_results.jpg) ![Ra 1e5 mesh](img/cht_cavity_Ra1e5_2.0mm_3_mesh.jpg)

## What agrees and what does not

* **Ra = 1e3 and 1e4**: the Nusselt number is within about 1 % (1e3) and between +0.1 % and -3 % (1e4) of the benchmark. The 1e4 pair is not monotone: the coarse mesh (67,000 cells) is closer (+0.1 %) than the fine one (194,000 cells, -3.1 %). The runs are converged by the window's own test, but
  the fine-mesh heat flows of the two plates differ by 1 %, so about 1 % of the difference is settling that the test does not see; the spread of 3 % is the honest uncertainty of the 1e4 figure.
* **Ra = 1e5**: the Nusselt number is **8 % above** the benchmark on both meshes (72,000 and 214,000 cells), i.e. not a mesh effect. I did not find the cause. Candidates that were not tested: the ideal-gas (non-Boussinesq) buoyancy (the density varies by 0.7 % over the cavity, which should
  matter at the per cent level), the thermal boundary layer of the tetrahedral mesh, the three dimensional model with slip walls instead of a two dimensional one, and the reading of Ra (effective beta, air properties at 1e5 Pa instead of 1.013e5 Pa).
* **Speeds** are 6 to 10 % under (Ra 1e3, 1e4) and 6 % over (1e5) the largest speed of the paper, and are limited by the two-digit display of the tile: a reading of 0.011 m/s is 0.0105 to 0.0115 m/s, +-5 %. They are indications, not tests to better than that.
* **The probe check failed.** The plan was to read the speed with the Probe at the places where the paper has its maxima (the mid planes). The clicks on the result found no surface to probe in the Results of this study (the probe list stayed empty; `probe_error` in each json), so the velocity
  profile and the velocity at the paper's maxima are **not** compared. This is a limit of the window or of the driver that I did not resolve.
* **Run time.** A finer mesh at Ra 1e3 (0.9 mm and 0.8 mm) was started twice and stopped after 15 minutes each (about 2 to 3 iterations a second, the weak flow settles slowly); neither is in the results, the two meshes of Ra 1e3 are 1.7 and 1.2 mm.

## Limits

2D reference against a 3D model with slip walls; perfect gas against Boussinesq; steady laminar solver; no radiation (the window warns "No fan and no radiation"); one geometry per Ra and two meshes; the Rayleigh number is computed by me from the solver's air properties (the
window does not report one for a closed cavity: its note "Rayleigh number ~1.4e+05" assumes a 30 K rise). The first mesh at 1e4 (1.5 mm) was run with the default 2000 iterations (it converged at 1,708); all others with 8000.

## 5. Defects of the product found by the benchmark (fixed, each with a test in `tests/test_cht_air_body.py`)

1. **"A body in the STEP is the air" went back to the air box by itself** when no body encloses the others (an air layer between two plates): the builder fell back, and the box that names the body never appeared. `Project.set_domain` now names the largest body.
2. **A study with no part generating heat was refused** twice (the Setup check, and `write_cht`: "No solid generates heat"), even with two walls held at different temperatures. Walls at different temperatures (or one differing from the room's) now count as the heat source.
3. **Every cooling case with two or more walls at a temperature or losing heat was refused before the run**: the generated `wallHeatFlux` entry read `("air_to_.*" wallA wallB)` and the case-file check allows one plain word after a quoted pattern at most. The quoted pattern now comes last.
4. **The steady run stopped at iteration 600 with the flow still developing** (Nusselt number 36 % low, speed 45 % low) because its only stop test was the hottest part's temperature, which never changes when walls are held at a temperature. The largest air speed has to settle too (a new `fieldMinMax` record).

Also added (not a defect fix): the Results summary lists the heat each part gives to the air or takes from it; without it the cavity's only heat flow could not be read in the window.
Not changed, noted: the convergence line of the Summary still says "hottest part changed by 0.000 K" for a run held at fixed wall temperatures (the speed test is in the stop rule, not in the text); the monitor reads the whole solver log again at every check, which may slow long runs (not measured).
