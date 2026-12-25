"""How the plugins here are made known to the library and to renderers."""

from .. import _native


def block(number, name, pattern, func):
    _native.stock(_native.BLOCK_RULES, number, name, pattern, func)


def inline(number, name, pattern, func):
    _native.stock(_native.INLINE_RULES, number, name, pattern, func)


def runs(name, inline=True):
    """A parse function that is one of the library's rules."""

    if inline:

        def parse(inline, m, state):
            return inline._run(name, m, state)

    else:

        def parse(block, m, state):
            return block._run(name, m, state)

    parse.__name__ = parse.__qualname__ = "parse_" + name
    return parse


def renders(**methods):
    """Render methods for HTML; the library has the same ones built in."""
    for name, func in methods.items():
        _native.RENDER.setdefault(name, set()).add(func)

    def install(md):
        if md.renderer and md.renderer.NAME == "html":
            for name, func in methods.items():
                md.renderer.register(name, func)

    return install
