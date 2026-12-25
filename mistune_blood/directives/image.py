"""Images on their own, with a size, and figures with a caption."""

import re
from typing import TYPE_CHECKING, Any, Dict, List, Match, Optional

from ..util import escape_url
from ._base import BaseDirective, DirectivePlugin

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BlockState
    from ..markdown import Markdown
    from ..renderers.html import HTMLRenderer

__all__ = ["Image", "Figure"]

_size = re.compile(r"^\d+(?:\.\d+)?(?:px|ch|em|rem|ex|rex|vw|vh|%)?$")
_aligns = ("top", "middle", "bottom", "left", "center", "right")


def _parse_attrs(options: Dict[str, Any]) -> Dict[str, Any]:
    """The options an image can have, without those that make no sense."""
    attrs = {}
    if "alt" in options:
        attrs["alt"] = options["alt"]
    if options.get("align") in _aligns:
        attrs["align"] = options["align"]
    for name in ("height", "width"):
        if _size.fullmatch(options.get(name) or ""):
            attrs[name] = options[name]
    if "target" in options:
        attrs["target"] = escape_url(options["target"])
    return attrs


class Image(DirectivePlugin):
    NAME = "image"

    def parse(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Dict[str, Any]:
        attrs = _parse_attrs(dict(self.parse_options(m)))
        attrs["src"] = self.parse_title(m)
        return {"type": "block_image", "attrs": attrs}

    def __call__(self, directive: BaseDirective, md: "Markdown") -> None:
        directive.register(self.NAME, self.parse)
        assert md.renderer is not None
        if md.renderer.NAME == "html":
            md.renderer.register("block_image", render_block_image)


def render_block_image(
    self: "HTMLRenderer",
    src: str,
    alt: Optional[str] = None,
    width: Optional[str] = None,
    height: Optional[str] = None,
    **attrs: Any,
) -> str:
    image: Dict[str, object] = {"src": self.sanitize_url(src), "alt": alt or None}
    style = ""
    for name, value in (("width", width), ("height", height)):
        if value and _size.fullmatch(value):
            if value.isdigit():
                image[name] = value
            else:
                style += name + ":" + value + ";"
    image["style"] = style or None
    img = "<img" + self.render_attrs(image) + " />"

    outer = {"class": "block-image" + (" align-" + attrs["align"] if attrs.get("align") else "")}
    target = attrs.get("target")
    if target:
        outer["href"] = self.sanitize_url(target)
        return "<a" + self.render_attrs(outer) + ">" + img + "</a>\n"
    return "<div" + self.render_attrs(outer) + ">" + img + "</div>\n"


class Figure(DirectivePlugin):
    NAME = "figure"

    def parse_directive_content(
        self, block: "BlockParser", m: Match[str], state: "BlockState"
    ) -> Optional[List[Dict[str, Any]]]:
        """The first paragraph is the caption and the rest the legend."""
        content = self.parse_content(m)
        if not content:
            return None
        tokens = list(self.parse_tokens(block, content, state))
        first, rest = tokens[0], tokens[1:]
        if first["type"] != "paragraph":
            return None
        first["type"] = "figcaption"
        return [first, {"type": "legend", "children": rest}] if rest else [first]

    def parse(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Dict[str, Any]:
        options = dict(self.parse_options(m))
        image = _parse_attrs(options)
        image["src"] = self.parse_title(m)
        attrs = {}
        align = image.pop("align", None)
        if align:
            attrs["align"] = align
        if _size.fullmatch(options.get("figwidth") or ""):
            attrs["figwidth"] = options["figwidth"]
        if "figclass" in options:
            attrs["figclass"] = options["figclass"]
        children = [{"type": "block_image", "attrs": image}]
        children += self.parse_directive_content(block, m, state) or []
        return {"type": "figure", "attrs": attrs, "children": children}

    def __call__(self, directive: BaseDirective, md: "Markdown") -> None:
        directive.register(self.NAME, self.parse)
        assert md.renderer is not None
        if md.renderer.NAME == "html":
            md.renderer.register("figure", render_figure)
            md.renderer.register("block_image", render_block_image)
            md.renderer.register("figcaption", render_figcaption)
            md.renderer.register("legend", render_legend)


def render_figure(
    self: "HTMLRenderer",
    text: str,
    align: Optional[str] = None,
    figwidth: Optional[str] = None,
    figclass: Optional[str] = None,
) -> str:
    names = "figure" + (" align-" + align if align else "") + (" " + figclass if figclass else "")
    attrs: Dict[str, object] = {"class": names}
    if figwidth and _size.fullmatch(figwidth):
        attrs["style"] = "width:" + figwidth
    return "<figure" + self.render_attrs(attrs) + ">\n" + text + "</figure>\n"


def render_figcaption(self: Any, text: str) -> str:
    return "<figcaption>" + text + "</figcaption>\n"


def render_legend(self: Any, text: str) -> str:
    return '<div class="legend">\n' + text + "</div>\n"
