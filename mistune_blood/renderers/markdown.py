"""Markdown again, in one style."""

import re
from typing import Any, Dict, Iterable

from .. import _native
from ..core import BaseRenderer, BlockState
from ..util import strip_end
from ._list import render_list, render_list_item

fenced_re = re.compile(r"^ {0,3}([`~]+)", re.M)


def _around(mark: str) -> Any:
    def render(self: "MarkdownRenderer", token: Dict[str, Any], state: BlockState) -> str:
        return mark + self.render_children(token, state) + mark

    return render


def _title(title: str) -> str:
    return ' "' + _native.text(21, title) + '"'


class MarkdownRenderer(BaseRenderer):
    """Writes tokens back as Markdown."""

    NAME = "markdown"

    def __call__(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> str:
        tokens = list(tokens)
        start = i = 0
        while i < len(tokens) and tokens[i]["type"] == "blank_line" and "newlines" in tokens[i]:
            start += tokens[i]["newlines"]
            i += 1
        out = self.render_tokens(tokens[i:], state) + "\n\n".join(self.render_referrences(state)) + "\n"
        return strip_end("\n" * start + out)

    def render_referrences(self, state: BlockState) -> Iterable[str]:
        for ref in state.env["ref_links"].values():
            title = ref.get("title")
            yield "[" + ref["label"] + "]: " + (ref["url"] or "<>") + (_title(title) if title else "")

    def render_children(self, token: Dict[str, Any], state: BlockState) -> str:
        return self.render_tokens(token["children"], state)

    def text(self, token: Dict[str, Any], state: BlockState) -> str:
        return _native.text(20, token["raw"])

    emphasis = _around("*")
    strong = _around("**")
    strikethrough = _around("~~")
    mark = _around("==")
    insert = _around("^^")

    def link(self, token: Dict[str, Any], state: BlockState) -> str:
        text = self.render_children(token, state)
        label = token.get("label")
        if label:
            return "[" + text + "][" + label + "]"
        url, title = token["attrs"]["url"], token["attrs"].get("title")
        if token["type"] == "link" and not title and url in (text, "mailto:" + text):
            return "<" + text + ">"
        if "(" in url or ")" in url:
            url = "<" + url + ">"
        return "[" + text + "](" + url + (_title(title) if title else "") + ")"

    def image(self, token: Dict[str, Any], state: BlockState) -> str:
        return "!" + self.link(token, state)

    def codespan(self, token: Dict[str, Any], state: BlockState) -> str:
        return _native.text(23, token["raw"])

    def linebreak(self, token: Dict[str, Any], state: BlockState) -> str:
        return "  \n"

    def softbreak(self, token: Dict[str, Any], state: BlockState) -> str:
        return "\n"

    def blank_line(self, token: Dict[str, Any], state: BlockState) -> str:
        return ""

    def inline_html(self, token: Dict[str, Any], state: BlockState) -> str:
        return token["raw"]

    def paragraph(self, token: Dict[str, Any], state: BlockState) -> str:
        return _native.text(22, self.render_children(token, state)) + "\n\n"

    def heading(self, token: Dict[str, Any], state: BlockState) -> str:
        level = token["attrs"]["level"]
        text = self.render_children(token, state)
        if level in (1, 2) and "\n" in text:
            # Only the underlined form can hold more than one line.
            return text + ("\n===\n\n" if level == 1 else "\n---\n\n")
        return "#" * level + " " + _native.text(26, text) + "\n\n"

    def thematic_break(self, token: Dict[str, Any], state: BlockState) -> str:
        return "***\n\n"

    def block_text(self, token: Dict[str, Any], state: BlockState) -> str:
        return _native.text(22, self.render_children(token, state)) + "\n"

    def block_code(self, token: Dict[str, Any], state: BlockState) -> str:
        code = token["raw"]
        if code and not code.endswith("\n"):
            code += "\n"
        fence = token.get("marker") or _native.text(24, code)
        return fence + token.get("attrs", {}).get("info", "") + "\n" + code + fence + "\n\n"

    def block_quote(self, token: Dict[str, Any], state: BlockState) -> str:
        return _native.text(28, self.render_children(token, state).rstrip("\n"), 1, b"> ") + "\n\n"

    def block_html(self, token: Dict[str, Any], state: BlockState) -> str:
        return token["raw"] + "\n\n"

    def block_error(self, token: Dict[str, Any], state: BlockState) -> str:
        return ""

    def list(self, token: Dict[str, Any], state: BlockState) -> str:
        return render_list(self, token, state)

    def list_item(self, token: Dict[str, Any], state: BlockState) -> str:
        return render_list_item(self, token, state)

    def task_list_item(self, token: Dict[str, Any], state: BlockState) -> str:
        checked = token.get("attrs", {}).get("checked")
        return render_list_item(self, token, state, "[x] " if checked else "[ ] ")

    def _row(self, cells: Iterable[Dict[str, Any]], state: BlockState) -> str:
        return "| " + " | ".join(MarkdownRenderer.table_cell(self, c, state) for c in cells) + " |"

    def _rule(self, cells: Iterable[Dict[str, Any]]) -> str:
        marks = {"left": ":---", "center": ":---:", "right": "---:"}
        return "| " + " | ".join(marks.get(c.get("attrs", {}).get("align"), "---") for c in cells) + " |"

    def table(self, token: Dict[str, Any], state: BlockState) -> str:
        parts = token.get("children", [])
        if not parts:
            return "\n"
        head = parts[0].get("children", [])
        lines = [self._row(head, state), self._rule(head)]
        if len(parts) > 1 and parts[1]:
            lines += [self._row(r.get("children", []), state) for r in parts[1].get("children", [])]
        return "\n".join(lines) + "\n\n"

    def table_head(self, token: Dict[str, Any], state: BlockState) -> str:
        cells = token.get("children", [])
        return self._row(cells, state) + "\n" + self._rule(cells)

    def table_body(self, token: Dict[str, Any], state: BlockState) -> str:
        return "\n".join(self.render_token(r, state).rstrip("\n") for r in token.get("children", []))

    def table_row(self, token: Dict[str, Any], state: BlockState) -> str:
        return self._row(token.get("children", []), state) + "\n"

    def table_cell(self, token: Dict[str, Any], state: BlockState) -> str:
        text = self.render_children(token, state) if "children" in token else token.get("raw", "")
        return _native.text(25, text)
