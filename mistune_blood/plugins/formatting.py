"""``~~del~~``, ``==mark==``, ``^^insert^^``, ``^sup^`` and ``~sub~``."""

from ..helpers import PREVENT_BACKSLASH
from . import _register

__all__ = ["strikethrough", "mark", "insert", "superscript", "subscript"]

SUPERSCRIPT_PATTERN = r"\^(?:" + PREVENT_BACKSLASH + r"\\\^|\S|\\ )+?\^"
SUBSCRIPT_PATTERN = r"~(?:" + PREVENT_BACKSLASH + r"\\~|\S|\\ )+?~"

parse_strikethrough = _register.runs("strikethrough")
parse_mark = _register.runs("mark")
parse_insert = _register.runs("insert")
parse_superscript = _register.runs("superscript")
parse_subscript = _register.runs("subscript")


def render_strikethrough(renderer, text: str) -> str:
    return "<del>" + text + "</del>"


def render_mark(renderer, text: str) -> str:
    return "<mark>" + text + "</mark>"


def render_insert(renderer, text: str) -> str:
    return "<ins>" + text + "</ins>"


def render_superscript(renderer, text: str) -> str:
    return "<sup>" + text + "</sup>"


def render_subscript(renderer, text: str) -> str:
    return "<sub>" + text + "</sub>"


def _plugin(number, name, pattern, parse, render, before, doc):
    _register.inline(number, name, pattern, parse)
    install = _register.renders(**{name: render})

    def plugin(md) -> None:
        md.inline.register(name, pattern, parse, before=before)
        install(md)

    plugin.__name__ = plugin.__qualname__ = name
    plugin.__doc__ = doc
    return plugin


strikethrough = _plugin(
    12, "strikethrough", r"~~(?=[^\s~])", parse_strikethrough, render_strikethrough, "link",
    "``~~text~~`` becomes ``<del>text</del>``.",
)
mark = _plugin(
    13, "mark", r"==(?=[^\s=])", parse_mark, render_mark, "link", "``==text==`` becomes ``<mark>text</mark>``."
)
insert = _plugin(
    14, "insert", r"\^\^(?=[^\s\^])", parse_insert, render_insert, "link", "``^^text^^`` becomes ``<ins>text</ins>``."
)
superscript = _plugin(
    15, "superscript", SUPERSCRIPT_PATTERN, parse_superscript, render_superscript, "linebreak",
    "``2^10^`` becomes ``2<sup>10</sup>``.",
)
subscript = _plugin(
    16, "subscript", SUBSCRIPT_PATTERN, parse_subscript, render_subscript, "linebreak",
    "``H~2~O`` becomes ``H<sub>2</sub>O``.",
)
