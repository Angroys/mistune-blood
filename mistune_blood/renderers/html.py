"""HTML."""

import re
from typing import Any, ClassVar, Dict, Iterable, Literal, Mapping, Optional, Tuple, Union

from .. import _native
from ..core import BaseRenderer, BlockState
from ..util import escape as escape_text
from ..util import safe_entity, striptags


class HTMLRenderer(BaseRenderer):
    """Renders tokens as HTML. A method gets the text of a token and its attributes."""

    _escape: bool
    _allow_harmful_protocols: Optional[Union[bool, Iterable[str]]]
    NAME: ClassVar[Literal["html"]] = "html"
    SAFE_PROTOCOLS: ClassVar[Tuple[str, ...]] = (
        "http:", "https:", "mailto:", "tel:", "ftp:", "ftps:", "irc:", "ircs:",
    )  # fmt: skip
    GOOD_DATA_PROTOCOLS: ClassVar[Tuple[str, ...]] = (
        "data:image/gif;", "data:image/png;", "data:image/jpeg;", "data:image/webp;",
    )  # fmt: skip
    _attribute_name_re = re.compile(r"^[A-Za-z_:][A-Za-z0-9_.:-]*$")

    def __init__(
        self, escape: bool = True, allow_harmful_protocols: Optional[Union[bool, Iterable[str]]] = None
    ) -> None:
        super().__init__()
        self._allow_harmful_protocols = allow_harmful_protocols
        self._escape = escape

    @property
    def escape_enabled(self) -> bool:
        """Whether HTML in the text is escaped."""
        return self._escape

    @escape_enabled.setter
    def escape_enabled(self, enabled: bool) -> None:
        self._escape = enabled

    def escape_raw(self, value: str) -> str:
        """Escapes HTML if that is wanted."""
        return escape_text(value) if self.escape_enabled else value

    def escape_attribute(self, value: object) -> str:
        """Escapes the value of an attribute."""
        return safe_entity(str(value))

    def render_attrs(self, attrs: Mapping[str, object]) -> str:
        """Attributes as they go into a tag; None and False leave one out."""
        out = ""
        for name, value in attrs.items():
            if not self._attribute_name_re.fullmatch(name):
                raise ValueError("invalid HTML attribute name: " + name)
            if value is True:
                out += " " + name
            elif value is not None and value is not False:
                out += " " + name + '="' + self.escape_attribute(value) + '"'
        return out

    def sanitize_url(self, url: str) -> str:
        """The URL, or ``#harmful-link`` if its protocol is not allowed."""
        allowed = self._allow_harmful_protocols
        if allowed is True:
            return url
        if self.SAFE_PROTOCOLS is not _SAFE or self.GOOD_DATA_PROTOCOLS is not _DATA:
            ok = _native.safe_url(url, (*(allowed or ()), *self.SAFE_PROTOCOLS, *self.GOOD_DATA_PROTOCOLS), True)
        else:
            ok = _native.safe_url(url, tuple(allowed) if allowed else ())
        return url if ok else "#harmful-link"

    def render_token(self, token: Dict[str, Any], state: BlockState) -> str:
        func = self._get_method(token["type"])
        attrs = token.get("attrs") or {}
        if "raw" in token:
            return func(token["raw"], **attrs)
        if "children" in token:
            return func(self.render_tokens(token["children"], state), **attrs)
        return func(**attrs)

    def safe_url(self, url: str) -> str:
        """A URL ready to be put in an attribute."""
        return self.escape_attribute(self.sanitize_url(url))

    def text(self, text: str) -> str:
        return escape_text(text) if self.escape_enabled else safe_entity(text)

    def emphasis(self, text: str) -> str:
        return "<em>" + text + "</em>"

    def strong(self, text: str) -> str:
        return "<strong>" + text + "</strong>"

    def link(self, text: str, url: str, title: Optional[str] = None) -> str:
        return "<a" + self.render_attrs({"href": self.sanitize_url(url), "title": title or None}) + ">" + text + "</a>"

    def image(self, text: str, url: str, title: Optional[str] = None) -> str:
        attrs = {"src": self.sanitize_url(url), "alt": striptags(text), "title": title or None}
        return "<img" + self.render_attrs(attrs) + " />"

    def codespan(self, text: str) -> str:
        return "<code>" + escape_text(text) + "</code>"

    def linebreak(self) -> str:
        return "<br />\n"

    def softbreak(self) -> str:
        return "\n"

    def inline_html(self, html: str) -> str:
        return self.escape_raw(html)

    def paragraph(self, text: str) -> str:
        return "<p>" + text + "</p>\n"

    def heading(self, text: str, level: int, **attrs: Any) -> str:
        ident = self.render_attrs({"id": attrs.get("id") or None})
        return "<h%s%s>%s</h%s>\n" % (level, ident, text, level)

    def blank_line(self) -> str:
        return ""

    def thematic_break(self) -> str:
        return "<hr />\n"

    def block_text(self, text: str) -> str:
        return text

    def block_code(self, code: str, info: Optional[str] = None) -> str:
        info = safe_entity(info.strip()) if info is not None else None
        attrs = {"class": "language-" + info.split(None, 1)[0]} if info else {}
        return "<pre><code" + self.render_attrs(attrs) + ">" + escape_text(code) + "</code></pre>\n"

    def block_quote(self, text: str) -> str:
        return "<blockquote>\n" + text + "</blockquote>\n"

    def block_html(self, html: str) -> str:
        return "<p>" + self.escape_raw(html.strip()) + "</p>\n" if self.escape_enabled else html + "\n"

    def block_error(self, text: str) -> str:
        return '<div class="error"><pre>' + escape_text(text) + "</pre></div>\n"

    def list(self, text: str, ordered: bool, **attrs: Any) -> str:
        if ordered:
            return "<ol" + self.render_attrs({"start": attrs.get("start")}) + ">\n" + text + "</ol>\n"
        return "<ul>\n" + text + "</ul>\n"

    def list_item(self, text: str) -> str:
        return "<li>" + text + "</li>\n"


_SAFE, _DATA = HTMLRenderer.SAFE_PROTOCOLS, HTMLRenderer.GOOD_DATA_PROTOCOLS
