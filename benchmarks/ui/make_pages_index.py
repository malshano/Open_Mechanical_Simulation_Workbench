"""Writes docs/index.md, the home page of the GitHub Pages site, from README.md.

    python benchmarks/ui/make_pages_index.py

The site source is the docs/ folder. Links in the README are relative to the repository root, so they are changed to be relative to docs/.
Do not edit docs/index.md by hand: tests/test_pages_site.py fails when it differs from this output.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
OUT = ROOT / "docs" / "index.md"
REPO = "https://github.com/malshano/Open_Mechanical_Simulation_Workbench"
FRONT = "---\ntitle: Mechanical Simulation Workbench\n---\n\n"
NOTE = "<!-- Generated from README.md by benchmarks/ui/make_pages_index.py. Do not edit. -->\n\n"


def convert(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = text.replace("](docs/", "](").replace('src="docs/', 'src="').replace('href="docs/', 'href="')
    # files outside docs/ are on GitHub
    for name in ("CONTRIBUTING.md", "SECURITY.md", "LICENSE", "requirements.txt"):
        text = text.replace(f"]({name})", f"]({REPO}/blob/staging/{name})")
    text = re.sub(r"\]\((examples|benchmarks|simwb|tests)/", lambda m: f"]({REPO}/tree/staging/{m.group(1)}/", text)
    return FRONT + NOTE + text


def main() -> None:
    OUT.write_text(convert(README.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
