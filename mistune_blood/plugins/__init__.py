"""Plugins by name."""

from importlib import import_module
from typing import TYPE_CHECKING, Dict, Protocol, Union

if TYPE_CHECKING:
    from ..markdown import Markdown

_BASE = __name__
_plugins = {
    name: "%s.%s.%s" % (_BASE, module, name)
    for module, names in {
        "speedup": "speedup",
        "formatting": "strikethrough mark insert superscript subscript",
        "footnotes": "footnotes",
        "table": "table",
        "url": "url",
        "abbr": "abbr",
        "def_list": "def_list",
        "math": "math",
        "ruby": "ruby",
        "task_lists": "task_lists",
        "spoiler": "spoiler",
    }.items()
    for name in names.split()
}


class Plugin(Protocol):
    def __call__(self, md: "Markdown") -> None: ...


_cached_modules: Dict[str, Plugin] = {}

PluginRef = Union[str, Plugin]


def import_plugin(name: PluginRef) -> Plugin:
    """A plugin from its short name, its dotted path, or itself."""
    if callable(name):
        return name
    plugin = _cached_modules.get(name)
    if plugin is None:
        path, func = _plugins.get(name, name).rsplit(".", 1)
        plugin = _cached_modules[name] = getattr(import_module(path), func)
    return plugin
