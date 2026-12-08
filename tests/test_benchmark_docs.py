"""The documents of the literature benchmarks (issue #64) keep their pictures in order: every picture of docs/benchmarks/img/ that belongs to the heat conduction, topology
optimisation and electronics cooling benchmarks is shown in its module document with a caption, every reference points to a file that exists, the manuals point to the module
documents, and no machine path is left in the committed records."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks" / "ui"))
import doc_images  # noqa: E402


def test_every_benchmark_picture_is_in_its_document_and_every_reference_exists():
    assert doc_images.check() == []


def test_every_picture_has_a_caption_with_its_step():
    for module in doc_images.MODULES:
        text = (doc_images.DOCS / f"{module}.md").read_text(encoding="utf-8")
        for p in doc_images.images_of(module):
            m = re.search(r"`" + re.escape(p.name) + r"`: (.+)", text)
            assert m and len(m.group(1)) > 40, f"{p.name} has no caption"


def test_the_manuals_point_to_the_benchmark_records_and_the_report():
    """The technical manual names the record of each module; the user manual names the report for readers."""
    technical = (ROOT / "docs" / "TECHNICAL_MANUAL.md").read_text(encoding="utf-8")
    for module in doc_images.MODULES:
        assert f"docs/benchmarks/{module}.md" in technical, f"TECHNICAL_MANUAL.md does not point to {module}.md"
    user = (ROOT / "docs" / "USER_MANUAL.md").read_text(encoding="utf-8")
    assert "docs/benchmarks/SimWB_verification_benchmarks.pdf" in user


def test_no_machine_path_is_left_in_the_records_of_the_benchmarks():
    files = [p for pat in ("docs/benchmarks/transcripts/heat_*.txt", "docs/benchmarks/transcripts/topopt_*.txt", "docs/benchmarks/transcripts/cht_*.txt", "benchmarks/results/heat_*.json",
                           "benchmarks/results/topopt_*.json", "benchmarks/results/cht_*.json", "docs/benchmarks/heat_conduction.md", "docs/benchmarks/topology_optimization.md",
                           "docs/benchmarks/cht_enclosure.md") for p in ROOT.glob(pat)]
    assert files
    bad = [p.name for p in files if re.search(r"[A-Za-z]:[\/]+(Users|Github)", p.read_text(encoding="utf-8"))]
    assert not bad, bad
