"""States, and what parsers and renderers have in common."""

import re
from functools import partial
from typing import Any, Callable, ClassVar, Dict, Generic, Iterable, List, Match, MutableMapping, Optional, Pattern, Set
from typing import Type, TypeVar, Union

from . import _native
from ._inline.delimiters import DelimiterScanner
from ._native import token_depth

DEFAULT_MAX_NESTED_LEVEL = 20


class BlockState:
    """A source, how far it has been read, and the tokens found in it."""

    src: str
    tokens: List[Dict[str, Any]]
    cursor: int
    cursor_max: int
    list_tight: bool
    parent: Any
    env: MutableMapping[str, Any]
    lazy_line_starts: Set[int]

    def __init__(self, parent: Optional[Any] = None) -> None:
        self.src = ""
        self.tokens = []
        self.cursor = self.cursor_max = 0
        self.list_tight = True
        self.parent = parent
        self.lazy_line_starts = set()
        self.env = parent.env if parent else {"ref_links": {}}

    def __getattr__(self, name: str) -> Any:
        # A state that Markdown.parse() returned is filled in when it is first looked at.
        late = self.__dict__.pop("_late", None)
        if late is None:
            raise AttributeError("%r object has no attribute %r" % (type(self).__name__, name))
        late(self)
        return getattr(self, name)

    def child_state(self, src: str, lazy_line_starts: Optional[Set[int]] = None) -> "BlockState":
        child = self.__class__(self)
        child.process(src)
        if lazy_line_starts:
            child.lazy_line_starts = lazy_line_starts
        return child

    def process(self, src: str) -> None:
        self.src = src
        self.cursor_max = len(src)

    def find_line_end(self) -> int:
        return self.find_line_end_at(self.cursor)

    def find_line_end_at(self, pos: int) -> int:
        return self.src.find("\n", pos) + 1 or len(self.src)

    def get_text(self, end_pos: int) -> str:
        return self.src[self.cursor : end_pos]

    def get_line(self, start_pos: int) -> str:
        return self.src[start_pos : self.find_line_end_at(start_pos)]

    def last_token(self) -> Any:
        return self.tokens[-1] if self.tokens else None

    def prepend_token(self, token: Dict[str, Any]) -> None:
        """Puts a token before the last one."""
        self.tokens.insert(len(self.tokens) - 1, token)

    def append_token(self, token: Dict[str, Any]) -> None:
        self.tokens.append(token)

    def add_paragraph(self, text: str) -> None:
        """Adds text to the paragraph at the end, or starts one."""
        last = self.last_token()
        if last and last["type"] == "paragraph":
            last["text"] += text
        else:
            self.tokens.append({"type": "paragraph", "text": text})

    def append_paragraph(self) -> Optional[int]:
        """Gives the current line to the paragraph at the end, if there is one."""
        last = self.last_token()
        if not last or last["type"] != "paragraph":
            return None
        end = self.find_line_end()
        last["text"] += self.get_text(end)
        return end

    def depth(self) -> int:
        d, up = 0, self.parent
        while up:
            d, up = d + 1, up.parent
        return d


class InlineState:
    """An inline text and its tokens."""

    def __init__(self, env: MutableMapping[str, Any]):
        self.env = env
        self.src = ""
        self.tokens: List[Dict[str, Any]] = []
        self.in_image = self.in_link = False
        self.depth = 0
        self.brackets: List[Any] = []
        self.last_link: Optional[Any] = None
        self._delimiters: Optional[DelimiterScanner] = None

    def prepend_token(self, token: Dict[str, Any]) -> None:
        """Puts a token before the last one."""
        self.tokens.insert(len(self.tokens) - 1, token)

    def append_token(self, token: Dict[str, Any]) -> None:
        self.tokens.append(token)
        if self.brackets and "children" in token:
            b = self.brackets[-1]
            if b.image or "_autolink" not in token:
                b.child_depth = max(b.child_depth, token_depth([token]))

    def copy(self) -> "InlineState":
        """A state for something inside this one, one level deeper."""
        state = self.__class__(self.env)
        state.in_image, state.in_link, state.depth = self.in_image, self.in_link, self.depth + 1
        return state

    @property
    def delimiters(self) -> DelimiterScanner:
        if self._delimiters is None or self._delimiters.src is not self.src:
            self._delimiters = DelimiterScanner(self.src)
        return self._delimiters


_native.STATE_METHODS[BlockState] = (
    "append_token", "prepend_token", "add_paragraph", "append_paragraph", "last_token",
    "find_line_end", "find_line_end_at", "get_text", "get_line", "depth",
)
_native.STATE_METHODS[InlineState] = ("append_token", "prepend_token", "copy", "delimiters")

ST = TypeVar("ST", InlineState, BlockState)


class Parser(Generic[ST]):
    """A set of rules: a pattern and a function for each name."""

    sc_flag: Any = re.M
    state_cls: Type[ST]

    SPECIFICATION: ClassVar[Dict[str, str]] = {}
    DEFAULT_RULES: ClassVar[Iterable[str]] = []

    def __init__(self) -> None:
        self.specification = dict(self.SPECIFICATION)
        self.rules = list(self.DEFAULT_RULES)
        self._methods: Dict[str, Callable[[Match[str], ST], Optional[int]]] = {}
        self._compiled: Dict[str, Pattern[str]] = {}

    def compile_sc(self, rules: Optional[List[str]] = None) -> Pattern[str]:
        """One pattern for several rules, each as a group of its name."""
        key = "$" if rules is None else "|".join(rules)
        sc = self._compiled.get(key)
        if sc is None:
            names = self.rules if rules is None else rules
            sc = re.compile("|".join("(?P<%s>%s)" % (n, self.specification[n]) for n in names), self.sc_flag)
            self._compiled[key] = sc
        return sc

    def register(
        self, name: str, pattern: Union[str, None], func: Callable[..., Optional[int]], before: Optional[str] = None
    ) -> None:
        """Adds a rule, or replaces its function.

        :param name: name of the rule
        :param pattern: its pattern, or None to keep the one it has
        :param func: called with the parser, the match and the state; returns the next position
        :param before: the rule to put it before
        """
        self._methods[name] = _native.Bound(func, self)
        self._compiled.clear()
        if pattern:
            self.specification[name] = pattern
        if name not in self.rules:
            self.insert_rule(self.rules, name, before=before)

    def register_rule(self, name: str, pattern: str, func: Any) -> None:
        raise DeprecationWarning("This plugin is not compatible with mistune v3.")

    @staticmethod
    def insert_rule(rules: List[str], name: str, before: Optional[str] = None) -> None:
        rules.insert(rules.index(before) if before and before in rules else len(rules), name)

    def parse_method(self, m: Match[str], state: ST) -> Optional[int]:
        assert m.lastgroup
        return self._methods[m.lastgroup](m, state)


class BaseRenderer:
    """Turns tokens into text with one method for each type."""

    NAME: ClassVar[str] = "base"

    def __init__(self) -> None:
        self._registered: Dict[str, Callable[..., str]] = {}

    def register(self, name: str, method: Callable[..., str]) -> None:
        """Adds a method for the tokens of a type; it is called with the renderer first."""
        self._registered[name] = method

    def _get_method(self, name: str) -> Callable[..., str]:
        try:
            return object.__getattribute__(self, name)
        except AttributeError:
            method = self._registered.get(name)
            if not method:
                raise AttributeError('No renderer "{!r}"'.format(name))
            return partial(method, self)

    def render_token(self, token: Dict[str, Any], state: BlockState) -> str:
        return self._get_method(token["type"])(token, state)

    def iter_tokens(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> Iterable[str]:
        for tok in tokens:
            yield self.render_token(tok, state)

    def render_tokens(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> str:
        return "".join(self.iter_tokens(tokens, state))

    def __call__(self, tokens: Iterable[Dict[str, Any]], state: BlockState) -> str:
        return self.render_tokens(tokens, state)
