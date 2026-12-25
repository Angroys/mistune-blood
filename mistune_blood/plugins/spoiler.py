"""``>! hidden`` lines and ``>! hidden !<`` in text."""

from .. import _native
from . import _register

__all__ = ["spoiler"]

INLINE_SPOILER_PATTERN = r">!"


def parse_block_spoiler(block, m, state) -> int:
    """A block quote, or a spoiler when every line starts with ``!``."""
    return _native.parse_block(block, state, rule=("block_quote", m), extra=_native.SPOILER)


parse_inline_spoiler = _register.runs("inline_spoiler")
_native.stock(_native.BLOCK_RULES, 8, "block_quote", None, parse_block_spoiler, bits=_native.SPOILER)
_register.inline(20, "inline_spoiler", INLINE_SPOILER_PATTERN, parse_inline_spoiler)


def render_block_spoiler(renderer, text: str) -> str:
    return '<div class="spoiler">\n' + text + "</div>\n"


def render_inline_spoiler(renderer, text: str) -> str:
    return '<span class="spoiler">' + text + "</span>"


_install = _register.renders(block_spoiler=render_block_spoiler, inline_spoiler=render_inline_spoiler)


def spoiler(md) -> None:
    """Spoilers as on Stack Exchange."""
    md.block.register("block_quote", None, parse_block_spoiler)
    md.inline.register("inline_spoiler", INLINE_SPOILER_PATTERN, parse_inline_spoiler)
    _install(md)
