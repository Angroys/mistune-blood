from bisect import bisect_left, bisect_right
from typing import Dict, List, Optional, Tuple

from .. import _native


class DelimiterScanner:
    """Finds the marks that close something in one source; each kind is looked for once."""

    def __init__(self, src: str) -> None:
        self.src = src
        self._runs: Optional[Dict[int, List[int]]] = None
        self._ends: Dict[Tuple[str, bool], List[int]] = {}

    def code_end(self, marker: str, pos: int) -> Optional[int]:
        """The next run of backticks as long as `marker`."""
        if self._runs is None:
            flat = _native.marks(self.src, "`", 2)
            self._runs = {}
            for size, start in zip(flat[::2], flat[1::2]):
                self._runs.setdefault(size, []).append(start)
        at = self._runs.get(len(marker), [])
        i = bisect_left(at, pos)
        return at[i] if i < len(at) else None

    def find(self, marker: str, pos: int, *, formatting: bool = False) -> Optional[int]:
        """The next `marker`; with `formatting`, one after `pos` that can close a pair such as ``~~``."""
        key = (marker, bool(formatting))
        at = self._ends.get(key)
        if at is None:
            at = self._ends[key] = _native.marks(self.src, marker, 1 if formatting else 0)
        i = (bisect_right if formatting else bisect_left)(at, pos)
        return at[i] if i < len(at) else None
