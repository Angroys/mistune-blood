"""``*[HTML]: Hyper Text Markup Language``"""

import types

from .. import _native
from ..helpers import PREVENT_BACKSLASH
from ..util import escape
from . import _register

__all__ = ["abbr"]

REF_ABBR = (
    r"^ {0,3}\*\[(?P<abbr_key>[^\]]+)" + PREVENT_BACKSLASH + r"\]:"
    r"(?P<abbr_text>(?:[ \t]*\n(?: {3,}|\t)[^\n]+)|(?:[^\n]*))$"
)
parse_ref_abbr = _register.runs("ref_abbr", inline=False)
_register.block(16, "ref_abbr", REF_ABBR, parse_ref_abbr)


def process_text(inline, text: str, state, parse_emphasis: bool = True) -> None:
    """Adds text, making tokens of the abbreviations in it."""
    plain = type(inline).process_text
    if not state.env.get("ref_abbrs") or state.depth >= inline.max_nested_level:
        return plain(inline, text, state, parse_emphasis=parse_emphasis)
    parts = [(text, parse_emphasis)]
    if state.tokens and state.tokens[-1]["type"] == "text":
        last = state.tokens.pop()
        parts.insert(0, (last["raw"], last.get("_emphasis", True)))
    whole = "".join(p[0] for p in parts)
    _native._abbreviations(state.env)

    def add(a, b):
        at = 0
        for value, emphasis in parts:
            if a < at + len(value) and b > at:
                plain(inline, value[max(a - at, 0) : b - at], state, parse_emphasis=emphasis)
            at += len(value)

    pos = 0
    for m in state.env["abbrs_re"].finditer(whole):
        if m.start() > pos:
            add(pos, m.start())
        kids = [{"type": "text", "raw": m.group()}]
        title = state.env["ref_abbrs"][m.group()]
        state.append_token({"type": "abbr", "children": kids, "attrs": {"title": title}})
        pos = m.end()
    if pos < len(whole):
        add(pos, len(whole))


_native.PROCESS_TEXT[process_text] = _native.ABBR


def render_abbr(renderer, text: str, title: str) -> str:
    return "<abbr" + (' title="' + escape(title) + '"' if title else "") + ">" + text + "</abbr>"


_install = _register.renders(abbr=render_abbr)


def abbr(md) -> None:
    """Abbreviations as in PHP Markdown Extra."""
    md.block.register("ref_abbr", REF_ABBR, parse_ref_abbr, before="paragraph")
    md.inline.process_text = types.MethodType(process_text, md.inline)
    _install(md)
