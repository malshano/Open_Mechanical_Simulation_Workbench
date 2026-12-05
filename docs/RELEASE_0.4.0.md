# Open Mechanical Simulation Workbench 0.4.0

The first stable release of the **desktop application** (Qt and VTK). It replaces the browser version of 0.3. Licence: GNU GPL v3.0 or later.

## Install

Windows 10 or 11. No administrator rights are necessary.

1. Download `SimWB-Setup.exe`.
2. Double-click it and select an install folder. The default is `C:\SimWB`.
3. Wait. The download is about 3 GB. It takes 15 to 30 minutes.

The setup file is not signed. If Windows SmartScreen shows a warning, select **More info**, then **Run anyway**.
You can also unzip `SimWB-v0.4.0-windows.zip` and double-click `Install SimWB.bat`. `SHA256SUMS.txt` holds the checksums.

## New since 0.3.1

**Application**
- A desktop window replaces the browser page. One icon. Saved studies open as before.
- The five steps (Geometry, Setup, Mesh, Solve, Results) are the same in every study.
- A Claude assistant, and Claude Code through MCP.

**Geometry and Setup**
- Draw a patch (rectangle, circle, polygon) on a flat face to put a condition on part of the face.
- Time step directly below End time. Save results every N steps, or give the number of frames.

**Mesh**
- A mesh advisor and smart sizing for external aerodynamics.
- Part sizing on picked faces. Edge refinement controls.
- Wall layers are made with the mesh: the mesh you see is the mesh the solver runs.
- The mesh picture is ready when the mesh job ends.

**Solve and Results**
- From a converged steady rotor run (MRF) to a sliding-mesh run in one step.
- Stop a run and keep what it has.

**Topology optimisation**
- Keep shapes: a shape stays solid, or stays empty.
- Save the result as STEP.
- A second optimiser, beso (slower; installed from the Solve step).
- Check the shape at 30, 50 and 70 %.

**Validation**
- The examples are literature benchmarks. The Setup step shows the published value. See `docs/benchmarks/index.html`.

**Security**
- Studies from other people are safer to open. Results files are never unpickled.

## Changed behaviour

- y+ is now measured at the centre of the first cell.
- Edge refinement lets the edge cells have their own size.
- Flutter is shown as **coming soon**. It cannot be run in this version.

## Known limits

**Accuracy**
- Heated cavity at Ra 1e5: Nusselt number 7 to 9 % high.
- Cylinder drag at Re 40: 6 to 9 % high.
- Topology optimisation: compliance can differ about 5 % from the paper's code.
- Static structural: one frictionless support on several faces that meet at an edge can give stress 15 to 20 % off. Use one support for each face (issue 65).
- CalculiX refuses one frictionless support on faces with different directions (issue 68).
- Vibration: a free-free model above about 8,000 cells can fail to solve (issue 66).

**Mesh**
- Faces cannot be picked for part sizing after a mesh is shown. Pick them before you mesh (issue 67).

**Transient flow**
- With an automatic time step, the number of steps and the **Expected run time** are estimates. One run needed 20 times more.
- A run on a mesh with very small cells needs a very small step. It can fail in the first steps.
- A restart of the computer stops the run. **Resume** continues from the last saved time.

**Topology optimisation**
- Two runs of one setup can give different results (issue 76).
- STL and STEP can make thin parts smaller at very high thresholds (issue 77).
- The mass can end a few per cent under the target (issue 78).
- Keep shapes has not passed its last grading (issue 71).
- beso is slow, often weaker, and needs much memory.

**Other**
- Windows only.
- A study that you imported before 0.4.0 beta 9 is not marked as imported. Continue it only if you trust it.
- Closing the application can leave a process for a short time. A fix is in, not yet confirmed (issue 13).
- Dark theme: the X button of the view bar has low contrast.
