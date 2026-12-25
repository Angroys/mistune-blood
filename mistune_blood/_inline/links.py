from dataclasses import dataclass
from typing import Optional


@dataclass(slots=True)
class Bracket:
    """An opening bracket that may still become a link or an image."""

    start: int
    token_index: int
    image: bool
    previous_link: Optional["Bracket"] = None
    active: bool = True
    nested: bool = False
    child_depth: int = 0


def parse_link_open(inline, m, state):
    return inline._run("link", m, state)


def parse_link_close(inline, m, state):
    return inline._run("link_close", m, state)
