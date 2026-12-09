# Version 0.4.1 beta 1

The first test version after 0.4.0. It fixes eight issues of the Mesh step, flow meshing, vibration, CalculiX and topology optimisation.

## What is new since 0.4.0
- **Mesh step: pick faces after meshing (#67).**
  - The model replaces the mesh while you pick faces. The mesh comes back when you press **Done**.
  - **Size them** and **Regenerate mesh** are in the bar under the 3D view. A mesh that is out of date says so there.
  - Picking and a refinement region move do not run together: starting one ends the other.
- **Mesh step: flat cut (#83).**
  - The cut slices the mesh at the plane. Each cell on the cut face keeps its own colour and outline.
  - **Flat cut** and **Whole cells** are in the Section bar above the 3D view. They are greyed when only some cells are shown.
  - Moving the cut on a 1 million cell hex-dominant mesh takes about 1.7 s instead of 5 s.
- **Slow flows (#82).**
  - Without rotors, the stream keeps its direction at every speed above 0. Below 0.1 m/s the wake box was put under the body.
  - The first wall layer and the y+ readouts use the real speed.
  - If the flow is too slow for wall functions, the layer summary, the advisor and the layer result say so, in plain words.
  - The layer summary, the advisor, the scorecard and the run use one length: the length of the body along the flow. Before, the summary used the largest side of the body.
  - After **Use the recommended setup**, the advisor says "Your layers are kept" for layers you set by hand. It shows the slow-flow warning only for the layers the run will use.
  - In Simple mode the Mesh step shows the advisor and its slow-flow text. The wall-layer settings and their readouts are in Expert mode only.
- **Stop when forces settle.** The smallest limit now scales with the dynamic pressure and the area. A tiny force (a small cylinder at Re 40) no longer counts as settled while it still changes.
- **Vibration (#66).** A free-free part solves on fine meshes (checked from 4,900 to 42,800 cells). The rigid-body motions are taken out of the eigen-solver.
- **CalculiX (#68).** One frictionless support can have faces with different axis directions. A tilted or curved face is still refused, and the message names it.
- **Topology optimisation.**
  - Save as STL and STEP keep the volume of each piece (#77). The status bar gives the volume of the file.
  - The same setup gives the same mesh, and so the same shape (#76).
  - The mass ends on the target (#78). If it does not, the headline says so.
  - One frictionless support on several faces now holds each face. Before, an edge node was held along a diagonal.

## Changed behaviour
- Topology studies are meshed on one processor core. Their meshes differ from those of 0.4.0. A saved study keeps its mesh.
- Meshes and scorecards of no-rotor flows at 0.1 m/s or less change. A saved scorecard of such a study is scored again.
- Small-force runs can take more iterations to stop. A saved run may now be reported as not converged.
- Vibration: loose parts on a mirror plane are refused. A part held only by mirror planes gives exactly the number of modes you asked for.
- The cylinder examples (Re 20 and 40) give about 6 % above Dennis and Chang, one run each without the window. The README and the PDF still show the earlier release.

## Known limits of this change
- The topology optimiser can still settle in a poorer design for some shapes.
- CalculiX vibration with only a mirror plane lists the rigid motions as vibration modes.
- A slender part (about 500 to 1 or thinner) can still be refused by the vibration accuracy check.
- The hex-dominant mesher adds a wake box only at 1 m/s or more.
- Whole cells at the lowest end of the cut slider shows very little on a tetrahedral mesh.
- Commits of this beta have no `Signed-off-by` line.

# Version 0.4.0 beta 14

The fourteenth test version. Transient runs show the time step in Setup, and the saved results are set in steps or frames.

## What is new since beta 13
- **Time step** is directly below **End time** (Simple and Expert). 0 = automatic.
  - Setup shows the number of steps. Heat conduction also gets a suggested step with **Use it**.
  - A fixed step in a flow study gets a warning: the solver does not adjust it, and a large one makes the run fail.
- **Save results every N steps** and **Frames to save** work each other out. Setup shows the time between results and the disk space they take.
- **Stop and save results**: the Stop button no longer keeps the words of a topology run.

## Known limits of this change
- With an automatic step, the number of steps in a flow study is an estimate. It can be wrong by a large factor.
- The **Expected run time** on the Solve step uses the same kind of estimate. It was 20 times too low on one wing with very small cells.

# Version 0.4.0 beta 13

The thirteenth test version. The shape check of topology optimisation can run at several thresholds at once.

## What is new since beta 12
- **Check at 30, 50 and 70 %** (topology optimisation, **Results**).
  - The shape check at these thresholds and at the slider's, in one table: stress, safety factor, movement, stiffness kept, loaded area.
  - The solid part is solved once. A threshold that cannot be checked is listed with the reason.

## Known limits of this change
- It takes a few times as long as one check, and does not use CalculiX.

# Version 0.4.0 beta 12

The twelfth test version. Topology optimisation has a second optimiser, beso, and the shape is drawn without saw teeth.

## What is new since beta 11
- **A second optimiser: beso (slower)** (Expert mode, **Setup**, **Advanced settings**, **Optimiser**).
  - [beso](https://github.com/calculix/beso) is a separate open-source program (LGPL-3.0). It removes whole elements and solves with CalculiX.
  - **Solve** installs it once (**Install beso**). It has its own size and memory check and says how long a run can take.
  - A run may use 95 % of the free memory.
- **Switch to beso.** When the mesh is too large for the built-in optimiser and beso can run it, **Solve** says so, with the time and memory.
- **No saw teeth.** The 3D view, STL and STEP smooth the line where a cut meets the part's faces. The numbers use the unsmoothed elements.
- **Spikes at supports and loads.**
  - beso keeps at least one extra solid layer there.
  - A run now says when cells of the kept skin hang loose.

## Known limits of this change
- **beso is slow and often weaker.** On the thin camera mount: 30 minutes and 54 % stiffness kept, against 2 minutes and 76 % for the built-in optimiser (measured before the extra layer).
- **beso needs much memory** for its filter: about 4 GB at 100,000 elements (estimate).
- **The extra layer is not free.** It counts in the mass to keep. In one bracket with its whole back face fixed, the stiffness kept fell from 39 % to 16 % (built-in optimiser with the layer set to 1).
- **The built-in optimiser can still show spikes**, because it keeps no extra layer by default. Set **Extra solid layers round supports and loads** to 1, or keep the shape as it is.
- The built-in optimiser's own mesh limit is unchanged.
- The installer does not install beso.

# Version 0.4.0 beta 11

The eleventh test version. The mesh picture is ready when the mesh job ends, in every module.

## What is new since beta 10
- **A fast mesh preview in every module.** When the mesh job ends, the Mesh step shows the mesh at once, coloured by cell quality. Before, the window worked the picture out after the job and froze for seconds on a large mesh.
  - The mesh job prepares the picture and the cell measurements before the status turns "ready". Heat, structure, modal, CHT, external aerodynamics (tetrahedral and hex-dominant) and topology optimisation use the same path.
  - Topology optimisation: the check of the Solve step (size, memory) is also made by the mesh job. The Solve step opens with no wait.
  - The outside of the mesh and the cell-to-face search are about 5 times faster. The result is the same.
  - A redraw of the same view takes 10 ms, not seconds.
- **A drawing failure is shown.** The message "Cannot draw the mesh: ..." appears as a notice (before: ten seconds of small text in the status bar), and the 3D view shows the model, not a blank view. The same cause does not repeat at each redraw.
- **The log ends with "Mesh ready: N cells"** after a tetrahedral mesh (before: "Preparing the mesh picture").
- **Tests.** Fast and exact outside-of-mesh search (same result as the old one), the picture ready before "ready", every study type, and the failure message.

## Known limits of this change
- Only the quality view is prepared in advance. Colour by size or region, and a section, take 1 to 3 s on a mesh of about one million cells.
- A change to a load or support in Setup makes the topology check again, once, in the Solve step.
- The CHT and hex-dominant modules have no automatic test for the preview (checked by hand: 0.3 s freeze at most after "ready").
- Dark theme: the X buttons of the view bar have a contrast of 2.85 (minimum 3). This was there before beta 11.

# Version 0.4.0 beta 10

The tenth test version. The side panels have a visible divider, start wide enough for their content, and scroll sideways instead of cutting a row, in every module.

## What is new since beta 9
- **Dividers you can see.** The divider between the left column, the 3D view, the Output and the Claude dock was a 1 px line. It is now a 6 px strip that turns blue under the pointer.
- **The left column starts wide enough.** Its width is the width the widest step panel asks for (about a quarter of the window; wider, up to a third, when the 3D view keeps at least 560 px). On a small screen the column was narrower than the Geometry step needs, and the rows were cut.
- **A folded Outline no longer locks the left column.** Found on a real screen at 200 % display scaling: when the Outline was folded, the divider of the left column did nothing, in either direction. The fold now keeps the Outline at zero height instead of hiding it.
- **The column fits its content after you open a study.** The first layout was worked out before the panels had content, and at the window's first size. On a real screen the column was 297 px while the panels ask for up to 418 px, so text and buttons were cut at the right edge. After a study opens, the column is widened once to what its panels ask for (never narrower than you made it).
- **Nothing is cut off.** A step panel that is narrower than a row now has a sideways scroll bar. The Outline scrolls sideways for a long study name (before: it ended with "..." or at the edge).
- **Drop-downs** in the panels take the width of their row, not of their longest entry (one entry made the Geometry step 400 px wide). The open list is as wide as its longest entry.
- **A test for every module.** It measures all step panels of four study types with real fonts and fails when one asks for more than 420 px, so a new control cannot bring the problem back.

## Known limits of this change
- The sizes of the panels are not remembered between runs (the fold of the Outline is).
- Checked on a screen at 200 % display scaling (1472 x 920 logical pixels): the Geometry and Solve steps fit the column, a drag of the divider works. Other scales are not measured.
- Measured with Windows fonts at 100 % display scale. Other font sizes and display scales are not measured yet.
- Rows of several controls (for example the part cards of the Geometry step) still ask for about 360 px: below that width the panel scrolls sideways.

# Version 0.4.0 beta 9

The ninth test version. A steady MRF run leads to a sliding-mesh run in one step. Studies from other people are safer to open. Drop-downs show their whole list.

## What is new since beta 8
- **From a converged MRF run to a sliding-mesh run in one step** (external aerodynamics). When a steady MRF run has converged, the Solve step shows **Make the sliding-mesh study**.
  - It makes a new study: the same parts, mesh and setup, the MRF zones as sliding zones, Analysis transient, and an end time of two revolutions.
  - The new study opens on the Solve step with **Start from** set to the MRF study. Check the setup, then press **Run**. The run starts from the MRF solution, so it needs about two revolutions, not the start-up turns.
  - The MRF study is not changed. The button is refused until the MRF run has converged.
  - Assistant tool: `sliding_from_mrf`. Control action: `solve.sliding_from_mrf`.
- **Studies from other people are safer** (security fixes).
  - A study that you open from a zip, or a folder that you add, keeps the solver case its sender wrote. That case is not continued, extended or loaded (these steps start OpenFOAM programs on it). Run the simulation again: that writes a new case, which is checked.
  - What a resumed run starts (the solver and its arguments) is looked up in the workbench, never read from the case folder.
  - **/ask** in the Claude terminal runs in an empty folder, with your own Claude settings only. The hooks and MCP servers of a study folder do not run.
  - A `.git` folder in a zip is not unpacked.
  - Names of parts, patches and regions are shown as text: they cannot load pictures (a path to a network share would send your Windows login to that host).
- **Drop-downs show their whole list.** Before, a list of more than 10 entries hid the rest behind a scroll arrow.
- **A new boundary condition is shown.** After you add a condition from the **Add** drop-down, the panel shows the new card. Before, the panel scrolled down and the card slid out of view.
- **Fold the Outline.** Click **Outline** in its title bar: the Outline folds to the title bar and the Step panel takes the whole left column. Click again to bring it back. The choice is remembered.

## Known limits of this change
- The MRF-to-sliding step is tested with a faked converged study. A real propeller run through both steps is not measured yet.
- A study that you imported before beta 9 is not marked: its old case can still be continued. Only the solver step that the workbench builds can start, but the case files are not checked on a resume.
- The check of every case file before a resume or a load is not built yet. The block on imported studies stays until it is.
- The **Claude Code** button opens Claude Code in the study folder, where it loads the settings of that folder. Use it only for studies you trust.
- The cover against names that load pictures removes the dangerous markup (a deny-list). It does not escape every name.
- The Python packages are installed by version range, not by checksum.

# Version 0.4.0 beta 8

The eighth test version. A topology optimisation can keep or empty a shape, and the result can be saved as STEP.

## What is new since beta 7
- **Keep shapes** (topology optimisation, Setup step): import a closed shape (STEP, STL, OBJ).
  - **Solid:** the material in the shape stays.
  - **Empty:** no material goes in the shape.
  - Drag the arrows or type numbers to move a shape. The 3D view shows it over the part (green, red).
  - The geometry and the mesh do not change. The elements with their centre in the shape are taken when the run starts.
  - Refused with a clear message: an open surface, a shape outside the part, an empty shape on a support or a load, an empty shape that cuts the part in two.
- **Save as STEP…** (Results): one solid for each separate piece. A cavity is a void. The file is large (one flat face for each triangle).
- **Keep this shape…** (Results): the run shape becomes a solid shape for the next run.
- Assistant tools: `add_keep_shape`, `update_keep_shape`, `remove_keep_shape`, `list_keep_shapes`, `export_optimised_shape`.
- **Shorter text** in short ASD-STE100 sentences: "About this simulation" of every study, the Setup checklist, the help blocks, and about 100 notes in the Mesh, Solve, Results and symmetry panels. The text of other places is still long (issue 74).
- Fixed in the grading: a study file from somebody else can no longer make **Remove** delete a file outside the study; the STEP file has no edge with four faces.

## Known limits of this change
- The edge of a shape follows the mesh (one element). A solid shape adds no material outside the part.
- The arrows move a shape along x, y or z. They do not turn it.
- A real drag moves in pixel steps (hold Shift for round steps).
- The grading of the keep shapes scored 5.5 (accuracy) and 6.0 (UX) in the second round: a third grading is open (issue 71), with the follow-ups (issue 73).
- Two optimiser findings are open: results can differ between runs of one setup (issue 76); the saved shape is smaller than the elements at very high thresholds (issue 77).

# Version 0.4.0 beta 7

The seventh test version. You can now draw a face on a face. (The version number in the program is raised by the person who cuts the beta.)

## What is new since beta 6
- **Face patches.** A load or a support often belongs on part of a face, and some models (a plain block in a topology optimisation) have no such face. In the Setup step, under the boundary conditions, press **Draw a patch on a face**,
  choose **Rectangle**, **Circle** or **Polygon**, and draw on a flat face with the mouse. The shape becomes a face of its own (the rest of the face stays a face). Move, resize and turn it with the handles or type its numbers, then **Apply**.
  The patch is selected afterwards, so you can add the condition at once. It is the same tool in every study with face conditions. The patches are listed under Geometry in the Outline, with Show, Edit and Remove.
  The assistant can make them too (`add_face_patch`). A condition on the whole face stays on the rest of the face. On a plain block the first line of the Setup panel, the "Missing: add a load" messages and the hint under the 3D view point to the tool.
- A patch is refused in plain words on a face that two bodies share, over another patch (the message names it), and on a curved face. A flat face made by scaling the model takes a patch. A patch much smaller than the mesh cells gets a warning (also in the mesh estimate).
- **Topology optimisation of a plain block.** Draw the load patch on the top and the support patch at the bottom edge. Checked against the half MBB benchmark whose STEP file has these patches in it, five times (the mesher makes a slightly different mesh each time): the compliance differs from that example by -0.08 to +0.65 % over seven runs (mean about +0.15 %). Both are about 2.2 % below the 189.1 that the paper prints for its own mesh and filter.

## Known limits of this change
- A patch goes on a flat face. Curved faces are refused (put the condition on the whole face, or add a flat pad). A patch lies on one face: the part beyond the edge is cut off and a note says so.
- A patch cannot go on a face that two bodies share, on a wall of the air volume, or over another patch.
- A polygon cannot get more or fewer corners after it is drawn. A patch that was drawn before a `mirror` edit of its body is not found any more after it (its condition goes with it). A model that was scaled by different factors in x, y and z cannot be turned after a patch is drawn: the turn is refused and nothing changes. Scale evenly, or turn first.
- Tried on blocks, a rod, two bodies and the heated-cavity plate; not tried on large imported assemblies. The scripted mouse of the native-window run does not move the pointer over the 3D view (no hover events), so the lit face under the pointer was checked through the view's own hover call, not with the mouse.

# Version 0.4.0 beta 6

The sixth test version. The literature benchmarks are now the examples, and flutter is shown as coming soon. (The version number in the program is raised by the person who cuts the beta.)

## What is new since beta 5
- **The examples are the literature benchmarks.** On the card of every study (except flutter) the start screen lists the benchmarks under **LITERATURE BENCHMARKS**: the cantilever beams and the plate with a hole (static structural), the clamped and the free-free bar
  (vibration), the wall, the two fins and the cooling plate (heat transfer in solids), the half MBB beam in two sizes (topology optimisation), the heated cavity at three Rayleigh numbers (electronics cooling), the flat plate and the cylinder at Re 40 and 20 (external aerodynamics).
  Each loads its model **and the whole setup the benchmark used** (material, supports and loads, temperatures, flow speed, settings, mesh size, air volume, mirror planes), found by where the faces are, not by number. You press **Generate mesh** and **Run the simulation**.
- **The literature value is in the application.** The Setup step has a **Literature benchmark** block (the problem, the published value and its source, how close the benchmark got, what to press); after the solve the Results summary shows your result next to the published value and the difference. The assistant reads the same text.
- **Honest accuracy.** The heated cavity at Ra 1e5 reads 8 % high, the cylinder 6 to 8 % high, the topology result is about 5 % from the paper's code; each example says so.
- **`docs/benchmarks/index.html`** (one readable page with the result tables, the limits, the grader scores and the pictures) and **`docs/benchmarks/REFERENCES.md`** (every source; the details that could not be checked are marked).
- **Flutter: coming soon.** The study is shown with that label on the start screen and cannot be created, switched to or run (the assistant and the scripting interface refuse in plain words). Its code, tests and example files stay in the repository.
- New library materials: *Structural steel, textbook (E = 210 GPa)*, *Aluminium 2024-T6*, *Unit stiffness (E = 2 GPa)*.

## Known limits of this change
- The mesh is still a step of its own: an example does not mesh for you. The 150 x 50 topology example takes about 25 minutes; the cylinder meshes 600,000 cells.
- No benchmark exists yet for flutter, rotating zones, the symmetry mirror of results and the wall-layer view. The reference values of the heated cavity and several book details were recalled and not checked (see `REFERENCES.md`).
- The result card compares with the original problem: it is not meaningful after you change the problem.
- Unexplained deviations from the literature are written down, not hidden: heated cavity Nusselt number +8 % at Ra 1e5 and the largest speed -10 to -13 % at Ra 1e3; cylinder drag +6.5 to +8 %; topology optimisation about 5 % against the like-for-like reference. Grader scores are in `docs/benchmarks/index.html`.
- Tests: the full test suite passes except one intermittent test, `tests/test_qt_edges.py::test_a_count_over_the_cap_is_flagged_and_the_cap_that_was_applied_is_named`. It builds a real mesh and failed once in three runs; it passes on its own. Gmsh's threaded mesher sometimes leaves a bad face and succeeds on a second try, which is the likely cause, but it was not proved. The test windows now close without waiting for a "close anyway?" answer (this had made `test_qt_round3.py` hang).

# Version 0.4.0 beta 5

The fifth test version of the **desktop application** (Qt and VTK; the browser version is gone). One icon, **Mechanical Simulation Workbench**. Your saved studies open as before.
Beta 3 was the first without the browser version; this beta adds a much better mesh for a body in a flow (beta 4 was built but never released: its changes are in this one).

## What is new since beta 3
- **Part sizing on picked faces.** *Pick faces in the 3D view* collects faces one click at a time (a second click takes one out), and *Size the selected faces* gives them a cell size of their own; pick the next group and add another. Any number of sizings on the faces of one part, each listed by its faces with its own size, a button to show its faces, and one to remove it.
- **A mesh advisor for flow studies** (Mesh step, under the resolution buttons). It reads the body the way the flow sees it (its length along the flow, its width, its thinnest part), says
  what a good mesh needs, and after meshing gives a **mesh score** with one line per check (wall cells, cells across the thin part, the near field, the wake, how smoothly the cells grow,
  the distance to the domain walls, the wall layers and their y+, non-orthogonality, skewness, the poorest cell) and advice for each one that is not ok.
  Background, measurements and sources: `docs/MESHING_GUIDE.md`.
- **Smart sizing** (a switch, off by default) and **Use the recommended setup**: the old sizing started from the largest side of the body, so a thin wing got coarse cells round it and none
  in its wake. Smart sizing sizes from the length along the flow, refines a near-field box and the wake with a smooth growth, and never asks for more cells than half of your free memory holds.
  On the example wing the score went from 0.65 with two failed checks (156,000 cells) to 0.86 with none (1.03 million cells). It costs cells: about six times as many at the same preset.
  The assistant has the same tools (`mesh_advice`, `mesh_apply_recipe`).
- **Wall layers are made with the mesh.** The mesh you see and count is now the mesh the solver runs. A "Wall layers made" card (per surface: layers made, thickness, share of the wall),
  the colour **Wall layers** (a cut through the object, the camera on its edge), **Make the layers again**, **Zoom to the layers**, and a **target y+** for the first cell.
  The card says why layers are lost: a layer grows from each side of a thin part, so all the layers together must take less than about half its thickness.
- **y+ is now measured where OpenFOAM measures it**, at the centre of the first cell. The first layer used to be sized so that the target was reached at its outer face, so a run set up for
  y+ 30 came out at about 15 (the buffer layer, where wall functions are least accurate). The default first layer is now twice as thick; the card and the advisor tell you when that leaves room for fewer layers.
- The statistics table, the layer card and the advisor wrap their text instead of making the panel wider than its dock (the right edge of buttons and text was clipped).

## Edge refinement (after beta 5, in staging)

- New Mesh step controls (Expert mode): **Edge refinement** (on/off, factor, angle, cap, a live estimate of the extra cells, the sharp edges in the 3D view) and **Tolerant layers**.
- **Changed behaviour:** turning edge refinement on now lets the edge cells have their own size (a factor of 6 used to give about the cells of 3) and no longer spreads the fine size over the whole faces next to the edges. A mesh that was made earlier with edge refinement set comes out different when it is generated again
  (`set_mesh` marks it out of date); a mesh made without edge refinement is unchanged. With Smart sizing off the whole mesh can be smaller than without edge refinement.
- `edge_refinement` accepts `{factor, max_cells, max_angle}`; switching it off stays off (also under Smart sizing).

## Known limits of this beta
- Windows only. The first install is about 1.1 GB (Python, solvers, Qt and VTK) plus OpenFOAM and CalculiX.
- **Smart sizing is off by default**, and it needs more cells and more time than the old sizing; the layers need OpenFOAM at meshing time (without it the run adds them as before).
- The mesh advisor and smart sizing are for external aerodynamics with the tetrahedral mesh; the size of the air volume is checked but not changed. A thin wing needs about a million tetrahedra.
- Only one layer fits on a thin wing with wall functions at 12 m/s; the card says so. Resolved layers (y+ about 1) would need many times more cells.
- **Aligning a refinement region with a face of the model** is not built yet (move, turn and resize are).
- **Not in the window yet** (type the values instead): dragging the orange handles of the air volume, and dragging a rotor disc or a rotating zone. Block, roller and plate symbols for conditions.
  A per-part gizmo preview inside a flow study. Results extras: the promo look, the section-sweep video, the mirrored half of a symmetric model, the arrow length scale and the particle dot size and tail.
- Particle paths are drawn still; contour lines do not follow an animated deformation.
- The lift and drag coefficients of a flow study use the frontal area, which is not the wing area of a wing.
- Please report problems with the saved study attached (File > Export study to one file).
