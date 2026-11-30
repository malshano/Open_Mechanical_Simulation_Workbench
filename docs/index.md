---
title: Mechanical Simulation Workbench
---

<!-- Generated from README.md by benchmarks/ui/make_pages_index.py. Do not edit. -->

# Mechanical Simulation Workbench

Open-source desktop software for engineering simulation. Import a CAD file. Click faces to set supports and loads. Mesh the model. Solve. Look at the results. A Claude assistant can do the setup for you.

https://github.com/user-attachments/assets/729b3f70-68c9-4c16-a749-821662b5661a

## Validation

Each study type has a test against a published result. A script operated the application with real mouse clicks and typed values. It did not call the solver directly.

Error = (result − reference) / reference. A positive error means the result is too high.

| Study | Test | Result | Reference | Error |
|---|---|---|---|---|
| Static structural | Cantilever beam, tip deflection | 1.5224 mm | 1.5268 mm, Timoshenko beam theory | −0.28 % |
| | Cantilever beam, bending stress | 90.31 MPa | 90.33 MPa, beam theory | −0.03 % |
| | Plate with a hole, stress concentration factor | 2.528 | 2.5065, Peterson / Roark | +0.9 % |
| Vibration | Clamped bar, first bending mode | 104.6 Hz | 104.4 Hz, Blevins | +0.15 % |
| Heat conduction | Fin, heat flow | 5.55 W | 5.551 W, Incropera | −0.02 % |
| | Wall that cools, temperature | largest difference 0.075 K | Heisler series, Incropera | 0.04 % of 180 K |
| Topology optimisation | Half MBB beam 150 × 50, compliance | 191.25 | 191.49, [Andreassen et al. 2011](https://doi.org/10.1007/s00158-010-0594-7) | −0.13 %, [see note](#notes) |
| Electronics cooling | Heated cavity, Nusselt number, Ra 10³ | 1.122 to 1.134 | 1.118, [de Vahl Davis 1983](https://doi.org/10.1002/fld.1650030305) | +0.4 to +1.4 % |
| | Ra 10⁴ | 2.146 to 2.246 | 2.243 | −4.3 to +0.1 % |
| | Ra 10⁵ | 4.852 to 4.909 | 4.519 | **+7.4 to +8.6 %** |
| External aerodynamics | Flat plate, friction coefficient | 0.002930 and 0.003078 | 0.002985, Blasius / Schlichting | −1.9 % and +3.1 % |
| | Cylinder, drag coefficient, Re 40 | 1.622 to 1.638 | 1.522, [Dennis and Chang 1970](https://doi.org/10.1017/S0022112070001428) | **+6.5 to +7.6 %** |
| | | | 1.498, [Fornberg 1980](https://doi.org/10.1017/S0022112080000419) | **+8.3 to +9.3 %** |
| Flutter | Coming soon | | | |

### Notes

- Three results are not good. They are the cavity at Ra 10⁵, the cylinder drag, and the topology result. The cause is not known.
- Topology: the paper uses a point load. The application uses a small face. With the same load, the error is about +5 %.
- The Dennis and Chang values are less accurate than the Fornberg values. Fornberg gives the better reference.
- Some reference values were checked against the original paper. Some were checked only against other papers. [REFERENCES.md](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/tree/staging/benchmarks/REFERENCES.md) shows which.
- Full results, limits, and grades: [validation report](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/tree/staging/benchmarks/index.html).
- Each test is an example in the application. Open the start page and select **Literature benchmarks**.

<table>
<tr>
<td width="33%"><img src="benchmarks/img/example_cantilever_slender_3_mesh.jpg" alt="Mesh of the cantilever beam"><br>Beam mesh: 19,705 cells.</td>
<td width="33%"><img src="benchmarks/img/example_cantilever_slender_4_result_card.jpg" alt="Beam stress and the comparison with the published value"><br>Beam stress. The card shows the result and the published value.</td>
<td width="33%"><img src="benchmarks/img/modal_cantilever_bar_5_mode1.jpg" alt="First bending mode of the bar"><br>Bar, first bending mode.</td>
</tr>
<tr>
<td><img src="benchmarks/img/heat_fin_adiabatic_medium_4_results.jpg" alt="Temperature in a fin"><br>Fin temperature.</td>
<td><img src="benchmarks/img/topopt_mbb_150x50_r4p5_6_shape.jpg" alt="Optimised shape of the MBB beam"><br>Topology optimisation: MBB beam shape.</td>
<td><img src="benchmarks/img/cht_cavity_Ra1e4_1.5mm_3_mesh.jpg" alt="Mesh of the heated cavity"><br>Heated cavity mesh: 67,388 cells.</td>
</tr>
<tr>
<td><img src="benchmarks/img/cht_cavity_Ra1e4_1.5mm_5_results.jpg" alt="Air speed in the heated cavity"><br>Air speed in the cavity, Ra 10⁴.</td>
<td><img src="benchmarks/img/aero_plate_coarse_4c_layers.jpg" alt="Wall layers on the flat plate"><br>Flat plate: wall layers.</td>
<td><img src="benchmarks/img/aero_cylinder_re40_medium_4_mesh_cut_size.jpg" alt="Cut through the cylinder mesh"><br>Cylinder mesh: cell size near the body.</td>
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

OpenFOAM is necessary for the flow studies. The workbench downloads it on first use. Without OpenFOAM, you can set up and mesh a case and export it. Settings are in the [user manual](USER_MANUAL.md).

## Claude assistant

The assistant uses your Claude login or `ANTHROPIC_API_KEY`. It can only use workbench tools. It has no shell or file access.

To use the workbench from Claude Code or Claude Desktop:

```
claude mcp add simwb -- C:\path\to\Open_Mechanical_Simulation_Workbench\.venv\Scripts\python.exe -m simwb.mcp_server
```

## Documentation

- [User manual](USER_MANUAL.md)
- [Technical manual](TECHNICAL_MANUAL.md)
- [Validation report](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/tree/staging/benchmarks/index.html) and [references](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/tree/staging/benchmarks/REFERENCES.md)
- [Which document to read](DOCUMENT_GUIDE.md)
- [Contributing](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/blob/staging/CONTRIBUTING.md) and [security](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/blob/staging/SECURITY.md)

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
docs/                 manuals and validation report
```

Projects are stored in `projects/`. Use `SIMWB_HOME` to change the folder.

## Licence

Copyright (C) 2026 Malshan Perera

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version (`SPDX-License-Identifier: GPL-3.0-or-later`). It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](https://github.com/malshano/Open_Mechanical_Simulation_Workbench/blob/staging/LICENSE) for the full text.

Check the results before you use them for design decisions. A result is only as good as the model and the mesh.

Third-party software, under its own licence: [gmsh](https://gmsh.info) (GPL-2.0-or-later), [OpenFOAM](https://openfoam.com) (GPL-3.0), and CalculiX (GPL). The installer downloads OpenFOAM and CalculiX. The Python packages are in `requirements.txt`.
