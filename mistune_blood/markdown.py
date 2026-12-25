"""The Markdown class, which ties parsers, renderer and plugins together."""

from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union

from . import _native
from .block_parser import BlockParser
from .core import BaseRenderer, BlockState
from .inline_parser import _KNOWN_RULE_START_CHARS, InlineParser
from .plugins import Plugin
from .renderers.html import HTMLRenderer

_HTML_VARS = {"_registered", "_escape", "_allow_harmful_protocols"}
_ASCII_WS = " \r\n\t\f"


class Markdown:
    """Converts Markdown text::

        md = Markdown(renderer=HTMLRenderer(escape=False))
        md("hello **world**")

    :param renderer: turns tokens into text; without one the tokens are the result
    :param block: the block parser
    :param inline: the inline parser
    :param plugins: functions that are called with this instance
    """

    def __init__(
        self,
        renderer: Optional[BaseRenderer] = None,
        block: Optional[BlockParser] = None,
        inline: Optional[InlineParser] = None,
        plugins: Optional[Iterable[Plugin]] = None,
    ):
        # A parser that is not given nests as deep as the one that is.
        if block is None:
            block = BlockParser() if inline is None else BlockParser(max_nested_level=inline.max_nested_level)
        if inline is None:
            inline = InlineParser(max_nested_level=block.max_nested_level)
        self.renderer = renderer
        self.block: BlockParser = block
        self.inline: InlineParser = inline
        self.before_parse_hooks: List[Callable[["Markdown", BlockState], None]] = []
        self.before_render_hooks: List[Callable[["Markdown", BlockState], Any]] = []
        self.after_render_hooks: List[Callable[["Markdown", Any, BlockState], Any]] = []
        for plugin in plugins or ():
            plugin(self)

    def use(self, plugin: Plugin) -> None:
        plugin(self)

    # Python is only needed between the steps when somebody has put something there. Otherwise the
    # library takes the text and returns the result.
    def _plan(self) -> Optional[Tuple[bytes, int, Any]]:
        r = self.renderer
        block, inline = self.block, self.inline
        if self.before_parse_hooks or not (r is None or type(r) is HTMLRenderer):
            return None
        harmful = r._allow_harmful_protocols if r else None
        if harmful and harmful is not True:
            harmful = tuple(harmful) if isinstance(harmful, (list, tuple, set, frozenset, str)) else 0
        key = (
            r is None or r._escape, harmful, r and tuple(r._registered.items()), r and vars(r).keys() == _HTML_VARS,
            tuple(self.before_render_hooks), tuple(self.after_render_hooks),
            tuple(block.rules), tuple(block.block_quote_rules), tuple(block.list_rules), block.max_nested_level,
            tuple(block.specification.items()), tuple(block._methods.values()), len(vars(block)), block.state_cls,
            tuple(inline.rules), inline.max_nested_level, tuple(inline.specification.items()),
            tuple(inline._methods.values()), tuple(inline._rule_start_chars.items()),
            vars(inline).get("process_text"), len(vars(inline)), inline.state_cls,
        )  # fmt: skip
        old = self.__dict__.get("_blood_plan")
        if old and old[0] == key:
            return old[1]
        plan = self._make_plan(harmful)
        self.__dict__["_blood_plan"] = (key, plan)
        return plan

    def _make_plan(self, harmful: Any) -> Optional[Tuple[bytes, int, Any]]:
        r, block, inline = self.renderer, self.block, self.inline
        cls = type(self)
        if any(getattr(cls, n) is not getattr(Markdown, n) for n in ("render_state", "_iter_render")):
            return None
        if type(block).parse is not BlockParser.parse or "parse" in vars(block) or not inline._whole():
            return None
        if block.state_cls is not BlockState or inline.state_cls is not InlineParser.state_cls:
            return None
        data, rules, chars = _native.inline_rules(inline, _KNOWN_RULE_START_CHARS)
        text = _native._process_text_kind(inline)
        blocks, block_rules = _native.block_rules(block, block.rules)
        if rules.how or rules.python or chars is None or text == _native.PTEXT or block_rules.how or block_rules.python:
            return None
        opts = rules.bits | block_rules.bits | text
        for hooks, allowed in (
            (self.before_render_hooks, _native.TASKS),
            (self.after_render_hooks, _native.FOOTNOTES),
        ):
            if hooks:
                if len(hooks) > 1 or _native.HOOKS.get(hooks[0]) != allowed:
                    return None
                opts |= allowed
        protocols = b""
        if r is not None:
            if vars(r).keys() != _HTML_VARS or harmful == 0 and harmful is not False:
                return None
            if any(f not in _native.RENDER.get(n, ()) for n, f in r._registered.items()):
                return None
            if not _native.RENDER.keys() - r._registered.keys() <= self._unused(blocks, data, opts):
                return None
            if r._escape:
                opts |= _native.ESCAPE
            if harmful is True:
                opts |= _native.HARM
            elif harmful:
                if any(type(p) is not str or "\0" in p for p in harmful):
                    return None
                protocols = b"".join(_native.utf8(p) + b"\0" for p in harmful)
        return blocks + data + protocols, opts, _native._limits(block.max_nested_level, inline.max_nested_level)

    @staticmethod
    def _unused(blocks: bytes, inlines: bytes, opts: int) -> set:
        """The types of token that these rules cannot make, so that nobody misses a renderer for them."""
        made = {n for number, names in _MADE_BY_BLOCK.items() if number in blocks for n in names}
        made |= {n for number, names in _MADE_BY_INLINE.items() if number in inlines for n in names}
        if opts & _native.TASKS:
            made.add("task_list_item")
        if opts & _native.FOOTNOTES:
            made |= {"footnotes", "footnote_item"}
        if opts & _native.SPOILER:
            made.add("block_spoiler")
        return _native.RENDER.keys() - made

    def render_state(self, state: BlockState) -> Union[str, List[Dict[str, Any]]]:
        data = self._iter_render(state.tokens, state)
        return self.renderer(data, state) if self.renderer else list(data)

    def _iter_render(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> Iterable[Dict[str, Any]]:
        """Parses the text of all tokens, in the order they come in."""
        tokens = list(tokens)
        found: List[Dict[str, Any]] = []
        texts: List[str] = []
        todo = tokens[::-1]
        while todo:
            tok = todo.pop()
            kids = tok.get("children")
            if kids is not None:
                kids = tok["children"] = list(kids)
                todo.extend(reversed(kids))
            elif "text" in tok:
                found.append(tok)
                texts.append(tok.pop("text").strip(_ASCII_WS))
        if texts:
            for tok, kids in zip(found, self.inline._many(texts, state.env)):
                tok["children"] = kids
        return tokens

    def parse(self, s: str, state: Optional[BlockState] = None) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        """Converts a text.

        :param s: the Markdown text
        :param state: a state of your own, for example with an ``env`` filled in
        :returns: the result and the state
        """
        if state is None:
            plan = self._plan() if type(s) is str else None
            if plan is not None:
                return self._convert(s, plan), self._late_state(s, plan)
            state = self.block.state_cls()
        s = s.replace("\r\n", "\n").replace("\r", "\n")
        if not s.endswith("\n"):
            s += "\n"
        state.process(s)
        for hook in self.before_parse_hooks:
            hook(self, state)
        self.block.parse(state)
        for hook in self.before_render_hooks:
            hook(self, state)
        result = self.render_state(state)
        for after in self.after_render_hooks:
            result = after(self, result, state)
        return result, state

    def _convert(self, s: str, plan: Any) -> Any:
        return _native.document(s, plan, 1 if self.renderer is None else 0)

    def _late_state(self, s: str, plan: Any) -> BlockState:
        def fill(state: BlockState) -> None:
            given = dict(vars(state))  # what somebody has set in the meantime stays
            state.__init__()  # type: ignore[misc]
            tokens, env = _native.document(s, plan, 3)
            text = s.replace("\r\n", "\n").replace("\r", "\n")
            state.process(text if text.endswith("\n") else text + "\n")
            state.cursor = state.cursor_max
            state.tokens = tokens
            if "footnotes" in env:
                env["footnote_indexes"] = {k: i for i, k in enumerate(env["footnotes"])}
            state.env = env
            _native._abbreviations(env)
            vars(state).update(given)

        state = BlockState.__new__(BlockState)
        state.__dict__["_late"] = fill
        return state

    def read(
        self, filepath: str, encoding: str = "utf-8", state: Optional[BlockState] = None
    ) -> Tuple[Union[str, List[Dict[str, Any]]], BlockState]:
        """Converts a file."""
        if state is None:
            state = self.block.state_cls()
        state.env["__file__"] = filepath
        with open(filepath, "rb") as f:
            return self.parse(f.read().decode(encoding), state)

    def __call__(self, s: str) -> Union[str, List[Dict[str, Any]]]:
        if s is None:
            s = "\n"
        if type(s) is str and type(self).parse is Markdown.parse:
            plan = self._plan()
            if plan is not None:
                return self._convert(s, plan)
        return self.parse(s)[0]


_TABLE = ("table", "table_head", "table_body", "table_row", "table_cell")
_MADE_BY_BLOCK = {12: _TABLE, 13: _TABLE, 14: ("def_list", "def_list_head", "def_list_item"), 17: ("block_math",)}
_MADE_BY_INLINE = {
    12: ("strikethrough",),
    13: ("mark",),
    14: ("insert",),
    15: ("superscript",),
    16: ("subscript",),
    17: ("footnote_ref",),
    18: ("block_math", "inline_math"),
    19: ("ruby",),
    20: ("inline_spoiler",),
}
