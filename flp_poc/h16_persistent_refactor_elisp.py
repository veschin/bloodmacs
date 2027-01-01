#!/usr/bin/env python3
"""H16 PoC: fRefactor over Persistent Lossless Red-Green CST + fLSP Scope Graph.

Experiments:
  A - Scope-safe rename across 6 Elisp surfaces (defun, ;;;###autoload,
      declare-function, advice-add, docstring `sym', and lexical shadowing +
      prose comment untouched), verified with live Emacs byte-compile and ERT.
  B - Dark-matter guarded safe delete (allows provably unused internal helper;
      refuses interactive, autoload, add-hook, advice-add, keymap, and dynamic
      funcall/intern with structured blocking_items), checked on fixture and
      real emacs/lisp/ files.
  C - Real-world legacy non-lexical -> lexical-binding: t codemod on 5 genuine
      pre-migration emacs/lisp/ blobs extracted read-only from EMACS_ROOT Git
      history (plus explicit corpus audit of the 1,277 + 402 = 1,679 header
      variants in current GNU Emacs 32.0.50 lisp/).
  D - Pareto 2-domain module split (provide/require/declare-function + live
      byte-compile + ERT), dirty human edit optimistic-hash conflict, and
      atomic mid-commit rollback on fault at file #7 of 10.

CLI:
  python3 h16_persistent_refactor_elisp.py --out <path.json>
  python3 h16_persistent_refactor_elisp.py --planted-bad [--out <path.json>]
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

DEFAULT_EMACS_ROOT = Path("/home/veschin/work/bloodmacs/emacs")
DEFAULT_EMACS_BIN = Path("/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs")

# Known Emacs built-in / global special variables that should not be reported
# as undeclared user free variables during static lexical-binding audits.
KNOWN_SPECIAL_VARS: Set[str] = {
    "t",
    "nil",
    "default-directory",
    "case-fold-search",
    "case-replace",
    "inhibit-read-only",
    "inhibit-modification-hooks",
    "inhibit-message",
    "standard-output",
    "standard-input",
    "load-path",
    "load-file-name",
    "byte-compile-current-file",
    "buffer-file-name",
    "buffer-read-only",
    "major-mode",
    "mode-name",
    "point",
    "mark-active",
    "transient-mark-mode",
    "current-prefix-arg",
    "prefix-arg",
    "this-command",
    "last-command",
    "last-input-event",
    "exec-path",
    "process-environment",
    "system-type",
    "emacs-version",
    "lexical-binding",
    "debug-on-error",
    "coding-system-for-read",
    "coding-system-for-write",
    "buffer-file-coding-system",
    "fill-column",
    "tab-width",
    "indent-tabs-mode",
    "truncate-lines",
    "selective-display",
    "font-lock-defaults",
    "font-lock-keywords",
    "comment-start",
    "comment-end",
    "syntax-table",
    "window-configuration-change-hook",
    "post-command-hook",
    "pre-command-hook",
    "after-save-hook",
    "before-save-hook",
    "kill-buffer-hook",
    "emacs-startup-hook",
    "minibuffer-setup-hook",
    "user-emacs-directory",
    "noninteractive",
    "gc-cons-threshold",
    "max-specpdl-size",
    "max-lisp-eval-depth",
    "print-length",
    "print-level",
    "print-circle",
    "print-escape-newlines",
    "match-data",
    "deactivate-mark",
    "save-match-data",
    "enable-recursive-minibuffers",
    "completion-ignore-case",
    "read-buffer-completion-ignore-case",
    "read-file-name-completion-ignore-case",
}

ARGLIST_KEYWORDS: Set[str] = {
    "&optional",
    "&rest",
    "&body",
    "&key",
    "&aux",
    "&allow-other-keys",
    "&whole",
    "&environment",
}

BINDING_DEF_HEADS: Set[str] = {"defun", "defmacro", "defsubst", "cl-defun", "cl-defmacro", "cl-defsubst"}
SPECIAL_VAR_HEADS: Set[str] = {"defvar", "defvar-local", "defcustom", "defconst"}

# Historical pre-migration blobs from EMACS_ROOT Git history (verified read-only).
HISTORICAL_NON_LEXICAL_SPECS: List[Tuple[str, str]] = [
    ("b5e3cc3bc59^", "lisp/org/ob-julia.el"),
    ("a5b761ec334^", "lisp/org/ox-koma-letter.el"),
    ("b0e96e554c0^", "lisp/language/ethio-util.el"),
    ("cc5f2803785^", "lisp/net/dictionary.el"),
    ("841dcfa7c35^", "lisp/loadhist.el"),
]


# ---------------------------------------------------------------------------
# 1. Persistent Lossless Red-Green CST (Roslyn / rowan-inspired)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GreenNode:
    """Immutable, position-free syntax node forming a structurally shared DAG."""

    kind: str
    width: int
    text: str = ""
    children: Tuple["GreenNode", ...] = ()
    content_hash: str = ""

    def to_text(self) -> str:
        if not self.children:
            return self.text
        return "".join(c.to_text() for c in self.children)

    def node_count(self) -> int:
        return 1 + sum(c.node_count() for c in self.children)

    def is_trivia(self) -> bool:
        return self.kind in ("WS", "NEWLINE", "COMMENT")

    def is_token(self) -> bool:
        return not self.children


class GreenFactory:
    """Interns common trivia and deduplicates identical green leaves/subtrees."""

    def __init__(self) -> None:
        self._leaf_cache: Dict[Tuple[str, str], GreenNode] = {}
        self.intern_hits = 0
        self.intern_misses = 0
        # Pre-cache common whitespace/punctuation trivia (Roslyn optimization).
        for kind, text in [
            ("WS", " "),
            ("WS", "  "),
            ("WS", "    "),
            ("WS", "\t"),
            ("NEWLINE", "\n"),
            ("LPAREN", "("),
            ("RPAREN", ")"),
            ("LBRACKET", "["),
            ("RBRACKET", "]"),
            ("QUOTE", "'"),
            ("BACKQUOTE", "`"),
            ("COMMA", ","),
            ("COMMA_AT", ",@"),
            ("SHARP_QUOTE", "#'"),
        ]:
            self.leaf(kind, text)

    def leaf(self, kind: str, text: str) -> GreenNode:
        key = (kind, text)
        hit = self._leaf_cache.get(key)
        if hit is not None:
            self.intern_hits += 1
            return hit
        self.intern_misses += 1
        h = hashlib.blake2b(f"{kind}:{text}".encode("latin-1", "replace"), digest_size=8).hexdigest()
        node = GreenNode(kind=kind, width=len(text), text=text, children=(), content_hash=h)
        if len(text) <= 64 and kind in ("WS", "NEWLINE", "LPAREN", "RPAREN", "LBRACKET", "RBRACKET",
                                         "QUOTE", "BACKQUOTE", "COMMA", "COMMA_AT", "SHARP_QUOTE",
                                         "SYMBOL", "KEYWORD"):
            self._leaf_cache[key] = node
        return node

    def branch(self, kind: str, children: Sequence[GreenNode]) -> GreenNode:
        tup = tuple(children)
        width = sum(c.width for c in tup)
        h_in = kind + ":" + ",".join(c.content_hash for c in tup)
        h = hashlib.blake2b(h_in.encode("ascii", "replace"), digest_size=8).hexdigest()
        return GreenNode(kind=kind, width=width, text="", children=tup, content_hash=h)


@dataclass(frozen=True)
class RedCursor:
    """Ephemeral top-down facade carrying absolute offset and structural path."""

    green: GreenNode
    offset: int
    path: Tuple[int, ...] = ()

    @property
    def kind(self) -> str:
        return self.green.kind

    @property
    def end(self) -> int:
        return self.offset + self.green.width

    def iter_children(self) -> Iterable["RedCursor"]:
        pos = self.offset
        for idx, ch in enumerate(self.green.children):
            yield RedCursor(green=ch, offset=pos, path=self.path + (idx,))
            pos += ch.width

    def non_trivia_children(self) -> List["RedCursor"]:
        return [c for c in self.iter_children() if not c.green.is_trivia()]


def replace_at_path(
    factory: GreenFactory,
    root: GreenNode,
    path: Tuple[int, ...],
    new_node: GreenNode,
) -> Tuple[GreenNode, int, int]:
    """Persistently replace one subtree; returns (new_root, rebuilt, reused)."""
    if not path:
        return new_node, 1, 0
    idx = path[0]
    new_children = list(root.children)
    rebuilt = 1
    reused = 0
    for i, ch in enumerate(root.children):
        if i == idx:
            updated, rb, ru = replace_at_path(factory, ch, path[1:], new_node)
            new_children[i] = updated
            rebuilt += rb
            reused += ru
        else:
            reused += ch.node_count()
    return factory.branch(root.kind, new_children), rebuilt, reused


def apply_path_replacements(
    factory: GreenFactory,
    root: GreenNode,
    replacements: Dict[Tuple[int, ...], GreenNode],
) -> Tuple[GreenNode, int, int]:
    """Apply many non-overlapping path replacements bottom-up in a single pass."""
    if not replacements:
        return root, 0, root.node_count()

    # Build a small trie of paths to visit.
    def _apply(node: GreenNode, prefix: Tuple[int, ...], targets: Dict[Tuple[int, ...], GreenNode]) -> Tuple[GreenNode, int, int]:
        if prefix in targets:
            return targets[prefix], 1, 0
        if not node.children:
            return node, 0, 1
        # Partition targets by next child index.
        by_idx: Dict[int, Dict[Tuple[int, ...], GreenNode]] = {}
        plen = len(prefix)
        for p, repl in targets.items():
            if len(p) > plen:
                ci = p[plen]
                by_idx.setdefault(ci, {})[p] = repl
        if not by_idx:
            return node, 0, node.node_count()
        new_children = list(node.children)
        rebuilt = 1
        reused = 0
        for i, ch in enumerate(node.children):
            sub = by_idx.get(i)
            if sub:
                updated, rb, ru = _apply(ch, prefix + (i,), sub)
                new_children[i] = updated
                rebuilt += rb
                reused += ru
            else:
                reused += ch.node_count()
        return factory.branch(node.kind, new_children), rebuilt, reused

    return _apply(root, (), replacements)


def _is_delim(ch: str) -> bool:
    return ch in " \t\r\n\f\v()[]\";'`,#"


def tokenize_elisp(text: str, factory: GreenFactory) -> List[GreenNode]:
    """Lossless Elisp tokenizer preserving every byte of trivia, strings, and comments."""
    tokens: List[GreenNode] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        # Newline
        if ch == "\n":
            tokens.append(factory.leaf("NEWLINE", "\n"))
            i += 1
        elif ch == "\r":
            if i + 1 < n and text[i + 1] == "\n":
                tokens.append(factory.leaf("NEWLINE", "\r\n"))
                i += 2
            else:
                tokens.append(factory.leaf("NEWLINE", "\r"))
                i += 1
        # Horizontal whitespace
        elif ch in " \t\f\v":
            j = i + 1
            while j < n and text[j] in " \t\f\v":
                j += 1
            tokens.append(factory.leaf("WS", text[i:j]))
            i = j
        # Line comment (excludes trailing newline so NEWLINE stays uniform)
        elif ch == ";":
            j = i + 1
            while j < n and text[j] not in "\r\n":
                j += 1
            tokens.append(factory.leaf("COMMENT", text[i:j]))
            i = j
        # String literal
        elif ch == '"':
            j = i + 1
            while j < n:
                c = text[j]
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c == '"':
                    j += 1
                    break
                j += 1
            tokens.append(factory.leaf("STRING", text[i:j]))
            i = j
        # Delimiters
        elif ch == "(":
            tokens.append(factory.leaf("LPAREN", "("))
            i += 1
        elif ch == ")":
            tokens.append(factory.leaf("RPAREN", ")"))
            i += 1
        elif ch == "[":
            tokens.append(factory.leaf("LBRACKET", "["))
            i += 1
        elif ch == "]":
            tokens.append(factory.leaf("RBRACKET", "]"))
            i += 1
        elif ch == "'":
            tokens.append(factory.leaf("QUOTE", "'"))
            i += 1
        elif ch == "`":
            tokens.append(factory.leaf("BACKQUOTE", "`"))
            i += 1
        elif ch == ",":
            if i + 1 < n and text[i + 1] == "@":
                tokens.append(factory.leaf("COMMA_AT", ",@"))
                i += 2
            else:
                tokens.append(factory.leaf("COMMA", ","))
                i += 1
        # Reader macro '#'
        elif ch == "#":
            if i + 1 < n and text[i + 1] == "'":
                tokens.append(factory.leaf("SHARP_QUOTE", "#'"))
                i += 2
            elif i + 1 < n and text[i + 1] == "(":
                tokens.append(factory.leaf("SHARP_PREFIX", "#"))
                i += 1
            elif i + 1 < n and text[i + 1] == '"':
                tokens.append(factory.leaf("SHARP_PREFIX", "#"))
                i += 1
            elif i + 1 < n and text[i + 1] == "[":
                tokens.append(factory.leaf("SHARP_PREFIX", "#"))
                i += 1
            elif i + 1 < n and text[i + 1] in "sS^&xXoObB@":
                j = i + 2
                # Handle radix like #16rFF or #s(...) or #^...
                if text[i + 1] in "xXoObB":
                    while j < n and not _is_delim(text[j]):
                        j += 1
                    tokens.append(factory.leaf("NUMBER", text[i:j]))
                    i = j
                elif text[i + 1] == "@":
                    j = i + 2
                    while j < n and text[j].isdigit():
                        j += 1
                    tokens.append(factory.leaf("SHARP_PREFIX", text[i:j]))
                    i = j
                else:
                    tokens.append(factory.leaf("SHARP_PREFIX", text[i:j]))
                    i = j
            else:
                j = i + 1
                while j < n and not _is_delim(text[j]):
                    if text[j] == "\\" and j + 1 < n:
                        j += 2
                    else:
                        j += 1
                tokens.append(factory.leaf("READER_ATOM", text[i:j]))
                i = j
        # Character literal (?a, ?\n, ?\(, ?\", ?\\, ?\C-x, ?\N{...}, ?\x41)
        elif ch == "?" and i + 1 < n and text[i + 1] not in " \t\r\n":
            j = i + 1
            if text[j] == "\\":
                j += 1
                if j < n and text[j] in "CMsSHAm":
                    # Modifier chains like \C-\M-a or \C-x
                    while j < n and text[j] in "CMsSHAm" and j + 1 < n and text[j + 1] == "-":
                        j += 2
                        if j < n and text[j] == "\\":
                            j += 1
                    if j < n:
                        if text[j] == "N" and j + 1 < n and text[j + 1] == "{":
                            close = text.find("}", j + 2)
                            j = close + 1 if close != -1 else n
                        else:
                            j += 1
                elif j < n and text[j] == "N" and j + 1 < n and text[j + 1] == "{":
                    close = text.find("}", j + 2)
                    j = close + 1 if close != -1 else n
                elif j < n and text[j] in "xuU":
                    j += 1
                    while j < n and text[j] in "0123456789abcdefABCDEF":
                        j += 1
                elif j < n and text[j] in "01234567":
                    while j < n and text[j] in "01234567":
                        j += 1
                elif j < n:
                    j += 1
            else:
                j += 1
            tokens.append(factory.leaf("CHAR", text[i:j]))
            i = j
        # Dotted pair dot
        elif ch == "." and (i + 1 >= n or _is_delim(text[i + 1])):
            tokens.append(factory.leaf("DOT", "."))
            i += 1
        # Atom: number, keyword, or symbol (with backslash escapes)
        else:
            j = i
            while j < n:
                c = text[j]
                if c == "\\" and j + 1 < n:
                    j += 2
                    continue
                if c in " \t\r\n\f\v()[]\";'`,":
                    break
                # Stop at '#' only when it starts a reader form? In Elisp symbols
                # can contain '#' (e.g. foo#bar, buffer-local#1), so keep '#' inside atoms.
                j += 1
            tok = text[i:j]
            if re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?", tok):
                tokens.append(factory.leaf("NUMBER", tok))
            elif tok.startswith(":") and len(tok) > 1:
                tokens.append(factory.leaf("KEYWORD", tok))
            else:
                tokens.append(factory.leaf("SYMBOL", tok))
            i = j
    return tokens


def parse_elisp(text: str, factory: Optional[GreenFactory] = None) -> Tuple[GreenNode, GreenFactory]:
    """Parse Elisp source into an immutable lossless GreenNode tree (error-recovering)."""
    fac = factory or GreenFactory()
    tokens = tokenize_elisp(text, fac)
    n = len(tokens)
    pos = 0

    def _parse_sequence(close_kind: Optional[str], container_kind: str) -> GreenNode:
        nonlocal pos
        children: List[GreenNode] = []
        while pos < n:
            tok = tokens[pos]
            if close_kind is not None and tok.kind == close_kind:
                children.append(tok)
                pos += 1
                return fac.branch(container_kind, children)
            if tok.kind == "LPAREN":
                children.append(_parse_list())
            elif tok.kind == "LBRACKET":
                children.append(_parse_vector())
            elif tok.kind in ("QUOTE", "BACKQUOTE", "COMMA", "COMMA_AT", "SHARP_QUOTE", "SHARP_PREFIX"):
                children.append(_parse_prefixed())
            else:
                children.append(tok)
                pos += 1
        return fac.branch(container_kind, children)

    def _parse_list() -> GreenNode:
        nonlocal pos
        lp = tokens[pos]
        pos += 1
        children: List[GreenNode] = [lp]
        while pos < n:
            tok = tokens[pos]
            if tok.kind == "RPAREN":
                children.append(tok)
                pos += 1
                return fac.branch("LIST", children)
            if tok.kind == "LPAREN":
                children.append(_parse_list())
            elif tok.kind == "LBRACKET":
                children.append(_parse_vector())
            elif tok.kind in ("QUOTE", "BACKQUOTE", "COMMA", "COMMA_AT", "SHARP_QUOTE", "SHARP_PREFIX"):
                children.append(_parse_prefixed())
            else:
                children.append(tok)
                pos += 1
        # Unclosed paren recovery: keep parsed children intact.
        return fac.branch("ERROR_LIST", children)

    def _parse_vector() -> GreenNode:
        nonlocal pos
        lb = tokens[pos]
        pos += 1
        children: List[GreenNode] = [lb]
        while pos < n:
            tok = tokens[pos]
            if tok.kind == "RBRACKET":
                children.append(tok)
                pos += 1
                return fac.branch("VECTOR", children)
            if tok.kind == "LPAREN":
                children.append(_parse_list())
            elif tok.kind == "LBRACKET":
                children.append(_parse_vector())
            elif tok.kind in ("QUOTE", "BACKQUOTE", "COMMA", "COMMA_AT", "SHARP_QUOTE", "SHARP_PREFIX"):
                children.append(_parse_prefixed())
            else:
                children.append(tok)
                pos += 1
        return fac.branch("ERROR_VECTOR", children)

    def _parse_prefixed() -> GreenNode:
        nonlocal pos
        prefix = tokens[pos]
        pos += 1
        children: List[GreenNode] = [prefix]
        # Attach following trivia only inside the prefixed node if needed to keep exact order.
        while pos < n and tokens[pos].is_trivia():
            children.append(tokens[pos])
            pos += 1
        if pos < n:
            nxt = tokens[pos]
            if nxt.kind == "LPAREN":
                children.append(_parse_list())
            elif nxt.kind == "LBRACKET":
                children.append(_parse_vector())
            elif nxt.kind in ("QUOTE", "BACKQUOTE", "COMMA", "COMMA_AT", "SHARP_QUOTE", "SHARP_PREFIX"):
                children.append(_parse_prefixed())
            else:
                children.append(nxt)
                pos += 1
        kind_map = {
            "QUOTE": "QUOTED",
            "BACKQUOTE": "BACKQUOTED",
            "COMMA": "UNQUOTED",
            "COMMA_AT": "SPLICED",
            "SHARP_QUOTE": "FUNC_QUOTED",
            "SHARP_PREFIX": "SHARP_FORM",
        }
        return fac.branch(kind_map.get(prefix.kind, "PREFIXED"), children)

    root = _parse_sequence(None, "ROOT")
    return root, fac


def list_elements(cursor: RedCursor) -> List[RedCursor]:
    """Return logical elements of a LIST cursor (excluding parens and trivia)."""
    return [c for c in cursor.iter_children() if c.kind not in ("LPAREN", "RPAREN") and not c.green.is_trivia()]


def unwrap_prefixed(cursor: RedCursor) -> Optional[RedCursor]:
    """Return inner form of QUOTED/FUNC_QUOTED/etc."""
    for c in cursor.iter_children():
        if not c.green.is_trivia() and c.kind not in (
            "QUOTE", "BACKQUOTE", "COMMA", "COMMA_AT", "SHARP_QUOTE", "SHARP_PREFIX"
        ):
            return c
    return None


def collect_comments(node: GreenNode) -> List[str]:
    out: List[str] = []
    if node.kind == "COMMENT":
        out.append(node.text)
    for ch in node.children:
        out.extend(collect_comments(ch))
    return out


def line_col_of_offset(text: str, offset: int) -> Tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    nl = text.rfind("\n", 0, offset)
    col = offset + 1 if nl == -1 else (offset - nl)
    return line, col


# ---------------------------------------------------------------------------
# 2. fLSP Scope Graph Analyzer
# ---------------------------------------------------------------------------

@dataclass
class LexicalBinding:
    name: str
    kind: str  # "arg" | "let" | "let*" | "condition-case" | "dolist" | "dotimes"
    scope_id: int
    path: Tuple[int, ...]
    offset: int
    is_special: bool = False
    is_ignored: bool = False
    used_count: int = 0
    enclosing_fn: str = ""
    enclosing_has_eval: bool = False
    is_default_expr_arg: bool = False


@dataclass
class FileScopeAnalysis:
    special_vars: Set[str] = field(default_factory=set)
    defined_fns: Dict[str, RedCursor] = field(default_factory=dict)
    bindings: List[LexicalBinding] = field(default_factory=list)
    free_var_refs: List[Tuple[str, int, str]] = field(default_factory=list)  # (name, offset, fn)
    declared_ignored: Set[Tuple[int, str]] = field(default_factory=set)


def _extract_declared_ignores(body_forms: Sequence[RedCursor]) -> Set[str]:
    """Collect symbols explicitly marked ignored via (declare (ignore ...))."""
    ignored: Set[str] = set()
    for form in body_forms:
        if form.kind != "LIST":
            continue
        elems = list_elements(form)
        if not elems or elems[0].kind != "SYMBOL" or elems[0].green.text != "declare":
            continue
        for spec in elems[1:]:
            if spec.kind != "LIST":
                continue
            se = list_elements(spec)
            if se and se[0].kind == "SYMBOL" and se[0].green.text in ("ignore", "ignorable"):
                for sym in se[1:]:
                    if sym.kind == "SYMBOL":
                        ignored.add(sym.green.text)
    return ignored


def _subtree_uses_dynamic_eval(cursor: RedCursor) -> bool:
    """Conservatively detect eval/boundp/symbol-value/set/makunbound inside a form."""
    if cursor.kind == "LIST":
        elems = list_elements(cursor)
        if elems and elems[0].kind == "SYMBOL":
            head = elems[0].green.text
            if head in ("eval", "symbol-value", "boundp", "set", "makunbound", "cl-eval-when"):
                return True
    for c in cursor.iter_children():
        if _subtree_uses_dynamic_eval(c):
            return True
    return False


def _collect_special_vars(root: RedCursor) -> Set[str]:
    specials: Set[str] = set()

    def _walk(cur: RedCursor) -> None:
        if cur.kind == "LIST":
            elems = list_elements(cur)
            if elems and elems[0].kind == "SYMBOL":
                head = elems[0].green.text
                if head in SPECIAL_VAR_HEADS and len(elems) >= 2 and elems[1].kind == "SYMBOL":
                    specials.add(elems[1].green.text)
                elif head in ("defvar-local", "defvaralias") and len(elems) >= 2 and elems[1].kind == "SYMBOL":
                    specials.add(elems[1].green.text)
                elif head == "declare-function":
                    return
                elif head in ("eval-and-compile", "eval-when-compile", "progn", "when", "unless", "if",
                              "with-eval-after-load"):
                    for sub in elems[1:]:
                        _walk(sub)
                    return
        elif cur.kind == "ROOT":
            for sub in cur.non_trivia_children():
                _walk(sub)

    _walk(root)
    return specials


def _parse_arg_symbols(arglist_cursor: RedCursor) -> List[RedCursor]:
    """Extract parameter symbol cursors from an Elisp / cl-defun arglist."""
    out: List[RedCursor] = []
    if arglist_cursor.kind != "LIST":
        return out
    in_key = False
    for el in list_elements(arglist_cursor):
        if el.kind == "SYMBOL":
            txt = el.green.text
            if txt in ARGLIST_KEYWORDS:
                in_key = txt == "&key"
                continue
            out.append(el)
        elif el.kind == "LIST" and in_key:
            # (&key (name default) ((:kw var) default))
            sub = list_elements(el)
            if sub:
                first = sub[0]
                if first.kind == "SYMBOL":
                    out.append(first)
                elif first.kind == "LIST":
                    s2 = list_elements(first)
                    if len(s2) >= 2 and s2[1].kind == "SYMBOL":
                        out.append(s2[1])
    return out


def analyze_scopes(root_green: GreenNode) -> FileScopeAnalysis:
    """Compute lexical scopes, special vars, binding usage, and free var refs."""
    root = RedCursor(root_green, 0, ())
    analysis = FileScopeAnalysis()
    file_specials = _collect_special_vars(root)
    analysis.special_vars.update(file_specials)
    all_specials = file_specials | KNOWN_SPECIAL_VARS
    next_scope_id = 1

    # Track defun names first.
    for top in root.non_trivia_children():
        if top.kind == "LIST":
            elems = list_elements(top)
            if len(elems) >= 2 and elems[0].kind == "SYMBOL" and elems[0].green.text in BINDING_DEF_HEADS:
                if elems[1].kind == "SYMBOL":
                    analysis.defined_fns[elems[1].green.text] = top

    def _new_scope() -> int:
        nonlocal next_scope_id
        sid = next_scope_id
        next_scope_id += 1
        return sid

    def _lookup(env: List[Dict[str, LexicalBinding]], name: str) -> Optional[LexicalBinding]:
        for frame in reversed(env):
            b = frame.get(name)
            if b is not None:
                return b
        return None

    def _walk(
        cur: RedCursor,
        env: List[Dict[str, LexicalBinding]],
        fn_name: str,
        fn_has_eval: bool,
        in_value_pos: bool = True,
        skip_docstring: bool = False,
    ) -> None:
        if cur.green.is_trivia():
            return
        if cur.kind == "SYMBOL":
            if not in_value_pos:
                return
            name = cur.green.text
            if name in ("t", "nil") or name.startswith(":"):
                return
            b = _lookup(env, name)
            if b is not None:
                b.used_count += 1
            elif name not in all_specials and name not in analysis.defined_fns:
                analysis.free_var_refs.append((name, cur.offset, fn_name))
            return
        if cur.kind in ("STRING", "NUMBER", "CHAR", "KEYWORD", "DOT", "READER_ATOM"):
            return
        if cur.kind in ("QUOTED", "FUNC_QUOTED"):
            # Plain quoted data does not read lexical vars.
            return
        if cur.kind == "BACKQUOTED":
            # Only unquoted subforms evaluate variables.
            def _walk_bq(node: RedCursor) -> None:
                if node.kind in ("UNQUOTED", "SPLICED"):
                    inner = unwrap_prefixed(node)
                    if inner is not None:
                        _walk(inner, env, fn_name, fn_has_eval, True)
                    return
                for c in node.iter_children():
                    _walk_bq(c)
            _walk_bq(cur)
            return
        if cur.kind == "VECTOR":
            for c in cur.non_trivia_children():
                if c.kind not in ("LBRACKET", "RBRACKET"):
                    _walk(c, env, fn_name, fn_has_eval, True)
            return
        if cur.kind in ("UNQUOTED", "SPLICED"):
            inner = unwrap_prefixed(cur)
            if inner is not None:
                _walk(inner, env, fn_name, fn_has_eval, True)
            return
        if cur.kind != "LIST":
            for c in cur.non_trivia_children():
                _walk(c, env, fn_name, fn_has_eval, True)
            return

        elems = list_elements(cur)
        if not elems:
            return
        head_cur = elems[0]
        if head_cur.kind != "SYMBOL":
            for el in elems:
                _walk(el, env, fn_name, fn_has_eval, True)
            return
        head = head_cur.green.text

        # Declarations and metadata forms with non-evaluated symbol slots
        if head in ("quote", "function", "declare-function", "provide", "require", "defgroup",
                    "defface", "autoload", "declare"):
            return

        if head in SPECIAL_VAR_HEADS:
            # (defvar sym [init] [doc])
            if len(elems) >= 3:
                _walk(elems[2], env, fn_name, fn_has_eval, True)
            return

        if head in BINDING_DEF_HEADS and len(elems) >= 3:
            def_name = elems[1].green.text if elems[1].kind == "SYMBOL" else "<anon>"
            arglist = elems[2]
            body = elems[3:]
            # Strip optional docstring and interactive/declare prefixes while tracking declares
            decl_ignores = _extract_declared_ignores(body)
            has_eval = any(_subtree_uses_dynamic_eval(bf) for bf in body)
            sid = _new_scope()
            frame: Dict[str, LexicalBinding] = {}
            for arg_cur in _parse_arg_symbols(arglist):
                aname = arg_cur.green.text
                is_sp = aname in all_specials
                b = LexicalBinding(
                    name=aname,
                    kind="arg",
                    scope_id=sid,
                    path=arg_cur.path,
                    offset=arg_cur.offset,
                    is_special=is_sp,
                    is_ignored=(aname.startswith("_") or aname in decl_ignores),
                    enclosing_fn=def_name,
                    enclosing_has_eval=has_eval,
                )
                analysis.bindings.append(b)
                if not is_sp:
                    frame[aname] = b
            # Note: macros can capture/use args differently; mark defmacro args as ignored for codemod safety.
            if head in ("defmacro", "cl-defmacro"):
                for b in frame.values():
                    b.is_ignored = True
            new_env = env + [frame]
            body_start = 0
            if body and body[0].kind == "STRING":
                body_start = 1
            for bf in body[body_start:]:
                # Skip plain interactive spec string
                if bf.kind == "LIST":
                    be = list_elements(bf)
                    if be and be[0].kind == "SYMBOL" and be[0].green.text == "declare":
                        continue
                    if be and be[0].kind == "SYMBOL" and be[0].green.text == "interactive":
                        if len(be) >= 2 and be[1].kind != "STRING":
                            _walk(be[1], new_env, def_name, has_eval, True)
                        continue
                _walk(bf, new_env, def_name, has_eval, True)
            return

        if head == "lambda" and len(elems) >= 2:
            arglist = elems[1]
            body = elems[2:]
            decl_ignores = _extract_declared_ignores(body)
            has_eval = fn_has_eval or any(_subtree_uses_dynamic_eval(bf) for bf in body)
            sid = _new_scope()
            frame = {}
            for arg_cur in _parse_arg_symbols(arglist):
                aname = arg_cur.green.text
                is_sp = aname in all_specials
                b = LexicalBinding(
                    name=aname,
                    kind="arg",
                    scope_id=sid,
                    path=arg_cur.path,
                    offset=arg_cur.offset,
                    is_special=is_sp,
                    is_ignored=(aname.startswith("_") or aname in decl_ignores),
                    enclosing_fn=fn_name,
                    enclosing_has_eval=has_eval,
                )
                analysis.bindings.append(b)
                if not is_sp:
                    frame[aname] = b
            new_env = env + [frame]
            body_start = 1 if (body and body[0].kind == "STRING") else 0
            for bf in body[body_start:]:
                _walk(bf, new_env, fn_name, has_eval, True)
            return

        if head in ("let", "let*") and len(elems) >= 2 and elems[1].kind == "LIST":
            bind_specs = list_elements(elems[1])
            body = elems[2:]
            sid = _new_scope()
            frame = {}
            seq = head == "let*"
            cur_env = env + [frame] if seq else env
            pending: List[Tuple[str, LexicalBinding]] = []
            for spec in bind_specs:
                if spec.kind == "SYMBOL":
                    vname = spec.green.text
                    vcur = spec
                    val_cur = None
                elif spec.kind == "LIST":
                    se = list_elements(spec)
                    if not se or se[0].kind != "SYMBOL":
                        continue
                    vcur = se[0]
                    vname = vcur.green.text
                    val_cur = se[1] if len(se) >= 2 else None
                else:
                    continue
                if val_cur is not None:
                    _walk(val_cur, cur_env, fn_name, fn_has_eval, True)
                is_sp = vname in all_specials
                b = LexicalBinding(
                    name=vname,
                    kind=head,
                    scope_id=sid,
                    path=vcur.path,
                    offset=vcur.offset,
                    is_special=is_sp,
                    is_ignored=vname.startswith("_"),
                    enclosing_fn=fn_name,
                    enclosing_has_eval=fn_has_eval,
                )
                analysis.bindings.append(b)
                if not is_sp:
                    if seq:
                        frame[vname] = b
                    else:
                        pending.append((vname, b))
            if not seq:
                for vname, b in pending:
                    frame[vname] = b
                cur_env = env + [frame]
            for bf in body:
                _walk(bf, cur_env, fn_name, fn_has_eval, True)
            return

        if head == "cond":
            # Every cond clause is (TEST BODY...), where TEST is in value position.
            for clause in elems[1:]:
                if clause.kind == "LIST":
                    for sub in list_elements(clause):
                        _walk(sub, env, fn_name, fn_has_eval, True)
            return

        if head in ("cl-case", "case", "cl-ecase", "cl-typecase") and len(elems) >= 2:
            # First arg is evaluated; each clause is (KEY-DATUM BODY...).
            _walk(elems[1], env, fn_name, fn_has_eval, True)
            for clause in elems[2:]:
                if clause.kind == "LIST":
                    for sub in list_elements(clause)[1:]:
                        _walk(sub, env, fn_name, fn_has_eval, True)
            return

        if head in ("condition-case", "condition-case-unless-debug") and len(elems) >= 3:
            var_cur = elems[1]
            protected = elems[2]
            handlers = elems[3:]
            _walk(protected, env, fn_name, fn_has_eval, True)
            sid = _new_scope()
            frame = {}
            if var_cur.kind == "SYMBOL" and var_cur.green.text != "nil":
                vname = var_cur.green.text
                is_sp = vname in all_specials
                b = LexicalBinding(
                    name=vname,
                    kind="condition-case",
                    scope_id=sid,
                    path=var_cur.path,
                    offset=var_cur.offset,
                    is_special=is_sp,
                    is_ignored=vname.startswith("_"),
                    enclosing_fn=fn_name,
                    enclosing_has_eval=fn_has_eval,
                )
                analysis.bindings.append(b)
                if not is_sp:
                    frame[vname] = b
            h_env = env + [frame] if frame else env
            for h in handlers:
                if h.kind == "LIST":
                    he = list_elements(h)
                    for hb in he[1:]:
                        _walk(hb, h_env, fn_name, fn_has_eval, True)
            return

        if head in ("dolist", "dotimes") and len(elems) >= 2 and elems[1].kind == "LIST":
            spec = list_elements(elems[1])
            body = elems[2:]
            if spec and spec[0].kind == "SYMBOL":
                if len(spec) >= 2:
                    _walk(spec[1], env, fn_name, fn_has_eval, True)
                sid = _new_scope()
                vcur = spec[0]
                vname = vcur.green.text
                is_sp = vname in all_specials
                b = LexicalBinding(
                    name=vname,
                    kind=head,
                    scope_id=sid,
                    path=vcur.path,
                    offset=vcur.offset,
                    is_special=is_sp,
                    is_ignored=vname.startswith("_"),
                    enclosing_fn=fn_name,
                    enclosing_has_eval=fn_has_eval,
                )
                analysis.bindings.append(b)
                frame = {} if is_sp else {vname: b}
                new_env = env + [frame]
                if len(spec) >= 3:
                    _walk(spec[2], new_env, fn_name, fn_has_eval, True)
                for bf in body:
                    _walk(bf, new_env, fn_name, fn_has_eval, True)
                return

        if head in ("setq", "setq-local", "setq-default"):
            # Odd positions are variable targets (still count as lexical uses so
            # we never rename a mutated variable to _var), even positions are values.
            for idx in range(1, len(elems)):
                _walk(elems[idx], env, fn_name, fn_has_eval, True)
            return

        # Macro bindings that introduce local symbols without simple let syntax:
        # walk conservatively so referenced symbols inside are counted, while
        # skipping head position (function call slot).
        if head in ("if-let", "if-let*", "when-let", "when-let*", "pcase-let", "pcase-let*",
                    "cl-destructuring-bind", "cl-multiple-value-bind", "cl-letf", "cl-loop",
                    "pcase", "cl-flet", "cl-labels"):
            # Mark all symbols appearing inside these forms as potentially referenced.
            def _touch_all(node: RedCursor) -> None:
                if node.kind == "SYMBOL":
                    b = _lookup(env, node.green.text)
                    if b is not None:
                        b.used_count += 1
                    return
                if node.kind in ("STRING", "NUMBER", "CHAR", "KEYWORD"):
                    return
                for c in node.iter_children():
                    _touch_all(c)
            for el in elems[1:]:
                _touch_all(el)
            return

        # Normal function/macro call: skip function head symbol as a variable reference.
        for el in elems[1:]:
            _walk(el, env, fn_name, fn_has_eval, True)

    for top in root.non_trivia_children():
        _walk(top, [], "<toplevel>", False, True)

    return analysis


# ---------------------------------------------------------------------------
# 3. Transactional Multi-File Commit Engine (Optimistic Hash + Atomic Rollback)
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class PlannedFileEdit:
    path: Path
    expected_sha256: str
    new_bytes: bytes
    summary: str = ""


@dataclass
class RefactorPlan:
    description: str
    edits: List[PlannedFileEdit]


def apply_plan(
    plan: RefactorPlan,
    fault_on_index: Optional[int] = None,
    disable_rollback: bool = False,
) -> Dict[str, object]:
    """Apply a multi-file RefactorPlan with optimistic concurrency and atomic rollback."""
    # Phase 1: optimistic hash verification BEFORE writing a single byte.
    for edit in plan.edits:
        if not edit.path.exists():
            return {
                "status": "optimistic_hash_conflict",
                "conflict_file": str(edit.path),
                "reason": "file_missing",
                "bytes_overwritten": 0,
                "files_written": 0,
                "files_rolled_back": 0,
            }
        actual_sha = sha256_bytes(edit.path.read_bytes())
        if actual_sha != edit.expected_sha256:
            return {
                "status": "optimistic_hash_conflict",
                "conflict_file": str(edit.path),
                "expected_sha256": edit.expected_sha256,
                "actual_sha256": actual_sha,
                "reason": "external_edit_detected",
                "bytes_overwritten": 0,
                "files_written": 0,
                "files_rolled_back": 0,
            }

    # Phase 2: snapshot originals for exact rollback.
    backups: List[Tuple[Path, bytes, int]] = []
    for edit in plan.edits:
        st = edit.path.stat()
        backups.append((edit.path, edit.path.read_bytes(), st.st_mode & 0o777))

    # Phase 3: staged atomic per-file writes with reverse rollback on fault.
    written_indices: List[int] = []
    total_bytes = 0
    try:
        for idx, edit in enumerate(plan.edits):
            if fault_on_index is not None and idx == fault_on_index:
                raise OSError(f"Simulated I/O fault on commit file index {idx} ({edit.path.name})")
            tmp_path = edit.path.with_name(f".{edit.path.name}.flp.tmp")
            tmp_path.write_bytes(edit.new_bytes)
            os.chmod(tmp_path, backups[idx][2])
            os.replace(tmp_path, edit.path)
            written_indices.append(idx)
            total_bytes += len(edit.new_bytes)
    except OSError as exc:
        rolled_back = 0
        if not disable_rollback:
            for idx in reversed(written_indices):
                orig_path, orig_bytes, orig_mode = backups[idx]
                tmp_rb = orig_path.with_name(f".{orig_path.name}.flp.rb")
                tmp_rb.write_bytes(orig_bytes)
                os.chmod(tmp_rb, orig_mode)
                os.replace(tmp_rb, orig_path)
                rolled_back += 1
        # Clean up any stray temp files.
        for edit in plan.edits:
            for suffix in (".flp.tmp", ".flp.rb"):
                p = edit.path.with_name(f".{edit.path.name}{suffix}")
                if p.exists():
                    p.unlink()
        return {
            "status": "rolled_back" if not disable_rollback else "partial_commit_corrupted",
            "fault_index": fault_on_index,
            "error": str(exc),
            "bytes_overwritten": 0 if not disable_rollback else total_bytes,
            "files_written": len(written_indices),
            "files_rolled_back": rolled_back,
        }

    return {
        "status": "committed",
        "bytes_overwritten": total_bytes,
        "files_written": len(written_indices),
        "files_rolled_back": 0,
    }


# ---------------------------------------------------------------------------
# 4. Live Emacs Oracle Helpers (byte-compile + ERT)
# ---------------------------------------------------------------------------

def run_byte_compile(emacs_bin: Path, target_file: Path, load_dir: Optional[Path] = None) -> Dict[str, object]:
    cmd = [str(emacs_bin), "-Q", "--batch"]
    if load_dir is not None:
        cmd.extend(["-L", str(load_dir)])
    cmd.extend(["-f", "batch-byte-compile", str(target_file)])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    combined = proc.stdout + "\n" + proc.stderr
    warnings = [ln.strip() for ln in combined.splitlines() if ": Warning:" in ln]
    errors = [ln.strip() for ln in combined.splitlines() if ": Error:" in ln]
    unused_lex_warnings = [
        w for w in warnings if "Unused lexical " in w
    ]
    return {
        "returncode": proc.returncode,
        "errors": errors,
        "warnings": warnings,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "unused_lexical_warning_count": len(unused_lex_warnings),
    }


def run_ert_file(emacs_bin: Path, test_file: Path, load_dir: Path) -> Dict[str, object]:
    cmd = [
        str(emacs_bin), "-Q", "--batch",
        "-L", str(load_dir),
        "-l", "ert",
        "-l", str(test_file),
        "-f", "ert-run-tests-batch-and-exit",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    combined = proc.stdout + "\n" + proc.stderr
    passed_m = re.search(r"Passed:\s+(\d+)", combined)
    failed_m = re.search(r"Failed:\s+(\d+)", combined)
    if not passed_m:
        ran_m = re.search(r"Ran\s+(\d+)\s+tests?,\s+(\d+)\s+results?\s+as\s+expected", combined)
        if ran_m:
            passed_count = int(ran_m.group(2))
            failed_count = max(0, int(ran_m.group(1)) - passed_count)
        else:
            passed_count = 0
            failed_count = 0 if proc.returncode == 0 else 1
    else:
        passed_count = int(passed_m.group(1))
        failed_count = int(failed_m.group(1)) if failed_m else (0 if proc.returncode == 0 else 1)
    return {
        "returncode": proc.returncode,
        "passed": passed_count,
        "failed": failed_count,
        "tail": "\n".join(combined.strip().splitlines()[-8:]),
    }


# ---------------------------------------------------------------------------
# 5. Experiment A: Scope-Safe Rename Across All 6 Elisp Surfaces
# ---------------------------------------------------------------------------

def rename_function_in_tree(
    factory: GreenFactory,
    root_green: GreenNode,
    old_name: str,
    new_name: str,
    disable_scope_guard: bool = False,
) -> Tuple[GreenNode, Dict[str, object]]:
    """Rename function old_name -> new_name across Lisp-2 function/doc/advice/declare surfaces."""
    root = RedCursor(root_green, 0, ())
    replacements: Dict[Tuple[int, ...], GreenNode] = {}
    stats: Dict[str, int] = {
        "defun_sites": 0,
        "autoload_cookies_preserved": 0,
        "declare_function_sites": 0,
        "advice_add_sites": 0,
        "call_sites": 0,
        "func_quote_sites": 0,
        "docstring_ref_sites": 0,
        "lexical_shadow_untouched": 0,
        "lexical_shadow_corrupted": 0,
        "comments_untouched": 0,
    }
    doc_pat = re.compile(rf"`{re.escape(old_name)}'")

    # Detect ;;;###autoload immediately preceding (defun old_name ...)
    children = list(root.iter_children())
    for i, ch in enumerate(children):
        if ch.kind == "COMMENT" and ch.green.text.startswith(";;;###autoload"):
            # Look ahead skipping WS/NEWLINE for (defun old_name ...)
            for j in range(i + 1, min(i + 5, len(children))):
                nxt = children[j]
                if nxt.green.is_trivia():
                    continue
                if nxt.kind == "LIST":
                    ne = list_elements(nxt)
                    if len(ne) >= 2 and ne[0].kind == "SYMBOL" and ne[0].green.text in BINDING_DEF_HEADS:
                        if ne[1].kind == "SYMBOL" and ne[1].green.text == old_name:
                            stats["autoload_cookies_preserved"] += 1
                break
        elif ch.kind == "COMMENT" and old_name in ch.green.text:
            stats["comments_untouched"] += 1

    def _replace_sym(cur: RedCursor, bucket: str) -> None:
        replacements[cur.path] = factory.leaf("SYMBOL", new_name)
        stats[bucket] += 1

    def _maybe_update_docstring(cur: RedCursor) -> None:
        if cur.kind == "STRING" and doc_pat.search(cur.green.text):
            new_str = doc_pat.sub(f"`{new_name}'", cur.green.text)
            replacements[cur.path] = factory.leaf("STRING", new_str)
            stats["docstring_ref_sites"] += len(doc_pat.findall(cur.green.text))

    def _walk(cur: RedCursor, shadowed_vars: Set[str]) -> None:
        if cur.kind == "COMMENT":
            return
        if cur.kind == "LIST":
            elems = list_elements(cur)
            if not elems:
                return
            head_cur = elems[0]
            if head_cur.kind == "SYMBOL":
                head = head_cur.green.text
                if head in BINDING_DEF_HEADS and len(elems) >= 3:
                    if elems[1].kind == "SYMBOL" and elems[1].green.text == old_name:
                        _replace_sym(elems[1], "defun_sites")
                    arg_names = {a.green.text for a in _parse_arg_symbols(elems[2])}
                    body = elems[3:]
                    if body and body[0].kind == "STRING":
                        _maybe_update_docstring(body[0])
                        body = body[1:]
                    for bf in body:
                        _walk(bf, shadowed_vars | arg_names)
                    return

                if head == "declare-function" and len(elems) >= 2:
                    if elems[1].kind == "SYMBOL" and elems[1].green.text == old_name:
                        _replace_sym(elems[1], "declare_function_sites")
                    return

                if head == "advice-add" and len(elems) >= 2:
                    target = elems[1]
                    if target.kind in ("QUOTED", "FUNC_QUOTED"):
                        inner = unwrap_prefixed(target)
                        if inner is not None and inner.kind == "SYMBOL" and inner.green.text == old_name:
                            _replace_sym(inner, "advice_add_sites")
                    for rest in elems[2:]:
                        _walk(rest, shadowed_vars)
                    return

                if head in ("let", "let*") and len(elems) >= 2 and elems[1].kind == "LIST":
                    new_shadow = set(shadowed_vars)
                    for spec in list_elements(elems[1]):
                        if spec.kind == "LIST":
                            se = list_elements(spec)
                            if se and se[0].kind == "SYMBOL":
                                vcur = se[0]
                                if len(se) >= 2:
                                    _walk(se[1], new_shadow if head == "let*" else shadowed_vars)
                                if vcur.green.text == old_name:
                                    if disable_scope_guard:
                                        _replace_sym(vcur, "lexical_shadow_corrupted")
                                    else:
                                        stats["lexical_shadow_untouched"] += 1
                                new_shadow.add(vcur.green.text)
                        elif spec.kind == "SYMBOL":
                            if spec.green.text == old_name:
                                if disable_scope_guard:
                                    _replace_sym(spec, "lexical_shadow_corrupted")
                                else:
                                    stats["lexical_shadow_untouched"] += 1
                            new_shadow.add(spec.green.text)
                    for bf in elems[2:]:
                        _walk(bf, new_shadow)
                    return

                # Function call position in Lisp-2: ALWAYS function namespace, never shadowed by lexical let var.
                if head == old_name:
                    _replace_sym(head_cur, "call_sites")
                elif head == "funcall" and len(elems) >= 2 and elems[1].kind in ("FUNC_QUOTED", "QUOTED"):
                    inner = unwrap_prefixed(elems[1])
                    if inner is not None and inner.kind == "SYMBOL" and inner.green.text == old_name:
                        _replace_sym(inner, "func_quote_sites")

                for el in elems[1:]:
                    _walk(el, shadowed_vars)
                return

        if cur.kind == "FUNC_QUOTED":
            inner = unwrap_prefixed(cur)
            if inner is not None and inner.kind == "SYMBOL" and inner.green.text == old_name:
                _replace_sym(inner, "func_quote_sites")
            return

        if cur.kind == "SYMBOL" and cur.green.text == old_name:
            if cur.green.text in shadowed_vars:
                if disable_scope_guard:
                    _replace_sym(cur, "lexical_shadow_corrupted")
                else:
                    stats["lexical_shadow_untouched"] += 1
            return

        if cur.kind == "QUOTED":
            return

        for c in cur.non_trivia_children():
            _walk(c, shadowed_vars)

    for top in root.non_trivia_children():
        _walk(top, set())

    new_root, rebuilt, reused = apply_path_replacements(factory, root_green, replacements)
    stats["rebuilt_nodes"] = rebuilt
    stats["reused_nodes"] = reused
    stats["total_replacements"] = len(replacements)
    return new_root, stats


def run_experiment_a(emacs_bin: Path, disable_scope_guard: bool) -> Dict[str, object]:
    core_src = """\
;;; core-pkg.el --- Core fixture for H16 rename -*- lexical-binding: t; -*-

;; Note: keep legacy lexical variable foo distinct from function foo.

;;;###autoload
(defun foo (x)
  "Compute transformed X.
Callers may combine `foo' with local bindings."
  (let ((foo 1))
    ;; Shadowing lexical variable foo must remain untouched.
    (+ foo (* 2 x))))

(defun core-pkg-double-call (x)
  "Invoke `foo' via both direct call and function quote."
  (let ((foo 100))
    (+ foo (foo x) (funcall #'foo x))))

(provide 'core-pkg)
;;; core-pkg.el ends here
"""
    ext_src = """\
;;; core-ext.el --- Extension fixture for H16 rename -*- lexical-binding: t; -*-

(declare-function foo "core-pkg" (x))

(defun core-ext-wrapper (orig-fn x)
  "Around advice wrapping `foo' with an offset."
  (+ 5 (funcall orig-fn x)))

(advice-add 'foo :around #'core-ext-wrapper)

(defun core-ext-run (x)
  "Delegate to `foo'."
  (let ((foo 7))
    (list foo (foo x))))

(provide 'core-ext)
;;; core-ext.el ends here
"""
    test_src = """\
;;; core-pkg-tests.el --- ERT tests for H16 rename -*- lexical-binding: t; -*-

(require 'ert)
(require 'core-pkg)
(require 'core-ext)

(ert-deftest h16-rename-semantics ()
  (should (equal (core-ext-run 3) '(7 12)))
  (should (= (core-pkg-double-call 4) 128)))

(provide 'core-pkg-tests)
;;; core-pkg-tests.el ends here
"""
    with tempfile.TemporaryDirectory(prefix="flp_h16_a_") as td:
        td_path = Path(td)
        files = {
            "core-pkg.el": core_src,
            "core-ext.el": ext_src,
            "core-pkg-tests.el": test_src,
        }
        for name, content in files.items():
            (td_path / name).write_text(content, encoding="utf-8")

        pre_ert = run_ert_file(emacs_bin, td_path / "core-pkg-tests.el", td_path)

        factory = GreenFactory()
        agg_stats: Dict[str, int] = {}
        comments_preserved = True
        roundtrip_ok = True
        edits: List[PlannedFileEdit] = []

        for name, content in files.items():
            p = td_path / name
            tree, factory = parse_elisp(content, factory)
            if tree.to_text() != content:
                roundtrip_ok = False
            before_comments = collect_comments(tree)
            new_tree, st = rename_function_in_tree(
                factory, tree, "foo", "bar", disable_scope_guard=disable_scope_guard
            )
            after_comments = collect_comments(new_tree)
            if before_comments != after_comments:
                comments_preserved = False
            for k, v in st.items():
                agg_stats[k] = agg_stats.get(k, 0) + v
            new_text = new_tree.to_text()
            edits.append(
                PlannedFileEdit(
                    path=p,
                    expected_sha256=sha256_bytes(p.read_bytes()),
                    new_bytes=new_text.encode("utf-8"),
                    summary=f"rename foo -> bar in {name}",
                )
            )

        commit_res = apply_plan(RefactorPlan("H16 Experiment A rename foo -> bar", edits))

        # Verify byte-compile and ERT on refactored files.
        bc_results = {}
        for name in ("core-pkg.el", "core-ext.el"):
            bc_results[name] = run_byte_compile(emacs_bin, td_path / name, td_path)
        post_ert = run_ert_file(emacs_bin, td_path / "core-pkg-tests.el", td_path)

        # Explicitly verify lexical variable foo and plain prose comment remain intact.
        post_core = (td_path / "core-pkg.el").read_text(encoding="utf-8")
        lexical_let_intact = "(let ((foo 1))" in post_core and "(+ foo (* 2 x))" in post_core
        prose_comment_intact = ";; Note: keep legacy lexical variable foo distinct from function foo." in post_core
        autoload_intact = ";;;###autoload\n(defun bar (x)" in post_core
        post_ext = (td_path / "core-ext.el").read_text(encoding="utf-8")
        declare_updated = '(declare-function bar "core-pkg" (x))' in post_ext
        advice_updated = "(advice-add 'bar :around #'core-ext-wrapper)" in post_ext
        docstring_updated = "`bar'" in post_core and "`bar'" in post_ext and "`foo'" not in post_core and "`foo'" not in post_ext

        bc_clean = all(r["error_count"] == 0 and r["warning_count"] == 0 for r in bc_results.values())
        passed = (
            roundtrip_ok
            and comments_preserved
            and commit_res["status"] == "committed"
            and autoload_intact
            and declare_updated
            and advice_updated
            and docstring_updated
            and lexical_let_intact
            and prose_comment_intact
            and agg_stats.get("lexical_shadow_corrupted", 0) == 0
            and bc_clean
            and pre_ert["returncode"] == 0
            and post_ert["returncode"] == 0
        )

        return {
            "passed": passed,
            "roundtrip_exact": roundtrip_ok,
            "comments_preserved": comments_preserved,
            "autoload_preserved_above_renamed_defun": autoload_intact,
            "declare_function_updated": declare_updated,
            "advice_add_updated": advice_updated,
            "docstring_refs_updated": docstring_updated,
            "lexical_shadow_untouched": lexical_let_intact,
            "prose_comment_untouched": prose_comment_intact,
            "stats": agg_stats,
            "commit": commit_res,
            "byte_compile": bc_results,
            "ert_pre": pre_ert,
            "ert_post": post_ert,
            "green_intern_hits": factory.intern_hits,
        }


# ---------------------------------------------------------------------------
# 6. Experiment B: Dark-Matter Guarded Safe Delete
# ---------------------------------------------------------------------------

def check_safe_delete(
    text: str,
    target_fn: str,
    file_label: str,
) -> Tuple[bool, List[Dict[str, object]], Optional[RedCursor]]:
    """Return (allowed, blocking_items, defun_cursor) for safe-deleting target_fn."""
    tree, _ = parse_elisp(text)
    root = RedCursor(tree, 0, ())
    blockers: List[Dict[str, object]] = []
    target_defun: Optional[RedCursor] = None

    top_children = list(root.iter_children())
    for i, ch in enumerate(top_children):
        if ch.kind != "LIST":
            continue
        elems = list_elements(ch)
        if not elems or elems[0].kind != "SYMBOL":
            continue
        head = elems[0].green.text
        if head in BINDING_DEF_HEADS and len(elems) >= 2 and elems[1].kind == "SYMBOL" and elems[1].green.text == target_fn:
            target_defun = ch
            # 1. Check ;;;###autoload cookie immediately above
            for j in range(i - 1, max(-1, i - 4), -1):
                prev = top_children[j]
                if prev.green.is_trivia():
                    if prev.kind == "COMMENT" and prev.green.text.startswith(";;;###autoload"):
                        ln, col = line_col_of_offset(text, prev.offset)
                        blockers.append({
                            "kind": "autoload",
                            "file": file_label,
                            "line": ln,
                            "col": col,
                            "evidence": prev.green.text,
                        })
                        break
                    continue
                break
            # 2. Check (interactive ...) inside defun body
            for bf in elems[3:]:
                if bf.kind == "LIST":
                    be = list_elements(bf)
                    if be and be[0].kind == "SYMBOL" and be[0].green.text == "interactive":
                        ln, col = line_col_of_offset(text, bf.offset)
                        blockers.append({
                            "kind": "interactive",
                            "file": file_label,
                            "line": ln,
                            "col": col,
                            "evidence": bf.green.to_text(),
                        })

    # Walk full tree for direct callers and dark-matter references.
    def _walk(cur: RedCursor, in_target_def: bool) -> None:
        if cur.kind == "LIST":
            elems = list_elements(cur)
            if not elems:
                return
            head = elems[0].green.text if elems[0].kind == "SYMBOL" else ""
            if head in BINDING_DEF_HEADS and len(elems) >= 2 and elems[1].kind == "SYMBOL" and elems[1].green.text == target_fn:
                return  # skip own definition body
            if head == target_fn:
                ln, col = line_col_of_offset(text, cur.offset)
                blockers.append({
                    "kind": "direct_call",
                    "file": file_label,
                    "line": ln,
                    "col": col,
                    "evidence": cur.green.to_text()[:80],
                })
            elif head in ("add-hook", "remove-hook") and target_fn in cur.green.to_text():
                for el in elems[1:]:
                    if el.kind in ("QUOTED", "FUNC_QUOTED"):
                        inner = unwrap_prefixed(el)
                        if inner is not None and inner.kind == "SYMBOL" and inner.green.text == target_fn:
                            ln, col = line_col_of_offset(text, cur.offset)
                            blockers.append({
                                "kind": "add-hook",
                                "file": file_label,
                                "line": ln,
                                "col": col,
                                "evidence": cur.green.to_text()[:80],
                            })
            elif head in ("advice-add", "advice-remove") and target_fn in cur.green.to_text():
                for el in elems[1:]:
                    if el.kind in ("QUOTED", "FUNC_QUOTED"):
                        inner = unwrap_prefixed(el)
                        if inner is not None and inner.kind == "SYMBOL" and inner.green.text == target_fn:
                            ln, col = line_col_of_offset(text, cur.offset)
                            blockers.append({
                                "kind": "advice-add",
                                "file": file_label,
                                "line": ln,
                                "col": col,
                                "evidence": cur.green.to_text()[:80],
                            })
            elif head in ("define-key", "keymap-set", "global-set-key"):
                for el in elems[1:]:
                    if el.kind in ("QUOTED", "FUNC_QUOTED"):
                        inner = unwrap_prefixed(el)
                        if inner is not None and inner.kind == "SYMBOL" and inner.green.text == target_fn:
                            ln, col = line_col_of_offset(text, cur.offset)
                            blockers.append({
                                "kind": "keymap",
                                "file": file_label,
                                "line": ln,
                                "col": col,
                                "evidence": cur.green.to_text()[:80],
                            })
            elif head in ("intern", "intern-soft", "symbol-function", "funcall", "apply"):
                raw = cur.green.to_text()
                if f'"{target_fn}"' in raw or f"#'{target_fn}" in raw or f"'{target_fn}" in raw:
                    ln, col = line_col_of_offset(text, cur.offset)
                    blockers.append({
                        "kind": "dynamic_funcall_or_intern",
                        "file": file_label,
                        "line": ln,
                        "col": col,
                        "evidence": raw[:80],
                    })
            for el in elems[1:]:
                _walk(el, in_target_def)
            return
        for c in cur.non_trivia_children():
            _walk(c, in_target_def)

    _walk(root, False)
    return (len(blockers) == 0), blockers, target_defun


def delete_top_level_defun(text: str, target_fn: str) -> Tuple[str, bool]:
    """Delete a top-level defun from a lossless CST while preserving neighboring comments."""
    factory = GreenFactory()
    tree, factory = parse_elisp(text, factory)
    root = RedCursor(tree, 0, ())
    children = list(root.iter_children())
    target_idx: Optional[int] = None
    for i, ch in enumerate(children):
        if ch.kind == "LIST":
            elems = list_elements(ch)
            if len(elems) >= 2 and elems[0].kind == "SYMBOL" and elems[0].green.text in BINDING_DEF_HEADS:
                if elems[1].kind == "SYMBOL" and elems[1].green.text == target_fn:
                    target_idx = i
                    break
    if target_idx is None:
        return text, False
    drop: Set[int] = {target_idx}
    # Drop one trailing newline belonging to the deleted form only.
    if target_idx + 1 < len(children) and children[target_idx + 1].kind == "NEWLINE":
        drop.add(target_idx + 1)
    kept = [ch.green for i, ch in enumerate(children) if i not in drop]
    new_root = factory.branch("ROOT", kept)
    return new_root.to_text(), True


def run_experiment_b(emacs_root: Path, emacs_bin: Path) -> Dict[str, object]:
    fixture = """\
;;; dark-matter-pkg.el --- Fixture for H16 safe delete -*- lexical-binding: t; -*-

;; Keep this comment intact.
(defun pkg--unused-helper (x)
  "Provably unused internal helper."
  (* x 3))

(defun pkg-interactive-cmd ()
  "Exposed as M-x command."
  (interactive)
  (message "hi"))

;;;###autoload
(defun pkg-autoloaded-fn ()
  "Exported via autoload cookie."
  42)

(defun pkg-hook-fn ()
  "Invoked via hook list."
  nil)
(add-hook 'after-save-hook #'pkg-hook-fn)

(defun pkg-advised-fn (x)
  "Targeted by advice-add."
  x)
(advice-add 'pkg-advised-fn :filter-return #'identity)

(defvar pkg-mode-map (make-sparse-keymap))
(defun pkg-keymap-fn ()
  "Bound in keymap."
  nil)
(define-key pkg-mode-map (kbd "C-c k") #'pkg-keymap-fn)

(defun pkg-dynamic-target ()
  "Called via dynamic intern + funcall."
  'ok)

(defun pkg-dispatcher ()
  "Dynamic dispatch entrypoint."
  (funcall (intern "pkg-dynamic-target")))

(provide 'dark-matter-pkg)
;;; dark-matter-pkg.el ends here
"""
    cases = [
        ("pkg--unused-helper", True, None),
        ("pkg-interactive-cmd", False, "interactive"),
        ("pkg-autoloaded-fn", False, "autoload"),
        ("pkg-hook-fn", False, "add-hook"),
        ("pkg-advised-fn", False, "advice-add"),
        ("pkg-keymap-fn", False, "keymap"),
        ("pkg-dynamic-target", False, "dynamic_funcall_or_intern"),
    ]
    results: List[Dict[str, object]] = []
    all_ok = True

    for fn_name, expect_allowed, expect_blocker in cases:
        allowed, blockers, found = check_safe_delete(fixture, fn_name, "dark-matter-pkg.el")
        blocker_kinds = sorted({str(b["kind"]) for b in blockers})
        ok = (found is not None) and (allowed == expect_allowed) and (
            expect_blocker is None or expect_blocker in blocker_kinds
        )
        if not ok:
            all_ok = False
        results.append({
            "symbol": fn_name,
            "expected_allowed": expect_allowed,
            "actual_allowed": allowed,
            "expected_blocker": expect_blocker,
            "blocking_items": blockers,
            "ok": ok,
        })

    # Actually execute the allowed delete and byte-compile result.
    with tempfile.TemporaryDirectory(prefix="flp_h16_b_") as td:
        fp = Path(td) / "dark-matter-pkg.el"
        new_text, deleted = delete_top_level_defun(fixture, "pkg--unused-helper")
        before_comments = collect_comments(parse_elisp(fixture)[0])
        after_comments = collect_comments(parse_elisp(new_text)[0])
        fp.write_text(new_text, encoding="utf-8")
        bc = run_byte_compile(emacs_bin, fp)
        delete_ok = (
            deleted
            and "pkg--unused-helper" not in new_text
            and before_comments == after_comments
            and bc["error_count"] == 0
        )
        if not delete_ok:
            all_ok = False

    # Also verify against real emacs/lisp/abbrev.el (read-only).
    real_sample_checks: List[Dict[str, object]] = []
    abbrev_path = emacs_root / "lisp" / "abbrev.el"
    if abbrev_path.exists():
        abbrev_text = abbrev_path.read_text(encoding="utf-8", errors="replace")
        for sym in ("abbrev-mode", "define-abbrev"):
            allowed, blockers, found = check_safe_delete(abbrev_text, sym, "lisp/abbrev.el")
            if found is not None:
                ok = not allowed and len(blockers) > 0
                if not ok:
                    all_ok = False
                real_sample_checks.append({
                    "file": "lisp/abbrev.el",
                    "symbol": sym,
                    "allowed": allowed,
                    "blocker_kinds": sorted({str(b["kind"]) for b in blockers}),
                    "blocker_count": len(blockers),
                    "ok": ok,
                })

    return {
        "passed": all_ok,
        "cases": results,
        "executed_delete_verified": delete_ok,
        "executed_delete_byte_compile": bc,
        "real_emacs_lisp_checks": real_sample_checks,
    }


# ---------------------------------------------------------------------------
# 7. Experiment C: Real-World Legacy -> lexical-binding: t Codemod
# ---------------------------------------------------------------------------

def audit_corpus_lexical_binding(emacs_root: Path) -> Dict[str, object]:
    """Audit real lexical-binding directive variants across EMACS_ROOT/lisp/."""
    lisp_dir = emacs_root / "lisp"
    spaced_t = 0
    compact_t = 0
    non_lexical = 0
    total = 0
    for dp, _, fns in os.walk(lisp_dir):
        for fn in fns:
            if not fn.endswith(".el"):
                continue
            total += 1
            with open(os.path.join(dp, fn), "r", encoding="utf-8", errors="replace") as f:
                head = f.readline()
            if "lexical-binding: t" in head:
                spaced_t += 1
            elif "lexical-binding:t" in head:
                compact_t += 1
            else:
                non_lexical += 1
    comp_res = emacs_root / "test" / "src" / "comp-resources"
    test_dyn = []
    if comp_res.exists():
        for fn in sorted(os.listdir(comp_res)):
            if fn.endswith(".el"):
                with open(comp_res / fn, "r", encoding="utf-8", errors="replace") as f:
                    head = f.readline()
                if "lexical-binding: nil" in head:
                    test_dyn.append(f"test/src/comp-resources/{fn}")
    return {
        "lisp_total_el_files": total,
        "lexical_binding_spaced_t": spaced_t,
        "lexical_binding_compact_t": compact_t,
        "truly_non_lexical_in_lisp": non_lexical,
        "test_src_explicit_dyn_files": test_dyn,
        "note": (
            "In current GNU Emacs 32.0.50 lisp/, all 1,679 files already carry "
            "lexical-binding: t (1,277 spaced + 402 compact 'lexical-binding:t'). "
            "Experiment C therefore reads 5 genuine pre-migration non-lexical blobs "
            "directly from EMACS_ROOT Git history (read-only) to test the real codemod."
        ),
    }


def _add_lexical_binding_cookie(text: str) -> Tuple[str, bool]:
    """Insert lexical-binding: t into line 1 -*- header without altering other lines."""
    nl = text.find("\n")
    if nl == -1:
        head, rest = text, ""
    else:
        head, rest = text[:nl], text[nl:]
    if re.search(r"lexical-binding\s*:\s*t\b", head):
        return text, False
    if "-*-" in head:
        if re.search(r"lexical-binding\s*:\s*nil\b", head):
            new_head = re.sub(r"lexical-binding\s*:\s*nil\b", "lexical-binding: t", head, count=1)
        else:
            def _repl(m: re.Match[str]) -> str:
                inner = m.group(1).strip()
                if inner and not inner.endswith(";"):
                    inner = inner + ";"
                if inner:
                    return f"-*- {inner} lexical-binding: t; -*-"
                return "-*- lexical-binding: t; -*-"
            new_head = re.sub(r"-\*-(.*?)-\*-", _repl, head, count=1)
    else:
        cr = "\r" if head.endswith("\r") else ""
        base = head.rstrip("\r")
        new_head = f"{base}  -*- lexical-binding: t; -*-{cr}"
    return new_head + rest, True


def codemod_to_lexical_binding(raw_bytes: bytes) -> Tuple[bytes, Dict[str, object]]:
    """Run persistent-tree lexical-binding codemod using latin-1 byte-exact round-trip."""
    orig_text = raw_bytes.decode("latin-1")
    with_cookie, cookie_added = _add_lexical_binding_cookie(orig_text)

    factory = GreenFactory()
    tree, factory = parse_elisp(with_cookie, factory)
    assert tree.to_text() == with_cookie, "Lossless CST round-trip failed!"
    before_comments = collect_comments(tree)
    before_blanks = sum(1 for ln in orig_text.splitlines() if ln.strip() == "")

    # Strip only the header comment change when verifying comment purity.
    analysis = analyze_scopes(tree)

    # Identify provably unused lexical args/bindings safe to prefix with '_'.
    # For safety: skip special vars, already-ignored vars, macro args, and functions using eval/symbol-value.
    replacements: Dict[Tuple[int, ...], GreenNode] = {}
    renamed_bindings: List[Dict[str, object]] = []
    # Keep track of names already in same scope to avoid accidental collisions with existing _name.
    names_by_scope: Dict[int, Set[str]] = {}
    for b in analysis.bindings:
        names_by_scope.setdefault(b.scope_id, set()).add(b.name)

    for b in analysis.bindings:
        if b.used_count != 0 or b.is_special or b.is_ignored or b.enclosing_has_eval:
            continue
        if b.name.startswith("_"):
            continue
        new_name = "_" + b.name
        if new_name in names_by_scope.get(b.scope_id, set()):
            continue
        replacements[b.path] = factory.leaf("SYMBOL", new_name)
        renamed_bindings.append({
            "fn": b.enclosing_fn,
            "kind": b.kind,
            "old": b.name,
            "new": new_name,
        })

    new_tree, rebuilt, reused = apply_path_replacements(factory, tree, replacements)
    new_text = new_tree.to_text()
    after_comments = collect_comments(new_tree)
    after_blanks = sum(1 for ln in new_text.splitlines() if ln.strip() == "")

    # Line 1 intentionally gains the -*- lexical-binding: t; -*- cookie; all other comments identical.
    non_header_comments_exact = before_comments[1:] == after_comments[1:]
    blanks_exact = before_blanks == after_blanks
    line_count_exact = orig_text.count("\n") == new_text.count("\n")

    unique_free_vars = sorted({name for name, _, _ in analysis.free_var_refs})

    return new_text.encode("latin-1"), {
        "cookie_added": cookie_added,
        "unused_bindings_prefixed": len(renamed_bindings),
        "renamed_sample": renamed_bindings[:10],
        "free_var_candidates_count": len(unique_free_vars),
        "free_var_candidates_sample": unique_free_vars[:12],
        "comments_total_before": len(before_comments),
        "comments_total_after": len(after_comments),
        "non_header_comments_exact": non_header_comments_exact,
        "blank_lines_exact": blanks_exact,
        "line_count_exact": line_count_exact,
        "diff_line_purity": non_header_comments_exact and blanks_exact and line_count_exact,
        "rebuilt_nodes": rebuilt,
        "reused_nodes": reused,
    }


def run_experiment_c(emacs_root: Path, emacs_bin: Path) -> Dict[str, object]:
    audit = audit_corpus_lexical_binding(emacs_root)
    files_report: List[Dict[str, object]] = []
    all_ok = True

    with tempfile.TemporaryDirectory(prefix="flp_h16_c_") as td:
        td_path = Path(td)
        for rev, rel_path in HISTORICAL_NON_LEXICAL_SPECS:
            proc = subprocess.run(
                ["git", "-C", str(emacs_root), "show", f"{rev}:{rel_path}"],
                capture_output=True,
                timeout=15,
            )
            if proc.returncode != 0:
                all_ok = False
                files_report.append({"spec": f"{rev}:{rel_path}", "error": "git show failed", "ok": False})
                continue
            orig_bytes = proc.stdout
            fname = os.path.basename(rel_path)

            # 1. Baseline compile (original legacy non-lexical blob)
            base_fp = td_path / f"base_{fname}"
            base_fp.write_bytes(orig_bytes)
            base_bc = run_byte_compile(emacs_bin, base_fp)

            # 2. Naive cookie-only compile (to show real unused-lexical warnings uncovered)
            naive_text, _ = _add_lexical_binding_cookie(orig_bytes.decode("latin-1"))
            naive_fp = td_path / f"naive_{fname}"
            naive_fp.write_bytes(naive_text.encode("latin-1"))
            naive_bc = run_byte_compile(emacs_bin, naive_fp)

            # 3. Persistent-tree fRefactor codemod
            upgraded_bytes, cm_stats = codemod_to_lexical_binding(orig_bytes)
            up_fp = td_path / fname
            up_fp.write_bytes(upgraded_bytes)
            up_bc = run_byte_compile(emacs_bin, up_fp)

            ok = (
                up_bc["error_count"] == 0
                and up_bc["warning_count"] <= base_bc["warning_count"]
                and cm_stats["diff_line_purity"]
            )
            if not ok:
                all_ok = False

            files_report.append({
                "spec": f"{rev}:{rel_path}",
                "lines": orig_bytes.count(b"\n"),
                "baseline_errors": base_bc["error_count"],
                "baseline_warnings": base_bc["warning_count"],
                "naive_cookie_warnings": naive_bc["warning_count"],
                "naive_unused_lexical_warnings": naive_bc["unused_lexical_warning_count"],
                "upgraded_errors": up_bc["error_count"],
                "upgraded_warnings": up_bc["warning_count"],
                "upgraded_unused_lexical_warnings": up_bc["unused_lexical_warning_count"],
                "upgraded_warning_details": up_bc["warnings"],
                "codemod": cm_stats,
                "ok": ok,
            })

    return {
        "passed": all_ok,
        "corpus_audit": audit,
        "files_tested": len(files_report),
        "files": files_report,
    }


# ---------------------------------------------------------------------------
# 8. Experiment D: Pareto Module Split + Conflict + Atomic Rollback
# ---------------------------------------------------------------------------

def split_tangled_module(
    source_text: str,
    math_fns: Set[str],
    text_fns: Set[str],
) -> Tuple[str, str, Dict[str, object]]:
    """Split a tangled 2-domain Elisp file via persistent CST into math + text modules."""
    tree, _ = parse_elisp(source_text)
    root = RedCursor(tree, 0, ())
    children = list(root.iter_children())

    math_forms: List[str] = []
    text_forms: List[str] = []
    cross_domain_calls: Set[str] = set()
    pending_comments: List[str] = []

    for ch in children:
        if ch.kind == "COMMENT":
            txt = ch.green.text
            if txt.startswith(";;; tangled-pkg.el") or txt.startswith(";;; tangled-pkg.el ends"):
                continue
            pending_comments.append(txt)
            continue
        if ch.kind in ("WS", "NEWLINE"):
            continue
        if ch.kind == "LIST":
            elems = list_elements(ch)
            head = elems[0].green.text if elems and elems[0].kind == "SYMBOL" else ""
            if head == "provide":
                pending_comments.clear()
                continue
            if head in BINDING_DEF_HEADS and len(elems) >= 2 and elems[1].kind == "SYMBOL":
                fn_name = elems[1].green.text
                form_text = ("\n".join(pending_comments) + "\n" if pending_comments else "") + ch.green.to_text()
                pending_comments.clear()
                if fn_name in math_fns:
                    math_forms.append(form_text)
                elif fn_name in text_fns:
                    # Detect cross-domain calls into math_fns.
                    def _find_calls(cur: RedCursor) -> None:
                        if cur.kind == "LIST":
                            ce = list_elements(cur)
                            if ce and ce[0].kind == "SYMBOL" and ce[0].green.text in math_fns:
                                cross_domain_calls.add(ce[0].green.text)
                        for c in cur.non_trivia_children():
                            _find_calls(c)
                    _find_calls(ch)
                    text_forms.append(form_text)

    math_mod = (
        ";;; tangled-math.el --- Math domain split by fRefactor -*- lexical-binding: t; -*-\n\n"
        + "\n\n".join(math_forms)
        + "\n\n(provide 'tangled-math)\n;;; tangled-math.el ends here\n"
    )
    decl_lines = [f'(declare-function {fn} "tangled-math" (x y))' for fn in sorted(cross_domain_calls)]
    decl_block = "\n".join(decl_lines) + "\n\n" if decl_lines else ""
    text_mod = (
        ";;; tangled-text.el --- Text domain split by fRefactor -*- lexical-binding: t; -*-\n\n"
        "(require 'tangled-math)\n"
        + decl_block
        + "\n\n".join(text_forms)
        + "\n\n(provide 'tangled-text)\n;;; tangled-text.el ends here\n"
    )
    return math_mod, text_mod, {
        "math_fn_count": len(math_forms),
        "text_fn_count": len(text_forms),
        "cross_domain_edges": sorted(cross_domain_calls),
    }


def run_experiment_d(emacs_bin: Path, disable_rollback: bool) -> Dict[str, object]:
    tangled_src = """\
;;; tangled-pkg.el --- Tangled 2-domain module -*- lexical-binding: t; -*-

;; Math helper: scaled sum.
(defun math-scaled-sum (x y)
  "Return scaled sum of X and Y."
  (* 2 (+ x y)))

;; Math helper: clamp value.
(defun math-clamp (x y)
  "Return min of X and Y."
  (min x y))

;; Text formatter calling into math domain.
(defun text-format-score (x y)
  "Format scaled score derived from X and Y."
  (format "score=%d" (math-scaled-sum x y)))

;; Text label builder.
(defun text-label-cap (x y)
  "Format capped value."
  (format "cap=%d" (math-clamp x y)))

(provide 'tangled-pkg)
;;; tangled-pkg.el ends here
"""
    pre_test_src = """\
;;; tangled-pre-tests.el --- Pre-split ERT -*- lexical-binding: t; -*-
(require 'ert)
(require 'tangled-pkg)
(ert-deftest h16-split-behavior ()
  (should (equal (text-format-score 3 4) "score=14"))
  (should (equal (text-label-cap 9 5) "cap=5")))
(provide 'tangled-pre-tests)
"""
    post_test_src = """\
;;; tangled-post-tests.el --- Post-split ERT -*- lexical-binding: t; -*-
(require 'ert)
(require 'tangled-math)
(require 'tangled-text)
(ert-deftest h16-split-behavior ()
  (should (equal (text-format-score 3 4) "score=14"))
  (should (equal (text-label-cap 9 5) "cap=5")))
(provide 'tangled-post-tests)
"""

    with tempfile.TemporaryDirectory(prefix="flp_h16_d_") as td:
        td_path = Path(td)
        # D1: Module split
        split_dir = td_path / "split"
        split_dir.mkdir()
        (split_dir / "tangled-pkg.el").write_text(tangled_src, encoding="utf-8")
        (split_dir / "tangled-pre-tests.el").write_text(pre_test_src, encoding="utf-8")
        pre_ert = run_ert_file(emacs_bin, split_dir / "tangled-pre-tests.el", split_dir)

        math_src, text_src, split_meta = split_tangled_module(
            tangled_src,
            math_fns={"math-scaled-sum", "math-clamp"},
            text_fns={"text-format-score", "text-label-cap"},
        )
        (split_dir / "tangled-math.el").write_text(math_src, encoding="utf-8")
        (split_dir / "tangled-text.el").write_text(text_src, encoding="utf-8")
        (split_dir / "tangled-post-tests.el").write_text(post_test_src, encoding="utf-8")

        bc_math = run_byte_compile(emacs_bin, split_dir / "tangled-math.el", split_dir)
        bc_text = run_byte_compile(emacs_bin, split_dir / "tangled-text.el", split_dir)
        post_ert = run_ert_file(emacs_bin, split_dir / "tangled-post-tests.el", split_dir)

        comments_kept = (
            ";; Math helper: scaled sum." in math_src
            and ";; Text formatter calling into math domain." in text_src
        )
        d1_ok = (
            comments_kept
            and pre_ert["returncode"] == 0
            and post_ert["returncode"] == 0
            and bc_math["error_count"] == 0 and bc_math["warning_count"] == 0
            and bc_text["error_count"] == 0 and bc_text["warning_count"] == 0
        )

        # D2: Dirty human edit conflict between plan and apply
        conflict_dir = td_path / "conflict"
        conflict_dir.mkdir()
        c_files = [conflict_dir / f"f{i}.el" for i in range(4)]
        c_orig = {}
        c_edits: List[PlannedFileEdit] = []
        for i, fp in enumerate(c_files):
            orig = f";;; f{i}.el -*- lexical-binding: t; -*-\n(defconst f{i}-val {i})\n".encode("utf-8")
            fp.write_bytes(orig)
            c_orig[fp] = orig
            c_edits.append(PlannedFileEdit(fp, sha256_bytes(orig), orig + b";; refactor\n"))
        plan_d2 = RefactorPlan("D2 dirty conflict", c_edits)
        # Human concurrently edits file #2!
        human_edit = c_orig[c_files[2]] + b";; human dirty edit\n"
        c_files[2].write_bytes(human_edit)
        d2_res = apply_plan(plan_d2)
        d2_preserved = (
            d2_res["status"] == "optimistic_hash_conflict"
            and d2_res["bytes_overwritten"] == 0
            and c_files[2].read_bytes() == human_edit
            and all(c_files[i].read_bytes() == c_orig[c_files[i]] for i in (0, 1, 3))
        )

        # D3: Atomic mid-commit rollback on fault at file #7 of 10 (index 6)
        rb_dir = td_path / "rollback"
        rb_dir.mkdir()
        r_files = [rb_dir / f"mod{i:02d}.el" for i in range(10)]
        r_orig_sha: Dict[Path, str] = {}
        r_edits: List[PlannedFileEdit] = []
        for i, fp in enumerate(r_files):
            orig = f";;; mod{i:02d}.el -*- lexical-binding: t; -*-\n(defconst mod{i:02d}-v {i})\n".encode("utf-8")
            fp.write_bytes(orig)
            r_orig_sha[fp] = sha256_bytes(orig)
            r_edits.append(PlannedFileEdit(fp, r_orig_sha[fp], orig + b";; committed change\n"))
        plan_d3 = RefactorPlan("D3 10-file commit with fault on #7", r_edits)
        d3_res = apply_plan(plan_d3, fault_on_index=6, disable_rollback=disable_rollback)
        all_byte_exact = all(sha256_bytes(fp.read_bytes()) == r_orig_sha[fp] for fp in r_files)
        stray_temps = [p.name for p in rb_dir.iterdir() if p.name.endswith((".flp.tmp", ".flp.rb"))]
        d3_ok = (
            d3_res["status"] == "rolled_back"
            and d3_res["files_rolled_back"] == 6
            and all_byte_exact
            and not stray_temps
        )

    return {
        "passed": d1_ok and d2_preserved and d3_ok,
        "d1_module_split": {
            "passed": d1_ok,
            "meta": split_meta,
            "comments_kept": comments_kept,
            "byte_compile_math": bc_math,
            "byte_compile_text": bc_text,
            "ert_pre": pre_ert,
            "ert_post": post_ert,
        },
        "d2_dirty_edit_conflict": {
            "passed": d2_preserved,
            "result": d2_res,
        },
        "d3_atomic_rollback_10_files": {
            "passed": d3_ok,
            "all_10_byte_exact_restored": all_byte_exact,
            "stray_temp_files": stray_temps,
            "result": d3_res,
        },
    }


# ---------------------------------------------------------------------------
# 9. Main Entry Point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="H16 fRefactor persistent lossless CST PoC")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON report to path")
    parser.add_argument("--planted-bad", action="store_true",
                        help="Disable scope-capture guard and rollback; must catch defects and exit non-zero")
    parser.add_argument("--emacs-root", type=Path, default=Path(os.environ.get("EMACS_ROOT", str(DEFAULT_EMACS_ROOT))))
    parser.add_argument("--emacs-bin", type=Path, default=Path(os.environ.get("EMACS_BIN", str(DEFAULT_EMACS_BIN))))
    args = parser.parse_args()

    t0 = time.monotonic()
    exp_a = run_experiment_a(args.emacs_bin, disable_scope_guard=args.planted_bad)
    exp_b = run_experiment_b(args.emacs_root, args.emacs_bin)
    exp_c = run_experiment_c(args.emacs_root, args.emacs_bin)
    exp_d = run_experiment_d(args.emacs_bin, disable_rollback=args.planted_bad)
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)

    overall_pass = bool(exp_a["passed"] and exp_b["passed"] and exp_c["passed"] and exp_d["passed"])
    caught_planted: List[str] = []
    if args.planted_bad:
        if not exp_a["passed"]:
            caught_planted.append("exp_a_scope_capture_violation")
        if not exp_d["d3_atomic_rollback_10_files"]["passed"]:
            caught_planted.append("exp_d3_partial_commit_without_rollback")

    report = {
        "hypothesis": "H16",
        "module": "fRefactor",
        "planted_bad_mode": args.planted_bad,
        "elapsed_ms": elapsed_ms,
        "overall_passed": overall_pass,
        "planted_bad_caught": caught_planted if args.planted_bad else None,
        "experiment_a_scope_safe_rename": exp_a,
        "experiment_b_dark_matter_safe_delete": exp_b,
        "experiment_c_legacy_lexical_binding_codemod": exp_c,
        "experiment_d_module_split_and_atomic_rollback": exp_d,
    }

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    summary = {
        "H16_overall": "PASS" if overall_pass else "FAIL",
        "planted_bad": args.planted_bad,
        "exp_a": "PASS" if exp_a["passed"] else "FAIL",
        "exp_b": "PASS" if exp_b["passed"] else "FAIL",
        "exp_c": "PASS" if exp_c["passed"] else "FAIL",
        "exp_d": "PASS" if exp_d["passed"] else "FAIL",
        "elapsed_ms": elapsed_ms,
    }
    if args.planted_bad:
        summary["caught"] = caught_planted
    print(json.dumps(summary, indent=2))

    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
