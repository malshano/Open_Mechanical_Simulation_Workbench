# Mechanical Simulation Workbench

Open-source desktop software for engineering simulation. Import a CAD file. Click faces to set supports and loads. Mesh the model. Solve. Look at the results. A Claude assistant can do the setup for you.

[![Simulations from the workbench: external aerodynamics, topology optimisation, heat transfer, electronics cooling, and vibration](docs/readme_img/simwb_promo.webp)](docs/readme_img/simwb_promo.mp4)

[Full-quality video (MP4, 20 s)](docs/readme_img/simwb_promo.mp4)

## Validation

Each study type has a test against a published result. A script operated the application with real mouse clicks and typed values. It did not call the solver directly.

**Full report: [verification benchmarks (PDF)](docs/benchmarks/SimWB_verification_benchmarks.pdf).** The tests compare the solvers with analytical and published numerical results. No result is compared with an experiment.

Error = (result − reference) / reference. A positive error means the result is too high.

| Study | Test | Result | Reference | Error |
|---|---|---|---|---|
| Static structural | Cantilever beam, tip deflection | 1.5224 mm | 1.5268 mm, Timoshenko beam theory | −0.28 % |
| | Cantilever beam, bending stress | 90.31 MPa | 90.33 MPa, beam theory | −0.03 % |
| | Plate with a hole, stress concentration factor | 2.528 to 2.556 | 2.5065, Peterson / Roark | +0.9 to +2.0 % |
| Vibration | Clamped bar, first bending mode | 104.6 Hz | 104.4 Hz, Blevins | +0.15 % |
| Heat conduction | Fin, heat flow | 5.55 W | 5.551 W, Incropera | −0.02 % |
| | Wall that cools, temperature | largest difference 0.075 K | Heisler series, Incropera | 0.04 % of 180 K |
| Topology optimisation | Half MBB beam 150 × 50, compliance | 191.25 | 191.49, [Andreassen et al. 2011](https://doi.org/10.1007/s00158-010-0594-7) | −0.13 %, [see note](#notes) |
| Electronics cooling | Heated cavity, Nusselt number, Ra 10³ | 1.122 to 1.134 | 1.118, [de Vahl Davis 1983](https://doi.org/10.1002/fld.1650030305) | +0.4 to +1.4 % |
| | Ra 10⁴ | 2.146 to 2.246 | 2.243 | −4.3 to +0.1 % |
| | Ra 10⁵ | 4.852 to 4.909 | 4.519 | **+7.4 to +8.6 %** |
| | Heated cavity, peak air speed (u L / α), Ra 10³ | 3.23 to 3.31 | 3.697 | **−12.7 to −10.4 %** |
| | Ra 10⁴ | 18.55 to 18.57 | 19.617 | −5.4 to −5.3 % |
| | Ra 10⁵ | 70.33 to 72.18 | 68.59 | +2.5 to +5.2 % |
| External aerodynamics | Flat plate, friction coefficient | 0.002930 and 0.003078 | 0.002985, Blasius / Schlichting | −1.9 % and +3.1 % |
| | Cylinder, drag coefficient, Re 40 | 1.622 to 1.638 | 1.522, [Dennis and Chang 1970](https://doi.org/10.1017/S0022112070001428) | **+6.5 to +7.6 %** |
| | | | 1.498, [Fornberg 1980](https://doi.org/10.1017/S0022112080000419) | **+8.3 to +9.3 %** |
| Flutter | Coming soon | | | |

### Notes

- Four results are not good. They are the cavity Nusselt number at Ra 10⁵, the cavity air speed at Ra 10³, the cylinder drag, and the topology result. The cause is not known.
- Topology: the paper uses a point load. The application uses a small face. With the same load, the error is about +5 %.
- The Dennis and Chang values are less accurate than the Fornberg values. Fornberg gives the better reference.
- Some reference values were checked against the original paper. Some were checked only against other papers. Some were not checked.
- Full results and limits: [verification report (PDF)](docs/benchmarks/SimWB_verification_benchmarks.pdf).
- Each test is an example in the application. Open the start page and select **Literature benchmarks**.

<table>
<tr>
<td width="50%"><img src="docs/readme_img/readme_beam_mesh.jpg" alt="Mesh of the cantilever beam"><br>Beam mesh: 19,705 cells.</td>
<td width="50%"><img src="docs/readme_img/readme_beam_stress.jpg" alt="Stress in the beam"><br>Beam stress: maximum 132.1 MPa.</td>
</tr>
<tr>
<td width="50%"><img src="docs/readme_img/readme_beam_card.jpg" alt="Result card with the published value"><br>The result card: this run, the published value, and the difference.</td>
<td width="50%"><img src="docs/readme_img/readme_cavity_mesh.jpg" alt="Mesh of the heated cavity"><br>Heated cavity mesh: 67,388 cells, coloured by cell quality.</td>
</tr>
<tr>
<td width="50%"><img src="docs/readme_img/readme_cavity_speed.jpg" alt="Air speed in the heated cavity"><br>Air speed in the cavity, Ra 10⁴.</td>
<td width="50%"><img src="docs/readme_img/readme_cylinder_mesh.jpg" alt="Cut through the cylinder mesh"><br>Cylinder mesh: small cells near the body, cell size in mm.</td>
</tr>
<tr>
<td width="50%"><img src="docs/readme_img/readme_topopt_shape.jpg" alt="Optimised shape of the MBB beam"><br>Topology optimisation: the MBB beam shape.</td>
<td width="50%"><img src="docs/readme_img/readme_plate_layers.jpg" alt="Wall layers on the flat plate"><br>Flat plate: layers of thin cells at the wall.</td>
</tr>
</table>

## What it does

The workbench has five steps: **Geometry**, **Setup**, **Mesh**, **Solve**, **Results**. Each study type uses the same steps.

| Study | Solver | Use |
|---|---|---|
| Static structural | Built-in finite elements | Stress, deformation, and safety factor under forces, pressure, and gravity |
| Vibration | Built-in finite elements | Natural frequencies and mode shapes. Optional sine-sweep test |
| Heat conduction | Built-in finite elements | Temperature in solids with convection. Steady or transient |
| Topology optimisation | Built-in optimiser | The stiffest shape for a given mass |
| Electronics cooling | OpenFOAM | Chip and heatsink with a fan or natural convection |
| External aerodynamics | OpenFOAM, actuator-disk rotors, moving zones | Drag, lift, and rotor flow |
| Flutter | Coming soon | Wings, blades, and fins |

Main functions:

- Import STEP, STL, and OBJ files.
- Mesh with gmsh. A mesh advisor scores the mesh. The memory planner shows the cell count before you mesh.
- Set conditions by clicking faces. The application draws each condition on the model.
- Draw a patch (rectangle, circle, or polygon) on a flat face to put a condition on part of a face.
- Use symmetry planes to solve half of the model.
- Read results as colour plots, probes, tables, and a report. Export to HTML, CSV, and VTK (ParaView).
- Save and open studies.
- Use the Claude assistant, or Claude Code through MCP.

## Install

Windows 10 or 11. No administrator rights are necessary.

1. Download `SimWB-Setup.exe` from the [latest release](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/releases).
2. Double-click it and select an install folder. The default is `C:\SimWB`.
3. Wait. The download is about 3 GB. It takes 15 to 30 minutes.

The setup file is not signed. If Windows SmartScreen shows a warning, select **More info**, then **Run anyway**.

To remove the software, use **Uninstall** in the Start menu. Your studies are not deleted.

Setup options are in `installer\Install-SimWB.ps1`: `-InstallDir`, `-SkipSolvers`, `-NoDesktopShortcut`, `-DryRun`, `-Quiet`.

## Start

- Installed copy: use the desktop icon.
- Source copy: double-click `run_workbench.bat`. It makes a Python environment (Python 3.10 or later) and opens the window.

OpenFOAM is necessary for the flow studies. The workbench downloads it on first use. Without OpenFOAM, you can set up and mesh a case and export it. Settings are in the [user manual](docs/USER_MANUAL.md).

## Claude assistant

The assistant uses your Claude login or `ANTHROPIC_API_KEY`. It can only use workbench tools. It has no shell or file access.

To use the workbench from Claude Code or Claude Desktop:

```
claude mcp add simwb -- C:\path\to\Open_Mechanical_Simulation_Workbench\.venv\Scripts\python.exe -m simwb.mcp_server
```

## Documentation

- [User manual](docs/USER_MANUAL.md)
- [Technical manual](docs/TECHNICAL_MANUAL.md)
- [Verification report (PDF)](docs/benchmarks/SimWB_verification_benchmarks.pdf)
- [Which document to read](docs/INDEX.md)
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md)

## Project layout

```
simwb/                the Python package
  project.py          the project model and all operations
  studies.py          the study types, conditions, and defaults
  gmsh_worker.py      STEP import and meshing (subprocess)
  solvers/            built-in finite-element solvers and the OpenFOAM interface
  topopt/             topology optimisation
  qt/                 the desktop application (Qt and VTK)
  tools.py, mcp_server.py   the assistant and MCP tools
examples/             example STEP files. The bench_*.step files are the benchmarks.
benchmarks/           validation scripts and results
tests/                pytest suite
docs/                 manuals and verification report
```

Projects are stored in `projects/`. Use `SIMWB_HOME` to change the folder.

## Licence

Copyright (C) 2026 Malshan Perera

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version (`SPDX-License-Identifier: GPL-3.0-or-later`). It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](LICENSE) for the full text.

Check the results before you use them for design decisions. A result is only as good as the model and the mesh.

Third-party software, under its own licence: [gmsh](https://gmsh.info) (GPL-2.0-or-later), [OpenFOAM](https://openfoam.com) (GPL-3.0), CalculiX (GPL), and optionally [beso](https://github.com/calculix/beso) (LGPL-3.0). The installer downloads OpenFOAM and CalculiX; beso is downloaded when you ask for it in the app. The Python packages are in `requirements.txt`.
