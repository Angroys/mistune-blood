"""String helpers, all done by the library."""

from . import _native


def expand_leading_tab(text: str, width: int = 4) -> str:
    """Expands a tab after up to three spaces at the start of each line to `width` columns."""
    return _native.text(8, text, max(int(width), 0))


def expand_tab(text: str, space: str = "    ") -> str:
    """Puts `space` for a tab after up to three spaces at the start of each line."""
    return _native.text(9, text, 0, _native.utf8(space))


def escape(s: str, quote: bool = True) -> str:
    """Escapes ``&``, ``<``, ``>`` and, with `quote`, ``"``."""
    return _native.text(6 if quote else 7, s)


def escape_url(link: str) -> str:
    """Percent-encodes what a URL cannot hold."""
    return _native.text(1, link)


def safe_entity(s: str) -> str:
    """Escapes text, leaving one level of character references as it was."""
    return _native.text(0, s)


def unikey(s: str) -> str:
    """The key under which a link or footnote label is kept."""
    return _native.text(2, s)


def unescape(s: str) -> str:
    """Resolves character references, which must end in a semicolon."""
    return _native.text(3, s) if "&" in s else s


def striptags(s: str) -> str:
    """Removes tags, leaving the alternative text of images."""
    return _native.text(4, s)


def strip_end(src: str) -> str:
    """Strips white space after the last line break."""
    return _native.text(10, src)
