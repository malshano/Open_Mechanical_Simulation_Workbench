"""Writes the "Image index" of the benchmark documents: every picture of docs/benchmarks/img/ that belongs to a module gets a caption that says which step of the window it shows,
what to look at, and the value read there (taken from the run's json, so the caption cannot disagree with the numbers).

    python benchmarks/ui/doc_images.py            rewrites the index between the markers of docs/benchmarks/{heat_conduction,topology_optimization,cht_enclosure}.md
    python benchmarks/ui/doc_images.py --check    only checks (exit 1 on a picture with no reference, or a reference to a missing file); tests/test_benchmark_docs.py runs the same check
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "benchmarks" / "img"
RES = ROOT / "benchmarks" / "results"
DOCS = ROOT / "docs" / "benchmarks"
START, END = "<!-- images:start -->", "<!-- images:end -->"
MODULES = {"heat_conduction": ("heat_",), "topology_optimization": ("topopt_",), "cht_enclosure": ("cht_",)}
TITLES = {"slab_fixed": "wall, both ends at a fixed temperature", "slab_conv": "wall with convection on one end", "fin_adiabatic": "fin, adiabatic tip",
          "fin_convective": "fin, convective tip", "plate_cooling": "plane wall cooling (transient)"}


def _load(name):
    f = RES / f"{name}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _cells(d):
    m = re.search(r"([\d,]+)\s+cells", d.get("mesh_stats") or "")
    return m.group(1) if m else "?"


def _quality(d):
    m = re.search(r"quality: ([^\n]*)", d.get("mesh_stats") or "")
    return m.group(1).strip() if m else ""


# ------------------------------------------------------------------------------------------------------------------------------- heat conduction
def heat_caption(stem, d):
    case_mesh = stem[len("heat_"):]
    m = re.match(r"(slab_fixed|slab_conv|fin_adiabatic|fin_convective|plate_cooling)_(coarse|medium|fine)_(\d)_(\w+?)(?:_(\d{3}))?$", case_mesh)
    if not m:
        return None
    case, mesh, n, kind, t = m.groups()
    who = f"{TITLES[case]}, {mesh} mesh"
    if kind == "geometry":
        return f"{who}. Geometry step right after File > Import 3D model. In the picture: the imported block in the 3D view and the 'Geometry (1 body)' line of the outline; nothing is set yet."
    if kind == "setup":
        conds = "; ".join(f"{name}, {len(faces)} face(s)" for name, faces in d.get("conditions_read_back", []))
        return f"{who}. Setup step. In the picture: the material line and the conditions listed under 'Supports and loads' in the outline ({conds}); the condition cards with their typed numbers are in the panel."
    if kind == "mesh":
        return (f"{who}. Mesh step after Generate mesh. In the picture: the mesh drawn on the block, coloured by cell quality (legend 0 to 1), and 'Mesh - {_cells(d)} cells' in the outline. "
                f"From the run's json, not visible here: the size line and the quality summary ({_quality(d)}).")
    if kind == "results":
        b = d.get("boundaries") or {}
        txt = ", ".join(f"{k}: {abs(v['W']):g} W {'out' if v['W'] > 0 else 'in'}" for k, v in b.items())
        return (f"{who}. Results, Summary. In the picture: the temperature field with the Max and Min labels and the tiles Max temperature, Min temperature and Heat in / Heat out (these two read 0 W for a study "
                f"that has fixed temperatures only: a known quirk, see ui_findings_heat.md; the heat is listed per condition lower in the panel). From the run's json: the per-condition heat ({txt or 'none'}), the numbers compared with the closed form.")
    if kind == "probe" and t is None:
        pins = "; ".join(f"{p['name']} = {p['value']:g} {p['unit']} at x = {p.get('x', 0):g} mm" for p in d.get("pins", []))
        return f"{who}. Results, Probe tab. In the picture: the probe labels on the model and the probe list with the positions typed into the boxes. Values read (probe list): {pins}."
    if kind == "probe":
        pct = int(t)
        row = next((r for r in d.get("times", []) if abs(r["t_s"] / 25.0 * 100 - pct) < 1), None)
        pins = "; ".join(f"{p['name']} = {p['value']:g} C at x = {p.get('x', 0):g} mm" for p in row["pins"]) if row else ""
        return (f"{who}. Results, Probe tab with the time slider at {pct} % ({row['label'] if row else ''}). In the picture: probe A on the mid plane and B on the cooled face with their values in the list. "
                f"Values read: {pins}.")
    return None


# ------------------------------------------------------------------------------------------------------------------------------- topology optimisation
def topopt_caption(stem, d):
    m = re.match(r"topopt_mbb_(\w+?)_r(\w+?)(?:_cell(\w+))?_(\d)_(\w+)$", stem)
    if not m:
        return None
    mesh, r, cell, n, kind = m.groups()
    who = f"half MBB beam {mesh} cells, radius {r.replace('p', '.')} mm" + (f", {cell.replace('p', '.')} mm cells" if cell else "")
    if kind == "geometry":
        return f"{who}. Geometry step after importing the STEP file of the whole beam. In the picture: the beam in the 3D view and the geometry panel (faces and body)."
    if kind == "setup":
        return (f"{who}. Setup step. In the picture: the outline lists the material, the two symmetry planes, the Force and the Frictionless support, and the panel shows the settings. "
                f"Typed values (from the transcript): Mass to keep 50 %, Smallest feature size {r.replace('p', '.')} mm.")
    if kind == "mesh":
        return f"{who}. Mesh step after Generate mesh. In the picture: the mesh on the beam and 'Mesh - {_cells(d)} cells' in the outline; the typed largest and smallest cell are {d.get('cell_mm', 1.0):g} mm."
    if kind == "solve":
        return f"{who}. Solve step at the end of the optimisation. In the picture: the optimised density shape in the 3D view, 'Done. The results are ready.' and the progress chart (stiffness kept, mass, sharpness against the iteration); the state text read from the window was '{d.get('solve_state_text', 'Done')}'."
    if kind == "results":
        return (f"{who}. Results, Summary. In the picture: the tiles Mass kept, Stiffness kept, Smallest feature and Iterations. From the run's json (the compliance text is lower in the panel): "
                f"compliance {d.get('window_compliance_J')} J for the shape and {d.get('window_solid_compliance_J')} J for the solid part, i.e. {d.get('compliance_dimensionless')} and {d.get('solid_dimensionless')} dimensionless (twice the window's number).")
    if kind == "shape":
        return f"{who}. Results, the shape seen from the side (Y view) with 'Show material denser than' at 50 %. In the picture: the members and holes of the optimised beam, the mirrored copy of the half beam, the slider and its explanation."
    if kind == "check":
        cr = (d.get("check_result") or "")[:170]
        return f"{who}. Results, after Check stress and stiffness (quadratic elements of the Static structural study). The result card is read from the window (it can lie below the visible part of the panel): {cr}"
    return None


# ------------------------------------------------------------------------------------------------------------------------------- cht
def cht_caption(stem, d):
    m = re.match(r"cht_cavity_Ra(\de\d)_([\d.]+)mm(?:_(L\d+d\d+(?:_dT[\d.]+)?|dT[\d.]+))?_(\d)_(\w+)$", stem)
    if not m:
        return None
    ra, cell, var, n, kind = m.groups()
    who = f"heated cavity Ra {ra}, {cell} mm cells" + (f", variant {var}" if var else f" (L = {d.get('L_mm')} mm, depth {d.get('depth_mm')} mm)")
    if kind == "geometry":
        return f"{who}. Geometry step. In the picture: the three touching bodies (plate, air, plate) in the 3D view and the outline with the body named Air after choosing 'A body in the STEP is the air'."
    if kind == "setup":
        return (f"{who}. Setup step. In the picture: the outline with Body 1 and Body 3 as Copper and the Air at its default, and, labelled in the 3D view, 'Wall at fixed temperature' and 'Wall at fixed temperature 2' with their temperatures, "
                f"'Open side / symmetry (slip, adiabatic)', 'Walls (no-slip, adiabatic)' and the gravity arrow. Typed values (transcript): {d.get('T_hot_C')} and {d.get('T_cold_C')} C, i.e. dT = {d.get('dT_K')} K for Ra = {ra}.")
    if kind == "mesh":
        return f"{who}. Mesh step after Generate mesh. In the picture: the mesh in the 3D view and 'Mesh - {_cells(d)} cells' in the outline. From the run's json: {_quality(d)}."
    if kind == "solve":
        return f"{who}. Solve step after the run. In the picture: the solve panel; the state text read from the window was '{d.get('solver_state', 'Done')}'."
    if kind == "results":
        heat = ", ".join(f"{h['part']} {abs(h['W']):g} W {'into the air' if h['W'] > 0 else 'taken from the air'}" for h in d.get("part_heat") or [])
        conv = (re.search(r"(Not converged after [\d,]+ iterations|Converged after [\d,]+ iterations)", " ".join(d.get("summary_labels", []))) or [""])[0]
        return (f"{who}. Results, Summary. In the picture: the convergence line ('{conv}'), the residual plot and the velocity plane in the 3D view. Not visible (below the fold of the panel), "
                f"read from the window and kept in the run's json: the heat of each plate under Parts ({heat}), the Max air speed tile. Nu = {d.get('Nu', 0):.4f} (hot plate), {d.get('Nu_cold', 0):.4f} (cold plate), reference {d.get('reference', {}).get('Nu')}.")
    if kind == "horizontal_midline":
        ln = (d.get("lines") or {}).get("horizontal_midline", {})
        return (f"{who}. Results, Probe tab, line plot of the Velocity along the horizontal mid line (ends A and B typed, z = L/2). In the picture: the plot, the line summary and the A and B boxes. "
                f"Value read: {ln.get('text', '')}; largest speed {d.get('Vmax_midline', 0):.2f} in u L/alpha against {d.get('reference', {}).get('Vmax')} (paper){', interpolated' if d.get('reference', {}).get('interpolated') else ''}, {d.get('Vmax_error_percent', 0):+.1f} %.")
    return None


CAPTION = {"heat_conduction": heat_caption, "topology_optimization": topopt_caption, "cht_enclosure": cht_caption}


def run_name(stem, module):
    if module == "heat_conduction":
        m = re.match(r"(heat_(?:slab_fixed|slab_conv|fin_adiabatic|fin_convective|plate_cooling)_(?:coarse|medium|fine))_", stem)
    elif module == "topology_optimization":
        m = re.match(r"(topopt_mbb_\w+?_r\w+?(?:_cell\w+)?)_\d_", stem)
    else:
        m = re.match(r"(cht_cavity_Ra\de\d_[\d.]+mm(?:_L\d+d\d+(?:_dT[\d.]+)?|_dT[\d.]+)?)_\d_", stem)
    return m.group(1) if m else None


def images_of(module):
    return sorted(p for p in IMG.glob("*.jpg") if p.name.startswith(MODULES[module]))


def index_text(module):
    rows = ["", "Every picture of this module, in the order of the steps of a run. The values in the captions are read from the run's json.", ""]
    missing = []
    for p in images_of(module):
        stem = p.stem
        if stem == "heat_material_dialog":
            cap = "Materials dialog of the Setup step with the aluminium 2024-T6 values typed into Name, Density, Specific heat and Conductivity (k = 177 W/(m K)) before 'Add the material'."
        else:
            run = run_name(stem, module)
            cap = CAPTION[module](stem, _load(run) if run else {}) if run else None
        if not cap:
            missing.append(p.name)
            continue
        rows.append(f"![{stem}](img/{p.name})  \n`{p.name}`: {cap}\n")
    return "\n".join(rows), missing


def referenced(doc_text):
    return set(re.findall(r"img/([\w.\-]+\.jpg)", doc_text))


def check():
    problems = []
    for module in MODULES:
        doc = (DOCS / f"{module}.md").read_text(encoding="utf-8")
        refs = referenced(doc)
        files = {p.name for p in images_of(module)}
        problems += [f"{module}: {n} is not referenced" for n in sorted(files - refs)]
        problems += [f"{module}: {n} is referenced but missing" for n in sorted(r for r in refs if r not in {p.name for p in IMG.glob('*.jpg')})]
        for line in doc.splitlines():
            if line.startswith("![") and "img/" in line and not re.search(r"\.jpg\)", line):
                problems.append(f"{module}: a malformed image line: {line[:60]}")
    return problems


def main():
    if "--check" in sys.argv:
        pr = check()
        print("\n".join(pr) or "all pictures are referenced and all references exist")
        sys.exit(1 if pr else 0)
    for module in MODULES:
        p = DOCS / f"{module}.md"
        text = p.read_text(encoding="utf-8")
        body, missing = index_text(module)
        if missing:
            print(module, "no caption for", missing)
        block = f"{START}\n## Image index{body}\n{END}"
        if START in text:
            text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _m: block, text, flags=re.S)
        else:
            text = text.rstrip("\n") + "\n\n" + block + "\n"
        p.write_text(text, encoding="utf-8")
    pr = check()
    print("\n".join(pr) or "ok")


if __name__ == "__main__":
    main()
