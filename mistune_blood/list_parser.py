"""The list rule under its own name."""

from typing import TYPE_CHECKING, Match

if TYPE_CHECKING:
    from .block_parser import BlockParser
    from .core import BlockState

LIST_PATTERN = (
    r"^(?P<list_1> {0,3})"
    r"(?P<list_2>[\*\+-]|\d{1,9}[.)])"
    r"(?P<list_3>[ \t]*|[ \t].+)$"
)


def parse_list(block: "BlockParser", m: Match[str], state: "BlockState") -> int:
    """Parses an ordered or unordered list."""
    return block._run("list", m, state)
