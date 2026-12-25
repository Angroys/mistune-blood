"""Lists for the renderers whose output is a text with markers."""

from .. import _native
from ..util import strip_end


def render_list(renderer, token, state) -> str:
    attrs = token["attrs"]
    number = attrs.get("start", 1)
    out = ""
    for item in token["children"]:
        lead = (str(number) if attrs["ordered"] else "") + token["bullet"] + " "
        # The item needs to know what it is in, but only while it is rendered.
        item["parent"] = {"leading": lead, "tight": token["tight"]}
        try:
            out += renderer.render_token(item, state)
        finally:
            item.pop("parent", None)
        number += 1
    parent = token.get("parent")
    if not parent:
        return strip_end(out) + "\n"
    return out if parent["tight"] else out + "\n"


def render_list_item(renderer, item, state, marker: str = "") -> str:
    parent = item.get("parent") or {"leading": "- ", "tight": False}
    text = ""
    prev = None
    for tok in item["children"]:
        if tok["type"] == "blank_line":
            continue
        if tok["type"] == "list":
            tok["parent"] = parent
        tok["prev"] = prev
        prev = tok
        text += renderer.render_token(tok, state)
    return _native.text(27, text, 0, _native.utf8(parent["leading"] + marker))
