"""``[word(reading)]``"""

from . import _register

__all__ = ["ruby"]

RUBY_PATTERN = r"\[(?:\w+\([\w ]+\))+\]"
parse_ruby = _register.runs("ruby")
_register.inline(19, "ruby", RUBY_PATTERN, parse_ruby)


def render_ruby(renderer, text: str, rt: str) -> str:
    return "<ruby>" + text + "<rt>" + rt + "</rt></ruby>"


_install = _register.renders(ruby=render_ruby)


def ruby(md) -> None:
    """Readings over words, which may also be links."""
    md.inline.register("ruby", RUBY_PATTERN, parse_ruby, before="link")
    _install(md)
