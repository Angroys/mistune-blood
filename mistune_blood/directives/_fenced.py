"""Directives that look like fenced code."""

import re
from typing import TYPE_CHECKING, List, Match, Optional

from ._base import BaseDirective, DirectiveParser, DirectivePlugin

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BlockState
    from ..markdown import Markdown

__all__ = ["FencedDirective"]

_NAME = r"\{[a-zA-Z0-9_-]+\}"
_starts = re.compile("^ *" + _NAME)
_directive = re.compile(
    r"\{(?P<type>[a-zA-Z0-9_-]+)\} *(?P<title>[^\n]*)(?:\n|$)"
    r"(?P<options>(?:\:[a-zA-Z0-9_-]+\: *[^\n]*\n+)*)"
    r"\n*(?P<text>(?:[^\n]*\n+)*)"
)


class FencedParser(DirectiveParser):
    name = "fenced_directive"

    @staticmethod
    def parse_type(m: Match[str]) -> str:
        return m.group("type")

    @staticmethod
    def parse_title(m: Match[str]) -> str:
        return m.group("title")

    @staticmethod
    def parse_content(m: Match[str]) -> str:
        return m.group("text")


class FencedDirective(BaseDirective):
    """Directives between fences::

        ```{note} Title
        :class: wide

        Content, which may hold directives with shorter fences.
        ```

    :param plugins: the types of directives
    :param markers: the characters a fence can be made of, for example ":"
    """

    parser = FencedParser

    def __init__(self, plugins: List[DirectivePlugin], markers: str = "`~") -> None:
        super().__init__(plugins)
        self.markers = markers
        marks = "|".join(map(re.escape, markers))
        self.directive_pattern = r"^(?P<fenced_directive_mark>(?:" + marks + r"){3,})" + _NAME

    def _process_directive(self, block: "BlockParser", marker: str, start: int, state: "BlockState") -> Optional[int]:
        begin = start + len(marker)
        fence = r"^ {0,3}" + marker[0] + "{" + str(len(marker)) + r",}[ \t]*(?:\n|$)"
        close = re.compile(fence, re.M).search(state.src, begin)
        # Without a closing fence the directive goes on to the end.
        stop, end = close.span() if close else (len(state.src), state.cursor_max)
        m = _directive.match(state.src[begin:stop])
        if not m:
            return None
        self.parse_method(block, m, state)
        return end

    def parse_directive(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Optional[int]:
        return self._process_directive(block, m.group("fenced_directive_mark"), m.start(), state)

    def parse_fenced_code(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Optional[int]:
        info = m.group("fenced_3")
        if info and _starts.match(info) and state.depth() < block.max_nested_level:
            return self._process_directive(block, m.group("fenced_2"), m.start(), state)
        return block.parse_fenced_code(m, state)

    def __call__(self, md: "Markdown") -> None:
        super().__call__(md)
        if self.markers == "`~":
            md.block.register("fenced_code", None, self.parse_fenced_code)
        else:
            self.register_block_parser(md, "fenced_code")
