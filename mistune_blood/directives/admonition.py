"""Notes, warnings and the like."""

from typing import TYPE_CHECKING, Any, Dict, Match

from ..util import escape as escape_text
from ._base import BaseDirective, DirectivePlugin

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BlockState
    from ..markdown import Markdown


class Admonition(DirectivePlugin):
    SUPPORTED_NAMES = set("attention caution danger error hint important note tip warning".split())

    def parse(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Dict[str, Any]:
        name = self.parse_type(m)
        attrs = {"name": name}
        options = dict(self.parse_options(m))
        if "class" in options:
            attrs["class"] = options["class"]
        title = {"type": "admonition_title", "text": self.parse_title(m) or name.capitalize()}
        body = self.parse_tokens(block, self.parse_content(m), state)
        children = [title, {"type": "admonition_content", "children": body}]
        return {"type": "admonition", "children": children, "attrs": attrs}

    def __call__(self, directive: BaseDirective, md: "Markdown") -> None:
        for name in self.SUPPORTED_NAMES:
            directive.register(name, self.parse)
        assert md.renderer is not None
        if md.renderer.NAME == "html":
            md.renderer.register("admonition", render_admonition)
            md.renderer.register("admonition_title", render_admonition_title)
            md.renderer.register("admonition_content", render_admonition_content)


def render_admonition(self: Any, text: str, name: str, **attrs: Any) -> str:
    extra = attrs.get("class")
    names = "admonition " + name + (" " + escape_text(extra) if extra else "")
    return '<section class="' + names + '">\n' + text + "</section>\n"


def render_admonition_title(self: Any, text: str) -> str:
    return '<p class="admonition-title">' + text + "</p>\n"


def render_admonition_content(self: Any, text: str) -> str:
    return text
