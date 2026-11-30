"""The GitHub Pages site (docs/) must match the README, and every link and picture in it must exist."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmarks.ui import make_pages_index as mk  # noqa: E402


def test_the_site_home_page_is_made_from_the_readme():
    want = mk.convert((ROOT / "README.md").read_text(encoding="utf-8"))
    have = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    assert have.replace("\r\n", "\n") == want, "docs/index.md is out of date: run python benchmarks/ui/make_pages_index.py"


def test_every_local_link_and_picture_of_the_home_page_exists():
    text = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    targets = re.findall(r'\]\(([^)#\s]+)', text) + re.findall(r'(?:src|href)="([^"#]+)"', text)
    missing = []
    for t in targets:
        if t.startswith(("http://", "https://", "mailto:")):
            continue
        if not (ROOT / "docs" / t).exists():
            missing.append(t)
    assert not missing, missing


def test_the_readme_links_exist_in_the_repository():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = re.findall(r'\]\(([^)#\s]+)', text) + re.findall(r'(?:src|href)="([^"#]+)"', text)
    missing = [t for t in targets if not t.startswith(("http://", "https://")) and not (ROOT / t).exists()]
    assert not missing, missing


def test_the_site_is_configured_and_keeps_the_internal_notes_out():
    cfg = (ROOT / "docs" / "_config.yml").read_text(encoding="utf-8")
    assert "theme:" in cfg and "HANDOVER.md" in cfg and "HANDOVER_FULL.md" in cfg


def test_the_readme_leads_with_the_validation():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    first = [m.group(1) for m in re.finditer(r"^## (.+)$", text, flags=re.M)][0]
    assert first == "Validation"
