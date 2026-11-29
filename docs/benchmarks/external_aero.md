# Literature benchmark: external aerodynamics

Run on version 0.4.0b5 plus the fix of section 5 (2026-11-29), **only through the window**: real mouse clicks and typed text (see `benchmarks/ui/driver.py`; nothing calls the engine or the control layer to set
anything up). Rerun: `python benchmarks/ui/run_external_aero.py plate` and `... cylinder --re 40,20` (a display with OpenGL and OpenFOAM are needed; about 15 and 45 minutes; the script takes
`C:\Github\simwb_solver.lock` around each solve). The numbers are in `benchmarks/results/ui_external_aero.json`, the numbered actions in `docs/benchmarks/transcripts/aero_plate.txt` and
`aero_cylinder.txt`, the STEP files are written by `benchmarks/ui/cad_make_aero.py` and imported through File > Import 3D model (the native file window is answered with Win32 messages; everything else is Qt events).

Reading numbers: the Summary cards of the Results step show the drag force with 3 digits and the drag coefficient with 3 decimals. The split of the drag into friction and pressure is not on a card, so the
script reads the project's own summary (read only, after the run) for it; both are written in the tables. Air as the program has it: density 1.204 kg/m3, viscosity 1.825e-5 Pa s (nu = 1.516e-5 m2/s).

Summary:

| case | reference | measured, finest mesh | error |
|---|---|---|---|
| laminar flat plate, Re_L = 1.98e5, mean friction coefficient | Cf = 1.328 / sqrt(Re_L) = 0.002985 (Blasius) | 0.003087 (friction force only) | +3.4 % (coarse mesh: -2.5 %) |
| same, drag card (friction + pressure on the wedge ends) | 0.002985 | 0.003208 | +7.5 % (coarse: +2.0 %) |
| circular cylinder, steady Re = 40 | Cd = 1.522 (Dennis and Chang 1970) | 1.639 | +7.7 % |
| circular cylinder, steady Re = 20 | Cd = 2.045 (Dennis and Chang 1970) | 2.187 | +6.9 % |
| NACA 0012 at low angle of attack | Abbott and von Doenhoff; Ladson | **not run**, see section 3 | |

The agreement is loose: a few percent for the plate (and not improving with the finer mesh), a consistent 7 % high for the cylinder. Section 4 says what is known about why and what is not.

## 1. Laminar flat plate: Blasius friction

**Reference.** Mean skin-friction coefficient of a flat plate of length L in laminar flow, `Cf = 1.328 / sqrt(Re_L)` (Blasius 1908; H. Schlichting and K. Gersten, *Boundary-Layer Theory*, laminar plate), with the
friction force on both faces `F = Cf * q * 2 L B`. Plate: L = 1 m, B = 0.5 m, a 4 mm thick sharp plate (wedges of half-angle 2.3 degrees at both ends, so the leading edge is sharp and the law applies), air at 3 m/s:
Re_L = 1.979e5, q = 5.418 Pa, `Cf` = 0.0029853, friction force 0.016174 N. The plate has a finite width of 0.5 m, so the side edges and the pressure drag of the wedges are not in the law.

**Steps a person takes (from `transcripts/aero_plate.txt`).** New study **External aerodynamics**; File > Import the STEP; Geometry (the air box is shown with *Air box* and *Show all*); Setup: *Flow model* = laminar, *Flow speed* = 3, *Max iterations* 1500;
Mesh: preset button, *Smart sizing* off, *Wall layers*: 12 layers growing by 1.2, *Edge refinement*: *Refine sharp edges*, factor 6; *Advanced sizes*: *Show the planned cell sizes*; *Memory budget*: MB, 6000;
*Generate mesh*; cut through the mesh coloured by cell size and by quality; *Make the layers* view; Solve > *Run the simulation*; Results > Summary: drag card, wall layers and y+ block, *Show y+ on the walls*.

| mesh | cells | wall layers made | Cf from friction force | error | Cf from drag card (friction + wedge pressure) | error | y+ mean / 95 % below | solve |
|---|---|---|---|---|---|---|---|---|
| coarse | 101,324 | 8.16 of 12 (83 % of planned thickness) | 0.0029114 | -2.47 % | 0.0030450 (drag 0.0165 N) | +2.0 % | 2 / 8 | 70 s, 510 iterations |
| medium | 170,064 | 5.88 of 12 (70 %) | 0.0030866 | +3.39 % | 0.0032084 (drag 0.0174 N) | +7.5 % | 3 / 11 | 97 s, 510 iterations |

Both runs stopped by the app's stopping rule ("Stop when forces settle", default 0.2 %), flagged converged by it, residuals not below their targets. The friction error changes sign between the meshes, so it is not
converging from one side: it is within about 3.5 % either way. Earlier runs of the same coarse settings (same script, mesh rebuilt each time) gave -3.2 %, -2.2 %, -1.8 % and -2.5 % and the medium mesh +3.0 % and +3.4 %, so the
scatter of the rebuilt mesh alone is about 1.5 %. The finer mesh lost more of its wall layers (5.9 of 12), which fits with it reading high; that link is not proven.

Pictures (each is a window picture; read the step tab and the panel on the left):

![Geometry step: the flat plate imported from the STEP file, 14 faces and one body, with the move and turn gizmo around it and the Edges box ticked.](img/aero_plate_1_geometry.jpg)

![Geometry step with the Air box switch on and Show all pressed: the translucent air volume, 25 m by 16 m by 16 m with the default spans, around the 1 m plate seen as a thin line in the middle.](img/aero_plate_1b_air_volume.jpg)

![Setup step: the outline lists the plate, Air as the material and the default conditions; the labels on the air box say Free stream in 3 m/s, Free stream out and Far field.](img/aero_plate_2_setup.jpg)

![Mesh step, coarse: Show the planned cell sizes is ticked and the plate is coloured by its planned cell size before any mesh exists; the line of words in the panel gives walls 25 mm, sharp edges 4.17 mm, far away 2.08 m.](img/aero_plate_coarse_3a_size_preview.jpg)

![Mesh step, coarse: the Memory budget set to MB 6000 and the estimate under it, about 140,000 cells and 870 MB, with the line that the mesh fits the budget (the real mesh had 101,324 cells).](img/aero_plate_coarse_3b_budget.jpg)

![Mesh step, coarse, after Generate mesh (101,324 cells): a cut through the mesh at y = 0 coloured by cell size, with the histogram of the cell sizes under the cut buttons; the cells are smallest at the plate and grow outward.](img/aero_plate_coarse_4_mesh_cut_size.jpg)

![Mesh step, coarse: the wall layers drawn on the plate (Show the layers in the 3D view); the layer summary reads 12 layers growing by 1.2, first layer 0.369 mm, with a warning that only 4 layers fit across the 4 mm thickness.](img/aero_plate_coarse_4c_layers.jpg)

![Results step, coarse: Summary tab with the drag card 0.0165 N and the line of coefficients, Cd 1.52 on the projected frontal area of 20 cm2 (the Cd card is based on the frontal area of the 4 mm edge, not on the wetted area).](img/aero_plate_5_results_coarse.jpg)

![Results step, coarse: Wall layers and y+ block: 91 % of the wall has y+ below 5, layers 8.16 of 12, y+ mean 2, highest 20; Show y+ on the walls was pressed.](img/aero_plate_6_yplus_coarse.jpg)

![Mesh step, medium: the planned cell sizes drawn before meshing; walls 15.6 mm, sharp edges 2.6 mm, finer than the coarse picture.](img/aero_plate_medium_3a_size_preview.jpg)

![Mesh step, medium (170,064 cells): the cut through the mesh coloured by cell size; compare with the coarse cut, the cells at the plate are smaller.](img/aero_plate_medium_4_mesh_cut_size.jpg)

![Mesh step, medium: the layers drawn on the plate; the layer table says 5.88 of 12 layers were kept on average, fewer than on the coarse mesh.](img/aero_plate_medium_4c_layers.jpg)

![Results step, medium: Summary tab with the drag card 0.0174 N; the drag is 7.5 % above Blasius when divided by q times the wetted area 1 m2 (friction alone 3.4 % above).](img/aero_plate_5_results_medium.jpg)

![Results step, medium: Wall layers and y+ block: only 78 % of the wall has y+ below 5 (the program warns that a laminar run wants the first cell inside the viscous sub-layer), y+ highest 23.](img/aero_plate_6_yplus_medium.jpg)

## 2. Circular cylinder, steady flow at Re = 20 and 40

**Reference.** Drag coefficient of a circular cylinder in steady laminar flow, `Cd = D / (q d)` with the total drag per length: Dennis and Chang, J. Fluid Mech. 42 (1970) 471: Cd = 2.045 at Re = 20 and 1.522 at
Re = 40 (numerical, unbounded flow). Wind and water tunnel measurements (Tritton, J. Fluid Mech. 6 (1959) 547) lie about 2 to 5 % above these (about 1.5 to 1.6 at Re = 40). Re = U d / nu with d = 10 mm: U = 0.03032 m/s
(Re = 20) and 0.06064 m/s (Re = 40). The program can only mesh a body inside an air box that encloses it, so "two-dimensional" is made as follows: a cylinder 100 mm long (10 d) in an air box 105 mm wide (the box
must leave 2 % of the largest size on each side); the two side faces of the box and the two end faces of the cylinder get the condition **Slip wall (frictionless)** (so there is no friction on them and the 2.5 mm gap
between the cylinder end and the wall carries no flow); the other box faces are the free stream: 20 d upstream, 40 d downstream, 20 d to each side (blockage 1/40 = 2.5 %). Drag area = d times 100 mm.

**Steps (from `transcripts/aero_cylinder.txt`).** New External aerodynamics study; import the cylinder; Geometry: type the six box sizes in the boxes of *Air volume*, **Apply**, *Air box* and *Show all*; Setup: *Flow model* laminar, *Flow speed*, *Free-stream turbulence* 0.1;
click the two side faces of the box (Ctrl for the second) and choose *Slip wall (frictionless)* in the *Add boundary condition* box; hide the air box and click the two end faces of the cylinder and do the same; Mesh: preset, *Smart sizing* on,
*Show the planned cell sizes*, *Memory budget* MB 5000; Generate; cut; Solve; Results: Summary cards, y+ block, Display > Velocity.

| Re | mesh | cells | wall / near-field size | Cd from the card | Cd from the force | reference | error | pressure share of the drag | solve |
|---|---|---|---|---|---|---|---|---|---|
| 40 | quick | 586,114 | 0.25 / 0.75 mm | 1.640 | 1.6372 | 1.522 | +7.6 % | 63 % | 233 s |
| 40 | medium (budget coarsened the bulk) | 534,319 | 0.214 / 0.98 mm | 1.642 | 1.6393 | 1.522 | +7.7 % | 63 % | 194 s |
| 20 | quick | 586,117 | 0.25 / 0.75 mm | 2.190 | 2.1863 | 2.045 | +6.9 % | 58 % | 205 s |
| 20 | medium | 550,038 | 0.211 / 0.99 mm | 2.191 | 2.1871 | 2.045 | +6.9 % | 58 % | 198 s |

**These two meshes are not a convergence study.** Both are about half a million cells because the 105 mm span of the slab sets the cell count: the "medium" preset asked for about 1.2 million cells, the memory budget (5000 MB) coarsened
the far field, near field and wake until it fit (the panel says so: far field 50 to 85.9 mm, near field 0.637 to 0.979 mm, wake 1.06 to 1.63 mm, growth 1.2 to 1.3) and only the wall cells (0.25 to 0.214 mm) got finer.
Cd differs by 0.1 % between them. What the table shows is that Cd does not depend on the wall resolution in this range; it does not show a discretisation error.

Pictures:

![Geometry step (Re 40): the cylinder, shown tiny at the middle, inside the translucent air box 600 mm by 105 mm by 400 mm that was typed into the Air volume boxes and applied.](img/aero_cylinder_re40_1_geometry_air.jpg)

![Setup step (Re 40): the conditions list shows two Slip wall (frictionless) cards of 2 faces each; the labels on the box read Air 0.06064 m/s, Free stream in and out, and Slip wall.](img/aero_cylinder_re40_2_setup.jpg)

![Mesh step (Re 40, quick): the planned cell sizes before meshing; walls 0.25 mm, near the body 0.75 mm, far away 50 mm, growing by 1.3 (the estimate said about 1.1 million cells, the mesh had 586,114).](img/aero_cylinder_re40_quick_3a_size_preview.jpg)

![Mesh step (Re 40, quick): the memory budget of 5000 MB is on; the estimate is 4.1 GB and the program says the mesh fits the budget, so nothing was coarsened.](img/aero_cylinder_re40_quick_3b_budget.jpg)

![Mesh step (Re 40, medium, 534,319 cells): a cut through the mesh coloured by cell size with its histogram; the report cards in the panel say good quality with no poor cells.](img/aero_cylinder_re40_medium_4_mesh_cut_size.jpg)

![Results step (Re 40, medium): Summary tab, drag card 3.63e-06 N and the Cd 1.642 line on the projected frontal area of 10 cm2, converged after 505 iterations.](img/aero_cylinder_re40_5_results_medium.jpg)

![Results step (Re 40, medium): wall block: 100 % of the wall has y+ below 5 on every patch (y+ mean 0.08); no wall layers were made, the first cell is the surface cell, 0.21 mm.](img/aero_cylinder_re40_6_yplus_medium.jpg)

![Results step (Re 40, medium): Display tab with Velocity coloured on the section, 0 to 0.07 m/s; the wake behind the cylinder (blue and green, flow going from right to left) is the slow region downstream of it.](img/aero_cylinder_re40_7_velocity_medium.jpg)

![Geometry step (Re 20): the same air box and cylinder as Re 40, in a new study named Cylinder Re 20.](img/aero_cylinder_re20_1_geometry_air.jpg)

![Setup step (Re 20): the two slip wall conditions and the flow speed 0.03032 m/s on the box labels.](img/aero_cylinder_re20_2_setup.jpg)

![Mesh step (Re 20, quick): the planned cell sizes before meshing; same sizes as Re 40 because they follow the geometry, not the speed.](img/aero_cylinder_re20_quick_3a_size_preview.jpg)

![Mesh step (Re 20, quick): the memory budget panel with the estimate of 4.1 GB and the line that the mesh fits the budget of 4.9 GB.](img/aero_cylinder_re20_quick_3b_budget.jpg)

![Mesh step (Re 20, medium, 550,038 cells): the cut through the mesh coloured by cell size with its histogram.](img/aero_cylinder_re20_medium_4_mesh_cut_size.jpg)

![Results step (Re 20, medium): Summary tab, drag card 1.21e-06 N and Cd 2.191 on the projected frontal area.](img/aero_cylinder_re20_5_results_medium.jpg)

![Results step (Re 20, medium): wall block, 100 % of the wall below y+ 5, y+ mean 0.05.](img/aero_cylinder_re20_6_yplus_medium.jpg)

![Results step (Re 20, medium): Display tab, Velocity on the section; the colour scale is 0 to about 0.035 m/s (half the Re 40 speed), with the slow wake behind the cylinder.](img/aero_cylinder_re20_7_velocity_medium.jpg)

Strouhal number (Re = 100): **not attempted**; it needs the transient solver with vortex shedding on a mesh of this size (half a million cells), many hours here.

## 3. NACA 0012 at low angle of attack: not run

Not run, for three reasons that are results of this work. (1) The published data (Abbott and von Doenhoff 1959; Ladson, NASA TM-4074) are at chord Reynolds numbers 3e6 and up; with the program's limit of 100 m/s that needs a 1 m chord and
an air box with the wall layers of a turbulent boundary layer, and a "two-dimensional" slice as in section 2 would be a few hundred thousand cells at least; the cylinder slice already needs 0.5 million cells and 4 GB of memory. (2) The wall layers could
not be used on the slab models: the cylinder with Smart sizing and 10 layers made a mesh that passed `checkMesh` and then killed `simpleFoam` in the first iteration (twice parallel, once serial, 12 minutes); without layers it ran. The cause was not found
(the log has no message, the exit code is 3). Without layers the first cell would be far from the wall for a Reynolds number of 3e6. (3) The time left. The STEP file (`naca0012_c1000_span50.step`) and the plan (angle of attack typed as a negative pitch angle) are in the repository,
nothing more.

## 4. What is unproven, what is loose

- **Cylinder 7 % high at both Reynolds numbers, independent of the mesh.** Probably the blockage (2.5 %) and the finite distance of the far field (20 d upstream, 20 d sideways, 40 d downstream) with the free-stream condition; confined cylinders at Re = 40 read several percent high.
  Not tested: a larger air box was not run (the cell count grows with it). Also not tested: the steady solver's slow pseudo-time convergence (the app stopped at 501 to 505 iterations by its stopping rule, residuals above the targets).
- **Plate: scatter of 1.5 % between rebuilds of the same mesh, error between -3.5 % and +3.4 %, and the finer mesh is not better.** The layer step keeps fewer layers on the finer mesh (5.9 of 12). The 12 layers were typed; the 12-layer data of the mesh benchmarks of 2026-11-27 (-5.7 % to -3.7 %) were of the same kind.
  The drag-card number includes the pressure drag of the wedge ends (4 %), the Blasius law does not: use the friction figure.
- **The y+ view**: "Show y+ on the walls" changes the colouring of the walls in the 3D view, but at the picture scale the wall is a thin line; the bars in the panel are the readable result.
- **Estimate against the real mesh** (the new estimate line and the memory budget): the estimate was 140,000 cells for the coarse plate (real 101,324, +38 %), 240,000 for the medium plate (real 170,064, +41 %), 1.1 million for the quick cylinder (real 586,114, +88 %); the memory use of the runs was not measured against the estimate.
  The cell estimate is an upper range here, not a prediction. The budget did what it says (coarsened the bulk to fit 4.9 GB) and kept the wall sizes.
- **One mesh per size, each solve once**: the scatter between rebuilt meshes was measured only on the plate.

## 5. Product defects found

1. **Fixed (commit "External aero: a body without rotors in a slow stream (< 1 m/s) ...", test `tests/test_aero_low_speed.py`).** Below 1 m/s the case writer used the open boundary at ambient total pressure
   meant for a hovering rotor craft, even with no rotor: nothing drove the flow, the stream decayed in the air box and the cylinder's drag came out 60 times too small (Cd 0.024 instead of 1.6) with the run flagged converged and no warning. The fix keeps the hover boundary only when there are rotors.
2. **Not fixed, cause unknown:** a mesh with Smart sizing and wall layers on the cylinder slab makes `simpleFoam` exit in the first iteration (see section 3). The app reports only "OpenFOAM run failed".
3. **Not fixed:** the air box must enclose the part by 2 % of its largest size, so a true two-dimensional (span-wise periodic or fully spanning) body cannot be set up; the slip-wall slice of section 2 is the workaround.
4. Driver: a check box only takes a click on its box or its text, not on the empty width to the right; `benchmarks/ui/driver.py` now clicks on the box (a limit of the driver, not of the program).

## 6. Mesh features used through the window

Size preview (*Show the planned cell sizes*), edge refinement (*Refine sharp edges*, plate), wall layers (plate), memory budget (*MB*), the cut with the cell-size histogram, the quality verdict, the mesh report (*Mesh report (HTML)* through the save window, 212 to 300 KB; saved to the temporary folder, not kept in the repository),
the wall layers and y+ block with *Show y+ on the walls*. Not exercised: the quality histogram picture (the quality view is reached by *Quality* in the colour buttons; its picture was not kept), the NACA case.
