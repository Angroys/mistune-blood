"""``[^1]`` and ``[^1]: note``."""

from typing import Any, Dict

from .. import _native
from ..core import BlockState
from ..util import unikey
from . import _register

__all__ = ["footnotes"]

_FOOTNOTE_LABEL = r"(?:[^\\\[\]\s]|\\.){1,500}"
REF_FOOTNOTE = (
    r"^(?P<footnote_lead> {0,4})"
    r"\[\^(?P<footnote_key>" + _FOOTNOTE_LABEL + r")]:[ \t\n]"
    r"(?P<footnote_text>[^\n]*(?:\n+|$)"
    r"(?:(?P=footnote_lead) {1,4}(?! )[^\n]*\n+)*"
    r")"
)
INLINE_FOOTNOTE = r"\[\^(?P<footnote_key>" + _FOOTNOTE_LABEL + r")\]"


def parse_inline_footnote(inline, m, state) -> int:
    key = unikey(m.group("footnote_key"))
    n = _native.footnote_number(state.env, key)
    if n:
        state.append_token({"type": "footnote_ref", "raw": key, "attrs": {"index": n}})
    else:
        state.append_token({"type": "text", "raw": m.group(0)})
    return m.end()


parse_ref_footnote = _register.runs("ref_footnote", inline=False)
_register.inline(17, "footnote", INLINE_FOOTNOTE, parse_inline_footnote)
_register.block(15, "ref_footnote", REF_FOOTNOTE, parse_ref_footnote)


def parse_footnote_item(block, key: str, index: int, state: BlockState) -> Dict[str, Any]:
    """The token of one footnote, whose text is parsed only now."""
    ref = state.env.get("ref_footnotes")
    if not ref:
        raise ValueError("Missing 'ref_footnotes'.")
    text = _native.text(11, ref[key])
    if text[0] == "b":
        child = state.child_state(text[1:])
        block.parse(child)
        children = child.tokens
    else:
        children = [{"type": "paragraph", "text": text[1:]}]
    return {"type": "footnote_item", "children": children, "attrs": {"key": key, "index": index}}


def md_footnotes_hook(md, result, state: BlockState):
    """Adds the section of footnotes to the result."""
    notes = state.env.get("footnotes")
    if not notes:
        return result
    items = [parse_footnote_item(md.block, key, i, state) for i, key in enumerate(notes, 1)]
    section = BlockState(parent=state)
    section.tokens = [{"type": "footnotes", "children": items}]
    return result + md.render_state(section)


_native.HOOKS[md_footnotes_hook] = _native.FOOTNOTES


def render_footnote_ref(renderer, key: str, index: int) -> str:
    return '<sup class="footnote-ref" id="fnref-{0}"><a href="#fn-{0}">{0}</a></sup>'.format(index)


def render_footnotes(renderer, text: str) -> str:
    return '<section class="footnotes">\n<ol>\n' + text + "</ol>\n</section>\n"


def render_footnote_item(renderer, text: str, key: str, index: int) -> str:
    back = '<a href="#fnref-%s" class="footnote">&#8617;</a>' % index
    text = text.rstrip()
    text = text[:-4] + back + "</p>" if text.endswith("</p>") else text + "\n" + back
    return '<li id="fn-%s">' % index + text + "</li>\n"


_install = _register.renders(
    footnote_ref=render_footnote_ref, footnote_item=render_footnote_item, footnotes=render_footnotes
)


def footnotes(md) -> None:
    """Footnotes as in PHP Markdown Extra."""
    md.inline.register("footnote", INLINE_FOOTNOTE, parse_inline_footnote, before="link")
    md.block.register("ref_footnote", REF_FOOTNOTE, parse_ref_footnote, before="ref_link")
    md.after_render_hooks.append(md_footnotes_hook)
    _install(md)
