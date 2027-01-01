#!/usr/bin/env python3
"""H06 (fLSP): Direct zero-VM .elc bytecode reader and three-way drift detector.

Experiments:
1. Parse ALL real .elc files under EMACS_ROOT/lisp/ directly without loading an
   Elisp VM (handles ;ELC header, version word, #@N skip comments, dynamic-doc
   (#$ . POS) offset resolution, #[...] bytecode literals, shared #N=/#N# labels,
   #s(...) records, #(...) propertized strings, #^ char-tables, #&N"..."
   bool-vectors, #: uninterned symbols, radix literals, top-level (byte-code ...)
   static constant-stack extraction, and lexical-binding cookie inspection).
2. Extract definitions (defalias/defun, defmacro, defvar/defconst, custom vars,
   provide, require, autoload), bytecode call targets, and constant-vector symbol
   references; report wall-clock time, throughput (files/s), and peak RSS.
3. Cross-check all .elc files against paired .el source files under EMACS_ROOT.
4. Run three-way drift detection (disk .el vs compiled .elc vs live obarray via
   real EMACS_BIN --batch, and BLOODMACS_BIN --batch when available) under:
   - baseline (in sync)
   - (a) stale .elc shadowing (edited .el without recompiling .elc)
   - (b) live obarray drift (in-memory fset + advice-add)
   - (c) corrupt / truncated .elc (fail-loud diagnostic without crashing)
5. Support mandatory --planted-bad negative controls.

CLI:
  python3 h06_elc_bytecode_and_drift.py --out <path.json>
  python3 h06_elc_bytecode_and_drift.py --planted-bad
"""

from __future__ import annotations

import argparse
import dataclasses
import glob
import hashlib
import json
import os
import re
import resource
import subprocess
import sys
import tempfile
import time
from typing import Any

DEFAULT_EMACS_ROOT = "/home/veschin/work/bloodmacs/emacs"
DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_BLOODMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/tools/bloodmacs"

SUPPORTED_ELC_VERSIONS = {23, 24, 25, 26, 27, 28, 29, 30, 31}

LEX_COOKIE_RE = re.compile(
    rb"lexical-binding\s*:\s*(t|nil)(?=$|[\s;)\x00-\x1f]|-\*-)",
    re.IGNORECASE,
)


class ElcParseError(Exception):
    """Fail-loud error raised on malformed, truncated, or unsupported .elc/.el input."""

    def __init__(self, message: str, offset: int = -1, path: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.offset = offset
        self.path = path

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": self.message,
            "offset": self.offset,
            "path": self.path,
        }


# ---------------------------------------------------------------------------
# Lightweight immutable AST node wrappers for zero-VM S-expression reading
# ---------------------------------------------------------------------------


@dataclasses.dataclass(slots=True, frozen=True)
class Sym:
    name: str
    uninterned: bool = False


@dataclasses.dataclass(slots=True, frozen=True)
class RawStr:
    data: bytes


@dataclasses.dataclass(slots=True, frozen=True)
class DottedPair:
    items: list[Any]
    tail: Any


@dataclasses.dataclass(slots=True, frozen=True)
class ByteCodeLit:
    slots: list[Any]


@dataclasses.dataclass(slots=True, frozen=True)
class RecordLit:
    slots: list[Any]


@dataclasses.dataclass(slots=True, frozen=True)
class CharTableLit:
    slots: list[Any]


@dataclasses.dataclass(slots=True, frozen=True)
class BoolVecLit:
    nbits: int
    data: bytes


@dataclasses.dataclass(slots=True, frozen=True)
class PropertizedStr:
    text: bytes
    props: list[Any]


@dataclasses.dataclass(slots=True, frozen=True)
class Placeholder:
    label: int


@dataclasses.dataclass(slots=True, frozen=True)
class LoadFileName:
    """Represents the #$ reader token (current .elc file / dynamic-doc handle)."""


LOAD_FILE_NAME = LoadFileName()
DOT_TOKEN = object()


def _decode_bytes(b: bytes) -> str:
    return b.decode("utf-8", errors="surrogateescape").encode(
        "ascii", errors="backslashreplace"
    ).decode("ascii")


def _safe_sym_name(obj: Any) -> str | None:
    if isinstance(obj, Sym):
        return obj.name
    return None


def _unwrap_quote(obj: Any) -> Any:
    if (
        isinstance(obj, list)
        and len(obj) == 2
        and isinstance(obj[0], Sym)
        and obj[0].name in ("quote", "function")
    ):
        return obj[1]
    return obj


def _quoted_sym_name(obj: Any) -> str | None:
    if (
        isinstance(obj, list)
        and len(obj) == 2
        and isinstance(obj[0], Sym)
        and obj[0].name in ("quote", "function")
        and isinstance(obj[1], Sym)
    ):
        return obj[1].name
    return None


def decode_bytecode_arity(argdesc: Any) -> tuple[int, int | None] | None:
    """Decode Emacs 32 bytecode arglist descriptor (eval.c / bytecode.c).

    Integer format:
      mandatory = at & 127
      rest      = (at & 128) != 0
      nonrest   = at >> 8
    List format (unoptimized/interpreted arglist inside #[...]):
      standard lambda list with &optional and &rest.
    """
    if isinstance(argdesc, bool):
        return None
    if isinstance(argdesc, int):
        if argdesc < 0:
            return None
        rest = (argdesc & 128) != 0
        mandatory = argdesc & 127
        nonrest = argdesc >> 8
        return (mandatory, None if rest else nonrest)
    if isinstance(argdesc, list):
        return decode_lambda_list_arity(argdesc)
    if isinstance(argdesc, Sym) and argdesc.name == "nil":
        return (0, 0)
    return None


def decode_lambda_list_arity(arglist: Any) -> tuple[int, int | None] | None:
    if isinstance(arglist, Sym) and arglist.name == "nil":
        return (0, 0)
    if not isinstance(arglist, list):
        return None
    min_args = 0
    max_args = 0
    optional = False
    for elem in arglist:
        if not isinstance(elem, Sym):
            return None
        if elem.name == "&rest":
            return (min_args, None)
        if elem.name == "&optional":
            optional = True
        else:
            if not optional:
                min_args += 1
            max_args += 1
    return (min_args, max_args)


def arity_to_json(arity: tuple[int, int | None] | None) -> list[int | str] | None:
    if arity is None:
        return None
    lo, hi = arity
    return [lo, "many" if hi is None else hi]


# ---------------------------------------------------------------------------
# Bytecode instruction scanner (zero VM, matches emacs/src/bytecode.c)
# ---------------------------------------------------------------------------

# Single-byte opcodes that take a 1-byte operand
_OP_1BYTE = frozenset(
    {
        0o016,  # Bvarref6
        0o026,  # Bvarset6
        0o036,  # Bvarbind6
        0o046,  # Bcall6
        0o056,  # Bunbind6
        0o257,  # BlistN
        0o260,  # BconcatN
        0o261,  # BinsertN
        0o262,  # Bstack_set
        0o266,  # BdiscardN
    }
)

# Single-byte opcodes that take a 2-byte little-endian operand
_OP_2BYTE = frozenset(
    {
        0o017,  # Bvarref7
        0o027,  # Bvarset7
        0o037,  # Bvarbind7
        0o047,  # Bcall7
        0o057,  # Bunbind7
        0o061,  # Bpushconditioncase
        0o062,  # Bpushcatch
        0o201,  # Bconstant2
        0o202,  # Bgoto
        0o203,  # Bgotoifnil
        0o204,  # Bgotoifnonnil
        0o205,  # Bgotoifnilelsepop
        0o206,  # Bgotoifnonnilelsepop
        0o263,  # Bstack_set2
    }
)


_UNKNOWN = object()
_TOPLEVEL_INTEREST_CALLS = frozenset(
    {
        "defalias",
        "fset",
        "defvar",
        "defconst",
        "custom-declare-variable",
        "custom-declare-group",
        "custom-declare-face",
        "provide",
        "require",
        "autoload",
        "add-hook",
        "advice-add",
        "make-variable-buffer-local",
    }
)


def scan_bytecode_calls(
    code: bytes,
    consts: list[Any],
    collect_toplevel: bool = False,
) -> tuple[list[str], list[tuple[str, list[Any]]]]:
    """Statically scan Emacs bytecode bytes without executing them.

    Returns:
      (call_targets, toplevel_calls)
    where call_targets lists symbol names observed in callee position of
    Bcall/Bcall1..7, and toplevel_calls lists (callee_name, const_args) for
    selected top-level registration primitives when collect_toplevel=True.
    """
    n = len(code)
    nconsts = len(consts)
    i = 0
    stack: list[Any] = []
    call_targets: list[str] = []
    toplevel_calls: list[tuple[str, list[Any]]] = []

    def push(v: Any) -> None:
        if len(stack) < 256:
            stack.append(v)

    def pop_n(k: int) -> list[Any]:
        if k <= 0:
            return []
        if k >= len(stack):
            res = stack[:]
            stack.clear()
            return res
        res = stack[-k:]
        del stack[-k:]
        return res

    while i < n:
        op = code[i]
        i += 1
        if op >= 0o300:
            idx = op - 0o300
            push(consts[idx] if idx < nconsts else _UNKNOWN)
        elif op == 0o201:  # Bconstant2
            if i + 2 > n:
                break
            idx = code[i] | (code[i + 1] << 8)
            i += 2
            push(consts[idx] if idx < nconsts else _UNKNOWN)
        elif 0o040 <= op <= 0o047:  # Bcall..Bcall7
            if op <= 0o045:
                argc = op - 0o040
            elif op == 0o046:
                if i >= n:
                    break
                argc = code[i]
                i += 1
            else:
                if i + 2 > n:
                    break
                argc = code[i] | (code[i + 1] << 8)
                i += 2
            args = pop_n(argc)
            callee = stack.pop() if stack else _UNKNOWN
            if isinstance(callee, Sym):
                call_targets.append(callee.name)
                if collect_toplevel and callee.name in _TOPLEVEL_INTEREST_CALLS:
                    toplevel_calls.append((callee.name, args))
            push(_UNKNOWN)
        elif op == 0o210:  # Bdiscard
            if stack:
                stack.pop()
        elif op == 0o211:  # Bdup
            push(stack[-1] if stack else _UNKNOWN)
        elif op == 0o266:  # BdiscardN
            if i >= n:
                break
            cnt = code[i]
            i += 1
            keep = (cnt & 0x80) != 0
            cnt &= 0x7F
            top = stack.pop() if (keep and stack) else _UNKNOWN
            pop_n(cnt - (1 if keep else 0))
            if keep:
                push(top)
        elif op in _OP_1BYTE:
            if i >= n:
                break
            arg = code[i]
            i += 1
            if op in (0o016,):  # Bvarref6
                push(_UNKNOWN)
            elif op in (0o026,):  # Bvarset6 (leaves nothing; pops value)
                if stack:
                    stack.pop()
            elif op in (0o036,):  # Bvarbind6
                if stack:
                    stack.pop()
            elif op == 0o257:  # BlistN
                vals = pop_n(arg)
                push(vals)
            elif op in (0o260, 0o261):  # BconcatN, BinsertN
                pop_n(arg)
                push(_UNKNOWN)
            elif op == 0o262:  # Bstack_set
                if stack:
                    stack.pop()
        elif op in _OP_2BYTE:
            if i + 2 > n:
                break
            i += 2
            if op == 0o017:  # Bvarref7
                push(_UNKNOWN)
            elif op in (0o027, 0o037, 0o263):  # Bvarset7, Bvarbind7, Bstack_set2
                if stack:
                    stack.pop()
            elif op in (0o203, 0o204, 0o205, 0o206):  # conditional jumps
                if stack:
                    stack.pop()
            elif op in (0o061, 0o062):  # pushconditioncase, pushcatch
                if stack:
                    stack.pop()
        elif 0o010 <= op <= 0o015:  # Bvarref0..5
            push(_UNKNOWN)
        elif 0o020 <= op <= 0o025 or 0o030 <= op <= 0o035:  # Bvarset/bind
            if stack:
                stack.pop()
        elif 0o001 <= op <= 0o007:  # Bstack_ref1..7
            push(_UNKNOWN)
        elif op in (0o071, 0o072, 0o073, 0o074, 0o077, 0o100, 0o101, 0o103, 0o107,
                    0o112, 0o113, 0o123, 0o124, 0o133, 0o142, 0o146, 0o161, 0o165,
                    0o166, 0o167, 0o170, 0o171, 0o172, 0o177, 0o226, 0o227, 0o237,
                    0o242, 0o243, 0o247, 0o250):
            # 1-arg -> 1 result: stack depth unchanged
            if stack:
                stack[-1] = _UNKNOWN
        elif op in (0o070, 0o075, 0o076, 0o102, 0o104, 0o110, 0o114, 0o115, 0o116,
                    0o120, 0o125, 0o126, 0o127, 0o130, 0o131, 0o132, 0o134, 0o135,
                    0o136, 0o137, 0o174, 0o175, 0o224, 0o225, 0o230, 0o231, 0o232,
                    0o233, 0o234, 0o235, 0o236, 0o240, 0o241, 0o244, 0o245, 0o246):
            # 2-arg -> 1 result
            pop_n(2)
            push(_UNKNOWN)
        elif op in (0o105, 0o111, 0o117, 0o121, 0o173, 0o223):
            # 3-arg -> 1 result
            pop_n(3)
            push(_UNKNOWN)
        elif op in (0o106, 0o122):
            # 4-arg -> 1 result
            pop_n(4)
            push(_UNKNOWN)
        elif op in (0o140, 0o144, 0o145, 0o147, 0o150, 0o151, 0o154, 0o155, 0o156,
                    0o157, 0o160, 0o164, 0o267):
            # 0-arg pushers (including Bswitch handled conservatively)
            if op == 0o267:
                pop_n(2)
            else:
                push(_UNKNOWN)
        elif op == 0o207:  # Breturn
            stack.clear()
        elif op == 0o143:  # Binsert
            pop_n(1)
            push(_UNKNOWN)
        elif op == 0o152:  # Bindent_to
            pop_n(1)
            push(_UNKNOWN)

    return call_targets, toplevel_calls


# ---------------------------------------------------------------------------
# Fast byte-oriented S-expression reader (zero VM, supports .elc and .el)
# ---------------------------------------------------------------------------

_WS_BYTES = re.compile(rb"[ \t\r\n\f\v]+")
_INT_RE = re.compile(rb"^[+-]?[0-9]+$")
_FLOAT_RE = re.compile(rb"^[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?$")
_STR_SIMPLE_CHUNK = re.compile(rb'[^"\\]+')
_SYM_CHUNK = re.compile(rb'[^ \t\r\n\f\v()\[\]\'"`,;\\]+')
_RADIX_DIGITS = re.compile(rb"[+-]?[0-9a-zA-Z]+")
_CHAR_HEX = re.compile(rb"[0-9a-fA-F]+")
_CHAR_OCT = re.compile(rb"[0-7]{1,3}")
_SKIP_INT = re.compile(rb"[0-9]+")


class ElispByteReader:
    """Zero-VM reader for GNU Emacs .elc bytecode files and .el source files."""

    def __init__(self, data: bytes, path: str = "", is_elc: bool = True) -> None:
        self.data = data
        self.n = len(data)
        self.pos = 0
        self.path = path
        self.is_elc = is_elc
        self.labels: dict[int, Any] = {}
        self.docstrings: dict[int, bytes] = {}
        self.skip_comments = 0
        self.version: int | None = None
        self.lexical_cookie: bool | None = None
        self._depth = 0
        self._max_depth = 512

    def _err(self, msg: str, offset: int | None = None) -> ElcParseError:
        return ElcParseError(msg, self.pos if offset is None else offset, self.path)

    def parse_elc_header(self) -> None:
        if self.n < 8:
            raise self._err(f"truncated .elc header ({self.n} bytes < 8)", 0)
        if not self.data.startswith(b";ELC"):
            raise self._err(
                f"invalid .elc magic header: {self.data[:4]!r}", 0
            )
        ver = int.from_bytes(self.data[4:8], "little")
        if ver not in SUPPORTED_ELC_VERSIONS:
            raise self._err(
                f"unsupported/corrupt .elc format version: {ver}", 4
            )
        self.version = ver
        self.pos = 8
        # Inspect comment header block for lexical-binding cookie
        head_end = min(self.n, 512)
        head = self.data[:head_end]
        m = LEX_COOKIE_RE.search(head)
        if m:
            self.lexical_cookie = m.group(1).lower() == b"t"

    def parse_el_header_cookie(self) -> None:
        head = self.data[:512]
        m = LEX_COOKIE_RE.search(head)
        if m:
            self.lexical_cookie = m.group(1).lower() == b"t"

    def _skip_ws_and_comments(self) -> None:
        data = self.data
        n = self.n
        pos = self.pos
        while pos < n:
            b = data[pos]
            if b in (0x20, 0x09, 0x0A, 0x0D, 0x0C, 0x0B):
                m = _WS_BYTES.match(data, pos)
                pos = m.end() if m else pos + 1
            elif b == 0x3B:  # ';'
                nl = data.find(b"\n", pos)
                pos = n if nl == -1 else nl + 1
            elif b == 0x23 and pos + 1 < n and data[pos + 1] == 0x40:  # '#@'
                self.pos = pos + 2
                m = _SKIP_INT.match(data, self.pos)
                if not m:
                    raise self._err("invalid #@ skip-comment length", pos)
                count = int(m.group(0))
                after_num = m.end()
                if count == 0:
                    # #@00 or #@0 skips to EOF
                    self.skip_comments += 1
                    pos = n
                    break
                if after_num + count > n:
                    raise self._err(
                        f"#@{count} skip comment exceeds EOF ({after_num + count} > {n})",
                        pos,
                    )
                # Emacs records (#$ . POS) at the byte after the single separator
                # following the decimal length (e.g. "#@55 Hook...\x1f").
                doc_start = after_num + 1 if after_num < n and data[after_num] == 0x20 else after_num
                doc_end = after_num + count
                if self.is_elc and doc_start <= doc_end:
                    doc_bytes = data[doc_start:doc_end]
                    if doc_bytes.endswith(b"\x1f"):
                        doc_bytes = doc_bytes[:-1]
                    self.docstrings[doc_start] = doc_bytes
                self.skip_comments += 1
                pos = after_num + count
            else:
                break
        self.pos = pos

    def read_all(self) -> list[Any]:
        forms: list[Any] = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n:
                break
            obj = self.read_form()
            if obj is DOT_TOKEN:
                raise self._err("unexpected '.' at top level")
            forms.append(obj)
        return forms

    def _read_string_bytes(self) -> bytes:
        data = self.data
        n = self.n
        pos = self.pos
        if pos >= n or data[pos] != 0x22:
            raise self._err("expected '\"'")
        pos += 1
        out: list[bytes] = []
        while pos < n:
            m = _STR_SIMPLE_CHUNK.match(data, pos)
            if m:
                out.append(m.group(0))
                pos = m.end()
                if pos >= n:
                    break
            b = data[pos]
            if b == 0x22:  # closing quote
                self.pos = pos + 1
                return b"".join(out)
            if b == 0x5C:  # backslash escape
                pos += 1
                if pos >= n:
                    raise self._err("unterminated escape in string", pos)
                esc = data[pos]
                if esc == 0x0A:  # escaped newline (line continuation)
                    pos += 1
                elif esc == 0x20:  # escaped space (ignored)
                    pos += 1
                elif esc == 0x6E:  # \n
                    out.append(b"\n")
                    pos += 1
                elif esc == 0x74:  # \t
                    out.append(b"\t")
                    pos += 1
                elif esc == 0x72:  # \r
                    out.append(b"\r")
                    pos += 1
                elif esc == 0x66:  # \f
                    out.append(b"\f")
                    pos += 1
                elif esc == 0x76:  # \v
                    out.append(b"\v")
                    pos += 1
                elif esc == 0x61:  # \a
                    out.append(b"\a")
                    pos += 1
                elif esc == 0x62:  # \b
                    out.append(b"\b")
                    pos += 1
                elif esc == 0x65:  # \e
                    out.append(b"\x1b")
                    pos += 1
                elif esc == 0x73:  # \s
                    out.append(b" ")
                    pos += 1
                elif esc == 0x64:  # \d
                    out.append(b"\x7f")
                    pos += 1
                elif 0x30 <= esc <= 0x37:  # octal \OOO
                    om = _CHAR_OCT.match(data, pos)
                    val = int(om.group(0), 8)
                    out.append(bytes((val & 0xFF,)))
                    pos = om.end()
                elif esc == 0x78:  # \xHEX (variable length in Elisp)
                    pos += 1
                    hm = _CHAR_HEX.match(data, pos)
                    if not hm:
                        out.append(b"x")
                    else:
                        val = int(hm.group(0), 16)
                        if val < 256:
                            out.append(bytes((val,)))
                        else:
                            out.append(chr(val & 0x10FFFF).encode("utf-8", "replace"))
                        pos = hm.end()
                elif esc == 0x75:  # \uXXXX
                    pos += 1
                    hex_bytes = data[pos : pos + 4]
                    if len(hex_bytes) == 4 and _CHAR_HEX.fullmatch(hex_bytes):
                        val = int(hex_bytes, 16)
                        pos += 4
                        if val <= 0x10FFFF and not (0xD800 <= val <= 0xDFFF):
                            out.append(chr(val).encode("utf-8"))
                        else:
                            out.append(b"?")
                    else:
                        out.append(b"u")
                elif esc == 0x55:  # \UXXXXXXXX
                    pos += 1
                    hex_bytes = data[pos : pos + 8]
                    if len(hex_bytes) == 8 and _CHAR_HEX.fullmatch(hex_bytes):
                        val = int(hex_bytes, 16)
                        pos += 8
                        if val <= 0x10FFFF and not (0xD800 <= val <= 0xDFFF):
                            out.append(chr(val).encode("utf-8"))
                        else:
                            out.append(b"?")
                    else:
                        out.append(b"U")
                elif esc == 0x4E and pos + 1 < n and data[pos + 1] == 0x7B:  # \N{...}
                    close = data.find(b"}", pos + 2)
                    if close == -1:
                        raise self._err("unterminated \\N{...} escape", pos)
                    out.append(b"?")
                    pos = close + 1
                elif esc in (0x43, 0x4D, 0x53, 0x48, 0x41) and pos + 1 < n and data[pos + 1] == 0x2D:
                    # \C-, \M-, \S-, \H-, \A- modifiers
                    pos += 2
                    if pos < n and data[pos] == 0x5C:
                        # consume next escaped char crudely
                        pos += 1
                        if pos < n:
                            out.append(bytes((data[pos] & 0xFF,)))
                            pos += 1
                    elif pos < n:
                        ch = data[pos]
                        if esc == 0x43:
                            out.append(bytes((ch & 0x1F,)))
                        elif esc == 0x4D:
                            out.append(bytes((ch | 0x80,)))
                        else:
                            out.append(bytes((ch,)))
                        pos += 1
                elif esc == 0x5E:  # \^X control char
                    pos += 1
                    if pos < n:
                        ch = data[pos]
                        out.append(bytes((0x7F if ch == 0x3F else ch & 0x1F,)))
                        pos += 1
                else:
                    out.append(bytes((esc,)))
                    pos += 1
            else:
                out.append(bytes((b,)))
                pos += 1
        raise self._err("unterminated string literal", self.pos)

    def _read_char_literal(self) -> int:
        data = self.data
        n = self.n
        pos = self.pos + 1  # skip '?'
        if pos >= n:
            raise self._err("unterminated character literal", self.pos)
        b = data[pos]
        if b != 0x5C:  # not backslash
            # Handle multibyte UTF-8 character safely
            if b < 0x80:
                self.pos = pos + 1
                return b
            end = pos + 1
            while end < n and (data[end] & 0xC0) == 0x80:
                end += 1
            ch_s = data[pos:end].decode("utf-8", errors="replace")
            self.pos = end
            return ord(ch_s[0]) if ch_s else b
        pos += 1
        if pos >= n:
            raise self._err("unterminated escaped character literal", self.pos)
        bits = 0
        # Handle chained modifiers like \C-\M-\S-x
        while pos < n:
            esc = data[pos]
            if esc in (0x43, 0x4D, 0x53, 0x48, 0x41) and pos + 1 < n and data[pos + 1] == 0x2D:
                if esc == 0x43:
                    bits |= 1 << 26
                elif esc == 0x4D:
                    bits |= 1 << 27
                elif esc == 0x53:
                    bits |= 1 << 23
                elif esc == 0x48:
                    bits |= 1 << 24
                elif esc == 0x41:
                    bits |= 1 << 22
                pos += 2
                if pos < n and data[pos] == 0x5C:
                    pos += 1
                    continue
                if pos < n:
                    val = data[pos]
                    self.pos = pos + 1
                    return bits | val
                raise self._err("unterminated modifier character literal", self.pos)
            if esc == 0x5E:  # \^
                pos += 1
                if pos < n and data[pos] == 0x5C:
                    pos += 1
                    continue
                if pos < n:
                    ch = data[pos]
                    self.pos = pos + 1
                    return bits | (0x7F if ch == 0x3F else ch & 0x1F)
                raise self._err("unterminated \\^ character literal", self.pos)
            if esc == 0x78:  # \xHEX
                pos += 1
                hm = _CHAR_HEX.match(data, pos)
                val = int(hm.group(0), 16) if hm else ord("x")
                self.pos = hm.end() if hm else pos
                return bits | val
            if esc == 0x75:  # \uXXXX
                pos += 1
                hb = data[pos : pos + 4]
                if len(hb) == 4 and _CHAR_HEX.fullmatch(hb):
                    self.pos = pos + 4
                    return bits | int(hb, 16)
                self.pos = pos
                return bits | ord("u")
            if esc == 0x55:  # \UXXXXXXXX
                pos += 1
                hb = data[pos : pos + 8]
                if len(hb) == 8 and _CHAR_HEX.fullmatch(hb):
                    self.pos = pos + 8
                    return bits | int(hb, 16)
                self.pos = pos
                return bits | ord("U")
            if esc == 0x4E and pos + 1 < n and data[pos + 1] == 0x7B:  # \N{...}
                close = data.find(b"}", pos + 2)
                if close == -1:
                    raise self._err("unterminated \\N{...} char literal", pos)
                self.pos = close + 1
                return bits | 0x3F
            if 0x30 <= esc <= 0x37:  # octal
                om = _CHAR_OCT.match(data, pos)
                self.pos = om.end()
                return bits | int(om.group(0), 8)
            simple = {
                0x6E: 10, 0x74: 9, 0x72: 13, 0x66: 12, 0x76: 11,
                0x61: 7, 0x62: 8, 0x65: 27, 0x73: 32, 0x64: 127,
            }
            if esc in simple:
                self.pos = pos + 1
                return bits | simple[esc]
            if esc < 0x80:
                self.pos = pos + 1
                return bits | esc
            end = pos + 1
            while end < n and (data[end] & 0xC0) == 0x80:
                end += 1
            ch_s = data[pos:end].decode("utf-8", errors="replace")
            self.pos = end
            return bits | (ord(ch_s[0]) if ch_s else esc)
        raise self._err("unterminated character literal", self.pos)

    def _read_symbol_or_number(self) -> Any:
        data = self.data
        n = self.n
        pos = self.pos
        escaped = False
        parts: list[bytes] = []
        while pos < n:
            m = _SYM_CHUNK.match(data, pos)
            if m:
                parts.append(m.group(0))
                pos = m.end()
            if pos < n and data[pos] == 0x5C:  # '\'
                escaped = True
                pos += 1
                if pos >= n:
                    raise self._err("trailing backslash in symbol", pos)
                parts.append(data[pos : pos + 1])
                pos += 1
                continue
            break
        self.pos = pos
        raw = b"".join(parts)
        if not raw:
            raise self._err(f"unexpected byte 0x{data[pos]:02x}", pos)
        if not escaped:
            if raw == b".":
                return DOT_TOKEN
            b0 = raw[0]
            if (0x30 <= b0 <= 0x39) or b0 in (0x2B, 0x2D, 0x2E):
                if _INT_RE.fullmatch(raw):
                    return int(raw)
                # Elisp allows trailing '.' on integers (e.g., 10.)
                if raw.endswith(b".") and len(raw) > 1 and _INT_RE.fullmatch(raw[:-1]):
                    return int(raw[:-1])
                if _FLOAT_RE.fullmatch(raw):
                    try:
                        return float(raw)
                    except ValueError:
                        pass
                # Special float literals 1.0e+INF, -1.0e+INF, 0.0e+NaN handled via hash or below
        return Sym(raw.decode("utf-8", errors="surrogateescape"))

    def _read_list(self) -> Any:
        start = self.pos
        self.pos += 1  # '('
        items: list[Any] = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n:
                raise self._err("unterminated list '('", start)
            if self.data[self.pos] == 0x29:  # ')'
                self.pos += 1
                return items
            elem = self.read_form()
            if elem is DOT_TOKEN:
                if not items:
                    raise self._err("invalid dotted pair with no car", self.pos)
                self._skip_ws_and_comments()
                tail = self.read_form()
                if tail is DOT_TOKEN:
                    raise self._err("unexpected second '.' in list", self.pos)
                self._skip_ws_and_comments()
                if self.pos >= self.n or self.data[self.pos] != 0x29:
                    raise self._err("expected ')' after dotted-pair cdr", start)
                self.pos += 1
                if isinstance(tail, list):
                    return items + tail
                if isinstance(tail, Sym) and tail.name == "nil":
                    return items
                return DottedPair(items, tail)
            items.append(elem)

    def _read_vector(self) -> list[Any]:
        start = self.pos
        self.pos += 1  # '['
        items: list[Any] = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n:
                raise self._err("unterminated vector '['", start)
            if self.data[self.pos] == 0x5D:  # ']'
                self.pos += 1
                return items
            elem = self.read_form()
            if elem is DOT_TOKEN:
                raise self._err("unexpected '.' inside vector", self.pos)
            items.append(elem)

    def _read_hash(self) -> Any:
        data = self.data
        n = self.n
        start = self.pos
        self.pos += 1  # '#'
        if self.pos >= n:
            raise self._err("unexpected EOF after '#'", start)
        b = data[self.pos]
        if b == 0x24:  # '#$'
            self.pos += 1
            return LOAD_FILE_NAME
        if b == 0x27:  # "#'"
            self.pos += 1
            return [Sym("function"), self.read_form()]
        if b == 0x5B:  # '#[' byte-code object
            slots = self._read_vector()
            return ByteCodeLit(slots)
        if b == 0x3A:  # '#:' uninterned symbol
            self.pos += 1
            if self.pos >= n or data[self.pos] in (0x20, 0x09, 0x0A, 0x0D, 0x29, 0x5D):
                return Sym("", uninterned=True)
            obj = self._read_symbol_or_number()
            if isinstance(obj, Sym):
                return Sym(obj.name, uninterned=True)
            return Sym(str(obj), uninterned=True)
        if b == 0x23:  # '##' empty interned symbol
            self.pos += 1
            return Sym("")
        if b == 0x73:  # '#s(...)' record / hash-table literal
            self.pos += 1
            if self.pos < n and data[self.pos] == 0x28:
                return RecordLit(self._read_list())
            raise self._err("expected '(' after '#s'", start)
        if b == 0x28:  # '#(...)' propertized string
            lst = self._read_list()
            if isinstance(lst, list) and lst and isinstance(lst[0], RawStr):
                return PropertizedStr(lst[0].data, lst[1:])
            return lst
        if b == 0x5E:  # '#^[...]' or '#^^[...]' char-table / sub-char-table
            self.pos += 1
            if self.pos < n and data[self.pos] == 0x5E:
                self.pos += 1
            self._skip_ws_and_comments()
            if self.pos < n and data[self.pos] == 0x5B:
                return CharTableLit(self._read_vector())
            raise self._err("expected '[' after '#^'", start)
        if b == 0x26:  # '#&N"..."' bool-vector
            self.pos += 1
            m = _SKIP_INT.match(data, self.pos)
            if not m:
                raise self._err("invalid '#&' bool-vector length", start)
            nbits = int(m.group(0))
            self.pos = m.end()
            s = self._read_string_bytes()
            return BoolVecLit(nbits, s)
        if b == 0x78 or b == 0x58:  # '#xHEX'
            self.pos += 1
            m = _RADIX_DIGITS.match(data, self.pos)
            if not m:
                raise self._err("invalid '#x' hex literal", start)
            self.pos = m.end()
            return int(m.group(0), 16)
        if b == 0x6F or b == 0x4F:  # '#oOCT'
            self.pos += 1
            m = _RADIX_DIGITS.match(data, self.pos)
            if not m:
                raise self._err("invalid '#o' octal literal", start)
            self.pos = m.end()
            return int(m.group(0), 8)
        if b == 0x62 or b == 0x42:  # '#bBIN'
            self.pos += 1
            m = _RADIX_DIGITS.match(data, self.pos)
            if not m:
                raise self._err("invalid '#b' binary literal", start)
            self.pos = m.end()
            return int(m.group(0), 2)
        if 0x30 <= b <= 0x39:  # '#N=', '#N#', '#RADIXrVAL'
            m = _SKIP_INT.match(data, self.pos)
            num = int(m.group(0))
            self.pos = m.end()
            if self.pos >= n:
                raise self._err("unexpected EOF after '#<digits>'", start)
            nxt = data[self.pos]
            if nxt == 0x3D:  # '#N=' define shared label
                self.pos += 1
                self.labels[num] = Placeholder(num)
                val = self.read_form()
                self.labels[num] = val
                return val
            if nxt == 0x23:  # '#N#' reference shared label
                self.pos += 1
                return self.labels.get(num, Placeholder(num))
            if nxt in (0x72, 0x52):  # '#RADIXrDIGITS'
                self.pos += 1
                dm = _RADIX_DIGITS.match(data, self.pos)
                if not dm or not (2 <= num <= 36):
                    raise self._err(f"invalid radix literal '#{num}r'", start)
                self.pos = dm.end()
                return int(dm.group(0), num)
            raise self._err(f"unexpected character {chr(nxt)!r} after '#{num}'", start)
        if b == 0x21:  # shebang line '#!'
            nl = data.find(b"\n", self.pos)
            self.pos = n if nl == -1 else nl + 1
            self._skip_ws_and_comments()
            if self.pos >= n:
                return Sym("nil")
            return self.read_form()
        if b == 0x70:  # '#p' path/etc. rare reader extension
            self.pos += 1
            return self.read_form()
        if b == 0x29 or b == 0x5D:
            raise self._err(f"unexpected '#{chr(b)}'", start)
        raise self._err(f"unsupported '#' reader macro: '#{chr(b)}'", start)

    def read_form(self) -> Any:
        self._skip_ws_and_comments()
        if self.pos >= self.n:
            raise self._err("unexpected EOF while reading form")
        self._depth += 1
        if self._depth > self._max_depth:
            raise self._err(f"nesting depth exceeded {self._max_depth}")
        try:
            b = self.data[self.pos]
            if b == 0x28:  # '('
                return self._read_list()
            if b == 0x5B:  # '['
                return self._read_vector()
            if b == 0x22:  # '"'
                return RawStr(self._read_string_bytes())
            if b == 0x27:  # "'"
                self.pos += 1
                return [Sym("quote"), self.read_form()]
            if b == 0x60:  # '`'
                self.pos += 1
                return [Sym("`"), self.read_form()]
            if b == 0x2C:  # ',' or ',@'
                self.pos += 1
                if self.pos < self.n and self.data[self.pos] == 0x40:
                    self.pos += 1
                    return [Sym(",@"), self.read_form()]
                return [Sym(","), self.read_form()]
            if b == 0x23:  # '#'
                return self._read_hash()
            if b == 0x3F:  # '?'
                return self._read_char_literal()
            if b == 0x29:
                raise self._err("unmatched ')'")
            if b == 0x5D:
                raise self._err("unmatched ']'")
            return self._read_symbol_or_number()
        finally:
            self._depth -= 1


# ---------------------------------------------------------------------------
# Artifact extraction from parsed .elc and .el forms
# ---------------------------------------------------------------------------


def _collect_const_symbols(obj: Any, out: set[str], seen: set[int]) -> None:
    oid = id(obj)
    if oid in seen:
        return
    if isinstance(obj, Sym):
        if not obj.uninterned and obj.name:
            out.add(obj.name)
        return
    if isinstance(obj, (int, float, RawStr, BoolVecLit, LoadFileName, Placeholder, str, bytes)):
        return
    seen.add(oid)
    if isinstance(obj, list):
        for item in obj:
            _collect_const_symbols(item, out, seen)
    elif isinstance(obj, DottedPair):
        for item in obj.items:
            _collect_const_symbols(item, out, seen)
        _collect_const_symbols(obj.tail, out, seen)
    elif isinstance(obj, ByteCodeLit):
        # Recurse into constant vector (index 2) if present
        if len(obj.slots) >= 3 and isinstance(obj.slots[2], list):
            _collect_const_symbols(obj.slots[2], out, seen)
    elif isinstance(obj, RecordLit):
        for item in obj.slots:
            _collect_const_symbols(item, out, seen)
    elif isinstance(obj, CharTableLit):
        for item in obj.slots:
            _collect_const_symbols(item, out, seen)


def _is_dynamic_doc_ref(obj: Any) -> int | None:
    """Return byte offset POS if obj is (#$ . POS), else None."""
    if isinstance(obj, DottedPair) and len(obj.items) == 1:
        if obj.items[0] is LOAD_FILE_NAME and isinstance(obj.tail, int):
            return obj.tail
    return None


@dataclasses.dataclass(slots=True)
class ExtractedDef:
    name: str
    kind: str  # "defun" | "defmacro" | "alias" | "defvar" | "defconst" | "defcustom" | "provide" | "require" | "autoload"
    arity: tuple[int, int | None] | None = None
    doc_kind: str = "none"  # "none" | "inline" | "dynamic"
    doc_resolved: bool = False
    bytecode_len: int = 0
    call_targets: list[str] = dataclasses.field(default_factory=list)
    sig_hash: str = ""

    def finalize_hash(self) -> None:
        h = hashlib.sha256()
        h.update(f"{self.name}|{self.kind}|{self.arity}|{self.bytecode_len}".encode("utf-8"))
        self.sig_hash = h.hexdigest()[:16]


@dataclasses.dataclass(slots=True)
class ParsedFileSummary:
    path: str
    sha256: str
    size_bytes: int
    version: int | None
    lexical_cookie: bool | None
    skip_comments: int
    dynamic_doc_refs: int
    dynamic_doc_resolved: int
    defs: dict[str, ExtractedDef]  # keyed by "kind:name" or function name map separately
    functions: dict[str, ExtractedDef]
    vars: dict[str, ExtractedDef]
    provides: list[str]
    requires: list[str]
    autoloads: list[str]
    bytecode_objects: int
    const_symbols: set[str]
    call_targets: list[str]
    top_level_forms: int


def parse_elc_file(path: str, raw: bytes | None = None) -> ParsedFileSummary:
    if raw is None:
        with open(path, "rb") as fh:
            raw = fh.read()
    file_hash = hashlib.sha256(raw).hexdigest()
    reader = ElispByteReader(raw, path=path, is_elc=True)
    reader.parse_elc_header()
    forms = reader.read_all()

    defs: dict[str, ExtractedDef] = {}
    functions: dict[str, ExtractedDef] = {}
    vars_map: dict[str, ExtractedDef] = {}
    provides: list[str] = []
    requires: list[str] = []
    autoloads: list[str] = []
    const_symbols: set[str] = set()
    all_call_targets: list[str] = []
    bytecode_objects = 0
    dyn_refs = 0
    dyn_resolved = 0
    seen_ids: set[int] = set()

    def record_dyn_doc(doc_obj: Any) -> tuple[str, bool]:
        nonlocal dyn_refs, dyn_resolved
        off = _is_dynamic_doc_ref(doc_obj)
        if off is not None:
            dyn_refs += 1
            if off in reader.docstrings:
                dyn_resolved += 1
                return ("dynamic", True)
            return ("dynamic", False)
        if isinstance(doc_obj, RawStr):
            return ("inline", True)
        return ("none", False)

    def handle_bytecode_def(name: str, kind: str, bc: ByteCodeLit) -> None:
        nonlocal bytecode_objects
        bytecode_objects += 1
        arity = decode_bytecode_arity(bc.slots[0]) if len(bc.slots) >= 1 else None
        bc_bytes = bc.slots[1].data if len(bc.slots) >= 2 and isinstance(bc.slots[1], RawStr) else b""
        consts = bc.slots[2] if len(bc.slots) >= 3 and isinstance(bc.slots[2], list) else []
        doc_kind, doc_res = ("none", False)
        if len(bc.slots) >= 5:
            doc_kind, doc_res = record_dyn_doc(bc.slots[4])
        # Extract constant symbols and bytecode call targets
        _collect_const_symbols(consts, const_symbols, seen_ids)
        targets, _ = scan_bytecode_calls(bc_bytes, consts, collect_toplevel=False)
        all_call_targets.extend(targets)
        # Recursively inspect nested ByteCodeLit objects (e.g., closures inside constants)
        for c in consts:
            if isinstance(c, ByteCodeLit):
                bytecode_objects += 1
                c_bytes = c.slots[1].data if len(c.slots) >= 2 and isinstance(c.slots[1], RawStr) else b""
                c_consts = c.slots[2] if len(c.slots) >= 3 and isinstance(c.slots[2], list) else []
                c_targets, _ = scan_bytecode_calls(c_bytes, c_consts, collect_toplevel=False)
                all_call_targets.extend(c_targets)
        ed = ExtractedDef(
            name=name,
            kind=kind,
            arity=arity,
            doc_kind=doc_kind,
            doc_resolved=doc_res,
            bytecode_len=len(bc_bytes),
            call_targets=targets,
        )
        ed.finalize_hash()
        defs[f"{kind}:{name}"] = ed
        functions[name] = ed

    def handle_call(head: str, args: list[Any]) -> None:
        nonlocal dyn_refs, dyn_resolved
        if head in ("defalias", "fset") and len(args) >= 2:
            name = _quoted_sym_name(args[0]) or _safe_sym_name(args[0])
            if not name:
                return
            val = _unwrap_quote(args[1])
            if isinstance(val, ByteCodeLit):
                handle_bytecode_def(name, "defun", val)
            elif (
                isinstance(val, DottedPair)
                and len(val.items) == 1
                and _safe_sym_name(val.items[0]) == "macro"
                and isinstance(val.tail, ByteCodeLit)
            ):
                handle_bytecode_def(name, "defmacro", val.tail)
            elif (
                isinstance(val, list)
                and len(val) >= 2
                and _safe_sym_name(val[0]) == "macro"
                and _safe_sym_name(val[1]) == "lambda"
            ):
                arity = decode_lambda_list_arity(val[2]) if len(val) >= 3 else None
                ed = ExtractedDef(name=name, kind="defmacro", arity=arity)
                ed.finalize_hash()
                defs[f"defmacro:{name}"] = ed
                functions[name] = ed
            elif (
                isinstance(val, list)
                and len(val) >= 2
                and _safe_sym_name(val[0]) == "lambda"
            ):
                arity = decode_lambda_list_arity(val[1])
                ed = ExtractedDef(name=name, kind="defun", arity=arity)
                ed.finalize_hash()
                defs[f"defun:{name}"] = ed
                functions[name] = ed
            else:
                ed = ExtractedDef(name=name, kind="alias")
                ed.finalize_hash()
                defs[f"alias:{name}"] = ed
                functions[name] = ed
            if len(args) >= 3:
                record_dyn_doc(args[2])
        elif head in ("defvar", "defconst") and len(args) >= 1:
            name = _safe_sym_name(args[0]) or _quoted_sym_name(args[0])
            if not name:
                return
            doc_kind, doc_res = record_dyn_doc(args[2]) if len(args) >= 3 else ("none", False)
            ed = ExtractedDef(name=name, kind=head, doc_kind=doc_kind, doc_resolved=doc_res)
            ed.finalize_hash()
            defs[f"{head}:{name}"] = ed
            vars_map[name] = ed
        elif head == "custom-declare-variable" and len(args) >= 1:
            name = _quoted_sym_name(args[0]) or _safe_sym_name(args[0])
            if not name:
                return
            doc_kind, doc_res = record_dyn_doc(args[2]) if len(args) >= 3 else ("none", False)
            ed = ExtractedDef(name=name, kind="defcustom", doc_kind=doc_kind, doc_resolved=doc_res)
            ed.finalize_hash()
            defs[f"defcustom:{name}"] = ed
            vars_map[name] = ed
        elif head == "provide" and len(args) >= 1:
            feat = _quoted_sym_name(args[0]) or _safe_sym_name(args[0])
            if feat:
                provides.append(feat)
                ed = ExtractedDef(name=feat, kind="provide")
                ed.finalize_hash()
                defs[f"provide:{feat}"] = ed
        elif head == "require" and len(args) >= 1:
            feat = _quoted_sym_name(args[0]) or _safe_sym_name(args[0])
            if feat:
                requires.append(feat)
                ed = ExtractedDef(name=feat, kind="require")
                ed.finalize_hash()
                defs[f"require:{feat}"] = ed
        elif head == "autoload" and len(args) >= 1:
            name = _quoted_sym_name(args[0]) or _safe_sym_name(args[0])
            if name:
                autoloads.append(name)
                ed = ExtractedDef(name=name, kind="autoload")
                ed.finalize_hash()
                defs[f"autoload:{name}"] = ed

    for form in forms:
        if not isinstance(form, list) or not form:
            continue
        head = _safe_sym_name(form[0])
        if not head:
            continue
        if head == "byte-code" and len(form) >= 3:
            bc_bytes = form[1].data if isinstance(form[1], RawStr) else b""
            consts = form[2] if isinstance(form[2], list) else []
            bytecode_objects += 1
            _collect_const_symbols(consts, const_symbols, seen_ids)
            targets, top_calls = scan_bytecode_calls(bc_bytes, consts, collect_toplevel=True)
            all_call_targets.extend(targets)
            # Check dynamic-doc references inside top-level byte-code constants
            for c in consts:
                if _is_dynamic_doc_ref(c) is not None:
                    record_dyn_doc(c)
                elif isinstance(c, ByteCodeLit):
                    bytecode_objects += 1
                    c_bytes = c.slots[1].data if len(c.slots) >= 2 and isinstance(c.slots[1], RawStr) else b""
                    c_consts = c.slots[2] if len(c.slots) >= 3 and isinstance(c.slots[2], list) else []
                    c_targets, _ = scan_bytecode_calls(c_bytes, c_consts, collect_toplevel=False)
                    all_call_targets.extend(c_targets)
            for cname, cargs in top_calls:
                handle_call(cname, cargs)
        else:
            handle_call(head, form[1:])

    return ParsedFileSummary(
        path=path,
        sha256=file_hash,
        size_bytes=len(raw),
        version=reader.version,
        lexical_cookie=reader.lexical_cookie,
        skip_comments=reader.skip_comments,
        dynamic_doc_refs=dyn_refs,
        dynamic_doc_resolved=dyn_resolved,
        defs=defs,
        functions=functions,
        vars=vars_map,
        provides=provides,
        requires=requires,
        autoloads=autoloads,
        bytecode_objects=bytecode_objects,
        const_symbols=const_symbols,
        call_targets=all_call_targets,
        top_level_forms=len(forms),
    )


def parse_el_file(path: str, raw: bytes | None = None) -> ParsedFileSummary:
    if raw is None:
        with open(path, "rb") as fh:
            raw = fh.read()
    file_hash = hashlib.sha256(raw).hexdigest()
    reader = ElispByteReader(raw, path=path, is_elc=False)
    reader.parse_el_header_cookie()
    forms = reader.read_all()

    defs: dict[str, ExtractedDef] = {}
    functions: dict[str, ExtractedDef] = {}
    vars_map: dict[str, ExtractedDef] = {}
    provides: list[str] = []
    requires: list[str] = []
    autoloads: list[str] = []

    def walk_forms(seq: list[Any]) -> None:
        for form in seq:
            if not isinstance(form, list) or not form:
                continue
            head = _safe_sym_name(form[0])
            if not head:
                continue
            if head in ("progn", "eval-and-compile") and len(form) >= 2:
                walk_forms(form[1:])
                continue
            if head in ("defun", "defsubst", "defun*") and len(form) >= 3:
                name = _safe_sym_name(form[1])
                if not name:
                    continue
                arity = decode_lambda_list_arity(form[2])
                ed = ExtractedDef(name=name, kind="defun", arity=arity)
                ed.finalize_hash()
                defs[f"defun:{name}"] = ed
                functions[name] = ed
            elif head in ("defmacro", "defmacro*") and len(form) >= 3:
                name = _safe_sym_name(form[1])
                if not name:
                    continue
                arity = decode_lambda_list_arity(form[2])
                ed = ExtractedDef(name=name, kind="defmacro", arity=arity)
                ed.finalize_hash()
                defs[f"defmacro:{name}"] = ed
                functions[name] = ed
            elif head in ("defalias", "fset") and len(form) >= 3:
                name = _quoted_sym_name(form[1]) or _safe_sym_name(form[1])
                if not name:
                    continue
                ed = ExtractedDef(name=name, kind="alias")
                ed.finalize_hash()
                defs[f"alias:{name}"] = ed
                functions[name] = ed
            elif head in ("defvar", "defvar-local", "defconst", "defcustom") and len(form) >= 2:
                name = _safe_sym_name(form[1])
                if not name:
                    continue
                kind = "defcustom" if head == "defcustom" else ("defconst" if head == "defconst" else "defvar")
                ed = ExtractedDef(name=name, kind=kind)
                ed.finalize_hash()
                defs[f"{kind}:{name}"] = ed
                vars_map[name] = ed
            elif head == "provide" and len(form) >= 2:
                feat = _quoted_sym_name(form[1]) or _safe_sym_name(form[1])
                if feat:
                    provides.append(feat)
                    ed = ExtractedDef(name=feat, kind="provide")
                    ed.finalize_hash()
                    defs[f"provide:{feat}"] = ed
            elif head == "require" and len(form) >= 2:
                feat = _quoted_sym_name(form[1]) or _safe_sym_name(form[1])
                if feat:
                    requires.append(feat)
                    ed = ExtractedDef(name=feat, kind="require")
                    ed.finalize_hash()
                    defs[f"require:{feat}"] = ed
            elif head == "autoload" and len(form) >= 2:
                name = _quoted_sym_name(form[1]) or _safe_sym_name(form[1])
                if name:
                    autoloads.append(name)
                    ed = ExtractedDef(name=name, kind="autoload")
                    ed.finalize_hash()
                    defs[f"autoload:{name}"] = ed

    walk_forms(forms)

    return ParsedFileSummary(
        path=path,
        sha256=file_hash,
        size_bytes=len(raw),
        version=None,
        lexical_cookie=reader.lexical_cookie,
        skip_comments=0,
        dynamic_doc_refs=0,
        dynamic_doc_resolved=0,
        defs=defs,
        functions=functions,
        vars=vars_map,
        provides=provides,
        requires=requires,
        autoloads=autoloads,
        bytecode_objects=0,
        const_symbols=set(),
        call_targets=[],
        top_level_forms=len(forms),
    )


# ---------------------------------------------------------------------------
# Three-way drift detection: Disk (.el) vs Compiled (.elc) vs Live (obarray)
# ---------------------------------------------------------------------------


_LIVE_PROBE_ELISP = r"""
(progn
  (setq load-path (cons %LOAD_DIR% load-path))
  (load %FEATURE% nil t)
  %PATCH_FORM%
  (let ((entries '()))
    (dolist (sym %SYMS%)
      (let* ((fbound (fboundp sym))
             (fn (and fbound (symbol-function sym)))
             (advised (and fbound (fboundp 'advice--p) (advice--p fn)))
             (is-bc (and fbound (fboundp 'byte-code-function-p) (byte-code-function-p fn)))
             (is-mac (and (consp fn) (eq (car fn) 'macro)))
             (arity (and fbound (func-arity sym)))
             (amin (and (consp arity) (car arity)))
             (amax (and (consp arity) (if (symbolp (cdr arity)) (symbol-name (cdr arity)) (cdr arity))))
             (bc-len (if (and is-bc (fboundp 'aref)) (length (aref fn 1)) 0)))
        (setq entries
              (cons (format "%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s"
                            (symbol-name sym)
                            (if fbound 1 0)
                            (if is-mac 1 0)
                            (if is-bc 1 0)
                            (if advised 1 0)
                            (if amin amin -1)
                            (if amax amax "none")
                            bc-len)
                    entries))))
    (princ (concat "FLP_LIVE_BEGIN\n" (mapconcat 'identity (nreverse entries) "\n") "\nFLP_LIVE_END\n"))))
"""


def _elisp_quote_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def probe_live_obarray(
    binary: str,
    load_dir: str,
    feature: str,
    symbols: list[str],
    patch_form: str = "nil",
    timeout_s: int = 30,
) -> dict[str, Any]:
    sym_list = "'(" + " ".join(symbols) + ")"
    elisp = (
        _LIVE_PROBE_ELISP
        .replace("%LOAD_DIR%", _elisp_quote_str(load_dir))
        .replace("%FEATURE%", _elisp_quote_str(feature))
        .replace("%PATCH_FORM%", patch_form)
        .replace("%SYMS%", sym_list)
    )
    cmd = [binary, "-Q", "--batch", "--eval", elisp]
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except Exception as exc:
        return {"ok": False, "binary": binary, "error": str(exc), "symbols": {}}
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    out = proc.stdout
    b_idx = out.find("FLP_LIVE_BEGIN\n")
    e_idx = out.find("\nFLP_LIVE_END")
    if proc.returncode != 0 or b_idx == -1 or e_idx == -1:
        return {
            "ok": False,
            "binary": binary,
            "returncode": proc.returncode,
            "elapsed_ms": elapsed_ms,
            "stderr": proc.stderr[-500:],
            "stdout": out[-500:],
            "symbols": {},
        }
    body = out[b_idx + len("FLP_LIVE_BEGIN\n") : e_idx].strip()
    syms: dict[str, dict[str, Any]] = {}
    for line in body.splitlines():
        parts = line.split("\t")
        if len(parts) != 8:
            continue
        name, fb, mac, bc, adv, amin, amax, bclen = parts
        lo = int(amin)
        hi: int | str | None
        if amax == "none":
            hi = None
        elif amax == "many":
            hi = "many"
        else:
            hi = int(amax)
        arity: list[int | str] | None = [lo, hi] if (lo >= 0 and hi is not None) else None
        syms[name] = {
            "fbound": fb == "1",
            "is_macro": mac == "1",
            "is_bytecode": bc == "1",
            "advised": adv == "1",
            "arity": arity,
            "bytecode_len": int(bclen),
        }
    return {
        "ok": True,
        "binary": binary,
        "elapsed_ms": elapsed_ms,
        "symbols": syms,
    }


def detect_three_way_drift(
    el_path: str,
    elc_path: str,
    live_probe: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare Disk (.el) vs Compiled (.elc) vs Live (obarray) and report all drifts."""
    drifts: list[dict[str, Any]] = []
    el_summary: ParsedFileSummary | None = None
    elc_summary: ParsedFileSummary | None = None
    el_error: dict[str, Any] | None = None
    elc_error: dict[str, Any] | None = None

    try:
        el_summary = parse_el_file(el_path)
    except ElcParseError as exc:
        el_error = exc.to_dict()
        drifts.append({"kind": "corrupt_el", "detail": el_error})

    try:
        elc_summary = parse_elc_file(elc_path)
    except ElcParseError as exc:
        elc_error = exc.to_dict()
        drifts.append({"kind": "corrupt_elc", "detail": elc_error})

    el_mtime = os.path.getmtime(el_path) if os.path.exists(el_path) else None
    elc_mtime = os.path.getmtime(elc_path) if os.path.exists(elc_path) else None

    if el_summary and elc_summary:
        if el_mtime is not None and elc_mtime is not None and el_mtime > elc_mtime:
            drifts.append(
                {
                    "kind": "stale_elc_mtime",
                    "el_mtime": el_mtime,
                    "elc_mtime": elc_mtime,
                    "el_sha256": el_summary.sha256[:16],
                    "elc_sha256": elc_summary.sha256[:16],
                }
            )
        el_fns = el_summary.functions
        elc_fns = elc_summary.functions
        for name in sorted(set(el_fns) | set(elc_fns)):
            in_el = name in el_fns
            in_elc = name in elc_fns
            if in_el and not in_elc:
                drifts.append(
                    {
                        "kind": "el_only_function",
                        "symbol": name,
                        "el_arity": arity_to_json(el_fns[name].arity),
                        "el_hash": el_fns[name].sig_hash,
                    }
                )
            elif in_elc and not in_el:
                drifts.append(
                    {
                        "kind": "elc_only_function",
                        "symbol": name,
                        "elc_arity": arity_to_json(elc_fns[name].arity),
                        "elc_hash": elc_fns[name].sig_hash,
                    }
                )
            else:
                a_el = arity_to_json(el_fns[name].arity)
                a_elc = arity_to_json(elc_fns[name].arity)
                if a_el is not None and a_elc is not None and a_el != a_elc:
                    drifts.append(
                        {
                            "kind": "el_elc_arity_mismatch",
                            "symbol": name,
                            "el_arity": a_el,
                            "elc_arity": a_elc,
                            "el_hash": el_fns[name].sig_hash,
                            "elc_hash": elc_fns[name].sig_hash,
                        }
                    )

    if live_probe and live_probe.get("ok"):
        live_syms = live_probe["symbols"]
        for name, info in sorted(live_syms.items()):
            el_def = el_summary.functions.get(name) if el_summary else None
            elc_def = elc_summary.functions.get(name) if elc_summary else None
            live_ar = info["arity"]
            el_ar = arity_to_json(el_def.arity) if el_def else None
            elc_ar = arity_to_json(elc_def.arity) if elc_def else None

            if el_def and not info["fbound"]:
                drifts.append(
                    {
                        "kind": "live_missing_function",
                        "symbol": name,
                        "el_arity": el_ar,
                        "elc_arity": elc_ar,
                    }
                )
            if info["advised"]:
                drifts.append(
                    {
                        "kind": "live_advice_drift",
                        "symbol": name,
                        "live_arity": live_ar,
                        "el_arity": el_ar,
                        "elc_arity": elc_ar,
                    }
                )
            # Detect live fset/redef divergence vs disk .el and compiled .elc
            diff_el = el_ar is not None and live_ar is not None and live_ar != el_ar
            diff_elc = elc_ar is not None and live_ar is not None and live_ar != elc_ar
            # Even if arity matches, an unadvised bytecode function replaced with interpreted closure drifts
            bc_type_drift = (
                elc_def is not None
                and not info["advised"]
                and elc_def.bytecode_len > 0
                and not info["is_bytecode"]
            )
            bc_len_drift = (
                elc_def is not None
                and not info["advised"]
                and info["is_bytecode"]
                and elc_def.bytecode_len != info["bytecode_len"]
            )
            if diff_el or diff_elc or bc_type_drift or bc_len_drift:
                drifts.append(
                    {
                        "kind": "live_obarray_drift",
                        "symbol": name,
                        "el_arity": el_ar,
                        "elc_arity": elc_ar,
                        "live_arity": live_ar,
                        "elc_bytecode_len": elc_def.bytecode_len if elc_def else None,
                        "live_bytecode_len": info["bytecode_len"],
                        "live_is_bytecode": info["is_bytecode"],
                        "el_hash": el_def.sig_hash if el_def else None,
                        "elc_hash": elc_def.sig_hash if elc_def else None,
                    }
                )

    return {
        "in_sync": len(drifts) == 0,
        "drift_count": len(drifts),
        "drifts": drifts,
        "el_sha256": el_summary.sha256[:16] if el_summary else None,
        "elc_sha256": elc_summary.sha256[:16] if elc_summary else None,
        "el_error": el_error,
        "elc_error": elc_error,
    }


def _byte_compile_temp(emacs_bin: str, el_path: str) -> tuple[bool, str]:
    proc = subprocess.run(
        [emacs_bin, "-Q", "--batch", "-f", "batch-byte-compile", el_path],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    ok = proc.returncode == 0 and os.path.exists(el_path + "c")
    return ok, (proc.stderr or proc.stdout)[-400:]


def run_three_way_drift_suite(emacs_bin: str, bloodmacs_bin: str | None) -> dict[str, Any]:
    pkg_v1 = """\
;;; flp-drift-demo.el --- H06 drift fixture -*- lexical-binding: t; -*-

(defvar flp-drift-version 1
  "Demo version.")

(defun flp-drift-add (a b)
  "Add A and B."
  (+ a b))

(defun flp-drift-greet (name)
  "Greet NAME."
  (concat "hello " name))

(defun flp-drift-helper (x)
  "Double X."
  (* x 2))

(provide 'flp-drift-demo)
;;; flp-drift-demo.el ends here
"""

    pkg_v2_stale = """\
;;; flp-drift-demo.el --- H06 drift fixture -*- lexical-binding: t; -*-

(defvar flp-drift-version 2
  "Demo version bumped.")

(defun flp-drift-add (a b c)
  "Add A, B, and C (arity changed without recompile)."
  (+ a b c))

(defun flp-drift-greet (name)
  "Greet NAME."
  (concat "hello " name))

(defun flp-drift-helper (x)
  "Double X."
  (* x 2))

(defun flp-drift-added (x)
  "Newly added defun missing from stale .elc."
  (1+ x))

(provide 'flp-drift-demo)
;;; flp-drift-demo.el ends here
"""

    syms = ["flp-drift-add", "flp-drift-greet", "flp-drift-helper", "flp-drift-added"]
    patch_form = (
        "(progn "
        "  (fset 'flp-drift-greet (lambda (name &optional title) (concat (or title \"\") name))) "
        "  (advice-add 'flp-drift-helper :around (lambda (orig x) (1+ (funcall orig x)))))"
    )

    results: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="flp-h06-drift-") as td:
        el_path = os.path.join(td, "flp-drift-demo.el")
        elc_path = el_path + "c"
        with open(el_path, "w", encoding="utf-8") as fh:
            fh.write(pkg_v1)

        ok, msg = _byte_compile_temp(emacs_bin, el_path)
        if not ok:
            return {"ok": False, "error": f"batch-byte-compile failed: {msg}"}
        # Make sure mtime ordering is unambiguous
        base_t = time.time() - 10.0
        os.utime(el_path, (base_t, base_t))
        os.utime(elc_path, (base_t + 1.0, base_t + 1.0))
        with open(elc_path, "rb") as fh:
            good_elc_bytes = fh.read()

        # 0. Baseline (in sync)
        live_base_em = probe_live_obarray(emacs_bin, td, "flp-drift-demo", syms[:3])
        base_report = detect_three_way_drift(el_path, elc_path, live_base_em)
        results["baseline_emacs"] = {
            "live_probe": live_base_em,
            "drift": base_report,
            "passed": base_report["in_sync"] and live_base_em["ok"],
        }

        if bloodmacs_bin and os.path.exists(bloodmacs_bin):
            live_base_bm = probe_live_obarray(bloodmacs_bin, td, "flp-drift-demo", syms[:3])
            bm_report = detect_three_way_drift(el_path, elc_path, live_base_bm)
            results["baseline_bloodmacs"] = {
                "live_probe": live_base_bm,
                "drift": bm_report,
                "passed": bm_report["in_sync"] if live_base_bm["ok"] else None,
            }

        # (a) Stale .elc shadowing: edit .el without recompiling .elc
        with open(el_path, "w", encoding="utf-8") as fh:
            fh.write(pkg_v2_stale)
        os.utime(el_path, (base_t + 5.0, base_t + 5.0))
        live_stale_em = probe_live_obarray(emacs_bin, td, "flp-drift-demo", syms)
        stale_report = detect_three_way_drift(el_path, elc_path, live_stale_em)
        stale_kinds = {d["kind"] for d in stale_report["drifts"]}
        results["condition_a_stale_elc_shadowing"] = {
            "live_probe": live_stale_em,
            "drift": stale_report,
            "caught_stale_mtime": "stale_elc_mtime" in stale_kinds,
            "caught_added_defun": any(
                d["kind"] in ("el_only_function", "live_missing_function")
                and d.get("symbol") == "flp-drift-added"
                for d in stale_report["drifts"]
            ),
            "caught_arity_drift": any(
                d["kind"] in ("el_elc_arity_mismatch", "live_obarray_drift")
                and d.get("symbol") == "flp-drift-add"
                for d in stale_report["drifts"]
            ),
        }
        results["condition_a_stale_elc_shadowing"]["passed"] = (
            results["condition_a_stale_elc_shadowing"]["caught_stale_mtime"]
            and results["condition_a_stale_elc_shadowing"]["caught_added_defun"]
            and results["condition_a_stale_elc_shadowing"]["caught_arity_drift"]
        )

        # Restore pkg_v1 for clean isolated test of (b)
        with open(el_path, "w", encoding="utf-8") as fh:
            fh.write(pkg_v1)
        os.utime(el_path, (base_t, base_t))
        os.utime(elc_path, (base_t + 1.0, base_t + 1.0))

        # (b) Live obarray drift: hot-patch via fset + advice-add
        live_patch_em = probe_live_obarray(
            emacs_bin, td, "flp-drift-demo", syms[:3], patch_form=patch_form
        )
        patch_report = detect_three_way_drift(el_path, elc_path, live_patch_em)
        results["condition_b_live_obarray_drift"] = {
            "live_probe": live_patch_em,
            "drift": patch_report,
            "caught_fset_drift": any(
                d["kind"] == "live_obarray_drift" and d.get("symbol") == "flp-drift-greet"
                for d in patch_report["drifts"]
            ),
            "caught_advice_drift": any(
                d["kind"] == "live_advice_drift" and d.get("symbol") == "flp-drift-helper"
                for d in patch_report["drifts"]
            ),
        }
        results["condition_b_live_obarray_drift"]["passed"] = (
            results["condition_b_live_obarray_drift"]["caught_fset_drift"]
            and results["condition_b_live_obarray_drift"]["caught_advice_drift"]
        )

        if bloodmacs_bin and os.path.exists(bloodmacs_bin):
            live_patch_bm = probe_live_obarray(
                bloodmacs_bin, td, "flp-drift-demo", syms[:3], patch_form=patch_form
            )
            bm_patch_report = detect_three_way_drift(el_path, elc_path, live_patch_bm)
            results["condition_b_live_obarray_drift_bloodmacs"] = {
                "live_probe": live_patch_bm,
                "drift": bm_patch_report,
                "passed": (
                    any(d["kind"] == "live_obarray_drift" and d.get("symbol") == "flp-drift-greet" for d in bm_patch_report["drifts"])
                    and any(d["kind"] == "live_advice_drift" and d.get("symbol") == "flp-drift-helper" for d in bm_patch_report["drifts"])
                ) if live_patch_bm["ok"] else None,
            }

        # (c) Corrupt / truncated .elc: fail-loud without crashing indexer
        corrupt_cases: list[dict[str, Any]] = []
        variants = [
            ("truncated_mid_form", good_elc_bytes[: max(12, len(good_elc_bytes) // 2)]),
            ("truncated_header", good_elc_bytes[:5]),
            ("bad_magic", b";BAD\x1f\x00\x00\x00\n(provide 'x)\n"),
            ("bad_version", b";ELC\xff\x00\x00\x00\n(provide 'x)\n"),
            ("skip_comment_overshoot", b";ELC\x1f\x00\x00\x00\n#@99999 short\x1f\n"),
        ]
        for label, payload in variants:
            bad_path = os.path.join(td, f"bad-{label}.elc")
            with open(bad_path, "wb") as fh:
                fh.write(payload)
            rep = detect_three_way_drift(el_path, bad_path, None)
            caught = rep["elc_error"] is not None and any(
                d["kind"] == "corrupt_elc" for d in rep["drifts"]
            )
            corrupt_cases.append(
                {
                    "case": label,
                    "caught_fail_loud": caught,
                    "error": rep["elc_error"],
                }
            )
        results["condition_c_corrupt_elc"] = {
            "cases": corrupt_cases,
            "passed": all(c["caught_fail_loud"] for c in corrupt_cases),
        }

    results["all_passed"] = (
        results["baseline_emacs"]["passed"]
        and results["condition_a_stale_elc_shadowing"]["passed"]
        and results["condition_b_live_obarray_drift"]["passed"]
        and results["condition_c_corrupt_elc"]["passed"]
    )
    return results


# ---------------------------------------------------------------------------
# Mandatory --planted-bad negative controls
# ---------------------------------------------------------------------------


def run_planted_bad_controls() -> dict[str, Any]:
    controls: list[dict[str, Any]] = []

    def check_parse_reject(label: str, payload: bytes) -> None:
        caught = False
        err = None
        try:
            parse_elc_file(f"<planted:{label}>", raw=payload)
        except ElcParseError as exc:
            caught = True
            err = exc.to_dict()
        controls.append({"control": label, "caught": caught, "error": err})

    check_parse_reject("bad_magic", b";NOT_ELC\x1f\x00\x00\x00\n")
    check_parse_reject("truncated_header", b";ELC\x1f")
    check_parse_reject("corrupt_version", b";ELC\xfe\x00\x00\x00\n(provide 'x)\n")
    check_parse_reject("unclosed_list", b";ELC\x1f\x00\x00\x00\n(defalias 'foo #[0 \"\\300\\207\" [nil] 1]\n")
    check_parse_reject("unterminated_string", b';ELC\x1f\x00\x00\x00\n(defvar x "unterminated)\n')
    check_parse_reject("skip_overshoot", b";ELC\x1f\x00\x00\x00\n#@500 tiny\x1f")
    check_parse_reject("unmatched_rparen", b";ELC\x1f\x00\x00\x00\n)\n")
    check_parse_reject("bad_hash_macro", b";ELC\x1f\x00\x00\x00\n#?foo\n")

    # Planted hash/arity drift check between synthetic .el and .elc files
    with tempfile.TemporaryDirectory(prefix="flp-h06-planted-") as td:
        el_p = os.path.join(td, "p.el")
        elc_p = os.path.join(td, "p.elc")
        with open(el_p, "wb") as fh:
            fh.write(b"(defun p-fn (a b c) (+ a b c))\n(defun p-new (x) x)\n")
        # Valid minimal .elc where p-fn has arity (2 . 2) via argdesc=514 ((2<<8)|2)
        with open(elc_p, "wb") as fh:
            fh.write(
                b';ELC\x1f\x00\x00\x00\n'
                b'(defalias \'p-fn #[514 "\\300\\207" [nil] 1])\n'
            )
        t0 = time.time()
        os.utime(elc_p, (t0 - 10.0, t0 - 10.0))
        os.utime(el_p, (t0, t0))
        rep = detect_three_way_drift(
            el_p,
            elc_p,
            {
                "ok": True,
                "symbols": {
                    "p-fn": {
                        "fbound": True,
                        "is_macro": False,
                        "is_bytecode": True,
                        "advised": True,
                        "arity": [2, 2],
                        "bytecode_len": 2,
                    }
                },
            },
        )
        kinds = {d["kind"] for d in rep["drifts"]}
        controls.append(
            {
                "control": "planted_stale_elc_and_arity_and_advice_drift",
                "caught": (
                    not rep["in_sync"]
                    and "stale_elc_mtime" in kinds
                    and "el_only_function" in kinds
                    and "el_elc_arity_mismatch" in kinds
                    and "live_advice_drift" in kinds
                ),
                "drift_kinds": sorted(kinds),
            }
        )

    # Planted clean .elc must parse cleanly (negative false-positive check)
    clean_ok = False
    clean_err = None
    try:
        s = parse_elc_file(
            "<planted:clean>",
            raw=(
                b';ELC\x1f\x00\x00\x00\n'
                b'#@12 Hello world\x1f\n'
                b'(defalias \'ok-fn #[257 "\\300\\207" [foo-callee] 1 (#$ . 9)])\n'
                b'(byte-code "\\300\\301!\\207" [provide ok-mod] 2)\n'
            ),
        )
        clean_ok = (
            "ok-fn" in s.functions
            and s.functions["ok-fn"].arity == (1, 1)
            and "ok-mod" in s.provides
            and "foo-callee" in s.const_symbols
        )
    except Exception as exc:
        clean_err = str(exc)
    controls.append({"control": "clean_minimal_elc_accepted", "caught": clean_ok, "error": clean_err})

    all_ok = all(c["caught"] for c in controls)
    return {"all_passed": all_ok, "total": len(controls), "controls": controls}


# ---------------------------------------------------------------------------
# Full corpus benchmark + .elc vs .el consistency audit
# ---------------------------------------------------------------------------


def run_corpus_experiment(emacs_root: str) -> dict[str, Any]:
    lisp_dir = os.path.join(emacs_root, "lisp")
    elc_paths = sorted(glob.glob(os.path.join(lisp_dir, "**", "*.elc"), recursive=True))
    el_paths = sorted(glob.glob(os.path.join(lisp_dir, "**", "*.el"), recursive=True))

    elc_rel = {os.path.relpath(p, lisp_dir)[:-4]: p for p in elc_paths}
    el_rel = {os.path.relpath(p, lisp_dir)[:-3]: p for p in el_paths}
    el_without_elc = sorted(rel + ".el" for rel in (set(el_rel) - set(elc_rel)))
    elc_without_el = sorted(rel + ".elc" for rel in (set(elc_rel) - set(el_rel)))

    t0 = time.perf_counter()
    parsed_ok = 0
    failed_files: list[dict[str, Any]] = []
    versions: dict[str, int] = {}
    elc_summaries: dict[str, ParsedFileSummary] = {}

    total_bytes = 0
    total_skip_comments = 0
    total_dyn_files = 0
    total_dyn_refs = 0
    total_dyn_resolved = 0
    total_lex_elc = 0
    total_defs = 0
    total_defun = 0
    total_defmacro = 0
    total_alias = 0
    total_defvar = 0
    total_defconst = 0
    total_defcustom = 0
    total_provide = 0
    total_require = 0
    total_autoload = 0
    total_bc_objs = 0
    total_call_targets = 0
    unique_call_targets: set[str] = set()
    total_const_syms = 0
    unique_const_syms: set[str] = set()

    for p in elc_paths:
        rel = os.path.relpath(p, lisp_dir)[:-4]
        try:
            s = parse_elc_file(p)
        except ElcParseError as exc:
            failed_files.append({"file": rel + ".elc", **exc.to_dict()})
            continue
        except Exception as exc:
            failed_files.append({"file": rel + ".elc", "error": repr(exc), "offset": -1})
            continue
        parsed_ok += 1
        elc_summaries[rel] = s
        vkey = str(s.version)
        versions[vkey] = versions.get(vkey, 0) + 1
        total_bytes += s.size_bytes
        total_skip_comments += s.skip_comments
        if s.dynamic_doc_refs > 0:
            total_dyn_files += 1
        total_dyn_refs += s.dynamic_doc_refs
        total_dyn_resolved += s.dynamic_doc_resolved
        if s.lexical_cookie is True:
            total_lex_elc += 1
        total_bc_objs += s.bytecode_objects
        total_call_targets += len(s.call_targets)
        unique_call_targets.update(s.call_targets)
        total_const_syms += len(s.const_symbols)
        unique_const_syms.update(s.const_symbols)
        total_provide += len(s.provides)
        total_require += len(s.requires)
        total_autoload += len(s.autoloads)
        for ed in s.defs.values():
            total_defs += 1
            if ed.kind == "defun":
                total_defun += 1
            elif ed.kind == "defmacro":
                total_defmacro += 1
            elif ed.kind == "alias":
                total_alias += 1
            elif ed.kind == "defvar":
                total_defvar += 1
            elif ed.kind == "defconst":
                total_defconst += 1
            elif ed.kind == "defcustom":
                total_defcustom += 1

    wall_s = time.perf_counter() - t0
    peak_rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    # Cross-check paired .elc vs .el definitions (zero VM static consistency)
    t_pair = time.perf_counter()
    paired_ok = 0
    paired_el_failed: list[dict[str, Any]] = []
    paired_el_lexical = 0
    elc_only_fn_count = 0
    el_only_fn_count = 0
    shared_fn_count = 0
    arity_match_count = 0
    arity_mismatch_count = 0
    arity_mismatch_samples: list[dict[str, Any]] = []
    elc_only_samples: list[str] = []
    el_only_samples: list[str] = []
    files_with_diffs = 0

    for rel, elc_s in sorted(elc_summaries.items()):
        el_p = el_rel.get(rel)
        if not el_p:
            continue
        try:
            el_s = parse_el_file(el_p)
        except Exception as exc:
            paired_el_failed.append({"file": rel + ".el", "error": str(exc)})
            continue
        paired_ok += 1
        if el_s.lexical_cookie is True:
            paired_el_lexical += 1
        elc_fns = elc_s.functions
        el_fns = el_s.functions
        elc_only = sorted(set(elc_fns) - set(el_fns))
        el_only = sorted(set(el_fns) - set(elc_fns))
        shared = set(elc_fns) & set(el_fns)
        if elc_only or el_only:
            files_with_diffs += 1
        elc_only_fn_count += len(elc_only)
        el_only_fn_count += len(el_only)
        shared_fn_count += len(shared)
        if len(elc_only_samples) < 20:
            for nm in elc_only[:3]:
                elc_only_samples.append(f"{rel}:{nm}")
                if len(elc_only_samples) >= 20:
                    break
        if len(el_only_samples) < 20:
            for nm in el_only[:3]:
                el_only_samples.append(f"{rel}:{nm}")
                if len(el_only_samples) >= 20:
                    break
        for nm in shared:
            a1 = elc_fns[nm].arity
            a2 = el_fns[nm].arity
            if a1 is not None and a2 is not None:
                if a1 == a2:
                    arity_match_count += 1
                else:
                    arity_mismatch_count += 1
                    if len(arity_mismatch_samples) < 20:
                        arity_mismatch_samples.append(
                            {
                                "file": rel,
                                "symbol": nm,
                                "elc_arity": arity_to_json(a1),
                                "el_arity": arity_to_json(a2),
                            }
                        )

    pair_wall_s = time.perf_counter() - t_pair
    peak_rss_after_pair_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    return {
        "corpus": {
            "emacs_root": emacs_root,
            "total_elc_files": len(elc_paths),
            "parsed_ok": parsed_ok,
            "parsed_failed": len(failed_files),
            "parse_success_rate": round(parsed_ok / len(elc_paths), 6) if elc_paths else 0.0,
            "failed_files": failed_files,
            "versions": versions,
            "total_elc_bytes": total_bytes,
            "wall_ms": round(wall_s * 1000.0, 2),
            "files_per_sec": round(len(elc_paths) / wall_s, 1) if wall_s > 0 else 0.0,
            "mib_per_sec": round((total_bytes / (1024 * 1024)) / wall_s, 2) if wall_s > 0 else 0.0,
            "peak_rss_kib": peak_rss_kib,
        },
        "extracted_from_elc": {
            "defs_total": total_defs,
            "defun_compiled": total_defun,
            "defmacro_compiled": total_defmacro,
            "alias_entries": total_alias,
            "defvar": total_defvar,
            "defconst": total_defconst,
            "defcustom": total_defcustom,
            "provide": total_provide,
            "require": total_require,
            "autoload": total_autoload,
            "bytecode_objects": total_bc_objs,
            "bytecode_call_targets_total": total_call_targets,
            "bytecode_call_targets_unique": len(unique_call_targets),
            "bytecode_const_symbols_per_file_sum": total_const_syms,
            "bytecode_const_symbols_unique": len(unique_const_syms),
            "skip_comments": total_skip_comments,
            "dynamic_doc_files": total_dyn_files,
            "dynamic_doc_refs": total_dyn_refs,
            "dynamic_doc_resolved": total_dyn_resolved,
            "lexical_cookie_in_elc": total_lex_elc,
        },
        "el_elc_consistency": {
            "total_el_files": len(el_paths),
            "el_without_elc_count": len(el_without_elc),
            "el_without_elc": el_without_elc,
            "elc_without_el_count": len(elc_without_el),
            "elc_without_el": elc_without_el,
            "paired_el_parsed_ok": paired_ok,
            "paired_el_parse_failed_count": len(paired_el_failed),
            "paired_el_parse_failed": paired_el_failed[:20],
            "paired_el_lexical_cookie_true": paired_el_lexical,
            "pair_scan_wall_ms": round(pair_wall_s * 1000.0, 2),
            "peak_rss_after_pair_kib": peak_rss_after_pair_kib,
            "files_with_el_elc_fn_diff": files_with_diffs,
            "shared_functions": shared_fn_count,
            "arity_match": arity_match_count,
            "arity_mismatch": arity_mismatch_count,
            "arity_mismatch_samples": arity_mismatch_samples,
            "elc_only_fn_count": elc_only_fn_count,
            "elc_only_samples": elc_only_samples,
            "el_only_fn_count": el_only_fn_count,
            "el_only_samples": el_only_samples,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="H06 (fLSP): Direct zero-VM .elc reader & three-way drift detector"
    )
    parser.add_argument("--out", default="", help="Write JSON report to this path")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run mandatory negative-control suite verifying corrupt .elc and planted drift detection",
    )
    parser.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", DEFAULT_EMACS_ROOT),
        help="Path to GNU Emacs source tree (read-only)",
    )
    parser.add_argument(
        "--emacs-bin",
        default=os.environ.get("EMACS_BIN", DEFAULT_EMACS_BIN),
        help="Path to GNU Emacs binary for live obarray probe",
    )
    parser.add_argument(
        "--bloodmacs-bin",
        default=os.environ.get("BLOODMACS_BIN", DEFAULT_BLOODMACS_BIN),
        help="Path to Bloodmacs binary (optional second live obarray probe)",
    )
    args = parser.parse_args(argv)

    if args.planted_bad:
        pb = run_planted_bad_controls()
        report = {
            "experiment": "H06",
            "mode": "planted-bad",
            "planted_bad": pb,
        }
        payload = json.dumps(report, indent=2, sort_keys=False)
        if args.out:
            os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(payload + "\n")
        else:
            print(payload)
        return 0 if pb["all_passed"] else 1

    corpus_rep = run_corpus_experiment(args.emacs_root)
    drift_rep = run_three_way_drift_suite(args.emacs_bin, args.bloodmacs_bin)
    pb_rep = run_planted_bad_controls()

    report = {
        "experiment": "H06",
        "mode": "full",
        **corpus_rep,
        "three_way_drift": drift_rep,
        "planted_bad": pb_rep,
        "verdict": {
            "corpus_all_parsed": corpus_rep["corpus"]["parsed_failed"] == 0,
            "three_way_drift_all_caught": bool(drift_rep.get("all_passed", False)),
            "planted_bad_all_caught": bool(pb_rep["all_passed"]),
        },
    }
    payload = json.dumps(report, indent=2, sort_keys=False)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(payload + "\n")
    else:
        print(payload)
    ok = (
        report["verdict"]["corpus_all_parsed"]
        and report["verdict"]["three_way_drift_all_caught"]
        and report["verdict"]["planted_bad_all_caught"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
