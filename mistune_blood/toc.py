"""Tables of contents."""

import re
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, Optional, Tuple

from .core import BlockState
from .util import escape, striptags

if TYPE_CHECKING:
    from .markdown import Markdown

_ID = re.compile(r"""\bid\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)


def add_toc_hook(
    md: "Markdown",
    min_level: int = 1,
    max_level: int = 3,
    heading_id: Optional[Callable[[Dict[str, Any], int], str]] = None,
) -> None:
    """Collects the headings of a text in ``state.env["toc_items"]``, for :func:`render_toc_ul`.

    :param md: the Markdown instance
    :param min_level: the first level to collect
    :param max_level: the last level to collect
    :param heading_id: gives a heading its id, from its token and index
    """
    make = heading_id or _heading_id

    def toc_hook(md: "Markdown", state: BlockState) -> None:
        headings = [t for t in state.tokens if t["type"] == "heading" and min_level <= t["attrs"]["level"] <= max_level]
        ids = _HeadingIdAllocator(state, headings)
        items = []
        for i, tok in enumerate(headings):
            if not tok["attrs"].get("id"):
                # Ids that the caller makes are the caller's business, even if they repeat.
                ids.assign(tok, make(tok, i), ensure_unique=heading_id is None)
            items.append(normalize_toc_item(md, tok, parent=state))
        state.env["toc_items"] = items

    md.before_render_hooks.append(toc_hook)


def _heading_id(token: Dict[str, Any], index: int) -> str:
    return "toc_%d" % (index + 1)


class _HeadingIdAllocator:
    """Gives out ids that neither the source nor another heading uses."""

    def __init__(self, state: BlockState, headings: Iterable[Dict[str, Any]]) -> None:
        self.used_ids = {m[1] or m[2] for m in _ID.finditer(state.src)}
        self.used_ids.update(filter(None, (t.get("attrs", {}).get("id") for t in headings)))

    def assign(self, token: Dict[str, Any], value: str, ensure_unique: bool = True) -> str:
        name, n = value, 0
        while ensure_unique and name in self.used_ids:
            n += 1
            name = "%s_%d" % (value, n)
        self.used_ids.add(name)
        token["attrs"]["id"] = name
        return name


def normalize_toc_item(md: "Markdown", token: Dict[str, Any], parent: Optional[Any] = None) -> Tuple[int, str, str]:
    """(level, id, text without tags) of a heading."""
    tokens = md.inline(token["text"], parent.env if parent else {})
    assert md.renderer is not None
    text = striptags(md.renderer(tokens, BlockState()))
    return token["attrs"]["level"], token["attrs"]["id"], text


def render_toc_ul(toc: Iterable[Tuple[int, str, str]]) -> str:
    """Nested ``<ul>`` lists for (level, id, text) items."""
    if not toc:
        return ""
    out = ""
    open_levels: list = []
    for level, ident, text in toc:
        item = '<li><a href="#' + escape(ident) + '">' + text + "</a>"
        if not open_levels:
            open_levels.append(level)
        elif level > open_levels[-1]:
            out += "\n<ul>\n"
            open_levels.append(level)
        elif level == open_levels[-1]:
            out += "</li>\n"
        else:
            open_levels.pop()
            while open_levels and level < open_levels[-1]:
                open_levels.pop()
                out += "</li>\n</ul>\n"
            if open_levels and level == open_levels[-1]:
                out += "</li>\n</ul>\n</li>\n"
            else:
                out += "</li>\n"
                open_levels.append(level)
        out += item
    if not out:
        return ""
    return "<ul>\n" + out + "</li>\n</ul>\n" * len(open_levels)
