"""
mistune_blood
~~~~~~~~~~~~~

The Markdown parser mistune, rewritten in Blood: the same names, arguments and results, with
renderers and plugins, compatible with CommonMark 0.31.2.
"""

from functools import lru_cache
from typing import Any, Dict, Iterable, List, Literal, Optional, Tuple, Union

from .block_parser import BlockParser
from .core import BaseRenderer, BlockState, InlineState
from .inline_parser import InlineParser
from .markdown import Markdown
from .plugins import Plugin, PluginRef, import_plugin
from .renderers.html import HTMLRenderer
from .util import escape, escape_url, safe_entity, unikey

RendererRef = Union[Literal["html", "ast"], BaseRenderer]


def create_markdown(
    escape: Optional[bool] = None,
    hard_wrap: bool = False,
    renderer: Optional[RendererRef] = "html",
    plugins: Optional[Iterable[PluginRef]] = None,
) -> Markdown:
    """Makes a Markdown instance, which can be used again and again.

    :param escape: whether to escape HTML in the text; None leaves a renderer you pass as it is
    :param hard_wrap: whether every line break becomes ``<br />``
    :param renderer: "html", "ast" (or None) for tokens, or a renderer
    :param plugins: names of plugins, or plugins
    """
    if renderer == "ast":
        renderer = None
    elif renderer == "html":
        renderer = HTMLRenderer(escape=True if escape is None else escape)
    elif escape is not None and isinstance(renderer, HTMLRenderer):
        renderer.escape_enabled = escape
    found = None if plugins is None else [import_plugin(p) for p in plugins if p != "speedup"]
    return Markdown(renderer=renderer, inline=InlineParser(hard_wrap=hard_wrap), plugins=found)


#: converts to HTML without escaping what is HTML already
html: Markdown = create_markdown(escape=False, plugins=["strikethrough", "footnotes", "table"])


@lru_cache(maxsize=128)
def _cached_markdown(escape: bool, renderer: Optional[str], plugins: Tuple[str, ...]) -> Markdown:
    return create_markdown(escape=escape, renderer=renderer, plugins=plugins)  # type: ignore[arg-type]


def markdown(
    text: str,
    escape: bool = True,
    renderer: Optional[RendererRef] = "html",
    plugins: Optional[Iterable[Any]] = None,
) -> Union[str, List[Dict[str, Any]]]:
    """Converts a text in one call."""
    refs = () if plugins is None else tuple(plugins)
    simple = renderer is None or (isinstance(renderer, str) and renderer in ("html", "ast"))
    if simple and all(isinstance(p, str) for p in refs):
        return _cached_markdown(escape, renderer, refs)(text)  # type: ignore[arg-type]
    return create_markdown(escape=escape, renderer=renderer, plugins=refs)(text)


__all__ = [
    "Markdown",
    "HTMLRenderer",
    "BlockParser",
    "BlockState",
    "BaseRenderer",
    "InlineParser",
    "InlineState",
    "escape",
    "escape_url",
    "safe_entity",
    "unikey",
    "html",
    "create_markdown",
    "markdown",
]

__version__ = "3.4.0"
__homepage__ = "https://mistune.lepture.com/"
