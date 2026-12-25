"""The command line."""

import argparse
import sys
from typing import Any, Optional

from . import __version__, create_markdown
from .renderers.markdown import MarkdownRenderer
from .renderers.rst import RSTRenderer

CMD_HELP = """Mistune, a sane and fast Python Markdown parser.

Examples:

    $ python -m mistune_blood -m "Hi **Markdown**"
    <p>Hi <strong>Markdown</strong></p>

    $ python -m mistune_blood -f README.md
    <p>...

    $ cat README.md | python -m mistune_blood
    <p>...
"""


def _md(args: argparse.Namespace) -> Any:
    own = {"rst": RSTRenderer, "markdown": MarkdownRenderer}.get(args.renderer)
    return create_markdown(
        escape=args.escape,
        hard_wrap=args.hardwrap,
        renderer=own() if own else args.renderer,
        plugins=args.plugin or ["strikethrough", "footnotes", "table"],
    )


def _output(text: str, args: argparse.Namespace) -> None:
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
        return
    # Not every terminal starts out with UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(text)


def cli() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m mistune_blood", description=CMD_HELP, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    add = parser.add_argument
    add("-m", "--message", help="the Markdown message to convert")
    add("-f", "--file", help="the Markdown file to convert")
    add("-p", "--plugin", metavar="NAME", action="extend", nargs="+", help="specify a plugin to use")
    add("--escape", action="store_true", help="enable the escape option")
    add("--hardwrap", action="store_true", help="enable the hardwrap option")
    add("-o", "--output", help="write the rendered result into file")
    add("-r", "--renderer", default="html", help="specify the output renderer")
    add("--version", action="version", version="mistune " + __version__)
    args = parser.parse_args()

    message = args.message
    if not message and not args.file:
        message = read_stdin()
    if message:
        text = _md(args)(message)
    elif args.file:
        text = _md(args).read(args.file)[0]
    else:
        print("You must specify a message or file")
        sys.exit(1)
    assert isinstance(text, str)
    _output(text, args)


def read_stdin() -> Optional[str]:
    return None if sys.stdin.isatty() else sys.stdin.read()


if __name__ == "__main__":
    cli()
