"""The block parser. Its rules are listed here; the parsing is done by the library."""

import re
from typing import List, Match, Optional, Set, Tuple

from . import _native
from .core import DEFAULT_MAX_NESTED_LEVEL, BlockState, Parser
from .helpers import BLOCK_TAGS, HTML_TAGNAME, LINK_LABEL, PRE_TAGS
from .list_parser import LIST_PATTERN, parse_list

_ANY_BLOCK_TAG = "(" + "|".join(BLOCK_TAGS + PRE_TAGS) + ")"
_SPECIAL_HTML = r"<!--|<\?|<![A-Z]|<!\[CDATA\["


class BlockParser(Parser[BlockState]):
    state_cls = BlockState

    BLANK_LINE = re.compile(r"(^[ \t\v\f]*\n)+", re.M)
    RAW_HTML = r"^ {0,3}(</?" + HTML_TAGNAME + "|" + _SPECIAL_HTML + ")"
    BLOCK_HTML = r"^ {0,3}(?:(?:</?" + _ANY_BLOCK_TAG + r"(?:[ \t]+|\n|$))|" + _SPECIAL_HTML + ")"

    SPECIFICATION = {
        "blank_line": r"(^[ \t\v\f]*\n)+",
        "atx_heading": r"^ {0,3}(?P<atx_1>#{1,6})(?!#+)(?P<atx_2>[ \t]*|[ \t]+.*?)$",
        "setex_heading": r"^ {0,3}(?P<setext_1>=|-){1,}[ \t]*$",
        "fenced_code": r"^(?P<fenced_1> {0,3})(?P<fenced_2>`{3,}|~{3,})[ \t]*(?P<fenced_3>.*?)$",
        "indent_code": r"^(?: {4}| *\t)[^\n]+(?:\n+|$)((?:(?: {4}| *\t)[^\n]+(?:\n+|$))|\s)*",
        "thematic_break": r"^ {0,3}((?:-[ \t]*){3,}|(?:_[ \t]*){3,}|(?:\*[ \t]*){3,})$",
        "ref_link": r"^ {0,3}\[(?P<reflink_1>" + LINK_LABEL + r")\]:",
        "block_quote": r"^ {0,3}>(?P<quote_1>.*?)$",
        "list": LIST_PATTERN,
        "block_html": BLOCK_HTML,
        "raw_html": RAW_HTML,
    }

    DEFAULT_RULES = (
        "fenced_code",
        "indent_code",
        "atx_heading",
        "setex_heading",
        "thematic_break",
        "block_quote",
        "list",
        "ref_link",
        "raw_html",
        "blank_line",
    )

    def __init__(
        self,
        block_quote_rules: Optional[List[str]] = None,
        list_rules: Optional[List[str]] = None,
        max_nested_level: int = DEFAULT_MAX_NESTED_LEVEL,
    ):
        super().__init__()
        if max_nested_level < 1:
            raise ValueError("max_nested_level must be positive")
        self.block_quote_rules = list(self.DEFAULT_RULES) if block_quote_rules is None else block_quote_rules
        self.list_rules = list(self.DEFAULT_RULES) if list_rules is None else list_rules
        self.max_nested_level = max_nested_level
        self._methods = {name: getattr(self, "parse_" + name) for name in self.SPECIFICATION}

    def _run(self, name: str, m: Match[str], state: BlockState) -> Optional[int]:
        """Runs one of the library's rules on a match."""
        return _native.parse_block(self, state, rule=(name, m))

    def parse_blank_line(self, m: Match[str], state: BlockState) -> int:
        """Blank lines; at the start of a source they are counted."""
        return self._run("blank_line", m, state)

    def parse_thematic_break(self, m: Match[str], state: BlockState) -> int:
        """A line of ``***``, ``---`` or ``___``."""
        return self._run("thematic_break", m, state)

    def parse_indent_code(self, m: Match[str], state: BlockState) -> int:
        """Code indented by four columns, unless it continues a paragraph."""
        return self._run("indent_code", m, state)

    def parse_fenced_code(self, m: Match[str], state: BlockState) -> Optional[int]:
        """Code between fences of three or more backticks or tildes."""
        return self._run("fenced_code", m, state)

    def parse_atx_heading(self, m: Match[str], state: BlockState) -> int:
        """A heading that starts with one to six ``#``."""
        return self._run("atx_heading", m, state)

    def parse_setex_heading(self, m: Match[str], state: BlockState) -> Optional[int]:
        """The line under a paragraph that makes it a heading."""
        return self._run("setex_heading", m, state)

    def parse_ref_link(self, m: Match[str], state: BlockState) -> Optional[int]:
        """``[label]: url "title"``, kept in ``state.env["ref_links"]``."""
        return self._run("ref_link", m, state)

    def extract_block_quote(self, m: Match[str], state: BlockState) -> Tuple[str, Optional[int], Set[int]]:
        """The text of a quote without its markers, the end of what broke it off, and its lazy lines."""
        return _native.parse_block(self, state, rule=("quote", m))

    def parse_block_quote(self, m: Match[str], state: BlockState) -> int:
        """Lines that start with ``>``."""
        if type(self).extract_block_quote is BlockParser.extract_block_quote:
            return self._run("block_quote", m, state)
        text, end, lazy = self.extract_block_quote(m, state)
        child = state.child_state(text, lazy_line_starts=lazy)
        rules = self.block_quote_rules
        if state.depth() + 1 >= self.max_nested_level:
            rules = [r for r in rules if r != "block_quote" and r != "list"]
        self.parse(child, rules)
        (state.prepend_token if end else state.append_token)({"type": "block_quote", "children": child.tokens})
        return end or state.cursor

    def parse_list(self, m: Match[str], state: BlockState) -> int:
        """An ordered or unordered list."""
        return parse_list(self, m, state)

    def parse_block_html(self, m: Match[str], state: BlockState) -> Optional[int]:
        """HTML that can interrupt a paragraph."""
        return self.parse_raw_html(m, state)

    def parse_raw_html(self, m: Match[str], state: BlockState) -> Optional[int]:
        """Any of CommonMark's seven kinds of HTML blocks."""
        return self._run("raw_html", m, state)

    def parse(self, state: BlockState, rules: Optional[List[str]] = None) -> None:
        """Parses a state from its cursor on, with the given rules or the parser's own."""
        _native.parse_block(self, state, rules)


for _i, _name in enumerate(
    "blank_line thematic_break indent_code fenced_code atx_heading setex_heading ref_link block_quote list "
    "block_html raw_html".split(),
    1,
):
    _native.stock(
        _native.BLOCK_RULES, _i, _name, BlockParser.SPECIFICATION[_name], getattr(BlockParser, "parse_" + _name)
    )
_native.EXTRACT.append(BlockParser.extract_block_quote)
