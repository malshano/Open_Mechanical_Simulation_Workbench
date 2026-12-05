"""Text from a study is data, not markup.

Qt shows a label's text as rich text when it looks like HTML, and rich text can load pictures: <img src="//host/share/a.png"> makes Windows
open that network path, and sends the user's login hash to that host. Part names, patch names, region names and the like come from STEP files
and project files that may be someone else's, and many labels show them as they are.

Two measures:
  * SafeBrowser: a text browser that never loads a resource (the assistant's transcript, which is Markdown from a model that may have read
    such a name). This one is complete.
  * install(): the labels, tool tips and message boxes of the application disarm the markup that loads a file (<img>, <link>, <object> ...,
    an src= or background= attribute, url( ... ) in a style) before they show a text. A deny-list: it is a net under the places that
    forget to escape a name, not a reason to stop escaping it (html.escape) where new text is built.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMessageBox, QTextBrowser, QTextEdit, QWidget

_TAGS = re.compile(r"<(?=\s*/?\s*(?:img|link|object|embed|iframe|script|style)\b)", re.I)
_ATTR = re.compile(r"<(?=[^>]*(?:\b(?:src|background)\s*=|\burl\s*\())", re.I)


def neutralise(text):
    """text with every tag that could load a file turned into plain text (its '<' becomes &lt;); anything else is unchanged."""
    if not isinstance(text, str) or "<" not in text:
        return text
    return _ATTR.sub("&lt;", _TAGS.sub("&lt;", text))


class SafeBrowser(QTextBrowser):
    """A text browser that loads nothing: no picture, style sheet or file named by the text it shows."""

    def loadResource(self, type_, name):  # noqa: ARG002
        return None


_done = False


def install() -> None:
    """Make the application's labels, tool tips, rich text boxes and message boxes disarm the text they are given (once)."""
    global _done
    if _done:
        return
    _done = True

    def wrap_text_arg(cls, name, index=0, rich_only=False):
        """cls.name(..., text, ...): the text argument at position `index` (after self) goes through neutralise."""
        orig = getattr(cls, name)

        def patched(self, *args, **kw):
            if len(args) > index and not (rich_only and hasattr(self, "textFormat") and self.textFormat() == Qt.PlainText):
                args = (*args[:index], neutralise(args[index]), *args[index + 1:])
            return orig(self, *args, **kw)

        patched.__name__ = name
        setattr(cls, name, patched)

    wrap_text_arg(QLabel, "__init__", 0)                  # QLabel("text", parent)
    wrap_text_arg(QLabel, "setText", 0, rich_only=True)
    wrap_text_arg(QWidget, "setToolTip", 0)
    wrap_text_arg(QTextEdit, "setHtml", 0)
    wrap_text_arg(QTextEdit, "insertHtml", 0)
    wrap_text_arg(QTextEdit, "append", 0)
    wrap_text_arg(QMessageBox, "setText", 0)
    wrap_text_arg(QMessageBox, "setInformativeText", 0)
    for static in ("information", "warning", "critical", "question"):      # QMessageBox.warning(parent, title, text, ...)
        orig = getattr(QMessageBox, static)

        def make(orig=orig):
            def patched(parent, title, text, *a, **k):
                return orig(parent, title, neutralise(text), *a, **k)
            return staticmethod(patched)
        setattr(QMessageBox, static, make())
