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

Dimensionless compliance = 2 x (compliance of the window in J). Check lines are read from the window, not computed.

| model | cells (tets) | radius typed | radius used | optimiser compliance | published (same radius) | error | published at the paper's radius | error |
|---|---|---|---|---|---|---|---|---|
| 150 x 50 | 56,435 | 4.5 mm | 4.5 mm (4.2 element sizes) | 191.25 | Heaviside r = 4.5: 191.49 | **-0.13 %** | the same | -0.13 % |
| 60 x 20 | 9,967 | 3.0 mm | 3.2 mm (3.0 element sizes) | 184.76 | reference code, Heaviside r = 3.2: 215.04 | -14.1 % | Heaviside r = 1.8: 189.14 | -2.3 % |
| 300 x 100 | 216,905 | 9.0 mm | refused | - | Heaviside r = 9: 193.24 | not run | | |

Window readings of the runs (mass kept 50 % in all):

| model | iterations | stiffness kept (optimiser) | stiffness kept with the quadratic elements (Check) | solid-part compliance (dimensionless) | max stress (quadratic check) |
|---|---|---|---|---|---|
| 150 x 50 | 58, "settled" | 63 % | 67 % | 121.32 | 1405 MPa (E = 2 GPa, a unit-like material: only the ratios mean something) |
| 60 x 20 | 53, "settled" | 62 % | 65 % | 114.06 | 2736 MPa |

![150x50 geometry](img/topopt_mbb_150x50_r4p5_1_geometry.jpg) ![setup](img/topopt_mbb_150x50_r4p5_2_setup.jpg) ![mesh](img/topopt_mbb_150x50_r4p5_3_mesh.jpg)
![results](img/topopt_mbb_150x50_r4p5_5_results.jpg) ![shape](img/topopt_mbb_150x50_r4p5_6_shape.jpg) ![check](img/topopt_mbb_150x50_r4p5_7_check.jpg)
![60x20 shape](img/topopt_mbb_60x20_r3_6_shape.jpg) ![60x20 results](img/topopt_mbb_60x20_r3_5_results.jpg)

The 150 x 50 shape is the well-known MBB truss of several members and holes (Fig. 8 of the paper); the 60 x 20 one has the radius floor's coarser members (two triangular cells). The STL of the 150 x 50 shape has 20,336 triangles (the 60 x 20 one 3,746).

## Reading the numbers (what is and is not shown)

* **150 x 50 agrees with the paper to 0.13 %**, but this is partly luck and should not be read as an accuracy of 0.1 %. Two things the window changes against the paper are each worth several per cent: (a) the loading. The same solid beam, loaded at one node as in the paper, has the compliance 129.13 with the paper's quadrilaterals (the reference port, one iteration, volume fraction 1) and 121.32 in the window, which loads a 1 mm patch: 6 % lower. At 60 x 20 the difference is 125.88 against 114.06 (9 % lower). (b) The projection. Earlier engine-level tests (`docs/TOPOLOGY_OPTIMISATION.md`, "Literature benchmark") found the module's result within -0.15 % to -2.2 % of the reference at the same radius with a density filter, and -2.8 % to +3.3 % with its projection depending on the sharpness. The ratio compliance / solid compliance, which removes the loading difference, is 1.577 in the window against 1.483 for the paper at 150 x 50 (+6.3 %) and 1.620 against 1.708 at 60 x 20 with the reference code at r = 3.2 (-5.2 %): the window's shape is stiffer than the paper's at the coarse mesh and softer at the fine one, and the near-zero error at 150 x 50 is the two effects cancelling.
* **60 x 20 does not reproduce the paper.** The window's 184.76 is 2.3 % below the published 189.14, but that is a different radius (1.8 cells in the paper, 3.2 here because the window raises a smaller feature to 3 element sizes), so it is not a like-for-like error. The like-for-like comparison (the reference code at r = 3.2 with the Heaviside filter, 215.04; with the density filter, 256.50) is -14.1 % (-28 % against the density filter). The module's result is better than ("stiffer than") the reference on this coarse mesh. The cause was **not found**: candidates are the loading, the coarse tetrahedral mesh (3 element sizes per radius, below the 4.5 the window recommends for a mesh-independent figure: its own note says so), and the projection. The window states the mesh sensitivity ("3.0 mesh cells wide: a finer mesh is more exact"); this run is a warning that at this radius the absolute compliance is not trustworthy to better than about 15 %.
* **Stiffness kept** (a ratio inside the same model) is what the window advertises, and it is consistent between the optimiser (62 / 63 %) and the quadratic check (65 / 67 %).
* **300 x 100 was not run.** The window refuses it before the run: "The smallest feature size (9 mm) is large for a mesh with 216,905 elements (369 million filter links). Reduce the feature size or use a coarser mesh." That is the filter-link cap documented in `docs/TOPOLOGY_OPTIMISATION.md` (the same cap stops the 300 x 100 slab at 182,000 unknowns without `pypardiso`). The record of the attempt (the refusal, with the Solve button disabled) is `benchmarks/results/topopt_mbb_300x100_r9.json` and `transcripts/topopt_mbb_300x100_r9.txt`. Two meshes (60 x 20, 150 x 50) are therefore the evidence.
* Smallest feature, mesh dependence and the single load case are as the window states them in the summary (one load case only).
* Not covered: other published problems (the 3D cantilever of Ferrari and Sigmund is covered at engine level only), the sensitivity filter, several load cases.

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
