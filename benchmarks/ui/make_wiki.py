"""Writes the pages of the GitHub wiki from the README and the docs.

    python benchmarks/ui/make_wiki.py <folder of a clone of the wiki>
    (the wiki is a separate git repository: https://github.com/malshano/Open_Mechanical_Simulation_Workbench.wiki.git)

Then, in the wiki folder:  git add -A && git commit -m "..." && git push

Do not edit the wiki pages by hand: the next run replaces them. Edit README.md and docs/ in the repository.
Links in the sources are relative to the repository. In the wiki they are changed: a link to a document that is a wiki page goes to that
page, a picture goes to its raw file, and any other file goes to its page on GitHub.
"""
from __future__ import annotations

import posixpath
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = "https://github.com/malshano/Open_Mechanical_Simulation_Workbench"
BRANCH = "staging"
BLOB = f"{REPO}/blob/{BRANCH}/"
TREE = f"{REPO}/tree/{BRANCH}/"
RAW = f"https://raw.githubusercontent.com/malshano/Open_Mechanical_Simulation_Workbench/{BRANCH}/"

# repository path -> wiki page
PAGES = {
    "README.md": "Home",
    "docs/USER_MANUAL.md": "User-Manual",
    "docs/TECHNICAL_MANUAL.md": "Technical-Manual",
    "docs/INDEX.md": "Document-Guide",
    "docs/benchmarks/REFERENCES.md": "References",
    "docs/benchmarks/index.html": "Validation",
}
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp")
NOTE = "<!-- Made from {src} by benchmarks/ui/make_wiki.py. Do not edit here: edit the file in the repository. -->\n\n"

LINK = re.compile(r'(!?\[[^\]]*\]\()([^)\s]+)((?:\s+"[^"]*")?\))')
HTML_ATTR = re.compile(r'((?:src|href)=")([^"]+)(")')
OUTER_LINK = re.compile(r'(\)\]\()([^)\s]+)(\))')        # the second target of a picture that is a link: [![..](picture)](target)


YAML_BLOCK = re.compile(r"^---\n(?:[A-Za-z_]+:.*\n(?:[ \t]+.*\n)*)+---\n\n?", re.M)


def front_matter_removed(text: str) -> str:
    """Removes the YAML block (title, audience, ...) that the manuals have at the top. It may come after a note."""
    m = YAML_BLOCK.search(text)
    if m and text.count("\n", 0, m.start()) < 30:
        return text[:m.start()] + text[m.end():]
    return text


def target(url: str, base_dir: str) -> str:
    """The wiki form of a link found in a source file that is in base_dir (a repository folder, '' for the root)."""
    if url.startswith(("http://", "https://", "mailto:", "#")):
        return url
    path, _, frag = url.partition("#")
    repo_path = posixpath.normpath(posixpath.join(base_dir, path))
    tail = "#" + frag if frag else ""
    if repo_path in PAGES:
        return PAGES[repo_path] + tail
    if repo_path.lower().endswith(IMAGE_EXT):
        return RAW + repo_path
    if (ROOT / repo_path).is_dir():
        return TREE + repo_path + tail
    return BLOB + repo_path + tail


def convert(text: str, base_dir: str, src: str) -> str:
    text = front_matter_removed(text.replace("\r\n", "\n"))
    out, fence = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
            out.append(line)
            continue
        if not fence:
            line = LINK.sub(lambda m: m.group(1) + target(m.group(2), base_dir) + m.group(3), line)
            line = OUTER_LINK.sub(lambda m: m.group(1) + target(m.group(2), base_dir) + m.group(3), line)
            line = HTML_ATTR.sub(lambda m: m.group(1) + target(m.group(2), base_dir) + m.group(3), line)
        out.append(line)
    return NOTE.format(src=src) + "\n".join(out)


def validation_page() -> str:
    """The validation section of the README, then the list of the module reports."""
    text = (ROOT / "README.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    a = text.index("## Validation")
    b = text.index("## What it does")
    body = convert(text[a:b], "", "README.md").split("\n", 2)[2]          # (without the note line of convert)
    body = body.replace("## Validation", "# Validation", 1).replace("### Notes", "## Notes", 1)
    reports = [("Static structural", "static_structural.md"), ("Vibration", "vibration_modal.md"), ("Heat conduction", "heat_conduction.md"),
               ("Topology optimisation", "topology_optimization.md"), ("Electronics cooling (heated cavity)", "cht_enclosure.md"),
               ("External aerodynamics", "external_aero.md")]
    lines = ["", "## Reports", "",
             "Each report has the setup steps, the result tables, every picture with a caption, and the limits.", ""]
    lines += [f"- [{name}]({BLOB}docs/benchmarks/{f})" for name, f in reports]
    lines += ["- [Sources and their verification status](References)",
              f"- [Result files]({TREE}benchmarks/results) and [action logs]({TREE}docs/benchmarks/transcripts)",
              f"- [Overview page as HTML]({BLOB}docs/benchmarks/index.html) (open the file and select **Raw** to download it)"]
    return NOTE.format(src="README.md") + body.rstrip() + "\n" + "\n".join(lines) + "\n"


def sidebar() -> str:
    return "\n".join([
        "**[Home](Home)**", "",
        "**Validation**", "- [Results against published results](Validation)", "- [References](References)", "",
        "**Manuals**", "- [User manual](User-Manual)", "- [Technical manual](Technical-Manual)", "- [Which document to read](Document-Guide)", "",
        "**Project**", f"- [Source code]({REPO})", f"- [Releases]({REPO}/releases)", f"- [Contributing]({BLOB}CONTRIBUTING.md)", f"- [Security]({BLOB}SECURITY.md)", ""])


def footer() -> str:
    return f"These pages are made from the files in the [repository]({REPO}). To change them, edit the repository files.\n"


def build(out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    written = []

    def put(name: str, text: str) -> None:
        (out / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
        written.append(name)

    for repo_path, page in PAGES.items():
        if repo_path.endswith(".html"):
            continue
        base = posixpath.dirname(repo_path)
        put(page, convert((ROOT / repo_path).read_text(encoding="utf-8"), base, repo_path))
    put("Validation", validation_page())
    put("_Sidebar", sidebar())
    put("_Footer", footer())
    return written


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    names = build(Path(sys.argv[1]))
    print("wrote", ", ".join(names))
