"""docs/benchmarks/index.html (the page of the literature benchmarks): every link, picture and in-page anchor exists, it loads nothing from the network, every benchmark
module document and the references are linked, and every study that has a benchmark example is named in it."""
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "benchmarks"
PAGE = DOCS / "index.html"


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.imgs, self.ids, self.external, self.anchors, self.title = [], [], set(), [], [], ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            (self.anchors if a["href"].startswith("#") else self.links).append(a["href"])
        if tag == "img":
            self.imgs.append(a.get("src", ""))
            assert a.get("alt"), "a picture without text for the screen reader"
        for key in ("src", "href"):
            v = a.get(key, "")
            if tag in ("script", "link", "img", "iframe", "source") and (v.startswith(("http:", "https:", "//"))):
                self.external.append(v)
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def _scan():
    s = Scan()
    s.feed(PAGE.read_text(encoding="utf-8"))
    return s


def test_the_page_exists_and_is_self_contained():
    assert PAGE.is_file()
    text = PAGE.read_text(encoding="utf-8")
    s = _scan()
    assert s.title.strip() and not s.external, s.external
    assert "<style>" in text and "prefers-color-scheme: dark" in text and "viewport" in text            # (light and dark, readable on a narrow screen)
    assert "@import" not in text and "url(http" not in text


def test_every_link_and_picture_of_the_page_exists():
    s = _scan()
    assert len(s.imgs) >= 20 and len(s.links) >= 10
    missing = [r for r in s.links + s.imgs if not r.startswith(("http:", "https:", "mailto:")) and not (DOCS / r.split("#")[0]).resolve().is_file()]
    assert not missing, missing
    assert not [a for a in s.anchors if a[1:] not in s.ids], "an in-page link without its heading"


def test_the_page_links_every_module_document_and_the_references():
    links = set(_scan().links)
    for d in ("static_structural", "vibration_modal", "heat_conduction", "topology_optimization", "cht_enclosure", "external_aero"):
        assert f"{d}.md" in links, d
    assert "REFERENCES.md" in links


def test_the_page_says_the_honest_things():
    text = PAGE.read_text(encoding="utf-8")
    for needle in ("Coming soon", "+8 %", "not found", "wall-layer", "5.5", "5.0", "not independently graded", "recalled"):
        assert needle in text, needle


def test_the_references_file_names_every_source_the_examples_cite():
    from simwb import benchmark_examples as b

    text = (DOCS / "REFERENCES.md").read_text(encoding="utf-8")
    for key in ("Timoshenko", "Peterson", "Blevins", "Incropera", "Andreassen", "de Vahl Davis", "Blasius", "Dennis", "Tritton", "Heisler"):
        assert key in text, key
    for cite in (b.TIMOSHENKO, b.PETERSON, b.BLEVINS, b.INCROPERA, b.ANDREASSEN, b.VAHLDAVIS, b.BLASIUS, b.DENNIS):
        assert cite
    assert "not verified" in text
