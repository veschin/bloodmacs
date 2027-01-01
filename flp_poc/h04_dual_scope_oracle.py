#!/usr/bin/env python3
"""H04 PoC: fLSP Dual Scope Resolution vs. GNU Emacs 32 Byte-Compiler Oracle.

Tests whether whole-corpus L1 static scope resolution (defvar/defvar-local/
defcustom/defconst/define-minor-mode/define-derived-mode + built-in C DEFVARs
+ lexical scope walking) is accurate enough to gate safe fRefactor renames and
lexical-binding codemods, or whether Tier-2 byte-compile verification is needed.

CLI:
  python3 h04_dual_scope_oracle.py --out <path.json>
  python3 h04_dual_scope_oracle.py --planted-bad [--out <path.json>]
  Optional flags: --emacs-root <path> --emacs-bin <path> --seed <int>

Hard invariants:
  - Read-only against EMACS_ROOT; compiles only temp copies in /tmp and cleans up.
  - Pure Python 3 stdlib; zero external packages; zero arbitrary Elisp execution
    during Pass 1 / Pass 2 static analysis.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple


DEFAULT_EMACS_ROOT = "/home/veschin/work/bloodmacs/emacs"
DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"

# ---------------------------------------------------------------------------
# Lightweight AST nodes with source coordinates
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Sym:
    name: str
    line: int
    col: int
    uninterned: bool = False


@dataclass(slots=True)
class Atom:
    kind: str  # "str", "num", "char"
    value: Any
    line: int
    col: int


@dataclass(slots=True)
class ListNode:
    items: List[Any]
    line: int
    col: int
    dotted_tail: Any = None
    bracket: bool = False


@dataclass(slots=True)
class QuoteNode:
    kind: str  # "'", "`", ",", ",@", "#'", "#^", "#.", "#s", "#[", "#("
    expr: Any
    line: int
    col: int


# ---------------------------------------------------------------------------
# File-local header / lexical-binding detection
# ---------------------------------------------------------------------------

_COOKIE_RE = re.compile(
    r"-\*-.*?lexical-binding\s*:\s*([^\s;]+).*?-\*-",
    re.IGNORECASE,
)
_NO_BYTE_COMPILE_RE = re.compile(
    r"no-byte-compile\s*:\s*t\b",
    re.IGNORECASE,
)
_LOCAL_VARS_LEX_RE = re.compile(
    r"Local Variables:.*?\n.*?lexical-binding\s*:\s*([^\s\n]+).*?End:",
    re.DOTALL | re.IGNORECASE,
)


def detect_file_headers(data: bytes) -> Dict[str, Any]:
    """Inspect Emacs file-local cookie line and footer without executing code."""
    head = data[:1024].decode("latin-1")
    lines = head.splitlines()
    first = lines[0] if lines else ""
    if first.startswith("#!") and len(lines) > 1:
        first = lines[1]

    no_byte_compile = bool(_NO_BYTE_COMPILE_RE.search(first))
    tail = data[-3000:].decode("latin-1") if len(data) > 1024 else head
    if not no_byte_compile and _NO_BYTE_COMPILE_RE.search(tail):
        no_byte_compile = True

    m = _COOKIE_RE.search(first)
    if m:
        raw_val = m.group(1).strip()
        val_lower = raw_val.lower()
        is_lexical = val_lower not in ("nil", "()")
        if is_lexical:
            style = "space" if re.search(r"lexical-binding:\s+[^\s;]+", first, re.I) else "no_space"
        else:
            style = "explicit_nil"
        return {
            "lexical": is_lexical,
            "style": style,
            "raw_value": raw_val,
            "source": "cookie",
            "no_byte_compile": no_byte_compile,
        }

    m2 = _LOCAL_VARS_LEX_RE.search(tail)
    if m2:
        raw_val = m2.group(1).strip()
        is_lexical = raw_val.lower() not in ("nil", "()")
        return {
            "lexical": is_lexical,
            "style": "local_vars_block" if is_lexical else "local_vars_nil",
            "raw_value": raw_val,
            "source": "local_vars",
            "no_byte_compile": no_byte_compile,
        }

    return {
        "lexical": False,
        "style": "missing",
        "raw_value": None,
        "source": "none",
        "no_byte_compile": no_byte_compile,
    }


def decode_elisp_bytes(data: bytes) -> str:
    """Decode Emacs Lisp source safely without raising UnicodeDecodeError."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


# ---------------------------------------------------------------------------
# Iterative Emacs Lisp S-expression parser (handles char literals & # macros)
# ---------------------------------------------------------------------------

_DELIMS = set(" \t\r\n\f()[]\";'`,")
_CTRL_PREFIXES = ("C-", "M-", "S-", "s-", "H-", "A-")


class ParseResult:
    __slots__ = ("forms", "errors")

    def __init__(self, forms: List[Any], errors: List[str]) -> None:
        self.forms = forms
        self.errors = errors


def parse_elisp(text: str) -> ParseResult:
    """Parse Elisp source into AST nodes using an explicit stack (no recursion limit)."""
    n = len(text)
    i = 0
    line = 1
    col = 1
    errors: List[str] = []

    def advance_char() -> str:
        nonlocal i, line, col
        ch = text[i]
        i += 1
        if ch == "\n":
            line += 1
            col = 1
        else:
            col += 1
        return ch

    def skip_ws_and_comments() -> None:
        nonlocal i, line, col
        while i < n:
            ch = text[i]
            if ch == " " or ch == "\t" or ch == "\r" or ch == "\f":
                i += 1
                col += 1
            elif ch == "\n":
                i += 1
                line += 1
                col = 1
            elif ch == ";":
                while i < n and text[i] != "\n":
                    i += 1
                if i < n:
                    i += 1
                    line += 1
                    col = 1
            else:
                break

    def read_string() -> Atom:
        sl, sc = line, col
        advance_char()  # opening quote
        buf: List[str] = []
        while i < n:
            ch = text[i]
            if ch == "\\":
                advance_char()
                if i >= n:
                    break
                esc = advance_char()
                if esc == "\n":
                    continue
                if esc == "n":
                    buf.append("\n")
                elif esc == "t":
                    buf.append("\t")
                elif esc == "r":
                    buf.append("\r")
                else:
                    buf.append(esc)
            elif ch == '"':
                advance_char()
                return Atom("str", "".join(buf), sl, sc)
            else:
                buf.append(advance_char())
        errors.append(f"unterminated string at line {sl}:{sc}")
        return Atom("str", "".join(buf), sl, sc)

    def read_char_literal() -> Atom:
        sl, sc = line, col
        advance_char()  # '?'
        if i >= n:
            errors.append(f"eof in char literal at line {sl}:{sc}")
            return Atom("char", "?", sl, sc)
        # Repeat modifier prefixes like ?\C-\M-x or ?\C-x
        start_i = i
        if text[i] == "\\":
            while i < n and text[i] == "\\":
                advance_char()
                if i >= n:
                    break
                if text[i] == "N" and i + 1 < n and text[i + 1] == "{":
                    advance_char()  # N
                    advance_char()  # {
                    while i < n and text[i] != "}":
                        advance_char()
                    if i < n:
                        advance_char()  # }
                    break
                matched_prefix = False
                for pfx in _CTRL_PREFIXES:
                    if text.startswith(pfx, i):
                        for _ in range(len(pfx)):
                            advance_char()
                        matched_prefix = True
                        break
                if matched_prefix:
                    if i < n and text[i] == "\\":
                        continue
                    if i < n and text[i] == "^":
                        advance_char()
                        if i < n:
                            advance_char()
                    elif i < n:
                        advance_char()
                    break
                ch = advance_char()
                if ch == "^":
                    if i < n:
                        advance_char()
                elif ch == "x":
                    while i < n and text[i] in "0123456789abcdefABCDEF":
                        advance_char()
                elif ch == "u":
                    for _ in range(4):
                        if i < n and text[i] in "0123456789abcdefABCDEF":
                            advance_char()
                elif ch == "U":
                    for _ in range(8):
                        if i < n and text[i] in "0123456789abcdefABCDEF":
                            advance_char()
                elif ch in "01234567":
                    for _ in range(2):
                        if i < n and text[i] in "01234567":
                            advance_char()
                break
        else:
            advance_char()
        return Atom("char", text[start_i:i], sl, sc)

    def read_symbol_or_number() -> Any:
        sl, sc = line, col
        buf: List[str] = []
        escaped = False
        while i < n:
            ch = text[i]
            if ch == "\\":
                escaped = True
                advance_char()
                if i < n:
                    buf.append(advance_char())
            elif ch in _DELIMS:
                break
            else:
                buf.append(advance_char())
        tok = "".join(buf)
        if not escaped and tok:
            c0 = tok[0]
            if c0 in "0123456789" or (c0 in "+-" and len(tok) > 1 and tok[1] in "0123456789.") or (
                c0 == "." and len(tok) > 1 and tok[1] in "0123456789"
            ):
                if re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", tok):
                    return Atom("num", tok, sl, sc)
        return Sym(tok, sl, sc)

    # Frame kinds on explicit stack:
    # ("list", bracket: bool, items: list, dot_seen: bool, dotted_tail: Any, line, col)
    # ("prefix", kind: str, line, col)
    stack: List[List[Any]] = []
    root_forms: List[Any] = []

    def emit(node: Any) -> None:
        nonlocal stack
        cur = node
        while stack:
            top = stack[-1]
            if top[0] == "prefix":
                stack.pop()
                cur = QuoteNode(top[1], cur, top[2], top[3])
            elif top[0] == "list":
                if top[3]:  # dot_seen
                    if top[4] is None:
                        top[4] = cur
                    else:
                        top[2].append(cur)
                else:
                    top[2].append(cur)
                return
            else:
                stack.pop()
                return
        root_forms.append(cur)

    def read_hash_token() -> Optional[str]:
        """Handle '#' reader macros. Returns prefix kind if wrapping next form, else None."""
        nonlocal i, line, col
        sl, sc = line, col
        advance_char()  # '#'
        if i >= n:
            return None
        ch = text[i]
        if ch == "'":
            advance_char()
            return "#'"
        if ch == "^":
            advance_char()
            if i < n and text[i] == "^":
                advance_char()
            return "#^"
        if ch == ".":
            advance_char()
            return "#."
        if ch == "s":
            if i + 1 < n and text[i + 1] == "(":
                advance_char()  # 's'
                return "#s"
            # symbol starting with #s
            emit(Sym("#" + text[i], sl, sc))
            advance_char()
            return None
        if ch == ":":
            advance_char()
            sym = read_symbol_or_number()
            if isinstance(sym, Sym):
                emit(Sym(sym.name, sl, sc, uninterned=True))
            else:
                emit(sym)
            return None
        if ch == "[":
            stack.append(["list", True, [], False, None, sl, sc])
            stack.insert(len(stack) - 1, ["prefix", "#[", sl, sc])
            advance_char()
            return None
        if ch == "(":
            stack.append(["list", False, [], False, None, sl, sc])
            stack.insert(len(stack) - 1, ["prefix", "#(", sl, sc])
            advance_char()
            return None
        if ch == "@":
            advance_char()
            num_start = i
            while i < n and text[i].isdigit():
                advance_char()
            if i > num_start:
                skip_n = int(text[num_start:i])
                end = min(n, i + skip_n)
                while i < end:
                    advance_char()
            return None
        if ch == "!":
            # Shebang line
            while i < n and text[i] != "\n":
                advance_char()
            return None
        if ch == "&":
            # Bool vector #&N"..."
            advance_char()
            while i < n and text[i].isdigit():
                advance_char()
            if i < n and text[i] == '"':
                s = read_string()
                emit(Atom("num", f"#&{s.value}", sl, sc))
            return None
        if ch in "xXbBoO":
            advance_char()
            while i < n and text[i] not in _DELIMS:
                advance_char()
            emit(Atom("num", "#radix", sl, sc))
            return None
        if ch.isdigit():
            dstart = i
            while i < n and text[i].isdigit():
                advance_char()
            if i < n and text[i] == "=":
                advance_char()
                return None  # parse labeled form directly
            if i < n and text[i] == "#":
                advance_char()
                emit(Atom("num", f"#{text[dstart:i]}", sl, sc))
                return None
            if i < n and text[i] in "rR":
                advance_char()
                while i < n and text[i] not in _DELIMS:
                    advance_char()
                emit(Atom("num", "#radix", sl, sc))
                return None
            emit(Atom("num", f"#{text[dstart:i]}", sl, sc))
            return None
        # Fallback: e.g. #$ or unknown # token (like #$ for current file in .elc)
        if ch == "$":
            advance_char()
            emit(Sym("#$", sl, sc))
            return None
        # Consume until delim
        while i < n and text[i] not in _DELIMS:
            advance_char()
        return None

    while i < n:
        skip_ws_and_comments()
        if i >= n:
            break
        ch = text[i]
        sl, sc = line, col
        if ch == "(":
            advance_char()
            stack.append(["list", False, [], False, None, sl, sc])
        elif ch == "[":
            advance_char()
            stack.append(["list", True, [], False, None, sl, sc])
        elif ch == ")" or ch == "]":
            advance_char()
            want_bracket = ch == "]"
            # Pop any dangling prefix frames
            while stack and stack[-1][0] == "prefix":
                errors.append(f"dangling prefix {stack[-1][1]} at line {stack[-1][2]}")
                stack.pop()
            if not stack:
                errors.append(f"unmatched '{ch}' at line {sl}:{sc}")
                continue
            frame = stack.pop()
            if frame[1] != want_bracket:
                errors.append(f"mismatched delimiter '{ch}' at line {sl}:{sc}")
            node = ListNode(frame[2], frame[5], frame[6], dotted_tail=frame[4], bracket=frame[1])
            emit(node)
        elif ch == "'":
            advance_char()
            stack.append(["prefix", "'", sl, sc])
        elif ch == "`":
            advance_char()
            stack.append(["prefix", "`", sl, sc])
        elif ch == ",":
            advance_char()
            if i < n and text[i] == "@":
                advance_char()
                stack.append(["prefix", ",@", sl, sc])
            else:
                stack.append(["prefix", ",", sl, sc])
        elif ch == '"':
            emit(read_string())
        elif ch == "?":
            emit(read_char_literal())
        elif ch == "#":
            pfx = read_hash_token()
            if pfx is not None:
                stack.append(["prefix", pfx, sl, sc])
        elif ch == "." and (i + 1 >= n or text[i + 1] in _DELIMS):
            advance_char()
            if stack and stack[-1][0] == "list" and not stack[-1][1]:
                stack[-1][3] = True
            else:
                emit(Sym(".", sl, sc))
        else:
            emit(read_symbol_or_number())

    while stack:
        frame = stack.pop()
        if frame[0] == "list":
            errors.append(f"unclosed delimiter at line {frame[5]}:{frame[6]}")
            emit(ListNode(frame[2], frame[5], frame[6], dotted_tail=frame[4], bracket=frame[1]))
        else:
            errors.append(f"dangling prefix {frame[1]} at line {frame[2]}:{frame[3]}")

    return ParseResult(root_forms, errors)


# ---------------------------------------------------------------------------
# AST helpers
# ---------------------------------------------------------------------------


def is_sym(node: Any, name: Optional[str] = None) -> bool:
    if not isinstance(node, Sym):
        return False
    return True if name is None else node.name == name


def is_proper_list(node: Any) -> bool:
    return isinstance(node, ListNode) and not node.bracket and len(node.items) > 0


def list_head(node: Any) -> Optional[str]:
    if isinstance(node, ListNode) and not node.bracket and node.items:
        h = node.items[0]
        if isinstance(h, Sym):
            return h.name
    return None


def is_self_eval_sym(name: str) -> bool:
    return name in ("nil", "t") or name.startswith(":")


def unwrap_quoted_sym(node: Any) -> Optional[str]:
    if isinstance(node, QuoteNode) and node.kind == "'" and isinstance(node.expr, Sym):
        return node.expr.name
    return None


# ---------------------------------------------------------------------------
# Pass 1: Global Special Variable Table (all .el files + Emacs C DEFVARs)
# ---------------------------------------------------------------------------


@dataclass
class GlobalSpecialTable:
    special: Set[str] = field(default_factory=set)
    buffer_local: Set[str] = field(default_factory=set)
    sources: Dict[str, Set[str]] = field(default_factory=dict)
    aliases: Dict[str, str] = field(default_factory=dict)
    counts: Dict[str, int] = field(default_factory=dict)
    c_oracle_special: Set[str] = field(default_factory=set)
    c_oracle_buffer_local: Set[str] = field(default_factory=set)
    c_src_regex_vars: Set[str] = field(default_factory=set)
    c_builtin_method: str = ""
    emacs_version: str = ""
    files_scanned: int = 0
    parse_errors: int = 0
    file_local_decls: Dict[str, Set[str]] = field(default_factory=dict)

    def add(self, name: str, source_tag: str, buf_local: bool = False) -> None:
        if not name or is_self_eval_sym(name):
            return
        self.special.add(name)
        if buf_local:
            self.buffer_local.add(name)
        self.sources.setdefault(name, set()).add(source_tag)
        self.counts[source_tag] = self.counts.get(source_tag, 0) + 1

    def finalize_aliases(self) -> None:
        changed = True
        iters = 0
        while changed and iters < 8:
            changed = False
            iters += 1
            for alias_name, target in self.aliases.items():
                if target in self.buffer_local and alias_name not in self.buffer_local:
                    self.buffer_local.add(alias_name)
                    changed = True
                if target in self.special and alias_name not in self.special:
                    self.special.add(alias_name)
                    changed = True


_WRAPPER_FORMS = frozenset(
    {
        "progn",
        "prog1",
        "prog2",
        "eval-and-compile",
        "eval-when-compile",
        "with-no-warnings",
        "with-suppressed-warnings",
        "when",
        "unless",
        "if",
        "cond",
        "condition-case",
        "condition-case-unless-debug",
        "let",
        "let*",
        "dlet",
        "cl-eval-when",
        "with-eval-after-load",
        "pcase",
        "ignore-errors",
    }
)


def _kw_arg_value(items: Sequence[Any], kw: str) -> Tuple[bool, Any]:
    """Find keyword argument value in a flat form argument list."""
    idx = 0
    while idx < len(items) - 1:
        it = items[idx]
        if isinstance(it, Sym) and it.name == kw:
            return True, items[idx + 1]
        idx += 1
    return False, None


def _extract_specials_from_forms(
    forms: Sequence[Any],
    tbl: GlobalSpecialTable,
    file_decls: Set[str],
    top_level: bool = True,
) -> None:
    """Iterative traversal collecting global special variable definitions."""
    stack: List[Tuple[Any, bool]] = [(f, top_level) for f in reversed(forms)]
    while stack:
        node, is_top = stack.pop()
        if not isinstance(node, ListNode) or node.bracket or not node.items:
            continue
        head_node = node.items[0]
        if not isinstance(head_node, Sym):
            continue
        head = head_node.name
        args = node.items[1:]

        if head == "defvar":
            if args and isinstance(args[0], Sym):
                vname = args[0].name
                if len(args) >= 2:
                    tbl.add(vname, "el_defvar", buf_local=False)
                else:
                    # 1-arg (defvar foo) declares foo special for this file and
                    # commonly mirrors a variable defined elsewhere.
                    file_decls.add(vname)
                    tbl.counts["el_file_local_decl_vars"] = (
                        tbl.counts.get("el_file_local_decl_vars", 0) + 1
                    )
        elif head == "defvar-local":
            if args and isinstance(args[0], Sym):
                tbl.add(args[0].name, "el_defvar_local", buf_local=True)
        elif head == "defcustom":
            if args and isinstance(args[0], Sym):
                has_local, local_val = _kw_arg_value(args[2:], ":local")
                is_bl = has_local and not (isinstance(local_val, Sym) and local_val.name == "nil")
                tbl.add(args[0].name, "el_defcustom", buf_local=is_bl)
        elif head == "defconst":
            if args and isinstance(args[0], Sym):
                tbl.add(args[0].name, "el_defconst", buf_local=False)
        elif head == "defvar-keymap":
            if args and isinstance(args[0], Sym):
                tbl.add(args[0].name, "el_defvar_keymap", buf_local=False)
        elif head == "defvaralias":
            if len(args) >= 2:
                new_s = unwrap_quoted_sym(args[0])
                old_s = unwrap_quoted_sym(args[1])
                if new_s:
                    tbl.add(new_s, "el_defvaralias", buf_local=False)
                    if old_s:
                        tbl.aliases[new_s] = old_s
        elif head == "make-variable-buffer-local":
            if args:
                sym = unwrap_quoted_sym(args[0])
                if sym:
                    tbl.add(sym, "el_make_buffer_local", buf_local=True)
        elif head == "define-minor-mode":
            if args and isinstance(args[0], Sym):
                mode = args[0].name
                # Locate body start after optional doc and keyword args
                has_global, gval = _kw_arg_value(args[1:], ":global")
                is_global = has_global and not (isinstance(gval, Sym) and gval.name == "nil")
                has_var, vval = _kw_arg_value(args[1:], ":variable")
                if has_var and isinstance(vval, Sym) and not is_self_eval_sym(vval.name):
                    tbl.add(vval.name, "el_define_minor_mode_vars", buf_local=not is_global)
                elif not has_var:
                    tbl.add(mode, "el_define_minor_mode_vars", buf_local=not is_global)
                has_hook, hval = _kw_arg_value(args[1:], ":hook")
                if not has_hook:
                    tbl.add(f"{mode}-hook", "el_define_minor_mode_vars", buf_local=False)
                elif isinstance(hval, Sym) and not is_self_eval_sym(hval.name):
                    tbl.add(hval.name, "el_define_minor_mode_vars", buf_local=False)
                has_map, mval = _kw_arg_value(args[1:], ":keymap")
                if not has_map:
                    tbl.add(f"{mode}-map", "el_define_minor_mode_vars", buf_local=False)
                elif isinstance(mval, Sym) and not is_self_eval_sym(mval.name):
                    tbl.add(mval.name, "el_define_minor_mode_vars", buf_local=False)
                if not is_global:
                    tbl.add(f"{mode}-on-hook", "el_define_minor_mode_vars", buf_local=False)
                    tbl.add(f"{mode}-off-hook", "el_define_minor_mode_vars", buf_local=False)
        elif head == "define-globalized-minor-mode":
            if args and isinstance(args[0], Sym):
                mode = args[0].name
                tbl.add(mode, "el_define_globalized_minor_mode_vars", buf_local=False)
                tbl.add(f"{mode}-hook", "el_define_globalized_minor_mode_vars", buf_local=False)
                tbl.add(f"{mode}-map", "el_define_globalized_minor_mode_vars", buf_local=False)
        elif head == "define-derived-mode":
            if args and isinstance(args[0], Sym):
                child = args[0].name
                tbl.add(f"{child}-hook", "el_define_derived_mode_vars", buf_local=False)
                has_map, _ = _kw_arg_value(args[3:], ":keymap")
                if not has_map:
                    tbl.add(f"{child}-map", "el_define_derived_mode_vars", buf_local=False)
                has_st, _ = _kw_arg_value(args[3:], ":syntax-table")
                if not has_st:
                    tbl.add(f"{child}-syntax-table", "el_define_derived_mode_vars", buf_local=False)
                has_at, _ = _kw_arg_value(args[3:], ":abbrev-table")
                if not has_at:
                    tbl.add(f"{child}-abbrev-table", "el_define_derived_mode_vars", buf_local=False)
        elif head == "define-generic-mode":
            if args and isinstance(args[0], Sym):
                mname = args[0].name
                tbl.add(f"{mname}-hook", "el_define_generic_mode_vars", buf_local=False)
                tbl.add(f"{mname}-map", "el_define_generic_mode_vars", buf_local=False)
        elif is_top and head in _WRAPPER_FORMS:
            # Skip binding list / condition specs cautiously? Walking children still
            # only matches explicit defvar*/define-* forms.
            for sub in reversed(args):
                if isinstance(sub, ListNode) and not sub.bracket:
                    stack.append((sub, True))
        elif head in ("defun", "defsubst", "cl-defun", "cl-defsubst", "defmacro", "cl-defmacro"):
            # Do not treat inner (defvar foo) inside defun bodies as top-level global defvar;
            # only record as file-local declaration.
            for sub in reversed(args[2:]):
                if isinstance(sub, ListNode) and not sub.bracket:
                    stack.append((sub, False))
        elif not is_top and head == "defvar":
            if args and isinstance(args[0], Sym):
                file_decls.add(args[0].name)


def query_emacs_builtin_specials(emacs_bin: str) -> Tuple[str, Set[str], Set[str]]:
    """Query live Emacs -Q obarray for special-variable-p and local-variable-if-set-p."""
    elisp = r"""
(progn
  (princ (format "@@H04_VER@@%s\n" (emacs-version)))
  (princ "@@H04_VARS_BEGIN@@\n")
  (mapatoms
   (lambda (sym)
     (when (special-variable-p sym)
       (let ((bl (if (condition-case nil (local-variable-if-set-p sym) (error nil))
                     "1"
                   "0")))
         (princ (symbol-name sym))
         (princ "\t")
         (princ bl)
         (princ "\n")))))
  (princ "@@H04_VARS_END@@\n"))
"""
    proc = subprocess.run(
        [emacs_bin, "-Q", "--batch", "--eval", elisp],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"EMACS_BIN failed ({proc.returncode}): {proc.stderr.strip()[:400]}"
        )
    version = ""
    specials: Set[str] = set()
    buf_locals: Set[str] = set()
    in_vars = False
    for line in proc.stdout.splitlines():
        if line.startswith("@@H04_VER@@"):
            version = line[len("@@H04_VER@@"):].strip()
        elif line == "@@H04_VARS_BEGIN@@":
            in_vars = True
        elif line == "@@H04_VARS_END@@":
            in_vars = False
        elif in_vars and "\t" in line:
            name, bl = line.split("\t", 1)
            specials.add(name)
            if bl == "1":
                buf_locals.add(name)
    return version, specials, buf_locals


_C_DEFVAR_RE = re.compile(
    r'\bDEFVAR_(?:LISP|LISP_NOPRO|INT|BOOL|PER_BUFFER|KBOARD)\s*\(\s*"([^"]+)"'
)


def scan_c_src_defvars(emacs_root: pathlib.Path) -> Set[str]:
    """Cross-check regex scan of DEFVAR_* macros in EMACS_ROOT/src/*.c."""
    src_dir = emacs_root / "src"
    found: Set[str] = set()
    if not src_dir.is_dir():
        return found
    for cfile in sorted(src_dir.glob("*.c")):
        try:
            text = cfile.read_bytes().decode("latin-1")
        except OSError:
            continue
        for m in _C_DEFVAR_RE.finditer(text):
            found.add(m.group(1))
    return found


def build_global_special_table(
    emacs_root: pathlib.Path, emacs_bin: str
) -> Tuple[GlobalSpecialTable, List[pathlib.Path], Dict[str, Any]]:
    tbl = GlobalSpecialTable()
    lisp_dir = emacs_root / "lisp"
    all_files = sorted(lisp_dir.rglob("*.el"))

    header_counts = {
        "total_lisp_el_files": len(all_files),
        "lexical_with_space": 0,
        "lexical_without_space": 0,
        "explicit_non_lexical": 0,
        "missing_cookie": 0,
        "local_vars_lexical": 0,
        "no_byte_compile_files": 0,
    }
    files_by_style: Dict[str, List[pathlib.Path]] = {
        "space": [],
        "no_space": [],
        "non_lexical": [],
    }
    no_bc_files: Set[pathlib.Path] = set()

    for fpath in all_files:
        rel = str(fpath.relative_to(lisp_dir))
        data = fpath.read_bytes()
        hdr = detect_file_headers(data)
        if hdr["no_byte_compile"]:
            header_counts["no_byte_compile_files"] += 1
            no_bc_files.add(fpath)
        st = hdr["style"]
        if st == "space":
            header_counts["lexical_with_space"] += 1
            files_by_style["space"].append(fpath)
        elif st == "no_space":
            header_counts["lexical_without_space"] += 1
            files_by_style["no_space"].append(fpath)
        elif st == "local_vars_block":
            header_counts["local_vars_lexical"] += 1
            files_by_style["space"].append(fpath)
        elif st == "explicit_nil" or st == "local_vars_nil":
            header_counts["explicit_non_lexical"] += 1
            files_by_style["non_lexical"].append(fpath)
        else:
            header_counts["missing_cookie"] += 1
            files_by_style["non_lexical"].append(fpath)

        text = decode_elisp_bytes(data)
        parsed = parse_elisp(text)
        tbl.files_scanned += 1
        if parsed.errors:
            tbl.parse_errors += len(parsed.errors)
        file_decls: Set[str] = set()
        _extract_specials_from_forms(parsed.forms, tbl, file_decls, top_level=True)
        tbl.file_local_decls[rel] = file_decls

    # Built-in C DEFVARs via single read-only batch query to EMACS_BIN
    ver, c_spec, c_bl = query_emacs_builtin_specials(emacs_bin)
    tbl.emacs_version = ver
    tbl.c_oracle_special = c_spec
    tbl.c_oracle_buffer_local = c_bl
    tbl.c_builtin_method = (
        "emacs -Q --batch mapatoms (special-variable-p + local-variable-if-set-p); "
        "cross-checked read-only against EMACS_ROOT/src/*.c DEFVAR_* regex scan"
    )
    for name in c_spec:
        tbl.add(name, "c_builtin_special_oracle", buf_local=(name in c_bl))
    tbl.counts["c_builtin_per_buffer_oracle"] = len(c_bl)

    c_src = scan_c_src_defvars(emacs_root)
    tbl.c_src_regex_vars = c_src
    tbl.counts["c_src_defvar_regex_count"] = len(c_src)
    c_src_only = sorted(c_src - c_spec)
    tbl.counts["c_src_not_in_oracle_count"] = len(c_src_only)

    tbl.finalize_aliases()

    # Check emacs/test for real non-lexical files as supplementary evidence
    test_non_lex: List[str] = []
    test_dir = emacs_root / "test"
    if test_dir.is_dir():
        for tf in sorted(test_dir.rglob("*.el")):
            if tf.name.startswith(".dir-locals"):
                continue
            try:
                th = detect_file_headers(tf.read_bytes()[:1024])
            except OSError:
                continue
            if not th["lexical"]:
                test_non_lex.append(str(tf.relative_to(emacs_root)))

    audit = {
        **header_counts,
        "vision_doc_discrepancy_note": (
            "FLP_VISION.md cited 1,277 lexical + 402 legacy files in emacs/lisp/. "
            f"Empirical header audit found {header_counts['lexical_with_space']} files "
            f"with 'lexical-binding: t' (space) and {header_counts['lexical_without_space']} "
            f"files with 'lexical-binding:t' (no space), totaling "
            f"{header_counts['lexical_with_space'] + header_counts['lexical_without_space']} "
            f"of {header_counts['total_lisp_el_files']} lexical files "
            f"({header_counts['explicit_non_lexical']} explicit nil, "
            f"{header_counts['missing_cookie']} missing cookie). "
            "Pass 2 evaluates both real groups plus a clearly labeled simulated-legacy "
            "ablation and any real non-lexical test files under emacs/test/."
        ),
        "test_corpus_non_lexical_files": test_non_lex,
        "_files_by_style": files_by_style,
        "_no_bc_files": no_bc_files,
        "_c_src_only_sample": c_src_only[:25],
    }
    return tbl, all_files, audit


# ---------------------------------------------------------------------------
# Pass 2: Lexical & Dynamic Scope Resolver
# ---------------------------------------------------------------------------

_LAMBDA_KEYWORDS = frozenset(
    {
        "&optional",
        "&rest",
        "&body",
        "&key",
        "&aux",
        "&allow-other-keys",
        "&whole",
        "&environment",
    }
)

_LOOP_KEYWORDS = frozenset(
    {
        "for",
        "as",
        "with",
        "and",
        "in",
        "on",
        "from",
        "upfrom",
        "downfrom",
        "to",
        "upto",
        "downto",
        "below",
        "above",
        "by",
        "then",
        "=",
        "across",
        "being",
        "the",
        "each",
        "of",
        "using",
        "hash-key",
        "hash-keys",
        "hash-value",
        "hash-values",
        "symbol",
        "symbols",
        "present-symbol",
        "present-symbols",
        "external-symbol",
        "external-symbols",
        "buffer",
        "buffers",
        "extent",
        "extents",
        "overlay",
        "overlays",
        "interval",
        "intervals",
        "frame",
        "frames",
        "window",
        "windows",
        "key-code",
        "key-codes",
        "key-seq",
        "key-seqs",
        "key-binding",
        "key-bindings",
        "do",
        "doing",
        "return",
        "collect",
        "collecting",
        "append",
        "appending",
        "nconc",
        "nconcing",
        "vconcat",
        "concat",
        "count",
        "counting",
        "sum",
        "summing",
        "maximize",
        "maximizing",
        "minimize",
        "minimizing",
        "into",
        "when",
        "unless",
        "if",
        "else",
        "end",
        "while",
        "until",
        "always",
        "never",
        "thereis",
        "repeat",
        "finally",
        "initially",
        "named",
        "it",
    }
)

_LOOP_EXPR_KEYWORDS = frozenset(
    {
        "in",
        "on",
        "from",
        "upfrom",
        "downfrom",
        "to",
        "upto",
        "downto",
        "below",
        "above",
        "by",
        "then",
        "=",
        "across",
        "of",
        "do",
        "doing",
        "return",
        "collect",
        "collecting",
        "append",
        "appending",
        "nconc",
        "nconcing",
        "vconcat",
        "concat",
        "count",
        "counting",
        "sum",
        "summing",
        "maximize",
        "maximizing",
        "minimize",
        "minimizing",
        "when",
        "unless",
        "if",
        "while",
        "until",
        "always",
        "never",
        "thereis",
        "repeat",
        "finally",
        "initially",
    }
)


@dataclass
class LexBinding:
    name: str
    line: int
    col: int
    binder: str
    used: bool = False
    is_dynamic_override: bool = False
    is_suppressed_unused: bool = False


@dataclass
class FileScopeReport:
    rel_path: str
    lexical_file: bool
    style: str
    parse_errors: int
    counts: Dict[str, int]
    free_reads: List[Dict[str, Any]]
    free_assigns: List[Dict[str, Any]]
    unused_lexicals: List[Dict[str, Any]]
    dynamic_captures: List[Dict[str, Any]]
    buffer_local_rebinds: List[Dict[str, Any]]
    # Suppressed (inside with-no-warnings / with-suppressed-warnings) tracked separately
    free_reads_unsuppressed: Set[str]
    free_assigns_unsuppressed: Set[str]
    unused_lexicals_unsuppressed: Set[str]


def _extract_binding_names_from_lambda_list(
    ll_node: Any, is_cl: bool = False
) -> Tuple[List[Tuple[str, int, int]], List[Any]]:
    """Return ([(name, line, col), ...], [init_expr, ...]) from Elisp/cl lambda list."""
    bindings: List[Tuple[str, int, int]] = []
    init_exprs: List[Any] = []
    if not isinstance(ll_node, ListNode) or ll_node.bracket:
        return bindings, init_exprs

    section = "req"
    # Iterative walk honoring &optional / &key / &aux / &rest
    idx = 0
    items = ll_node.items
    while idx < len(items):
        it = items[idx]
        idx += 1
        if isinstance(it, Sym) and it.name in _LAMBDA_KEYWORDS:
            section = it.name
            continue
        if isinstance(it, Sym):
            if not is_self_eval_sym(it.name):
                bindings.append((it.name, it.line, it.col))
        elif isinstance(it, ListNode) and not it.bracket and it.items:
            if is_cl and section in ("&optional", "&key", "&aux"):
                first = it.items[0]
                if isinstance(first, Sym) and not is_self_eval_sym(first.name):
                    bindings.append((first.name, first.line, first.col))
                elif isinstance(first, ListNode) and len(first.items) >= 2:
                    # (&key ((:kw var) init supplied-p))
                    v = first.items[1]
                    if isinstance(v, Sym) and not is_self_eval_sym(v.name):
                        bindings.append((v.name, v.line, v.col))
                if len(it.items) >= 2:
                    init_exprs.append(it.items[1])
                if len(it.items) >= 3 and isinstance(it.items[2], Sym):
                    if not is_self_eval_sym(it.items[2].name):
                        bindings.append((it.items[2].name, it.items[2].line, it.items[2].col))
            elif not is_cl and section == "req" and len(it.items) >= 1 and isinstance(it.items[0], Sym):
                # cl-defmethod specializer (var type)
                if not is_self_eval_sym(it.items[0].name):
                    bindings.append((it.items[0].name, it.items[0].line, it.items[0].col))
            else:
                # Destructuring sub-list (cl-destructuring-bind)
                sub_b, sub_i = _extract_binding_names_from_lambda_list(it, is_cl=is_cl)
                bindings.extend(sub_b)
                init_exprs.extend(sub_i)
    if isinstance(ll_node.dotted_tail, Sym) and not is_self_eval_sym(ll_node.dotted_tail.name):
        bindings.append((ll_node.dotted_tail.name, ll_node.dotted_tail.line, ll_node.dotted_tail.col))
    return bindings, init_exprs


def _extract_pcase_pattern_vars(
    pat: Any, out_vars: List[Tuple[str, int, int]], out_exprs: List[Any]
) -> None:
    """Extract bound variables and embedded guard/let expressions from a pcase pattern."""
    if isinstance(pat, Sym):
        if pat.name != "_" and not is_self_eval_sym(pat.name):
            out_vars.append((pat.name, pat.line, pat.col))
        return
    if isinstance(pat, QuoteNode):
        if pat.kind == "`":
            # Walk backquote pattern for ,pat and ,@pat
            _extract_pcase_bq_vars(pat.expr, out_vars, out_exprs)
        # Quoted constants bind nothing
        return
    if not isinstance(pat, ListNode) or pat.bracket or not pat.items:
        return
    head = pat.items[0]
    if not isinstance(head, Sym):
        return
    h = head.name
    rest = pat.items[1:]
    if h == "quote":
        return
    if h == "and" or h == "or" or h == "seq":
        for sub in rest:
            _extract_pcase_pattern_vars(sub, out_vars, out_exprs)
    elif h == "guard":
        out_exprs.extend(rest)
    elif h == "pred":
        if rest and isinstance(rest[0], ListNode):
            out_exprs.append(rest[0])
    elif h == "app":
        if len(rest) >= 1 and isinstance(rest[0], ListNode):
            out_exprs.append(rest[0])
        if len(rest) >= 2:
            _extract_pcase_pattern_vars(rest[1], out_vars, out_exprs)
    elif h == "let":
        if len(rest) >= 1:
            _extract_pcase_pattern_vars(rest[0], out_vars, out_exprs)
        if len(rest) >= 2:
            out_exprs.append(rest[1])
    elif h == "map":
        for item in rest:
            if isinstance(item, Sym) and not is_self_eval_sym(item.name) and item.name != "_":
                out_vars.append((item.name, item.line, item.col))
            elif isinstance(item, ListNode) and len(item.items) >= 2:
                _extract_pcase_pattern_vars(item.items[1], out_vars, out_exprs)
    elif h == "cl-struct":
        for item in rest[1:]:
            if isinstance(item, Sym) and not is_self_eval_sym(item.name) and item.name != "_":
                out_vars.append((item.name, item.line, item.col))
            elif isinstance(item, ListNode) and len(item.items) >= 2:
                _extract_pcase_pattern_vars(item.items[1], out_vars, out_exprs)
    elif h == "rx":
        _extract_rx_let_vars(rest, out_vars)
    elif h == "pcase-rx":
        _extract_rx_let_vars(rest, out_vars)
    elif h == "backquote":
        if rest:
            _extract_pcase_bq_vars(rest[0], out_vars, out_exprs)
    elif h == "eval":
        out_exprs.extend(rest)
    else:
        # Generic pcase macro pattern: be conservative — walk nested list sub-patterns
        # without treating constant head as a variable.
        for sub in rest:
            if isinstance(sub, Sym) and not is_self_eval_sym(sub.name) and sub.name != "_":
                # Could be a field/var in custom def-edebug/pcase macro; skip risky bare syms
                # except in known `\`-like constructors.
                if h in ("cons", "vector", "alist"):
                    out_vars.append((sub.name, sub.line, sub.col))
            elif isinstance(sub, ListNode) or isinstance(sub, QuoteNode):
                if h in ("cons", "vector", "alist", "map"):
                    _extract_pcase_pattern_vars(sub, out_vars, out_exprs)


def _extract_pcase_bq_vars(
    node: Any, out_vars: List[Tuple[str, int, int]], out_exprs: List[Any]
) -> None:
    if isinstance(node, QuoteNode) and node.kind in (",", ",@"):
        _extract_pcase_pattern_vars(node.expr, out_vars, out_exprs)
    elif isinstance(node, ListNode):
        for it in node.items:
            _extract_pcase_bq_vars(it, out_vars, out_exprs)
        if node.dotted_tail is not None:
            _extract_pcase_bq_vars(node.dotted_tail, out_vars, out_exprs)


def _extract_rx_let_vars(nodes: Sequence[Any], out_vars: List[Tuple[str, int, int]]) -> None:
    for node in nodes:
        if isinstance(node, ListNode) and not node.bracket and node.items:
            h = node.items[0]
            if isinstance(h, Sym) and h.name == "let" and len(node.items) >= 2:
                nm = node.items[1]
                if isinstance(nm, Sym) and nm.name != "_" and not is_self_eval_sym(nm.name):
                    out_vars.append((nm.name, nm.line, nm.col))
                _extract_rx_let_vars(node.items[2:], out_vars)
            else:
                _extract_rx_let_vars(node.items[1:], out_vars)


def _collect_destructuring_syms(node: Any, out_vars: List[Tuple[str, int, int]]) -> None:
    if isinstance(node, Sym) and node.name != "_" and not is_self_eval_sym(node.name):
        out_vars.append((node.name, node.line, node.col))
    elif isinstance(node, ListNode):
        for it in node.items:
            _collect_destructuring_syms(it, out_vars)
        if node.dotted_tail is not None:
            _collect_destructuring_syms(node.dotted_tail, out_vars)


def analyze_file_scope(
    rel_path: str,
    forms: Sequence[Any],
    parse_errors: int,
    lexical_file: bool,
    style: str,
    global_tbl: GlobalSpecialTable,
) -> FileScopeReport:
    """Walk all forms in a file and classify every variable reference & binding."""
    counts = {
        "lexical_local": 0,
        "dynamic_special_known": 0,
        "buffer_local_special": 0,
        "dynamic_legacy_file": 0,
        "free_unresolved": 0,
        "dynamic_capture_let": 0,
        "buffer_local_rebind_let": 0,
        "unused_lexical": 0,
    }
    free_reads: List[Dict[str, Any]] = []
    free_assigns: List[Dict[str, Any]] = []
    unused_lexicals: List[Dict[str, Any]] = []
    dynamic_captures: List[Dict[str, Any]] = []
    buffer_local_rebinds: List[Dict[str, Any]] = []
    free_reads_unsuppressed: Set[str] = set()
    free_assigns_unsuppressed: Set[str] = set()
    unused_lexicals_unsuppressed: Set[str] = set()

    # File-local declarations seen so far (1-arg (defvar x), defvar, defcustom, defconst, etc.)
    file_specials: Set[str] = set(global_tbl.file_local_decls.get(rel_path, set()))
    file_buffer_locals: Set[str] = set()
    # Track all created LexBinding objects to check unused ones at scope exit
    all_lex_bindings: List[Tuple[LexBinding, bool]] = []  # (binding, suppressed_warnings)

    def is_known_special(name: str) -> bool:
        return name in global_tbl.special or name in file_specials

    def is_buf_local(name: str) -> bool:
        return name in global_tbl.buffer_local or name in file_buffer_locals

    def classify_ref(
        name: str,
        line: int,
        col: int,
        env: Dict[str, LexBinding],
        is_assign: bool,
        suppress_free: bool,
        suppressed_vars: Set[str],
    ) -> None:
        if is_self_eval_sym(name):
            return
        lb = env.get(name)
        if lb is not None:
            lb.used = True
            if lb.is_dynamic_override:
                if is_buf_local(name):
                    counts["buffer_local_special"] += 1
                else:
                    counts["dynamic_special_known"] += 1
            elif not lexical_file:
                if is_buf_local(name):
                    counts["buffer_local_special"] += 1
                elif is_known_special(name):
                    counts["dynamic_special_known"] += 1
                else:
                    counts["dynamic_legacy_file"] += 1
            elif is_buf_local(name):
                counts["buffer_local_special"] += 1
            elif is_known_special(name):
                counts["dynamic_special_known"] += 1
            else:
                counts["lexical_local"] += 1
            return

        # Free reference (not bound in current lexical env)
        if is_buf_local(name):
            counts["buffer_local_special"] += 1
            return
        if is_known_special(name):
            counts["dynamic_special_known"] += 1
            return
        if not lexical_file:
            counts["dynamic_legacy_file"] += 1
            return

        # Truly free & unresolved in lexical file
        counts["free_unresolved"] += 1
        rec = {"var": name, "line": line, "col": col, "file": rel_path}
        if is_assign:
            free_assigns.append(rec)
            if not suppress_free and name not in suppressed_vars:
                free_assigns_unsuppressed.add(name)
        else:
            free_reads.append(rec)
            if not suppress_free and name not in suppressed_vars:
                free_reads_unsuppressed.add(name)

    def bind_var(
        name: str,
        line: int,
        col: int,
        binder: str,
        env: Dict[str, LexBinding],
        suppress_unused: bool,
        suppressed_unused: Set[str],
        force_dynamic: bool = False,
        track_unused: bool = True,
    ) -> LexBinding:
        if is_buf_local(name):
            counts["buffer_local_rebind_let"] += 1
            buffer_local_rebinds.append(
                {"var": name, "line": line, "col": col, "binder": binder, "file": rel_path}
            )
            lb = LexBinding(name, line, col, binder, is_dynamic_override=True)
            env[name] = lb
            return lb
        if is_known_special(name) or force_dynamic:
            if not force_dynamic and lexical_file and binder in ("let", "let*", "defun", "lambda", "cl-defun"):
                counts["dynamic_capture_let"] += 1
                dynamic_captures.append(
                    {"var": name, "line": line, "col": col, "binder": binder, "file": rel_path}
                )
            lb = LexBinding(name, line, col, binder, is_dynamic_override=True)
            env[name] = lb
            return lb
        sup = suppress_unused or (name in suppressed_unused) or name.startswith("_") or not track_unused
        lb = LexBinding(name, line, col, binder, is_dynamic_override=False, is_suppressed_unused=sup)
        env[name] = lb
        if lexical_file and not sup:
            all_lex_bindings.append((lb, False))
        return lb

    def walk_backquote(node: Any, env: Dict[str, LexBinding], sf: bool, su: bool, sv: Set[str], suv: Set[str]) -> None:
        stack = [node]
        while stack:
            cur = stack.pop()
            if isinstance(cur, QuoteNode):
                if cur.kind in (",", ",@"):
                    walk(cur.expr, env, sf, su, sv, suv)
            elif isinstance(cur, ListNode):
                for it in reversed(cur.items):
                    stack.append(it)
                if cur.dotted_tail is not None:
                    stack.append(cur.dotted_tail)

    def walk_let_like(
        bindings_node: Any,
        body: Sequence[Any],
        env: Dict[str, LexBinding],
        sequential: bool,
        binder: str,
        sf: bool,
        su: bool,
        sv: Set[str],
        suv: Set[str],
        force_dynamic: bool = False,
        track_unused: bool = True,
    ) -> None:
        if not isinstance(bindings_node, ListNode) or bindings_node.bracket:
            for b in body:
                walk(b, env, sf, su, sv, suv)
            return
        inner = dict(env)
        if not sequential:
            to_bind: List[Tuple[str, int, int]] = []
            for entry in bindings_node.items:
                if isinstance(entry, Sym) and not is_self_eval_sym(entry.name):
                    to_bind.append((entry.name, entry.line, entry.col))
                elif isinstance(entry, ListNode) and entry.items:
                    v = entry.items[0]
                    if len(entry.items) >= 2:
                        walk(entry.items[1], env, sf, su, sv, suv)
                    elif isinstance(v, ListNode):
                        # Guard expression in when-let*/if-let* such as ((stringp x))
                        walk(v, env, sf, su, sv, suv)
                    if isinstance(v, Sym) and not is_self_eval_sym(v.name):
                        to_bind.append((v.name, v.line, v.col))
            for vn, vl, vc in to_bind:
                bind_var(vn, vl, vc, binder, inner, su, suv, force_dynamic=force_dynamic, track_unused=track_unused)
        else:
            for entry in bindings_node.items:
                if isinstance(entry, Sym) and not is_self_eval_sym(entry.name):
                    bind_var(entry.name, entry.line, entry.col, binder, inner, su, suv, force_dynamic=force_dynamic, track_unused=track_unused)
                elif isinstance(entry, ListNode) and entry.items:
                    v = entry.items[0]
                    if len(entry.items) >= 2:
                        walk(entry.items[1], inner, sf, su, sv, suv)
                    elif isinstance(v, ListNode):
                        walk(v, inner, sf, su, sv, suv)
                    if isinstance(v, Sym) and not is_self_eval_sym(v.name):
                        bind_var(v.name, v.line, v.col, binder, inner, su, suv, force_dynamic=force_dynamic, track_unused=track_unused)
        for b in body:
            walk(b, inner, sf, su, sv, suv)

    def walk_defun_body(
        args: Sequence[Any],
        env: Dict[str, LexBinding],
        binder: str,
        is_cl: bool,
        has_name: bool,
        sf: bool,
        su: bool,
        sv: Set[str],
        suv: Set[str],
    ) -> None:
        idx = 1 if has_name else 0
        if idx >= len(args):
            return
        ll = args[idx]
        idx += 1
        inner = dict(env)
        params, init_exprs = _extract_binding_names_from_lambda_list(ll, is_cl=is_cl)
        for ie in init_exprs:
            walk(ie, inner, sf, su, sv, suv)
        for pn, pl, pc in params:
            bind_var(pn, pl, pc, binder, inner, su, suv)
        # Skip optional docstring
        if idx < len(args) and isinstance(args[idx], Atom) and args[idx].kind == "str":
            idx += 1
        # Skip (declare ...) and handle (interactive expr)
        while idx < len(args):
            dh = list_head(args[idx])
            if dh == "declare":
                idx += 1
            elif dh == "interactive":
                inter_items = args[idx].items[1:]
                if inter_items and not (isinstance(inter_items[0], Atom) and inter_items[0].kind == "str"):
                    for ie in inter_items:
                        walk(ie, inner, sf, su, sv, suv)
                idx += 1
            else:
                break
        for b in args[idx:]:
            walk(b, inner, sf, su, sv, suv)

    def walk_cl_loop(
        args: Sequence[Any], env: Dict[str, LexBinding], sf: bool, su: bool, sv: Set[str], suv: Set[str]
    ) -> None:
        inner = dict(env)
        idx = 0
        while idx < len(args):
            it = args[idx]
            if isinstance(it, Sym):
                kw = it.name
                if kw in ("for", "as", "with", "into") and idx + 1 < len(args):
                    dest = args[idx + 1]
                    vs: List[Tuple[str, int, int]] = []
                    _collect_destructuring_syms(dest, vs)
                    for vn, vl, vc in vs:
                        bind_var(vn, vl, vc, "cl-loop", inner, True, suv, track_unused=False)
                    idx += 2
                    continue
                if kw in _LOOP_KEYWORDS:
                    idx += 1
                    continue
                # Variable ref inside loop expression
                classify_ref(kw, it.line, it.col, inner, False, sf, sv)
                idx += 1
            else:
                walk(it, inner, sf, su, sv, suv)
                idx += 1

    def walk(
        node: Any,
        env: Dict[str, LexBinding],
        sf: bool,
        su: bool,
        sv: Set[str],
        suv: Set[str],
    ) -> None:
        if isinstance(node, Sym):
            classify_ref(node.name, node.line, node.col, env, False, sf, sv)
            return
        if isinstance(node, Atom):
            return
        if isinstance(node, QuoteNode):
            if node.kind == "`":
                walk_backquote(node.expr, env, sf, su, sv, suv)
            elif node.kind == "#'":
                if isinstance(node.expr, ListNode) and list_head(node.expr) == "lambda":
                    walk(node.expr, env, sf, su, sv, suv)
            elif node.kind in (",", ",@"):
                walk(node.expr, env, sf, su, sv, suv)
            # All other reader quotes (', #., #s, #[, #() are inert data
            return
        if not isinstance(node, ListNode):
            return
        if node.bracket:
            # Vector literal — elements are NOT evaluated in Elisp
            return
        if not node.items:
            return

        head_node = node.items[0]
        args = node.items[1:]
        if not isinstance(head_node, Sym):
            # ((lambda ...) args...) or computed callee
            walk(head_node, env, sf, su, sv, suv)
            for a in args:
                walk(a, env, sf, su, sv, suv)
            return

        head = head_node.name

        # Data / non-evaluated special forms
        if head in ("quote", "declare", "declare-function", "defface", "defgroup", "define-error"):
            return
        if head == "function":
            if args and isinstance(args[0], ListNode) and list_head(args[0]) == "lambda":
                walk(args[0], env, sf, su, sv, suv)
            return
        if head == "backquote":
            if args:
                walk_backquote(args[0], env, sf, su, sv, suv)
            return
        if head == "bound-and-true-p":
            # Expands to (and (boundp 'x) x); bytecomp emits no free-var warning.
            if args and isinstance(args[0], Sym):
                classify_ref(args[0].name, args[0].line, args[0].col, env, False, True, sv)
            return

        # Warning suppression forms
        if head == "with-no-warnings":
            for a in args:
                walk(a, env, True, True, sv, suv)
            return
        if head == "with-suppressed-warnings":
            nsv = set(sv)
            nsuv = set(suv)
            nsf = sf
            nsu = su
            if args and isinstance(args[0], ListNode):
                for spec in args[0].items:
                    if isinstance(spec, ListNode) and spec.items and isinstance(spec.items[0], Sym):
                        cat = spec.items[0].name
                        syms = [s.name for s in spec.items[1:] if isinstance(s, Sym)]
                        if cat == "free-vars":
                            if not syms:
                                nsf = True
                            else:
                                nsv.update(syms)
                        elif cat in ("lexical", "unused-vars"):
                            if not syms:
                                nsu = True
                            else:
                                nsuv.update(syms)
                        elif cat == "all":
                            nsf = True
                            nsu = True
            for a in args[1:]:
                walk(a, env, nsf, nsu, nsv, nsuv)
            return

        # Variable definitions
        if head in ("defvar", "defvar-local", "defcustom", "defconst"):
            if args and isinstance(args[0], Sym):
                file_specials.add(args[0].name)
                if head == "defvar-local":
                    file_buffer_locals.add(args[0].name)
                elif head == "defcustom" and len(args) >= 4:
                    has_local, local_val = _kw_arg_value(args[2:], ":local")
                    if has_local and not (isinstance(local_val, Sym) and local_val.name == "nil"):
                        file_buffer_locals.add(args[0].name)
            if len(args) >= 2:
                walk(args[1], env, sf, su, sv, suv)
            if head == "defcustom" and len(args) >= 4:
                # Walk only expression-valued defcustom keywords
                i = 3
                while i < len(args) - 1:
                    if isinstance(args[i], Sym) and args[i].name in (":set", ":get", ":initialize", ":safe", ":risky"):
                        walk(args[i + 1], env, sf, su, sv, suv)
                    i += 2
            return
        if head == "defvar-keymap":
            if args and isinstance(args[0], Sym):
                file_specials.add(args[0].name)
            i = 1
            while i < len(args) - 1:
                if isinstance(args[i], Sym) and args[i].name in (":parent", ":repeat"):
                    walk(args[i + 1], env, sf, su, sv, suv)
                i += 2
            return
        if head in ("defvaralias", "make-variable-buffer-local", "defalias", "autoload", "provide", "require"):
            if head == "make-variable-buffer-local" and args:
                bl_sym = unwrap_quoted_sym(args[0])
                if bl_sym:
                    file_specials.add(bl_sym)
                    file_buffer_locals.add(bl_sym)
            for a in args:
                if isinstance(a, QuoteNode) and a.kind == "'":
                    continue
                if head == "defvaralias" and len(args) >= 1 and a is args[0]:
                    s = unwrap_quoted_sym(a)
                    if s:
                        file_specials.add(s)
                    continue
                walk(a, env, sf, su, sv, suv)
            return

        # Mode / struct definition macros (skip declarative slots/keywords)
        if head == "cl-defstruct":
            # Only walk :initform / default expressions inside slot specs
            for slot in args[1:]:
                if isinstance(slot, ListNode) and len(slot.items) >= 2:
                    walk(slot.items[1], env, sf, su, sv, suv)
            return
        if head in ("define-minor-mode", "define-globalized-minor-mode", "define-derived-mode", "define-generic-mode"):
            if args and isinstance(args[0], Sym):
                mode = args[0].name
                file_specials.add(f"{mode}-hook")
                file_specials.add(f"{mode}-map")
                if head == "define-minor-mode":
                    file_specials.add(mode)
                    has_global, gval = _kw_arg_value(args[1:], ":global")
                    if not (has_global and not (isinstance(gval, Sym) and gval.name == "nil")):
                        file_buffer_locals.add(mode)
                elif head == "define-globalized-minor-mode":
                    file_specials.add(mode)
            i = 2 if head == "define-minor-mode" else 3
            while i < len(args):
                it = args[i]
                if isinstance(it, Sym) and it.name.startswith(":"):
                    if it.name in (":init-value", ":keymap", ":after-hook", ":lighter", ":predicate"):
                        if i + 1 < len(args):
                            walk(args[i + 1], env, sf, su, sv, suv)
                    i += 2
                elif isinstance(it, Atom) and it.kind == "str":
                    i += 1
                else:
                    walk(it, env, sf, su, sv, suv)
                    i += 1
            return
        if head in ("easy-menu-define", "defclass"):
            return
        if head == "ert-deftest":
            # (ert-deftest name () doc? body...)
            idx = 2
            if idx < len(args) and isinstance(args[idx], Atom) and args[idx].kind == "str":
                idx += 1
            for b in args[idx:]:
                walk(b, env, sf, su, sv, suv)
            return
        if head in ("oref", "slot-value"):
            if args:
                walk(args[0], env, sf, su, sv, suv)
            return
        if head == "oset":
            if len(args) >= 1:
                walk(args[0], env, sf, su, sv, suv)
            if len(args) >= 3:
                walk(args[2], env, sf, su, sv, suv)
            return
        if head == "with-slots" or head == "with-accessors":
            if len(args) >= 2:
                walk(args[1], env, sf, su, sv, suv)
                inner = dict(env)
                if isinstance(args[0], ListNode):
                    for s in args[0].items:
                        if isinstance(s, Sym):
                            bind_var(s.name, s.line, s.col, head, inner, True, suv, track_unused=False)
                        elif isinstance(s, ListNode) and s.items and isinstance(s.items[0], Sym):
                            bind_var(s.items[0].name, s.items[0].line, s.items[0].col, head, inner, True, suv, track_unused=False)
                for b in args[2:]:
                    walk(b, inner, sf, su, sv, suv)
            return

        # Assignments
        if head in ("setq", "setq-default", "setq-local"):
            i = 0
            while i < len(args):
                target = args[i]
                if i + 1 < len(args):
                    walk(args[i + 1], env, sf, su, sv, suv)
                if isinstance(target, Sym):
                    if head == "setq-local":
                        file_specials.add(target.name)
                    classify_ref(target.name, target.line, target.col, env, True, sf, sv)
                i += 2
            return
        if head == "setf":
            i = 0
            while i < len(args):
                place = args[i]
                if i + 1 < len(args):
                    walk(args[i + 1], env, sf, su, sv, suv)
                if isinstance(place, Sym):
                    classify_ref(place.name, place.line, place.col, env, True, sf, sv)
                else:
                    walk(place, env, sf, su, sv, suv)
                i += 2
            return

        # Function & macro definitions
        if head in ("defun", "defsubst", "defmacro", "define-inline"):
            walk_defun_body(args, env, head, is_cl=False, has_name=True, sf=sf, su=su, sv=sv, suv=suv)
            return
        if head in ("cl-defun", "cl-defsubst", "cl-defmacro", "cl-defmethod"):
            walk_defun_body(args, env, head, is_cl=True, has_name=True, sf=sf, su=su, sv=sv, suv=suv)
            return
        if head == "cl-defgeneric":
            return
        if head == "lambda":
            walk_defun_body(args, env, "lambda", is_cl=False, has_name=False, sf=sf, su=su, sv=sv, suv=suv)
            return

        # Binding forms
        if head == "let":
            if args:
                walk_let_like(args[0], args[1:], env, False, "let", sf, su, sv, suv)
            return
        if head == "let*":
            if args:
                walk_let_like(args[0], args[1:], env, True, "let*", sf, su, sv, suv)
            return
        if head == "dlet":
            if args:
                walk_let_like(args[0], args[1:], env, False, "dlet", sf, su, sv, suv, force_dynamic=True, track_unused=False)
            return
        if head in ("if-let", "if-let*", "when-let", "when-let*", "while-let", "and-let*"):
            if not args:
                return
            spec = args[0]
            seq = head.endswith("*") or head == "while-let"
            # Normalize single-binding shorthand (if-let (x expr) ...)
            if isinstance(spec, ListNode) and spec.items and isinstance(spec.items[0], Sym):
                norm_bindings = ListNode([spec], spec.line, spec.col)
            else:
                norm_bindings = spec
            if head in ("if-let", "if-let*"):
                then_forms = args[1:2]
                else_forms = args[2:]
                walk_let_like(norm_bindings, then_forms, env, seq, head, sf, su, sv, suv, track_unused=False)
                for ef in else_forms:
                    walk(ef, env, sf, su, sv, suv)
            else:
                walk_let_like(norm_bindings, args[1:], env, seq, head, sf, su, sv, suv, track_unused=False)
            return
        if head in ("condition-case", "condition-case-unless-debug"):
            if len(args) >= 2:
                var_node = args[0]
                walk(args[1], env, sf, su, sv, suv)
                handler_env = dict(env)
                if isinstance(var_node, Sym) and not is_self_eval_sym(var_node.name):
                    bind_var(var_node.name, var_node.line, var_node.col, head, handler_env, su, suv)
                for h in args[2:]:
                    if isinstance(h, ListNode) and len(h.items) >= 2:
                        for hb in h.items[1:]:
                            walk(hb, handler_env, sf, su, sv, suv)
            return
        if head in ("dolist", "dotimes", "cl-dolist", "cl-dotimes"):
            if args and isinstance(args[0], ListNode) and args[0].items:
                spec = args[0].items
                var_node = spec[0]
                if len(spec) >= 2:
                    walk(spec[1], env, sf, su, sv, suv)
                inner = dict(env)
                if isinstance(var_node, Sym) and not is_self_eval_sym(var_node.name):
                    bind_var(var_node.name, var_node.line, var_node.col, head, inner, su, suv, track_unused=False)
                if len(spec) >= 3:
                    walk(spec[2], inner, sf, su, sv, suv)
                for b in args[1:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head == "cl-destructuring-bind":
            if len(args) >= 2:
                walk(args[1], env, sf, su, sv, suv)
                inner = dict(env)
                params, init_exprs = _extract_binding_names_from_lambda_list(args[0], is_cl=True)
                for ie in init_exprs:
                    walk(ie, inner, sf, su, sv, suv)
                for pn, pl, pc in params:
                    bind_var(pn, pl, pc, head, inner, su, suv, track_unused=False)
                for b in args[2:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head == "cl-multiple-value-bind":
            if len(args) >= 2:
                walk(args[1], env, sf, su, sv, suv)
                inner = dict(env)
                if isinstance(args[0], ListNode):
                    for s in args[0].items:
                        if isinstance(s, Sym) and not is_self_eval_sym(s.name):
                            bind_var(s.name, s.line, s.col, head, inner, su, suv, track_unused=False)
                for b in args[2:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head in ("pcase-let", "pcase-let*"):
            if args and isinstance(args[0], ListNode):
                seq = head.endswith("*")
                inner = dict(env)
                pending: List[Tuple[str, int, int]] = []
                for entry in args[0].items:
                    if isinstance(entry, ListNode) and len(entry.items) >= 2:
                        pat, expr = entry.items[0], entry.items[1]
                        walk(expr, inner if seq else env, sf, su, sv, suv)
                        pvars: List[Tuple[str, int, int]] = []
                        pexprs: List[Any] = []
                        _extract_pcase_pattern_vars(pat, pvars, pexprs)
                        for pe in pexprs:
                            walk(pe, inner if seq else env, sf, su, sv, suv)
                        if seq:
                            for vn, vl, vc in pvars:
                                bind_var(vn, vl, vc, head, inner, su, suv, track_unused=False)
                        else:
                            pending.extend(pvars)
                if not seq:
                    for vn, vl, vc in pending:
                        bind_var(vn, vl, vc, head, inner, su, suv, track_unused=False)
                for b in args[1:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head == "pcase-dolist":
            if args and isinstance(args[0], ListNode) and len(args[0].items) >= 2:
                pat, expr = args[0].items[0], args[0].items[1]
                walk(expr, env, sf, su, sv, suv)
                inner = dict(env)
                pvars, pexprs = [], []
                _extract_pcase_pattern_vars(pat, pvars, pexprs)
                for vn, vl, vc in pvars:
                    bind_var(vn, vl, vc, head, inner, su, suv, track_unused=False)
                for pe in pexprs:
                    walk(pe, inner, sf, su, sv, suv)
                for b in args[1:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head in ("pcase", "pcase-exhaustive"):
            if args:
                walk(args[0], env, sf, su, sv, suv)
                for clause in args[1:]:
                    if isinstance(clause, ListNode) and clause.items:
                        pat = clause.items[0]
                        inner = dict(env)
                        pvars, pexprs = [], []
                        _extract_pcase_pattern_vars(pat, pvars, pexprs)
                        for vn, vl, vc in pvars:
                            bind_var(vn, vl, vc, head, inner, su, suv, track_unused=False)
                        for pe in pexprs:
                            walk(pe, inner, sf, su, sv, suv)
                        for b in clause.items[1:]:
                            walk(b, inner, sf, su, sv, suv)
            return
        if head in ("cl-flet", "cl-flet*", "cl-labels", "cl-macrolet"):
            if args and isinstance(args[0], ListNode):
                for fdef in args[0].items:
                    if isinstance(fdef, ListNode) and len(fdef.items) >= 2:
                        walk_defun_body(fdef.items, env, head, is_cl=True, has_name=True, sf=sf, su=su, sv=sv, suv=suv)
                for b in args[1:]:
                    walk(b, env, sf, su, sv, suv)
            return
        if head == "cl-symbol-macrolet":
            if args and isinstance(args[0], ListNode):
                inner = dict(env)
                for entry in args[0].items:
                    if isinstance(entry, ListNode) and len(entry.items) >= 2 and isinstance(entry.items[0], Sym):
                        walk(entry.items[1], inner, sf, su, sv, suv)
                        bind_var(entry.items[0].name, entry.items[0].line, entry.items[0].col, head, inner, True, suv, track_unused=False)
                for b in args[1:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head in ("cl-letf", "cl-letf*"):
            if args and isinstance(args[0], ListNode):
                for entry in args[0].items:
                    if isinstance(entry, ListNode) and len(entry.items) >= 2:
                        walk(entry.items[1], env, sf, su, sv, suv)
                for b in args[1:]:
                    walk(b, env, sf, su, sv, suv)
            return
        if head in ("cl-case", "cl-ecase", "case", "ecase", "cl-typecase", "cl-etypecase"):
            if args:
                walk(args[0], env, sf, su, sv, suv)
                for clause in args[1:]:
                    if isinstance(clause, ListNode) and len(clause.items) >= 2:
                        for b in clause.items[1:]:
                            walk(b, env, sf, su, sv, suv)
            return
        if head in ("cl-loop", "loop"):
            walk_cl_loop(args, env, sf, su, sv, suv)
            return
        if head in ("cl-block", "cl-return-from", "cl-tagbody", "cl-go"):
            for a in args[1:]:
                walk(a, env, sf, su, sv, suv)
            return
        if head == "cond":
            for clause in args:
                if isinstance(clause, ListNode):
                    for e in clause.items:
                        walk(e, env, sf, su, sv, suv)
            return
        if head in ("rx", "rx-to-string"):
            if head == "rx-to-string" and args:
                walk(args[0], env, sf, su, sv, suv)
            return
        if head == "with-temp-file" or head == "with-temp-buffer":
            for a in args:
                walk(a, env, sf, su, sv, suv)
            return
        if head in ("catch", "throw", "with-current-buffer", "with-output-to-temp-buffer", "with-syntax-table", "with-eval-after-load"):
            for a in args:
                walk(a, env, sf, su, sv, suv)
            return
        if head == "seq-let":
            if len(args) >= 2:
                walk(args[1], env, sf, su, sv, suv)
                inner = dict(env)
                vs: List[Tuple[str, int, int]] = []
                _collect_destructuring_syms(args[0], vs)
                for vn, vl, vc in vs:
                    bind_var(vn, vl, vc, head, inner, su, suv, track_unused=False)
                for b in args[2:]:
                    walk(b, inner, sf, su, sv, suv)
            return
        if head == "named-let":
            if len(args) >= 2:
                walk_let_like(args[1], args[2:], env, False, "named-let", sf, su, sv, suv, track_unused=False)
            return
        if head == "let-alist":
            if len(args) >= 2:
                walk(args[0], env, sf, su, sv, suv)
                # let-alist binds dotted .foo symbols inside its body
                inner_sv = set(sv)
                stk = list(args[1:])
                while stk:
                    cur = stk.pop()
                    if isinstance(cur, Sym) and cur.name.startswith("."):
                        inner_sv.add(cur.name)
                    elif isinstance(cur, ListNode):
                        stk.extend(cur.items)
                        if cur.dotted_tail is not None:
                            stk.append(cur.dotted_tail)
                    elif isinstance(cur, QuoteNode) and cur.kind in ("`", ",", ",@"):
                        stk.append(cur.expr)
                for b in args[1:]:
                    walk(b, env, sf, su, inner_sv, suv)
            return
        if head == "with-local-quit" or head == "with-silent-modifications" or head == "with-demoted-errors":
            start = 1 if head == "with-demoted-errors" else 0
            for a in args[start:]:
                walk(a, env, sf, su, sv, suv)
            return

        # Default: function/macro call — walk arguments only (head is in function slot!)
        for a in args:
            walk(a, env, sf, su, sv, suv)

    empty_env: Dict[str, LexBinding] = {}
    empty_set: Set[str] = set()
    for form in forms:
        walk(form, empty_env, False, False, empty_set, empty_set)

    # Finalize unused lexical variables
    for lb, _ in all_lex_bindings:
        if not lb.used and not lb.is_suppressed_unused:
            counts["unused_lexical"] += 1
            unused_lexicals.append(
                {
                    "var": lb.name,
                    "line": lb.line,
                    "col": lb.col,
                    "binder": lb.binder,
                    "file": rel_path,
                }
            )
            unused_lexicals_unsuppressed.add(lb.name)

    return FileScopeReport(
        rel_path=rel_path,
        lexical_file=lexical_file,
        style=style,
        parse_errors=parse_errors,
        counts=counts,
        free_reads=free_reads,
        free_assigns=free_assigns,
        unused_lexicals=unused_lexicals,
        dynamic_captures=dynamic_captures,
        buffer_local_rebinds=buffer_local_rebinds,
        free_reads_unsuppressed=free_reads_unsuppressed,
        free_assigns_unsuppressed=free_assigns_unsuppressed,
        unused_lexicals_unsuppressed=unused_lexicals_unsuppressed,
    )


# ---------------------------------------------------------------------------
# Live GNU Emacs 32 Byte-Compiler Oracle
# ---------------------------------------------------------------------------

_CL_FREE_READ_RE = re.compile(
    r"Warning:\s*reference to free variable\s+[`\u2018]([^'`\u2019]+)['\u2019]"
)
_CL_FREE_ASSIGN_RE = re.compile(
    r"Warning:\s*assignment to free variable\s+[`\u2018]([^'`\u2019]+)['\u2019]"
)
_CL_UNUSED_LEX_RE = re.compile(
    r"Warning:\s*Unused lexical (?:argument|variable)\s+[`\u2018]([^'`\u2019]+)['\u2019]"
)
_CL_OTHER_WARN_RE = re.compile(r":(\d+):(?:\d+:)?\s*Warning:\s*(.*)")


def byte_compile_with_oracle(
    emacs_bin: str,
    src_copy_path: pathlib.Path,
    dest_elc_path: pathlib.Path,
) -> Dict[str, Any]:
    """Run isolated EMACS_BIN -Q --batch byte-compile on a temp copy in /tmp."""
    src_esc = str(src_copy_path).replace("\\", "\\\\").replace('"', '\\"')
    dst_esc = str(dest_elc_path).replace("\\", "\\\\").replace('"', '\\"')
    elisp = f"""
(progn
  (require 'bytecomp)
  (setq load-prefer-newer t)
  (setq byte-compile-warnings t)
  (setq byte-compile-dest-file-function (lambda (_f) "{dst_esc}"))
  (let ((err-msg nil)
        (res nil))
    (when (get-buffer "*Compile-Log*")
      (with-current-buffer "*Compile-Log*" (erase-buffer)))
    (setq res
          (condition-case err
              (byte-compile-file "{src_esc}")
            (error
             (setq err-msg (error-message-string err))
             'error)))
    (princ (format "@@H04_RES@@%S\\n" res))
    (when err-msg
      (princ (format "@@H04_ERR@@%s\\n" err-msg)))
    (princ "@@H04_LOG_BEGIN@@\\n")
    (when (get-buffer "*Compile-Log*")
      (princ (with-current-buffer "*Compile-Log*" (buffer-string))))
    (princ "\\n@@H04_LOG_END@@\\n")))
"""
    try:
        proc = subprocess.run(
            [emacs_bin, "-Q", "--batch", "--eval", elisp],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "result": "timeout",
            "error": "byte-compile timed out after 30s",
            "free_reads": set(),
            "free_assigns": set(),
            "unused_lexicals": set(),
            "other_warnings": [],
            "raw_log": "",
        }

    raw_log_lines: List[str] = []
    in_log = False
    res_str = ""
    err_str = ""
    for line in proc.stdout.splitlines():
        if line.startswith("@@H04_RES@@"):
            res_str = line[len("@@H04_RES@@"):].strip()
        elif line.startswith("@@H04_ERR@@"):
            err_str = line[len("@@H04_ERR@@"):].strip()
        elif line == "@@H04_LOG_BEGIN@@":
            in_log = True
        elif line == "@@H04_LOG_END@@":
            in_log = False
        elif in_log:
            raw_log_lines.append(line)

    raw_log = "\n".join(raw_log_lines)
    free_reads: Set[str] = set()
    free_assigns: Set[str] = set()
    unused_lex: Set[str] = set()
    other_warns: List[str] = []

    for line in raw_log_lines:
        m = _CL_FREE_READ_RE.search(line)
        if m:
            free_reads.add(m.group(1))
            continue
        m = _CL_FREE_ASSIGN_RE.search(line)
        if m:
            free_assigns.add(m.group(1))
            continue
        m = _CL_UNUSED_LEX_RE.search(line)
        if m:
            unused_lex.add(m.group(1))
            continue
        m = _CL_OTHER_WARN_RE.search(line)
        if m:
            other_warns.append(m.group(2).strip())

    return {
        "ok": proc.returncode == 0 and res_str not in ("error", ""),
        "result": res_str,
        "error": err_str,
        "free_reads": free_reads,
        "free_assigns": free_assigns,
        "unused_lexicals": unused_lex,
        "other_warnings": other_warns,
        "raw_log": raw_log,
    }


def _prf(tp: int, fp: int, fn: int) -> Dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    rec = tp / (tp + fn) if (tp + fn) > 0 else (1.0 if fp == 0 else 0.0)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
    }


def _classify_fp_reason(
    var: str, kind: str, global_tbl: GlobalSpecialTable, report: FileScopeReport
) -> str:
    if kind == "unused_lexical":
        if var.startswith("_"):
            return "underscore_convention"
        return "unused_macro_or_ignorable"
    if var.startswith("."):
        return "let_alist_dotted_binding"
    if var in global_tbl.file_local_decls.get(report.rel_path, set()):
        return "file_local_defvar_ordering"
    if var in _LOOP_KEYWORDS:
        return "macro_cl_loop_keyword"
    return "macro_introduced_binding_or_unmodeled_form"


def _classify_fn_reason(
    var: str, kind: str, global_tbl: GlobalSpecialTable, report: FileScopeReport
) -> str:
    if report.parse_errors > 0:
        return "parse_error_in_file"
    if kind in ("free_read", "free_assign", "free_var_any"):
        if var in global_tbl.special:
            if var in global_tbl.c_oracle_special:
                return "c_builtin_special_oracle_warned"
            return "cross_file_defvar_over_optimism"
        return "unmodeled_expression_walk"
    if kind == "unused_lexical":
        return "unused_scope_not_tracked"
    return "other_fn"


def _evaluate_oracle_batch(
    items: Sequence[Tuple[str, bytes, bool, str]],  # (label, data, is_lexical, style)
    emacs_bin: str,
    global_tbl: GlobalSpecialTable,
    tmp_dir: pathlib.Path,
) -> Dict[str, Any]:
    totals = {
        "free_read": [0, 0, 0],
        "free_assign": [0, 0, 0],
        "free_var_any": [0, 0, 0],
        "unused_lexical": [0, 0, 0],
    }
    fp_causes: Dict[str, int] = {}
    fn_causes: Dict[str, int] = {}
    sample_disagreements: List[Dict[str, Any]] = []
    cross_file_fn_examples: List[Dict[str, Any]] = []
    compile_errors = 0
    per_file: List[Dict[str, Any]] = []

    for idx, (label, data, is_lex, style) in enumerate(items):
        safe_name = f"h04_{idx}_{pathlib.Path(label).name}"
        src_copy = tmp_dir / safe_name
        dst_elc = tmp_dir / (safe_name + "c")
        src_copy.write_bytes(data)

        text = decode_elisp_bytes(data)
        parsed = parse_elisp(text)
        report = analyze_file_scope(label, parsed.forms, len(parsed.errors), is_lex, style, global_tbl)
        oracle = byte_compile_with_oracle(emacs_bin, src_copy, dst_elc)

        if not oracle["ok"]:
            compile_errors += 1

        pred_sets = {
            "free_read": report.free_reads_unsuppressed,
            "free_assign": report.free_assigns_unsuppressed,
            "free_var_any": report.free_reads_unsuppressed | report.free_assigns_unsuppressed,
            "unused_lexical": report.unused_lexicals_unsuppressed,
        }
        gold_sets = {
            "free_read": oracle["free_reads"],
            "free_assign": oracle["free_assigns"],
            "free_var_any": oracle["free_reads"] | oracle["free_assigns"],
            "unused_lexical": oracle["unused_lexicals"],
        }

        file_rec = {
            "file": label,
            "oracle_ok": oracle["ok"],
            "oracle_error": oracle["error"],
            "parse_errors": report.parse_errors,
            "oracle_counts": {k: len(v) for k, v in gold_sets.items()},
            "l1_counts": {k: len(v) for k, v in pred_sets.items()},
            "other_oracle_warnings": len(oracle["other_warnings"]),
        }
        per_file.append(file_rec)

        for cat in ("free_read", "free_assign", "free_var_any", "unused_lexical"):
            ps = pred_sets[cat]
            gs = gold_sets[cat]
            tp = len(ps & gs)
            fp_vars = sorted(ps - gs)
            fn_vars = sorted(gs - ps)
            totals[cat][0] += tp
            totals[cat][1] += len(fp_vars)
            totals[cat][2] += len(fn_vars)

            # Root-cause attribution on non-union categories (avoid double counting)
            if cat == "free_var_any":
                continue
            for v in fp_vars:
                rc = _classify_fp_reason(v, cat, global_tbl, report)
                fp_causes[rc] = fp_causes.get(rc, 0) + 1
                if len(sample_disagreements) < 60:
                    sample_disagreements.append(
                        {"type": "FP", "kind": cat, "file": label, "var": v, "root_cause": rc}
                    )
            for v in fn_vars:
                rc = _classify_fn_reason(v, cat, global_tbl, report)
                fn_causes[rc] = fn_causes.get(rc, 0) + 1
                if rc == "cross_file_defvar_over_optimism" and len(cross_file_fn_examples) < 30:
                    srcs = sorted(global_tbl.sources.get(v, set()))
                    cross_file_fn_examples.append(
                        {"file": label, "kind": cat, "var": v, "global_sources": srcs}
                    )
                if len(sample_disagreements) < 60:
                    sample_disagreements.append(
                        {"type": "FN", "kind": cat, "file": label, "var": v, "root_cause": rc}
                    )

    metrics = {k: _prf(v[0], v[1], v[2]) for k, v in totals.items()}
    return {
        "metrics": metrics,
        "compile_errors": compile_errors,
        "fp_causes": fp_causes,
        "fn_causes": fn_causes,
        "sample_disagreements": sample_disagreements,
        "cross_file_fn_examples": cross_file_fn_examples,
        "per_file": per_file,
    }


# ---------------------------------------------------------------------------
# Planted-trap negative control (4 classic Elisp scope traps)
# ---------------------------------------------------------------------------

_PLANTED_TRAPS_EL = """\
;;; h04-planted-traps.el --- H04 negative control -*- lexical-binding: t -*-

(defvar h04-test-global-special 10
  "Globally special defvar for dynamic-capture trap.")

(defvar-local h04-test-buf-local nil
  "Buffer-local special variable for let-rebind trap.")

(defun h04-test-dynamic-capture (x)
  "Trap (a): lexical let binding a globally special defvar."
  (let ((h04-test-global-special x))
    (+ h04-test-global-special 1)))

(defun h04-test-free-var ()
  "Trap (b): free variable reference in lexical-binding: t."
  (+ h04-test-totally-free-var 2))

(defun h04-test-unused-param (used-arg unused-arg)
  "Trap (c): unused lexical parameter."
  (+ used-arg 3))

(defun h04-test-buf-local-rebind (val)
  "Trap (d): defvar-local rebound inside let."
  (let ((h04-test-buf-local val))
    h04-test-buf-local))

(provide 'h04-planted-traps)
;;; h04-planted-traps.el ends here
"""


def run_planted_negative_control(
    emacs_bin: str, global_tbl: GlobalSpecialTable, tmp_dir: pathlib.Path
) -> Dict[str, Any]:
    """Verify L1 detects all 4 classic Elisp scope traps AND a broken detector fails."""
    parsed = parse_elisp(_PLANTED_TRAPS_EL)
    report = analyze_file_scope(
        "h04-planted-traps.el",
        parsed.forms,
        len(parsed.errors),
        lexical_file=True,
        style="space",
        global_tbl=global_tbl,
    )

    trap_a = any(d["var"] == "h04-test-global-special" for d in report.dynamic_captures)
    trap_b = "h04-test-totally-free-var" in report.free_reads_unsuppressed
    trap_c = "unused-arg" in report.unused_lexicals_unsuppressed
    trap_d = any(d["var"] == "h04-test-buf-local" for d in report.buffer_local_rebinds)

    # Confirm against live GNU Emacs 32 byte-compiler
    src_copy = tmp_dir / "h04-planted-traps.el"
    dst_elc = tmp_dir / "h04-planted-traps.elc"
    src_copy.write_text(_PLANTED_TRAPS_EL, encoding="utf-8")
    oracle = byte_compile_with_oracle(emacs_bin, src_copy, dst_elc)

    # Broken-detector sanity check: run on empty global table with unused/free suppressed
    # (simulated blind resolver that treats everything as dynamic legacy)
    empty_tbl = GlobalSpecialTable()
    blind_report = analyze_file_scope(
        "h04-planted-traps.el",
        parsed.forms,
        len(parsed.errors),
        lexical_file=False,  # blind to lexical rules
        style="missing",
        global_tbl=empty_tbl,
    )
    blind_a = any(d["var"] == "h04-test-global-special" for d in blind_report.dynamic_captures)
    blind_b = "h04-test-totally-free-var" in blind_report.free_reads_unsuppressed
    blind_c = "unused-arg" in blind_report.unused_lexicals_unsuppressed
    blind_d = any(d["var"] == "h04-test-buf-local" for d in blind_report.buffer_local_rebinds)
    blind_detected = sum([blind_a, blind_b, blind_c, blind_d])

    detected_count = sum([trap_a, trap_b, trap_c, trap_d])
    return {
        "traps": {
            "dynamic_capture_let": {
                "detected": trap_a,
                "var": "h04-test-global-special",
                "hits": report.dynamic_captures,
            },
            "free_unresolved_in_lexical": {
                "detected": trap_b,
                "var": "h04-test-totally-free-var",
                "hits": [r for r in report.free_reads if r["var"] == "h04-test-totally-free-var"],
            },
            "unused_lexical_param": {
                "detected": trap_c,
                "var": "unused-arg",
                "hits": [r for r in report.unused_lexicals if r["var"] == "unused-arg"],
            },
            "buffer_local_rebind_let": {
                "detected": trap_d,
                "var": "h04-test-buf-local",
                "hits": report.buffer_local_rebinds,
            },
        },
        "detected_count": detected_count,
        "expected_count": 4,
        "oracle_check": {
            "ok": oracle["ok"],
            "free_reads": sorted(oracle["free_reads"]),
            "free_assigns": sorted(oracle["free_assigns"]),
            "unused_lexicals": sorted(oracle["unused_lexicals"]),
        },
        "broken_detector_sanity": {
            "detected_count": blind_detected,
            "rejected_as_expected": blind_detected < 4,
        },
        "pass": (detected_count == 4) and (blind_detected < 4),
    }


def build_planted_bug_variants(
    clean_items: Sequence[Tuple[str, bytes, bool, str]],
) -> List[Tuple[str, bytes, bool, str]]:
    """Create 5 temp copies with planted free-var / unused-lexical bugs."""
    variants: List[Tuple[str, bytes, bool, str]] = []
    if len(clean_items) < 5:
        return variants
    injections = [
        (
            "planted_free_read",
            "\n(defun h04-planted-free-read-fn ()\n  (list h04-nonexistent-free-sym-alpha))\n",
        ),
        (
            "planted_free_assign",
            "\n(defun h04-planted-free-assign-fn ()\n  (setq h04-nonexistent-assign-sym-beta 42))\n",
        ),
        (
            "planted_unused_param",
            "\n(defun h04-planted-unused-fn (h04-used h04-unused-param-gamma)\n  h04-used)\n",
        ),
        (
            "planted_shadow_defvar",
            "\n(defvar h04-planted-special-delta 1)\n(defun h04-planted-shadow-fn (v)\n  (let ((h04-planted-special-delta v))\n    h04-planted-special-delta))\n",
        ),
        (
            "planted_multi_bugs",
            "\n(defun h04-planted-multi-fn (h04-keep h04-drop-eps)\n  (setq h04-missing-set-zeta 1)\n  (list h04-keep h04-missing-ref-eta))\n",
        ),
    ]
    for (tag, snippet), (label, data, is_lex, style) in zip(injections, clean_items[:5]):
        src = decode_elisp_bytes(data) + snippet
        variants.append((f"{tag}::{label}", src.encode("utf-8"), True, style))
    return variants


# ---------------------------------------------------------------------------
# Main Experiment Driver
# ---------------------------------------------------------------------------


def _sample_files(
    pool: Sequence[pathlib.Path], k: int, rng: random.Random, exclude: Set[pathlib.Path]
) -> List[pathlib.Path]:
    cands = [p for p in pool if p not in exclude]
    rng.shuffle(cands)
    return sorted(cands[:k])


def run_experiment(
    emacs_root: pathlib.Path,
    emacs_bin: str,
    seed: int,
    planted_bad_mode: bool,
) -> Tuple[Dict[str, Any], int]:
    rng = random.Random(seed)
    lisp_dir = emacs_root / "lisp"

    with tempfile.TemporaryDirectory(prefix="flp_h04_") as tmp_str:
        tmp_dir = pathlib.Path(tmp_str)

        # Pass 1: Global Special Variable Table
        t1 = time.perf_counter()
        global_tbl, all_files, header_audit = build_global_special_table(emacs_root, emacs_bin)
        t1_elapsed = round(time.perf_counter() - t1, 3)

        files_by_style = header_audit.pop("_files_by_style")
        no_bc_files = header_audit.pop("_no_bc_files")
        c_src_only_sample = header_audit.pop("_c_src_only_sample")

        # Mandatory planted negative control (4 classic scope traps)
        planted_nc = run_planted_negative_control(emacs_bin, global_tbl, tmp_dir)

        if planted_bad_mode:
            payload = {
                "experiment": "H04",
                "mode": "planted_bad",
                "timestamp_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
                "config": {
                    "emacs_root": str(emacs_root),
                    "emacs_bin": emacs_bin,
                    "emacs_version": global_tbl.emacs_version,
                    "seed": seed,
                },
                "planted_negative_control": planted_nc,
                "verdict": (
                    "NEGATIVE_CONTROL_TRIGGERED: all 4 planted scope traps detected and "
                    "broken detector rejected; exiting non-zero as expected."
                    if planted_nc["pass"]
                    else "NEGATIVE_CONTROL_FAILURE: detector failed to catch planted traps!"
                ),
            }
            # --planted-bad always exits non-zero (1 if control works as designed, 2 if broken)
            return payload, (1 if planted_nc["pass"] else 2)

        # Pass 2: Representative 50-file sample (25 lexical-space + 25 lexical-no-space)
        t2 = time.perf_counter()
        sample_space = _sample_files(files_by_style["space"], 25, rng, exclude=set())
        sample_nospace = _sample_files(files_by_style["no_space"], 25, rng, exclude=set())
        pass2_files = sample_space + sample_nospace

        pass2_totals = {
            "lexical_local": 0,
            "dynamic_special_known": 0,
            "buffer_local_special": 0,
            "dynamic_legacy_file": 0,
            "free_unresolved": 0,
            "dynamic_capture_let": 0,
            "buffer_local_rebind_let": 0,
            "unused_lexical": 0,
        }
        pass2_ablation_totals = dict(pass2_totals)
        pass2_parse_errors = 0
        pass2_per_file: List[Dict[str, Any]] = []

        for fpath in pass2_files:
            rel = str(fpath.relative_to(lisp_dir))
            data = fpath.read_bytes()
            hdr = detect_file_headers(data)
            parsed = parse_elisp(decode_elisp_bytes(data))
            pass2_parse_errors += len(parsed.errors)
            rep = analyze_file_scope(
                rel, parsed.forms, len(parsed.errors), hdr["lexical"], hdr["style"], global_tbl
            )
            for k, v in rep.counts.items():
                pass2_totals[k] += v
            pass2_per_file.append(
                {
                    "file": rel,
                    "lexical_file": hdr["lexical"],
                    "header_style": hdr["style"],
                    "parse_errors": len(parsed.errors),
                    **rep.counts,
                }
            )

        # Simulated-legacy ablation on the 25 no-space files (clearly labeled!)
        for fpath in sample_nospace:
            rel = str(fpath.relative_to(lisp_dir))
            data = fpath.read_bytes()
            parsed = parse_elisp(decode_elisp_bytes(data))
            rep_leg = analyze_file_scope(
                rel, parsed.forms, len(parsed.errors), False, "simulated_legacy_stripped_cookie", global_tbl
            )
            for k, v in rep_leg.counts.items():
                pass2_ablation_totals[k] += v

        # Real non-lexical files found in emacs/test/ (if any)
        real_non_lex_reports: List[Dict[str, Any]] = []
        for rel_t in header_audit["test_corpus_non_lexical_files"][:12]:
            tf = emacs_root / rel_t
            if not tf.is_file():
                continue
            data = tf.read_bytes()
            parsed = parse_elisp(decode_elisp_bytes(data))
            rep_t = analyze_file_scope(
                rel_t, parsed.forms, len(parsed.errors), False, "real_non_lexical_test", global_tbl
            )
            real_non_lex_reports.append(
                {"file": rel_t, "parse_errors": len(parsed.errors), **rep_t.counts}
            )

        t2_elapsed = round(time.perf_counter() - t2, 3)

        # Pass 3: Live GNU Emacs 32 Byte-Compiler Oracle on 20 disjoint held-out real files
        t3 = time.perf_counter()
        pass2_set = set(pass2_files) | no_bc_files
        # Prefer representative non-generated files <= 120 KiB for fast, clean oracle checks
        small_space = [p for p in files_by_style["space"] if p not in pass2_set and p.stat().st_size <= 120_000]
        small_nospace = [p for p in files_by_style["no_space"] if p not in pass2_set and p.stat().st_size <= 120_000]
        heldout_space = _sample_files(small_space, 10, rng, exclude=set())
        heldout_nospace = _sample_files(small_nospace, 10, rng, exclude=set())
        heldout_files = heldout_space + heldout_nospace

        real_items: List[Tuple[str, bytes, bool, str]] = []
        for fpath in heldout_files:
            rel = str(fpath.relative_to(lisp_dir))
            data = fpath.read_bytes()
            hdr = detect_file_headers(data)
            real_items.append((rel, data, hdr["lexical"], hdr["style"]))

        oracle_real = _evaluate_oracle_batch(real_items, emacs_bin, global_tbl, tmp_dir)

        planted_variants = build_planted_bug_variants(real_items)
        oracle_planted = _evaluate_oracle_batch(planted_variants, emacs_bin, global_tbl, tmp_dir)

        combined_metrics = {}
        for cat in ("free_read", "free_assign", "free_var_any", "unused_lexical"):
            mr = oracle_real["metrics"][cat]
            mp = oracle_planted["metrics"][cat]
            combined_metrics[cat] = _prf(mr["tp"] + mp["tp"], mr["fp"] + mp["fp"], mr["fn"] + mp["fn"])

        t3_elapsed = round(time.perf_counter() - t3, 3)

        # Honest architectural decision verdict
        m_free = oracle_real["metrics"]["free_var_any"]
        m_comb_free = combined_metrics["free_var_any"]
        m_comb_unused = combined_metrics["unused_lexical"]
        cross_fn = oracle_real["fn_causes"].get("cross_file_defvar_over_optimism", 0)

        l1_sufficient = (
            m_comb_free["precision"] >= 0.85
            and m_comb_free["recall"] >= 0.85
            and m_comb_unused["recall"] >= 0.85
            and planted_nc["pass"]
        )
        verdict = (
            "PASS_L1_SUFFICIENT_WITH_CROSSFILE_NOTE"
            if l1_sufficient
            else "REQUIRE_TIER2_BYTE_COMPILE_GATE"
        )

        payload = {
            "experiment": "H04",
            "title": "fLSP Dual Scope Resolution vs. GNU Emacs 32 Byte-Compiler Oracle",
            "timestamp_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
            "config": {
                "emacs_root": str(emacs_root),
                "emacs_bin": emacs_bin,
                "emacs_version": global_tbl.emacs_version,
                "seed": seed,
                "pass2_sample_size": len(pass2_files),
                "oracle_heldout_size": len(heldout_files),
                "oracle_planted_variants_size": len(planted_variants),
            },
            "corpus_header_audit": header_audit,
            "pass1_global_special_table": {
                "elapsed_s": t1_elapsed,
                "files_scanned": global_tbl.files_scanned,
                "parse_errors": global_tbl.parse_errors,
                "c_builtin_method": global_tbl.c_builtin_method,
                "counts": {
                    **global_tbl.counts,
                    "total_unique_global_special": len(global_tbl.special),
                    "total_unique_buffer_local": len(global_tbl.buffer_local),
                },
                "sample_c_src_only": c_src_only_sample,
            },
            "pass2_scope_classification": {
                "elapsed_s": t2_elapsed,
                "sample_selection": (
                    "25 random files from lexical-binding: t (with space, n=1277) + "
                    "25 random files from lexical-binding:t (no space, n=402), seed="
                    f"{seed}"
                ),
                "files_analyzed": len(pass2_files),
                "parse_errors": pass2_parse_errors,
                "totals_actual_corpus": pass2_totals,
                "totals_simulated_legacy_ablation_25": pass2_ablation_totals,
                "per_file_summary": pass2_per_file,
                "real_non_lexical_test_files": real_non_lex_reports,
            },
            "oracle_byte_compile_crosscheck": {
                "elapsed_s": t3_elapsed,
                "heldout_real_files_count": len(heldout_files),
                "heldout_real_files": [x[0] for x in real_items],
                "real_files_compile_errors": oracle_real["compile_errors"],
                "metrics_real_heldout_20": oracle_real["metrics"],
                "metrics_planted_bug_variants": oracle_planted["metrics"],
                "metrics_combined": combined_metrics,
                "disagreement_root_causes": {
                    "real_fp_counts": oracle_real["fp_causes"],
                    "real_fn_counts": oracle_real["fn_causes"],
                    "planted_fp_counts": oracle_planted["fp_causes"],
                    "planted_fn_counts": oracle_planted["fn_causes"],
                    "sample_disagreements": oracle_real["sample_disagreements"],
                },
                "cross_file_defvar_insight": {
                    "fn_due_to_unrequired_global_defvar": cross_fn,
                    "examples": oracle_real["cross_file_fn_examples"],
                },
                "per_file_real": oracle_real["per_file"],
                "per_file_planted": oracle_planted["per_file"],
            },
            "planted_negative_control": planted_nc,
            "decision_recommendation": {
                "hypothesis_id": "H04",
                "verdict": verdict,
                "thresholds_evaluated": {
                    "combined_free_var_precision_ge_0_85": m_comb_free["precision"] >= 0.85,
                    "combined_free_var_recall_ge_0_85": m_comb_free["recall"] >= 0.85,
                    "combined_unused_lexical_recall_ge_0_85": m_comb_unused["recall"] >= 0.85,
                    "planted_4_of_4_and_blind_rejected": planted_nc["pass"],
                },
                "rationale": (
                    f"Real 20-file held-out free_var_any P={m_free['precision']} R={m_free['recall']} "
                    f"(cross-file unrequired-defvar FN={cross_fn}); combined (real+planted) "
                    f"free_var_any P={m_comb_free['precision']} R={m_comb_free['recall']}, "
                    f"unused_lexical P={m_comb_unused['precision']} R={m_comb_unused['recall']}; "
                    f"planted negative control {planted_nc['detected_count']}/4. "
                    "When renaming or migrating to lexical-binding: t, L1 must distinguish "
                    "whole-corpus special vars from file-required byte-compile visibility."
                ),
            },
        }
        return payload, (0 if planted_nc["pass"] else 1)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="H04 PoC: fLSP Dual Scope Resolution vs. GNU Emacs 32 Byte-Compiler Oracle"
    )
    ap.add_argument("--out", help="Output JSON report path")
    ap.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run negative control on 4 classic scope traps and exit non-zero",
    )
    ap.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", DEFAULT_EMACS_ROOT),
        help="Path to read-only GNU Emacs source tree",
    )
    ap.add_argument(
        "--emacs-bin",
        default=os.environ.get("EMACS_BIN", DEFAULT_EMACS_BIN),
        help="Path to GNU Emacs 32 oracle binary",
    )
    ap.add_argument("--seed", type=int, default=42, help="Deterministic sampling seed")
    args = ap.parse_args(argv)

    if not args.out and not args.planted_bad:
        ap.error("Specify --out <path.json> and/or --planted-bad")

    emacs_root = pathlib.Path(args.emacs_root)
    if not (emacs_root / "lisp").is_dir():
        print(f"ERROR: EMACS_ROOT/lisp not found: {emacs_root / 'lisp'}", file=sys.stderr)
        return 2
    if not (pathlib.Path(args.emacs_bin).is_file() or shutil.which(args.emacs_bin)):
        print(f"ERROR: EMACS_BIN not found or not executable: {args.emacs_bin}", file=sys.stderr)
        return 2

    payload, exit_code = run_experiment(
        emacs_root=emacs_root,
        emacs_bin=args.emacs_bin,
        seed=args.seed,
        planted_bad_mode=args.planted_bad,
    )

    if args.out:
        out_path = pathlib.Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")

    # Concise stdout summary
    if args.planted_bad:
        nc = payload["planted_negative_control"]
        print(
            f"[H04 --planted-bad] detected={nc['detected_count']}/{nc['expected_count']} "
            f"blind_rejected={nc['broken_detector_sanity']['rejected_as_expected']} "
            f"exit={exit_code}"
        )
    else:
        p1 = payload["pass1_global_special_table"]["counts"]
        p2 = payload["pass2_scope_classification"]["totals_actual_corpus"]
        oc = payload["oracle_byte_compile_crosscheck"]["metrics_combined"]
        nc = payload["planted_negative_control"]
        print(
            f"[H04] specials={p1['total_unique_global_special']} "
            f"buf_local={p1['total_unique_buffer_local']} | "
            f"pass2(50) lex={p2['lexical_local']} dyn={p2['dynamic_special_known']} "
            f"bl={p2['buffer_local_special']} leg={p2['dynamic_legacy_file']} "
            f"free={p2['free_unresolved']} | "
            f"oracle_comb free_P={oc['free_var_any']['precision']} R={oc['free_var_any']['recall']} "
            f"unused_P={oc['unused_lexical']['precision']} R={oc['unused_lexical']['recall']} | "
            f"planted={nc['detected_count']}/4 | "
            f"verdict={payload['decision_recommendation']['verdict']}"
        )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
