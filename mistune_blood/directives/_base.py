"""What the two ways to write a directive share."""

from abc import ABCMeta, abstractmethod
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, List, Match, Optional, Tuple, Type, Union

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BlockState
    from ..markdown import Markdown

    Tokens = Union[Dict[str, Any], List[Dict[str, Any]]]
    ParseFunc = Callable[[BlockParser, Match[str], BlockState], Tokens]


class DirectiveParser(ABCMeta):
    """Reads the parts of a directive from its match."""

    name = "directive"

    @staticmethod
    @abstractmethod
    def parse_type(m: Match[str]) -> str:
        raise NotImplementedError()

    @staticmethod
    @abstractmethod
    def parse_title(m: Match[str]) -> str:
        raise NotImplementedError()

    @staticmethod
    @abstractmethod
    def parse_content(m: Match[str]) -> str:
        raise NotImplementedError()

    @classmethod
    def parse_tokens(cls, block: "BlockParser", text: str, state: "BlockState") -> Iterable[Dict[str, Any]]:
        """Parses content; at the deepest level it can hold no more directives."""
        rules = block.rules
        if cls.name in rules and state.depth() + 1 >= block.max_nested_level:
            rules = list(rules)
            rules.remove(cls.name)
        child = state.child_state(text)
        block.parse(child, rules)
        return child.tokens

    @staticmethod
    def parse_options(m: Match[str]) -> List[Tuple[str, str]]:
        """The ``:key: value`` lines."""
        options = []
        for line in m.group("options").split("\n"):
            line = line.strip()[1:]
            if line:
                i = line.find(":")
                options.append((line[:i], line[i + 1 :].strip()))
        return options


class BaseDirective(metaclass=ABCMeta):
    parser: Type[DirectiveParser]
    directive_pattern: Optional[str] = None

    def __init__(self, plugins: List["DirectivePlugin"]):
        self._methods: Dict[str, "ParseFunc"] = {}
        self.__plugins = plugins

    def register(self, name: str, fn: "ParseFunc") -> None:
        """Says what parses the directives of a type."""
        self._methods[name] = fn

    def parse_method(self, block: "BlockParser", m: Match[str], state: "BlockState") -> "Tokens":
        """Parses one directive; one that is unknown or wrong becomes an error token."""
        func = self._methods.get(self.parser.parse_type(m))
        token: "Tokens"
        if not func:
            token = {"type": "block_error", "raw": m.group(0)}
        else:
            try:
                token = func(block, m, state)
            except ValueError as e:
                token = {"type": "block_error", "raw": str(e)}
        for tok in token if isinstance(token, list) else [token]:
            state.append_token(tok)
        return token

    @abstractmethod
    def parse_directive(self, block: "BlockParser", m: Match[str], state: "BlockState") -> Optional[int]:
        raise NotImplementedError()

    def register_block_parser(self, md: "Markdown", before: Optional[str] = None) -> None:
        md.block.register(self.parser.name, self.directive_pattern, self.parse_directive, before=before)

    def __call__(self, markdown: "Markdown") -> None:
        for plugin in self.__plugins:
            plugin.parser = self.parser
            plugin(self, markdown)


class DirectivePlugin:
    """Parses and renders directives of some types."""

    parser: Type[DirectiveParser]

    def __init__(self) -> None: ...

    def parse_options(self, m: Match[str]) -> List[Tuple[str, str]]:
        return self.parser.parse_options(m)

    def parse_type(self, m: Match[str]) -> str:
        return self.parser.parse_type(m)

    def parse_title(self, m: Match[str]) -> str:
        return self.parser.parse_title(m)

    def parse_content(self, m: Match[str]) -> str:
        return self.parser.parse_content(m)

    def parse_tokens(self, block: "BlockParser", text: str, state: "BlockState") -> Iterable[Dict[str, Any]]:
        return self.parser.parse_tokens(block, text, state)

    def parse(self, block: "BlockParser", m: Match[str], state: "BlockState") -> "Tokens":
        raise NotImplementedError()

    def __call__(self, directive: BaseDirective, md: "Markdown") -> None:
        raise NotImplementedError()
