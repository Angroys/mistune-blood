"""``$$`` blocks and ``$inline$`` math."""

from . import _register

__all__ = ["math", "math_in_quote", "math_in_list"]

BLOCK_MATH_PATTERN = (
    r"^ {0,3}\$\$(?P<math_text_single>[^\n]*?)\$\$[ \t]*(?:\n|$)|"
    r"^ {0,3}\$\$[ \t]*\n(?P<math_text_multi>[\s\S]*?)\n\$\$[ \t]*(?:\n|$)"
)
INLINE_MATH_PATTERN = (
    r"\$\$(?P<display_math_text>(?:[^$\\]|\\.)*?)\$\$|"
    r"\$(?P<backtick_math_marker>`+)(?P<backtick_math_text>[\s\S]*?)(?P=backtick_math_marker)\$|"
    r"\$(?!\$)(?!\s)(?P<math_text>(?:[^$\\\n]|\\.)+?)\$(?!\d)"
)


def _add(kind, m, state, *groups):
    text = next(t for t in map(m.group, groups) if t is not None)
    state.append_token({"type": kind, "raw": text})
    return m.end()


def parse_block_math(block, m, state) -> int:
    return _add("block_math", m, state, "math_text_single", "math_text_multi")


def parse_inline_math(inline, m, state) -> int:
    if m.group("display_math_text") is not None:
        return _add("block_math", m, state, "display_math_text")
    return _add("inline_math", m, state, "backtick_math_text", "math_text")


_register.block(17, "block_math", BLOCK_MATH_PATTERN, parse_block_math)
_register.inline(18, "inline_math", INLINE_MATH_PATTERN, parse_inline_math)


def render_block_math(renderer, text: str) -> str:
    return '<div class="math">$$\n' + renderer.escape_attribute(text) + "\n$$</div>\n"


def render_inline_math(renderer, text: str) -> str:
    return r'<span class="math">\(' + renderer.escape_attribute(text) + r"\)</span>"


_install = _register.renders(block_math=render_block_math, inline_math=render_inline_math)


def math(md) -> None:
    """Math left for a script such as MathJax to set."""
    md.block.register("block_math", BLOCK_MATH_PATTERN, parse_block_math, before="list")
    md.inline.register("inline_math", INLINE_MATH_PATTERN, parse_inline_math, before="codespan")
    _install(md)


def math_in_quote(md) -> None:
    """Allows math blocks in block quotes."""
    md.block.insert_rule(md.block.block_quote_rules, "block_math", before="list")


def math_in_list(md) -> None:
    """Allows math blocks in lists."""
    md.block.insert_rule(md.block.list_rules, "block_math", before="list")
