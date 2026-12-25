"""Tables, with or without pipes at the edges."""

import re
from typing import Optional

from . import _register

__all__ = ["table", "table_in_quote", "table_in_list"]

TABLE_PATTERN = r"^ {0,3}\|[^\n]*\|[ \t]*(?:\n|$)"
NP_TABLE_PATTERN = r"^ {0,3}\S[^\n]*\|[^\n]*(?:\n|$)"

ALIGN_CENTER = re.compile(r"^ *:-+: *$")
ALIGN_LEFT = re.compile(r"^ *:-+ *$")
ALIGN_RIGHT = re.compile(r"^ *-+: *$")
ALIGN_NONE = re.compile(r"^ *-+ *$")

parse_table = _register.runs("table", inline=False)
parse_nptable = _register.runs("nptable", inline=False)
_register.block(12, "table", TABLE_PATTERN, parse_table)
_register.block(13, "nptable", NP_TABLE_PATTERN, parse_nptable)


def render_table(renderer, text: str) -> str:
    return "<table>\n" + text + "</table>\n"


def render_table_head(renderer, text: str) -> str:
    return "<thead>\n<tr>\n" + text + "</tr>\n</thead>\n"


def render_table_body(renderer, text: str) -> str:
    return "<tbody>\n" + text + "</tbody>\n"


def render_table_row(renderer, text: str) -> str:
    return "<tr>\n" + text + "</tr>\n"


def render_table_cell(renderer, text: str, align: Optional[str] = None, head: bool = False) -> str:
    tag = "th" if head else "td"
    style = ' style="text-align:' + align + '"' if align else ""
    return "  <" + tag + style + ">" + text + "</" + tag + ">\n"


_install = _register.renders(
    table=render_table,
    table_head=render_table_head,
    table_body=render_table_body,
    table_row=render_table_row,
    table_cell=render_table_cell,
)


def table(md) -> None:
    """Tables as in PHP Markdown Extra."""
    md.block.register("table", TABLE_PATTERN, parse_table, before="paragraph")
    md.block.register("nptable", NP_TABLE_PATTERN, parse_nptable, before="paragraph")
    _install(md)


def table_in_quote(md) -> None:
    """Allows tables in block quotes."""
    for name in ("table", "nptable"):
        md.block.insert_rule(md.block.block_quote_rules, name, before="paragraph")


def table_in_list(md) -> None:
    """Allows tables in lists."""
    for name in ("table", "nptable"):
        md.block.insert_rule(md.block.list_rules, name, before="paragraph")
