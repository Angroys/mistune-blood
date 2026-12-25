"""A table of contents where a directive asks for one::

    .. toc:: Title
       :min-level: 1
       :max-level: 3
       :collapse:
"""

from typing import TYPE_CHECKING, Any, Dict, Match

from ..toc import _heading_id, _HeadingIdAllocator, normalize_toc_item, render_toc_ul
from ._base import BaseDirective, DirectivePlugin

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BaseRenderer, BlockState
    from ..markdown import Markdown


class TableOfContents(DirectivePlugin):
    def __init__(self, min_level: int = 1, max_level: int = 3) -> None:
        self.min_level = min_level
        self.max_level = max_level

    def generate_heading_id(self, token: Dict[str, Any], index: int) -> str:
        return _heading_id(token, index)

    def parse(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Dict[str, Any]:
        title = self.parse_title(m)
        low, high, collapse = self.min_level, self.max_level, False
        options = dict(self.parse_options(m))
        if options:
            collapse = "collapse" in options
            low = _normalize_level(options, "min-level", low)
            high = _normalize_level(options, "max-level", high)
            if low < self.min_level:
                raise ValueError('"min-level" option MUST be >= %s' % self.min_level)
            if high > self.max_level:
                raise ValueError('"max-level" option MUST be <= %s' % self.max_level)
            if low > high:
                raise ValueError('"min-level" option MUST be less than "max-level" option')
        attrs = {"min_level": low, "max_level": high, "collapse": collapse}
        return {"type": "toc", "text": title or "", "attrs": attrs}

    def toc_hook(self, md: "Markdown", state: "BlockState") -> None:
        """Gives headings ids, and every table its items."""
        tables = [t for t in state.tokens if t["type"] == "toc"]
        if not tables:
            return
        headings = [t for t in state.tokens if t["type"] == "heading"]
        ids = _HeadingIdAllocator(state, headings)
        items = []
        for i, tok in enumerate(headings):
            if not tok["attrs"].get("id"):
                ids.assign(tok, self.generate_heading_id(tok, i))
            items.append(normalize_toc_item(md, tok, parent=state))
        for tok in tables:
            attrs = tok["attrs"]
            attrs["toc"] = [x for x in items if attrs["min_level"] <= x[0] <= attrs["max_level"]]

    def __call__(self, directive: BaseDirective, md: "Markdown") -> None:
        # Only HTML has something to link to.
        if md.renderer and md.renderer.NAME == "html":
            directive.register("toc", self.parse)
            md.before_render_hooks.append(self.toc_hook)
            md.renderer.register("toc", render_html_toc)


def render_html_toc(renderer: "BaseRenderer", title: str, collapse: bool = False, **attrs: Any) -> str:
    head = '<details class="toc"' + ("" if collapse else " open") + ">\n"
    summary = "<summary>" + (title or "Table of Contents") + "</summary>\n"
    return head + summary + render_toc_ul(attrs["toc"]) + "</details>\n"


def _normalize_level(options: Dict[str, Any], name: str, default: Any) -> Any:
    level = options.get(name)
    if not level:
        return default
    try:
        return int(level)
    except (ValueError, TypeError):
        raise ValueError('"%s" option MUST be integer' % name)
