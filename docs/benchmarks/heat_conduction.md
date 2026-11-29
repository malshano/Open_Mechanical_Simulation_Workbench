# Literature benchmark: heat conduction

Run on version 0.4.0b5 (2026-11-28 and 29), **only through the window** (real mouse and keyboard events, `benchmarks/ui/driver.py`; no control-layer calls, no engine calls to set a study up).
Rerun one case: `python benchmarks/ui/run_heat_conduction.py <case> <mesh>` with case `slab_fixed | slab_conv | fin_adiabatic | fin_convective | plate_cooling` and mesh `coarse | medium | fine`
(needs a display with OpenGL; 2 to 4 minutes a case). Numbers: `benchmarks/results/heat_*.json` (one file per run) and the summary `benchmarks/results/heat_conduction.json`
(written by `benchmarks/ui/summarise_heat.py`); the actions of every run, numbered: `docs/benchmarks/transcripts/heat_*.txt` (identical copies in `benchmarks/results/ui_transcripts/`);
pictures: `docs/benchmarks/img/heat_*`. The STEP models are boxes written by `benchmarks/ui/cad_make.py` and imported with File > Import 3D model.

Solver: built-in finite elements (linear tetrahedra, steady or transient conduction). The reference solutions are closed-form (`benchmarks/ui/refs_thermal.py`):

| case | reference | source |
|---|---|---|
| 1-D wall, both ends at a fixed temperature | `q = k A (T0 - T1) / L`, linear profile | F. P. Incropera et al., *Fundamentals of Heat and Mass Transfer*, 7th ed., Sec. 3.1 (eq. 3.2) |
| wall, fixed temperature on one end, convection on the other | thermal circuit `q = (T0 - Tinf) / (L/kA + 1/hA)` | Incropera Sec. 3.1 (eq. 3.12 to 3.16) |
| straight fin, adiabatic tip and convective tip | `q = M tanh(mL)` and `q = M (sinh mL + (h/mk) cosh mL)/(cosh mL + (h/mk) sinh mL)`, `m = sqrt(hP/kA)`, `M = sqrt(hPkA) (Tb - Tinf)` | Incropera Table 3.4, cases B and A |
| plane wall cooling in a fluid (transient) | `theta = sum C_n exp(-zeta_n^2 Fo) cos(zeta_n x/L)`, `zeta tan(zeta) = Bi`, `C_n = 4 sin zeta_n / (2 zeta_n + sin 2 zeta_n)` (60 terms) | Incropera Sec. 5.5 (eq. 5.42 to 5.44; the Heisler charts are this series); H. S. Carslaw and J. C. Jaeger, *Conduction of Heat in Solids* |

## 1. What a person does (setup steps, the same for every case)

1. **New study**: on the start screen press **New study...** on the **Heat transfer in solids** card, type the name, **Create study**.
2. **Import the model**: File > **Import 3D model...**, type the path of the STEP file into **File name** of the system's file window, press **Open**.
3. **Material** (Setup): choose a library material in the **Material** box of the body (aluminium 6061, steel, stainless 304), or **+ Add a material...** and type name, density, specific heat and conductivity (the straight fin uses aluminium 2024-T6, k = 177 W/(m K), typed this way: `heat_material_dialog.jpg`).
4. **Faces and conditions**: turn the model with the view buttons (**X**, **Y**, **Z**; pressed twice they look from the other side), click the face, choose the condition in **Add boundary condition** (**Fixed temperature**, **Convection to air**), type its numbers (T in degrees C, h in W/(m2 K), T_inf). Several faces take the same condition when they are Ctrl-clicked (the four sides of a fin). A face with no condition is adiabatic.
5. **Transient only**: in the study settings choose **transient**, type **End time**, **Initial temperature**, **Saved time points**.
6. **Mesh**: step Mesh, press a preset (**coarse**, **medium**, **fine**), **Generate mesh**.
7. **Solve**: step Solve, **Run the simulation**.
8. **Read**: step Results. The **Summary** lists the heat through every condition ("Fixed temperature: -53.44 W out"). **Probe** tab: press **Probe**, click the surface, and type the position of the point into the three boxes of the probe (the position is typed so that the value is read at the exact place of the reference; where the click lands may differ by a few pixels). For a transient result the **Display** tab has the time slider.

The runs are the full lists of such actions; for example the wall with convection (`transcripts/heat_slab_conv_fine.txt`, 48 actions):

```text
2. click home.new.heat_conduction              10. choose 'Steel (carbon)' in setup.material.1
3. type Wall, convection on one end into newstudy.name   14. choose 'Fixed temperature' in setup.bc.add
13. click the 3D view at screen (352, 238)      15. type 100 into setup.bc.0.param.T
18. choose 'Convection to air' in setup.bc.add  19. type 450.0 into setup.bc.1.param.h
24. click mesh.preset.fine, 25. click mesh.generate, 28. click solve.run, 32. click results.tab.probe ...
```

## 2. Wall with both ends at a fixed temperature (Incropera 3.1)

Aluminium 6061 (library, k = 167 W/(m K)), 100 x 20 x 20 mm, x = 0 at 100 C, x = 100 mm at 20 C, other faces adiabatic. Reference: q = 167 x 4e-4 x 80 / 0.1 = **53.44 W**, T(x) linear.

| mesh | cells | heat through the cold face (W) | reference (W) | error |
|---|---|---|---|---|
| coarse | 2,217 | 53.44 | 53.44 | 0.000 % |
| fine | 23,605 | 53.44 | 53.44 | 0.000 % |

Probes at x = 25, 50, 75 mm: 80.0, 60.0, 40.0 C on both meshes (reference 80, 60, 40; error 0.0000 K).

![geometry](img/heat_slab_fixed_fine_1_geometry.jpg) ![setup](img/heat_slab_fixed_fine_2_setup.jpg) ![mesh](img/heat_slab_fixed_fine_3_mesh.jpg)
![results](img/heat_slab_fixed_fine_4_results.jpg) ![probes](img/heat_slab_fixed_fine_5_probe.jpg)

**Reading.** A linear temperature field is inside the space of the linear elements, so this case has no discretisation error; it checks the conditions and the sign and size of the reported heat flow, not the mesh. It is a weak test of accuracy and a strong one of wiring.

## 3. Wall with convection on one end (thermal circuit)

Carbon steel (library, k = 45 W/(m K)), same block, x = 0 at 100 C, x = 100 mm in air at 20 C with h = 450 W/(m2 K) (Bi = 1). Reference: R = 5.556 + 5.556 K/W, q = **7.200 W**, surface at **60.00 C**.

| mesh | cells | q (W) | reference | error | convected face T (C) | reference | error (K) |
|---|---|---|---|---|---|---|---|
| coarse | 2,188 | 7.2 | 7.200 | 0.000 % | 60.0000 | 60.0000 | 0.0000 |
| fine | 23,546 | 7.2 | 7.200 | 0.000 % | 60.0000 | 60.0000 | 0.0000 |

Probes at x = 25, 75 and 100 mm: 90.0, 70.0, 60.0 C (reference 90, 70, 60). Pictures: `img/heat_slab_conv_fine_{1..5}_*.jpg`, `img/heat_slab_conv_coarse_*.jpg`. Again a linear field, so exact; the number checks the convection condition (h A (T_s - T_inf)).

## 4. Straight fin of square section (Incropera Table 3.4)

Aluminium 2024-T6 typed into the material dialog (k = 177 W/(m K), density 2770, specific heat 875), 5 x 5 x 50 mm, root x = 0 at 100 C, air at 25 C, h = 100 W/(m2 K) on the four sides (Ctrl-click) and, in the second case, on the tip as well. Biot number h w / k = 0.003, so the one-dimensional fin formula is the right reference (m = 21.3 per metre, m L = 1.06).

| case | mesh | cells | q measured (W) | q reference (W) | error | tip T measured (C) | tip T reference (C) | error (K) |
|---|---|---|---|---|---|---|---|---|
| adiabatic tip | coarse | 789 | 5.551 | 5.5514 | -0.007 % | 71.3156 | 71.2901 | +0.026 |
| adiabatic tip | medium | 2,789 | 5.55 | 5.5514 | -0.025 % | 71.3162 | 71.2901 | +0.026 |
| adiabatic tip | fine | 7,799 | 5.55 | 5.5514 | -0.025 % | 71.3193 | 71.2901 | +0.029 |
| convective tip | coarse | 718 | 5.621 | 5.6213 | -0.006 % | 70.3617 | 70.3421 | +0.020 |
| convective tip | medium | 2,835 | 5.62 | 5.6213 | -0.024 % | 70.3682 | 70.3421 | +0.026 |
| convective tip | fine | 7,723 | 5.62 | 5.6213 | -0.024 % | 70.3705 | 70.3421 | +0.028 |

![adiabatic fin results](img/heat_fin_adiabatic_medium_4_results.jpg) ![probe at the tip](img/heat_fin_adiabatic_medium_5_probe.jpg) ![convective tip results](img/heat_fin_convective_medium_4_results.jpg)

**Reading.** Heat flows agree to 0.03 % (the window prints 3 to 4 digits, 5.55 W, so differences below about 0.01 % cannot be read: the "-0.025 %" is that rounding; the coarse mesh, printed with one more digit, is 0.007 % off). The tip temperature is 0.02 to 0.03 K above the formula on every mesh, a residual of the three-dimensional solution against the one-dimensional formula (the fin has a small transverse gradient), not of the mesh: it does not shrink with refinement.

## 5. Plane wall cooling (transient, Heisler)

Stainless steel 304 (library: k = 16.2, rho = 8000, cp = 500, alpha = 4.05e-6 m2/s). A block 10 x 20 x 20 mm is half of a wall of thickness 2L = 20 mm: the plane x = 0 is the mid plane (adiabatic, by symmetry), x = L = 10 mm is cooled by air at 20 C with h = 1620 W/(m2 K), so **Bi = hL/k = 1.00**. Initial temperature 200 C, end time 25 s (Fo = 1.01), 21 saved points. The time slider is moved to 20 %, 50 % and 100 % (5, 12.5 and 25 s); at each time two probes are placed (A on the mid plane, B on the cooled face) and their positions typed (the probes are cleared when the slider moves, so they are placed again at each time).

| mesh | cells | t (s) | centre T (C) | reference | error (K) | cooled face T (C) | reference | error (K) |
|---|---|---|---|---|---|---|---|---|
| coarse | 16,521 | 5 | 190.875 | 190.870 | +0.005 | 135.603 | 135.528 | +0.075 |
| coarse | 16,521 | 12.5 | 158.476 | 158.418 | +0.058 | 110.381 | 110.390 | -0.009 |
| coarse | 16,521 | 25 | 115.236 | 115.210 | +0.026 | 82.074 | 82.095 | -0.020 |
| medium | 60,431 | 5 | 190.877 | 190.870 | +0.007 | 135.551 | 135.528 | +0.023 |
| medium | 60,431 | 12.5 | 158.441 | 158.418 | +0.023 | 110.384 | 110.390 | -0.006 |
| medium | 60,431 | 25 | 115.220 | 115.210 | +0.010 | 82.085 | 82.095 | -0.009 |

The largest error, 0.075 K, is 0.04 % of the initial temperature difference (180 K); on the medium mesh it is 0.023 K (0.013 %). The heat leaving by convection at 25 s is 40.23 W (summary).

![results](img/heat_plate_cooling_medium_4_results.jpg) ![probes at 5 s](img/heat_plate_cooling_medium_5_probe_020.jpg) ![probes at 12.5 s](img/heat_plate_cooling_medium_5_probe_050.jpg) ![probes at 25 s](img/heat_plate_cooling_medium_5_probe_100.jpg)

The reference is the 60-term series evaluated at the same positions and times (`refs_thermal.plate_cooling`), not a chart read.

## 6. Summary, limits and what was found

| benchmark | reference | worst error over the meshes |
|---|---|---|
| wall, fixed temperatures: q and T(x) | Incropera 3.1 | 0.000 % |
| wall with convection: q, surface T | Incropera 3.1 | 0.000 %, 0.0000 K |
| fin, adiabatic and convective tip: q | Incropera Table 3.4 | -0.025 % (print rounding) |
| fin tip temperature | same | +0.03 K |
| plane wall cooling, Bi = 1, Fo up to 1: centre and face T | Incropera 5.5 | 0.075 K (0.04 % of the initial difference) |

**Limits.** (1) Two of the four benchmarks (the walls) have exactly linear solutions, so they test the wiring of conditions, not the discretisation; the fin and the transient wall test the discretisation, and both agree to a few hundredths of a kelvin. (2) The transient case was run on two meshes, not three; the time step is chosen by the solver, so the time-step error is part of the figures and was not separated. (3) Temperature-dependent conductivity, radiation, heat sources and contact resistance are not covered here. (4) The results are of the built-in solver only; the heat-conduction study has no CalculiX path. (5) The plate-cooling coarse run and the slab runs were made at slightly earlier commits of the same beta (recorded as `version.git` in each json); only the figures above were used.

**Behaviour of the window met while running (written down, not hidden; see `benchmarks/results/ui_findings_heat.md`).** A condition added after "Done picking" took the faces of the previous one (fixed with a test, `tests/test_qt_setup.py`); the Results summary shows "Heat in 0 W / Heat out 0 W" for a study with fixed temperatures only (the heat is listed per condition below); the probes are cleared when the time slider moves; the "Max" and "Min" labels take the click meant for a probe; heat flows have 3 to 4 significant digits; a small model in a large window needs an offset click.

## Notes on the driver

The driver (`benchmarks/ui/driver.py`, `helpers.py`) sends real mouse and key events to the window, with these disclosures: failed attempts are retried (a control found a moment before may be gone because the Setup panel rebuilds after every edit) and the failed attempt's line is dropped from the transcript, so a transcript lists each action once and not the number of attempts; `click_face` and `face_screen_point` read the faces' geometry from the engine to know where on the screen to click (the click is a mouse event at that pixel, checked with a pick ray); `held_faces` reads which faces each condition holds, to check that the clicks hit the intended faces; probe positions are typed into the probe boxes after the click. Nothing sets a study up through the engine. Paths in the transcripts are written relative to the repository or as `<temp>\name`.

<!-- images:start -->
## Image index
Every picture of this module, in the order of the steps of a run. The values in the captions are read from the run's json.

![heat_fin_adiabatic_coarse_1_geometry](img/heat_fin_adiabatic_coarse_1_geometry.jpg)  
`heat_fin_adiabatic_coarse_1_geometry.jpg`: fin, adiabatic tip, coarse mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_fin_adiabatic_coarse_2_setup](img/heat_fin_adiabatic_coarse_2_setup.jpg)  
`heat_fin_adiabatic_coarse_2_setup.jpg`: fin, adiabatic tip, coarse mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 4 face(s)); the condition cards with their typed numbers are in the panel.

![heat_fin_adiabatic_coarse_3_mesh](img/heat_fin_adiabatic_coarse_3_mesh.jpg)  
`heat_fin_adiabatic_coarse_3_mesh.jpg`: fin, adiabatic tip, coarse mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 789 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.45, mean 0.77, 0 poor cells).

![heat_fin_adiabatic_coarse_4_results](img/heat_fin_adiabatic_coarse_4_results.jpg)  
`heat_fin_adiabatic_coarse_4_results.jpg`: fin, adiabatic tip, coarse mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 5.551 W out, Fixed temperature: 5.551 W in), the numbers compared with the closed form.

![heat_fin_adiabatic_coarse_5_probe](img/heat_fin_adiabatic_coarse_5_probe.jpg)  
`heat_fin_adiabatic_coarse_5_probe.jpg`: fin, adiabatic tip, coarse mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 71.3156 °C at x = 50 mm.

![heat_fin_adiabatic_fine_1_geometry](img/heat_fin_adiabatic_fine_1_geometry.jpg)  
`heat_fin_adiabatic_fine_1_geometry.jpg`: fin, adiabatic tip, fine mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_fin_adiabatic_fine_2_setup](img/heat_fin_adiabatic_fine_2_setup.jpg)  
`heat_fin_adiabatic_fine_2_setup.jpg`: fin, adiabatic tip, fine mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 4 face(s)); the condition cards with their typed numbers are in the panel.

![heat_fin_adiabatic_fine_3_mesh](img/heat_fin_adiabatic_fine_3_mesh.jpg)  
`heat_fin_adiabatic_fine_3_mesh.jpg`: fin, adiabatic tip, fine mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 7,799 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.39, mean 0.78, 0 poor cells).

![heat_fin_adiabatic_fine_4_results](img/heat_fin_adiabatic_fine_4_results.jpg)  
`heat_fin_adiabatic_fine_4_results.jpg`: fin, adiabatic tip, fine mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 5.55 W out, Fixed temperature: 5.55 W in), the numbers compared with the closed form.

![heat_fin_adiabatic_fine_5_probe](img/heat_fin_adiabatic_fine_5_probe.jpg)  
`heat_fin_adiabatic_fine_5_probe.jpg`: fin, adiabatic tip, fine mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 71.3193 °C at x = 50 mm.

![heat_fin_adiabatic_medium_1_geometry](img/heat_fin_adiabatic_medium_1_geometry.jpg)  
`heat_fin_adiabatic_medium_1_geometry.jpg`: fin, adiabatic tip, medium mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_fin_adiabatic_medium_2_setup](img/heat_fin_adiabatic_medium_2_setup.jpg)  
`heat_fin_adiabatic_medium_2_setup.jpg`: fin, adiabatic tip, medium mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 4 face(s)); the condition cards with their typed numbers are in the panel.

![heat_fin_adiabatic_medium_3_mesh](img/heat_fin_adiabatic_medium_3_mesh.jpg)  
`heat_fin_adiabatic_medium_3_mesh.jpg`: fin, adiabatic tip, medium mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 2,789 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.45, mean 0.79, 0 poor cells).

![heat_fin_adiabatic_medium_4_results](img/heat_fin_adiabatic_medium_4_results.jpg)  
`heat_fin_adiabatic_medium_4_results.jpg`: fin, adiabatic tip, medium mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 5.55 W out, Fixed temperature: 5.55 W in), the numbers compared with the closed form.

![heat_fin_adiabatic_medium_5_probe](img/heat_fin_adiabatic_medium_5_probe.jpg)  
`heat_fin_adiabatic_medium_5_probe.jpg`: fin, adiabatic tip, medium mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 71.3162 °C at x = 50 mm.

![heat_fin_convective_coarse_1_geometry](img/heat_fin_convective_coarse_1_geometry.jpg)  
`heat_fin_convective_coarse_1_geometry.jpg`: fin, convective tip, coarse mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_fin_convective_coarse_2_setup](img/heat_fin_convective_coarse_2_setup.jpg)  
`heat_fin_convective_coarse_2_setup.jpg`: fin, convective tip, coarse mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 5 face(s)); the condition cards with their typed numbers are in the panel.

![heat_fin_convective_coarse_3_mesh](img/heat_fin_convective_coarse_3_mesh.jpg)  
`heat_fin_convective_coarse_3_mesh.jpg`: fin, convective tip, coarse mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 718 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.28, mean 0.75, 0 poor cells).

![heat_fin_convective_coarse_4_results](img/heat_fin_convective_coarse_4_results.jpg)  
`heat_fin_convective_coarse_4_results.jpg`: fin, convective tip, coarse mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 5.621 W out, Fixed temperature: 5.621 W in), the numbers compared with the closed form.

![heat_fin_convective_coarse_5_probe](img/heat_fin_convective_coarse_5_probe.jpg)  
`heat_fin_convective_coarse_5_probe.jpg`: fin, convective tip, coarse mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 70.3617 °C at x = 50 mm.

![heat_fin_convective_fine_1_geometry](img/heat_fin_convective_fine_1_geometry.jpg)  
`heat_fin_convective_fine_1_geometry.jpg`: fin, convective tip, fine mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_fin_convective_fine_2_setup](img/heat_fin_convective_fine_2_setup.jpg)  
`heat_fin_convective_fine_2_setup.jpg`: fin, convective tip, fine mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 5 face(s)); the condition cards with their typed numbers are in the panel.

![heat_fin_convective_fine_3_mesh](img/heat_fin_convective_fine_3_mesh.jpg)  
`heat_fin_convective_fine_3_mesh.jpg`: fin, convective tip, fine mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 7,723 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.38, mean 0.77, 0 poor cells).

![heat_fin_convective_fine_4_results](img/heat_fin_convective_fine_4_results.jpg)  
`heat_fin_convective_fine_4_results.jpg`: fin, convective tip, fine mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 5.62 W out, Fixed temperature: 5.62 W in), the numbers compared with the closed form.

![heat_fin_convective_fine_5_probe](img/heat_fin_convective_fine_5_probe.jpg)  
`heat_fin_convective_fine_5_probe.jpg`: fin, convective tip, fine mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 70.3705 °C at x = 50 mm.

![heat_fin_convective_medium_1_geometry](img/heat_fin_convective_medium_1_geometry.jpg)  
`heat_fin_convective_medium_1_geometry.jpg`: fin, convective tip, medium mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_fin_convective_medium_2_setup](img/heat_fin_convective_medium_2_setup.jpg)  
`heat_fin_convective_medium_2_setup.jpg`: fin, convective tip, medium mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 5 face(s)); the condition cards with their typed numbers are in the panel.

![heat_fin_convective_medium_3_mesh](img/heat_fin_convective_medium_3_mesh.jpg)  
`heat_fin_convective_medium_3_mesh.jpg`: fin, convective tip, medium mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 2,835 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.42, mean 0.78, 0 poor cells).

![heat_fin_convective_medium_4_results](img/heat_fin_convective_medium_4_results.jpg)  
`heat_fin_convective_medium_4_results.jpg`: fin, convective tip, medium mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 5.62 W out, Fixed temperature: 5.62 W in), the numbers compared with the closed form.

![heat_fin_convective_medium_5_probe](img/heat_fin_convective_medium_5_probe.jpg)  
`heat_fin_convective_medium_5_probe.jpg`: fin, convective tip, medium mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 70.3682 °C at x = 50 mm.

![heat_material_dialog](img/heat_material_dialog.jpg)  
`heat_material_dialog.jpg`: Materials dialog of the Setup step with the aluminium 2024-T6 values typed into Name, Density, Specific heat and Conductivity (k = 177 W/(m K)) before 'Add the material'.

![heat_plate_cooling_coarse_1_geometry](img/heat_plate_cooling_coarse_1_geometry.jpg)  
`heat_plate_cooling_coarse_1_geometry.jpg`: plane wall cooling (transient), coarse mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_plate_cooling_coarse_2_setup](img/heat_plate_cooling_coarse_2_setup.jpg)  
`heat_plate_cooling_coarse_2_setup.jpg`: plane wall cooling (transient), coarse mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Convection to air, 1 face(s)); the condition cards with their typed numbers are in the panel.

![heat_plate_cooling_coarse_3_mesh](img/heat_plate_cooling_coarse_3_mesh.jpg)  
`heat_plate_cooling_coarse_3_mesh.jpg`: plane wall cooling (transient), coarse mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 16,521 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.40, mean 0.82, 0 poor cells).

![heat_plate_cooling_coarse_4_results](img/heat_plate_cooling_coarse_4_results.jpg)  
`heat_plate_cooling_coarse_4_results.jpg`: plane wall cooling (transient), coarse mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 40.22 W out), the numbers compared with the closed form.

![heat_plate_cooling_coarse_5_probe_020](img/heat_plate_cooling_coarse_5_probe_020.jpg)  
`heat_plate_cooling_coarse_5_probe_020.jpg`: plane wall cooling (transient), coarse mesh. Results, Probe tab with the time slider at 20 % (Time 5 s  (5 of 21)). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. Values read: A = 190.875 C at x = 0 mm; B = 135.603 C at x = 10 mm.

![heat_plate_cooling_coarse_5_probe_050](img/heat_plate_cooling_coarse_5_probe_050.jpg)  
`heat_plate_cooling_coarse_5_probe_050.jpg`: plane wall cooling (transient), coarse mesh. Results, Probe tab with the time slider at 50 % (Time 12.5 s  (11 of 21)). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. Values read: A = 158.476 C at x = 0 mm; B = 110.381 C at x = 10 mm.

![heat_plate_cooling_coarse_5_probe_100](img/heat_plate_cooling_coarse_5_probe_100.jpg)  
`heat_plate_cooling_coarse_5_probe_100.jpg`: plane wall cooling (transient), coarse mesh. Results, Probe tab with the time slider at 100 % (Time 25 s  (21 of 21)). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. Values read: A = 115.236 C at x = 0 mm; B = 82.0743 C at x = 10 mm.

![heat_plate_cooling_medium_1_geometry](img/heat_plate_cooling_medium_1_geometry.jpg)  
`heat_plate_cooling_medium_1_geometry.jpg`: plane wall cooling (transient), medium mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_plate_cooling_medium_2_setup](img/heat_plate_cooling_medium_2_setup.jpg)  
`heat_plate_cooling_medium_2_setup.jpg`: plane wall cooling (transient), medium mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Convection to air, 1 face(s)); the condition cards with their typed numbers are in the panel.

![heat_plate_cooling_medium_3_mesh](img/heat_plate_cooling_medium_3_mesh.jpg)  
`heat_plate_cooling_medium_3_mesh.jpg`: plane wall cooling (transient), medium mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 60,431 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.39, mean 0.83, 0 poor cells).

![heat_plate_cooling_medium_4_results](img/heat_plate_cooling_medium_4_results.jpg)  
`heat_plate_cooling_medium_4_results.jpg`: plane wall cooling (transient), medium mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 40.23 W out), the numbers compared with the closed form.

![heat_plate_cooling_medium_5_probe_020](img/heat_plate_cooling_medium_5_probe_020.jpg)  
`heat_plate_cooling_medium_5_probe_020.jpg`: plane wall cooling (transient), medium mesh. Results, Probe tab with the time slider at 20 % (Time 5 s  (5 of 21)). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. Values read: A = 190.877 C at x = 0 mm; B = 135.551 C at x = 10 mm.

![heat_plate_cooling_medium_5_probe_050](img/heat_plate_cooling_medium_5_probe_050.jpg)  
`heat_plate_cooling_medium_5_probe_050.jpg`: plane wall cooling (transient), medium mesh. Results, Probe tab with the time slider at 50 % (Time 12.5 s  (11 of 21)). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. Values read: A = 158.441 C at x = 0 mm; B = 110.384 C at x = 10 mm.

![heat_plate_cooling_medium_5_probe_100](img/heat_plate_cooling_medium_5_probe_100.jpg)  
`heat_plate_cooling_medium_5_probe_100.jpg`: plane wall cooling (transient), medium mesh. Results, Probe tab with the time slider at 100 % (Time 25 s  (21 of 21)). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. Values read: A = 115.22 C at x = 0 mm; B = 82.0853 C at x = 10 mm.

![heat_slab_conv_coarse_1_geometry](img/heat_slab_conv_coarse_1_geometry.jpg)  
`heat_slab_conv_coarse_1_geometry.jpg`: wall with convection on one end, coarse mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_slab_conv_coarse_2_setup](img/heat_slab_conv_coarse_2_setup.jpg)  
`heat_slab_conv_coarse_2_setup.jpg`: wall with convection on one end, coarse mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 1 face(s)); the condition cards with their typed numbers are in the panel.

![heat_slab_conv_coarse_3_mesh](img/heat_slab_conv_coarse_3_mesh.jpg)  
`heat_slab_conv_coarse_3_mesh.jpg`: wall with convection on one end, coarse mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 2,188 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.40, mean 0.76, 0 poor cells).

![heat_slab_conv_coarse_4_results](img/heat_slab_conv_coarse_4_results.jpg)  
`heat_slab_conv_coarse_4_results.jpg`: wall with convection on one end, coarse mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 7.2 W out, Fixed temperature: 7.2 W in), the numbers compared with the closed form.

![heat_slab_conv_coarse_5_probe](img/heat_slab_conv_coarse_5_probe.jpg)  
`heat_slab_conv_coarse_5_probe.jpg`: wall with convection on one end, coarse mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 90 °C at x = 25 mm; B = 70 °C at x = 75 mm; C = 60 °C at x = 100 mm.

![heat_slab_conv_fine_1_geometry](img/heat_slab_conv_fine_1_geometry.jpg)  
`heat_slab_conv_fine_1_geometry.jpg`: wall with convection on one end, fine mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_slab_conv_fine_2_setup](img/heat_slab_conv_fine_2_setup.jpg)  
`heat_slab_conv_fine_2_setup.jpg`: wall with convection on one end, fine mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Convection to air, 1 face(s)); the condition cards with their typed numbers are in the panel.

![heat_slab_conv_fine_3_mesh](img/heat_slab_conv_fine_3_mesh.jpg)  
`heat_slab_conv_fine_3_mesh.jpg`: wall with convection on one end, fine mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 23,546 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.38, mean 0.81, 0 poor cells).

![heat_slab_conv_fine_4_results](img/heat_slab_conv_fine_4_results.jpg)  
`heat_slab_conv_fine_4_results.jpg`: wall with convection on one end, fine mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Convection to air: 7.2 W out, Fixed temperature: 7.2 W in), the numbers compared with the closed form.

![heat_slab_conv_fine_5_probe](img/heat_slab_conv_fine_5_probe.jpg)  
`heat_slab_conv_fine_5_probe.jpg`: wall with convection on one end, fine mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 90 °C at x = 25 mm; B = 70 °C at x = 75 mm; C = 60 °C at x = 100 mm.

![heat_slab_fixed_coarse_1_geometry](img/heat_slab_fixed_coarse_1_geometry.jpg)  
`heat_slab_fixed_coarse_1_geometry.jpg`: wall, both ends at a fixed temperature, coarse mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_slab_fixed_coarse_2_setup](img/heat_slab_fixed_coarse_2_setup.jpg)  
`heat_slab_fixed_coarse_2_setup.jpg`: wall, both ends at a fixed temperature, coarse mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Fixed temperature 2, 1 face(s)); the condition cards with their typed numbers are in the panel.

![heat_slab_fixed_coarse_3_mesh](img/heat_slab_fixed_coarse_3_mesh.jpg)  
`heat_slab_fixed_coarse_3_mesh.jpg`: wall, both ends at a fixed temperature, coarse mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 2,217 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.29, mean 0.76, 0 poor cells).

![heat_slab_fixed_coarse_4_results](img/heat_slab_fixed_coarse_4_results.jpg)  
`heat_slab_fixed_coarse_4_results.jpg`: wall, both ends at a fixed temperature, coarse mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Fixed temperature: 53.44 W in, Fixed temperature 2: 53.44 W out), the numbers compared with the closed form.

![heat_slab_fixed_coarse_5_probe](img/heat_slab_fixed_coarse_5_probe.jpg)  
`heat_slab_fixed_coarse_5_probe.jpg`: wall, both ends at a fixed temperature, coarse mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 80 °C at x = 25 mm; B = 60 °C at x = 50 mm; C = 40 °C at x = 75 mm.

![heat_slab_fixed_fine_1_geometry](img/heat_slab_fixed_fine_1_geometry.jpg)  
`heat_slab_fixed_fine_1_geometry.jpg`: wall, both ends at a fixed temperature, fine mesh. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet.

![heat_slab_fixed_fine_2_setup](img/heat_slab_fixed_fine_2_setup.jpg)  
`heat_slab_fixed_fine_2_setup.jpg`: wall, both ends at a fixed temperature, fine mesh. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline (Fixed temperature, 1 face(s); Fixed temperature 2, 1 face(s)); the condition cards with their typed numbers are in the panel.

![heat_slab_fixed_fine_3_mesh](img/heat_slab_fixed_fine_3_mesh.jpg)  
`heat_slab_fixed_fine_3_mesh.jpg`: wall, both ends at a fixed temperature, fine mesh. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - 23,605 cells' in the outline. From the run's json, not visible here: the size line and the quality summary (min 0.40, mean 0.82, 0 poor cells).

![heat_slab_fixed_fine_4_results](img/heat_slab_fixed_fine_4_results.jpg)  
`heat_slab_fixed_fine_4_results.jpg`: wall, both ends at a fixed temperature, fine mesh. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat (Fixed temperature: 53.44 W in, Fixed temperature 2: 53.44 W out), the numbers compared with the closed form.

![heat_slab_fixed_fine_5_probe](img/heat_slab_fixed_fine_5_probe.jpg)  
`heat_slab_fixed_fine_5_probe.jpg`: wall, both ends at a fixed temperature, fine mesh. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): A = 80 °C at x = 25 mm; B = 60 °C at x = 50 mm; C = 40 °C at x = 75 mm.

<!-- images:end -->
