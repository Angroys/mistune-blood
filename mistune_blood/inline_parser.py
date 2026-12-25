"""The inline parser. Its rules are listed here; the parsing is done by the library."""

from typing import Any, Dict, Iterable, List, Match, MutableMapping, Optional, Set, Union

from . import _native
from .core import DEFAULT_MAX_NESTED_LEVEL, InlineState, Parser
from .helpers import HTML_TAGNAME, PUNCTUATION

DEFAULT_MAX_EMPHASIS_DEPTH = DEFAULT_MAX_NESTED_LEVEL
DEFAULT_MAX_IMAGE_DEPTH = DEFAULT_MAX_NESTED_LEVEL

AUTO_EMAIL = (
    r"""<[a-zA-Z0-9.!#$%&'*+\/=?^_`{|}~-]+@[a-zA-Z0-9]"""
    r"(?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*>"
)

#: the characters each known rule can start with
_KNOWN_RULE_START_CHARS = {
    name: set(chars)
    for name, chars in {
        "escape": "\\", "codespan": "`", "emphasis": "*_", "link": "![", "link_close": "]", "auto_link": "<",
        "auto_email": "<", "inline_html": "<", "linebreak": "\n", "softbreak": "\n", "prec_auto_link": "<",
        "prec_inline_html": "<", "url_link": "h", "strikethrough": "~", "mark": "=", "insert": "^",
        "superscript": "^", "subscript": "~", "footnote": "[", "inline_math": "$", "ruby": "[",
        "inline_spoiler": ">",
    }.items()
}


class InlineParser(Parser[InlineState]):
    sc_flag = 0
    state_cls = InlineState

    #: a backslash or two spaces before the end of a line
    STD_LINEBREAK = r"(?:\\| {2,})\n\s*"
    #: every end of a line
    HARD_LINEBREAK = r" *\n\s*"

    SPECIFICATION = {
        "escape": r"(?:\\" + PUNCTUATION + ")+",
        "codespan": r"`{1,}",
        "emphasis": r"[*_]+",
        "link": r"!?\[",
        "link_close": r"\]+",
        "auto_link": r"<[A-Za-z][A-Za-z0-9.+-]{1,31}:[^<>\x00-\x20]*>",
        "auto_email": AUTO_EMAIL,
        "inline_html": r"<(?:/?[A-Za-z]|!|\?)",
        "linebreak": STD_LINEBREAK,
        "softbreak": HARD_LINEBREAK,
        "prec_auto_link": r"<[A-Za-z][A-Za-z\d.+-]{1,31}:",
        "prec_inline_html": r"</?" + HTML_TAGNAME + r"|<!|<\?",
    }
    DEFAULT_RULES = (
        "escape",
        "codespan",
        "emphasis",
        "link",
        "link_close",
        "auto_link",
        "auto_email",
        "inline_html",
        "linebreak",
    )
    def __init__(
        self,
        hard_wrap: bool = False,
        max_emphasis_depth: Optional[int] = None,
        max_image_depth: Optional[int] = None,
        *,
        max_nested_level: int = DEFAULT_MAX_NESTED_LEVEL,
    ) -> None:
        super().__init__()
        self.hard_wrap = hard_wrap
        # One bound for everything that nests; the two older names can only lower it.
        self.max_nested_level = min(x for x in (max_nested_level, max_emphasis_depth, max_image_depth) if x is not None)
        self._rule_start_chars: Dict[str, Set[str]] = {}
        if hard_wrap:
            self.specification["linebreak"] = self.HARD_LINEBREAK
        else:
            self.rules.append("softbreak")
        self._methods = {name: getattr(self, "parse_" + name) for name in self.rules}

    @property
    def max_nested_level(self) -> int:
        return self._max_nested_level

    @max_nested_level.setter
    def max_nested_level(self, value: int) -> None:
        if value < 1:
            raise ValueError("max_nested_level must be positive")
        self._max_nested_level = value

    max_emphasis_depth = max_image_depth = property(
        lambda self: self.max_nested_level, lambda self, value: setattr(self, "max_nested_level", value)
    )

    def register(
        self,
        name: str,
        pattern: Optional[str],
        func: Any,
        before: Optional[str] = None,
        *,
        start_chars: Optional[Union[str, Iterable[str]]] = None,
    ) -> None:
        """Adds a rule; `start_chars` are all the characters it can start with, which lets text be skipped."""
        self._rule_start_chars.pop(name, None)
        if start_chars is not None:
            chars = [start_chars] if isinstance(start_chars, str) else list(start_chars)
            if not chars or not all(isinstance(c, str) and len(c) == 1 for c in chars):
                raise ValueError("start_chars must contain one or more single-character strings")
            self._rule_start_chars[name] = set(chars)
        super().register(name, pattern, func, before=before)

    def _run(self, name: str, m: Match[str], state: InlineState) -> Optional[int]:
        """Runs one of the library's rules on a match."""
        return _native.parse_inline(self, state.env, state=state, rule=(name, m))

    def parse_escape(self, m: Match[str], state: InlineState) -> int:
        """Punctuation after a backslash."""
        return self._run("escape", m, state)

    def parse_link(self, m: Match[str], state: InlineState) -> Optional[int]:
        """The start of a link or an image."""
        return self._run("link", m, state)

    def parse_link_close(self, m: Match[str], state: InlineState) -> int:
        """Closing brackets, each of which may end a link."""
        return self._run("link_close", m, state)

    def parse_auto_link(self, m: Match[str], state: InlineState) -> int:
        """``<https://example.com>``"""
        return self._run("auto_link", m, state)

    def parse_auto_email(self, m: Match[str], state: InlineState) -> int:
        """``<name@example.com>``"""
        return self._run("auto_email", m, state)

    def parse_emphasis(self, m: Match[str], state: InlineState) -> int:
        """Marks of emphasis, which are paired once all of the text is read."""
        self.process_text(m.group(0), state)
        return m.end()

    def parse_codespan(self, m: Match[str], state: InlineState) -> int:
        """Code between backticks."""
        return self._run("codespan", m, state)

    def parse_linebreak(self, m: Match[str], state: InlineState) -> int:
        state.append_token({"type": "linebreak"})
        return m.end()

    def parse_softbreak(self, m: Match[str], state: InlineState) -> int:
        state.append_token({"type": "softbreak"})
        return m.end()

    def parse_inline_html(self, m: Match[str], state: InlineState) -> Optional[int]:
        """A tag, comment, instruction, declaration or CDATA section."""
        return self._run("inline_html", m, state)

    def process_text(self, text: str, state: InlineState, parse_emphasis: bool = True) -> None:
        """Adds text; without `parse_emphasis` its ``*`` and ``_`` mean nothing."""
        tok: Dict[str, Any] = {"type": "text", "raw": text}
        if not parse_emphasis:
            tok["_emphasis"] = False
        state.append_token(tok)

    def parse(self, state: InlineState) -> List[Dict[str, Any]]:
        """Parses the state's source into its tokens."""
        _native.parse_inline(self, state.env, state=state)
        return state.tokens

    def finalize_tokens(self, tokens: List[Dict[str, Any]], depth: int) -> List[Dict[str, Any]]:
        """Joins neighbouring text and pairs marks of emphasis."""
        state = InlineState({})
        state.tokens, state.depth = list(tokens), depth
        _native.parse_inline(self, state.env, state=state, rule=("finish", None))
        return state.tokens

    def precedence_scan(
        self, m: Match[str], state: InlineState, end_pos: int, rules: Optional[List[str]] = None
    ) -> Optional[int]:
        """Lets a rule that starts inside a match and reaches past `end_pos` go first."""
        names = ["codespan", "link", "prec_auto_link", "prec_inline_html"] if rules is None else rules
        inner = self.compile_sc(names).search(state.src, m.end(), end_pos)
        if inner is None or not inner.lastgroup:
            return None
        name = inner.lastgroup.replace("prec_", "")
        found = self.compile_sc([name]).match(state.src, inner.start())
        if found is None:
            return None
        trial = state.copy()
        trial.src = state.src
        end = self._methods[name](found, trial)
        if not end or end < end_pos:
            return None
        for tok in [{"type": "text", "raw": state.src[m.start() : found.start()]}] + trial.tokens:
            state.append_token(tok)
        return end

    def render(self, state: InlineState) -> List[Dict[str, Any]]:
        self.parse(state)
        return state.tokens

    def __call__(self, s: str, env: MutableMapping[str, Any]) -> List[Dict[str, Any]]:
        state = self.state_cls(env)
        state.src = s
        return self.render(state)

    def _whole(self) -> bool:
        """Whether nothing on the way from a text to its tokens has been replaced."""
        names = ("__call__", "render", "parse", "finalize_tokens")
        cls = type(self)
        return all(getattr(cls, n) is getattr(InlineParser, n) for n in names) and not vars(self).keys() & set(names)

    def _many(self, texts: List[str], env: MutableMapping[str, Any]) -> List[List[Dict[str, Any]]]:
        """Each text's tokens, in one go if possible."""
        if self._whole():
            return _native.parse_inline(self, env, texts=texts)
        return [self(t, env) for t in texts]


for _i, _name in enumerate(
    "escape codespan emphasis link link_close auto_link auto_email inline_html linebreak softbreak".split(), 1
):
    _native.stock(
        _native.INLINE_RULES, _i, _name, InlineParser.SPECIFICATION[_name], getattr(InlineParser, "parse_" + _name)
    )
_native.stock(_native.INLINE_RULES, 9, "linebreak", InlineParser.HARD_LINEBREAK, None, pattern_bits=_native.HARD)
_native.STARTS.update(_KNOWN_RULE_START_CHARS)
_native.PROCESS_TEXT[InlineParser.process_text] = 0
