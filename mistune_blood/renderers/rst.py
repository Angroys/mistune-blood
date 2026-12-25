"""reStructuredText."""

from typing import Any, Dict, Iterable

from .. import _native
from ..core import BaseRenderer, BlockState
from ..util import strip_end
from ._list import render_list, render_list_item

_BREAK = "<linebreak>"
_FLOWS = ("paragraph", "block_text", "thematic_break", "linebreak", "heading")


def _indent(text: str) -> str:
    return _native.text(28, text, 0, b"   ")


def _line_block(text: str) -> str:
    """Lines that must stay lines get a bar each."""
    return "\n".join("| " + x for x in text.split(_BREAK)) if _BREAK in text else text


class RSTRenderer(BaseRenderer):
    """Writes tokens as reStructuredText."""

    NAME = "rst"

    #: what a heading of each level is underlined with
    HEADING_MARKERS = {1: "=", 2: "-", 3: "~", 4: "^", 5: '"', 6: "'"}
    INLINE_IMAGE_PREFIX = "img-"

    def iter_tokens(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> Iterable[str]:
        prev = None
        for tok in tokens:
            if tok["type"] != "blank_line":
                tok["prev"] = prev
                prev = tok
                yield self.render_token(tok, state)

    def __call__(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> str:
        # Images inside text become substitutions, which are defined at the end.
        state.env["inline_images"] = []
        out = self.render_tokens(tokens, state)
        return strip_end(out + "\n\n".join(self.render_referrences(state)) + "\n")

    def render_referrences(self, state: BlockState) -> Iterable[str]:
        for i, tok in enumerate(state.env["inline_images"]):
            alt = self.render_children(tok, state)
            yield ".. |%s%d| image:: %s\n   :alt: %s" % (self.INLINE_IMAGE_PREFIX, i, tok["attrs"]["url"], alt)

    def render_children(self, token: Dict[str, Any], state: BlockState) -> str:
        return self.render_tokens(token["children"], state)

    def text(self, token: Dict[str, Any], state: BlockState) -> str:
        return token["raw"].replace("|", r"\|")

    def emphasis(self, token: Dict[str, Any], state: BlockState) -> str:
        return "*" + self.render_children(token, state) + "*"

    def strong(self, token: Dict[str, Any], state: BlockState) -> str:
        return "**" + self.render_children(token, state) + "**"

    def link(self, token: Dict[str, Any], state: BlockState) -> str:
        return "`" + self.render_children(token, state) + " <" + token["attrs"]["url"] + ">`__"

    def image(self, token: Dict[str, Any], state: BlockState) -> str:
        images = state.env["inline_images"]
        images.append(token)
        return "|%s%d|" % (self.INLINE_IMAGE_PREFIX, len(images) - 1)

    def codespan(self, token: Dict[str, Any], state: BlockState) -> str:
        return "``" + token["raw"] + "``"

    def linebreak(self, token: Dict[str, Any], state: BlockState) -> str:
        return _BREAK

    def softbreak(self, token: Dict[str, Any], state: BlockState) -> str:
        return " "

    def inline_html(self, token: Dict[str, Any], state: BlockState) -> str:
        return ""

    def paragraph(self, token: Dict[str, Any], state: BlockState) -> str:
        kids = token["children"]
        if len(kids) == 1 and kids[0]["type"] == "image":
            attrs = kids[0]["attrs"]
            alt = self.render_children(kids[0], state)
            title = attrs.get("title")
            option = "\n   :alt: " + title if title else ""
            return ".. figure:: " + attrs["url"] + option + "\n\n" + _indent(alt) + "\n\n"
        return _line_block(self.render_tokens(kids, state)) + "\n\n"

    def heading(self, token: Dict[str, Any], state: BlockState) -> str:
        text = self.render_children(token, state)
        return text + "\n" + self.HEADING_MARKERS[token["attrs"]["level"]] * len(text) + "\n\n"

    def thematic_break(self, token: Dict[str, Any], state: BlockState) -> str:
        return "--------------\n\n"

    def block_text(self, token: Dict[str, Any], state: BlockState) -> str:
        return _line_block(self.render_children(token, state)) + "\n"

    def block_code(self, token: Dict[str, Any], state: BlockState) -> str:
        info = token.get("attrs", {}).get("info")
        code = _indent(token["raw"])
        return ".. code:: " + info.split()[0] + "\n\n" + code + "\n" if info else "::\n\n" + code + "\n\n"

    def block_quote(self, token: Dict[str, Any], state: BlockState) -> str:
        text = _indent(self.render_children(token, state))
        prev = token.get("prev")
        # After another indented block an empty comment keeps the two apart.
        return "..\n\n" + text if prev and prev["type"] not in _FLOWS else text

    def block_html(self, token: Dict[str, Any], state: BlockState) -> str:
        return ".. raw:: html\n\n" + _indent(token["raw"]) + "\n\n"

    def block_error(self, token: Dict[str, Any], state: BlockState) -> str:
        return ""

    def list(self, token: Dict[str, Any], state: BlockState) -> str:
        return render_list(self, token, state)

    def list_item(self, token: Dict[str, Any], state: BlockState) -> str:
        return render_list_item(self, token, state)

    def task_list_item(self, token: Dict[str, Any], state: BlockState) -> str:
        checked = token.get("attrs", {}).get("checked")
        return render_list_item(self, token, state, "[x] " if checked else "[ ] ")
