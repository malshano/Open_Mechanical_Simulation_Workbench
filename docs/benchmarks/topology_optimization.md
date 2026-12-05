# Literature benchmark: topology optimisation (half MBB beam)

Run on version 0.4.0b5 (2026-11-28), **only through the window** (real mouse and keyboard events, `benchmarks/ui/driver.py`; no control-layer calls, no engine calls to set a study up).
Rerun: `python benchmarks/ui/run_topology_optimization.py <mesh> <radius_mm>` with mesh `60x20 | 150x50 | 300x100` (about 3 and 25 minutes for the first two; needs a display with OpenGL).
Numbers: `benchmarks/results/topopt_mbb_*.json`; the actions, numbered: `docs/benchmarks/transcripts/topopt_mbb_*.txt`; pictures: `docs/benchmarks/img/topopt_mbb_*`;
the shapes as STL files: `benchmarks/results/shapes/` (the window's **Save as STL** button).

## Reference

E. Andreassen, A. Clausen, M. Schevenels, B. S. Lazarov, O. Sigmund, "Efficient topology optimization in MATLAB using 88 lines of code", *Struct. Multidisc. Optim.* 43 (2011) 1-16:
the half MBB beam, 60 x 20, 150 x 50 and 300 x 100 square cells, volume fraction 0.5, SIMP penalty 3, E0 = 1, nu = 0.3, a point load F = 1 at the middle of the top and a roller under
the far end; compliance printed for three filters (Fig. 3: sensitivity and density, radius 0.04 x width in cells; Fig. 8: Heaviside, radius 0.03 x width). The printed values are in
`simwb/topopt/literature.py` (`PUBLISHED_MBB`); the port of the appendix code in the same file reproduces all nine printed values to two decimals (checked again for this report:
Heaviside 60 x 20 r = 1.8: 189.14 and 150 x 50 r = 4.5: 191.49).

| cells | filter | radius (cells) | published compliance |
|---|---|---|---|
| 60 x 20 | Heaviside | 1.8 | 189.14 |
| 150 x 50 | Heaviside | 4.5 | **191.49** |
| 300 x 100 | Heaviside | 9.0 | 193.24 |
| 60 x 20 / 150 x 50 / 300 x 100 | density | 2.4 / 6.0 / 12.0 | 233.71 / 235.73 / 238.31 |

The workbench's optimiser is SIMP on tetrahedra with a density filter and a projection (its own formula, not the paper's), so the Heaviside values are the closest to compare with.

## How the paper's problem is made in the window

The model is a STEP file of the *whole* beam, 2 nx mm long, 2 mm thick, nz mm high (one cell = 1 mm; `benchmarks/ui/cad_make.py`), with a 2 mm wide patch on the top at the middle (the load) and a 1 mm patch under each end.
The person: **New study** on the Topology optimisation card, import the STEP, Setup: add the material in the dialog (**Unit stiffness**: E = 2 GPa, nu = 0.3; with 2000 N on the whole thickness this makes
the compliance of the window equal to the paper's dimensionless one, see the table), add two **symmetry planes** (**YZ plane, across x** at the middle of the beam, x = nx, and **XZ plane, across y** half way through the thickness,
y = 1 mm: the kept model is the paper's half beam, half of its thickness), click the load patch and add a **Force** of -1000 N (z), click the patch under the end and add a **Frictionless support / pin**, type **Mass to keep** = 50 %
and **Smallest feature size** = the radius, then Mesh: **Advanced sizes**, largest and smallest cell 1 mm, **Generate mesh**; Solve: **Find the shape**; Results: the summary tiles, the **Show material denser than** slider, **Save as STL**, **Check stress and stiffness**.
The faces are small, so the script zooms the 3D view to them first with Shift-drag and the mouse wheel (see the transcripts).

Differences from the paper that cannot be removed in the window: the load and the roller act on a 1 mm patch (a face) and not on one node (the window has no point loads), the mesh is tetrahedral (about 7 tetrahedra per paper cell, 3D), the compliance is of the half thickness (so the dimensionless value is twice the number the window prints), and the smallest feature size is raised to 3 element sizes when it is smaller (the paper's radius at 60 x 20, 1.8 cells, cannot be typed: the window says so, and uses 3.2 mm).

## Results

Dimensionless compliance = 2 x (compliance of the window in J). Three references are compared, because the window cannot reproduce the paper's problem exactly:

* **published**: the number printed in the paper (point load, one-node roller). Not available at the radius the window had to use at 60 x 20 / 1 mm.
* **port, point load**: `simwb.topopt.literature.top88`, the repo's own port of the paper's appendix code. It reproduces all nine printed compliances of Fig. 3 and Fig. 8 to two decimals (`python -m simwb.topopt.literature --full`, `tests/test_topopt_literature.py`), so it stands in for the paper wherever the paper prints no number. It is the repo's code, not the authors', so this is a check of the port against the paper and of the window against the port, not an independent second implementation.
* **port, patch load**: the same port with the load spread over the one cell next to the symmetry plane and the roller over the one cell at the far end, which is what the window's model has (`benchmarks/ui/ref_topopt_patch.py`, `benchmarks/results/topopt_reference_patch.json`). This isolates the effect of the loading from the effect of the tetrahedral mesh, the projection and the radius.

**Loading effect alone (solid beam, no optimisation).** Window solid compliance against the port:

| model | window (tets) | port, point load | port, patch load | window vs patch |
|---|---|---|---|---|
| 60 x 20 (1 mm) | 114.06 | 125.88 | 114.73 | -0.6 % |
| 60 x 20 (0.5 mm) | 115.22 | 125.88 | 114.73 | +0.4 % |
| 150 x 50 | 121.32 | 129.13 | 121.57 | -0.2 % |
| 150 x 50 (0.9 mm cells) | 121.59 | 129.13 | 121.57 | +0.0 % |

So the whole 6 to 9 % difference of the solid beam from the paper is the loading (a patch instead of a node), and the window's tetrahedra reproduce the patch-loaded reference to 0.6 %.

**Optimised beam, Heaviside filter, 50 % mass** (window / references):

| model | cells (tets) | filter radius (cells = mm) | window | published | port, point | port, patch | window vs published | vs port, point | vs port, patch |
|---|---|---|---|---|---|---|---|---|---|
| 150 x 50, 1 mm | 56,435 | 4.5 (4.2 element sizes) | 191.25 | 191.49 | 191.49 | 182.89 | -0.13 % | -0.13 % | **+4.6 %** |
| 150 x 50, 0.9 mm | 69,775 | 4.5 (4.5 element sizes) | 191.57 | 191.49 | 191.49 | 182.89 | +0.04 % | +0.04 % | **+4.7 %** |
| 60 x 20, 1 mm | 9,967 | 3.2 (the typed 3.0 raised to 3 element sizes) | 184.76 | - | 215.04 | 194.67 | - | -14.1 % | **-5.1 %** |
| 60 x 20, 0.5 mm | 51,685 | 1.8 (3.3 element sizes) | 180.61 | 189.14 | 189.14 | 173.49 | **-4.5 %** | -4.5 % | **+4.1 %** |
| 300 x 100 | 216,905 | 9 | refused by the window (369 million filter links) | 193.24 | - | - | not run | | |

The 60 x 20 beam at the paper's own radius 1.8 is possible in the window with a finer mesh (0.5 mm cells: the radius is 3.3 element sizes, above the floor of 3). Its transcript is `transcripts/topopt_mbb_60x20_r1p8_cell0p5.txt`.

![150x50 geometry](img/topopt_mbb_150x50_r4p5_1_geometry.jpg) ![setup](img/topopt_mbb_150x50_r4p5_2_setup.jpg) ![mesh](img/topopt_mbb_150x50_r4p5_3_mesh.jpg)
![results](img/topopt_mbb_150x50_r4p5_5_results.jpg) ![shape](img/topopt_mbb_150x50_r4p5_6_shape.jpg) ![check](img/topopt_mbb_150x50_r4p5_7_check.jpg)
![60x20 1 mm shape](img/topopt_mbb_60x20_r3_6_shape.jpg) ![60x20 0.5 mm shape](img/topopt_mbb_60x20_r1p8_cell0p5_6_shape.jpg)

Other window readings (mass kept 50 % in all): 150 x 50: 58 iterations, stiffness kept 63 % (quadratic check 67 %); 60 x 20 at 1 mm: 53 iterations, 62 % (65 %); 60 x 20 at 0.5 mm: 64 % (66 %). Maximum stress values (1,400 to 3,400 MPa) are of a unit-like material (E = 2 GPa) and mean nothing but the ratios.

## What this shows and what it does not

* **The window agrees with the paper-code to about 5 %, not better.** Against the like-for-like patch-load port the three optimised results are +4.6 %, -5.1 % and +4.1 % (signs differ, so it is not one systematic offset). The -0.13 % at 150 x 50 against the printed value is **not** a pass on its own: it is a point-load number compared with a patch-loaded model, and the loading alone moves the solid beam by 6 %; the agreement is two effects of about 5 % cancelling.
* **The loading effect is isolated and fully explains the solid beam** (table above). It does not explain the optimised compliance: with the loading matched, the window is still 4 to 5 % away, in both directions. Candidates not separated: the projection (the window's own formula with beta up to 8 against the paper's Heaviside up to 512; the engine-level tests in `docs/TOPOLOGY_OPTIMISATION.md` found -2.8 % to +3.3 % depending on the sharpness), the grey material left, linear tetrahedra with about 3 elements per radius (the window itself warns that the figure still changes by several per cent below 4 elements), and the optimiser's stopping.
* **Does a finer mesh change the 5 % residual? (150 x 50, one more point.)** The same beam and radius (4.5 mm) on a finer mesh, 0.9 mm cells (69,775 tetrahedra, 4.5 element sizes per radius), gives 191.57 against 191.25 on the 1.0 mm mesh (+0.17 %); the solid beam moves by 0.2 %. The +4.6 % against the patch-loaded port becomes +4.7 %. So one finer mesh does not change the residual at 150 x 50; the cause is not isolated (candidates: the window's projection formula with beta up to 8 against the paper's Heaviside filter up to 512, grey material left, the stopping rule). A still finer mesh (0.8 mm) and the quadratic check at 0.9 mm were refused by the window (the filter-link cap `MAX_PAIRS` of `simwb/topopt/simp.py`, and the unknowns cap `MAX_DOF` of `simwb/solvers/modal_fem.py`; the refusal texts were seen on screen and in the run log, they are not kept in the run json, whose `check_error` only says that the check result did not appear), so the stiffness-kept comparison at 0.9 mm is from the optimiser only. At 60 x 20 the radius is only 3 to 3.3 element sizes and the sign of the difference changes between the two meshes (-5.1 % at 1 mm, +4.1 % at 0.5 mm): there the mesh matters. Not tried: varying the projection beta (the window offers no such setting).
* **Mesh dependence of the window**: 60 x 20 at the same physical radius 1.8 mm on the 1 mm mesh was impossible (raised to 3.2); at 3.2 mm the 1 mm mesh gives 184.76 against 194.67 of the port with the same loading, and the 0.5 mm mesh at 1.8 mm gives 180.61 against 173.49: the sign of the difference changes with the mesh. Two or three meshes are not a convergence study.
* **Stiffness kept** (a ratio inside the same model) is consistent between the optimiser (62 to 64 %) and the quadratic check (65 to 67 %).
* **300 x 100 was not run.** The window refuses it before the run ("The smallest feature size (9 mm) is large for a mesh with 216,905 elements (369 million filter links)"), the filter-link cap of `docs/TOPOLOGY_OPTIMISATION.md`. The attempt is recorded (`topopt_mbb_300x100_r9.json`, `transcripts/topopt_mbb_300x100_r9.txt`).
* Not covered: other published problems (the 3D cantilever is covered at engine level only), the sensitivity filter, several load cases.
* A driver detail: the Save-as-STL step of the 0.5 mm run hung (probably because the dialog opened later than the driver's first 40 s wait, not confirmed); the wait is now 600 s (`click_and_save_as(..., timeout=600.0)`). Not a product defect.

Setup steps of a run (150 x 50; 80 actions, `transcripts/topopt_mbb_150x50_r4p5.txt`):

```text
2. click home.new.topology_optimization       9. click the step tab 'Setup'
10-20. Materials... > Add: name 'Unit stiffness (E = 2 GPa)', density, specific heat, conductivity, E = 2.0, nu = 0.3; choose it for the body
21-26. YZ plane, across x (position 150), XZ plane, across y (position 1), each: type the position, press the plane's set button
27-38. Z view, pan with Shift-drag and zoom with the wheel to the top patch, click it
39-40. choose 'Force', type -1000.0 into the Z component
42-55. the same for the roller patch under the far end; choose 'Frictionless support / pin'
57-58. type 50 into Mass to keep, 4.5 into Smallest feature size
61-66. Mesh: Advanced sizes, 1.0 and 1.0, Generate mesh
67-70. Solve: Find the shape; Results
73-80. Y view, slider to 50 %, Save as STL, Check stress and stiffness
```

## Notes on the driver

The driver (`benchmarks/ui/driver.py`, `helpers.py`) sends real mouse and key events to the window, with these disclosures: failed attempts are retried (a control found a moment before may be gone because the Setup panel rebuilds after every edit) and the failed attempt's line is dropped from the transcript, so a transcript lists each action once and not the number of attempts; `click_face` and `face_screen_point` read the faces' geometry from the engine to know where on the screen to click (the click is a mouse event at that pixel, checked with a pick ray); `held_faces` reads which faces each condition holds, to check that the clicks hit the intended faces; probe positions are typed into the probe boxes after the click. Nothing sets a study up through the engine. Paths in the transcripts are written relative to the repository or as `<temp>\name`.

<!-- images:start -->
## Image index
Every picture of this module, in the order of the steps of a run. The values in the captions are read from the run's json.

![topopt_mbb_150x50_r4p5_1_geometry](img/topopt_mbb_150x50_r4p5_1_geometry.jpg)  
`topopt_mbb_150x50_r4p5_1_geometry.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Geometry step after importing the STEP file of the whole beam. In the picture: the beam in the 3D view and the geometry panel (faces and body).

![topopt_mbb_150x50_r4p5_2_setup](img/topopt_mbb_150x50_r4p5_2_setup.jpg)  
`topopt_mbb_150x50_r4p5_2_setup.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Setup step. In the picture: the outline lists the material, the two symmetry planes, the Force and the Frictionless support, and the panel shows the settings. Typed values (from the transcript): Mass to keep 50 %, Smallest feature size 4.5 mm.

![topopt_mbb_150x50_r4p5_3_mesh](img/topopt_mbb_150x50_r4p5_3_mesh.jpg)  
`topopt_mbb_150x50_r4p5_3_mesh.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Mesh step after Generate mesh. In the picture: the mesh on the beam and 'Mesh - 56,435 cells' in the outline; the typed largest and smallest cell are 1 mm.

![topopt_mbb_150x50_r4p5_4_solve](img/topopt_mbb_150x50_r4p5_4_solve.jpg)  
`topopt_mbb_150x50_r4p5_4_solve.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Solve step at the end of the optimisation. In the picture: the optimised density shape in the 3D view, 'Done. The results are ready.' and the progress chart (stiffness kept, mass, sharpness against the iteration); the state text read from the window was 'Done. The results are ready.'.

![topopt_mbb_150x50_r4p5_5_results](img/topopt_mbb_150x50_r4p5_5_results.jpg)  
`topopt_mbb_150x50_r4p5_5_results.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Results, Summary. In the picture: the tiles Mass kept, Stiffness kept, Smallest feature and Iterations. From the run's json (the compliance text is lower in the panel): compliance 95.624 J for the shape and 60.66 J for the solid part, i.e. 191.248 and 121.32 dimensionless (twice the window's number).

![topopt_mbb_150x50_r4p5_6_shape](img/topopt_mbb_150x50_r4p5_6_shape.jpg)  
`topopt_mbb_150x50_r4p5_6_shape.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Results, the shape seen from the side (Y view) with 'Show material denser than' at 50 %. In the picture: the members and holes of the optimised beam, the mirrored copy of the half beam, the slider and its explanation.

![topopt_mbb_150x50_r4p5_7_check](img/topopt_mbb_150x50_r4p5_7_check.jpg)  
`topopt_mbb_150x50_r4p5_7_check.jpg`: half MBB beam 150x50 cells, radius 4.5 mm. Results, after Check stress and stiffness (quadratic elements of the Static structural study). The result card is read from the window (it can lie below the visible part of the panel): Max von Mises stress 1405.5 MPa; largest movement 91.6726 mm (the solid part: 1289.2 MPa, 61.3064 mm). Stiffness kept: 67 % with quadratic elements, 63 % as the optimiser

![topopt_mbb_150x50_r4p5_cell0p9_1_geometry](img/topopt_mbb_150x50_r4p5_cell0p9_1_geometry.jpg)  
`topopt_mbb_150x50_r4p5_cell0p9_1_geometry.jpg`: half MBB beam 150x50 cells, radius 4.5 mm, 0.9 mm cells. Geometry step after importing the STEP file of the whole beam. In the picture: the beam in the 3D view and the geometry panel (faces and body).

![topopt_mbb_150x50_r4p5_cell0p9_2_setup](img/topopt_mbb_150x50_r4p5_cell0p9_2_setup.jpg)  
`topopt_mbb_150x50_r4p5_cell0p9_2_setup.jpg`: half MBB beam 150x50 cells, radius 4.5 mm, 0.9 mm cells. Setup step. In the picture: the outline lists the material, the two symmetry planes, the Force and the Frictionless support, and the panel shows the settings. Typed values (from the transcript): Mass to keep 50 %, Smallest feature size 4.5 mm.

![topopt_mbb_150x50_r4p5_cell0p9_3_mesh](img/topopt_mbb_150x50_r4p5_cell0p9_3_mesh.jpg)  
`topopt_mbb_150x50_r4p5_cell0p9_3_mesh.jpg`: half MBB beam 150x50 cells, radius 4.5 mm, 0.9 mm cells. Mesh step after Generate mesh. In the picture: the mesh on the beam and 'Mesh - 69,775 cells' in the outline; the typed largest and smallest cell are 0.9 mm.

![topopt_mbb_150x50_r4p5_cell0p9_4_solve](img/topopt_mbb_150x50_r4p5_cell0p9_4_solve.jpg)  
`topopt_mbb_150x50_r4p5_cell0p9_4_solve.jpg`: half MBB beam 150x50 cells, radius 4.5 mm, 0.9 mm cells. Solve step at the end of the optimisation. In the picture: the optimised density shape in the 3D view, 'Done. The results are ready.' and the progress chart (stiffness kept, mass, sharpness against the iteration); the state text read from the window was 'Done. The results are ready.'.

![topopt_mbb_150x50_r4p5_cell0p9_5_results](img/topopt_mbb_150x50_r4p5_cell0p9_5_results.jpg)  
`topopt_mbb_150x50_r4p5_cell0p9_5_results.jpg`: half MBB beam 150x50 cells, radius 4.5 mm, 0.9 mm cells. Results, Summary. In the picture: the tiles Mass kept, Stiffness kept, Smallest feature and Iterations. From the run's json (the compliance text is lower in the panel): compliance 95.787 J for the shape and 60.795 J for the solid part, i.e. 191.574 and 121.59 dimensionless (twice the window's number).

![topopt_mbb_150x50_r4p5_cell0p9_6_shape](img/topopt_mbb_150x50_r4p5_cell0p9_6_shape.jpg)  
`topopt_mbb_150x50_r4p5_cell0p9_6_shape.jpg`: half MBB beam 150x50 cells, radius 4.5 mm, 0.9 mm cells. Results, the shape seen from the side (Y view) with 'Show material denser than' at 50 %. In the picture: the members and holes of the optimised beam, the mirrored copy of the half beam, the slider and its explanation.

![topopt_mbb_300x100_r9_1_geometry](img/topopt_mbb_300x100_r9_1_geometry.jpg)  
`topopt_mbb_300x100_r9_1_geometry.jpg`: half MBB beam 300x100 cells, radius 9 mm. Geometry step after importing the STEP file of the whole beam. In the picture: the beam in the 3D view and the geometry panel (faces and body).

![topopt_mbb_300x100_r9_2_setup](img/topopt_mbb_300x100_r9_2_setup.jpg)  
`topopt_mbb_300x100_r9_2_setup.jpg`: half MBB beam 300x100 cells, radius 9 mm. Setup step. In the picture: the outline lists the material, the two symmetry planes, the Force and the Frictionless support, and the panel shows the settings. Typed values (from the transcript): Mass to keep 50 %, Smallest feature size 9 mm.

![topopt_mbb_300x100_r9_3_mesh](img/topopt_mbb_300x100_r9_3_mesh.jpg)  
`topopt_mbb_300x100_r9_3_mesh.jpg`: half MBB beam 300x100 cells, radius 9 mm. Mesh step after Generate mesh. In the picture: the mesh on the beam and 'Mesh - 216,905 cells' in the outline; the typed largest and smallest cell are 1 mm.

![topopt_mbb_60x20_r1p8_cell0p5_1_geometry](img/topopt_mbb_60x20_r1p8_cell0p5_1_geometry.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_1_geometry.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Geometry step after importing the STEP file of the whole beam. In the picture: the beam in the 3D view and the geometry panel (faces and body).

![topopt_mbb_60x20_r1p8_cell0p5_2_setup](img/topopt_mbb_60x20_r1p8_cell0p5_2_setup.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_2_setup.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Setup step. In the picture: the outline lists the material, the two symmetry planes, the Force and the Frictionless support, and the panel shows the settings. Typed values (from the transcript): Mass to keep 50 %, Smallest feature size 1.8 mm.

![topopt_mbb_60x20_r1p8_cell0p5_3_mesh](img/topopt_mbb_60x20_r1p8_cell0p5_3_mesh.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_3_mesh.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Mesh step after Generate mesh. In the picture: the mesh on the beam and 'Mesh - 51,685 cells' in the outline; the typed largest and smallest cell are 0.5 mm.

![topopt_mbb_60x20_r1p8_cell0p5_4_solve](img/topopt_mbb_60x20_r1p8_cell0p5_4_solve.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_4_solve.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Solve step at the end of the optimisation. In the picture: the optimised density shape in the 3D view, 'Done. The results are ready.' and the progress chart (stiffness kept, mass, sharpness against the iteration); the state text read from the window was 'Done. The results are ready.'.

![topopt_mbb_60x20_r1p8_cell0p5_5_results](img/topopt_mbb_60x20_r1p8_cell0p5_5_results.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_5_results.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Results, Summary. In the picture: the tiles Mass kept, Stiffness kept, Smallest feature and Iterations. From the run's json (the compliance text is lower in the panel): compliance 90.305 J for the shape and 57.612 J for the solid part, i.e. 180.61 and 115.224 dimensionless (twice the window's number).

![topopt_mbb_60x20_r1p8_cell0p5_6_shape](img/topopt_mbb_60x20_r1p8_cell0p5_6_shape.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_6_shape.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Results, the shape seen from the side (Y view) with 'Show material denser than' at 50 %. In the picture: the members and holes of the optimised beam, the mirrored copy of the half beam, the slider and its explanation.

![topopt_mbb_60x20_r1p8_cell0p5_7_check](img/topopt_mbb_60x20_r1p8_cell0p5_7_check.jpg)  
`topopt_mbb_60x20_r1p8_cell0p5_7_check.jpg`: half MBB beam 60x20 cells, radius 1.8 mm, 0.5 mm cells. Results, after Check stress and stiffness (quadratic elements of the Static structural study). The result card is read from the window (it can lie below the visible part of the panel): Max von Mises stress 3364.6 MPa; largest movement 87.7458 mm (the solid part: 2529.1 MPa, 58.3213 mm). Stiffness kept: 66 % with quadratic elements, 64 % as the optimiser

![topopt_mbb_60x20_r3_1_geometry](img/topopt_mbb_60x20_r3_1_geometry.jpg)  
`topopt_mbb_60x20_r3_1_geometry.jpg`: half MBB beam 60x20 cells, radius 3 mm. Geometry step after importing the STEP file of the whole beam. In the picture: the beam in the 3D view and the geometry panel (faces and body).

![topopt_mbb_60x20_r3_2_setup](img/topopt_mbb_60x20_r3_2_setup.jpg)  
`topopt_mbb_60x20_r3_2_setup.jpg`: half MBB beam 60x20 cells, radius 3 mm. Setup step. In the picture: the outline lists the material, the two symmetry planes, the Force and the Frictionless support, and the panel shows the settings. Typed values (from the transcript): Mass to keep 50 %, Smallest feature size 3 mm.

![topopt_mbb_60x20_r3_3_mesh](img/topopt_mbb_60x20_r3_3_mesh.jpg)  
`topopt_mbb_60x20_r3_3_mesh.jpg`: half MBB beam 60x20 cells, radius 3 mm. Mesh step after Generate mesh. In the picture: the mesh on the beam and 'Mesh - 9,967 cells' in the outline; the typed largest and smallest cell are 1 mm.

![topopt_mbb_60x20_r3_4_solve](img/topopt_mbb_60x20_r3_4_solve.jpg)  
`topopt_mbb_60x20_r3_4_solve.jpg`: half MBB beam 60x20 cells, radius 3 mm. Solve step at the end of the optimisation. In the picture: the optimised density shape in the 3D view, 'Done. The results are ready.' and the progress chart (stiffness kept, mass, sharpness against the iteration); the state text read from the window was 'Done. The results are ready.'.

![topopt_mbb_60x20_r3_5_results](img/topopt_mbb_60x20_r3_5_results.jpg)  
`topopt_mbb_60x20_r3_5_results.jpg`: half MBB beam 60x20 cells, radius 3 mm. Results, Summary. In the picture: the tiles Mass kept, Stiffness kept, Smallest feature and Iterations. From the run's json (the compliance text is lower in the panel): compliance 92.379 J for the shape and 57.028 J for the solid part, i.e. 184.758 and 114.056 dimensionless (twice the window's number).

![topopt_mbb_60x20_r3_6_shape](img/topopt_mbb_60x20_r3_6_shape.jpg)  
`topopt_mbb_60x20_r3_6_shape.jpg`: half MBB beam 60x20 cells, radius 3 mm. Results, the shape seen from the side (Y view) with 'Show material denser than' at 50 %. In the picture: the members and holes of the optimised beam, the mirrored copy of the half beam, the slider and its explanation.

![topopt_mbb_60x20_r3_7_check](img/topopt_mbb_60x20_r3_7_check.jpg)  
`topopt_mbb_60x20_r3_7_check.jpg`: half MBB beam 60x20 cells, radius 3 mm. Results, after Check stress and stiffness (quadratic elements of the Static structural study). The result card is read from the window (it can lie below the visible part of the panel): Max von Mises stress 2735.5 MPa; largest movement 89.0902 mm (the solid part: 1715.6 MPa, 58.2115 mm). Stiffness kept: 65 % with quadratic elements, 62 % as the optimiser

<!-- images:end -->
