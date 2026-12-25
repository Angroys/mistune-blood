"""Bare links."""

from . import _register

__all__ = ["url"]

URL_LINK_PATTERN = r"""https?:\/\/[^\s<]+[^<.,:;"')\]\s]"""
parse_url_link = _register.runs("url_link")
_register.inline(11, "url_link", URL_LINK_PATTERN, parse_url_link)


def url(md) -> None:
    """Makes links of URLs that start with http:// or https://."""
    md.inline.register("url_link", URL_LINK_PATTERN, parse_url_link)
