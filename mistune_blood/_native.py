"""Loads the Blood library and keeps Python and it in step while a text is parsed.

Everything that reads Markdown happens in ``_core.dylib``. This module turns Python strings into
bytes and back, says which rules are the built-in ones, and answers when the library asks for a rule,
a state or an environment that lives in Python.
"""

import ctypes as C
import json
import os
import re
import sys
import threading

_here = os.path.dirname(os.path.abspath(__file__))
_ext = {"darwin": ".dylib", "win32": ".dll"}.get(sys.platform, ".so")
_path = os.path.join(_here, "_core" + _ext)
if not os.path.exists(_path):
    raise ImportError("mistune_blood: %s is missing; run build.sh first" % _path)
# PyDLL keeps the interpreter lock: the library makes Python strings and calls Python back.
_lib = C.PyDLL(_path)

_u64, _i64, _sz, _ptr, _buf, _obj = C.c_uint64, C.c_int64, C.c_size_t, C.c_void_p, C.c_char_p, C.py_object
_DECODE = C.cast(C.pythonapi.PyUnicode_DecodeUTF8, _ptr).value
_ERRS_BUF = C.create_string_buffer(b"surrogatepass")
_ERRS = C.addressof(_ERRS_BUF)
_LIMIT = 10**9
_NONE = 0xFFFF_FFFF_FFFF_FFFF
_SEED = int.from_bytes(os.urandom(8), "little") >> 1


def _proto(name, *args):
    f = getattr(_lib, name)
    f.argtypes = args
    # A NULL result becomes a ValueError here, which is how a failure shows.
    f.restype = _obj
    return f




def _addresses():
    """What the library needs to make objects; the order is that in objects.blood."""
    api = C.pythonapi
    funcs = (
        api.PyUnicode_DecodeUTF8, None, api.PyDict_New, api.PyDict_SetItem, api.PyList_New, api.PyList_Append,
        api.PyLong_FromUnsignedLongLong, api.Py_DecRef,
    )  # fmt: skip
    names = """
        - text emphasis strong link image codespan linebreak softbreak inline_html paragraph heading blank_line
        thematic_break block_text block_code block_quote block_html list list_item task_list_item table table_head
        table_body table_row table_cell def_list def_list_head def_list_item footnote_ref footnotes footnote_item
        block_math inline_math ruby abbr strikethrough mark insert superscript subscript block_spoiler inline_spoiler
        type text children newlines style attrs level raw marker info tight bullet depth ordered start checked align
        head index key rt title _emphasis _autolink url ref label ref_links ref_abbrs ref_footnotes footnotes py
        setext atx fenced indent left center right
    """.split()
    objs = [None, True, False] + [sys.intern(n) for n in names]
    values = [C.cast(f, _ptr).value if f else _ERRS for f in funcs] + [id(x) for x in objs]
    return objs, (_u64 * len(values))(*values)


_KEEP, _API = _addresses()
_NAPI = len(_API)
_text = _proto("mb_text", _u64, _u64, _buf, _sz, _buf, _sz, _ptr, _ptr)
_marks = _proto("mb_marks", _buf, _sz, _buf, _sz, _u64, _ptr, _ptr)
_markdown = _proto("mb_markdown", _buf, _sz, _buf, _sz, _u64, _ptr, _sz, _u64, _ptr, _sz, _ptr, _sz)
_block = _proto("mb_block", _buf, _sz, _buf, _sz, _buf, _sz, _u64, _ptr, _sz, _ptr, _sz, _ptr, _ptr, _ptr, _sz, _ptr, _sz)
_inline = _proto(
    "mb_inline", _buf, _sz, _buf, _sz, _buf, _sz, _buf, _sz, _u64, _ptr, _sz, _ptr, _sz, _ptr, _ptr, _ptr, _sz, _ptr, _sz
)
_link = _lib.mb_link
_link.argtypes, _link.restype = [_u64, _buf, _sz, _u64, _u64, _u64, _ptr, _sz], _u64
_safe = _lib.mb_safe_url
_safe.argtypes, _safe.restype = [_buf, _sz, _buf, _sz, _u64], _u64
_trap_msg = _lib.blood_last_trap_msg
_trap_msg.argtypes, _trap_msg.restype = [], _buf


def utf8(s):
    return s.encode("utf-8", "surrogatepass")


def text(op, s, n=0, x=b""):
    """Runs one of the library's functions from a text to a text."""
    b = s.encode("utf-8", "surrogatepass")
    try:
        return _text(op, n, b, len(b), x, len(x), _DECODE, _ERRS)
    except ValueError:
        if op == 1:
            # Like urllib.parse.quote(): a lone surrogate cannot be encoded.
            text(3, s).encode("utf-8")
        raise RuntimeError("mistune_blood: " + _trap()) from None


def _trap():
    m = _trap_msg()
    return m.decode("utf-8", "replace") if m else "the library failed"


def marks(src, mark, formatting):
    b, w = utf8(src), utf8(mark)
    return json.loads(_marks(b, len(b), w, len(w), formatting, _DECODE, _ERRS))


def safe_url(url, protocols, only=False):
    """Whether a URL has one of these protocols, one of the usual ones unless `only`, or none."""
    b = utf8(url)
    p = b"".join(utf8(x) + b"\0" for x in protocols)
    return bool(_safe(b, len(b), p, len(p), only))


def link(op, src, pos, limit=0, block=False):
    """(found, from, to, next, title from, title to), in characters."""
    if pos > len(src):
        return [False, None, None, pos, None, None]
    m = Map(src)
    out = (_u64 * 6)()
    if limit > _LIMIT:
        limit = _LIMIT
    if op == 3:
        limit = m.byte(limit)
    found = _link(op, m.b, len(m.b), m.byte(pos), max(limit, 0), block, out, 6)
    r = [bool(found), m.char(out[1]), m.char(out[2]), m.char(out[3]), None, None]
    if found and op == 4 and out[4] != _NONE:
        r[4:] = m.char(out[4]), m.char(out[5])
    return r


class Map:
    """A string, its bytes, and places in one as places in the other."""

    __slots__ = ("s", "b", "same", "c0", "b0")

    def __init__(self, s, b=None):
        self.s = s
        self.b = utf8(s) if b is None else b
        self.same = len(self.b) == len(s)
        self.c0 = self.b0 = 0

    def byte(self, c):
        if self.same:
            return c if c < len(self.b) else len(self.b)
        if c >= len(self.s):
            return len(self.b)
        if c >= self.c0:
            b = self.b0 + len(utf8(self.s[self.c0 : c]))
        elif self.c0 - c < c:
            b = self.b0 - len(utf8(self.s[c : self.c0]))
        else:
            b = len(utf8(self.s[:c]))
        self.c0, self.b0 = c, b
        return b

    def char(self, b):
        if self.same:
            return b
        if b >= len(self.b):
            return len(self.s)
        if b >= self.b0:
            c = self.c0 + len(self.b[self.b0 : b].decode("utf-8", "surrogatepass"))
        elif self.b0 - b < b:
            c = self.c0 - len(self.b[b : self.b0].decode("utf-8", "surrogatepass"))
        else:
            c = len(self.b[:b].decode("utf-8", "surrogatepass"))
        self.c0, self.b0 = c, b
        return c


# ---- the built-in rules ----

ESCAPE, SPOILER, HARD, TASKS, ABBR, EMPH, FOOTNOTES, HARM, ENV, LINKED, SLOW, PTEXT = (1 << i for i in range(12))

#: name -> (number, {pattern: option bits}, {function: option bits})
BLOCK_RULES = {}
INLINE_RULES = {}
#: the parser's own functions that a subclass may replace without there being a rule for it
EXTRACT = []
PROCESS_TEXT = {}
#: the characters a known inline rule can start with
STARTS = {}
#: render functions that plugins register, by name
RENDER = {}
#: before_render and after_render hooks the library knows
HOOKS = {}


def stock(table, number, name, pattern, func, bits=0, pattern_bits=0):
    n, patterns, funcs = table.setdefault(name, (number, {}, {}))
    if pattern is not None:
        patterns[pattern] = pattern_bits
    if func is not None:
        funcs[func] = bits


class Bound:
    """A parse function with its parser already given."""

    __slots__ = ("func", "parser")

    def __init__(self, func, parser):
        self.func = func
        self.parser = parser

    def __call__(self, m, state):
        return self.func(self.parser, m, state)


def _func_of(method):
    """The plain function behind a parse method."""
    if type(method) is Bound:
        f = method.func
        try:
            hash(f)
        except TypeError:
            return None
        return f
    return getattr(method, "__func__", None)


class Rules:
    """The numbers a parser's rules have for one session. From 32 on they are Python's."""

    def __init__(self, parser, table):
        self.parser = parser
        self.table = table
        self.bits = 0
        self.how = bytearray()
        self.numbers = {}
        self.names = {}
        self.python = []

    def number(self, name):
        n = self.numbers.get(name)
        if n is not None:
            return n
        p = self.parser
        pattern = p.specification[name]
        entry = self.table.get(name)
        if entry and pattern in entry[1]:
            n = entry[0]
            func = _func_of(p._methods.get(name))
            bits = entry[2].get(func) if func is not None else None
            if bits is None:
                self.how.append(n)
            else:
                self.bits |= bits
            self.bits |= entry[1][pattern]
        else:
            n = 32 + len(self.python)
            if n > 250:
                raise NotImplementedError("mistune_blood: more than 218 rules of your own")
            self.python.append(name)
        self.numbers[name] = n
        self.names[n] = name
        return n

    def pack(self, names):
        return bytes([self.number(n) for n in names]) + b"\0"


_CONTAINERS = ("block_quote", "list")
_FIXED = ("list", "thematic_break", "indent_code", "blank_line")
_QUOTE_BREAK = ("blank_line", "thematic_break", "fenced_code", "list", "block_html")
_LIST_BREAK = ("fenced_code", "atx_heading", "block_quote", "block_html", "list")


def block_rules(block, rules):
    """(rule lists, Rules) for a block parser about to use `rules`."""
    key = (tuple(rules), tuple(block.block_quote_rules), tuple(block.list_rules))
    key += tuple(block.specification.items()), tuple(block._methods.values())
    old = block.__dict__.get("_blood_rules")
    if old:
        for k, v in old:
            if k == key:
                return v
    r = Rules(block, BLOCK_RULES)
    if type(block).extract_block_quote is not EXTRACT[0] or "extract_block_quote" in vars(block):
        r.how.append(BLOCK_RULES["block_quote"][0])
    q, li = key[1], key[2]
    one = list(q)
    if "block_quote" in one:
        one.remove("block_quote")
    brk = _LIST_BREAK
    if "fenced_directive" in block.specification:
        brk = ("fenced_directive",) + brk
    lists = [key[0], q, li, [x for x in q if x not in _CONTAINERS], [x for x in li if x not in _CONTAINERS], one]
    data = b"".join([r.pack(x) for x in lists + [_QUOTE_BREAK, brk, ("thematic_break", "list")]])
    for name in _FIXED:
        if name in block.specification and r.number(name) > 31:
            raise NotImplementedError("mistune_blood: the pattern of the block rule %r cannot be changed" % name)
    if old is None or len(old) > 7:
        old = block.__dict__["_blood_rules"] = []
    old.append((key, (data, r)))
    return data, r


def inline_rules(inline, starts):
    """(rule list, Rules, trigger bytes or None) for an inline parser."""
    key = (tuple(inline.rules), tuple(inline.specification.items()), tuple(inline._methods.values()))
    key += (tuple(inline._rule_start_chars.items()),)
    old = inline.__dict__.get("_blood_rules")
    if old and old[0] == key:
        return old[1]
    r = Rules(inline, INLINE_RULES)
    chars = b""
    for name in key[0]:
        own = inline._rule_start_chars.get(name)
        known = starts.get(name)
        if own is not None and known is not None and not own >= known:
            # It asks to be tried in fewer places than the built-in rule would be.
            raise NotImplementedError("mistune_blood: start_chars of the built-in rule %r cannot be narrowed" % name)
        n = r.number(name)
        use = own if own is not None else known
        if use is None:
            chars = None
        elif chars is not None:
            chars += b"".join(utf8(c) for c in use)
    data = r.pack(key[0])
    if "emphasis" in key[0]:
        r.bits |= EMPH
    value = (data, r, chars)
    inline.__dict__["_blood_rules"] = (key, value)
    return value


# ---- sessions ----

_local = threading.local()


def _sessions():
    try:
        return _local.stack
    except AttributeError:
        _local.stack = []
        return _local.stack


def _resolve(value, objs, final):
    """Puts Python's own tokens where the library left their numbers."""
    if type(value) is list:
        return [_resolve(v, objs, final) for v in value]
    n = value.get("py")
    if n is not None:
        tok = objs[n]
        if final and ("_autolink" in tok or "_emphasis" in tok):
            tok = {k: v for k, v in tok.items() if k not in ("_autolink", "_emphasis")}
        return tok
    kids = value.get("children")
    if kids:
        value["children"] = _resolve(kids, objs, final)
    return value


def _copy(tok):
    return {k: list(v) if type(v) is list else v for k, v in tok.items()}


def token_depth(tokens):
    most = 0
    todo = [(tokens, 1)]
    while todo:
        toks, d = todo.pop()
        for t in toks:
            if "children" in t:
                most = max(most, d)
                todo.append((t["children"], d + 1))
    return most


def _entry(kind, flags, depth, number, data):
    return (kind | flags << 8 | depth << 16 | number << 32 | len(data) << 64).to_bytes(12, "little") + data


_TAIL = 2
_NEAR = 64


class Session:
    """One call into the library that may call back."""

    def __init__(self, parser, rules, state, block, base=0):
        self.parser = parser
        self.rules = rules
        self.block = block
        self.objs = []
        self.states = [None, state]
        self.maps = [None, None]
        self.base = base
        self.kept = {}
        self.regex = {}
        self.error = None
        self.wait = b""
        self.envs = {}
        self.quote = None
        self.data = None

    # tokens -> library
    def pack(self, tokens):
        out = []
        for t in tokens:
            kind = t["type"]
            if self.block:
                if kind == "paragraph" and len(t) == 2 and type(t.get("text")) is str:
                    out.append(_entry(10, 0, 0, 0, utf8(t["text"])))
                    continue
                if kind == "paragraph" and "text" in t:
                    raise NotImplementedError("mistune_blood: a paragraph with text may only have the keys type and text")
                flags = 4 if kind == "blank_line" else 0
                self.objs.append(t)
                out.append(_entry(43, flags, 0, len(self.objs) - 1, b""))
                continue
            if kind == "text" and type(t.get("raw")) is str and len(t) == 2 + ("_emphasis" in t):
                out.append(_entry(1, 0 if t.get("_emphasis", True) else 1, 0, 0, utf8(t["raw"])))
                continue
            if len(t) == 1 and kind in ("linebreak", "softbreak"):
                out.append(_entry(7 if kind == "linebreak" else 8, 0, 0, 0, b""))
                continue
            flags = depth = 0
            if "children" in t:
                flags, depth = 1, min(token_depth([t]), 65000)
            data = b""
            if "_autolink" in t:
                flags |= 2
                data = utf8(t["_autolink"])
            self.objs.append(t)
            out.append(_entry(43, flags, depth, len(self.objs) - 1, data))
        return b"".join(out)

    def keep(self, sid, tokens):
        """Remembers what the library knows of a state's tokens."""
        n = len(tokens)
        tail = _TAIL
        if sid > 1 and self.block and n < 500:
            # These tokens will be the library's again, so a change to any of them matters.
            tail = n
        self.kept[sid] = (n, tokens[-_NEAR:], [_copy(t) for t in tokens[n - tail :]])
        self.states[sid].__dict__["_blood_low"] = n

    def changes(self, sid, args):
        """Tells the library which tokens are as it left them, and what the others are."""
        base = self.base if sid == 1 else 0
        tokens = self.states[sid].tokens
        n, near, tail = self.kept[sid]
        # Up to `low` nobody has put other tokens; of the rest, those are the same that are the same objects.
        low = min(self.states[sid].__dict__.get("_blood_low", n), n - len(near), len(tokens))
        i = max(low, base)
        while i < n and i < len(tokens) and i >= n - len(near) and tokens[i] is near[i - n]:
            if i >= n - len(tail) and tokens[i] != tail[i - n]:
                break
            i += 1
        for k in range(n - len(tail), i):
            if tokens[k] != tail[k - n]:
                i = max(k, base)
                break
        self.wait = self.pack(tokens[i:])
        self.keep(sid, tokens)
        args[0] = i - base
        args[1] = len(self.wait)

    # library -> Python
    def answer(self, op, args, d):
        if op == 1:  # tokens of a state
            sid, base = args[0], args[1] + (self.base if args[0] == 1 else 0)
            tokens = C.cast(args[5], _obj).value
            final = bool(args[3])
            if self.objs:
                tokens = _resolve(tokens, self.objs, final)
            state = self.states[sid]
            low = state.__dict__.get("_blood_low")
            if low is not None and base < low:
                state.__dict__["_blood_low"] = base
            if final and base == 0:
                state.tokens = tokens
            else:
                state.tokens[base:] = tokens
            if not final:
                self.keep(sid, state.tokens)
            return 0
        if op == 2:  # a child state
            n = args[1] * 8
            src = d[n:].decode("utf-8", "surrogatepass")
            lazy = {int.from_bytes(d[i : i + 8], "little") for i in range(0, n, 8)}
            if args[0]:
                state = self.states[args[0]].child_state(src, lazy_line_starts=lazy)
            else:
                state = self.parser.state_cls()
                state.process(src)
            return self.add(state, Map(src, d[n:]))
        if op == 3:  # where a rule matches next
            m = self.maps[args[0]]
            found = self.pattern(args[1] + 32).search(m.s, m.char(args[2]))
            return m.byte(found.start()) + 1 if found else 0
        if op == 4:  # whether a rule ends a list item here
            m = self.maps[args[0]]
            name = self.rules.names[args[1] + 32]
            p = self.parser.specification[name]
            if args[3] < 3:
                p = p.replace(" {0,3}", " {0,%d}" % args[3], 1)
            return 1 if re.compile(r"(?P<%s>%s)" % (name, p), re.M).match(m.s, m.char(args[2])) else 0
        if op == 5:  # a block rule
            sid = args[0]
            state, m = self.states[sid], self.maps[sid]
            state.cursor = m.char(args[3])
            found = self.pattern(args[1]).match(m.s, m.char(args[2]))
            if found is None:
                raise NotImplementedError("mistune_blood: rule %r matches only by what came before" % self.rules.names[args[1]])
            end = self.parser.parse_method(found, state)
            self.changes(sid, args)
            args[2] = m.byte(state.cursor)
            return m.byte(end) + 1 if end else 0
        if op == 6:  # a link reference
            ref = (self.env(args[0]).get("ref_links") or {}).get(d.decode("utf-8", "surrogatepass"))
            if ref is None:
                return 0
            if not args[1]:
                url, title = utf8(ref["url"]), ref.get("title")
                args[0], args[1] = len(url), 0
                if title is not None:
                    title = utf8(title)
                    args[1] = len(title) + 1
                    url += title
                self.wait = url
            return 1
        if op in (7, 8, 9):
            v = C.cast(args[5], _obj).value
            env = self.env(args[0])
            if op == 7:
                data = {"url": v[1], "label": v[2]}
                if len(v) > 3:
                    data["title"] = v[3]
                env["ref_links"][v[0]] = data
            else:
                name = "ref_footnotes" if op == 8 else "ref_abbrs"
                ref = env.get(name) or {}
                if op == 9 or v[0] not in ref:
                    ref[v[0]] = v[1]
                    env[name] = ref
            return 0
        if op == 10:
            return footnote_number(self.env(args[0]), d.decode("utf-8", "surrogatepass"))
        if op == 11:  # an inline state
            state = self.parser.state_cls(self.states[1].env)
            state.src = d.decode("utf-8", "surrogatepass")
            state.depth, state.in_image, state.in_link = args[0], bool(args[1]), bool(args[2])
            return self.add(state, Map(state.src, d))
        if op in (12, 13):  # an inline rule, or text
            sid = args[0]
            state, m = self.states[sid], self.maps[sid]
            if op == 12:
                state.in_link, state.in_image, cut = bool(args[3]), bool(args[4]), len(d)
            else:
                state.in_link, state.in_image, cut = bool(args[3]), bool(args[4]), args[2]
            set_brackets(state, d[:cut], m, self.base if sid == 1 else 0)
            if op == 12:
                found = self.pattern(args[1]).match(m.s, m.char(args[2]))
                if found is None:
                    raise NotImplementedError("mistune_blood: rule %r matches only by what came before" % self.rules.names[args[1]])
                end = self.parser.parse_method(found, state)
            else:
                raw = d[cut:].decode("utf-8", "surrogatepass")
                end = None
                if args[1]:
                    self.parser.process_text(raw, state)
                else:
                    self.parser.process_text(raw, state, parse_emphasis=False)
            self.changes(sid, args)
            args[4] = len(state.brackets)
            if state.brackets:
                self.wait = pack_brackets(state, m, self.base if sid == 1 else 0) + self.wait
                args[1] = len(self.wait)
            args[2], args[3] = bool(state.in_link), bool(state.in_image)
            return m.byte(end) + 1 if end else 0
        if op == 14:
            self.data = C.cast(args[5], _obj).value
            return 0
        if op == 15:
            n = args[0] * 8
            self.quote = (
                d[n:].decode("utf-8", "surrogatepass"),
                {int.from_bytes(d[i : i + 8], "little") for i in range(0, n, 8)},
            )
            return 0
        raise RuntimeError("mistune_blood: unknown request")

    def add(self, state, m):
        self.states.append(state)
        self.maps.append(m)
        self.keep(len(self.states) - 1, state.tokens)
        return len(self.states) - 1

    def env(self, sid):
        return self.states[sid].env

    def pattern(self, number):
        p = self.regex.get(number)
        if p is None:
            name = self.rules.names[number]
            p = self.regex[number] = self.parser.compile_sc([name])
        return p

    def run(self, call, *args):
        out = (_u64 * 512)()
        stack = _sessions()
        stack.append(self)
        try:
            result = call(*args, _CALL, _FILL, _API, _NAPI, out, 512)
        except ValueError:
            result = None
        finally:
            stack.pop()
        if self.error is not None:
            e, self.error = self.error, None
            raise e
        check(out[0], result)
        return result, out


def check(code, result):
    """Raises what the original would have raised."""
    if code == 0:
        return
    if code == 2:
        raise IndexError("list index out of range")
    if code == 3:
        text(3, result).encode("utf-8")
    if code == 4:
        raise RecursionError("maximum recursion depth exceeded")
    if code == 5:
        raise ValueError("list.remove(x): x not in list")
    raise RuntimeError("mistune_blood: " + _trap())


def _on_call(op, args, d, n):
    s = _local.stack[-1]
    try:
        return s.answer(op, args, C.string_at(d, n) if n else b"")
    except BaseException as e:
        s.error = e
        return -1


def _on_fill(out, n):
    C.memmove(out, _local.stack[-1].wait, n)
    return 0


_call_t = C.PYFUNCTYPE(_i64, _i64, C.POINTER(_i64), _ptr, _sz)
_fill_t = C.PYFUNCTYPE(_i64, _ptr, _sz)
_call_c, _fill_c = _call_t(_on_call), _fill_t(_on_fill)
_CALL, _FILL = C.cast(_call_c, _ptr).value, C.cast(_fill_c, _ptr).value


def footnote_number(env, key):
    """Numbers a footnote when it is first used; 0 if it is not defined."""
    ref = env.get("ref_footnotes")
    if not ref or key not in ref:
        return 0
    notes = env.get("footnotes") or []
    index = env.get("footnote_indexes")
    if not index:
        index = env["footnote_indexes"] = {k: i for i, k in enumerate(notes)}
    if key not in index:
        index[key] = len(notes)
        notes.append(key)
        env["footnotes"] = notes
    return index[key] + 1


# ---- brackets ----


def set_brackets(state, d, m, base=0):
    from ._inline.links import Bracket

    out = []
    last = None
    for i in range(0, len(d), 48):
        v = [int.from_bytes(d[k : k + 8], "little") for k in range(i, i + 48, 8)]
        b = Bracket(m.char(v[0]), v[1] + base, bool(v[2]), last, bool(v[3]), bool(v[4]), v[5])
        if not b.image:
            last = b
        out.append(b)
    state.brackets = out
    state.last_link = last


def pack_brackets(state, m, base):
    out = []
    for b in state.brackets:
        out += [m.byte(b.start), b.token_index - base, bool(b.image), bool(b.active), bool(b.nested), b.child_depth]
    return b"".join([x.to_bytes(8, "little") for x in out])


# ---- entry points ----


def _limits(a, b):
    return (_u64 * 3)(min(a, _LIMIT), min(b, _LIMIT), _SEED)


_PLAIN_ENV = {"ref_links": {}}


def parse_block(block, state, rules=None, rule=None, extra=0):
    """Parses a block state with a list of rules, or runs one rule: (its name, match)."""
    data, r = block_rules(block, block.rules if rules is None else rules)
    check_state(block)
    env = state.env
    own = not rule and not r.how and not r.python and not any(
        k in env for k in ("ref_abbrs", "ref_footnotes")
    ) and env.get("ref_links") == {}
    tokens = state.tokens
    base = max(len(tokens) - 3, 0)
    s = Session(block, r, state, True, base)
    s.maps[1] = m = Map(state.src)
    first = s.pack(tokens[base:])
    s.keep(1, tokens)
    lazy = sorted(m.byte(x) for x in state.lazy_line_starts)
    spans = [0] * 9
    if rule:
        name, found = rule
        spans = [200 if name == "quote" else BLOCK_RULES[name][0]]
        if found is not None:
            spans += [m.byte(found.start()), m.byte(found.end())]
            for g in BLOCK_GROUPS.get(name, ()):
                a, b = found.span(g) if g in found.re.groupindex else (-1, -1)
                spans += (_NONE, _NONE) if a < 0 else (m.byte(a), m.byte(b))
        spans += [_NONE] * (9 - len(spans))
    args = [m.byte(state.cursor), state.depth(), len(lazy), len(first)] + spans + lazy
    opts = r.bits | extra | (0 if own else ENV)
    data += b"\0"  # no inline rules
    how = bytes(r.how)
    src = first + m.b
    _, out = s.run(
        _block, src, len(src), data, len(data), how, len(how), opts, _limits(block.max_nested_level, 1), 3,
        (_u64 * len(args))(*args), len(args),
    )
    state.cursor = m.char(out[1])
    if own and s.data:
        got = s.data
        env["ref_links"].update(got.pop("ref_links"))
        env.update(got)
    if rule and rule[0] == "quote":
        return s.quote[0], (m.char(out[2] - 1) if out[2] else None), s.quote[1]
    return m.char(out[2] - 1) if out[2] else None


#: the groups a rule's function reads
BLOCK_GROUPS = {
    "fenced_code": ("fenced_1", "fenced_2", "fenced_3"),
    "atx_heading": ("atx_1", "atx_2"),
    "setex_heading": ("setext_1",),
    "ref_link": ("reflink_1",),
    "block_quote": ("quote_1",),
    "list": ("list_1", "list_2", "list_3"),
    "ref_footnote": ("footnote_key", "footnote_text"),
    "ref_abbr": ("abbr_key", "abbr_text"),
}


def _abbreviations(env):
    """The abbreviations as they were when one was first looked for."""
    ref = env.get("ref_abbrs")
    if not ref:
        return []
    if not env.get("abbrs_re"):
        keys = sorted(ref, key=len, reverse=True)
        env["abbrs_re"] = re.compile("|".join(re.escape(k) for k in keys))
        env["__abbr_keys__"] = list(ref)
    keys = env.get("__abbr_keys__")
    if keys is None:
        raise NotImplementedError("mistune_blood: env['abbrs_re'] cannot be set from outside")
    return [(utf8(k), utf8(ref[k])) for k in keys if k in ref]


def _process_text_kind(inline):
    """0 for the parser's own process_text, ABBR for that of the plugin, PTEXT for another."""
    f = inline.__dict__.get("process_text")
    f = type(inline).process_text if f is None else getattr(f, "__func__", None)
    kind = PROCESS_TEXT.get(f, PTEXT)
    # The plugin's version hands its pieces on to that of the class.
    return kind if PROCESS_TEXT.get(type(inline).process_text) == 0 or kind == PTEXT else PTEXT


def parse_inline(inline, env, texts=None, state=None, rule=None):
    """Parses texts into lists of tokens, or a state, or runs one rule: (its name, match)."""
    data, r, chars = inline_rules(inline, STARTS)
    check_state(inline)
    kind = _process_text_kind(inline)
    opts = r.bits | kind | (LINKED if env.get("ref_links") else 0) | (SLOW if chars is None else 0)
    abbrs = _abbreviations(env) if kind == ABBR else []
    s = Session(inline, r, state if state is not None else _EnvOnly(env), False)
    head, brackets, how = b"", [], bytes(r.how)
    args = [0] * 12
    if state is not None:
        m = s.maps[1] = Map(state.src)
        data_texts = [m.b]
        tokens = state.tokens
        base = 0
        if rule and rule[0] != "finish":
            base = min([b.token_index for b in state.brackets] + [max(len(tokens) - 1, 0)])
        s.base = base
        head = s.pack(tokens[base:])
        s.keep(1, tokens)
        for b in state.brackets:
            brackets += [m.byte(b.start), b.token_index - base, b.image, b.active, b.nested, b.child_depth]
        args[:6] = [1, state.depth, bool(state.in_link), bool(state.in_image), len(state.brackets), len(head)]
        if rule:
            name, found = rule
            args[6] = 255 if name == "finish" else INLINE_RULES[name][0]
            if found is not None:
                a, b = found.span()
                for g in INLINE_GROUPS.get(name, ()):
                    if g in found.re.groupindex and found.group(g) is not None:
                        a, b = found.span(g)
                        if g == "display_math_text":
                            args[6] = 21
                args[7:10] = m.byte(found.start()), m.byte(found.end()), m.byte(a)
                args[11] = m.byte(b)
    else:
        data_texts = [utf8(t) for t in texts]
        args[11] = len(data_texts)
    args[10] = len(abbrs)
    lens = [len(x) for kv in abbrs for x in kv] + [len(t) for t in data_texts]
    args += brackets + lens
    src = b"".join([head] + [x for kv in abbrs for x in kv] + data_texts)
    trig = chars or b""
    data = b"\0" * 9 + data  # no block rules
    result, out = s.run(
        _inline, src, len(src), data, len(data), how, len(how), trig, len(trig), opts,
        _limits(1, inline.max_nested_level), 3, (_u64 * len(args))(*args), len(args),
    )
    if state is None:
        return _resolve(result, s.objs, True) if s.objs else result
    if rule and rule[0] == "finish":
        return None
    state.in_link, state.in_image = bool(out[2]), bool(out[3])
    if rule:
        n = out[4]
        d = b"".join(out[5 + i].to_bytes(8, "little") for i in range(min(n, 84) * 6))
        set_brackets(state, d, m, base)
        if n > 84:
            raise NotImplementedError("mistune_blood: too many open brackets for a rule called by hand")
        return m.char(out[1] - 1) if out[1] else None
    return None


INLINE_GROUPS = {
    "footnote": ("footnote_key",),
    "inline_math": ("display_math_text", "backtick_math_text", "math_text"),
}


class _EnvOnly:
    def __init__(self, env):
        self.env = env
        self.tokens = []


STATE_METHODS = {}


def check_state(parser):
    """The library keeps states itself, so it could not honour other ways to add tokens."""
    cls = parser.state_cls
    base = STATE_METHODS.get(cls)
    if base is not None:
        return
    for owner, names in list(STATE_METHODS.items()):
        if issubclass(cls, owner):
            for n in names:
                if getattr(cls, n) is not getattr(owner, n):
                    raise NotImplementedError("mistune_blood: state_cls may not override %s()" % n)
            STATE_METHODS[cls] = names
            return
    raise NotImplementedError("mistune_blood: state_cls must derive from the parser's own")


def document(s, plan, mode):
    b = s.encode("utf-8", "surrogatepass")
    data, opts, limits = plan
    out = (_u64 * 1)()
    try:
        r = _markdown(b, len(b), data, len(data), opts, limits, 3, mode, _API, _NAPI, out, 1)
    except ValueError:
        r = None
    if out[0]:
        check(out[0], r)
    return r
