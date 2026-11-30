"""What the window says about a literature-benchmark example: the note in the Setup step (the problem, the source, the published value, how close the benchmark
got, what to press next) and, after the solve, the result next to the published value in the Results summary. Both are plain text on the usual cards, so they follow
the light and dark themes and the Simple / Expert switch like the rest of the panels."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout

from . import theme
from .. import benchmark_examples
from .ids import wid
from .panels.common import Section, _muted


def _item() -> QFrame:
    f = QFrame()
    f.setObjectName("item")
    f.setAttribute(Qt.WA_StyledBackground, True)
    return f


def _text(text: str, tone: str = "") -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if tone:
        lab.setStyleSheet(f"color: {theme.tokens()[tone + '_text']};")
    return lab


def fmt_value(v, unit: str = "", digits: int = 4) -> str:
    if v is None:
        return "-"
    s = f"{v:.{digits}g}" if abs(v) < 10 ** digits else f"{v:.0f}"
    return f"{s} {unit}".strip()


def note_section(b: dict) -> Section:
    """The 'Literature benchmark' block of the Setup step."""
    s = Section("Literature benchmark", "setup.benchmark", expanded=True)
    card = _item()
    v = QVBoxLayout(card)
    v.setContentsMargins(10, 8, 10, 8)
    v.setSpacing(6)
    v.addWidget(wid(_text(b["problem"]), "setup.benchmark.problem"))
    v.addWidget(wid(_text("Published value" + ("s" if len(b["expected"]) > 1 else "") + ":"), "setup.benchmark.expected_head"))
    for i, e in enumerate(b["expected"]):
        line = f"•  {e['label']}: " + (f"{fmt_value(e['value'], e.get('unit', ''), 5)}" if e.get("value") is not None else e.get("text", ""))
        v.addWidget(wid(_text(line), f"setup.benchmark.expected.{i}"))
    v.addWidget(wid(_text("Source: " + b["reference"]), "setup.benchmark.reference"))
    v.addWidget(wid(_text("How close the benchmark got: " + b["accuracy"]), "setup.benchmark.accuracy"))
    v.addWidget(wid(_text("This example is ready: " + b["steps"], "ok"), "setup.benchmark.steps"))
    v.addWidget(wid(_muted(f"The full write-up (setup, mesh studies, pictures, limits) is {b['doc']} in the Workbench folder."), "setup.benchmark.doc"))
    s.body.addWidget(card)
    return s


def result_card(project) -> QFrame | None:
    """The finished result next to the published value, or None when this study is not a benchmark example (or has no finished result)."""
    try:
        c = benchmark_examples.compare(project)
    except Exception:  # noqa: BLE001
        return None
    if c is None:
        return None
    card = _item()
    card.setObjectName("item")
    v = QVBoxLayout(card)
    v.setContentsMargins(10, 8, 10, 8)
    v.setSpacing(6)
    head = QLabel("LITERATURE BENCHMARK: THIS RESULT AGAINST THE PUBLISHED VALUE")
    head.setObjectName("h")
    head.setWordWrap(True)
    v.addWidget(wid(head, "results.benchmark.head"))
    grid = QGridLayout()
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(4)
    for j, t in enumerate(("", "This run", "Published", "Difference")):
        lab = _muted(t)
        grid.addWidget(lab, 0, j)
    for i, r in enumerate(c["rows"], 1):
        name = _text(r["label"] + (f"  ({r['note']})" if r.get("note") else ""))
        grid.addWidget(wid(name, f"results.benchmark.{i - 1}.label"), i, 0)
        grid.addWidget(wid(_text(fmt_value(r["measured"], r["unit"], r.get("digits", 4))), f"results.benchmark.{i - 1}.measured"), i, 1)
        grid.addWidget(wid(_text(fmt_value(r["literature"], r["unit"], r.get("digits", 4))), f"results.benchmark.{i - 1}.literature"), i, 2)
        e = r.get("error_pct")
        tone = "" if e is None else "ok" if abs(e) < 3 else "warn" if abs(e) < 10 else "bad"
        grid.addWidget(wid(_text("-" if e is None else f"{e:+.2f} %", tone), f"results.benchmark.{i - 1}.error"), i, 3)
    grid.setColumnStretch(0, 3)
    v.addLayout(grid)
    v.addWidget(wid(_muted("Difference = (this run - published) / published. " + c["accuracy"]), "results.benchmark.accuracy"))
    v.addWidget(wid(_muted("Source: " + c["reference"]), "results.benchmark.reference"))
    return card
