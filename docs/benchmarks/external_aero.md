# Literature benchmark: external aerodynamics

Run on version 0.4.0b5 plus the fix of section 6 (2026-11-29 and 30), **through the window**: real mouse clicks and typed text (see `benchmarks/ui/driver.py`). Nothing calls the engine or the control layer to *set anything up*. What the
scripts do read from the program to aim the clicks: the face list and face centres (`flows.face_where`, `driver.face_screen_point`, `click_face`) to find where in the 3D view a face is, widget positions and texts, and (read only, after a run)
the project's solve summary for the friction/pressure split, the cell counts and the advisor texts that are written to the JSON. `retry()` in `run_external_aero.py` re-runs a step when the panel redrew itself under it (a widget was deleted or covered),
and the transcripts leave out the failed attempts, so they list each action once. The native Windows file window cannot receive Qt events: the driver answers it with Win32 messages (File > Import 3D model; the mesh-report save window, see section 7).

Rerun: `python benchmarks/ui/run_external_aero.py plate`, `... cylinder --re 40,20` and `... cylinder --re 40 --meshes quick --box big --budgets 8000` (a display with OpenGL and OpenFOAM are needed; the script takes
`C:\Github\simwb_solver.lock` around each solve). Numbers: `benchmarks/results/ui_external_aero.json`; numbered actions: `docs/benchmarks/transcripts/aero_plate.txt` and `aero_cylinder.txt` (the record of the last
invocation of each case; the cylinder was run in several invocations, one per Reynolds number and mesh, so the transcript holds the last of them); STEP files: `benchmarks/ui/cad_make_aero.py`. Air as the program has it: density 1.204 kg/m3, viscosity 1.825e-5 Pa s (nu = 1.516e-5 m2/s).
The Results cards show the drag force with 3 digits and Cd with 3 decimals; the split into friction and pressure is not on a card.

**References.**
- Blasius, H., "Grenzschichten in Fluessigkeiten mit kleiner Reibung", Zeitschrift fuer Mathematik und Physik 56 (1908) 1-37 (laminar flat plate, Cf = 1.328 / sqrt(Re_L)); see H. Schlichting and K. Gersten, *Boundary-Layer Theory*, 9th ed., Springer (2017), the chapter on the laminar flat plate.
- Dennis, S. C. R. and Chang, G.-Z., "Numerical solutions for steady flow past a circular cylinder at Reynolds numbers up to 100", Journal of Fluid Mechanics 42 (1970) 471-489 (Cd = 2.045 at Re = 20, 1.522 at Re = 40).
- Tritton, D. J., "Experiments on the flow past a circular cylinder at low Reynolds numbers", Journal of Fluid Mechanics 6 (1959) 547-567 (wind-tunnel drag measurements; its numbers were not re-read for this note).
- Abbott, I. H. and von Doenhoff, A. E., *Theory of Wing Sections*, Dover (1959); Ladson, C. L., "Effects of independent variation of Mach and Reynolds numbers on the low-speed aerodynamic characteristics of the NACA 0012 airfoil section", NASA TM-4074 (1988) (for the NACA 0012 case, which was not run).

**Summary.** The agreement is loose and is not claimed as a pass.

| case | reference | measured | error |
|---|---|---|---|
| laminar flat plate, Re_L = 1.98e5, friction force, coarse / medium mesh | Cf = 1.328 / sqrt(Re_L) = 0.002985 (Blasius) | 0.002930 / 0.003078 | -1.9 % / +3.1 % |
| same, from the drag card (friction + wedge pressure) | 0.002985 | 0.003060 / 0.003199 | +2.5 % / +7.2 % |
| circular cylinder, steady Re = 40, 0.59 M / 1.16 M cells | Cd = 1.522 (Dennis and Chang 1970) | 1.638 / 1.622 | +7.6 % / +6.5 % |
| circular cylinder, steady Re = 20, 0.59 M / 1.15 M cells | Cd = 2.045 (Dennis and Chang 1970) | 2.188 / 2.188 | +7.0 % / +7.0 % |
| cylinder Re = 40, air box twice as large (60 d up and down, 40 d to the sides), 0.59 M cells | 1.522 | 1.644 | +8.0 % (the same mesh size in the small box: +7.6 %) |
| NACA 0012 at low angle of attack | Abbott and von Doenhoff; Ladson | **not run**, see section 4 | |
| cylinder Re = 40, **after the corrections** (headless run of the example, one run), 0.59 M cells | 1.522 | 1.610 | +5.8 % |
| cylinder Re = 20, **after the corrections** (headless run of the example, one run), 0.59 M cells | 2.045 | 2.166 | +5.9 % |

The cylinder read 6.5 to 8 % high in every run of the record, and 5.8 to 5.9 % high after the corrections of section 2. That is an error bar of this setup, not a pass. Section 3 and 5 say what was tested (box size: no effect; mesh: small effect) and what was not.

## 1. Laminar flat plate: Blasius friction

**Reference.** Mean skin-friction coefficient of a flat plate of length L in laminar flow, `Cf = 1.328 / sqrt(Re_L)` (Blasius 1908; H. Schlichting and K. Gersten, *Boundary-Layer Theory*), with the friction force on both faces
`F = Cf * q * 2 L B`. Plate: L = 1 m, B = 0.5 m, 4 mm thick with 50 mm wedges at both ends (half-angle 2.3 degrees), air at 3 m/s: Re_L = 1.979e5, q = 5.418 Pa, Cf = 0.0029853, friction force 0.016174 N. The plate has a finite width, so its side
edges and the pressure drag of the wedge ends are not in the law.

**Steps a person takes (from `transcripts/aero_plate.txt`).** New study **External aerodynamics**; File > Import the STEP; Geometry (**Air box** and **Show all** show the air volume); Setup: *Flow model* = laminar, *Flow speed* = 3, *Max iterations* 1500;
Mesh: preset button, *Smart sizing* off, *Wall layers*: 12 layers growing by 1.2, *Edge refinement*: *Refine sharp edges*, factor 6; *Advanced sizes*: *Show the planned cell sizes*; *Memory budget*: MB, 6000;
*Generate mesh*; the cut through the mesh coloured by cell size and by quality; the layers drawn on the plate; Solve > *Run the simulation*; Results > Summary: drag card, wall layers and y+ block, *Show y+ on the walls*.

| mesh | cells | wall layers made (layer step) | Cf from friction force | error | Cf from drag card | error | y+ (mean, 95 % below, highest, share below 5) | solve |
|---|---|---|---|---|---|---|---|---|
| coarse | 101,975 | 8.03 of 12 (83 % of planned thickness) | 0.0029299 | -1.86 % | 0.003060 (0.0166 N) | +2.5 % | 2, 9, 25, 90 % | 86 s, 511 iterations |
| medium | 170,174 | 6.01 of 12 (70 %) | 0.0030782 | +3.11 % | 0.003199 (0.0173 N) | +7.2 % | 3, 11, 23, 79 % | 112 s, 506 iterations |

Both runs stopped by the app's stopping rule ("Stop when forces settle", default 0.2 %); they are flagged converged by it, the residuals are not below their targets. (In that version the smallest limit of the total-force test was a fixed 1e-4 N, about 0.6 % of this drag, not 0.2 %. The limit is now relative; these runs were not repeated.) **The friction error changes sign between the meshes**, so it is not converging from one side.
Seven runs of the coarse settings (the mesh is rebuilt each time) gave -3.2, -2.2, -1.8, -2.5, -2.7, -1.5 and -1.9 %, four runs of the medium settings +3.0, +3.4, +1.4 and +3.1 %: the scatter of the rebuilt mesh is about 1.5 percentage points, and the
two meshes differ by much more than that. The medium mesh kept fewer of its 12 layers than the coarse one in the runs where it was recorded (5.9, 8.4 and 6.0 of 12 in three runs); the run with 8.4 layers was the one with +1.4 %. That is a pattern in three runs, not a proof.

**Warnings the program gave on these meshes, and what they could do to the result.**
- *Maximum non-orthogonality 78 degrees on both meshes* (the Mesh step shows the warning triangle and the message "can make OpenFOAM unstable"; the layer panel says "the solver may need more correctors"). The meshes ran and the solver converged by its rule, but cells of 78 degrees degrade the accuracy of the gradients and of the pressure and viscous fluxes, mainly in the tetrahedra
  around the leading edge where the wedge meets the layers. It could bias the friction in either direction by an amount that was not measured here; it is a plausible part of the 1.5-point scatter between rebuilds.
- *Mesh advisor* (the card that scores the mesh against rules of thumb; Smart sizing was off, so it grades the old sizing): score 0.65 (coarse) and 0.70 (medium) with 3 checks failed each, among them *cells across the thinnest part* 0.9 and 1.0 (target at least 4: the 4 mm plate is one cell thick in the air-box mesh; the program says to size the thin faces) and *wake* cells 24.6 % and 22.3 % of the plate length (target at most 8 %). A coarse wake mostly affects pressure and form drag, so it matters little for the friction force used in the table and more for the drag-card figures.
- *Layer step*: "only 96 % of the wall got layers ... 4 layers of this growth fit across the 4 mm part" and, in the y+ block, only 79 % of the medium wall below y+ 5 ("a laminar run wants the first cell inside the viscous sub-layer"). A first cell above y+ 5 over a fifth of the wall under-resolves the laminar boundary layer; that is consistent with the medium mesh differing from the coarse one but is not isolated.

Pictures (each is a window picture; read the step tab and the panel on the left):

![Geometry step: the flat plate imported from the STEP file, 14 faces and one body, with the move and turn gizmo (three rings and arrows) around it, and the plate itself lying flat with its two 50 mm wedge ends.](img/aero_plate_1_geometry.jpg)

![Geometry step with Air box ticked and Show all pressed: the translucent air volume (x from -16000 to 9000 mm, y from -8250 to 8250 mm, z from -8002 to 8002 mm in the boxes of the panel) with the 1 m plate as a small grey sliver at its middle.](img/aero_plate_1b_air_volume.jpg)

![Setup step: the panel is scrolled to its lower part and shows Analysis steady, Stop when forces settle 0.2 %, Time limit 0, CPU cores 0 and, under Advanced settings, Flow model laminar; in the 3D view the plate lies beside a blue arrow with the label Air 3 m/s, pitch 0, sideslip 0 (the Flow speed box itself is scrolled out of this picture).](img/aero_plate_2_setup.jpg)

![Mesh step, coarse, before meshing: Show the planned cell sizes is ticked and the plate is coloured by planned cell size (scale 4.17 to 25 mm), small at the edges of the plate and 25 mm on its faces; the panel gives the estimate of about 140,000 cells and 870 MB with the memory budget off.](img/aero_plate_coarse_3a_size_preview.jpg)

![Mesh step, coarse: the memory budget set to MB 6000 and the estimate under it, about 140,000 cells and 870 MB, with the green line that the mesh fits the budget of 5.9 GB (the real mesh had 101,975 cells, 27 % fewer than the estimate).](img/aero_plate_coarse_3b_budget.jpg)

![Mesh step, coarse, after Generate mesh (101,975 cells): a cut at y = 0 (looking along the plate) coloured by cell size, 5.45 to 2,190 mm, with its histogram in the panel; the plate is the small dense spot, and the warning triangle on the Mesh tab and the message in the output panel say maximum non-orthogonality 78 degrees.](img/aero_plate_coarse_4_mesh_cut_size.jpg)

![Mesh step, coarse: the same cut coloured by cell quality (0 to 1) with the quality histogram: most cells are between 0.6 and 1, with a thin tail of poor cells; the warning about 78 degrees non-orthogonality is still in the output panel.](img/aero_plate_coarse_4b_mesh_cut_quality.jpg)

![Mesh step, coarse: wall layers drawn on a cut at x = 500 mm through the plate, seen end-on; the legend lists Tetrahedra and Layer 1 to Layer 9 and further, the prism layers wrap the 4 mm plate, and the panel warns that the largest non-orthogonality is 78 degrees and the solver may need more correctors.](img/aero_plate_coarse_4c_layers.jpg)

![Results step, coarse: Summary tab, residual history, the drag force card 0.0166 N and the Drag area card 30.6 cm2 with Cd 1.530 on the projected frontal area (a Cd on the 20 cm2 edge area, not on the wetted area; it is not comparable with Cf).](img/aero_plate_5_results_coarse.jpg)

![Results step, coarse: Wall layers and y+ block: 90 % of the wall has y+ below 5, layers 8.03 of 12 (83 % of the planned thickness), y+ mean 2, 95 % of the wall below 9, highest 25; Show y+ on the walls was pressed (the wall is a thin line at this scale, the bars are the readable result).](img/aero_plate_6_yplus_coarse.jpg)

![Mesh step, medium, before meshing: the planned cell sizes drawn on the plate (scale 2.6 to 15.6 mm) and the budget panel (6000 MB, about 240,000 cells, 950 MB, fits); the outline still lists the coarse mesh as out of date because the preset was changed.](img/aero_plate_medium_3a_size_preview.jpg)

![Mesh step, medium, after Generate mesh (170,174 cells): the cut at y = 0 coloured by cell size, 3.5 to 1,880 mm, with its histogram; compare with the coarse cut: the dense spot at the plate is larger.](img/aero_plate_medium_4_mesh_cut_size.jpg)

![Mesh step, medium: the same cut coloured by cell quality with the quality histogram, similar to the coarse mesh; the warning about 78 degrees non-orthogonality is in the output panel.](img/aero_plate_medium_4b_mesh_cut_quality.jpg)

![Mesh step, medium: wall layers on the cut at x = 500 mm; the panel says 12 layers made on 95.9 % of the wall faces, 6 of 12 on average (70 % of the planned thickness), with the warning that a layer from each side of the 4 mm part runs into the other, and the 78 degree warning; the layers are visibly thinner than on the coarse mesh.](img/aero_plate_medium_4c_layers.jpg)

![Results step, medium: Summary tab, drag force card 0.0173 N and Drag area card 32 cm2 with Cd 1.600 on the projected frontal area; the residual history and the line that the forces stopped changing are above.](img/aero_plate_5_results_medium.jpg)

![Results step, medium: Wall layers and y+ block with the warning that only 79 % of the wall has y+ below 5 (a laminar run wants the first cell inside the viscous sub-layer), layers 6.01 of 12 (70 %), y+ mean 3, 95 % below 11, highest 23.](img/aero_plate_6_yplus_medium.jpg)

## 2. Circular cylinder, steady flow at Re = 20 and 40

**Reference.** Drag coefficient of a circular cylinder in steady laminar flow, `Cd = D / (q d)` with the total drag per length: Dennis and Chang, J. Fluid Mech. 42 (1970) 471: Cd = 2.045 at Re = 20 and 1.522 at Re = 40
(numerical, unbounded flow). Wind- and water-tunnel measurements (Tritton, J. Fluid Mech. 6 (1959) 547) are quoted in the literature a few percent above these, about 1.5 to 1.6 at Re = 40 (the paper was not re-read for this note).
Re = U d / nu with d = 10 mm: U = 0.03032 m/s (Re = 20) and 0.06064 m/s (Re = 40).

**How "two-dimensional" is made, and what that costs.** The program meshes a body only inside an air box that encloses it with 2 % of its largest size to spare, so an endless cylinder cannot be set up. The slice used: a cylinder 100 mm long (10 d) in an air box 105 mm wide;
the two side faces of the box and the two end faces of the cylinder get **Slip wall (frictionless)** (so there is no friction on them). The 2.5 mm gap between each cylinder end and the box wall is a small bypass, slip on both sides, that is not part of the idealised 2D flow and may let a little air past the cylinder ends.
The other box faces are the free stream: 40 d upstream, 20 d downstream, 20 d to each side (blockage 1/40 = 2.5 %). The stream goes toward -x, so upstream is at +x (the box is x -200 to 400 mm). The drag area is d times 100 mm (the card's projected frontal area, 10 cm2).

**Steps (from `transcripts/aero_cylinder.txt`).** New External aerodynamics study; import the cylinder; Geometry: type the six box sizes in the boxes of *Air volume*, **Apply**, *Air box* and *Show all*; Setup: *Flow model* laminar, *Flow speed*, *Free-stream turbulence* 0.1;
click the two side faces of the box (Ctrl for the second) and choose *Slip wall (frictionless)* in the *Add boundary condition* box; hide the air box, *Fit*, click the two end faces of the cylinder and do the same; Mesh: preset, *Smart sizing* on, no wall layers (see section 6),
*Show the planned cell sizes*, *Memory budget* MB (5000 for the quick mesh, 8000 for the medium one); Generate; cut; Solve; Results: Summary cards, y+ block, Display > Velocity.

| Re | mesh (preset) | cells | wall / near-field cell size | Cd from the card | Cd from the force | reference | error | pressure share of the drag | solve |
|---|---|---|---|---|---|---|---|---|---|
| 40 | quick | 586,027 | 0.25 / 0.75 mm | 1.641 | 1.6381 | 1.522 | +7.6 % | 63 % | 234 s |
| 40 | medium | 1,155,323 | 0.211 / 0.63 mm | 1.625 | 1.6216 | 1.522 | +6.5 % | 63 % | 469 s |
| 20 | quick | 587,666 | 0.25 / 0.75 mm | 2.192 | 2.1881 | 2.045 | +7.0 % | 58 % | 243 s |
| 20 | medium | 1,148,428 | 0.212 / 0.64 mm | 2.192 | 2.1875 | 2.045 | +7.0 % | 58 % | 408 s |
| 40, box twice as large | quick | 587,109 | 0.25 / 0.75 mm | 1.647 | 1.6438 | 1.522 | +8.0 % | 63 % | 236 s |

All runs stopped near 500 iterations by the stopping rule (flagged converged; residuals not below their targets; the residual curves are still falling slowly in the pictures). **The rule of that version did not really test these forces:** its smallest limit was a fixed 1e-4 N for the total force, above the whole drag (about 1.2e-6 and 3.6e-6 N), and 1e-6 N for the friction force. Both limits are now relative (see *After the corrections* below). The wall y+ is below 1 everywhere (no wall layers; the first cell is the 0.2 mm surface cell).

**The two resolutions are a genuine pair this time.** (At a first attempt a 5000 MB budget coarsened the bulk of the medium mesh until both meshes were about half a million cells; that pair is not used.) Doubling the cells changes Cd by -1.0 % at Re = 40 and by 0.0 % at Re = 20; that is
too few points to extrapolate, and the change at Re = 40 is smaller than the 6.5 % offset from the reference.

**Warnings the program gave on the cylinder meshes, and what they could do.** The Mesh advisor scores every one of these meshes 0.60 (5 checks ok, 2 to look at, 3 failed): *wall cells* 0.3 mm = 2.8 % of the body length (medium 0.2 mm = 2.4 %; target at most 1.5 %: warning); *near field* cells up to 1.1 mm = 10.5 % of the length (medium 8.7 %; target at most 5 %: failed);
*wake* cells up to 1.8 mm = 18 % of the length (medium 15 %; target at most 8 %: failed); *distance to the domain walls* upstream 19, sides 0, downstream 19 body lengths (target 8, 8, 15; "sides 0" is the 105 mm slab by construction: failed). The advisor says "the wake carries the drag", and 63 % of this drag is pressure drag: a wake and a near
field coarser than the program's own targets are a plausible reason for part of the 6 to 8 % excess. The medium meshes are finer in the near field (0.9 mm instead of 1.1 mm) and the wake (1.5 instead of 1.8 mm) but still fail the targets, so the test of this explanation has not been done. The largest non-orthogonality of the quick mesh was 54 degrees; the quality verdict was "good: no poor cells".

**The wake and domain checks above are not reliable** (issue 82). The version of these runs took a stream of 0.1 m/s or less for the downwash of a hovering rotor craft: the wake box of Smart sizing was below the cylinder (along -z), and the advisor measured the wake and the domain distances along z. This is fixed (the direction is now the free stream, -x).

**After the corrections.** Measured on 2026-12-08 at commit 057d3a2 (version 0.4.0 plus the two corrections): a **headless** run of each example *Benchmark: circular cylinder* as it sets itself up (quick preset, Smart sizing, 5000 MB budget), **one run each**. This is not the through-window record above: no pictures, no transcript, no medium mesh, no larger box.

| Re | cells | iterations | drag force | Cd | vs Dennis and Chang | vs Fornberg |
|---|---|---|---|---|---|---|
| 40 | 587,511 | 611 | 3.565e-6 N | 1.610 | +5.8 % | +7.5 % (1.4980) |
| 20 | 586,205 | 800 | 1.199e-6 N | 2.166 | +5.9 % | +8.3 % (2.0001) |

Both stopped by the stopping rule (residual targets not reached). The advisor measured upstream 39, sides 0, downstream 19 body lengths; near field 10.5 % and wake 18.2 % of the length (both still failed). The wake box and the stop rule changed together: how much of the change in Cd is due to each was not measured.

Pictures (Re = 40 first, then Re = 20; the larger-box run's pictures are not kept). The line "Mesh: Adding the wall layers" in the output panel of these pictures is a generic message of the mesh step; the cylinder runs had no wall layers (the y+ block says "This run had no wall layers" and the layer summary reads "No layers"):

![Geometry step (Re 40): the cylinder, a small rod at the middle, inside the translucent air box 600 mm by 105 mm by 400 mm whose six sizes are typed in the boxes of the Air volume panel (x -200 to 400, y -52.5 to 52.5, z -200 to 200).](img/aero_cylinder_re40_1_geometry_air.jpg)

![Setup step (Re 40): the two Slip wall (frictionless) condition cards, 2 faces each (the side faces of the box and the end faces of the cylinder), are legible in the panel; the labels drawn in the 3D view (Air 0.06064 m/s, Free stream in/out, Slip wall) overlap each other and are not legible here.](img/aero_cylinder_re40_2_setup.jpg)

![Mesh step (Re 40, quick) before meshing: the cylinder coloured by planned cell size (scale 0.25 to 0.252 mm, so uniform 0.25 mm on the wall); the panel gives the estimate of about 1.1 million cells and 4.1 GB with the memory budget off, and the line walls 0.25 mm, near the body 0.75 mm, far away 50 mm, growth 1.3.](img/aero_cylinder_re40_quick_3a_size_preview.jpg)

![Mesh step (Re 40, quick): memory budget MB 5000, estimate about 1.1 million cells and 4.1 GB, green line that the mesh fits the budget of 4.9 GB (the real mesh had 586,027 cells, about half the estimate); the 3D view is zoomed on the cylinder inside the air box.](img/aero_cylinder_re40_quick_3b_budget.jpg)

![Mesh step (Re 40, quick, 586,027 cells): a cut at y = 0 coloured by cell size, 0.256 to 5.24 mm, with its histogram (0.165 to 78.8 mm); the cylinder is the small dense spot right of the middle and the cells grow outward to the walls of the box.](img/aero_cylinder_re40_quick_4_mesh_cut_size.jpg)

![Mesh step (Re 40, quick): the same cut coloured by cell quality (0 to 1) with the quality histogram, which has most cells above 0.6 and a short low tail.](img/aero_cylinder_re40_quick_4b_mesh_cut_quality.jpg)

![Results step (Re 40, quick): Summary tab, drag force card 3.63e-06 N at 0.06064 m/s and the Drag area card 16.4 cm2 with Cd 1.641 on the projected frontal area, over the velocity field with the wake behind the cylinder; the line above the cards says the mesh is quick-look quality.](img/aero_cylinder_re40_5_results_quick.jpg)

![Results step (Re 40, quick): the Wall layers and y+ block scrolled to the last patches: every patch (slip walls and the cylinder body, 31.4 cm2) is 100 % below y+ 5 and the numbers read y+ mean 0, highest 0 (rounded; the true mean is 0.09); the 3D view still shows the velocity field, the wall colouring is not readable at this scale.](img/aero_cylinder_re40_6_yplus_quick.jpg)

![Mesh step (Re 40, medium) before meshing: the planned cell sizes (0.211 to 0.22 mm on the cylinder) and, in the panel, the advisor card of the previous mesh with Mesh score 0.60, wall cells 2.8 % of the length (warning), near field and wake failed (10.5 % and 18.1 % against 5 and 8 %), distance to the domain walls failed.](img/aero_cylinder_re40_medium_3a_size_preview.jpg)

![Mesh step (Re 40, medium): memory budget MB 8000; the line says Budget on: the bulk is coarsened (far field 50 to 87.8 mm, near field 0.632 to 0.988 mm, wake 1.05 to 1.65 mm, growth 1.2 to 1.3) to fit 4.9 GB, about 1.2 million cells (the real mesh had 1,155,323 cells).](img/aero_cylinder_re40_medium_3b_budget.jpg)

![Mesh step (Re 40, medium, 1,155,323 cells): the cut at y = 0 coloured by cell size, 0.22 to 5.04 mm, around the dense spot of the cylinder; the panel is scrolled to the end of the quality report (cells: 1,155,323). The advisor score of this mesh, 0.60 with 3 checks failed, is in the JSON, not in this picture.](img/aero_cylinder_re40_medium_4_mesh_cut_size.jpg)

![Mesh step (Re 40, medium): the same cut coloured by cell quality (0 to 1), most cells blue to green.](img/aero_cylinder_re40_medium_4b_mesh_cut_quality.jpg)

![Results step (Re 40, medium): Summary tab, drag force card 3.59e-06 N and the Drag area card 16.2 cm2 with Cd 1.625 on the projected frontal area, residual history above; the velocity field behind the cylinder shows the wake.](img/aero_cylinder_re40_5_results_medium.jpg)

![Results step (Re 40, medium): wall block scrolled to the end: 100 % below y+ 5 on every patch, y+ mean shown as 0 (true value 0.07); the 3D view is the velocity field, the wall y+ colouring is not distinguishable here.](img/aero_cylinder_re40_6_yplus_medium.jpg)

![Results step (Re 40, medium): Display tab with Field = Velocity, range 0 to 0.0702 m/s: the slow wake (blue and green) lies behind the cylinder to the upper left, the free stream (orange) is about 0.06 m/s.](img/aero_cylinder_re40_7_velocity_medium.jpg)

![Geometry step (Re 20): the same air box and cylinder as Re 40 in a study named Cylinder Re 20, sizes typed in the Air volume boxes.](img/aero_cylinder_re20_1_geometry_air.jpg)

![Setup step (Re 20): the two slip wall condition cards (2 faces each) are legible; the labels in the 3D view (Air 0.03032 m/s, Free stream in) overlap and are not legible.](img/aero_cylinder_re20_2_setup.jpg)

![Mesh step (Re 20, quick) before meshing: the cylinder coloured by planned cell size (0.25 to 0.252 mm), estimate about 1.1 million cells, 4.1 GB, budget off; the sizes follow the geometry and are the same as for Re 40.](img/aero_cylinder_re20_quick_3a_size_preview.jpg)

![Mesh step (Re 20, quick): memory budget MB 5000, estimate about 1.1 million cells and 4.1 GB, line that the mesh fits the budget of 4.9 GB.](img/aero_cylinder_re20_quick_3b_budget.jpg)

![Mesh step (Re 20, quick, 587,666 cells): the cut at y = 0 coloured by cell size, 0.256 to 5.23 mm, with its histogram (0.172 to 85 mm).](img/aero_cylinder_re20_quick_4_mesh_cut_size.jpg)

![Mesh step (Re 20, quick): the cut coloured by cell quality (0 to 1) with its histogram, most cells above 0.6.](img/aero_cylinder_re20_quick_4b_mesh_cut_quality.jpg)

![Results step (Re 20, quick): drag force card 1.21e-06 N at 0.03032 m/s, Drag area card 21.9 cm2 with Cd 2.192 on the projected frontal area; the velocity range is 0 to 0.034 m/s.](img/aero_cylinder_re20_5_results_quick.jpg)

![Results step (Re 20, quick): wall block at the last patches: 100 % below y+ 5, y+ shown as 0 (true mean 0.055).](img/aero_cylinder_re20_6_yplus_quick.jpg)

![Results step (Re 20, quick): Display tab, Field = Velocity, range 0 to 0.0346 m/s, the slow wake behind the cylinder.](img/aero_cylinder_re20_7_velocity_quick.jpg)

![Mesh step (Re 20, medium) before meshing: the planned cell sizes on the cylinder, 0.212 to 0.221 mm; this picture was taken in an earlier attempt of the same step at the same settings (the final run skipped the preview because the toggle could not be clicked, see section 7), and the panel is collapsed to its first button.](img/aero_cylinder_re20_medium_3a_size_preview.jpg)

![Mesh step (Re 20, medium): the Resolution button Medium is selected with Smart sizing on (wall 0.213 mm, near field 0.638 mm, about 1,344k cells in these zones, coarsened to fit the free memory); the air box with the cylinder is shown, the memory budget is below the visible part.](img/aero_cylinder_re20_medium_3b_budget.jpg)

![Mesh step (Re 20, medium, 1,148,428 cells): the cut at y = 0 coloured by cell size, 0.221 to 5.05 mm; the budget panel reads MB 8000, about 1.8 million cells and 6.9 GB estimated, fits the budget of 7.8 GB (the real mesh had 1,148,428 cells).](img/aero_cylinder_re20_medium_4_mesh_cut_size.jpg)

![Mesh step (Re 20, medium): the cut coloured by cell quality with the quality histogram; the colour buttons (Quality, Cell size, Region, Aspect ratio, Size jump, Cell volume) are in the panel.](img/aero_cylinder_re20_medium_4b_mesh_cut_quality.jpg)

![Results step (Re 20, medium): drag force card 1.21e-06 N, Drag area card 21.9 cm2 with Cd 2.192, the residual history and the green line that the forces stopped changing.](img/aero_cylinder_re20_5_results_medium.jpg)

![Results step (Re 20, medium): wall block, Show y+ on the walls highlighted (pressed): every patch 100 % below y+ 5, y+ mean shown as 0; the 3D view is the velocity field.](img/aero_cylinder_re20_6_yplus_medium.jpg)

![Results step (Re 20, medium): Display tab, Field = Velocity, range 0 to 0.0349 m/s, the slow wake behind the cylinder.](img/aero_cylinder_re20_7_velocity_medium.jpg)

## 3. The test of the +7 % (air box size)

One run at Re = 40 with the quick preset in an air box twice as large in x and z (x -600 to 600 mm = 60 d each way, z -400 to 400 mm = 40 d to each side, blockage 1.25 %), through the window (Geometry > typed sizes > Apply; the two slip conditions had been set on the standard box first, because the end faces of the cylinder are too
small to click in the big box; the conditions kept their faces 2, 4 and 8, 9 after the box was enlarged, read from the project after the step). Result: Cd = 1.6438 (+8.0 %) against 1.6381 (+7.6 %) in the standard box with the same cell size. **The size of the air box is not the cause of the offset** (it moves Cd by +0.35 %, the wrong way, and that is within the 1.5-point rebuild scatter seen on the plate).
The remaining candidates were not isolated: the resolution of the near field and wake (section 2: the advisor fails both; doubling the cell count moved Cd by -1 %), the 2.5 mm bypass gap at the cylinder ends, the 100 mm span with slip ends, the stop rule ending a still-converging steady run at about 500 iterations, and the free-stream far-field condition on the box.

## 4. NACA 0012 at low angle of attack: not run

Not run, for reasons that are results of this work. (1) The published data (Abbott and von Doenhoff 1959; Ladson, NASA TM-4074) are at chord Reynolds numbers 3e6 and up; with the program's limit of 100 m/s that needs a 1 m chord and a
two-dimensional slice like section 2 at wall-resolving (y+ near 1) cell sizes, which would be several million cells; the cylinder slice already needs 0.6 to 1.2 million cells and 4 to 7 GB. (2) Wall layers could not be used on the slab models (section 6, defect 2), and wall functions at Re = 3e6 are not what the data are for.
(3) The time left. The STEP file (`benchmarks/ui/cad/naca0012_c1000_span50.step`, made by `cad_make_aero.py`) exists; there is no runner code for it.

## 5. What is unproven, what is loose

- **Cylinder: +6.5 to +8.0 % in every run of the record, +5.8 and +5.9 % after the corrections (one run each).** Tested: the air box size (no effect, section 3); the mesh (two cell counts per Reynolds number; -1.0 % and 0.0 %). Not tested: a near-field and wake refinement that passes the advisor's targets (needs several million cells), the end-gap bypass, the stop rule, the far-field condition. Dennis and Chang's value is for unbounded flow; measured values are a few percent higher, and ours is still above those.
- **Plate: friction error -1.9 % (coarse) and +3.1 % (medium)**, scatter between rebuilds of one setting about 1.5 points, sign change between the meshes, 78 degree non-orthogonality on both. The drag-card figure includes the wedge pressure drag (4 % of the total) and is not comparable with Blasius.
- **The y+ view**: "Show y+ on the walls" changes the colouring of the walls in the 3D view, but at these picture scales the wall is a thin line or a small rod and the colouring cannot be read; the bars in the panel are the readable result. On the cylinder the panel prints y+ rounded to whole numbers (0).
- **Estimate against the real mesh** (the estimate line and the memory budget): coarse plate estimated 140,000 cells (real 101,975, +37 %), medium plate 240,000 (170,174, +41 %), quick cylinder 1.1 million (586,027, +88 %), medium cylinder at Re 40 (budget-coarsened) 1.2 million (1,155,323, +4 %), Re 20 medium 1.8 million (1,148,428, +57 %). The estimate is an upper range for these meshes, accurate only after the budget coarsened the bulk. The memory use of the runs was not measured against the estimate. The budget did what it says (coarsened far field, near field, wake and growth to fit) and kept the wall sizes.
- **Each setting was solved once** except the plate coarse and medium (the repeats listed in section 1); the cylinder scatter between rebuilds was not measured.

## 6. Product defects

1. **Fixed (commit "External aero: a body without rotors in a slow stream (< 1 m/s) ...", test `tests/test_aero_low_speed.py`, fails without the fix at 0.06 and 0.5 m/s).** Below 1 m/s the case writer used the open boundary at ambient total pressure meant for a hovering rotor craft, even with no rotor: nothing drove the flow, the stream decayed in the air box and the cylinder drag came out 60 times too small (Cd 0.024 instead of 1.6) with the run flagged converged and no warning. The fix keeps the hover boundary only when there are rotors.
2. **Not fixed, trigger not found:** a mesh made with Smart sizing and 10 wall layers on the cylinder slab passes `checkMesh` and then `simpleFoam` exits in the first iteration, right after the velocity equations of iteration 1, with exit code 3 and no message (four times in parallel with 8 processes at 0.18 to 0.52 million cells, once serial at 0.52 million cells after a 12-minute wait); in the first case the layer step added only 33 cells to a mesh of 471,268 cells, so the layers were almost entirely not made. The same case without layers solves. Layers on the flat plate work. Not investigated further in this round (what differs: curved wall, slip walls and a 2.5 mm gap next to the wall, very small cells); the app reports only "OpenFOAM run failed". A direct run of `simpleFoam` on the failed case to read its error was not possible (it was refused by the permission system).
3. **Not fixed:** the air box must enclose the part by 2 % of its largest size, so a true two-dimensional (spanning or periodic) body cannot be set up; the slip-wall slice of section 2 is the workaround, and in a large box the end faces of the part cannot be clicked in the 3D view (they are about 10 pixels).
4. **Not fixed:** the native save window of *Mesh report (HTML)* stayed open twice (for hours) while the helper that answers it with Win32 messages ran; the export worked in earlier runs (reports of 212 to 300 KB) and the final runs left it out (section 7).
5. Driver, not the program: a check box only takes a click on its box or its text, not on the empty width to the right; `benchmarks/ui/driver.py` now clicks on the box.

## 7. Mesh features used through the window, and what was not

Used: size preview (*Show the planned cell sizes*; in the final Re 20 medium run the toggle could not be clicked ("nothing is under the pointer", twice in a row), so that preview picture is from an earlier attempt), edge refinement (*Refine sharp edges*, plate), wall layers (plate; the cylinder runs had none), memory budget (*MB*),
the cut with the cell-size histogram, the quality cut and histogram, the advisor card, the wall layers and y+ block with *Show y+ on the walls*. **The mesh report (HTML) export** worked in earlier runs of these cases (212 to 300 KB, saved to the temporary folder) but not in the final runs: the save window did not accept the helper's answer twice and the final runs were made without the export
(`AERO_NO_REPORT=1`); no report is kept in the repository. Not exercised: NACA 0012.
