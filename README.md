# mistune-blood: a mistune alternative in Blood for parsing Markdown in Python

mistune-blood is a rewrite of the Markdown parser [mistune](https://github.com/lepture/mistune) 3.4.0 by Hsiaoming Yang in [Blood](https://github.com/anomalyco/blood), loaded from Python through ctypes. It gives Python developers on Apple silicon Macs a drop-in `import mistune` package with the original modules, names, arguments, defaults, results, and errors. It is not made or endorsed by the author of mistune, and it uses the original BSD 3-Clause licence (see `LICENSE` and `LICENSE.mistune`).

```python
import mistune_blood as mistune

mistune.html("Hello **world**")
md = mistune.create_markdown(plugins=["table", "footnotes"], renderer="ast")
```

Part of [Mac on Blood](https://github.com/Angroys/mac-on-blood), a collection of open source tools and Python libraries rebuilt in Blood.

## Install

Needs a Mac with Apple silicon, macOS 15 or later. No compiler, no Blood and no setup. Download the `.whl` file from the
[latest release](../../releases/latest), then:

```sh
pip install mistune_blood-3.4.0-py3-none-macosx_15_0_arm64.whl
```

Your code stays the same: `import mistune` now uses this version, whether or not the original is installed.

- `BLOOD_OFF=mistune` in the environment uses the original for one run, if it is installed.
- `pip uninstall mistune-blood` brings the original back.

The original's own tests, run on the installed package with `import mistune` unchanged: 1,324 of 1,324 pass.
In one mixed task with equal results it took 0.239 ms, the original 17.6 ms, with a peak memory of 27 MB against 27 MB
(fastest runs, Python 3.13, M4 Mac). More cases, also slower ones, are under the measurements below.

## Building

With Blood 0.0.23, and `BLOOD_DB` set to a folder outside this one:

```sh
BLOOD=/path/to/blood ./build.sh      # writes mistune_blood/_core.dylib
```

Built and tested on macOS (arm64) with Python 3.15 only. `gen_tables.py` writes `blood/tables.blood`, the Unicode and
HTML entity tables, from Python's standard library; run it again for a Python with other Unicode data.

## What is Blood and what is Python

- Blood: block and inline parsing, emphasis, links, lists, HTML output, all 14 plugins' syntax, tokens as Python
  dicts, and the text functions in `util`, `helpers` and the Markdown renderer.
- Python: the classes and `register()`, pattern strings, single render methods, the Markdown and reStructuredText
  renderers' structure, `toc`, the command line, and the directives, whose matches plugins read with `re`.
- With stock parsers, plugins and renderer a document is one call into Blood. A rule, hook or render method of your
  own makes Blood call Python back or splits the work in steps, which is slower.

## Missing or different

These raise `NotImplementedError` instead of giving a wrong answer:

- a `state_cls` that overrides the methods of `BlockState` or `InlineState`;
- a changed pattern for the block rules `list`, `thematic_break`, `indent_code` or `blank_line`;
- `start_chars` for a built-in inline rule that leave out a character it can start with;
- a paragraph token with keys besides `type` and `text`, made by a rule of your own;
- a pattern that matches only because of a lookahead or lookbehind past its place, more than 218 own rules, more than
  84 open brackets when an inline rule is called by hand, and an `env["abbrs_re"]` from outside.

These differ quietly:

- Names that start with an underscore are mostly not there, nor are names a module of the original merely imports.
- `env` has no `__blank_line_starts__` (a cache of the original) and has `__abbr_keys__` when abbreviations are used.
- All text is parsed before the first render method runs. The original takes turns, which only shows if a render
  method changes what is parsed later, or in which of two errors comes first.
- A rule that replaces tokens more than 64 places back, or edits tokens in place that are not among the last two (in
  nested states of over 500 tokens), is not noticed.
- Block rules called by hand on a source without a line break at its end can return a position that is one lower, and
  `parse_indent_code()` called by hand can stop before trailing white space.

## Tests

```sh
python tests/original.py FOLDER      # mistune's own tests; FOLDER is its unpacked source distribution
python tests/compare.py 1 60         # random documents and configurations against mistune (seed, seconds)
python tests/functions.py 1 60       # single functions and methods against mistune
python tests/hostile.py              # slow and deep inputs against mistune
python tests/robust.py               # threads, wrong types, errors in callbacks, memory
```

All 1324 tests and 158 subtests of mistune 3.4.0 pass. Some of them time how work grows, by the clock; on a very busy
machine those can fail now and then.

## Measurements

CPU time in one process, median of 9 runs, Python objects included, on English technical documentation; Apple silicon,
Python 3.15, a busy machine. `python bench.py FOLDER` repeats them.

| case | mistune ms | mistune-blood ms |
|---|---:|---:|
| `html()`, 11 characters | 0.0158 | 0.0051 |
| `html()`, 100 characters | 0.119 | 0.0074 |
| `html()`, 10 KB | 3.28 | 0.085 |
| `html()`, 1 MB | 334 | 8.9 |
| all plugins to HTML, 1 MB | 406 | 9.4 |
| tokens, 1 MB | 281 | 21.6 |
| `parse()` and `state.tokens`, 10 KB | 3.33 | 0.26 |
| renderer with a method of its own, 10 KB | 3.11 | 0.99 |
| inline rule written in Python, 10 KB | 3.83 | 1.55 |
| Markdown renderer, 10 KB | 3.89 | 1.23 |

Peak memory of a process converting 5 MB, median of 5: to HTML 162 MB for mistune and 82 MB here; to tokens 132 MB and
154 MB, of which the tokens themselves are about 95 MB in both. The rest here is the text held twice as UTF-8 and the
parser's own tables, which are only freed when the last token is made.

## Questions

### Can mistune-blood replace mistune in a Python project?

On Apple silicon Macs running macOS 15 or later, it passes all 1,324 tests and 158 subtests of mistune 3.4.0 with `import mistune` unchanged. It cannot replace mistune on Linux or Windows, or in code that overrides `BlockState` or `InlineState` methods, changes core block patterns, or relies on private underscore names and interleaved parse-and-render order. Those unsupported customizations either raise `NotImplementedError` or behave differently.

### How do mistune-blood speed and memory compare to mistune?

In benchmarks measured by this project on Apple silicon with Python 3.15, `html()` on 1 MB of English technical text took 8.9 ms versus 334 ms for mistune, and running all plugins to HTML on 1 MB took 9.4 ms versus 406 ms. For 5 MB inputs measured by this project, peak memory was 82 MB versus 162 MB for HTML output, and 154 MB versus 132 MB when building token dicts. Custom Python rules, hooks, or render methods call back into Python and run slower than stock paths.

### Does mistune-blood support mistune plugins and custom renderers?

Blood handles all 14 built-in plugins' syntax, block and inline parsing, HTML output, and token creation, while Python handles classes, `register()`, directives, `toc`, and the Markdown and reStructuredText renderers' structure. Stock parsers, plugins, and the HTML renderer run in one call into Blood, while custom rules or render methods work by calling back into Python within documented limits such as at most 218 own rules.
