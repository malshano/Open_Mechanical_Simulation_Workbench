"""Makes the pictures of the README and the wiki: each is a crop of a full-window screenshot of the benchmark runs (docs/benchmarks/img),
so that the part that matters (the model, the mesh, the result card) is large enough to read.

    python benchmarks/ui/make_readme_pictures.py            (writes docs/readme_img/readme_*.jpg)
    python benchmarks/ui/make_readme_pictures.py --sheet X  (writes one contact sheet X.png of all crops, to check them)

The boxes are (left, top, right, bottom) in pixels of the source picture.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "benchmarks" / "img"
OUT = ROOT / "docs" / "readme_img"

CROPS = {
    "readme_beam_mesh": ("example_cantilever_slender_3_mesh.jpg", (690, 225, 1150, 470)),
    "readme_beam_stress": ("example_cantilever_slender_4_result_card.jpg", (670, 240, 1150, 445)),
    "readme_beam_card": ("example_cantilever_slender_4_result_card.jpg", (0, 385, 380, 770)),
    "readme_cavity_mesh": ("cht_cavity_Ra1e4_1.5mm_3_mesh.jpg", (385, 170, 1000, 590)),
    "readme_cavity_speed": ("cht_cavity_Ra1e4_1.5mm_5_results.jpg", (380, 140, 1050, 590)),
    "readme_cylinder_mesh": ("aero_cylinder_re40_medium_4_mesh_cut_size.jpg", (385, 190, 1065, 590)),
    "readme_topopt_shape": ("topopt_mbb_150x50_r4p5_6_shape.jpg", (380, 140, 1050, 590)),
    "readme_plate_layers": ("aero_plate_coarse_4c_layers.jpg", (380, 140, 1400, 600)),
}


def crop(name: str) -> Image.Image:
    src, box = CROPS[name]
    return Image.open(IMG / src).convert("RGB").crop(box)


def main() -> None:
    if "--sheet" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--sheet") + 1])
        tiles = [(n, crop(n)) for n in CROPS]
        w = 520
        rows = []
        for n, im in tiles:
            im = im.resize((w, int(im.height * w / im.width)))
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, 220, 14), fill=(0, 0, 0))
            d.text((2, 1), n, fill=(255, 255, 0))
            rows.append(im)
        cols, h = 2, 0
        pairs = [rows[i:i + cols] for i in range(0, len(rows), cols)]
        sheet = Image.new("RGB", (cols * w, sum(max(i.height for i in p) for p in pairs)), (30, 30, 30))
        y = 0
        for p in pairs:
            for k, im in enumerate(p):
                sheet.paste(im, (k * w, y))
            y += max(i.height for i in p)
        sheet.save(out)
        print("wrote", out, sheet.size)
        return
    for n in CROPS:
        im = crop(n)
        OUT.mkdir(exist_ok=True)
        path = OUT / f"{n}.jpg"
        im.save(path, quality=88, optimize=True)
        print(n, im.size, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
