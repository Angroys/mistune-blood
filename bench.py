"""Times mistune_blood against mistune in one process, results as Python objects on both sides.

usage: python bench.py FOLDER_WITH_MARKDOWN [memory mistune|mistune_blood]
Timings are CPU time (both are single-threaded), the median of 9 runs, the two libraries taking turns.
"""

import glob
import importlib
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SMALL = "# Title\n\nHello **world**, see [the docs](https://example.com/a?b=c \"Docs\") and `code`.\n\n- one\n- two\n"
ALL = [
    "strikethrough", "mark", "insert", "superscript", "subscript", "footnotes", "table", "url", "abbr", "def_list",
    "math", "ruby", "task_lists", "spoiler",
]  # fmt: skip


def corpus(folder):
    files = sorted(glob.glob(os.path.join(folder, "**", "*.md"), recursive=True))
    files += sorted(glob.glob(os.path.join(folder, "**", "*.txt"), recursive=True))
    text = "\n\n".join(open(f, encoding="utf-8").read() for f in files)
    if not text:
        sys.exit("no .md or .txt files in " + folder)
    return text


def fit(text, size):
    return (text * (size // len(text) + 1))[:size]


def cases(text):
    def custom(m):
        class Mine(m.HTMLRenderer):
            def link(self, text, url, title=None):
                return "[" + text + "]"

        return m.create_markdown(renderer=Mine())

    def rule(m):
        def mention(inline, found, state):
            state.append_token({"type": "text", "raw": found.group(0).upper()})
            return found.end()

        md = m.create_markdown()
        md.inline.register("mention", r"@\w+", mention, before="link", start_chars="@")
        return md

    def back(m):
        r = importlib.import_module(m.__name__ + ".renderers.markdown").MarkdownRenderer()
        return m.create_markdown(renderer=r)

    page, big = fit(text, 10_000), fit(text, 1_000_000)
    yield "html(), 11 characters", lambda m: m.html, "Hello *you*", 2000
    yield "html(), %d characters" % len(SMALL), lambda m: m.html, SMALL, 500
    yield "html(), 10 KB page", lambda m: m.html, page, 10
    yield "html(), 1 MB", lambda m: m.html, big, 1
    yield "all plugins to HTML, 1 MB", lambda m: m.create_markdown(plugins=ALL), big, 1
    yield "tokens (renderer=None), 1 MB", lambda m: m.create_markdown(renderer=None), big, 1
    yield "parse() and state.tokens, 10 KB", lambda m: lambda s: m.html.parse(s)[1].tokens, page, 10
    yield "renderer with a method of its own, 10 KB", custom, page, 10
    yield "inline rule in Python, 10 KB", rule, page, 10
    yield "Markdown renderer, 10 KB", back, page, 10


def main():
    text = corpus(sys.argv[1])
    if len(sys.argv) > 2:
        import resource

        m = importlib.import_module(sys.argv[3])
        big = fit(text, 5_000_000)
        base = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        n = len(m.html(big)) if sys.argv[2] == "memory" else len(m.create_markdown(renderer=None)(big))
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        unit = 1048576 if sys.platform == "darwin" else 1024
        print("%s: peak %.0f MB, before the call %.0f MB, result %d" % (sys.argv[3], peak / unit, base / unit, n))
        return
    import mistune

    import mistune_blood

    print("%-42s %12s %12s %7s" % ("case", "mistune ms", "blood ms", "ratio"))
    for name, make, doc, loops in cases(text):
        pair = [make(mistune), make(mistune_blood)]
        assert pair[0](doc) == pair[1](doc), name
        times = [[], []]
        for _ in range(9):
            for i in (0, 1):
                t = time.process_time()
                for _ in range(loops):
                    pair[i](doc)
                times[i].append((time.process_time() - t) * 1000 / loops)
        a, b = map(statistics.median, times)
        print("%-42s %12.4f %12.4f %6.1fx" % (name, a, b, a / b), flush=True)


if __name__ == "__main__":
    main()
