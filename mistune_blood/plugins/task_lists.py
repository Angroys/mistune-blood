"""``- [ ] to do`` and ``- [x] done``."""

import re

from .. import _native
from . import _register

__all__ = ["task_lists"]

TASK_LIST_ITEM = re.compile(r"^(\[[ xX]\])\s+")


def _rewrite(tokens) -> None:
    for tok in tokens:
        kids = tok.get("children")
        if not kids:
            continue
        if tok["type"] == "list_item" and kids[0]["type"] in ("paragraph", "block_text"):
            m = TASK_LIST_ITEM.match(kids[0].get("text", ""))
            if m:
                kids[0]["text"] = kids[0]["text"][m.end() :]
                tok["type"] = "task_list_item"
                tok["attrs"] = {"checked": m.group(1) != "[ ]"}
        _rewrite(kids)


def task_lists_hook(md, state):
    """Makes task items of the list items that start with a box."""
    _rewrite(state.tokens)
    return state.tokens


_native.HOOKS[task_lists_hook] = _native.TASKS


def render_task_list_item(renderer, text: str, checked: bool = False) -> str:
    box = '<input class="task-list-item-checkbox" type="checkbox" disabled' + (" checked/>" if checked else "/>")
    text = "<p>" + box + text[3:] if text.startswith("<p>") else box + text
    return '<li class="task-list-item">' + text + "</li>\n"


_install = _register.renders(task_list_item=render_task_list_item)


def task_lists(md) -> None:
    """Task lists as on GitHub."""
    md.before_render_hooks.append(task_lists_hook)
    _install(md)
