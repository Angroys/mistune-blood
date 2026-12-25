"""The pieces of patterns and the link functions that plugins build on."""

import re
import string
from typing import Any, Dict, Optional, Tuple

from . import _native
from .core import DEFAULT_MAX_NESTED_LEVEL
from .util import escape_url

PREVENT_BACKSLASH = r"(?<!\\)(?:\\\\)*"
PUNCTUATION = "[" + re.escape(string.punctuation) + "]"
MAX_LINK_LABEL_LENGTH = 999
LINK_LABEL = r"(?=[\s\S]{0,999}\])(?:[^\\\[\]]|\\.){0,999}"
ASCII_WHITESPACE = " \t\n\r\f"
HTML_TAGNAME = r"[A-Za-z][A-Za-z0-9-]*"
HTML_ATTRIBUTES = (
    r"(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*"
    r'(?:\s*=\s*(?:[^ !"\'=<>`]+|\'[^\']*?\'|"[^\"]*?"))?)*'
)
BLOCK_TAGS = tuple(
    "address article aside base basefont blockquote body caption center col colgroup dd details dialog dir div dl dt "
    "fieldset figcaption figure footer form frame frameset h1 h2 h3 h4 h5 h6 head header hr html iframe legend li "
    "link main menu menuitem meta nav noframes ol optgroup option p param section source summary table tbody td "
    "tfoot th thead title tr track ul".split()
)
PRE_TAGS = ("pre", "script", "style", "textarea")


def unescape_char(text: str) -> str:
    """Removes the backslash before ASCII punctuation."""
    return _native.text(5, text)


def parse_link_text(src: str, pos: int) -> Tuple[Optional[str], int]:
    ok, a, b, end, _, _ = _native.link(0, src, pos)
    return (src[a:b] if ok else None), end


def parse_link_label(src: str, start_pos: int) -> Tuple[Optional[str], Optional[int]]:
    ok, a, b, end, _, _ = _native.link(1, src, start_pos)
    return (src[a:b], end) if ok else (None, None)


def parse_link_href(
    src: str, start_pos: int, block: bool = False, *, max_nested_level: int = DEFAULT_MAX_NESTED_LEVEL
) -> Tuple[Optional[str], Optional[int]]:
    ok, a, b, end, _, _ = _native.link(2, src, start_pos, max_nested_level, block)
    return (src[a:b], end) if ok else (None, None)


def parse_link_title(src: str, start_pos: int, max_pos: int) -> Tuple[Optional[str], Optional[int]]:
    if len(src) <= start_pos < max_pos:
        raise IndexError("string index out of range")
    ok, a, b, end, _, _ = _native.link(3, src, start_pos, max_pos)
    return (unescape_char(src[a:b]), end) if ok else (None, None)


def parse_link(
    src: str, pos: int, *, max_nested_level: int = DEFAULT_MAX_NESTED_LEVEL
) -> Tuple[Optional[Dict[str, Any]], Optional[int]]:
    return parse_link_with_end(src, pos, max_nested_level=max_nested_level)[:2]


def parse_link_with_end(
    src: str, pos: int, *, max_nested_level: int = DEFAULT_MAX_NESTED_LEVEL
) -> Tuple[Optional[Dict[str, Any]], Optional[int], int]:
    ok, a, b, end, ta, tb = _native.link(4, src, pos, max_nested_level)
    if not ok:
        return None, None, end
    attrs = {"url": escape_url(unescape_char(src[a:b]))}
    if ta is not None:
        attrs["title"] = unescape_char(src[ta:tb])
    return attrs, end, end
