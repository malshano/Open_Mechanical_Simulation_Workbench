"""Make the figures of benchmark_report.tex.

The plotted numbers are copied from the benchmark reports in docs/benchmarks/*.md (and, for the Fornberg comparison,
from REFERENCES.md). The pictures are crops of the 3D view from the recorded screenshots in docs/benchmarks/img.

    python docs/benchmarks/report/make_figures.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
IMG = HERE.parent / "img"
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#dddddd"

plt.rcParams.update({"font.family": "serif", "mathtext.fontset": "cm", "font.size": 9, "axes.edgecolor": MUTED,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK, "pdf.fonttype": 42})


def tidy(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", metadata={"CreationDate": None})
    plt.close(fig)


def summary():
    """Smallest and largest signed error of each quantity, over all the runs."""
    rows = [("Beam tip deflection", -0.48, -0.27), ("Beam bending stress", -5.31, 1.47),
            ("Plate with a hole, $K_t$", 0.86, 1.98), ("Clamped bar, modes 1-10", -2.93, 0.90),
            ("Free-free bar, compared modes", -7.23, 0.35), ("Heat flow, walls and fins", -0.025, 0.0),
            ("Topology compliance, same load", -5.1, 4.7), (r"Cavity $Nu$, $Ra=10^3$-$10^4$", -4.33, 1.43),
            (r"Cavity $Nu$, $Ra=10^5$", 7.36, 8.63), (r"Cavity peak speed, $Ra=10^3$-$10^5$", -12.7, 5.2),
            ("Flat plate friction", -1.86, 3.11), ("Cylinder drag (vs Fornberg)", 8.3, 9.7)]
    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    tidy(ax)
    ax.axvline(0, color=INK, linewidth=0.8)
    for i, (_, lo, hi) in enumerate(rows):
        ax.plot([lo, hi], [i, i], color=BLUE, linewidth=2.4, solid_capstyle="round")
        ax.plot([lo, hi], [i, i], "o", color=BLUE, markersize=4)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.grid(False, axis="y")
    ax.set_xlim(-14, 11)
    ax.set_xlabel("signed error, lowest to highest run (%)")
    save(fig, "summary")


def modes():
    clamped = [0.15, -0.04, -0.11, -1.19, -0.56, 0.52, -1.21, -2.93, -2.02, 0.11]
    free = [(1, -0.22), (2, -0.88), (3, -0.61), (4, -1.18), (5, -2.46), (6, -1.91), (7, 0.16), (8, -4.61), (10, -7.23)]
    fig, ax = plt.subplots(figsize=(6.2, 2.5))
    tidy(ax)
    ax.axhline(0, color=INK, linewidth=0.8)
    ax.plot(range(1, 11), clamped, "o", color=BLUE, markersize=6, label="clamped-free (33,768 cells)")
    ax.plot([m for m, _ in free], [e for _, e in free], "s", color=ORANGE, markersize=5.5, label="free-free (8,100 cells)")
    ax.set_xticks(range(1, 11))
    ax.set_xlabel("mode number")
    ax.set_ylabel("error (%)")
    ax.legend(frameon=False, loc="lower left")
    save(fig, "modes")


def cavity():
    ra = [1e3, 1e3, 1e3, 1e4, 1e4, 5e4, 1e5, 1e5, 1e5, 1e5, 2e5]
    nu = [1.43, 0.88, 0.36, 0.13, -4.33, 5.57, 8.21, 8.63, 8.04, 7.36, 9.39]
    speed = [-12.0, -10.4, -12.7, -5.3, -5.4, 5.1, 4.8, 2.5, 5.2, 5.2, 6.7]
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    tidy(ax)
    ax.axhline(0, color=INK, linewidth=0.8)
    ax.semilogx(ra, nu, "o", color=BLUE, markersize=6, label="Nusselt number")
    ax.semilogx(ra, speed, "s", color=ORANGE, markersize=5.5, label="peak speed on the mid line")
    ax.set_xlabel(r"Rayleigh number ($5\times10^4$ and $2\times10^5$: interpolated reference)")
    ax.set_ylabel("error (%)")
    ax.legend(frameon=False, loc="lower right")
    save(fig, "cavity")


def pictures():
    """Crop the 3D view and its colour bar out of the window screenshots (1400 x 802)."""
    wide, narrow = (380, 146, 1398, 588), (380, 146, 1046, 588)    # narrow: the assistant panel was open
    for name, source, box in [
            ("beam", "static_cantilever_slender_4_results_2.1mm", wide),
            ("hole", "static_plate_with_a_hole_4_results_3.0mm_hole0.15", wide),
            ("mode1", "modal_cantilever_bar_5_mode1", wide),
            ("fin", "heat_fin_adiabatic_medium_4_results", narrow),
            ("topopt", "topopt_mbb_150x50_r4p5_6_shape", narrow),
            ("cavity_flow", "cht_cavity_Ra1e4_1.5mm_5_results", narrow),
            ("cylinder", "aero_cylinder_re40_5_results_medium", wide)]:
        Image.open(IMG / f"{source}.jpg").convert("RGB").crop(box).save(OUT / f"{name}.jpg", quality=92)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    summary()
    modes()
    cavity()
    pictures()
    print("figures written to", OUT)
