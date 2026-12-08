"""Every picture of the external-aerodynamics benchmark is described in docs/benchmarks/external_aero.md, and every picture the document names exists
and is small (no orphan files, no missing files, each under about 250 KB). Also: the manuals point to the module document."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "benchmarks" / "external_aero.md"
IMG = ROOT / "docs" / "benchmarks" / "img"


def _refs():
    return re.findall(r"!\[[^\]]*\]\(img/([^)\s]+)\)", DOC.read_text(encoding="utf-8"))


def test_every_aero_picture_is_in_the_document():
    on_disk = {p.name for p in IMG.glob("aero_*")}
    refs = set(_refs())
    assert on_disk - refs == set(), f"pictures that the document does not show: {sorted(on_disk - refs)}"


def test_every_picture_the_document_names_exists_and_is_small():
    refs = _refs()
    assert refs, "the document shows no pictures"
    for r in refs:
        p = IMG / r
        assert p.exists(), f"missing picture {r}"
        assert p.stat().st_size < 250 * 1024, f"{r} is {p.stat().st_size // 1024} KB"


def test_every_picture_has_a_caption():
    text = DOC.read_text(encoding="utf-8")
    for m in re.finditer(r"!\[([^\]]*)\]\(img/([^)\s]+)\)", text):
        assert len(m.group(1).split()) >= 8, f"the caption of {m.group(2)} is too short to say what it shows"


def test_manuals_point_to_the_module_document():
    """The technical manual names the record of the module; the user manual names the report for readers."""
    assert "benchmarks/external_aero.md" in (ROOT / "docs" / "TECHNICAL_MANUAL.md").read_text(encoding="utf-8")
    assert "benchmarks/SimWB_verification_benchmarks.pdf" in (ROOT / "docs" / "USER_MANUAL.md").read_text(encoding="utf-8")
