#!/usr/bin/env python3
"""H01 (fFormat): Lossless Persistent Red-Green CST on GNU Emacs 32 emacs/lisp/*.el.

Design-deciding PoC verifying whether a single immutable, position-free,
trivia-interned Green-Red CST can power fFormat + fLSP + fRefactor:
  1. Byte-exact round-trip render(parse(raw_bytes)) == raw_bytes across all .el files.
  2. Throughput (LOC/sec), peak RSS (VmHWM / ru_maxrss), and interning sharing ratio.
  3. Error recovery on 10 large (>2,000 line) files with unclosed paren, unclosed
     string, and stray close-paren injected in the middle.
  4. Persistent multi-file tree with 1,000 sequential S-expr structural mutations
     (slurp, barf, raise, wrap, rename-node), atomic rollback to rev 0, zero-noise
     3-line range format on a >=5,000-line file, and 1 MiB single-line stress test.
  5. Mandatory --planted-bad negative control that intentionally drops trivia during
     render and verifies the round-trip checker catches it and exits non-zero (1).
"""

from __future__ import annotations

import argparse
import difflib
from enum import IntEnum
import json
import os
from pathlib import Path
import re
import resource
import sys
import time
import tracemalloc
from typing import Dict, Iterator, List, Optional, Sequence, Tuple, Union


class SyntaxKind(IntEnum):
    # Trivia tokens
    WHITESPACE = 1
    NEWLINE = 2
    COMMENT = 3

    # Delimiter & prefix tokens
    LPAREN = 10
    RPAREN = 11
    LBRACKET = 12
    RBRACKET = 13
    DOT = 14
    QUOTE = 15
    BACKQUOTE = 16
    COMMA = 17
    COMMA_AT = 18
    HASH_QUOTE = 19
    HASH_COLON = 20
    HASH_DOT = 21
    HASH_DOLLAR = 22
    HASH_REF = 23
    HASH_DEF = 24
    HASH_LIST_OPEN = 25
    HASH_STRUCT_OPEN = 26
    HASH_BYTECODE_OPEN = 27
    HASH_BOOLVEC_PREFIX = 28
    HASH_CHARTABLE_OPEN = 29
    HASH_SKIP = 30
    HASH_HASH = 31
    HASH_BANG = 32

    # Atom tokens
    NUMBER = 40
    SYMBOL = 41
    STRING = 42
    CHAR = 43
    ERROR_TOKEN = 44

    # Composite nodes
    ROOT = 100
    LIST = 101
    VECTOR = 102
    HASH_LIST = 103
    HASH_STRUCT = 104
    HASH_BYTECODE = 105
    HASH_CHARTABLE = 106
    BOOL_VECTOR = 107
    QUOTE_EXPR = 108
    BACKQUOTE_EXPR = 109
    UNQUOTE_EXPR = 110
    UNQUOTE_SPLICING_EXPR = 111
    FUNCTION_QUOTE_EXPR = 112
    UNINTERNED_SYM_EXPR = 113
    READ_EVAL_EXPR = 114
    HASH_DEF_EXPR = 115
    ERROR = 199


TRIVIA_KINDS = frozenset(
    (
        SyntaxKind.WHITESPACE,
        SyntaxKind.NEWLINE,
        SyntaxKind.COMMENT,
        SyntaxKind.HASH_BANG,
    )
)

# Precompiled byte-level regexes (mutually exclusive branches -> O(n), no backtracking).
RE_WS = re.compile(rb"[ \t\f\v]+")
RE_NEWLINE = re.compile(rb"\r\n|\n|\r")
RE_COMMENT = re.compile(rb";[^\r\n]*")
RE_STRING = re.compile(rb'"(?:[^"\\]|\\.)*"', re.DOTALL)
RE_SYMBOL = re.compile(rb'(?:[^ \t\n\r\f\v()\[\]";\'`,\\]|\\.)+', re.DOTALL)
RE_DECIMAL_NUM = re.compile(
    rb"^[+-]?(?:[0-9]+(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?|\.[0-9]+(?:[eE][+-]?[0-9]+)?)$"
)
RE_DIGITS = re.compile(rb"[0-9]+")
RE_RADIX_TAIL = re.compile(rb"[+-]?[0-9a-zA-Z_]+")
RE_HEX_DIGITS = re.compile(rb"[0-9a-fA-F]+")
RE_OCT_DIGITS = re.compile(rb"[0-7]+")
RE_HASH_BANG = re.compile(rb"#![^\r\n]*")
RE_TOPLEVEL_DEF_LINE = re.compile(
    rb"\r?\n\((?:defun|defmacro|defsubst|cl-defun|cl-defmacro|cl-defsubst|"
    rb"defvar|defvar-local|defcustom|defconst|defface|defgroup|"
    rb"define-minor-mode|define-derived-mode|provide|require)(?:[ \t\r\n()\[\]]|$)"
)
RE_RECOVERY_DEF_HEAD = re.compile(
    rb"^\((?:defun|defmacro|defsubst|cl-defun|cl-defmacro|cl-defsubst|"
    rb"defvar|defvar-local|defcustom|defconst|defface|defgroup|"
    rb"define-minor-mode|define-derived-mode|provide|require)(?:[ \t\r\n()\[\]]|$)"
)

SINGLE_BYTE_DELIMS: Dict[int, SyntaxKind] = {
    0x28: SyntaxKind.LPAREN,     # (
    0x29: SyntaxKind.RPAREN,     # )
    0x5B: SyntaxKind.LBRACKET,   # [
    0x5D: SyntaxKind.RBRACKET,   # ]
    0x27: SyntaxKind.QUOTE,      # '
    0x60: SyntaxKind.BACKQUOTE,  # `
}

CHAR_MODIFIER_PREFIXES: Tuple[bytes, ...] = (
    b"\\C-",
    b"\\M-",
    b"\\S-",
    b"\\s-",
    b"\\H-",
    b"\\A-",
)

PREFIX_NODE_KIND: Dict[SyntaxKind, SyntaxKind] = {
    SyntaxKind.QUOTE: SyntaxKind.QUOTE_EXPR,
    SyntaxKind.BACKQUOTE: SyntaxKind.BACKQUOTE_EXPR,
    SyntaxKind.COMMA: SyntaxKind.UNQUOTE_EXPR,
    SyntaxKind.COMMA_AT: SyntaxKind.UNQUOTE_SPLICING_EXPR,
    SyntaxKind.HASH_QUOTE: SyntaxKind.FUNCTION_QUOTE_EXPR,
    SyntaxKind.HASH_COLON: SyntaxKind.UNINTERNED_SYM_EXPR,
    SyntaxKind.HASH_DOT: SyntaxKind.READ_EVAL_EXPR,
    SyntaxKind.HASH_DEF: SyntaxKind.HASH_DEF_EXPR,
}

OPEN_CLOSE_MAP: Dict[SyntaxKind, Tuple[SyntaxKind, SyntaxKind]] = {
    SyntaxKind.LPAREN: (SyntaxKind.LIST, SyntaxKind.RPAREN),
    SyntaxKind.LBRACKET: (SyntaxKind.VECTOR, SyntaxKind.RBRACKET),
    SyntaxKind.HASH_LIST_OPEN: (SyntaxKind.HASH_LIST, SyntaxKind.RPAREN),
    SyntaxKind.HASH_STRUCT_OPEN: (SyntaxKind.HASH_STRUCT, SyntaxKind.RPAREN),
    SyntaxKind.HASH_BYTECODE_OPEN: (SyntaxKind.HASH_BYTECODE, SyntaxKind.RBRACKET),
    SyntaxKind.HASH_CHARTABLE_OPEN: (SyntaxKind.HASH_CHARTABLE, SyntaxKind.RBRACKET),
}

CLOSE_KINDS = frozenset((SyntaxKind.RPAREN, SyntaxKind.RBRACKET))

DEFUN_HEADS = frozenset((b"defun",))
INDENT_SPECIAL_FORMS: Dict[bytes, int] = {
    b"defun": 2,
    b"defmacro": 2,
    b"defsubst": 2,
    b"cl-defun": 2,
    b"cl-defmacro": 2,
    b"cl-defsubst": 2,
    b"defmethod": 2,
    b"cl-defmethod": 2,
    b"let": 1,
    b"let*": 1,
    b"if": 2,
    b"when": 1,
    b"unless": 1,
    b"while": 1,
    b"dolist": 1,
    b"dotimes": 1,
    b"lambda": 1,
    b"progn": 0,
    b"prog1": 1,
    b"prog2": 2,
    b"cond": 0,
    b"pcase": 1,
    b"save-excursion": 0,
    b"save-restriction": 0,
    b"save-match-data": 0,
    b"with-temp-buffer": 0,
    b"with-current-buffer": 1,
    b"unwind-protect": 1,
    b"condition-case": 2,
    b"catch": 1,
    b"defvar": 1,
    b"defcustom": 2,
}

MAX_INTERN_LEN = 64


# ---------------------------------------------------------------------------
# Immutable position-free Green tree + interning pool
# ---------------------------------------------------------------------------


class GreenToken:
    """Immutable, position-free leaf token holding raw bytes."""

    __slots__ = ("kind", "text")

    def __init__(self, kind: int, text: bytes) -> None:
        self.kind = kind
        self.text = text

    @property
    def byte_len(self) -> int:
        return len(self.text)

    @property
    def is_trivia(self) -> bool:
        return self.kind in TRIVIA_KINDS

    def __repr__(self) -> str:
        return f"GreenToken({SyntaxKind(self.kind).name}, {self.text!r})"


class GreenNode:
    """Immutable, position-free composite CST node with relative byte width."""

    __slots__ = ("kind", "children", "byte_len")

    def __init__(self, kind: int, children: Tuple[GreenElement, ...]) -> None:
        self.kind = kind
        self.children = children
        total = 0
        for child in children:
            total += child.byte_len
        self.byte_len = total

    @property
    def is_trivia(self) -> bool:
        return False

    def __repr__(self) -> str:
        return (
            f"GreenNode({SyntaxKind(self.kind).name}, "
            f"children={len(self.children)}, byte_len={self.byte_len})"
        )


GreenElement = Union[GreenToken, GreenNode]


class GreenInterner:
    """Interns trivia, punctuation, and short tokens to measure structural sharing."""

    __slots__ = ("_tokens", "requests", "hits", "misses", "skipped_large", "_max_len")

    def __init__(self, max_len: int = MAX_INTERN_LEN) -> None:
        self._tokens: Dict[Tuple[int, bytes], GreenToken] = {}
        self.requests = 0
        self.hits = 0
        self.misses = 0
        self.skipped_large = 0
        self._max_len = max_len

    def token(self, kind: int, text: bytes) -> GreenToken:
        self.requests += 1
        if len(text) > self._max_len:
            self.skipped_large += 1
            return GreenToken(kind, text)
        key = (kind, text)
        tok = self._tokens.get(key)
        if tok is not None:
            self.hits += 1
            return tok
        self.misses += 1
        tok = GreenToken(kind, text)
        self._tokens[key] = tok
        return tok

    @property
    def unique_tokens(self) -> int:
        return len(self._tokens)

    @property
    def sharing_ratio(self) -> float:
        if self.requests == 0:
            return 0.0
        return self.hits / self.requests


# ---------------------------------------------------------------------------
# Lightweight lazy Red cursor (no full Red allocation during parse)
# ---------------------------------------------------------------------------


class RedNode:
    """Lightweight ephemeral cursor supplying absolute byte offsets on demand."""

    __slots__ = ("green", "offset", "parent")

    def __init__(
        self,
        green: GreenElement,
        offset: int = 0,
        parent: Optional["RedNode"] = None,
    ) -> None:
        self.green = green
        self.offset = offset
        self.parent = parent

    @property
    def kind(self) -> int:
        return self.green.kind

    @property
    def byte_len(self) -> int:
        return self.green.byte_len

    @property
    def span(self) -> Tuple[int, int]:
        return (self.offset, self.offset + self.green.byte_len)

    def children(self) -> Iterator["RedNode"]:
        green = self.green
        if isinstance(green, GreenToken):
            return
        cur = self.offset
        for child in green.children:
            yield RedNode(child, cur, self)
            cur += child.byte_len


def render_green(root: GreenElement, drop_trivia: bool = False) -> bytes:
    """Iterative byte-exact render of a Green tree (zero recursion limit risk)."""
    out: List[bytes] = []
    stack: List[GreenElement] = [root]
    append = out.append
    pop = stack.pop
    extend = stack.extend
    while stack:
        elem = pop()
        if isinstance(elem, GreenToken):
            if drop_trivia and elem.kind in TRIVIA_KINDS:
                continue
            append(elem.text)
        else:
            children = elem.children
            if children:
                extend(reversed(children))
    return b"".join(out)


def render_viewport(root: GreenNode, vp_start: int, vp_end: int) -> bytes:
    """Render only bytes intersecting [vp_start, vp_end] via Red offset pruning."""
    out: List[bytes] = []
    stack: List[Tuple[GreenElement, int]] = [(root, 0)]
    while stack:
        elem, off = stack.pop()
        end = off + elem.byte_len
        if end <= vp_start or off >= vp_end:
            continue
        if isinstance(elem, GreenToken):
            s = vp_start - off if vp_start > off else 0
            e = vp_end - off if vp_end < end else elem.byte_len
            out.append(elem.text[s:e])
        else:
            children = elem.children
            if children:
                # Push in reverse order while tracking exact relative offsets.
                cur = end
                for child in reversed(children):
                    cur -= child.byte_len
                    if cur + child.byte_len > vp_start and cur < vp_end:
                        stack.append((child, cur))
    return b"".join(out)


# ---------------------------------------------------------------------------
# Byte-exact Emacs Lisp Lexer
# ---------------------------------------------------------------------------


def _utf8_step(data: bytes, pos: int, n: int) -> int:
    """Advance past one valid UTF-8 sequence or one raw byte."""
    b = data[pos]
    if b < 0x80:
        return pos + 1
    if 0xC2 <= b <= 0xDF and pos + 1 < n and (data[pos + 1] & 0xC0) == 0x80:
        return pos + 2
    if (
        0xE0 <= b <= 0xEF
        and pos + 2 < n
        and (data[pos + 1] & 0xC0) == 0x80
        and (data[pos + 2] & 0xC0) == 0x80
    ):
        return pos + 3
    if (
        0xF0 <= b <= 0xF4
        and pos + 3 < n
        and (data[pos + 1] & 0xC0) == 0x80
        and (data[pos + 2] & 0xC0) == 0x80
        and (data[pos + 3] & 0xC0) == 0x80
    ):
        return pos + 4
    return pos + 1


def _lex_char_literal(data: bytes, start: int, n: int) -> Tuple[int, int]:
    """Scan an Emacs Lisp ?... character literal. Returns (kind, end_pos)."""
    pos = start + 1
    if pos >= n:
        return (SyntaxKind.ERROR_TOKEN, n)

    # Consume modifier chains such as \C-, \M-, \S-, \s-, \H-, \A-, \^
    while pos < n:
        matched_mod = False
        if data[pos] == 0x5C:  # backslash
            for pref in CHAR_MODIFIER_PREFIXES:
                plen = len(pref)
                if data.startswith(pref, pos) and pos + plen < n:
                    pos += plen
                    matched_mod = True
                    break
            if matched_mod:
                continue
            if pos + 2 < n and data[pos + 1] == 0x5E:  # \^
                pos += 2
                continue
        break

    if pos >= n:
        return (SyntaxKind.ERROR_TOKEN, pos)

    if data[pos] == 0x5C:  # backslash escape
        pos += 1
        if pos >= n:
            return (SyntaxKind.ERROR_TOKEN, pos)
        esc = data[pos]
        if esc == 0x4E and pos + 1 < n and data[pos + 1] == 0x7B:  # \N{...}
            close = data.find(b"}", pos + 2)
            nl = data.find(b"\n", pos + 2)
            if close != -1 and (nl == -1 or close < nl):
                return (SyntaxKind.CHAR, close + 1)
            if nl != -1:
                return (SyntaxKind.ERROR_TOKEN, nl)
            return (SyntaxKind.ERROR_TOKEN, n)
        if esc == 0x78:  # \xHH...
            m = RE_HEX_DIGITS.match(data, pos + 1)
            if m:
                return (SyntaxKind.CHAR, m.end())
            return (SyntaxKind.CHAR, pos + 1)
        if esc == 0x75:  # \uHHHH
            m = RE_HEX_DIGITS.match(data, pos + 1)
            if m:
                return (SyntaxKind.CHAR, min(m.end(), pos + 5))
            return (SyntaxKind.CHAR, pos + 1)
        if esc == 0x55:  # \UHHHHHHHH
            m = RE_HEX_DIGITS.match(data, pos + 1)
            if m:
                return (SyntaxKind.CHAR, min(m.end(), pos + 9))
            return (SyntaxKind.CHAR, pos + 1)
        if 0x30 <= esc <= 0x37:  # octal \0..\7
            m = RE_OCT_DIGITS.match(data, pos)
            if m:
                return (SyntaxKind.CHAR, m.end())
            return (SyntaxKind.CHAR, pos + 1)
        return (SyntaxKind.CHAR, _utf8_step(data, pos, n))

    return (SyntaxKind.CHAR, _utf8_step(data, pos, n))


def _lex_hash(data: bytes, pos: int, n: int) -> Tuple[int, int]:
    """Scan Emacs Lisp # reader macros. Returns (kind, end_pos)."""
    if pos + 1 >= n:
        return (SyntaxKind.ERROR_TOKEN, n)
    b1 = data[pos + 1]
    if b1 == 0x27:  # #'
        return (SyntaxKind.HASH_QUOTE, pos + 2)
    if b1 == 0x28:  # #(
        return (SyntaxKind.HASH_LIST_OPEN, pos + 2)
    if b1 == 0x5B:  # #[
        return (SyntaxKind.HASH_BYTECODE_OPEN, pos + 2)
    if b1 == 0x3A:  # #:
        return (SyntaxKind.HASH_COLON, pos + 2)
    if b1 == 0x2E:  # #.
        return (SyntaxKind.HASH_DOT, pos + 2)
    if b1 == 0x24:  # #$
        return (SyntaxKind.HASH_DOLLAR, pos + 2)
    if b1 == 0x26:  # #&
        return (SyntaxKind.HASH_BOOLVEC_PREFIX, pos + 2)
    if b1 == 0x23:  # ##
        return (SyntaxKind.HASH_HASH, pos + 2)
    if b1 == 0x73 and pos + 2 < n and data[pos + 2] == 0x28:  # #s(
        return (SyntaxKind.HASH_STRUCT_OPEN, pos + 3)
    if b1 == 0x5E:  # #^[ or #^^[
        if pos + 2 < n and data[pos + 2] == 0x5B:
            return (SyntaxKind.HASH_CHARTABLE_OPEN, pos + 3)
        if pos + 3 < n and data[pos + 2] == 0x5E and data[pos + 3] == 0x5B:
            return (SyntaxKind.HASH_CHARTABLE_OPEN, pos + 4)
        return (SyntaxKind.ERROR_TOKEN, pos + 2)
    if b1 == 0x21:  # #!
        m = RE_HASH_BANG.match(data, pos)
        return (SyntaxKind.HASH_BANG, m.end() if m else pos + 2)
    if b1 == 0x40:  # #@N skip macro
        m = RE_DIGITS.match(data, pos + 2)
        if m:
            digits = m.group(0)
            after = m.end()
            if digits == b"00":
                return (SyntaxKind.HASH_SKIP, n)
            skip_len = int(digits)
            end = after + skip_len
            if end > n:
                return (SyntaxKind.ERROR_TOKEN, n)
            return (SyntaxKind.HASH_SKIP, end)
        return (SyntaxKind.ERROR_TOKEN, pos + 2)
    if b1 in (0x78, 0x58, 0x6F, 0x4F, 0x62, 0x42):  # #x #o #b
        m = RE_RADIX_TAIL.match(data, pos + 2)
        if m:
            return (SyntaxKind.NUMBER, m.end())
        return (SyntaxKind.ERROR_TOKEN, pos + 2)
    if 0x30 <= b1 <= 0x39:  # #1=, #1#, #16rFF
        m = RE_DIGITS.match(data, pos + 1)
        assert m is not None
        after = m.end()
        if after < n:
            nxt = data[after]
            if nxt == 0x3D:  # =
                return (SyntaxKind.HASH_DEF, after + 1)
            if nxt == 0x23:  # #
                return (SyntaxKind.HASH_REF, after + 1)
            if nxt in (0x72, 0x52):  # r / R radix
                mt = RE_RADIX_TAIL.match(data, after + 1)
                if mt:
                    return (SyntaxKind.NUMBER, mt.end())
                return (SyntaxKind.ERROR_TOKEN, after + 1)
        # Fall back to symbol if followed by symbol chars without =/#/r
        ms = RE_SYMBOL.match(data, pos)
        return (SyntaxKind.SYMBOL, ms.end() if ms else after)

    # Unknown # sequence: emit single ERROR_TOKEN '#' so closing parens stay intact.
    return (SyntaxKind.ERROR_TOKEN, pos + 1)


def _find_line_end(data: bytes, pos: int, n: int) -> int:
    """Return index of first \\r or \\n at or after pos, or n."""
    lf = data.find(b"\n", pos)
    cr = data.find(b"\r", pos)
    if lf == -1 and cr == -1:
        return n
    if lf == -1:
        return cr
    if cr == -1:
        return lf
    return lf if lf < cr else cr


def tokenize_elisp(
    data: bytes,
    interner: GreenInterner,
    recover_strings: bool = False,
) -> Tuple[List[GreenToken], int, bool]:
    """Tokenize raw Emacs Lisp bytes losslessly.

    Returns (tokens, lex_error_count, had_unterminated_string).
    """
    tokens: List[GreenToken] = []
    append = tokens.append
    tok_intern = interner.token
    n = len(data)
    pos = 0
    lex_errors = 0
    had_unterminated_str = False

    ws_match = RE_WS.match
    nl_match = RE_NEWLINE.match
    cm_match = RE_COMMENT.match
    str_match = RE_STRING.match
    sym_match = RE_SYMBOL.match
    num_match = RE_DECIMAL_NUM.match
    def_line_search = RE_TOPLEVEL_DEF_LINE.search
    single_delims = SINGLE_BYTE_DELIMS

    while pos < n:
        b = data[pos]

        # Fast-path horizontal whitespace
        if b == 0x20 or b == 0x09 or b == 0x0C or b == 0x0B:
            m = ws_match(data, pos)
            end = m.end()
            append(tok_intern(SyntaxKind.WHITESPACE, data[pos:end]))
            pos = end
            continue

        # Fast-path newlines
        if b == 0x0A:
            append(tok_intern(SyntaxKind.NEWLINE, b"\n"))
            pos += 1
            continue
        if b == 0x0D:
            m = nl_match(data, pos)
            end = m.end()
            append(tok_intern(SyntaxKind.NEWLINE, data[pos:end]))
            pos = end
            continue

        # Fast-path single-byte delimiters and quote prefixes
        dkind = single_delims.get(b)
        if dkind is not None:
            append(tok_intern(dkind, data[pos : pos + 1]))
            pos += 1
            continue

        # Comma / comma-at
        if b == 0x2C:  # ,
            if pos + 1 < n and data[pos + 1] == 0x40:  # ,@
                append(tok_intern(SyntaxKind.COMMA_AT, b",@"))
                pos += 2
            else:
                append(tok_intern(SyntaxKind.COMMA, b","))
                pos += 1
            continue

        # Line comment
        if b == 0x3B:  # ;
            m = cm_match(data, pos)
            end = m.end()
            append(tok_intern(SyntaxKind.COMMENT, data[pos:end]))
            pos = end
            continue

        # String literal
        if b == 0x22:  # "
            m = str_match(data, pos)
            if m is None:
                had_unterminated_str = True
                lex_errors += 1
                if recover_strings:
                    end = _find_line_end(data, pos + 1, n)
                else:
                    end = n
                append(tok_intern(SyntaxKind.ERROR_TOKEN, data[pos:end]))
                pos = end
                continue
            end = m.end()
            if recover_strings:
                # If a string spans over a column-0 top-level definition, it is
                # likely an unclosed quote that paired with a later docstring.
                if def_line_search(data, pos, end) is not None:
                    had_unterminated_str = True
                    lex_errors += 1
                    cut = _find_line_end(data, pos + 1, end)
                    append(tok_intern(SyntaxKind.ERROR_TOKEN, data[pos:cut]))
                    pos = cut
                    continue
            append(tok_intern(SyntaxKind.STRING, data[pos:end]))
            pos = end
            continue

        # Character literal
        if b == 0x3F:  # ?
            ckind, end = _lex_char_literal(data, pos, n)
            if ckind == SyntaxKind.ERROR_TOKEN:
                lex_errors += 1
            append(tok_intern(ckind, data[pos:end]))
            pos = end
            continue

        # Hash reader macros
        if b == 0x23:  # #
            hkind, end = _lex_hash(data, pos, n)
            if hkind == SyntaxKind.ERROR_TOKEN:
                lex_errors += 1
            append(tok_intern(hkind, data[pos:end]))
            pos = end
            continue

        # Symbols, numbers, and standalone dotted-pair dot
        m = sym_match(data, pos)
        if m is not None:
            end = m.end()
            raw = data[pos:end]
            if raw == b".":
                append(tok_intern(SyntaxKind.DOT, b"."))
            else:
                b0 = raw[0]
                if (0x30 <= b0 <= 0x39 or b0 in (0x2B, 0x2D, 0x2E)) and num_match(raw):
                    append(tok_intern(SyntaxKind.NUMBER, raw))
                else:
                    append(tok_intern(SyntaxKind.SYMBOL, raw))
            pos = end
            continue

        # Fallback (e.g., stray trailing backslash at EOF)
        lex_errors += 1
        append(tok_intern(SyntaxKind.ERROR_TOKEN, data[pos : pos + 1]))
        pos += 1

    return (tokens, lex_errors, had_unterminated_str)


# ---------------------------------------------------------------------------
# Iterative Green-Tree Parser with Error Recovery
# ---------------------------------------------------------------------------


def _parse_tokens(
    tokens: Sequence[GreenToken],
    recover_at_def: bool = False,
) -> Tuple[GreenNode, int, bool]:
    """Build an immutable GreenNode ROOT iteratively (zero recursion limit).

    Returns (root_node, error_count, had_unclosed_at_eof).
    """
    # Stack frame: [node_kind, children_list, close_kind, need_non_trivia, seen_non_trivia]
    # close_kind >= 0 for delimiter-terminated nodes; -1 for ROOT; -2 for prefix/boolvec.
    stack: List[List[object]] = [[int(SyntaxKind.ROOT), [], -1, 0, 0]]
    errors = 0
    num_tokens = len(tokens)
    at_col0 = True
    i = 0

    def _finish_prefixes() -> None:
        while len(stack) > 1:
            top = stack[-1]
            if top[2] != -2:
                break
            if int(top[4]) < int(top[3]):
                break
            stack.pop()
            node = GreenNode(int(top[0]), tuple(top[1]))  # type: ignore[arg-type]
            parent = stack[-1]
            parent[1].append(node)  # type: ignore[attr-defined]
            if parent[2] == -2:
                parent[4] = int(parent[4]) + 1

    def _unwind_incomplete_prefixes_as_error() -> None:
        nonlocal errors
        while len(stack) > 1 and stack[-1][2] == -2:
            top = stack.pop()
            errors += 1
            err_node = GreenNode(SyntaxKind.ERROR, tuple(top[1]))  # type: ignore[arg-type]
            parent = stack[-1]
            parent[1].append(err_node)  # type: ignore[attr-defined]
            if parent[2] == -2:
                parent[4] = int(parent[4]) + 1

    def _looks_like_toplevel_def(idx: int) -> bool:
        if tokens[idx].kind != SyntaxKind.LPAREN:
            return False
        j = idx + 1
        while j < num_tokens and tokens[j].kind in TRIVIA_KINDS:
            j += 1
        if j >= num_tokens:
            return False
        head = tokens[j]
        if head.kind != SyntaxKind.SYMBOL:
            return False
        # Check combined head bytes against RE_RECOVERY_DEF_HEAD
        return RE_RECOVERY_DEF_HEAD.match(b"(" + head.text + b" ") is not None

    while i < num_tokens:
        tok = tokens[i]
        kind = tok.kind
        i += 1

        if kind in TRIVIA_KINDS:
            stack[-1][1].append(tok)  # type: ignore[attr-defined]
            if kind == SyntaxKind.NEWLINE:
                at_col0 = True
            elif kind == SyntaxKind.WHITESPACE:
                at_col0 = False
            elif kind == SyntaxKind.COMMENT or kind == SyntaxKind.HASH_BANG:
                at_col0 = False
            continue

        # Recovery mode: if an unclosed delimiter stayed open up to a column-0
        # top-level definition, close unclosed frames as ERROR so sibling defuns
        # remain intact.
        if (
            recover_at_def
            and at_col0
            and len(stack) > 1
            and kind == SyntaxKind.LPAREN
            and _looks_like_toplevel_def(i - 1)
        ):
            _unwind_incomplete_prefixes_as_error()
            while len(stack) > 1:
                top = stack.pop()
                errors += 1
                err_node = GreenNode(SyntaxKind.ERROR, tuple(top[1]))  # type: ignore[arg-type]
                stack[-1][1].append(err_node)  # type: ignore[attr-defined]

        at_col0 = False

        # Opening delimiters: (, [, #(, #s(, #[, #^[
        open_spec = OPEN_CLOSE_MAP.get(kind)  # type: ignore[arg-type]
        if open_spec is not None:
            node_kind, close_kind = open_spec
            stack.append([int(node_kind), [tok], int(close_kind), 0, 0])
            continue

        # Closing delimiters: ), ]
        if kind in CLOSE_KINDS:
            _unwind_incomplete_prefixes_as_error()
            # Search enclosing stack for matching close_kind
            match_idx = -1
            for sidx in range(len(stack) - 1, 0, -1):
                if stack[sidx][2] == kind:
                    match_idx = sidx
                    break
            if match_idx == -1:
                errors += 1
                err_node = GreenNode(SyntaxKind.ERROR, (tok,))
                parent = stack[-1]
                parent[1].append(err_node)  # type: ignore[attr-defined]
                if parent[2] == -2:
                    parent[4] = int(parent[4]) + 1
                    _finish_prefixes()
            else:
                # Close any mismatched inner containers as ERROR nodes
                while len(stack) - 1 > match_idx:
                    inner = stack.pop()
                    errors += 1
                    inner_err = GreenNode(SyntaxKind.ERROR, tuple(inner[1]))  # type: ignore[arg-type]
                    stack[-1][1].append(inner_err)  # type: ignore[attr-defined]
                frame = stack.pop()
                frame[1].append(tok)  # type: ignore[attr-defined]
                node = GreenNode(int(frame[0]), tuple(frame[1]))  # type: ignore[arg-type]
                parent = stack[-1]
                parent[1].append(node)  # type: ignore[attr-defined]
                if parent[2] == -2:
                    parent[4] = int(parent[4]) + 1
                    _finish_prefixes()
            continue

        # Prefix wrapper expressions: ', `, ,, ,@, #', #:, #., #1=
        pnode_kind = PREFIX_NODE_KIND.get(kind)  # type: ignore[arg-type]
        if pnode_kind is not None:
            stack.append([int(pnode_kind), [tok], -2, 1, 0])
            continue

        # Bool-vector literal: #& <size> <string>
        if kind == SyntaxKind.HASH_BOOLVEC_PREFIX:
            stack.append([int(SyntaxKind.BOOL_VECTOR), [tok], -2, 2, 0])
            continue

        # Error tokens from lexer
        if kind == SyntaxKind.ERROR_TOKEN:
            errors += 1
            err_node = GreenNode(SyntaxKind.ERROR, (tok,))
            parent = stack[-1]
            parent[1].append(err_node)  # type: ignore[attr-defined]
            if parent[2] == -2:
                parent[4] = int(parent[4]) + 1
                _finish_prefixes()
            continue

        # Regular leaf atom: SYMBOL, NUMBER, STRING, CHAR, DOT, HASH_REF, HASH_DOLLAR, HASH_HASH, HASH_SKIP
        top = stack[-1]
        top[1].append(tok)  # type: ignore[attr-defined]
        if top[2] == -2:
            top[4] = int(top[4]) + 1
            _finish_prefixes()

    had_unclosed = len(stack) > 1
    _unwind_incomplete_prefixes_as_error()
    while len(stack) > 1:
        top = stack.pop()
        errors += 1
        err_node = GreenNode(SyntaxKind.ERROR, tuple(top[1]))  # type: ignore[arg-type]
        stack[-1][1].append(err_node)  # type: ignore[attr-defined]

    root = GreenNode(SyntaxKind.ROOT, tuple(stack[0][1]))  # type: ignore[arg-type]
    return (root, errors, had_unclosed)


def parse_elisp(
    data: bytes,
    interner: Optional[GreenInterner] = None,
    allow_recovery: bool = True,
) -> Tuple[GreenNode, int, GreenInterner]:
    """Parse raw Emacs Lisp bytes into an immutable lossless GreenNode ROOT.

    Returns (root, total_error_count, interner).
    """
    if interner is None:
        interner = GreenInterner()
    tokens, lex_errors, had_unterm_str = tokenize_elisp(
        data, interner, recover_strings=False
    )
    root, parse_errors, had_unclosed = _parse_tokens(tokens, recover_at_def=False)
    total_errors = lex_errors + parse_errors

    if allow_recovery and (had_unterm_str or had_unclosed):
        rec_tokens, rec_lex_err, _ = tokenize_elisp(
            data, interner, recover_strings=True
        )
        rec_root, rec_parse_err, _ = _parse_tokens(rec_tokens, recover_at_def=True)
        # Prefer recovered tree whenever it preserves at least as many intact defuns.
        if count_intact_top_level_defuns(rec_root) >= count_intact_top_level_defuns(root):
            return (rec_root, rec_lex_err + rec_parse_err, interner)

    return (root, total_errors, interner)


def count_green_nodes(root: GreenNode) -> int:
    """Iteratively count composite GreenNodes in a tree."""
    count = 0
    stack: List[GreenNode] = [root]
    while stack:
        node = stack.pop()
        count += 1
        for child in node.children:
            if isinstance(child, GreenNode):
                stack.append(child)
    return count


def count_intact_top_level_defuns(root: GreenNode) -> int:
    """Count intact top-level (defun ...) LIST nodes (not ERROR)."""
    count = 0
    for child in root.children:
        if not isinstance(child, GreenNode) or child.kind != SyntaxKind.LIST:
            continue
        kids = child.children
        if len(kids) < 2:
            continue
        if (
            not isinstance(kids[0], GreenToken)
            or kids[0].kind != SyntaxKind.LPAREN
            or not isinstance(kids[-1], GreenToken)
            or kids[-1].kind != SyntaxKind.RPAREN
        ):
            continue
        for k in kids[1:-1]:
            if isinstance(k, GreenToken) and k.kind in TRIVIA_KINDS:
                continue
            if isinstance(k, GreenToken) and k.kind == SyntaxKind.SYMBOL and k.text in DEFUN_HEADS:
                count += 1
            break
    return count


def has_error_node(root: GreenNode) -> bool:
    """Return True if any ERROR composite node exists in the tree."""
    stack: List[GreenNode] = [root]
    while stack:
        node = stack.pop()
        if node.kind == SyntaxKind.ERROR:
            return True
        for child in node.children:
            if isinstance(child, GreenNode):
                stack.append(child)
    return False


# ---------------------------------------------------------------------------
# Persistent Tree Path-Copy & Structural S-expr Mutations
# ---------------------------------------------------------------------------


def replace_child_at(
    node: GreenNode, idx: int, new_children_slice: Tuple[GreenElement, ...]
) -> GreenNode:
    """Replace children[idx] with zero or more elements, returning a new GreenNode."""
    kids = node.children
    return GreenNode(node.kind, kids[:idx] + new_children_slice + kids[idx + 1 :])


def replace_at_path(
    root: GreenNode, path: Sequence[int], replacement: GreenElement
) -> GreenNode:
    """Path-copying immutable replacement along an index spine."""
    if not path:
        if isinstance(replacement, GreenNode):
            return replacement
        return GreenNode(root.kind, (replacement,))
    parents: List[Tuple[GreenNode, int]] = []
    cur: GreenNode = root
    for idx in path[:-1]:
        parents.append((cur, idx))
        nxt = cur.children[idx]
        assert isinstance(nxt, GreenNode)
        cur = nxt
    leaf_idx = path[-1]
    updated: GreenElement = replace_child_at(cur, leaf_idx, (replacement,))
    for parent, idx in reversed(parents):
        updated = replace_child_at(parent, idx, (updated,))
    assert isinstance(updated, GreenNode)
    return updated


def _next_non_trivia_idx(kids: Tuple[GreenElement, ...], start: int) -> int:
    n = len(kids)
    j = start
    while j < n:
        el = kids[j]
        if isinstance(el, GreenToken) and el.kind in TRIVIA_KINDS:
            j += 1
            continue
        return j
    return -1


def _prev_non_trivia_idx(kids: Tuple[GreenElement, ...], start: int) -> int:
    j = start
    while j >= 0:
        el = kids[j]
        if isinstance(el, GreenToken) and el.kind in TRIVIA_KINDS:
            j -= 1
            continue
        return j
    return -1


def _is_delimited_list(el: GreenElement) -> bool:
    return (
        isinstance(el, GreenNode)
        and el.kind == SyntaxKind.LIST
        and len(el.children) >= 2
        and isinstance(el.children[0], GreenToken)
        and el.children[0].kind == SyntaxKind.LPAREN
        and isinstance(el.children[-1], GreenToken)
        and el.children[-1].kind == SyntaxKind.RPAREN
    )


def apply_structural_edit(
    root: GreenNode, op: str, interner: GreenInterner, step: int
) -> Tuple[GreenNode, str]:
    """Apply one structural S-expr edit (slurp|barf|raise|wrap|rename_node) persistently.

    Falls back cleanly to wrap/rename if the selected form lacks a valid operand for
    slurp/barf/raise so every iteration performs a real non-no-op mutation.
    """
    kids = root.children
    n_kids = len(kids)
    if n_kids == 0:
        return (root, "noop")

    # Find candidate top-level non-trivia indices.
    candidates: List[int] = [
        idx
        for idx, el in enumerate(kids)
        if not (isinstance(el, GreenToken) and el.kind in TRIVIA_KINDS)
    ]
    if not candidates:
        return (root, "noop")

    pos_idx = candidates[step % len(candidates)]
    target = kids[pos_idx]

    if op == "slurp":
        if _is_delimited_list(target):
            nxt = _next_non_trivia_idx(kids, pos_idx + 1)
            if nxt != -1:
                assert isinstance(target, GreenNode)
                between = kids[pos_idx + 1 : nxt]
                pulled = kids[nxt]
                space = interner.token(SyntaxKind.WHITESPACE, b" ")
                new_list = GreenNode(
                    SyntaxKind.LIST,
                    target.children[:-1] + (space,) + between + (pulled, target.children[-1]),
                )
                return (
                    GreenNode(root.kind, kids[:pos_idx] + (new_list,) + kids[nxt + 1 :]),
                    "slurp",
                )
        op = "wrap"

    if op == "barf":
        if _is_delimited_list(target):
            assert isinstance(target, GreenNode)
            inner_last = _prev_non_trivia_idx(target.children, len(target.children) - 2)
            if inner_last > 0:
                first_inner = _next_non_trivia_idx(target.children, 1)
                if first_inner != -1 and first_inner < inner_last:
                    pushed = target.children[inner_last]
                    trailing_trivia = target.children[inner_last + 1 : -1]
                    new_list = GreenNode(
                        SyntaxKind.LIST,
                        target.children[:inner_last] + (target.children[-1],),
                    )
                    space = interner.token(SyntaxKind.WHITESPACE, b" ")
                    return (
                        GreenNode(
                            root.kind,
                            kids[:pos_idx]
                            + (new_list, space)
                            + trailing_trivia
                            + (pushed,)
                            + kids[pos_idx + 1 :],
                        ),
                        "barf",
                    )
        op = "wrap"

    if op == "raise":
        if _is_delimited_list(target):
            assert isinstance(target, GreenNode)
            first_inner = _next_non_trivia_idx(target.children, 1)
            if first_inner != -1 and first_inner < len(target.children) - 1:
                raised = target.children[first_inner]
                return (
                    GreenNode(root.kind, kids[:pos_idx] + (raised,) + kids[pos_idx + 1 :]),
                    "raise",
                )
        op = "wrap"

    if op == "rename_node":
        if isinstance(target, GreenNode):
            for cidx, cel in enumerate(target.children):
                if isinstance(cel, GreenToken) and cel.kind == SyntaxKind.SYMBOL:
                    renamed = interner.token(
                        SyntaxKind.SYMBOL, cel.text + f"-r{step}".encode("ascii")
                    )
                    return (replace_at_path(root, (pos_idx, cidx), renamed), "rename_node")
        if isinstance(target, GreenToken) and target.kind == SyntaxKind.SYMBOL:
            renamed = interner.token(
                SyntaxKind.SYMBOL, target.text + f"-r{step}".encode("ascii")
            )
            return (replace_child_at(root, pos_idx, (renamed,)), "rename_node")
        op = "wrap"

    # wrap
    lp = interner.token(SyntaxKind.LPAREN, b"(")
    rp = interner.token(SyntaxKind.RPAREN, b")")
    wrapped = GreenNode(SyntaxKind.LIST, (lp, target, rp))
    return (replace_child_at(root, pos_idx, (wrapped,)), "wrap")


# ---------------------------------------------------------------------------
# Zero-Noise Range Formatting
# ---------------------------------------------------------------------------


def _flatten_tokens(root: GreenNode) -> List[GreenToken]:
    out: List[GreenToken] = []
    stack: List[GreenElement] = [root]
    while stack:
        el = stack.pop()
        if isinstance(el, GreenToken):
            out.append(el)
        else:
            if el.children:
                stack.extend(reversed(el.children))
    return out


def _expected_indent_for_depth(open_frames: List[Tuple[int, bytes, int]]) -> int:
    if not open_frames:
        return 0
    col, head, arg_idx = open_frames[-1]
    special = INDENT_SPECIAL_FORMS.get(head)
    if special is not None:
        if arg_idx < special:
            return col + 4
        return col + 2
    if head:
        return col + 2
    return col + 1


def range_format_lines(
    root: GreenNode,
    start_line: int,
    end_line: int,
    interner: GreenInterner,
) -> Tuple[GreenNode, int]:
    """Re-indent strictly lines in [start_line, end_line] (1-indexed inclusive).

    Every single byte outside [start_line, end_line] is preserved verbatim.
    Returns (formatted_root, tokens_modified).
    """
    tokens = _flatten_tokens(root)
    new_tokens: List[GreenToken] = []
    line = 1
    col = 0
    at_bol = True
    tokens_modified = 0

    # Each frame: [open_col, head_symbol_bytes, non_trivia_seen_after_head]
    frames: List[List[object]] = []
    i = 0
    nt = len(tokens)

    while i < nt:
        tok = tokens[i]
        kind = tok.kind
        text = tok.text

        if kind == SyntaxKind.NEWLINE:
            new_tokens.append(tok)
            line += 1
            col = 0
            at_bol = True
            i += 1
            continue

        if at_bol and start_line <= line <= end_line:
            if kind == SyntaxKind.WHITESPACE:
                # Peek next token: never add/remove whitespace on blank lines
                nxt = tokens[i + 1] if i + 1 < nt else None
                if nxt is not None and nxt.kind != SyntaxKind.NEWLINE:
                    expected = _expected_indent_for_depth(
                        [(int(f[0]), bytes(f[1]), int(f[2])) for f in frames]
                    )
                    desired = b" " * expected
                    if text != desired:
                        tok = interner.token(SyntaxKind.WHITESPACE, desired)
                        tokens_modified += 1
                    new_tokens.append(tok)
                    col += len(tok.text)
                    at_bol = False
                    i += 1
                    continue
                new_tokens.append(tok)
                col += len(text)
                at_bol = False
                i += 1
                continue
            elif kind != SyntaxKind.COMMENT:
                # Line had zero leading whitespace but may need indentation
                expected = _expected_indent_for_depth(
                    [(int(f[0]), bytes(f[1]), int(f[2])) for f in frames]
                )
                if expected > 0:
                    new_tokens.append(interner.token(SyntaxKind.WHITESPACE, b" " * expected))
                    tokens_modified += 1
                    col += expected
                at_bol = False

        if kind in TRIVIA_KINDS:
            new_tokens.append(tok)
            if b"\n" in text:
                line += text.count(b"\n")
                col = len(text) - text.rfind(b"\n") - 1
            else:
                col += len(text)
            at_bol = False
            i += 1
            continue

        at_bol = False

        # Update indent frames
        if kind in OPEN_CLOSE_MAP:
            if frames:
                if frames[-1][1] == b"" and int(frames[-1][2]) == 0:
                    frames[-1][2] = 1
                else:
                    frames[-1][2] = int(frames[-1][2]) + 1
            frames.append([col, b"", 0])
        elif kind in CLOSE_KINDS:
            if frames:
                frames.pop()
            if frames:
                frames[-1][2] = int(frames[-1][2]) + 1
        elif frames:
            if frames[-1][1] == b"" and int(frames[-1][2]) == 0 and kind == SyntaxKind.SYMBOL:
                frames[-1][1] = text
            else:
                frames[-1][2] = int(frames[-1][2]) + 1

        new_tokens.append(tok)
        if b"\n" in text:
            line += text.count(b"\n")
            col = len(text) - text.rfind(b"\n") - 1
        else:
            col += len(text)
        i += 1

    if tokens_modified == 0:
        return (root, 0)

    # Rebuild Green tree from updated tokens using the same iterative parser.
    rebuilt, _, _ = _parse_tokens(new_tokens, recover_at_def=False)
    return (rebuilt, tokens_modified)


def _count_changed_lines(a: bytes, b: bytes) -> int:
    la = a.splitlines(keepends=True)
    lb = b.splitlines(keepends=True)
    if len(la) != len(lb):
        # Count via unified_diff hunks
        da = [x.decode("latin-1") for x in la]
        db = [x.decode("latin-1") for x in lb]
        changed = 0
        for ln in difflib.unified_diff(da, db, n=0):
            if ln.startswith("+") and not ln.startswith("+++"):
                changed += 1
        return changed
    return sum(1 for x, y in zip(la, lb) if x != y)


# ---------------------------------------------------------------------------
# System Measurement Helpers
# ---------------------------------------------------------------------------


def get_peak_rss_mib() -> Tuple[float, str]:
    """Return (peak_rss_mib, source) preferring Linux /proc/self/status VmHWM."""
    try:
        with open("/proc/self/status", "r", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    parts = line.split()
                    kib = int(parts[1])
                    return (kib / 1024.0, "VmHWM")
    except OSError:
        pass
    ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (ru / 1024.0, "ru_maxrss")


def _first_diff_offset(a: bytes, b: bytes) -> int:
    limit = min(len(a), len(b))
    for idx in range(limit):
        if a[idx] != b[idx]:
            return idx
    return limit if len(a) != len(b) else -1


def _rel_emacs_path(path: Path, emacs_root: Path) -> str:
    try:
        return path.relative_to(emacs_root).as_posix()
    except ValueError:
        return path.as_posix()


# ---------------------------------------------------------------------------
# Benchmark Suites
# ---------------------------------------------------------------------------


def run_corpus_roundtrip(
    el_files: List[Path],
    emacs_root: Path,
    drop_trivia: bool = False,
) -> Dict[str, object]:
    """Parse & byte-exact round-trip every .el file (or detect planted-bad)."""
    interner = GreenInterner(max_len=MAX_INTERN_LEN)
    total_files = len(el_files)
    total_bytes = 0
    total_loc = 0
    largest_file = ""
    largest_bytes = 0
    passed = 0
    failures: List[Dict[str, object]] = []
    error_files = 0
    total_green_nodes = 0

    t0 = time.perf_counter()
    for fpath in el_files:
        raw = fpath.read_bytes()
        size = len(raw)
        total_bytes += size
        total_loc += raw.count(b"\n") + (1 if raw and not raw.endswith(b"\n") else 0)
        if size > largest_bytes:
            largest_bytes = size
            largest_file = _rel_emacs_path(fpath, emacs_root)

        root, errs, _ = parse_elisp(raw, interner=interner, allow_recovery=False)
        if errs > 0:
            error_files += 1
        total_green_nodes += count_green_nodes(root)

        rendered = render_green(root, drop_trivia=drop_trivia)
        if rendered == raw:
            passed += 1
        else:
            if len(failures) < 50:
                diff_off = _first_diff_offset(raw, rendered)
                failures.append(
                    {
                        "file": _rel_emacs_path(fpath, emacs_root),
                        "orig_len": size,
                        "rendered_len": len(rendered),
                        "first_diff_offset": diff_off,
                        "orig_slice": raw[max(0, diff_off - 16) : diff_off + 24].decode(
                            "latin-1"
                        ),
                        "rendered_slice": rendered[
                            max(0, diff_off - 16) : diff_off + 24
                        ].decode("latin-1"),
                    }
                )
    elapsed_s = max(time.perf_counter() - t0, 1e-9)
    peak_mib, rss_src = get_peak_rss_mib()

    return {
        "corpus_stats": {
            "total_files": total_files,
            "total_bytes": total_bytes,
            "total_loc": total_loc,
            "largest_file": largest_file,
            "largest_file_bytes": largest_bytes,
            "emacs_root": emacs_root.name,
        },
        "roundtrip": {
            "passed": passed,
            "total": total_files,
            "pass_rate": round(passed / total_files, 6) if total_files else 0.0,
            "failure_count": total_files - passed,
            "failures": failures,
        },
        "parse_perf": {
            "total_ms": round(elapsed_s * 1000.0, 2),
            "loc_per_sec": round(total_loc / elapsed_s, 1),
            "mb_per_sec": round((total_bytes / (1024.0 * 1024.0)) / elapsed_s, 2),
            "peak_rss_mib": round(peak_mib, 2),
            "rss_source": rss_src,
            "total_tokens": interner.requests,
            "unique_interned_tokens": interner.unique_tokens,
            "intern_requests": interner.requests,
            "intern_hits": interner.hits,
            "intern_misses": interner.misses,
            "intern_skipped_large": interner.skipped_large,
            "sharing_ratio": round(interner.sharing_ratio, 4),
            "total_green_nodes": total_green_nodes,
            "error_files_in_corpus": error_files,
        },
    }


def _find_injection_offset(data: bytes) -> int:
    """Find a top-level newline right before a (defun near 50% of the file."""
    mid = len(data) // 2
    marker = b"\n(defun "
    idx = data.find(marker, mid)
    if idx != -1:
        return idx + 1
    idx = data.rfind(marker, 0, mid)
    if idx != -1:
        return idx + 1
    return mid


def run_error_recovery_suite(
    el_files: List[Path], emacs_root: Path
) -> Dict[str, object]:
    """Inject broken syntax into 10 real large (>2,000-line) .el files."""
    candidates: List[Tuple[int, Path, bytes]] = []
    for fpath in el_files:
        raw = fpath.read_bytes()
        lines = raw.count(b"\n")
        if lines > 2000:
            root, _, _ = parse_elisp(raw, allow_recovery=False)
            if count_intact_top_level_defuns(root) >= 20:
                candidates.append((lines, fpath, raw))
        if len(candidates) >= 10:
            break

    mutations: Tuple[Tuple[str, bytes], ...] = (
        ("unclosed_paren", b"\n(defun flp-injected-unclosed (x)\n  (+ x 1\n"),
        (
            "unclosed_string",
            b'\n(setq flp-injected-str "unterminated string literal\n',
        ),
        ("stray_close_paren", b"\n)\n"),
    )

    cases: List[Dict[str, object]] = []
    passed_cases = 0
    all_roundtrip = True
    min_survival = 1.0

    for lines, fpath, raw in candidates:
        rel = _rel_emacs_path(fpath, emacs_root)
        orig_root, _, _ = parse_elisp(raw, allow_recovery=False)
        orig_defuns = count_intact_top_level_defuns(orig_root)
        inj = _find_injection_offset(raw)

        for mut_name, snippet in mutations:
            mutated = raw[:inj] + snippet + raw[inj:]
            root, errs, _ = parse_elisp(mutated, allow_recovery=True)
            rendered = render_green(root)
            rt_ok = rendered == mutated
            err_emitted = errs > 0 and has_error_node(root)
            intact = count_intact_top_level_defuns(root)
            survival = intact / orig_defuns if orig_defuns > 0 else 1.0
            ok = rt_ok and err_emitted and survival >= 0.90
            if ok:
                passed_cases += 1
            if not rt_ok:
                all_roundtrip = False
            if survival < min_survival:
                min_survival = survival
            cases.append(
                {
                    "file": rel,
                    "lines": lines,
                    "mutation": mut_name,
                    "orig_defuns": orig_defuns,
                    "intact_defuns": intact,
                    "survival_rate": round(survival, 4),
                    "error_count": errs,
                    "has_error_node": err_emitted,
                    "roundtrip_ok": rt_ok,
                    "passed": ok,
                }
            )

    return {
        "files_tested": len(candidates),
        "cases_tested": len(cases),
        "passed_cases": passed_cases,
        "all_passed": passed_cases == len(cases) and len(candidates) == 10,
        "roundtrip_100pct": all_roundtrip,
        "min_defun_survival_rate": round(min_survival, 4),
        "cases": cases,
    }


def run_persistent_edit_and_format_suite(
    el_files: List[Path], emacs_root: Path
) -> Tuple[Dict[str, object], Dict[str, object]]:
    """Run 1,000 sequential structural edits + rollback + zero-noise range format."""
    # Pick 5 large real files; ensure at least one has >= 5,000 lines.
    sized: List[Tuple[int, Path]] = []
    for fpath in el_files:
        raw = fpath.read_bytes()
        sized.append((raw.count(b"\n"), fpath))
    sized.sort(key=lambda item: item[0], reverse=True)

    selected_paths = [p for _, p in sized[:5]]
    interner = GreenInterner(max_len=MAX_INTERN_LEN)

    # Initial persistent forest: immutable dict mapping rel_path -> GreenNode
    forest0: Dict[str, GreenNode] = {}
    orig_bytes_map: Dict[str, bytes] = {}
    for fpath in selected_paths:
        rel = _rel_emacs_path(fpath, emacs_root)
        raw = fpath.read_bytes()
        orig_bytes_map[rel] = raw
        root, _, _ = parse_elisp(raw, interner=interner, allow_recovery=False)
        forest0[rel] = root

    file_keys = list(forest0.keys())
    revisions: List[Dict[str, GreenNode]] = [forest0]
    op_cycle = ("slurp", "barf", "raise", "wrap", "rename_node")
    op_counts: Dict[str, int] = {op: 0 for op in op_cycle}

    tracemalloc.start()
    mem_before, _ = tracemalloc.get_traced_memory()
    t0 = time.perf_counter()
    cur_forest = forest0
    for step in range(1000):
        fkey = file_keys[step % len(file_keys)]
        op = op_cycle[step % len(op_cycle)]
        new_root, actual_op = apply_structural_edit(
            cur_forest[fkey], op, interner, step
        )
        op_counts[actual_op] = op_counts.get(actual_op, 0) + 1
        # Copy-on-write forest map (untouched files share exact GreenNode identity)
        next_forest = dict(cur_forest)
        next_forest[fkey] = new_root
        cur_forest = next_forest
        revisions.append(cur_forest)
    edit_elapsed_s = time.perf_counter() - t0
    mem_after, mem_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Rollback to rev 0
    tb0 = time.perf_counter()
    rolled_back = revisions[0]
    rollback_ok = True
    for rel in file_keys:
        if render_green(rolled_back[rel]) != orig_bytes_map[rel]:
            rollback_ok = False
            break
    rollback_ms = (time.perf_counter() - tb0) * 1000.0

    # Zero-noise 3-line range format on largest (>= 5,000 lines) file
    fmt_path = selected_paths[0]
    fmt_rel = _rel_emacs_path(fmt_path, emacs_root)
    fmt_orig = orig_bytes_map[fmt_rel]
    fmt_lines = fmt_orig.splitlines(keepends=True)
    total_lines = len(fmt_lines)

    # Pick 3 consecutive non-empty indented lines inside a defun near the middle.
    target_start = max(1, total_lines // 2)
    for ln_idx in range(target_start, min(total_lines - 4, target_start + 500)):
        l0, l1, l2 = fmt_lines[ln_idx], fmt_lines[ln_idx + 1], fmt_lines[ln_idx + 2]
        if (
            l0.startswith(b"  ")
            and l1.startswith(b"  ")
            and l2.startswith(b"  ")
            and l0.strip()
            and l1.strip()
            and l2.strip()
            and not l0.lstrip().startswith(b";")
            and not l1.lstrip().startswith(b";")
            and not l2.lstrip().startswith(b";")
        ):
            target_start = ln_idx + 1  # 1-indexed
            break

    # Perturb indentation on strictly those 3 lines.
    perturbed_lines = list(fmt_lines)
    for offset in range(3):
        perturbed_lines[target_start - 1 + offset] = (
            b"          " + perturbed_lines[target_start - 1 + offset].lstrip(b" \t")
        )
    perturbed_bytes = b"".join(perturbed_lines)
    pert_root, _, _ = parse_elisp(perturbed_bytes, interner=interner, allow_recovery=False)

    tf0 = time.perf_counter()
    formatted_root, toks_mod = range_format_lines(
        pert_root, target_start, target_start + 2, interner
    )
    fmt_ms = (time.perf_counter() - tf0) * 1000.0
    formatted_bytes = render_green(formatted_root)

    # Check zero collateral changes outside [target_start, target_start + 2]
    fmt_out_lines = formatted_bytes.splitlines(keepends=True)
    before_exact = fmt_out_lines[: target_start - 1] == perturbed_lines[: target_start - 1]
    after_exact = fmt_out_lines[target_start + 2 :] == perturbed_lines[target_start + 2 :]
    outside_exact = before_exact and after_exact
    changed_lines = _count_changed_lines(perturbed_bytes, formatted_bytes)
    collateral = 0
    for idx in range(min(len(perturbed_lines), len(fmt_out_lines))):
        ln_no = idx + 1
        if target_start <= ln_no <= target_start + 2:
            continue
        if perturbed_lines[idx] != fmt_out_lines[idx]:
            collateral += 1
    if len(perturbed_lines) != len(fmt_out_lines):
        collateral += abs(len(perturbed_lines) - len(fmt_out_lines))

    persistent_res = {
        "files_in_forest": len(file_keys),
        "num_edits": 1000,
        "retained_revisions": len(revisions),
        "op_counts": op_counts,
        "total_edit_ms": round(edit_elapsed_s * 1000.0, 2),
        "us_per_edit": round((edit_elapsed_s * 1_000_000.0) / 1000.0, 2),
        "rollback_ms": round(rollback_ms, 2),
        "rollback_byte_exact": rollback_ok,
        "heap_delta_kib": round((mem_after - mem_before) / 1024.0, 2),
        "heap_peak_delta_kib": round((mem_peak - mem_before) / 1024.0, 2),
    }
    range_fmt_res = {
        "file": fmt_rel,
        "total_lines": total_lines,
        "edited_line_range": [target_start, target_start + 2],
        "tokens_modified": toks_mod,
        "changed_lines": changed_lines,
        "collateral_lines": collateral,
        "outside_bytes_identical": outside_exact,
        "format_ms": round(fmt_ms, 2),
    }
    return (persistent_res, range_fmt_res)


def run_1mib_single_line_stress() -> Dict[str, object]:
    """Stress-test parse, edit, and viewport render on a >=1 MiB single-line buffer."""
    parts: List[bytes] = [b"(progn"]
    size = len(parts[0])
    k = 0
    while size < 1024 * 1024:
        chunk = f" (setq v{k} {k})".encode("ascii")
        parts.append(chunk)
        size += len(chunk)
        k += 1
    parts.append(b")")
    data = b"".join(parts)

    interner = GreenInterner(max_len=MAX_INTERN_LEN)
    tp0 = time.perf_counter()
    root, errs, _ = parse_elisp(data, interner=interner, allow_recovery=False)
    parse_ms = (time.perf_counter() - tp0) * 1000.0

    tr0 = time.perf_counter()
    rendered = render_green(root)
    render_ms = (time.perf_counter() - tr0) * 1000.0
    rt_ok = rendered == data and errs == 0

    # Edit one (setq vM M) near the middle via path-copying persistent replacement
    progn = root.children[0]
    assert isinstance(progn, GreenNode)
    mid_idx = len(progn.children) // 2
    while mid_idx < len(progn.children) and not isinstance(
        progn.children[mid_idx], GreenNode
    ):
        mid_idx += 1
    new_sym = interner.token(SyntaxKind.SYMBOL, b"v_edited")
    te0 = time.perf_counter()
    edited_root = replace_at_path(root, (0, mid_idx, 1), new_sym)
    edit_ms = (time.perf_counter() - te0) * 1000.0

    vp_start = len(data) // 2
    vp_end = vp_start + 1024
    tv0 = time.perf_counter()
    vp_bytes = render_viewport(edited_root, vp_start, vp_end)
    vp_ms = (time.perf_counter() - tv0) * 1000.0

    return {
        "bytes": len(data),
        "forms": k,
        "parse_errors": errs,
        "parse_ms": round(parse_ms, 2),
        "full_render_ms": round(render_ms, 2),
        "viewport_edit_ms": round(edit_ms, 3),
        "viewport_render_ms": round(vp_ms, 3),
        "viewport_bytes_rendered": len(vp_bytes),
        "roundtrip_ok": rt_ok,
    }


def run_planted_bad_control(el_files: List[Path], emacs_root: Path) -> Dict[str, object]:
    """Negative control: drop comments/whitespace in render and assert checker catches it."""
    sample = el_files[: min(50, len(el_files))]
    res = run_corpus_roundtrip(sample, emacs_root, drop_trivia=True)
    rt = res["roundtrip"]
    assert isinstance(rt, dict)
    mismatches = int(rt["failure_count"])
    failures = rt["failures"]
    sample_failure = failures[0] if isinstance(failures, list) and failures else None
    return {
        "enabled": True,
        "checked_files": len(sample),
        "mismatches_caught": mismatches,
        "caught": mismatches > 0,
        "sample_failure": sample_failure,
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="H01 (fFormat): Lossless Persistent Red-Green CST PoC"
    )
    parser.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", "/home/veschin/work/bloodmacs/emacs"),
        help="Path to GNU Emacs source root containing lisp/",
    )
    parser.add_argument(
        "--out",
        required=False,
        default="",
        help="Output JSON evidence report path",
    )
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Negative control: drop comments/whitespace during render (must exit 1)",
    )
    args = parser.parse_args(argv)

    emacs_root = Path(args.emacs_root).resolve()
    lisp_dir = emacs_root / "lisp"
    if not lisp_dir.is_dir():
        print(f"ERROR: lisp directory not found: {lisp_dir}", file=sys.stderr)
        return 2

    el_files = sorted(lisp_dir.rglob("*.el"))
    if not el_files:
        print(f"ERROR: no .el files found under {lisp_dir}", file=sys.stderr)
        return 2

    repro_cmd = (
        f"EMACS_ROOT={emacs_root} python3 {Path(__file__).name}"
        + (" --planted-bad" if args.planted_bad else "")
        + (f" --out {args.out}" if args.out else "")
    )

    if args.planted_bad:
        pb = run_planted_bad_control(el_files, emacs_root)
        caught = bool(pb["caught"])
        report = {
            "id": "H01",
            "module": "fFormat",
            "verdict": "PLANTED_BAD_CAUGHT" if caught else "PLANTED_BAD_MISSED",
            "corpus_stats": {"total_files": len(el_files), "emacs_root": emacs_root.name},
            "measured": {},
            "planted_bad": pb,
            "design_impact": (
                "Negative control verified: dropping comments/whitespace is caught "
                "immediately by the byte-exact round-trip gate."
                if caught
                else "CRITICAL: negative control failed to catch trivia loss."
            ),
            "limitations": [],
            "reproduce_cmd": repro_cmd,
        }
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(
            f"H01 --planted-bad: checked={pb['checked_files']} "
            f"mismatches_caught={pb['mismatches_caught']} caught={caught}"
        )
        return 1 if caught else 2

    corpus_res = run_corpus_roundtrip(el_files, emacs_root, drop_trivia=False)
    recovery_res = run_error_recovery_suite(el_files, emacs_root)
    persistent_res, range_fmt_res = run_persistent_edit_and_format_suite(
        el_files, emacs_root
    )
    stress_res = run_1mib_single_line_stress()

    rt = corpus_res["roundtrip"]
    perf = corpus_res["parse_perf"]
    assert isinstance(rt, dict) and isinstance(perf, dict)

    rt_100 = rt["passed"] == rt["total"]
    rec_ok = bool(recovery_res["all_passed"]) and bool(recovery_res["roundtrip_100pct"])
    persist_ok = bool(persistent_res["rollback_byte_exact"])
    fmt_ok = bool(range_fmt_res["outside_bytes_identical"]) and (
        int(range_fmt_res["collateral_lines"]) == 0
    )
    stress_ok = bool(stress_res["roundtrip_ok"])
    native_budget_met = (
        float(perf["total_ms"]) < 500.0 and float(perf["peak_rss_mib"]) < 96.0
    )

    if not (rt_100 and rec_ok and persist_ok and fmt_ok and stress_ok):
        verdict = "REFUTED"
    elif native_budget_met:
        verdict = "CONFIRMED"
    else:
        verdict = "CONSTRAINED"

    if verdict == "CONFIRMED":
        design_impact = (
            "Single unified lossless Green-Red CST passes 100% byte-exact round-trip, "
            "error recovery, 1,000 persistent edits + rollback, zero-noise range format, "
            "1 MiB single-line stress, and <500ms/<96MiB budget."
        )
    elif verdict == "CONSTRAINED":
        design_impact = (
            "Single unified lossless Green-Red CST algorithm is functionally verified "
            "(100% byte-exact round-trip, >=90% defun survival on broken syntax, "
            "1,000 persistent edits + exact rollback, 0 collateral lines in range format, "
            "1 MiB single-line viewport edit/render). However, the Python 3.14 PoC "
            f"exceeded the native Blood <500 ms / <96 MiB target ({perf['total_ms']} ms, "
            f"{perf['peak_rss_mib']} MiB); native Blood benchmark must confirm whether "
            "cold indexing can share this CST or must split out a fast byte scanner."
        )
    else:
        design_impact = (
            "One or more hard correctness invariants failed (see measured.roundtrip, "
            "error_recovery, persistent_edits, range_format, or stress_1mib_single_line). "
            "Fix parser/recovery defects or split cold byte-scanner from open-file CST."
        )

    report = {
        "id": "H01",
        "module": "fFormat",
        "verdict": verdict,
        "corpus_stats": corpus_res["corpus_stats"],
        "measured": {
            "roundtrip": rt,
            "parse_perf": perf,
            "error_recovery": recovery_res,
            "persistent_edits": persistent_res,
            "range_format": range_fmt_res,
            "stress_1mib_single_line": stress_res,
        },
        "planted_bad": {
            "enabled": False,
            "checked_files": 0,
            "mismatches_caught": 0,
            "caught": False,
            "note": "Run with --planted-bad to execute negative control (expected exit 1).",
        },
        "design_impact": design_impact,
        "limitations": [
            "Measured in CPython 3.14 rather than native Blood 0.0.22; latency/RSS budget (<500 ms / <96 MiB) requires native port verification.",
            "Byte-level lexer preserves raw bytes losslessly without full Emacs coding-system transcoding.",
            "Range formatter uses a static special-form indent table rather than evaluating (declare (indent ...)) rules.",
            "Error recovery triggers column-0 top-level definition resynchronization only after an unclosed delimiter or unterminated string at EOF.",
        ],
        "reproduce_cmd": repro_cmd,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"H01 verdict={verdict} roundtrip={rt['passed']}/{rt['total']} "
        f"time={perf['total_ms']}ms rss={perf['peak_rss_mib']}MiB "
        f"sharing={perf['sharing_ratio']} "
        f"recovery={recovery_res['passed_cases']}/{recovery_res['cases_tested']} "
        f"collateral={range_fmt_res['collateral_lines']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
