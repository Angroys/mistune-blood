"""Other files, from the folder of the one that is read or below it."""

import os
from typing import TYPE_CHECKING, Any, Dict, List, Match, Union

from ._base import BaseDirective, DirectivePlugin

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BlockState
    from ..markdown import Markdown
    from ..renderers.html import HTMLRenderer


def _error(text: str) -> Dict[str, Any]:
    return {"type": "block_error", "raw": text}


class Include(DirectivePlugin):
    def parse(
        self, block: "BlockParser", m: Match[str], state: "BlockState"
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        source = state.env.get("__file__")
        if not source:
            return _error("Missing source file")
        attrs = dict(self.parse_options(m))
        path = self.parse_title(m)
        source = os.path.realpath(source)
        folder = os.path.dirname(source)
        dest = os.path.realpath(os.path.join(folder, path))
        if os.path.isabs(path) or os.path.commonpath([folder, dest]) != folder:
            return _error("Could not include outside source dir: " + path)
        if dest == source:
            return _error("Could not include self: " + path)

        # The files being read, so that two cannot include each other for ever.
        stack = state.env.setdefault("__include_stack__", [])
        size = len(stack)
        if source not in stack:
            stack.append(source)
        try:
            if dest in stack:
                return _error("Could not include circular reference: " + path)
            if not os.path.isfile(dest):
                return _error("Could not find file: " + path)
            stack.append(dest)
            return self._read(block, state, dest, attrs)
        finally:
            del stack[size:]

    @staticmethod
    def _read(block: "BlockParser", state: "BlockState", dest: str, attrs: Dict[str, Any]) -> Any:
        with open(dest, "rb") as f:
            text = f.read().decode(attrs.get("encoding", "utf-8"))
        ext = os.path.splitext(dest)[1]
        if ext in (".html", ".xhtml", ".htm"):
            return {"type": "block_html", "raw": text}
        if ext not in (".md", ".markdown", ".mkd"):
            attrs["filepath"] = dest
            return {"type": "include", "raw": text, "attrs": attrs}
        child = state.child_state(text.replace("\r\n", "\n").replace("\r", "\n"))
        before = child.env.get("__file__")
        child.env["__file__"] = dest
        try:
            block.parse(child)
        finally:
            if before is None:
                child.env.pop("__file__", None)
            else:
                child.env["__file__"] = before
        return child.tokens

    def __call__(self, directive: BaseDirective, md: "Markdown") -> None:
        directive.register("include", self.parse)
        if md.renderer and md.renderer.NAME == "html":
            md.renderer.register("include", render_html_include)


def render_html_include(renderer: "HTMLRenderer", text: str, **attrs: Any) -> str:
    return '<pre class="directive-include">\n' + renderer.escape_raw(text) + "</pre>\n"
