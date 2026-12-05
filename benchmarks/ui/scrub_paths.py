"""Removes machine paths from the committed records of the benchmark runs (transcripts and json): a path inside the repository is made relative to it, a path in the temporary folder
becomes `<temp>/name`. The driver now writes paths this way itself (`driver.shown_path`); this is for records made before that.

    python benchmarks/ui/scrub_paths.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEP = r"(?:\\\\|\\|/)+"
REPO = re.compile(r"[A-Za-z]:" + SEP + r"Github" + SEP + r"MechanicalSimulationWorkbench(?:-[\w-]+)?" + SEP)
TEMP = re.compile(r"[A-Za-z]:" + SEP + r"Users" + SEP + r"[^\\/\s\"']+" + SEP + r"AppData" + SEP + r"Local" + SEP + r"Temp" + SEP + r"(?:[^\\/\s\"']+" + SEP + r")*")
FILES = ["docs/benchmarks/transcripts/heat_*.txt", "docs/benchmarks/transcripts/topopt_*.txt", "docs/benchmarks/transcripts/cht_*.txt", "benchmarks/results/ui_transcripts/*.txt",
         "benchmarks/results/heat_*.json", "benchmarks/results/topopt_*.json", "benchmarks/results/cht_*.json", "docs/benchmarks/heat_conduction.md",
         "docs/benchmarks/topology_optimization.md", "docs/benchmarks/cht_enclosure.md"]


def main():
    n = 0
    for pat in FILES:
        for f in sorted(ROOT.glob(pat)):
            t = f.read_text(encoding="utf-8")
            u = TEMP.sub("<temp>/", REPO.sub("", t))
            if u != t:
                f.write_text(u, encoding="utf-8")
                n += 1
    print("files changed:", n)


if __name__ == "__main__":
    main()
