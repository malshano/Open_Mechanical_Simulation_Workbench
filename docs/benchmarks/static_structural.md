# Literature benchmark: static structural

Run on version 0.4.0b5 (2026-11-28), **only through the window**: real mouse clicks and typed text (see `benchmarks/ui/driver.py`; nothing calls the engine or the control layer).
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
| `delta` Euler-Bernoulli | 1.5238 mm | 0.12343 mm |
| shear part | 0.0030 mm | 0.00267 mm |
| `delta` Timoshenko (reference used) | **1.5268 mm** | **0.12610 mm** |
| root bending stress `6PL/(bh^2)` | 120.0 MPa | 108.0 MPa |

**Setup (the person's steps, from the transcript of the slender case).** Fixed support on the root face, the force on the tip face (-100 N in z), steel typed in:

```text
1. Start the Simulation Workbench window
2. click 'New study… (home.new.static_structural)'
3. type Cantilever slender into 'Name (newstudy.name)'
4. click 'Create study (newstudy.create)'
5. (the file dialog opens) type the path <repository>\benchmarks\ui\cad\cantilever_slender.step into the 'File name' box and press Open
6. click the menu 'File'
7. click the menu item 'Import 3D model'
8. click '✦ Claude (chrome.claude)'
9. click the menu 'View'
10. press Escape
11. click 'Iso (viewbar.iso)'
12. click the step tab 'Setup'
13. choose '＋ Add a material…' in the box '1 (setup.material.1)'
14. type Structural steel 210 GPa into 'Name (materials.dialog.name)'
15. type 7850.0 into 'Density [kg/m³] (materials.dialog.rho)'
16. type 490.0 into 'Specific heat [J/(kg·K)] (materials.dialog.cp)'
17. type 45.0 into 'Thermal conductivity [W/(m·K)] (materials.dialog.k)'
18. type 210.0 into 'Young's modulus [GPa] (materials.dialog.E)'
19. type 0.3 into 'Poisson's ratio [-] (materials.dialog.nu)'
20. type 250.0 into 'Yield strength (optional) [MPa] (materials.dialog.Sy)'
21. click 'Add the material (materials.dialog.ok)'
22. click the view button 'Iso' to turn the model
23. click the view button 'X' to turn the model
24. click the view button 'X' to turn the model
25. click the root face (x = 0) in the 3D view
26. choose 'Fixed support' in the box 'Add (setup.bc.add)'
27. click the view button 'Iso' to turn the model
28. click the tip face in the 3D view
29. choose 'Force' in the box 'Add (setup.bc.add)'
30. type -100.0 into 'Force z [N] (setup.bc.1.param.fz_N)'
31. click 'Iso (viewbar.iso)'
32. click the step tab 'Mesh'
33. click 'Advanced sizes and defeaturing (mesh.sizes.toggle)'
34. type 5.0 into 'Size max (mesh.size_max)'
35. click 'Generate mesh (mesh.generate)'
36. click the step tab 'Solve'
37. click 'Run the simulation (solve.run)'
38. click the step tab 'Results'
39. click 'Summary (results.tab.summary)'
40. click 'Display (results.tab.display)'
41. click 'Show the deformation (results.deform)' to turn it off
42. click 'Label the highest and lowest values (results.minmax)' to turn it off
43. click 'Probe (results.tab.probe)'
44. click '⌖ Probe: off. Click to start probing (results.probe)'
45. click 'Z (viewbar.z)'
46. click the result in the 3D view at screen (374, 183)
47. click 'Probe (results.tab.probe)'
48. click the cross of an old probe point to remove it
49. click 'Z (viewbar.z)'
50. click the result in the 3D view at screen (626, 183)
51. click 'Probe (results.tab.probe)'
52. click the cross of an old probe point to remove it
53. click 'Z (viewbar.z)'
54. click the result in the 3D view at screen (536, 183)
55. click 'Probe (results.tab.probe)'
56. click the cross of an old probe point to remove it
57. click 'Z (viewbar.z)'
58. click the result in the 3D view at screen (453, 183)
```

Pictures: ![geometry](img/static_cantilever_slender_1_geometry.jpg) ![setup](img/static_cantilever_slender_2_setup.jpg)
![mesh](img/static_cantilever_slender_3_mesh.jpg) ![von Mises stress, deformed](img/static_cantilever_slender_4_results_2.1mm.jpg)
![probe](img/static_cantilever_slender_5_probe_2.1mm.jpg)

**Mesh refinement.** The largest cell size is typed into Mesh > Advanced sizes; each row is a new mesh and a new solve. (The built-in solver stops at 400,000 unknowns, which is a mesh of roughly 90,000 cells here.) The tip deflection is the *Max deformation* card of the Results summary.

| max cell size | cells | tip deflection (mm) | vs Euler-Bernoulli | vs Timoshenko |
|---|---|---|---|---|
| 5 mm | 8,270 | 1.5222 | -0.11 % | -0.30 % |
| 3.5 mm | 19,705 | 1.5224 | -0.09 % | -0.29 % |
| 2.5 mm | 43,384 | 1.5225 | -0.09 % | -0.28 % |
| 2.1 mm | 67,586 | 1.5226 | -0.08 % | -0.27 % |

**Bending stress.** Probe points are put on a face of the bar (the one the Z view button shows) by clicking the picture at the station; the point's own X box then says where it really
landed (within a pixel or two), and the reference is evaluated at that X. Von Mises equals the bending stress at the surface fibre of a beam.

| max cell size | x = 10.0 mm: probe / reference (error) | x = 50.0 mm: probe / reference (error) | x = 100.0 mm: probe / reference (error) | x = 150.0 mm: probe / reference (error) |
|---|---|---|---|---|
| 5 mm | 114.27 / 113.99 (+0.24 %) | 90.39 / 90.54 (-0.17 %) | 60.43 / 60.16 (+0.45 %) | 31.13 / 31.46 (-1.04 %) |
| 3.5 mm | 114.27 / 113.99 (+0.24 %) | 90.38 / 90.54 (-0.18 %) | 60.43 / 60.16 (+0.45 %) | 31.13 / 31.46 (-1.05 %) |
| 2.5 mm | 114.27 / 113.99 (+0.25 %) | 90.38 / 90.54 (-0.17 %) | 60.43 / 60.16 (+0.45 %) | 31.12 / 31.46 (-1.08 %) |
| 2.1 mm | 114.26 / 113.99 (+0.24 %) | 90.39 / 90.54 (-0.17 %) | 60.42 / 60.16 (+0.44 %) | 31.12 / 31.46 (-1.08 %) |

**The peak stress is not a good measure at a clamped end.** The *Max von Mises* card (nodal peak, at the root) is 117, 132, 146, 158 MPa on the four meshes against
the beam value of 120 MPa: it rises with refinement. This is real elasticity, not the beam-theory value: a fixed face stops the section from contracting sideways (Poisson), which
puts a stress singularity at the root edges that a finer mesh resolves better and better. That is why the comparison above is made on the probes away from the root and on the deflection.

**Result (slender).** Tip deflection within 0.27 % of the Timoshenko value on the finest mesh (0.08 % of Euler-Bernoulli); bending stress at the four stations
within 1.1 %. The deflection is a little *below* the beam value on every mesh and stays there: a 3D model with a fully clamped root is
stiffer than a beam (the root cannot warp), which is the right sign and size for L/h = 20.

### Stocky beam (shear matters)

| max cell size | cells | tip deflection (mm) | vs Euler-Bernoulli | vs Timoshenko | max von Mises (root peak) |
|---|---|---|---|---|---|
| 5 mm | 2,542 | 0.1255 | +1.68 % | -0.48 % | 106 MPa |
| 3.5 mm | 6,497 | 0.1256 | +1.76 % | -0.40 % | 120 MPa |
| 2.5 mm | 14,100 | 0.1256 | +1.76 % | -0.40 % | 133 MPa |
| 2.1 mm | 22,521 | 0.1257 | +1.84 % | -0.32 % | 144 MPa |

Stress at the probe stations (probe / reference, error): x = 3.0 mm: 97.3/102.7 (-5.31 %); x = 15.0 mm: 81.6/82.0 (-0.53 %); x = 30.0 mm: 54.9/54.1 (+1.47 %); x = 45.0 mm: 28.8/29.8 (-3.41 %) (finest mesh).

For L/h = 6 the Euler-Bernoulli value is 1.8 % too low as a prediction of the 3D model, and the Timoshenko value is 0.32 % off: the shear correction is what the finite-element result
needs. The stations next to the root (x = 3 mm) and next to the tip (x = 45 mm) are 3 to 5 % off beam theory, as expected within about one beam depth of a clamp and of a load
face (Saint-Venant); the middle stations are within 1.5 %.

![stocky geometry](img/static_cantilever_stocky_1_geometry.jpg) ![stocky stress](img/static_cantilever_stocky_4_results_2.1mm.jpg)

## 2. Plate with a central circular hole in tension: stress concentration factor

**Reference.** `Kt = 3.000 - 3.140 (d/w) + 3.667 (d/w)^2 - 1.527 (d/w)^3`, with `Kt = sigma_max / sigma_nom` and `sigma_nom = P / ((w - d) t)` the stress on the net section (finite-width plate in
tension, plane stress). W. D. Pilkey and D. F. Pilkey, *Peterson's Stress Concentration Factors*, 3rd ed., chart 4.1 (and Roark Table 17.1 case 4). The infinite-plate value is 3.0.
For d/w = 0.2: **Kt = 2.5065**, so with `sigma_nom` = 50 MPa the peak is **125.3 MPa**.

**Model.** The plate is 150 x 50 x 2 mm with a 10 mm hole (d/w = 0.2, length 3w). A quarter is modelled (75 x 25 x 1 mm, quarter hole at the origin): the faces on x = 0, y = 0 and the mid-plane
z = 0 are *Frictionless support* (symmetry), the load is a force on the end face (1000 N on the quarter = 4000 N on the plate, 40 MPa on the gross section, 50 MPa on the net section).
A second plate with t = 1 mm (t/d = 0.1) and a quarter length of 50 mm checks the thickness. The hole's cylindrical face is picked in the 3D view (Mesh > Part sizing > *Pick faces*) and given a cell size; the
global size stays at 3 mm (the cell size on these thin plates is set by the thickness: the smart sizing keeps about 0.5 mm cells). The measured value is the *Max von Mises stress* card (at the hole edge the stress
is uniaxial, so von Mises is the hoop stress).

Pictures: ![plate geometry](img/static_plate_with_a_hole_1_geometry.jpg) ![plate setup](img/static_plate_with_a_hole_2_setup.jpg)
![plate mesh](img/static_plate_with_a_hole_3_mesh.jpg) ![plate stress](img/static_plate_with_a_hole_4_results_3.0mm_hole0.15.jpg)

Steps (transcript excerpt, including the part sizing on the hole):

```text
1. Start the Simulation Workbench window
2. click 'New study… (home.new.static_structural)'
3. type Plate with a hole into 'Name (newstudy.name)'
4. click 'Create study (newstudy.create)'
5. (the file dialog opens) type the path <repository>\benchmarks\ui\cad\plate_hole.step into the 'File name' box and press Open
6. click the menu 'File'
7. click the menu item 'Import 3D model'
8. click '✦ Claude (chrome.claude)'
9. click the menu 'View'
10. press Escape
11. click 'Iso (viewbar.iso)'
12. click the step tab 'Setup'
13. choose '＋ Add a material…' in the box '1 (setup.material.1)'
14. type Structural steel 210 GPa into 'Name (materials.dialog.name)'
15. type 7850.0 into 'Density [kg/m³] (materials.dialog.rho)'
16. type 490.0 into 'Specific heat [J/(kg·K)] (materials.dialog.cp)'
17. type 45.0 into 'Thermal conductivity [W/(m·K)] (materials.dialog.k)'
18. type 210.0 into 'Young's modulus [GPa] (materials.dialog.E)'
19. type 0.3 into 'Poisson's ratio [-] (materials.dialog.nu)'
20. type 250.0 into 'Yield strength (optional) [MPa] (materials.dialog.Sy)'
21. click 'Add the material (materials.dialog.ok)'
22. click the view button 'Iso' to turn the model
23. click the view button 'X' to turn the model
24. click the view button 'X' to turn the model
25. click the symmetry face x = 0 in the 3D view
26. choose 'Frictionless support / pin' in the box 'Add (setup.bc.add)'
27. click the view button 'Iso' to turn the model
28. click the symmetry face y = 0 in the 3D view
29. choose 'Frictionless support / pin' in the box 'Add (setup.bc.add)'
30. click the view button 'Iso' to turn the model
31. click the view button 'X' to turn the model
32. click the view button 'X' to turn the model
33. click the view button 'Y' to turn the model
34. click the view button 'Y' to turn the model
35. click the view button 'Z' to turn the model
36. click the view button 'Z' to turn the model
37. click the mid-plane face z = 0 in the 3D view
38. choose 'Frictionless support / pin' in the box 'Add (setup.bc.add)'
39. click the view button 'Iso' to turn the model
40. click the loaded end face x = 75 in the 3D view
41. choose 'Force' in the box 'Add (setup.bc.add)'
42. type 1000.0 into 'Force x [N] (setup.bc.3.param.fx_N)'
43. type 0 into 'Force z [N] (setup.bc.3.param.fz_N)'
44. click 'Iso (viewbar.iso)'
45. click the step tab 'Mesh'
46. click 'Advanced sizes and defeaturing (mesh.sizes.toggle)'
47. type 3.0 into 'Size max (mesh.size_max)'
48. click 'Part sizing (0) (mesh.parts.toggle)'
49. click 'Pick faces in the 3D view (mesh.part.pick_faces)'
50. click the the hole's face in the 3D view
51. click '＋ Size the 1 selected face(s) (mesh.part.add_selected)'
52. click 'Done' under the 3D view to stop picking faces
53. type 3.0 into 'Size (mesh.part.0.size)'
54. click 'Generate mesh (mesh.generate)'
55. click the step tab 'Solve'
56. click 'Run the simulation (solve.run)'
57. click the step tab 'Results'
58. click 'Summary (results.tab.summary)'
59. click 'Z (viewbar.z)'
```

| plate | hole cell size | cells | max von Mises | Kt measured | Kt reference | error |
|---|---|---|---|---|---|---|
| t = 2 mm | 3 mm | 43,366 | 126.5 MPa | 2.530 | 2.506 | +0.94 % |
| t = 2 mm | 0.6 mm | 43,233 | 126.4 MPa | 2.528 | 2.506 | +0.86 % |
| t = 2 mm | 0.3 mm | 46,515 | 127.2 MPa | 2.544 | 2.506 | +1.50 % |
| t = 2 mm | 0.15 mm | 48,442 | 127.8 MPa | 2.556 | 2.506 | +1.98 % |
| t = 1 mm | 3 mm | 60,818 | 126.8 MPa | 2.536 | 2.506 | +1.18 % |
| t = 1 mm | 0.6 mm | 60,807 | 126.6 MPa | 2.532 | 2.506 | +1.02 % |
| t = 1 mm | 0.3 mm | 61,336 | 126.6 MPa | 2.532 | 2.506 | +1.02 % |
| t = 1 mm | 0.15 mm | 63,422 | 126.6 MPa | 2.532 | 2.506 | +1.02 % |

(The first row of each plate is "no refinement": the hole sizing equals the global size, because a part sizing has to exist before the first mesh, see issue #67, fixed after these runs.)

**CalculiX cross-check.** The same finest mesh and loads solved with the other solver (Setup > Advanced settings > Solver = calculix, then Solve again, still all in the window):
t = 2 mm: 127.8 MPa, Kt = 2.556 (+1.98 %); t = 1 mm: 126.6 MPa, Kt = 2.532 (+1.02 %).
The numbers equal the built-in ones to the digits shown, which says the two solvers return the same displacement field; both stress values come from the same nodal post-processing, so this
checks the solve, not the stress recovery.

**Result.** Kt within 2.0 % (t = 2 mm) and 1.0 % (t = 1 mm) of the published value; the peak is stable to 1 % between the 0.3 mm and 0.15 mm hole cells. The result is a little above the plane-stress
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
* Faces cannot be picked for **part sizing once a mesh exists** (the mesh view takes no face clicks): issue #67. Fixed after these runs: the model is shown while faces are picked.
* The **Max / Min labels** in the 3D view lie over the root of a cantilever and take the probe click; turn them off in Results > Display (the benchmark does).
* The deformation is drawn exaggerated; the probe works on the deformed picture, so for a probe at a given place turn the deformation display off (Display tab) first. The Z, Y, X view buttons toggle between the two sides of the model.
* The probe point's Z box does not show the model's z coordinate that was clicked (it read -10 to +10 mm on a 10 mm tall bar); X and the value were right. Not resolved here.
* In the View menu the entries *Claude assistant* and *Output* are greyed out while those panels are shown, so the panels are closed with their own buttons (the top-right *Claude* button) rather than the menu.
* Interface/solver faults filed: #65 (fixed here), #66 (free-free modal, see the vibration document; fixed 2026-12-08), #67, #68 (fixed 2026-12-08).

## 4. Tolerances kept as a regression record

`tests/test_benchmark_records.py` checks the recorded numbers against: tip deflection within 0.6 % of the Timoshenko value (all meshes), probe stations within 6 % (stocky) and 2 % (slender), Kt within 3 %. Rerunning
the script writes a new record; compare it with the committed one.
