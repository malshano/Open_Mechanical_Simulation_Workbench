# Literature benchmark: electronics cooling (conjugate heat transfer), the differentially heated square cavity

Run on version 0.4.0b5 (2026-11-29, code of `staging` plus the fixes listed under "Defects of the product found by the benchmark" below), **only through the window** (real mouse and keyboard events, `benchmarks/ui/driver.py`; no control-layer calls, no engine calls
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
2. Geometry step, **Air volume**: choose **A body in the STEP is the air**, then the body **Body 2 (11.664 cm3)**, the big one (the file's air layer; see defect 1 below).
3. Setup: **Copper** for the two plates; **Air flow = natural**, **Room temperature** 20, **Flow model = laminar**, **Initial temperature** 20, **Max iterations** 8000 (the run stops by itself when the results settle; the default 2000 is too few for the fine meshes).
4. Click the outer face of one plate (view buttons **X**), **Add boundary condition > Wall at fixed temperature**, type T_mean + dT/2; the same on the other plate with T_mean - dT/2. dT is typed with four digits so that the Rayleigh number is the target value (`run_cht_enclosure.delta_T_for`: Ra = g beta dT L^3 / (nu alpha) with the solver's own air: perfect gas at 1e5 Pa and 20 C, mu = 1.825e-5, Pr = 0.713, beta = 1/T).
5. Click the air's front face, Ctrl-click the back face (view buttons **Y**), **Open side / symmetry (slip, adiabatic)**: the flow is two dimensional (the top and bottom are the default adiabatic wall).
6. Mesh: **Advanced sizes**, type the largest cell; **Generate mesh**. Solve: **Run the simulation**. Results.
7. Read: the **Summary** lists under **Parts** the heat each plate gives to the air ("Body 1: 0.00110609 W into the air", six digits) and the **Max air speed** tile (three digits). Nu = Q / (k dT depth), k = 0.02575 W/(m K) (the solver's air). For the speed: **Probe** tab, **Min -> max** (this makes a line while the temperature, which is drawn on the plates, is the field), then **Display** tab, field **Velocity** (the line follows), show the air (untick **Hide air**), back to **Probe** and type the ends of the horizontal mid line (x = 0 and x = L, y = depth/2, z = L/2) into the A and B boxes: the line summary gives "Velocity: min ..., max ..., mean ..." with six digits. Velocities as `u L / alpha`, alpha = 2.154e-5 m2/s.

**Why a line and not the Probe.** Clicking the result with the Probe on creates no point in this study: the drawn result surface has no faces of the air's slip walls (the coloured square is a contour plane, which cannot be probed; checked with rays: none of the 1,004 front-face triangles of the surface lies in the air). The ends of a line slide onto the drawn surface, so a vertical mid line through the air cannot be typed either: the largest *horizontal* speed on the vertical mid plane is therefore **not** read. This is a limit of the window's results for this study (reported, not fixed).

![geometry](img/cht_cavity_Ra1e4_1.5mm_1_geometry.jpg) ![setup](img/cht_cavity_Ra1e4_1.5mm_2_setup.jpg) ![mesh](img/cht_cavity_Ra1e4_1.5mm_3_mesh.jpg)

## Results

| Ra | L / depth (mm) | dT (K) | cell (mm) | cells | Q hot plate (W) | Nu, mean of the plates | hot-cold spread | reference | error of Nu | largest speed on the horizontal mid line (u L/alpha) | reference | error of the speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1e3 | 17 / 4 | 2.0126 | 1.7 | 9,445 | 0.000235093 | 1.1340 | 0.01 % | 1.118 | +1.43 % | 3.25 | 3.697 | -12.0 % |
| 1e3 | 17 / 4 | 2.0126 | 1.2 | 21,992 | 0.0002338 | 1.1278 | 0.01 % | 1.118 | +0.88 % | 3.31 | 3.697 | -10.4 % |
| 1e3 | 17 / 4 | 2.0126 | 0.9 | 42,443 | 0.00023258 | 1.1221 | 0.01 % | 1.118 | +0.36 % | 3.23 | 3.697 | -12.7 % |
| 1e4 | 36 / 9 | 2.1193 | 1.5 | 67,388 | 0.00110609 | 2.2460 | 0.54 % | 2.243 | +0.13 % | 18.57 | 19.62 | -5.3 % |
| 1e4 | 36 / 9 | 2.1193 | 1 | 194,634 | 0.00106013 | 2.1458 | 1.18 % | 2.243 | -4.33 % | 18.55 | 19.62 | -5.4 % |
| 5e4 | 78 / 20 | 1.0418 | 2 | 214,957 | 0.00207291 | 3.8638 | 0.01 % | ~3.66 | +5.57 % | 49.47 | ~47.06 | +5.1 % |
| 1e5 | 78 / 10 | 2.0836 | 2 | 115,097 | 0.00262305 | 4.8899 | 0.04 % | 4.519 | +8.21 % | 71.87 | 68.59 | +4.8 % |
| 1e5 | 78 / 20 | 2.0836 | 3 | 72,579 | 0.00525565 | 4.9089 | 0.45 % | 4.519 | +8.63 % | 70.33 | 68.59 | +2.5 % |
| 1e5 | 78 / 20 | 2.0836 | 2 | 214,457 | 0.00522995 | 4.8821 | 0.33 % | 4.519 | +8.04 % | 72.14 | 68.59 | +5.2 % |
| 1e5 | 98 / 25 | 1.0506 | 2.5 | 208,810 | 0.00328195 | 4.8517 | 0.04 % | 4.519 | +7.36 % | 72.18 | 68.59 | +5.2 % |
| 2e5 | 78 / 20 | 4.1672 | 2 | 214,564 | 0.0129448 | 6.0414 | 0.32 % | ~5.523 | +9.39 % | 103.88 | ~97.33 | +6.7 % |

Nu is the mean of the hot-plate and cold-plate values (Nu = Q / (k dT depth) from the heat each plate gives to / takes from the air, Summary, Parts, six digits); "hot-cold spread" is their difference over the mean, the energy-balance check (0.0 to 1.2 %). `~` marks reference values interpolated log-log between the table's points (Ra 5e4 and 2e5 are not in the paper's table; they are accurate to about 1 %). The speed is the largest value of the Velocity along the horizontal mid line (160 samples), made dimensionless with alpha, compared with the paper's largest vertical speed on the horizontal mid plane (its position, x/L = 0.07 to 0.18, is on the line).

Runs: the transcripts are `transcripts/cht_cavity_Ra*_*mm*.txt`; each run used Max iterations 8000 and stopped by itself ("Converged after ..." in the Summary: 855 to 2,981 iterations).

## What agrees and what does not

* **Summary, two separate statements.** *Nusselt number:* within about 4 % of the paper for Ra up to 1e4 (+1.4, +0.9 and +0.4 % at 1e3 on three meshes; +0.1 and -4.3 % at 1e4), but +8 % at 1e5 (+7.4 to +8.6 %) and +9 % at 2e5. *Largest speed:* -5 % (Ra 1e4), -10 to -12 % (Ra 1e3), +2.5 to +5 % (1e5), +6.7 % (2e5). The speed is **not** within 4 % anywhere below 1e5 and is only a rough check.
* **The error grows with Ra at fixed geometry.** Same L = 78 mm, depth 20 mm and 2 mm cells, only dT changed: dT = 1.0418 K (Ra 5e4): +5.6 % (against the interpolated reference); 2.0836 K (Ra 1e5): +8.0 %; 4.1672 K (Ra 2e5): +9.4 % (interpolated). In this series Ra and dT change together, so it cannot say whether the growth is a numerical error that grows with Ra or a non-Boussinesq effect that grows with dT. The test at constant Ra bounds the second: L = 98 mm, dT = 1.05 K (half the density variation), 2.5 mm cells: +7.36 % against +8.04 % (it differs in L, depth and mesh as well, so it is only an indication that the dT effect is below 1 %). Mesh: 3 mm +8.63 %, 2 mm +8.04 % (converged to about 0.5 %). Depth 10 mm instead of 20 (2D-ness): +8.21 %. The cause of the +8 % remains unexplained; not tested: a Boussinesq run (the study has no such option), the discretisation (second-order upwind on tetrahedra), and whether my recalled value of the paper's Nu(1e5) = 4.519 is right (I could not check it here).
* **Ra 1e4 is not monotone**: the coarse mesh is +0.1 % and the finer one -4.3 %. The finer run's plates differ by 1.2 % in heat, so the fine run may not be fully settled although the window reports it as converged (the stop test uses 1 % of the air speed over 300 iterations; 'converged' here means only that). Treat 4 % as the uncertainty of the 1e4 figure; I did not run it longer.
* **Largest speed at Ra 1e3** (-12.0 % on the 1.7 mm mesh, -10.4 % on the 1.2 mm mesh): the finer mesh is closer to the paper. A third, finer mesh (0.9 mm, 42,443 cells) settles it the other way: Nu +0.36 % but the speed 3.23 (-12.7 %), so the speed does not approach the paper with refinement: 3.25, 3.31, 3.23 on 9k, 22k and 42k cells is a persistent -10 to -13 % offset with +-2 % scatter, and it is not a mesh or line-sampling effect (the line has 160 samples, 0.1 mm apart). It remains unexplained (the reference value of Vmax at Ra 1e3 was recalled, not checked).
* **Not compared**: the largest horizontal speed on the vertical mid plane, the velocity profiles, the Nusselt number along the wall, and the positions of the maxima (no Probe on the air, see above).
* The 1.5 mm Ra 1e4 case (+0.1 %) would look like a pass on its own; with the finer mesh at -4.3 % and Ra 1e5 at +8 % it is not one.

## Limits

2D reference against a 3D model with slip walls (depth tested at Ra 1e5 only); perfect gas against Boussinesq (dT tested at Ra 1e5 only); steady laminar solver; no radiation (the window warns "No fan and no radiation"); the paper's table was recalled, not checked against the paper; the Rayleigh number is computed from the solver's air properties (perfect gas at 1e5 Pa, mu = 1.825e-5, Pr = 0.713, beta = 1/T) and typed into the window as a temperature difference with four digits; two meshes per case, no convergence study beyond them.

## Defects of the product found by the benchmark

Fixed, with tests in `tests/test_cht_air_body.py` (and `tests/test_qt_flow_results.py` for item 5), except where stated:

1. **"A body in the STEP is the air" went back to the air box by itself** when no body encloses the others (an air layer between two plates). `Project.set_domain` now names the largest body. Test: `test_the_air_body_choice_stays_on_body_when_no_body_encloses_the_others` (fails without the fix).
2. **A study with no part generating heat was refused** by the Setup check and by `write_cht` ("No solid generates heat"), even with two walls at different temperatures. One rule, `studies.cht_has_heat_source`, is used by both. Tests: `test_a_cavity_with_two_walls_at_different_temperatures_needs_no_heat_source` and `test_a_heated_cavity_case_is_written` (the latter writes the case and fails with the old `write_cht`).
3. **Every cooling case with two or more walls at a temperature or losing heat was refused before the run** by the case-file check: the generated `wallHeatFlux` entry read `("air_to_.*" wallA wallB)`. The quoted pattern now comes last (`cases.wall_heat_flux_function`). Test: `test_the_wall_heat_flux_function_passes_the_case_file_check_with_several_cooled_walls` (it checks the new function; the refusal itself was seen in a real run, not reproduced by a test of the old code).
4. **The steady run stopped with the flow still developing**: its only stop test was the hottest part's temperature, which never changes when walls are held at a temperature. The largest air speed (a new `fieldMinMax air_U` record) has to settle too (`runner._speed_stable`). Test: `test_a_cooling_run_is_not_stopped_while_the_air_speed_is_still_changing` (fails without the change). The size of the effect in the first run (Nusselt number about a third low) was an observation that is **not** kept in the repository, so it is not claimed as a result.
5. **Added** (a feature, not a defect fix): the Results summary lists the heat each part gives to the air or takes from it (`heat_to_air_W`, `results_loader.heat_to_air`), because the cavity's only heat flow could not be read in the window otherwise. Tests: `test_the_heat_a_part_gives_to_the_air_is_the_integral_of_the_wall_heat_flux`, `test_the_cooling_summary_lists_the_heat_each_part_gives_to_the_air`.
6. **Not changed, reported**: no probe or vertical line on the air in the Results of this study (see above); the Summary's convergence line still says "hottest part changed by 0.000 K" for a run held at fixed wall temperatures; the monitor reads the whole solver log again at every check, which may slow long runs (not measured); the "Max air speed" tile is the 99.9th percentile of the cell speeds, not the maximum.

## Notes on the driver

The driver (`benchmarks/ui/driver.py`, `helpers.py`) sends real mouse and key events to the window, with these disclosures: failed attempts are retried (a control found a moment before may be gone because the Setup panel rebuilds after every edit) and the failed attempt's line is dropped from the transcript, so a transcript lists each action once and not the number of attempts; `click_face` and `face_screen_point` read the faces' geometry from the engine to know where on the screen to click (the click is a mouse event at that pixel, checked with a pick ray); `held_faces` reads which faces each condition holds, to check that the clicks hit the intended faces. Nothing sets a study up through the engine.

<!-- images:start -->
## Image index
Every picture of this module, in the order of the steps of a run. The values in the captions are read from the run's json.

![cht_cavity_Ra1e3_0.9mm_1_geometry](img/cht_cavity_Ra1e3_0.9mm_1_geometry.jpg)  
`cht_cavity_Ra1e3_0.9mm_1_geometry.jpg`: heated cavity Ra 1e3, 0.9 mm cells (L = 17 mm, depth 4 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e3_0.9mm_2_setup](img/cht_cavity_Ra1e3_0.9mm_2_setup.jpg)  
`cht_cavity_Ra1e3_0.9mm_2_setup.jpg`: heated cavity Ra 1e3, 0.9 mm cells (L = 17 mm, depth 4 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.0063 and 18.9937 C, i.e. dT = 2.0126 K for Ra = 1e3.

![cht_cavity_Ra1e3_0.9mm_3_mesh](img/cht_cavity_Ra1e3_0.9mm_3_mesh.jpg)  
`cht_cavity_Ra1e3_0.9mm_3_mesh.jpg`: heated cavity Ra 1e3, 0.9 mm cells (L = 17 mm, depth 4 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 42,443 cells' in the outline. From the run's json: min 0.35, mean 0.81, 0 poor cells.

![cht_cavity_Ra1e3_0.9mm_4_solve](img/cht_cavity_Ra1e3_0.9mm_4_solve.jpg)  
`cht_cavity_Ra1e3_0.9mm_4_solve.jpg`: heated cavity Ra 1e3, 0.9 mm cells (L = 17 mm, depth 4 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e3_0.9mm_5_results](img/cht_cavity_Ra1e3_0.9mm_5_results.jpg)  
`cht_cavity_Ra1e3_0.9mm_5_results.jpg`: heated cavity Ra 1e3, 0.9 mm cells (L = 17 mm, depth 4 mm). Results, Summary. In the picture: the convergence line ('Converged after 2,441 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00023258 W into the air, Body 3 0.000232612 W taken from the air), the Max air speed tile. Nu = 1.1220 (hot plate), 1.1221 (cold plate), reference 1.118.

![cht_cavity_Ra1e3_0.9mm_6_horizontal_midline](img/cht_cavity_Ra1e3_0.9mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e3_0.9mm_6_horizontal_midline.jpg`: heated cavity Ra 1e3, 0.9 mm cells (L = 17 mm, depth 4 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 5.50759e-05, max 0.00408852, mean 0.00262389 m/s over 17 mm; largest speed 3.23 in u L/alpha against 3.697 (paper), -12.7 %.

![cht_cavity_Ra1e3_1.2mm_1_geometry](img/cht_cavity_Ra1e3_1.2mm_1_geometry.jpg)  
`cht_cavity_Ra1e3_1.2mm_1_geometry.jpg`: heated cavity Ra 1e3, 1.2 mm cells (L = 17 mm, depth 4 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e3_1.2mm_2_setup](img/cht_cavity_Ra1e3_1.2mm_2_setup.jpg)  
`cht_cavity_Ra1e3_1.2mm_2_setup.jpg`: heated cavity Ra 1e3, 1.2 mm cells (L = 17 mm, depth 4 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.0063 and 18.9937 C, i.e. dT = 2.0126 K for Ra = 1e3.

![cht_cavity_Ra1e3_1.2mm_3_mesh](img/cht_cavity_Ra1e3_1.2mm_3_mesh.jpg)  
`cht_cavity_Ra1e3_1.2mm_3_mesh.jpg`: heated cavity Ra 1e3, 1.2 mm cells (L = 17 mm, depth 4 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 21,992 cells' in the outline. From the run's json: min 0.32, mean 0.79, 0 poor cells.

![cht_cavity_Ra1e3_1.2mm_4_solve](img/cht_cavity_Ra1e3_1.2mm_4_solve.jpg)  
`cht_cavity_Ra1e3_1.2mm_4_solve.jpg`: heated cavity Ra 1e3, 1.2 mm cells (L = 17 mm, depth 4 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e3_1.2mm_5_results](img/cht_cavity_Ra1e3_1.2mm_5_results.jpg)  
`cht_cavity_Ra1e3_1.2mm_5_results.jpg`: heated cavity Ra 1e3, 1.2 mm cells (L = 17 mm, depth 4 mm). Results, Summary. In the picture: the convergence line ('Converged after 1,791 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.0002338 W into the air, Body 3 0.000233774 W taken from the air), the Max air speed tile. Nu = 1.1279 (hot plate), 1.1277 (cold plate), reference 1.118.

![cht_cavity_Ra1e3_1.2mm_6_horizontal_midline](img/cht_cavity_Ra1e3_1.2mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e3_1.2mm_6_horizontal_midline.jpg`: heated cavity Ra 1e3, 1.2 mm cells (L = 17 mm, depth 4 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 6.23598e-05, max 0.00419616, mean 0.00266303 m/s over 17 mm; largest speed 3.31 in u L/alpha against 3.697 (paper), -10.4 %.

![cht_cavity_Ra1e3_1.7mm_1_geometry](img/cht_cavity_Ra1e3_1.7mm_1_geometry.jpg)  
`cht_cavity_Ra1e3_1.7mm_1_geometry.jpg`: heated cavity Ra 1e3, 1.7 mm cells (L = 17 mm, depth 4 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e3_1.7mm_2_setup](img/cht_cavity_Ra1e3_1.7mm_2_setup.jpg)  
`cht_cavity_Ra1e3_1.7mm_2_setup.jpg`: heated cavity Ra 1e3, 1.7 mm cells (L = 17 mm, depth 4 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.0063 and 18.9937 C, i.e. dT = 2.0126 K for Ra = 1e3.

![cht_cavity_Ra1e3_1.7mm_3_mesh](img/cht_cavity_Ra1e3_1.7mm_3_mesh.jpg)  
`cht_cavity_Ra1e3_1.7mm_3_mesh.jpg`: heated cavity Ra 1e3, 1.7 mm cells (L = 17 mm, depth 4 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 9,445 cells' in the outline. From the run's json: min 0.30, mean 0.77, 0 poor cells.

![cht_cavity_Ra1e3_1.7mm_4_solve](img/cht_cavity_Ra1e3_1.7mm_4_solve.jpg)  
`cht_cavity_Ra1e3_1.7mm_4_solve.jpg`: heated cavity Ra 1e3, 1.7 mm cells (L = 17 mm, depth 4 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e3_1.7mm_5_results](img/cht_cavity_Ra1e3_1.7mm_5_results.jpg)  
`cht_cavity_Ra1e3_1.7mm_5_results.jpg`: heated cavity Ra 1e3, 1.7 mm cells (L = 17 mm, depth 4 mm). Results, Summary. In the picture: the convergence line ('Converged after 1,212 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.000235093 W into the air, Body 3 0.000235062 W taken from the air), the Max air speed tile. Nu = 1.1341 (hot plate), 1.1339 (cold plate), reference 1.118.

![cht_cavity_Ra1e3_1.7mm_6_horizontal_midline](img/cht_cavity_Ra1e3_1.7mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e3_1.7mm_6_horizontal_midline.jpg`: heated cavity Ra 1e3, 1.7 mm cells (L = 17 mm, depth 4 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 5.46848e-05, max 0.00412285, mean 0.00264779 m/s over 17 mm; largest speed 3.25 in u L/alpha against 3.697 (paper), -12.0 %.

![cht_cavity_Ra1e4_1.0mm_1_geometry](img/cht_cavity_Ra1e4_1.0mm_1_geometry.jpg)  
`cht_cavity_Ra1e4_1.0mm_1_geometry.jpg`: heated cavity Ra 1e4, 1.0 mm cells (L = 36 mm, depth 9 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e4_1.0mm_2_setup](img/cht_cavity_Ra1e4_1.0mm_2_setup.jpg)  
`cht_cavity_Ra1e4_1.0mm_2_setup.jpg`: heated cavity Ra 1e4, 1.0 mm cells (L = 36 mm, depth 9 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.05965 and 18.94035 C, i.e. dT = 2.1193 K for Ra = 1e4.

![cht_cavity_Ra1e4_1.0mm_3_mesh](img/cht_cavity_Ra1e4_1.0mm_3_mesh.jpg)  
`cht_cavity_Ra1e4_1.0mm_3_mesh.jpg`: heated cavity Ra 1e4, 1.0 mm cells (L = 36 mm, depth 9 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 194,634 cells' in the outline. From the run's json: min 0.38, mean 0.82, 0 poor cells.

![cht_cavity_Ra1e4_1.0mm_4_solve](img/cht_cavity_Ra1e4_1.0mm_4_solve.jpg)  
`cht_cavity_Ra1e4_1.0mm_4_solve.jpg`: heated cavity Ra 1e4, 1.0 mm cells (L = 36 mm, depth 9 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e4_1.0mm_5_results](img/cht_cavity_Ra1e4_1.0mm_5_results.jpg)  
`cht_cavity_Ra1e4_1.0mm_5_results.jpg`: heated cavity Ra 1e4, 1.0 mm cells (L = 36 mm, depth 9 mm). Results, Summary. In the picture: the convergence line ('Converged after 2,981 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00106013 W into the air, Body 3 0.0010477 W taken from the air), the Max air speed tile. Nu = 2.1585 (hot plate), 2.1332 (cold plate), reference 2.243.

![cht_cavity_Ra1e4_1.0mm_6_horizontal_midline](img/cht_cavity_Ra1e4_1.0mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e4_1.0mm_6_horizontal_midline.jpg`: heated cavity Ra 1e4, 1.0 mm cells (L = 36 mm, depth 9 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 8.95719e-05, max 0.0111015, mean 0.00602324 m/s over 36 mm; largest speed 18.55 in u L/alpha against 19.617 (paper), -5.4 %.

![cht_cavity_Ra1e4_1.5mm_1_geometry](img/cht_cavity_Ra1e4_1.5mm_1_geometry.jpg)  
`cht_cavity_Ra1e4_1.5mm_1_geometry.jpg`: heated cavity Ra 1e4, 1.5 mm cells (L = 36 mm, depth 9 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e4_1.5mm_2_setup](img/cht_cavity_Ra1e4_1.5mm_2_setup.jpg)  
`cht_cavity_Ra1e4_1.5mm_2_setup.jpg`: heated cavity Ra 1e4, 1.5 mm cells (L = 36 mm, depth 9 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.05965 and 18.94035 C, i.e. dT = 2.1193 K for Ra = 1e4.

![cht_cavity_Ra1e4_1.5mm_3_mesh](img/cht_cavity_Ra1e4_1.5mm_3_mesh.jpg)  
`cht_cavity_Ra1e4_1.5mm_3_mesh.jpg`: heated cavity Ra 1e4, 1.5 mm cells (L = 36 mm, depth 9 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 67,388 cells' in the outline. From the run's json: min 0.34, mean 0.81, 0 poor cells.

![cht_cavity_Ra1e4_1.5mm_4_solve](img/cht_cavity_Ra1e4_1.5mm_4_solve.jpg)  
`cht_cavity_Ra1e4_1.5mm_4_solve.jpg`: heated cavity Ra 1e4, 1.5 mm cells (L = 36 mm, depth 9 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e4_1.5mm_5_results](img/cht_cavity_Ra1e4_1.5mm_5_results.jpg)  
`cht_cavity_Ra1e4_1.5mm_5_results.jpg`: heated cavity Ra 1e4, 1.5 mm cells (L = 36 mm, depth 9 mm). Results, Summary. In the picture: the convergence line ('Converged after 1,732 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00110609 W into the air, Body 3 0.00110014 W taken from the air), the Max air speed tile. Nu = 2.2521 (hot plate), 2.2400 (cold plate), reference 2.243.

![cht_cavity_Ra1e4_1.5mm_6_horizontal_midline](img/cht_cavity_Ra1e4_1.5mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e4_1.5mm_6_horizontal_midline.jpg`: heated cavity Ra 1e4, 1.5 mm cells (L = 36 mm, depth 9 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 6.83065e-05, max 0.0111144, mean 0.00596835 m/s over 36 mm; largest speed 18.57 in u L/alpha against 19.617 (paper), -5.3 %.

![cht_cavity_Ra1e5_2.0mm_1_geometry](img/cht_cavity_Ra1e5_2.0mm_1_geometry.jpg)  
`cht_cavity_Ra1e5_2.0mm_1_geometry.jpg`: heated cavity Ra 1e5, 2.0 mm cells (L = 78 mm, depth 20 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e5_2.0mm_2_setup](img/cht_cavity_Ra1e5_2.0mm_2_setup.jpg)  
`cht_cavity_Ra1e5_2.0mm_2_setup.jpg`: heated cavity Ra 1e5, 2.0 mm cells (L = 78 mm, depth 20 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.0418 and 18.9582 C, i.e. dT = 2.0836 K for Ra = 1e5.

![cht_cavity_Ra1e5_2.0mm_3_mesh](img/cht_cavity_Ra1e5_2.0mm_3_mesh.jpg)  
`cht_cavity_Ra1e5_2.0mm_3_mesh.jpg`: heated cavity Ra 1e5, 2.0 mm cells (L = 78 mm, depth 20 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 214,457 cells' in the outline. From the run's json: min 0.37, mean 0.82, 0 poor cells.

![cht_cavity_Ra1e5_2.0mm_4_solve](img/cht_cavity_Ra1e5_2.0mm_4_solve.jpg)  
`cht_cavity_Ra1e5_2.0mm_4_solve.jpg`: heated cavity Ra 1e5, 2.0 mm cells (L = 78 mm, depth 20 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e5_2.0mm_5_results](img/cht_cavity_Ra1e5_2.0mm_5_results.jpg)  
`cht_cavity_Ra1e5_2.0mm_5_results.jpg`: heated cavity Ra 1e5, 2.0 mm cells (L = 78 mm, depth 20 mm). Results, Summary. In the picture: the convergence line ('Converged after 1,619 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00522995 W into the air, Body 3 0.00524749 W taken from the air), the Max air speed tile. Nu = 4.8740 (hot plate), 4.8903 (cold plate), reference 4.519.

![cht_cavity_Ra1e5_2.0mm_6_horizontal_midline](img/cht_cavity_Ra1e5_2.0mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e5_2.0mm_6_horizontal_midline.jpg`: heated cavity Ra 1e5, 2.0 mm cells (L = 78 mm, depth 20 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 1.89088e-05, max 0.0199229, mean 0.00681378 m/s over 78 mm; largest speed 72.14 in u L/alpha against 68.59 (paper), +5.2 %.

![cht_cavity_Ra1e5_2.0mm_L78d10_1_geometry](img/cht_cavity_Ra1e5_2.0mm_L78d10_1_geometry.jpg)  
`cht_cavity_Ra1e5_2.0mm_L78d10_1_geometry.jpg`: heated cavity Ra 1e5, 2.0 mm cells, variant L78d10. Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e5_2.0mm_L78d10_2_setup](img/cht_cavity_Ra1e5_2.0mm_L78d10_2_setup.jpg)  
`cht_cavity_Ra1e5_2.0mm_L78d10_2_setup.jpg`: heated cavity Ra 1e5, 2.0 mm cells, variant L78d10. Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.0418 and 18.9582 C, i.e. dT = 2.0836 K for Ra = 1e5.

![cht_cavity_Ra1e5_2.0mm_L78d10_3_mesh](img/cht_cavity_Ra1e5_2.0mm_L78d10_3_mesh.jpg)  
`cht_cavity_Ra1e5_2.0mm_L78d10_3_mesh.jpg`: heated cavity Ra 1e5, 2.0 mm cells, variant L78d10. Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 115,097 cells' in the outline. From the run's json: min 0.23, mean 0.81, 0 poor cells.

![cht_cavity_Ra1e5_2.0mm_L78d10_4_solve](img/cht_cavity_Ra1e5_2.0mm_L78d10_4_solve.jpg)  
`cht_cavity_Ra1e5_2.0mm_L78d10_4_solve.jpg`: heated cavity Ra 1e5, 2.0 mm cells, variant L78d10. Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e5_2.0mm_L78d10_5_results](img/cht_cavity_Ra1e5_2.0mm_L78d10_5_results.jpg)  
`cht_cavity_Ra1e5_2.0mm_L78d10_5_results.jpg`: heated cavity Ra 1e5, 2.0 mm cells, variant L78d10. Results, Summary. In the picture: the convergence line ('Converged after 1,656 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00262305 W into the air, Body 3 0.00262401 W taken from the air), the Max air speed tile. Nu = 4.8890 (hot plate), 4.8908 (cold plate), reference 4.519.

![cht_cavity_Ra1e5_2.0mm_L78d10_6_horizontal_midline](img/cht_cavity_Ra1e5_2.0mm_L78d10_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e5_2.0mm_L78d10_6_horizontal_midline.jpg`: heated cavity Ra 1e5, 2.0 mm cells, variant L78d10. Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 5.07067e-05, max 0.0198501, mean 0.00690855 m/s over 78 mm; largest speed 71.87 in u L/alpha against 68.59 (paper), +4.8 %.

![cht_cavity_Ra1e5_2.5mm_L98d25_1_geometry](img/cht_cavity_Ra1e5_2.5mm_L98d25_1_geometry.jpg)  
`cht_cavity_Ra1e5_2.5mm_L98d25_1_geometry.jpg`: heated cavity Ra 1e5, 2.5 mm cells, variant L98d25. Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e5_2.5mm_L98d25_2_setup](img/cht_cavity_Ra1e5_2.5mm_L98d25_2_setup.jpg)  
`cht_cavity_Ra1e5_2.5mm_L98d25_2_setup.jpg`: heated cavity Ra 1e5, 2.5 mm cells, variant L98d25. Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 20.5253 and 19.4747 C, i.e. dT = 1.0506 K for Ra = 1e5.

![cht_cavity_Ra1e5_2.5mm_L98d25_3_mesh](img/cht_cavity_Ra1e5_2.5mm_L98d25_3_mesh.jpg)  
`cht_cavity_Ra1e5_2.5mm_L98d25_3_mesh.jpg`: heated cavity Ra 1e5, 2.5 mm cells, variant L98d25. Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 208,810 cells' in the outline. From the run's json: min 0.35, mean 0.82, 0 poor cells.

![cht_cavity_Ra1e5_2.5mm_L98d25_4_solve](img/cht_cavity_Ra1e5_2.5mm_L98d25_4_solve.jpg)  
`cht_cavity_Ra1e5_2.5mm_L98d25_4_solve.jpg`: heated cavity Ra 1e5, 2.5 mm cells, variant L98d25. Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e5_2.5mm_L98d25_5_results](img/cht_cavity_Ra1e5_2.5mm_L98d25_5_results.jpg)  
`cht_cavity_Ra1e5_2.5mm_L98d25_5_results.jpg`: heated cavity Ra 1e5, 2.5 mm cells, variant L98d25. Results, Summary. In the picture: the convergence line ('Converged after 1,587 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00328195 W into the air, Body 3 0.00328063 W taken from the air), the Max air speed tile. Nu = 4.8527 (hot plate), 4.8507 (cold plate), reference 4.519.

![cht_cavity_Ra1e5_2.5mm_L98d25_6_horizontal_midline](img/cht_cavity_Ra1e5_2.5mm_L98d25_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e5_2.5mm_L98d25_6_horizontal_midline.jpg`: heated cavity Ra 1e5, 2.5 mm cells, variant L98d25. Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 5.78427e-05, max 0.0158675, mean 0.00551365 m/s over 98 mm; largest speed 72.18 in u L/alpha against 68.59 (paper), +5.2 %.

![cht_cavity_Ra1e5_3.0mm_1_geometry](img/cht_cavity_Ra1e5_3.0mm_1_geometry.jpg)  
`cht_cavity_Ra1e5_3.0mm_1_geometry.jpg`: heated cavity Ra 1e5, 3.0 mm cells (L = 78 mm, depth 20 mm). Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra1e5_3.0mm_2_setup](img/cht_cavity_Ra1e5_3.0mm_2_setup.jpg)  
`cht_cavity_Ra1e5_3.0mm_2_setup.jpg`: heated cavity Ra 1e5, 3.0 mm cells (L = 78 mm, depth 20 mm). Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 21.0418 and 18.9582 C, i.e. dT = 2.0836 K for Ra = 1e5.

![cht_cavity_Ra1e5_3.0mm_3_mesh](img/cht_cavity_Ra1e5_3.0mm_3_mesh.jpg)  
`cht_cavity_Ra1e5_3.0mm_3_mesh.jpg`: heated cavity Ra 1e5, 3.0 mm cells (L = 78 mm, depth 20 mm). Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 72,579 cells' in the outline. From the run's json: min 0.31, mean 0.81, 0 poor cells.

![cht_cavity_Ra1e5_3.0mm_4_solve](img/cht_cavity_Ra1e5_3.0mm_4_solve.jpg)  
`cht_cavity_Ra1e5_3.0mm_4_solve.jpg`: heated cavity Ra 1e5, 3.0 mm cells (L = 78 mm, depth 20 mm). Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra1e5_3.0mm_5_results](img/cht_cavity_Ra1e5_3.0mm_5_results.jpg)  
`cht_cavity_Ra1e5_3.0mm_5_results.jpg`: heated cavity Ra 1e5, 3.0 mm cells (L = 78 mm, depth 20 mm). Results, Summary. In the picture: the convergence line ('Converged after 855 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00525565 W into the air, Body 3 0.00527924 W taken from the air), the Max air speed tile. Nu = 4.8979 (hot plate), 4.9199 (cold plate), reference 4.519.

![cht_cavity_Ra1e5_3.0mm_6_horizontal_midline](img/cht_cavity_Ra1e5_3.0mm_6_horizontal_midline.jpg)  
`cht_cavity_Ra1e5_3.0mm_6_horizontal_midline.jpg`: heated cavity Ra 1e5, 3.0 mm cells (L = 78 mm, depth 20 mm). Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 9.22483e-05, max 0.019425, mean 0.00646086 m/s over 78 mm; largest speed 70.33 in u L/alpha against 68.59 (paper), +2.5 %.

![cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_1_geometry](img/cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_1_geometry.jpg)  
`cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_1_geometry.jpg`: heated cavity Ra 2e5, 2.0 mm cells, variant L78d20_dT4.1672. Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_2_setup](img/cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_2_setup.jpg)  
`cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_2_setup.jpg`: heated cavity Ra 2e5, 2.0 mm cells, variant L78d20_dT4.1672. Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 22.0836 and 17.9164 C, i.e. dT = 4.1672 K for Ra = 2e5.

![cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_3_mesh](img/cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_3_mesh.jpg)  
`cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_3_mesh.jpg`: heated cavity Ra 2e5, 2.0 mm cells, variant L78d20_dT4.1672. Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 214,564 cells' in the outline. From the run's json: min 0.27, mean 0.82, 0 poor cells.

![cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_4_solve](img/cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_4_solve.jpg)  
`cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_4_solve.jpg`: heated cavity Ra 2e5, 2.0 mm cells, variant L78d20_dT4.1672. Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_5_results](img/cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_5_results.jpg)  
`cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_5_results.jpg`: heated cavity Ra 2e5, 2.0 mm cells, variant L78d20_dT4.1672. Results, Summary. In the picture: the convergence line ('Converged after 1,251 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.0129448 W into the air, Body 3 0.0129859 W taken from the air), the Max air speed tile. Nu = 6.0318 (hot plate), 6.0510 (cold plate), reference 5.522968456898283.

![cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_6_horizontal_midline](img/cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_6_horizontal_midline.jpg)  
`cht_cavity_Ra2e5_2.0mm_L78d20_dT4.1672_6_horizontal_midline.jpg`: heated cavity Ra 2e5, 2.0 mm cells, variant L78d20_dT4.1672. Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 5.0538e-05, max 0.0286913, mean 0.00864528 m/s over 78 mm; largest speed 103.88 in u L/alpha against 97.33069725621998 (paper), interpolated, +6.7 %.

![cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_1_geometry](img/cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_1_geometry.jpg)  
`cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_1_geometry.jpg`: heated cavity Ra 5e4, 2.0 mm cells, variant L78d20_dT1.0418. Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'.

![cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_2_setup](img/cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_2_setup.jpg)  
`cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_2_setup.jpg`: heated cavity Ra 5e4, 2.0 mm cells, variant L78d20_dT1.0418. Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, 'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): 20.5209 and 19.4791 C, i.e. dT = 1.0418 K for Ra = 5e4.

![cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_3_mesh](img/cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_3_mesh.jpg)  
`cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_3_mesh.jpg`: heated cavity Ra 5e4, 2.0 mm cells, variant L78d20_dT1.0418. Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - 214,957 cells' in the outline. From the run's json: min 0.38, mean 0.82, 0 poor cells.

![cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_4_solve](img/cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_4_solve.jpg)  
`cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_4_solve.jpg`: heated cavity Ra 5e4, 2.0 mm cells, variant L78d20_dT1.0418. Solve step after the run. In the picture: the solve panel; the state text read from the window was 'Done. The results are ready.'.

![cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_5_results](img/cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_5_results.jpg)  
`cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_5_results.jpg`: heated cavity Ra 5e4, 2.0 mm cells, variant L78d20_dT1.0418. Results, Summary. In the picture: the convergence line ('Converged after 2,015 iterations'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), read from the window and kept in the run's json: the heat of each plate under Parts (Body 1 0.00207291 W into the air, Body 3 0.00207315 W taken from the air), the Max air speed tile. Nu = 3.8636 (hot plate), 3.8641 (cold plate), reference 3.659865141793664.

![cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_6_horizontal_midline](img/cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_6_horizontal_midline.jpg)  
`cht_cavity_Ra5e4_2.0mm_L78d20_dT1.0418_6_horizontal_midline.jpg`: heated cavity Ra 5e4, 2.0 mm cells, variant L78d20_dT1.0418. Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. Value read: Velocity: min 1.19403e-05, max 0.013664, mean 0.00550824 m/s over 78 mm; largest speed 49.47 in u L/alpha against 47.05571804728374 (paper), interpolated, +5.1 %.

<!-- images:end -->
