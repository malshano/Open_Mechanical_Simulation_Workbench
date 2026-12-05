"""The wiki pages made from the README and the docs: all pages exist, and no link is left that only works inside the repository."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmarks.ui import make_wiki as mk  # noqa: E402

PAGE_NAMES = {"Home", "Validation", "References", "User-Manual", "Technical-Manual", "Document-Guide", "_Sidebar", "_Footer"}


def _links(text):
    return re.findall(r'\]\(([^)\s]+)', text) + re.findall(r'(?:src|href)="([^"]+)"', text)


def _outside_fences(text):
    out, fence = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out.append(line)
    return "\n".join(out)


def test_all_pages_are_written(tmp_path):
    mk.build(tmp_path)
    assert {p.stem for p in tmp_path.glob("*.md")} == PAGE_NAMES


def test_every_link_works_in_the_wiki(tmp_path):
    mk.build(tmp_path)
    bad = []
    for page in tmp_path.glob("*.md"):
        for link in _links(_outside_fences(page.read_text(encoding="utf-8"))):
            if link.startswith(("http://", "https://", "mailto:", "#")):
                continue
            name = link.split("#")[0]
            if name not in PAGE_NAMES:
                bad.append((page.name, link))
    assert not bad, bad[:10]


def test_pictures_come_from_the_repository_and_exist(tmp_path):
    mk.build(tmp_path)
    home = (tmp_path / "Home.md").read_text(encoding="utf-8")
    pics = re.findall(r'src="([^"]+)"', home)
    assert len(pics) >= 8
    for p in pics:
        assert p.startswith(mk.RAW), p
        assert (ROOT / p[len(mk.RAW):]).exists(), p


def test_the_home_page_leads_with_the_validation(tmp_path):
    mk.build(tmp_path)
    home = (tmp_path / "Home.md").read_text(encoding="utf-8")
    assert [m.group(1) for m in re.finditer(r"^## (.+)$", home, flags=re.M)][0] == "Validation"


def test_the_manuals_keep_their_text(tmp_path):
    mk.build(tmp_path)
    for src, page in (("docs/USER_MANUAL.md", "User-Manual"), ("docs/TECHNICAL_MANUAL.md", "Technical-Manual")):
        a = len(re.findall(r"^#{1,3} ", (ROOT / src).read_text(encoding="utf-8"), flags=re.M))
        b = len(re.findall(r"^#{1,3} ", (tmp_path / f"{page}.md").read_text(encoding="utf-8"), flags=re.M))
        assert a == b, (src, a, b)


def test_no_raw_front_matter_is_left_in_a_page(tmp_path):
    mk.build(tmp_path)
    for page in tmp_path.glob("*.md"):
        text = page.read_text(encoding="utf-8")
        assert "how_to_use_this_file" not in text and "\naudience:" not in text, page.name
