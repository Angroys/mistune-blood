"""Terms followed by lines that start with a colon."""

import re

from . import _register

__all__ = ["def_list"]

DEF_PATTERN = r"^ {0,3}:[ \t]+.*(?:\n|$)"
DD_START_RE = re.compile(r"^ {0,3}:[ \t]+", re.M)
DD_MARKER_RE = re.compile(r"^ {0,3}:[ \t]")
TRIM_RE = re.compile(r"^ {0,4}", re.M)
HAS_BLANK_LINE_RE = re.compile(r"\n[ \t]*\n$")


def parse_def_list(block, m, state):
    end = block._run("def_list", m, state)
    toks = state.tokens
    if end and len(toks) > 1 and toks[-2]["type"] == toks[-1]["type"] == "def_list":
        # The list before was Python's, so the library could not add to it.
        toks[-2]["children"].extend(toks.pop()["children"])
    return end


_register.block(14, "def_list", DEF_PATTERN, parse_def_list)


def render_def_list(renderer, text: str) -> str:
    return "<dl>\n" + text + "</dl>\n"


def render_def_list_head(renderer, text: str) -> str:
    return "<dt>" + text + "</dt>\n"


def render_def_list_item(renderer, text: str) -> str:
    return "<dd>" + text + "</dd>\n"


_install = _register.renders(
    def_list=render_def_list, def_list_head=render_def_list_head, def_list_item=render_def_list_item
)


def def_list(md) -> None:
    """Definition lists as in PHP Markdown Extra."""
    md.block.register("def_list", DEF_PATTERN, parse_def_list, before="paragraph")
    _install(md)
