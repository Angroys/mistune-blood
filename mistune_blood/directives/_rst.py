"""Directives as in reStructuredText."""

import re
from typing import TYPE_CHECKING, Match, Optional

from ._base import BaseDirective, DirectiveParser

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BlockState
    from ..markdown import Markdown

__all__ = ["RSTDirective"]

_directive = re.compile(
    r"\.\.( +)(?P<type>[a-zA-Z0-9_-]+)\:\: *(?P<title>[^\n]*)(?:\n|$)"
    r"(?P<options>(?:  \1 {0,3}\:[a-zA-Z0-9_-]+\: *[^\n]*\n+)*)"
    r"\n*(?P<text>(?:  \1 {0,3}[^\n]*\n+)*)"
)


class RSTParser(DirectiveParser):
    name = "rst_directive"

    @staticmethod
    def parse_type(m: Match[str]) -> str:
        return m.group("type")

    @staticmethod
    def parse_title(m: Match[str]) -> str:
        return m.group("title")

    @staticmethod
    def parse_content(m: Match[str]) -> str:
        indent = 2 + len(m.group(1))
        return "\n".join([line[indent:] for line in m.group("text").splitlines()]) + "\n"


class RSTDirective(BaseDirective):
    """Directives by indentation::

        .. note:: Title
           :class: wide

           Content

    :param plugins: the types of directives
    """

    parser = RSTParser
    directive_pattern = r"^\.\. +[a-zA-Z0-9_-]+\:\:"

    def parse_directive(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Optional[int]:
        whole = _directive.match(state.src, state.cursor)
        if not whole:
            return None
        self.parse_method(block, whole, state)
        return whole.end()

    def __call__(self, markdown: "Markdown") -> None:
        super().__call__(markdown)
        self.register_block_parser(markdown)
