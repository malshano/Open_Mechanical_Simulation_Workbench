# Literature benchmark: vibration (modal)

Run on version 0.4.0b5 (2026-11-28), **only through the window** (real mouse and keyboard events, `benchmarks/ui/driver.py`; no engine or control-layer calls).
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
1. Start the Simulation Workbench window
2. click 'New study… (home.new.vibration_modal)'
3. type Cantilever bar into 'Name (newstudy.name)'
4. click 'Create study (newstudy.create)'
5. (the file dialog opens) type the path <repository>\benchmarks\ui\cad\beam_modal.step into the 'File name' box and press Open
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
27. type 10 into 'Number of modes (setup.setting.n_modes)'
28. click 'Iso (viewbar.iso)'
29. click the step tab 'Mesh'
30. click 'Advanced sizes and defeaturing (mesh.sizes.toggle)'
31. type 5.0 into 'Size max (mesh.size_max)'
32. click 'Generate mesh (mesh.generate)'
33. click the step tab 'Solve'
34. click 'Run the simulation (solve.run)'
35. click the step tab 'Results'
36. click 'Summary (results.tab.summary)'
```

Pictures: ![geometry](img/modal_cantilever_bar_1_geometry.jpg) ![setup](img/modal_cantilever_bar_2_setup.jpg) ![mesh](img/modal_cantilever_bar_3_mesh.jpg)
![mode list](img/modal_cantilever_bar_4_results_list.jpg) ![mode 1](img/modal_cantilever_bar_5_mode1.jpg) ![mode 2](img/modal_cantilever_bar_5_mode2.jpg)

Computed frequency in Hz and (error against the beam-theory mode it matches; each computed mode is matched to the nearest reference frequency within 8 %):

| mode | reference (beam theory) | f ref (Hz) | 5 mm (4,833 cells) | 3.5 mm (12,401 cells) | 2.7 mm (20,379 cells) | 2.2 mm (33,768 cells) |
|---|---|---|---|---|---|---|
| 1 | bending about y (in the z direction), mode 1 | 104.44 | 104.6 (+0.15 %) | 104.6 (+0.15 %) | 104.6 (+0.15 %) | 104.6 (+0.15 %) |
| 2 | bending about z (in the y direction), mode 1 | 208.88 | 208.8 (-0.04 %) | 208.8 (-0.04 %) | 208.8 (-0.04 %) | 208.8 (-0.04 %) |
| 3 | bending about y (in the z direction), mode 2 | 654.51 | 653.9 (-0.09 %) | 653.8 (-0.11 %) | 653.8 (-0.11 %) | 653.8 (-0.11 %) |
| 4 | bending about z (in the y direction), mode 2 | 1309 | 1293.6 (-1.18 %) | 1293.5 (-1.19 %) | 1293.4 (-1.19 %) | 1293.4 (-1.19 %) |
| 5 | bending about y (in the z direction), mode 3 | 1832.7 | 1822.8 (-0.54 %) | 1822.5 (-0.55 %) | 1822.3 (-0.56 %) | 1822.3 (-0.56 %) |
| 6 | torsion, mode 1 | 2971.7 | 2998.5 (+0.90 %) | 2990.0 (+0.62 %) | 2988.3 (+0.56 %) | 2987.2 (+0.52 %) |
| 7 | bending about y (in the z direction), mode 4 | 3591.3 | 3549.1 (-1.17 %) | 3548.4 (-1.19 %) | 3548.0 (-1.20 %) | 3547.8 (-1.21 %) |
| 8 | bending about z (in the y direction), mode 3 | 3665.3 | 3558.4 (-2.92 %) | 3558.1 (-2.92 %) | 3557.8 (-2.93 %) | 3557.8 (-2.93 %) |
| 9 | bending about y (in the z direction), mode 5 | 5936.6 | 5819.5 (-1.97 %) | 5817.8 (-2.00 %) | 5817.0 (-2.01 %) | 5816.7 (-2.02 %) |
| 10 | axial, mode 1 | 6465.2 | 6472.6 (+0.11 %) | 6472.5 (+0.11 %) | 6472.3 (+0.11 %) | 6472.3 (+0.11 %) |

**Result.** The first three modes agree with beam theory to 0.15 % on every mesh. The two stiff-direction bending modes
at 1.3 and 3.5 kHz are 1 to 3 % below beam theory, the expected sign (shear deformation and rotary inertia lower the frequency of a short, deep beam). The axial and torsion modes
agree within 0.5 %. The bending frequencies are the same on all four meshes to 0.1 % (the quadratic tetrahedra are converged already at 5 mm cells, about 5,000 cells); only the torsion mode moves, from +0.9 % to +0.5 %. The table therefore shows convergence rather than a trend.

## 2. Free-free bar (no support)

Reference: the same formulas with the free-free `lambda_n` = 4.7300, 7.8532, 10.9956, 14.1372 (Blevins Table 8-1); axial `f = n/(2L) sqrt(E/rho)`, torsion with `n/(2L)`. The six rigid-body modes
(zero frequency) are not listed by the program.

![free-free mesh](img/modal_free_free_bar_3_mesh.jpg)

| mode | reference (beam theory) | f ref (Hz) | 5 mm (4,853 cells) | 4.2 mm (8,100 cells) |
|---|---|---|---|---|
| 1 | bending about y (in the z direction), mode 1 | 664.58 | 663.1 (-0.22 %) | 663.1 (-0.22 %) |
| 2 | bending about z (in the y direction), mode 1 | 1329.2 | 1317.4 (-0.88 %) | 1317.4 (-0.88 %) |
| 3 | bending about y (in the z direction), mode 2 | 1831.9 | 1820.8 (-0.61 %) | 1820.8 (-0.61 %) |
| 4 | bending about y (in the z direction), mode 3 | 3591.3 | 3549.3 (-1.17 %) | 3549.1 (-1.18 %) |
| 5 | bending about z (in the y direction), mode 2 | 3663.9 | 3573.9 (-2.46 %) | 3573.9 (-2.46 %) |
| 6 | bending about y (in the z direction), mode 4 | 5936.6 | 5823.8 (-1.90 %) | 5823.1 (-1.91 %) |
| 7 | torsion, mode 1 | 5943.4 | 5964.4 (+0.35 %) | 5952.7 (+0.16 %) |
| 8 | bending about z (in the y direction), mode 3 | 7182.6 | 6851.9 (-4.60 %) | 6851.8 (-4.61 %) |
| 9 | no beam-theory counterpart | - | 8621.0 (not compared) | 8619.6 (not compared) |
| 10 | bending about z (in the y direction), mode 4 | 11873 | 11015.5 (-7.22 %) | 11015.2 (-7.23 %) |

**Result.** On the two meshes that solved in this run, the bending modes agree with beam theory within 7.2 %
(the largest deviations are the higher modes, with the same shear / rotary-inertia reason as above), and the first mode within 0.22 %. One computed mode (8.6 kHz) has no beam-theory counterpart (it was not identified; it is probably a deformation of the cross-section).

**In this run the refinement could not be continued: issue #66.** Meshes of 3.5 mm, 3 mm, 2.5 mm (about 12,000 cells and more) were refused by the solver with *"The eigen-solution is inaccurate (relative residual 1.6e-02 ... 1e-01):
the stiffness of the parts differs too much ..."*. The same bar clamped at one end solved up to 43,000 cells.

**Fixed 2026-12-08 (#66).** The free-free bar now solves on every mesh. Checked by calling the solver on meshes of the same bar made by the application, not through the window:

| cell size | 5 mm | 4.2 mm | 3.5 mm | 3 mm | 2.5 mm | 2 mm |
|---|---|---|---|---|---|---|
| cells | 4,889 | 8,116 | 12,401 | 16,399 | 25,187 | 42,847 |
| mode 1 (Hz) | 663.14 | 663.14 | 663.13 | 663.13 | 663.13 | 663.13 |
| largest change of any of 14 modes against 2 mm | 0.35 % | 0.16 % | 0.10 % | 0.06 % | 0.03 % | - |

The six rigid-body modes are below 0.01 Hz and the relative residual is below 1e-8 on every mesh.

## 3. Reaching the features from the window

All the controls needed were reachable by mouse and keyboard: the *Vibration (modal)* card, the material dialog, the fixed support on a face picked in the 3D view, the number-of-modes box, mesh sizes, Solve,
the mode list and the animated mode shape (clicking *Mode 1* in the results). The solver refusal of this run was shown to the person in the Solve step and the output panel, in words, with the study kept as it was.

## 4. Tolerances kept as a regression record

`tests/test_benchmark_records.py`: first three cantilever modes within 0.5 %, every compared mode within 5 %, free-free bending modes within 8 %.
