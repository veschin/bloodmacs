#!/usr/bin/env python3
"""H05 (fLSP): Static Teleport Discovery, Library Unwinding & PERT/CPM UI-Blocking Audit.

Empirical design-deciding PoC over GNU Emacs 32.0.50 (`emacs/lisp/*.el`).
Pure Python stdlib, zero user-code evaluation, zero side effects on the corpus.

Experiments:
  A - Exact L1 Blind-Spot Census: resolved vs opaque_unresolved counts across
      funcall, apply, add-hook, advice-add/define-advice/defadvice, keymap
      bindings, timers, process callbacks, and data-structure function stores.
  B - Library Unwinding (Elisp equivalent of JCP unwinding): bottom-up reverse
      reachability from tramp, sqlite, gnutls, and call-process to interactive
      commands, hooks, and timers with depth and full path witnesses.
  C - UI-Blocking I/O & N+1 Hazard Audit: PERT/CPM critical-path reachability
      from hot UI hooks / mode-line-format / idle timers to blocking sinks,
      direct & indirect N+1 loops, and M/M/1 single-threaded UI queueing math.

Negative control (`--planted-bad`):
  Injects a synthetic module containing a 4-hop chain
  (post-command-hook -> wrapper -> advice-add -> helper -> dolist -> call-process)
  plus an opaque funcall box, runs it through the exact same parser & analyzer,
  and asserts detection of the blocking chain, N+1 loop, advice hop, and
  unresolved_dynamic funcall.
"""

from __future__ import annotations

import argparse
import bisect
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import resource
import sys
import time
from typing import Any


# ---------------------------------------------------------------------------
# Constants & Domain Configuration
# ---------------------------------------------------------------------------

HOT_UI_HOOKS: dict[str, dict[str, Any]] = {
    "post-command-hook": {"arrival_hz": 5.0, "category": "command_loop"},
    "pre-command-hook": {"arrival_hz": 5.0, "category": "command_loop"},
    "window-scroll-functions": {"arrival_hz": 10.0, "category": "scroll_redisplay"},
    "after-change-functions": {"arrival_hz": 8.0, "category": "buffer_edit"},
    "before-change-functions": {"arrival_hz": 8.0, "category": "buffer_edit"},
    "mode-line-format": {"arrival_hz": 4.0, "category": "redisplay"},
    "window-configuration-change-hook": {"arrival_hz": 1.0, "category": "layout"},
    "redisplay-end-trigger-functions": {"arrival_hz": 4.0, "category": "redisplay"},
}

# Heuristic latency priors (ms) for PERT/CPM ordering & M/M/1 regime illustration.
# Explicitly marked as unmeasured static priors in JSON output.
BLOCKING_SINKS: dict[str, dict[str, Any]] = {
    "call-process": {"severity": "high", "est_ms": 25.0, "est_p99_ms": 250.0, "kind": "subprocess"},
    "call-process-region": {"severity": "high", "est_ms": 25.0, "est_p99_ms": 250.0, "kind": "subprocess"},
    "call-process-shell-command": {"severity": "high", "est_ms": 40.0, "est_p99_ms": 400.0, "kind": "subprocess"},
    "shell-command": {"severity": "high", "est_ms": 40.0, "est_p99_ms": 400.0, "kind": "subprocess"},
    "shell-command-to-string": {"severity": "high", "est_ms": 40.0, "est_p99_ms": 400.0, "kind": "subprocess"},
    "process-lines": {"severity": "high", "est_ms": 35.0, "est_p99_ms": 350.0, "kind": "subprocess"},
    "process-lines-ignore-status": {"severity": "high", "est_ms": 35.0, "est_p99_ms": 350.0, "kind": "subprocess"},
    "process-file": {"severity": "critical", "est_ms": 50.0, "est_p99_ms": 500.0, "kind": "remote_subprocess"},
    "url-retrieve-synchronously": {"severity": "critical", "est_ms": 200.0, "est_p99_ms": 2000.0, "kind": "sync_network"},
}

N_PLUS_1_SINKS: dict[str, str] = {
    **{k: v["kind"] for k, v in BLOCKING_SINKS.items()},
    "file-attributes": "file_stat",
    "file-exists-p": "file_stat",
    "file-readable-p": "file_stat",
    "file-writable-p": "file_stat",
    "file-directory-p": "file_stat",
    "file-symlink-p": "file_stat",
    "file-truename": "file_stat",
    "file-newer-than-file-p": "file_stat",
    "file-modes": "file_stat",
    "directory-files": "file_stat",
    "directory-files-and-attributes": "file_stat",
    "vc-call": "vc_dispatch",
    "vc-call-backend": "vc_dispatch",
    "vc-git--call": "vc_dispatch",
    "vc-git--out-ok": "vc_dispatch",
}

MAPPER_FUNCTIONS: dict[str, int] = {
    "mapcar": 0,
    "mapc": 0,
    "mapcan": 0,
    "mapconcat": 0,
    "cl-mapcar": 0,
    "cl-mapc": 0,
    "cl-mapcan": 0,
    "cl-maplist": 0,
    "cl-some": 0,
    "cl-every": 0,
    "seq-map": 0,
    "seq-do": 0,
    "seq-filter": 0,
    "seq-each": 0,
    "seq-remove": 0,
    "seq-find": 0,
    "seq-some": 0,
    "seq-every-p": 0,
    "maphash": 0,
    "map-do": 0,
    "map-apply": 0,
}

SQLITE_SEEDS: set[str] = {
    "sqlite-open",
    "sqlite-execute",
    "sqlite-execute-batch",
    "sqlite-select",
    "sqlite-pragma",
    "sqlite-transaction",
    "sqlite-commit",
    "sqlite-rollback",
    "sqlite-close",
    "sqlite-load-extension",
    "sqlite-available-p",
    "sqlite-finalize",
    "sqlite-more-p",
    "sqlite-next",
    "sqlite-columns",
    "sqlite-version",
    "with-sqlite-transaction",
}

GNUTLS_SEEDS: set[str] = {
    "gnutls-negotiate",
    "gnutls-available-p",
    "gnutls-boot",
    "gnutls-bye",
    "gnutls-deinit",
    "gnutls-errorp",
    "gnutls-format-certificate",
    "gnutls-get-initstage",
    "gnutls-hash-digest",
    "gnutls-hash-mac",
    "gnutls-macs",
    "gnutls-peer-status",
    "gnutls-peer-status-warning-describe",
    "gnutls-trustfiles",
    "open-gnutls-stream",
    "gnutls-symmetric-encrypt",
    "gnutls-symmetric-decrypt",
    "gnutls-ciphers",
    "gnutls-digests",
}

CALL_PROCESS_SEEDS: set[str] = {
    "call-process",
    "call-process-region",
    "call-process-shell-command",
    "shell-command",
    "shell-command-to-string",
    "process-lines",
    "process-lines-ignore-status",
    "process-file",
}

MODE_LINE_VARS: set[str] = {
    "mode-line-format",
    "header-line-format",
    "tab-line-format",
    "global-mode-string",
}

HOOK_RUNNER_FORMS: set[str] = {
    "run-hooks",
    "run-hook-with-args",
    "run-hook-with-args-until-success",
    "run-hook-with-args-until-failure",
}

SPECIAL_IGNORED_HEADS: set[str] = {
    "quote",
    "declare",
    "declare-function",
    "defvar-keymap",
    "defgroup",
    "defface",
    "deftheme",
    "defstruct",
    "cl-defstruct",
    "cl-deftype",
    "define-error",
    "define-widget",
    "require",
    "provide",
    "featurep",
    "interactive",
    "hash-dot",
}

DEF_HEADS: set[str] = {
    "defun",
    "cl-defun",
    "defsubst",
    "cl-defsubst",
    "define-inline",
}

MODE_DEF_HEADS: set[str] = {
    "define-minor-mode",
    "define-derived-mode",
    "define-generic-mode",
    "define-globalized-minor-mode",
}

VAR_DEF_HEADS: set[str] = {
    "defvar",
    "defvar-local",
    "defcustom",
    "defconst",
}

CL_LOOP_SKIP_KEYWORDS: set[str] = {
    "for", "as", "with", "being", "the", "of", "in", "on", "by", "from", "to",
    "upto", "downto", "above", "below", "then", "across", "using", "hash-key",
    "hash-keys", "hash-value", "hash-values", "symbol", "symbols", "buffer",
    "buffers", "frame", "frames", "window", "windows", "overlay", "overlays",
    "interval", "intervals", "extent", "extents", "key-code", "key-codes",
    "key-seq", "key-seqs", "into", "and", "else", "end", "named", "initially",
    "finally", "do", "doing", "return", "collect", "collecting", "append",
    "appending", "nconc", "nconcing", "concat", "vconcat", "count", "counting",
    "sum", "summing", "maximize", "maximizing", "minimize", "minimizing",
    "always", "never", "thereis", "while", "until", "repeat", "when", "unless",
    "if", "it", "each", "every", "first", "last", "fixnum", "float", "t", "nil",
}

PLANTED_BAD_RELPATH = "__flp_h05_planted_bad__.el"
PLANTED_BAD_SOURCE = """;;; __flp_h05_planted_bad__.el --- Synthetic H05 negative control  -*- lexical-binding: t; -*-

(defvar flp-h05-bad-callback-alist nil
  "Synthetic callback box for H05 opaque funcall test.")

(defun flp-h05-bad-inner-helper (items)
  "Executes call-process inside dolist and invokes an opaque funcall box."
  (let ((cb (cdr (assq 'handler flp-h05-bad-callback-alist))))
    (funcall cb items))
  (dolist (item items)
    (call-process "true" nil nil nil item)))

(defun flp-h05-bad-advisor (orig-fn &rest args)
  "Around advice bridging wrapped target to the N+1 subprocess helper."
  (flp-h05-bad-inner-helper args)
  (apply orig-fn args))

(defun flp-h05-bad-target (xs)
  "Synthetic wrapped target called from the post-command-hook wrapper."
  xs)

(defun flp-h05-bad-hook-wrapper ()
  "Entrypoint attached to post-command-hook."
  (flp-h05-bad-target '("a" "b")))

(advice-add 'flp-h05-bad-target :around #'flp-h05-bad-advisor)
(add-hook 'post-command-hook #'flp-h05-bad-hook-wrapper)

(provide '__flp_h05_planted_bad__)
;;; __flp_h05_planted_bad__.el ends here
"""


# ---------------------------------------------------------------------------
# Lightweight AST Node Types & Fast Non-Recursive Elisp Reader
# ---------------------------------------------------------------------------

class L(list):
    """S-expression list carrying its starting character offset."""
    __slots__ = ("pos",)

    def __init__(self, items: list[Any] | None = None, pos: int = 0) -> None:
        if items is not None:
            super().__init__(items)
        else:
            super().__init__()
        self.pos = pos


class Vec(list):
    """Elisp vector literal [...]."""
    __slots__ = ("pos",)

    def __init__(self, items: list[Any] | None = None, pos: int = 0) -> None:
        if items is not None:
            super().__init__(items)
        else:
            super().__init__()
        self.pos = pos


class Str(str):
    """Elisp string literal (distinct from symbol str)."""
    __slots__ = ()


class CharLit:
    """Elisp character literal (?a, ?\\C-x, etc.)."""
    __slots__ = ()


CHAR_LIT = CharLit()
DOT_TOK = object()

# Combined lexer regex: order matters!
# Groups:
#   ws      - whitespace
#   cmt     - line comment
#   skip    - #@N bytecode/comment skip prefix
#   str     - string literal (closed)
#   unstr   - unclosed string literal (malformed fallback)
#   char    - character literal
#   lbl     - #N= or #N# circular read label
#   open    - list/vector/struct opening tokens
#   close   - ) or ]
#   prefix  - quote / function-quote / backquote / unquote / hash-dot / etc.
#   sym     - symbol or number atom (supports backslash-escaped chars)
TOKEN_RE = re.compile(
    r"(?P<ws>\s+)"
    r"|(?P<cmt>;[^\n]*)"
    r"|(?P<skip>#@\d+)"
    r"|(?P<str>\"(?:\\[\s\S]|[^\"\\])*\")"
    r"|(?P<char>\?(?:\\N\{[^}\n]*\}|(?:\\(?:[CMSHsA]-|\^))*(?:\\[xuU][0-9a-fA-F]+|\\[0-7]{1,3}|\\[\s\S]|[\s\S])))"
    r"|(?P<lbl>#\d+[=#])"
    r"|(?P<open>#s\(|#\[|#\(|\(|\[)"
    r"|(?P<close>[)\]])"
    r"|(?P<prefix>#'|#\.|#:|#\^|#&|,@|[',`])"
    r"|(?P<sym>(?:\\.|[^\s()\[\]\"';`,\\])+)"
    r"|(?P<unstr>\"(?:\\[\s\S]|[^\"\\])*)"
)

PREFIX_HEADS: dict[str, str] = {
    "'": "quote",
    "#'": "function",
    "`": "backquote",
    ",": "unquote",
    ",@": "unquote-splicing",
    "#.": "hash-dot",
    "#:": "uninterned",
}


class LineIndex:
    """Lazy binary-search line lookup from character offsets."""
    __slots__ = ("_text", "_starts")

    def __init__(self, text: str) -> None:
        self._text = text
        self._starts: list[int] | None = None

    def line_of(self, pos: int) -> int:
        if self._starts is None:
            starts = [0]
            idx = self._text.find("\n")
            while idx != -1:
                starts.append(idx + 1)
                idx = self._text.find("\n", idx + 1)
            self._starts = starts
        return bisect.bisect_right(self._starts, pos)


def parse_elisp(text: str) -> tuple[list[Any], int, LineIndex]:
    """Parse an Emacs Lisp source file iteratively (zero recursion limit risk).

    Returns (top_level_forms, parse_error_count, line_index).
    """
    n = len(text)
    pos = 0
    errors = 0
    tops: list[Any] = []

    # Stack entries: (container, close_char)
    # Prefix stack entries are attached to the next completed atom/container:
    # pending_prefixes: list of (head_name, prefix_pos) aligned with stack depth
    stack: list[tuple[list[Any], str]] = []
    prefixes: list[list[tuple[str, int]]] = [[]]  # depth 0 = top-level

    match_fn = TOKEN_RE.match

    def emit(obj: Any) -> None:
        cur_p = prefixes[-1]
        while cur_p:
            head, ppos = cur_p.pop()
            obj = L([head, obj], ppos)
        if stack:
            stack[-1][0].append(obj)
        else:
            tops.append(obj)

    while pos < n:
        m = match_fn(text, pos)
        if m is None:
            pos += 1
            errors += 1
            continue
        pos = m.end()
        kind = m.lastgroup

        if kind == "ws" or kind == "cmt":
            continue
        if kind == "sym":
            tok = m.group(0)
            if tok == ".":
                if stack and isinstance(stack[-1][0], L):
                    stack[-1][0].append(DOT_TOK)
                else:
                    emit(tok)
            else:
                emit(tok)
        elif kind == "str":
            emit(Str(m.group(0)[1:-1]))
        elif kind == "char":
            emit(CHAR_LIT)
        elif kind == "prefix":
            tok = m.group(0)
            head = PREFIX_HEADS.get(tok)
            if head is not None:
                prefixes[-1].append((head, m.start()))
            # Other prefixes (#^, #&) are inert reader tags; skip cleanly.
        elif kind == "open":
            tok = m.group(0)
            start = m.start()
            if tok == "(":
                stack.append((L(pos=start), ")"))
            elif tok == "[":
                stack.append((Vec(pos=start), "]"))
            elif tok == "#[":
                stack.append((Vec(pos=start), "]"))
            elif tok == "#s(":
                stack.append((L(["__record__"], pos=start), ")"))
            elif tok == "#(":
                stack.append((L(["__propstr__"], pos=start), ")"))
            prefixes.append([])
        elif kind == "close":
            tok = m.group(0)
            if not stack:
                errors += 1
                continue
            # Drain any dangling prefix at inner depth as error
            if prefixes[-1]:
                errors += len(prefixes[-1])
                prefixes[-1].clear()
            container, expected = stack[-1]
            if tok == expected:
                stack.pop()
                prefixes.pop()
                emit(container)
            else:
                # Mismatched closer: recover by closing matching outer or ignoring
                errors += 1
                found = -1
                for idx in range(len(stack) - 2, -1, -1):
                    if stack[idx][1] == tok:
                        found = idx
                        break
                if found >= 0:
                    while len(stack) > found:
                        c, _ = stack.pop()
                        prefixes.pop()
                        emit(c)
        elif kind == "skip":
            try:
                skip_n = int(m.group(0)[2:])
                pos = min(n, pos + skip_n)
            except ValueError:
                errors += 1
        elif kind == "lbl":
            # Read-syntax label (#1= / #1#): ignore marker safely.
            continue
        elif kind == "unstr":
            errors += 1
            emit(Str(m.group(0)[1:]))

    # Close any unclosed delimiters gracefully
    while stack:
        errors += 1
        if prefixes[-1]:
            prefixes[-1].clear()
        c, _ = stack.pop()
        prefixes.pop()
        emit(c)

    return tops, errors, LineIndex(text)


# ---------------------------------------------------------------------------
# Symbol / Expression Inspection Helpers
# ---------------------------------------------------------------------------

def is_sym(node: Any) -> bool:
    return type(node) is str


def is_quoted_sym(node: Any) -> str | None:
    """Return symbol name for 'foo or #'foo, else None."""
    if isinstance(node, L) and len(node) == 2 and node[0] in ("quote", "function"):
        if type(node[1]) is str:
            return node[1]
    return None


def is_lambda_expr(node: Any) -> L | None:
    """Return (lambda ...) form for (lambda ...) or #'(lambda ...)."""
    if isinstance(node, L) and len(node) >= 2:
        if node[0] == "lambda":
            return node
        if node[0] == "function" and isinstance(node[1], L) and len(node[1]) >= 2 and node[1][0] == "lambda":
            return node[1]
    return None


def is_symbol_function_literal(node: Any) -> str | None:
    """Return symbol name for (symbol-function 'foo)."""
    if isinstance(node, L) and len(node) == 2 and node[0] == "symbol-function":
        return is_quoted_sym(node[1])
    return None


def expr_brief(node: Any, limit: int = 48) -> str:
    """Compact printable label for opaque expression census."""
    if type(node) is str:
        return node[:limit]
    if isinstance(node, Str):
        return f'"{str(node)[:limit - 2]}"'
    if isinstance(node, L):
        if not node:
            return "()"
        head = node[0]
        head_s = expr_brief(head, 24)
        if len(node) == 1:
            return f"({head_s})"
        if len(node) >= 2 and type(node[1]) is str:
            return f"({head_s} {node[1]})"[:limit]
        return f"({head_s} ...)"[:limit]
    if isinstance(node, Vec):
        return "[...]"
    return "<atom>"


def is_menu_item_form(node: Any) -> bool:
    """Detect '(menu-item "Label" fn ...) in keymap bindings."""
    if isinstance(node, L) and len(node) == 2 and node[0] == "quote":
        inner = node[1]
        if isinstance(inner, L) and len(inner) >= 3 and inner[0] == "menu-item":
            return True
    return False


def extract_menu_item_fn(node: Any) -> str | None:
    if isinstance(node, L) and len(node) == 2 and node[0] == "quote":
        inner = node[1]
        if isinstance(inner, L) and len(inner) >= 3 and inner[0] == "menu-item":
            if type(inner[2]) is str and inner[2] != "nil":
                return inner[2]
    return None


def is_numeric_literal(node: Any) -> float | None:
    if type(node) is str:
        try:
            return float(node)
        except ValueError:
            return None
    return None


def extract_bound_vars_from_arglist(arglist: Any) -> set[str]:
    out: set[str] = set()
    if not isinstance(arglist, L):
        return out
    for item in arglist:
        if type(item) is str and not item.startswith("&"):
            out.add(item)
        elif isinstance(item, L) and item and type(item[0]) is str:
            # e.g. cl-defmethod ((arg type) ...) or cl-defun (&optional (x default))
            out.add(item[0])
    return out


# ---------------------------------------------------------------------------
# Census & Graph Data Structures
# ---------------------------------------------------------------------------

@dataclass
class SiteBucket:
    total: int = 0
    resolved_symbol: int = 0
    resolved_lambda: int = 0
    resolved_branch: int = 0
    opaque_local_var: int = 0
    opaque_dynamic_var: int = 0
    opaque_computed_expr: int = 0
    non_fn_skipped: int = 0
    in_macro_def: int = 0

    def opaque_total(self) -> int:
        return self.opaque_local_var + self.opaque_dynamic_var + self.opaque_computed_expr

    def resolved_total(self) -> int:
        return self.resolved_symbol + self.resolved_lambda + self.resolved_branch

    def to_dict(self) -> dict[str, Any]:
        callable_total = self.resolved_total() + self.opaque_total()
        res_pct = round(100.0 * self.resolved_total() / callable_total, 2) if callable_total else 100.0
        opq_pct = round(100.0 * self.opaque_total() / callable_total, 2) if callable_total else 0.0
        return {
            "total": self.total,
            "callable_sites": callable_total,
            "resolved_symbol": self.resolved_symbol,
            "resolved_lambda": self.resolved_lambda,
            "resolved_branch": self.resolved_branch,
            "resolved_total": self.resolved_total(),
            "opaque_unresolved": self.opaque_total(),
            "opaque_breakdown": {
                "local_var_or_param": self.opaque_local_var,
                "dynamic_or_global_var": self.opaque_dynamic_var,
                "computed_expr": self.opaque_computed_expr,
            },
            "non_fn_skipped": self.non_fn_skipped,
            "in_macro_def": self.in_macro_def,
            "resolution_rate_pct": res_pct,
            "opaque_share_pct": opq_pct,
        }


class FactIndex:
    """Unified L1 fact graph for H05."""

    def __init__(self) -> None:
        # Corpus metrics
        self.files_parsed: int = 0
        self.total_loc: int = 0
        self.total_bytes: int = 0
        self.parse_errors: int = 0
        self.files_with_parse_errors: int = 0
        self.parse_elapsed_ms: float = 0.0

        # Definitions & metadata
        self.fn_defs: dict[str, dict[str, Any]] = {}
        self.macro_names: set[str] = set()
        self.interactive_fns: set[str] = set()
        self.autoloads: dict[str, dict[str, Any]] = {}
        self.defvars: set[str] = set()
        self.defcustoms: set[str] = set()
        self.lambda_counter: int = 0

        # Forward adjacency: src -> list of (dst, edge_kind, file, line, extra)
        self.fwd: dict[str, list[tuple[str, str, str, int, str]]] = defaultdict(list)
        # Reverse adjacency: dst -> list of (src, edge_kind, file, line, extra)
        self.rev: dict[str, list[tuple[str, str, str, int, str]]] = defaultdict(list)

        # Deduplication sets for graph edges
        self._edge_seen: set[tuple[str, str, str]] = set()

        # Specialized registries
        self.hook_vars_seen: set[str] = set()
        self.hook_opaque_target_count: int = 0
        self.advice_opaque_target_count: int = 0
        self.remove_hook_count: int = 0
        self.advice_remove_count: int = 0
        self.idle_timers: list[dict[str, Any]] = []
        self.timers: list[dict[str, Any]] = []
        self.mode_line_eval_roots: list[dict[str, Any]] = []

        # Experiment A census buckets
        self.buckets: dict[str, SiteBucket] = {
            "funcall": SiteBucket(),
            "apply": SiteBucket(),
            "apply_partially": SiteBucket(),
            "command_execute_call_interactively": SiteBucket(),
            "add_hook": SiteBucket(),
            "advice_add": SiteBucket(),
            "define_key_keymap_set": SiteBucket(),
            "run_with_timer": SiteBucket(),
            "run_with_idle_timer": SiteBucket(),
            "run_at_time": SiteBucket(),
            "set_process_filter_sentinel": SiteBucket(),
            "data_structure_store": SiteBucket(),
        }
        self.opaque_file_counts: Counter[str] = Counter()
        self.opaque_pattern_counts: Counter[str] = Counter()
        self.opaque_sites_sample: list[dict[str, Any]] = []
        self.opaque_sites_by_fn: dict[str, list[dict[str, Any]]] = defaultdict(list)

        # Experiment C N+1 records
        self.direct_n_plus_1: list[dict[str, Any]] = []
        self.loop_call_edges: list[dict[str, Any]] = []

        # Track tramp files for subsystem unwinding
        self.tramp_defined_fns: set[str] = set()

    def add_edge(self, src: str, dst: str, kind: str, relpath: str, line: int, extra: str = "") -> None:
        key = (src, dst, kind)
        if key in self._edge_seen:
            return
        self._edge_seen.add(key)
        self.fwd[src].append((dst, kind, relpath, line, extra))
        self.rev[dst].append((src, kind, relpath, line, extra))

    def new_lambda_name(self, relpath: str, line: int) -> str:
        self.lambda_counter += 1
        return f"<lambda#{self.lambda_counter}@{relpath}:{line}>"

    def record_fn_def(
        self,
        name: str,
        relpath: str,
        line: int,
        interactive: bool,
        kind: str = "defun",
    ) -> None:
        existing = self.fn_defs.get(name)
        if existing is None:
            self.fn_defs[name] = {
                "file": relpath,
                "line": line,
                "interactive": interactive,
                "kind": kind,
                "def_count": 1,
            }
        else:
            existing["def_count"] += 1
            if interactive:
                existing["interactive"] = True
        if interactive:
            self.interactive_fns.add(name)
        if relpath.startswith("net/tramp") or name.startswith("tramp-"):
            self.tramp_defined_fns.add(name)

    def classify_opaque(
        self,
        expr: Any,
        lex_env: set[str],
        bucket: SiteBucket,
        category: str,
        enclosing_fn: str,
        relpath: str,
        line: int,
        in_macro: bool,
    ) -> str:
        if type(expr) is str:
            if expr in lex_env:
                bucket.opaque_local_var += 1
                reason = "local_var_or_param"
            else:
                bucket.opaque_dynamic_var += 1
                reason = "dynamic_or_global_var"
        else:
            bucket.opaque_computed_expr += 1
            reason = "computed_expr"

        if not in_macro:
            self.opaque_file_counts[relpath] += 1
            pat = expr_brief(expr, 36)
            self.opaque_pattern_counts[f"{category}:{pat}"] += 1
            rec = {
                "category": category,
                "status": "unresolved_dynamic",
                "reason": reason,
                "expr": expr_brief(expr, 64),
                "enclosing_fn": enclosing_fn,
                "file": relpath,
                "line": line,
            }
            if len(self.opaque_sites_sample) < 120:
                self.opaque_sites_sample.append(rec)
            if len(self.opaque_sites_by_fn[enclosing_fn]) < 8:
                self.opaque_sites_by_fn[enclosing_fn].append(rec)
        return reason


# ---------------------------------------------------------------------------
# AST Walker & Fact Extractor
# ---------------------------------------------------------------------------

def _classify_callable_expr(
    idx: FactIndex,
    category: str,
    expr: Any,
    lex_env: set[str],
    enclosing_fn: str,
    relpath: str,
    line: int,
    lidx: LineIndex,
    in_macro: bool,
    in_loop: bool,
    loop_kind: str,
    edge_kind: str | None = None,
    edge_src: str | None = None,
    skip_non_fn_literals: bool = False,
) -> tuple[str | None, bool]:
    """Classify a callable argument and recurse into lambdas.

    Returns (resolved_target_or_none, was_skipped_non_fn).
    """
    bucket = idx.buckets[category]
    bucket.total += 1
    if in_macro:
        bucket.in_macro_def += 1

    if skip_non_fn_literals:
        if expr == "nil" or expr == "t" or isinstance(expr, Str) or isinstance(expr, Vec):
            bucket.non_fn_skipped += 1
            return None, True
        if is_menu_item_form(expr):
            mi_fn = extract_menu_item_fn(expr)
            if mi_fn:
                bucket.resolved_symbol += 1
                if edge_kind and edge_src and not in_macro:
                    idx.add_edge(edge_src, mi_fn, edge_kind, relpath, line)
                return mi_fn, False
            bucket.non_fn_skipped += 1
            return None, True

    qsym = is_quoted_sym(expr)
    if qsym is not None:
        if qsym == "nil":
            bucket.non_fn_skipped += 1
            return None, True
        bucket.resolved_symbol += 1
        if edge_kind and edge_src and not in_macro:
            idx.add_edge(edge_src, qsym, edge_kind, relpath, line, loop_kind if in_loop else "")
        if in_loop and not in_macro and category in ("funcall", "apply"):
            if qsym in N_PLUS_1_SINKS:
                idx.direct_n_plus_1.append({
                    "fn": enclosing_fn,
                    "sink": qsym,
                    "sink_kind": N_PLUS_1_SINKS[qsym],
                    "loop_kind": loop_kind,
                    "file": relpath,
                    "line": line,
                })
            else:
                idx.loop_call_edges.append({
                    "fn": enclosing_fn,
                    "callee": qsym,
                    "loop_kind": loop_kind,
                    "file": relpath,
                    "line": line,
                })
        return qsym, False

    sf_sym = is_symbol_function_literal(expr)
    if sf_sym is not None:
        bucket.resolved_symbol += 1
        if edge_kind and edge_src and not in_macro:
            idx.add_edge(edge_src, sf_sym, edge_kind, relpath, line)
        return sf_sym, False

    lam = is_lambda_expr(expr)
    if lam is not None:
        lam_line = lidx.line_of(lam.pos)
        lam_name = idx.new_lambda_name(relpath, lam_line)
        bucket.resolved_lambda += 1
        if edge_kind and edge_src and not in_macro:
            idx.add_edge(edge_src, lam_name, edge_kind, relpath, lam_line, loop_kind if in_loop else "")
        # Walk lambda body
        arglist = lam[1] if len(lam) >= 2 else []
        new_env = lex_env | extract_bound_vars_from_arglist(arglist)
        body_start = 2
        if len(lam) > body_start and isinstance(lam[body_start], Str):
            body_start += 1
        if len(lam) > body_start and isinstance(lam[body_start], L) and lam[body_start] and lam[body_start][0] == "interactive":
            body_start += 1
        for bform in lam[body_start:]:
            _walk_expr(idx, bform, lam_name, new_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return lam_name, False

    # Branch literal: (if cond #'a #'b) where both arms are quoted symbols/lambdas
    if isinstance(expr, L) and len(expr) == 4 and expr[0] == "if":
        t_sym = is_quoted_sym(expr[2])
        f_sym = is_quoted_sym(expr[3])
        if t_sym is not None and f_sym is not None:
            bucket.resolved_branch += 1
            if edge_kind and edge_src and not in_macro:
                idx.add_edge(edge_src, t_sym, edge_kind, relpath, line, "if_branch")
                idx.add_edge(edge_src, f_sym, edge_kind, relpath, line, "if_branch")
            _walk_expr(idx, expr[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            return t_sym, False

    idx.classify_opaque(expr, lex_env, bucket, category, enclosing_fn, relpath, line, in_macro)
    # Still walk sub-expressions of computed exprs to find nested calls
    if isinstance(expr, L):
        _walk_expr(idx, expr, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
    return None, False


def _scan_box_store_value(
    idx: FactIndex,
    node: Any,
    lex_env: set[str],
    enclosing_fn: str,
    relpath: str,
    lidx: LineIndex,
    in_macro: bool,
    target_var: str | None = None,
) -> None:
    """Detect #'fn or (lambda ...) stored inside alist/plist/struct/var expressions."""
    if not isinstance(node, L) or not node:
        return
    head = node[0]
    line = lidx.line_of(node.pos)
    if head == "function" and len(node) == 2:
        if type(node[1]) is str:
            bucket = idx.buckets["data_structure_store"]
            bucket.total += 1
            bucket.resolved_symbol += 1
            if in_macro:
                bucket.in_macro_def += 1
            elif target_var:
                idx.add_edge(target_var, node[1], "box_store", relpath, line)
        elif isinstance(node[1], L) and node[1] and node[1][0] == "lambda":
            _classify_callable_expr(
                idx, "data_structure_store", node, lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, False, "",
                edge_kind="box_store" if target_var else None,
                edge_src=target_var,
            )
        return
    if head == "lambda":
        _classify_callable_expr(
            idx, "data_structure_store", node, lex_env, enclosing_fn,
            relpath, line, lidx, in_macro, False, "",
            edge_kind="box_store" if target_var else None,
            edge_src=target_var,
        )
        return
    if head == "quote" and len(node) == 2:
        # Inspect (:eval EXPR) inside mode-line-format / header-line-format
        if target_var in MODE_LINE_VARS:
            _scan_mode_line_evals(idx, node[1], target_var, relpath, lidx)
        # If target var is a known hook/functions variable, treat quoted fn symbols as hook defaults
        if target_var and (target_var.endswith("-hook") or target_var.endswith("-functions") or target_var in HOT_UI_HOOKS):
            inner = node[1]
            if type(inner) is str and inner != "nil":
                idx.hook_vars_seen.add(target_var)
                if not in_macro:
                    idx.add_edge(target_var, inner, "hook_register", relpath, line, "default")
            elif isinstance(inner, L):
                for el in inner:
                    if type(el) is str and el not in ("nil", "t"):
                        idx.hook_vars_seen.add(target_var)
                        if not in_macro:
                            idx.add_edge(target_var, el, "hook_register", relpath, line, "default")
        return
    if head == "backquote" and len(node) == 2 and target_var in MODE_LINE_VARS:
        _scan_mode_line_evals(idx, node[1], target_var, relpath, lidx)
    # Shallow recursion into cons/list/alist/plist constructors
    for item in node[1:]:
        if isinstance(item, L):
            _scan_box_store_value(idx, item, lex_env, enclosing_fn, relpath, lidx, in_macro, target_var)


def _scan_mode_line_evals(
    idx: FactIndex,
    node: Any,
    root_var: str,
    relpath: str,
    lidx: LineIndex,
) -> None:
    """Find (:eval FORM) specs inside mode-line-format / header-line-format values."""
    if not isinstance(node, L) or not node:
        return
    if node[0] == ":eval" and len(node) >= 2:
        line = lidx.line_of(node.pos)
        idx.mode_line_eval_roots.append({
            "root": root_var,
            "file": relpath,
            "line": line,
            "expr": expr_brief(node[1], 64),
        })
        _walk_expr(idx, node[1], root_var, set(), relpath, lidx, False, False, "")
        return
    for item in node:
        if isinstance(item, L):
            _scan_mode_line_evals(idx, item, root_var, relpath, lidx)


def _walk_body_forms(
    idx: FactIndex,
    forms: list[Any],
    enclosing_fn: str,
    lex_env: set[str],
    relpath: str,
    lidx: LineIndex,
    in_macro: bool,
    in_loop: bool,
    loop_kind: str,
) -> None:
    for f in forms:
        _walk_expr(idx, f, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)


def _extract_defun(
    idx: FactIndex,
    form: L,
    relpath: str,
    lidx: LineIndex,
    is_macro: bool = False,
) -> None:
    if len(form) < 3 or type(form[1]) is not str:
        return
    name = form[1]
    line = lidx.line_of(form.pos)
    arglist = form[2]
    body_start = 3
    if len(form) > body_start and isinstance(form[body_start], Str):
        body_start += 1
    interactive = False
    while len(form) > body_start and isinstance(form[body_start], L) and form[body_start]:
        bhead = form[body_start][0]
        if bhead == "declare":
            body_start += 1
        elif bhead == "interactive":
            interactive = True
            body_start += 1
        else:
            break

    if is_macro:
        idx.macro_names.add(name)
    else:
        idx.record_fn_def(name, relpath, line, interactive, str(form[0]))

    lex_env = extract_bound_vars_from_arglist(arglist)
    _walk_body_forms(idx, form[body_start:], name, lex_env, relpath, lidx, is_macro, False, "")


def _extract_cl_defmethod(idx: FactIndex, form: L, relpath: str, lidx: LineIndex) -> None:
    if len(form) < 3 or type(form[1]) is not str:
        return
    name = form[1]
    line = lidx.line_of(form.pos)
    pos_i = 2
    while pos_i < len(form) and type(form[pos_i]) is str and form[pos_i].startswith(":"):
        kw = form[pos_i]
        pos_i += 2 if kw == ":extra" else 1
    if pos_i >= len(form):
        return
    arglist = form[pos_i]
    body_start = pos_i + 1
    if len(form) > body_start and isinstance(form[body_start], Str):
        body_start += 1
    interactive = False
    if len(form) > body_start and isinstance(form[body_start], L) and form[body_start] and form[body_start][0] == "interactive":
        interactive = True
        body_start += 1
    idx.record_fn_def(name, relpath, line, interactive, "cl-defmethod")
    lex_env = extract_bound_vars_from_arglist(arglist)
    _walk_body_forms(idx, form[body_start:], name, lex_env, relpath, lidx, False, False, "")


def _extract_define_advice(idx: FactIndex, form: L, relpath: str, lidx: LineIndex) -> None:
    """(define-advice TARGET (WHERE ARGLIST NAME [DEPTH]) [DOC] BODY...)"""
    if len(form) < 3 or type(form[1]) is not str or not isinstance(form[2], L) or len(form[2]) < 2:
        return
    target = form[1]
    spec = form[2]
    where = spec[0] if type(spec[0]) is str else ":around"
    arglist = spec[1]
    adv_name = spec[2] if len(spec) >= 3 and type(spec[2]) is str else "anon"
    full_name = f"{target}@{adv_name}"
    line = lidx.line_of(form.pos)

    bucket = idx.buckets["advice_add"]
    bucket.total += 1
    bucket.resolved_symbol += 1

    idx.record_fn_def(full_name, relpath, line, False, "define-advice")
    idx.add_edge(target, full_name, "advice_wrap", relpath, line, where)

    body_start = 3
    if len(form) > body_start and isinstance(form[body_start], Str):
        body_start += 1
    lex_env = extract_bound_vars_from_arglist(arglist)
    _walk_body_forms(idx, form[body_start:], full_name, lex_env, relpath, lidx, False, False, "")


def _extract_defadvice(idx: FactIndex, form: L, relpath: str, lidx: LineIndex) -> None:
    """Legacy (defadvice TARGET (CLASS NAME ...) [DOC] BODY...)."""
    if len(form) < 3 or type(form[1]) is not str or not isinstance(form[2], L) or len(form[2]) < 2:
        return
    target = form[1]
    spec = form[2]
    cls = spec[0] if type(spec[0]) is str else "around"
    adv_name = spec[1] if type(spec[1]) is str else "anon"
    full_name = f"{target}@{adv_name}"
    line = lidx.line_of(form.pos)

    bucket = idx.buckets["advice_add"]
    bucket.total += 1
    bucket.resolved_symbol += 1

    idx.record_fn_def(full_name, relpath, line, False, "defadvice")
    idx.add_edge(target, full_name, "advice_wrap", relpath, line, f":{cls}")

    body_start = 3
    if len(form) > body_start and isinstance(form[body_start], Str):
        body_start += 1
    _walk_body_forms(idx, form[body_start:], full_name, {"ad-do-it"}, relpath, lidx, False, False, "")


def _walk_cl_loop(
    idx: FactIndex,
    form: L,
    enclosing_fn: str,
    lex_env: set[str],
    relpath: str,
    lidx: LineIndex,
    in_macro: bool,
) -> None:
    new_env = set(lex_env)
    skip_next_binding = False
    for item in form[1:]:
        if type(item) is str:
            low = item.lstrip(":").lower()
            if low in ("for", "as", "with"):
                skip_next_binding = True
            elif low in CL_LOOP_SKIP_KEYWORDS:
                skip_next_binding = False
            elif skip_next_binding:
                new_env.add(item)
                skip_next_binding = False
        elif isinstance(item, L):
            if skip_next_binding:
                # Destructuring variable pattern after for/as/with
                for v in item:
                    if type(v) is str:
                        new_env.add(v)
                skip_next_binding = False
            else:
                _walk_expr(idx, item, enclosing_fn, new_env, relpath, lidx, in_macro, True, "cl-loop")


def _walk_expr(
    idx: FactIndex,
    node: Any,
    enclosing_fn: str,
    lex_env: set[str],
    relpath: str,
    lidx: LineIndex,
    in_macro: bool,
    in_loop: bool,
    loop_kind: str,
) -> None:
    if not isinstance(node, L) or not node:
        return

    head = node[0]
    line = lidx.line_of(node.pos)

    if type(head) is not str:
        # e.g. ((lambda ...) arg) or list of forms
        if isinstance(head, L) and head and head[0] == "lambda":
            _classify_callable_expr(
                idx, "funcall", head, lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
            )
            _walk_body_forms(idx, node[1:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in SPECIAL_IGNORED_HEADS:
        return

    if head == "backquote":
        # Only walk unquote / unquote-splicing inside backquote
        if len(node) >= 2:
            _walk_backquote(idx, node[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in DEF_HEADS:
        _extract_defun(idx, node, relpath, lidx, is_macro=False)
        return

    if head in ("defmacro", "cl-defmacro"):
        _extract_defun(idx, node, relpath, lidx, is_macro=True)
        return

    if head == "cl-defmethod":
        _extract_cl_defmethod(idx, node, relpath, lidx)
        return

    if head in MODE_DEF_HEADS:
        if len(node) >= 2 and type(node[1]) is str:
            mode_name = node[1]
            idx.record_fn_def(mode_name, relpath, line, True, head)
            # Walk body skipping keyword options
            pos_i = 2
            while pos_i < len(node):
                el = node[pos_i]
                if type(el) is str and el.startswith(":"):
                    if pos_i + 1 < len(node):
                        _scan_box_store_value(idx, node[pos_i + 1], lex_env, mode_name, relpath, lidx, in_macro, mode_name)
                    pos_i += 2
                elif isinstance(el, Str) and pos_i <= 4:
                    pos_i += 1
                else:
                    _walk_expr(idx, el, mode_name, lex_env, relpath, lidx, in_macro, False, "")
                    pos_i += 1
        return

    if head == "defalias":
        if len(node) >= 3:
            src = is_quoted_sym(node[1])
            dst = is_quoted_sym(node[2])
            if src and dst:
                idx.add_edge(src, dst, "alias", relpath, line)
                if src not in idx.fn_defs:
                    idx.record_fn_def(src, relpath, line, False, "defalias")
            elif src:
                _walk_expr(idx, node[2], src, lex_env, relpath, lidx, in_macro, False, "")
        return

    if head == "autoload":
        if len(node) >= 3:
            sym = is_quoted_sym(node[1])
            fpath = str(node[2]) if isinstance(node[2], Str) else ""
            if sym:
                is_inter = len(node) >= 5 and node[4] != "nil"
                atype = is_quoted_sym(node[5]) if len(node) >= 6 else None
                idx.autoloads[sym] = {
                    "target_file": fpath,
                    "interactive": is_inter,
                    "type": atype,
                    "defined_in": relpath,
                    "line": line,
                }
                if is_inter:
                    idx.interactive_fns.add(sym)
        return

    if head == "define-advice":
        _extract_define_advice(idx, node, relpath, lidx)
        return

    if head == "defadvice":
        _extract_defadvice(idx, node, relpath, lidx)
        return

    if head in VAR_DEF_HEADS:
        if len(node) >= 2 and type(node[1]) is str:
            vname = node[1]
            idx.defvars.add(vname)
            if head == "defcustom":
                idx.defcustoms.add(vname)
            if vname in HOT_UI_HOOKS:
                idx.hook_vars_seen.add(vname)
            if len(node) >= 3:
                _scan_box_store_value(idx, node[2], lex_env, enclosing_fn, relpath, lidx, in_macro, vname)
                _walk_expr(idx, node[2], enclosing_fn, lex_env, relpath, lidx, in_macro, False, "")
        return

    if head == "lambda":
        arglist = node[1] if len(node) >= 2 else []
        new_env = lex_env | extract_bound_vars_from_arglist(arglist)
        lam_name = idx.new_lambda_name(relpath, line)
        body_start = 2
        if len(node) > body_start and isinstance(node[body_start], Str):
            body_start += 1
        if len(node) > body_start and isinstance(node[body_start], L) and node[body_start] and node[body_start][0] == "interactive":
            body_start += 1
        _walk_body_forms(idx, node[body_start:], lam_name, new_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "function":
        if len(node) >= 2 and isinstance(node[1], L) and node[1] and node[1][0] == "lambda":
            _walk_expr(idx, node[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in ("let", "let*"):
        if len(node) >= 2 and isinstance(node[1], L):
            new_env = set(lex_env)
            for bind in node[1]:
                if isinstance(bind, L) and bind:
                    bvar = bind[0]
                    if len(bind) >= 2:
                        val_env = new_env if head == "let*" else lex_env
                        _walk_expr(idx, bind[1], enclosing_fn, val_env, relpath, lidx, in_macro, in_loop, loop_kind)
                    if type(bvar) is str:
                        new_env.add(bvar)
                elif type(bind) is str:
                    new_env.add(bind)
            _walk_body_forms(idx, node[2:], enclosing_fn, new_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in ("cl-flet", "cl-labels", "cl-flet*", "cl-macrolet"):
        if len(node) >= 2 and isinstance(node[1], L):
            for fdef in node[1]:
                if isinstance(fdef, L) and len(fdef) >= 2:
                    fargs = fdef[1]
                    fenv = lex_env | extract_bound_vars_from_arglist(fargs)
                    _walk_body_forms(idx, fdef[2:], enclosing_fn, fenv, relpath, lidx, in_macro or head == "cl-macrolet", in_loop, loop_kind)
            _walk_body_forms(idx, node[2:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "condition-case" or head == "condition-case-unless-debug":
        if len(node) >= 3:
            _walk_expr(idx, node[2], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            h_env = set(lex_env)
            if type(node[1]) is str and node[1] != "nil":
                h_env.add(node[1])
            for handler in node[3:]:
                if isinstance(handler, L) and len(handler) >= 2:
                    _walk_body_forms(idx, handler[1:], enclosing_fn, h_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "cond":
        for clause in node[1:]:
            if isinstance(clause, L):
                _walk_body_forms(idx, clause, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "pcase" or head == "pcase-exhaustive":
        if len(node) >= 2:
            _walk_expr(idx, node[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            for clause in node[2:]:
                if isinstance(clause, L) and len(clause) >= 2:
                    _walk_body_forms(idx, clause[1:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "pcase-let" or head == "pcase-let*":
        if len(node) >= 2 and isinstance(node[1], L):
            for bind in node[1]:
                if isinstance(bind, L) and len(bind) >= 2:
                    _walk_expr(idx, bind[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            _walk_body_forms(idx, node[2:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in ("setq", "setq-default", "setq-local"):
        pos_i = 1
        while pos_i + 1 < len(node):
            vname = node[pos_i] if type(node[pos_i]) is str else None
            val = node[pos_i + 1]
            _scan_box_store_value(idx, val, lex_env, enclosing_fn, relpath, lidx, in_macro, vname)
            _walk_expr(idx, val, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            pos_i += 2
        return

    if head in ("add-to-list", "push"):
        if len(node) >= 3:
            if head == "add-to-list":
                tvar = is_quoted_sym(node[1])
                val = node[2]
            else:
                val = node[1]
                tvar = node[2] if type(node[2]) is str else None
            _scan_box_store_value(idx, val, lex_env, enclosing_fn, relpath, lidx, in_macro, tvar)
            _walk_expr(idx, val, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            if head == "add-to-list" and tvar and (tvar.endswith("-hook") or tvar.endswith("-functions") or tvar in HOT_UI_HOOKS):
                idx.hook_vars_seen.add(tvar)
                qval = is_quoted_sym(val)
                if qval and not in_macro:
                    idx.add_edge(tvar, qval, "hook_register", relpath, line, "add-to-list")
        return

    if head == "dolist" or head == "dotimes":
        if len(node) >= 2 and isinstance(node[1], L) and len(node[1]) >= 2:
            spec = node[1]
            # Iterable/count expression runs once outside the loop
            _walk_expr(idx, spec[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            new_env = set(lex_env)
            if type(spec[0]) is str:
                new_env.add(spec[0])
            _walk_body_forms(idx, node[2:], enclosing_fn, new_env, relpath, lidx, in_macro, True, head)
            if len(spec) >= 3:
                _walk_expr(idx, spec[2], enclosing_fn, new_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "while":
        # Both condition and body execute every iteration
        _walk_body_forms(idx, node[1:], enclosing_fn, lex_env, relpath, lidx, in_macro, True, "while")
        return

    if head in ("cl-loop", "named-let"):
        if head == "cl-loop":
            _walk_cl_loop(idx, node, enclosing_fn, lex_env, relpath, lidx, in_macro)
        else:
            if len(node) >= 3 and isinstance(node[2], L):
                new_env = set(lex_env)
                for bind in node[2]:
                    if isinstance(bind, L) and len(bind) >= 2:
                        _walk_expr(idx, bind[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
                        if type(bind[0]) is str:
                            new_env.add(bind[0])
                _walk_body_forms(idx, node[3:], enclosing_fn, new_env, relpath, lidx, in_macro, True, "named-let")
        return

    # --- Teleport Forms ---

    if head == "add-hook":
        if len(node) >= 3:
            hook_sym = is_quoted_sym(node[1])
            if hook_sym is None:
                idx.hook_opaque_target_count += 1
            else:
                idx.hook_vars_seen.add(hook_sym)
            is_local = len(node) >= 5 and node[4] != "nil"
            _classify_callable_expr(
                idx, "add_hook", node[2], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="hook_register" if hook_sym else None,
                edge_src=hook_sym,
            )
            if is_local and hook_sym and not in_macro:
                # Marker kept in edge extra on next edge or hook_vars_seen
                pass
        return

    if head == "remove-hook":
        idx.remove_hook_count += 1
        return

    if head in HOOK_RUNNER_FORMS:
        if len(node) >= 2:
            for harg in (node[1:] if head == "run-hooks" else [node[1]]):
                hsym = is_quoted_sym(harg)
                if hsym and not in_macro:
                    idx.hook_vars_seen.add(hsym)
                    idx.add_edge(enclosing_fn, hsym, "hook_run", relpath, line)
            if head != "run-hooks":
                _walk_body_forms(idx, node[2:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head == "advice-add":
        if len(node) >= 4:
            target_sym = is_quoted_sym(node[1])
            if target_sym is None:
                idx.advice_opaque_target_count += 1
            _classify_callable_expr(
                idx, "advice_add", node[3], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="advice_wrap" if target_sym else None,
                edge_src=target_sym,
            )
        return

    if head == "advice-remove":
        idx.advice_remove_count += 1
        return

    if head in ("define-key", "keymap-set", "keymap-set-after"):
        if len(node) >= 4:
            _classify_callable_expr(
                idx, "define_key_keymap_set", node[3], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="keymap_bind",
                edge_src=f"<keymap:{expr_brief(node[1], 32)}>",
                skip_non_fn_literals=True,
            )
        return

    if head in ("keymap-global-set", "global-set-key", "local-set-key", "keymap-local-set"):
        if len(node) >= 3:
            _classify_callable_expr(
                idx, "define_key_keymap_set", node[2], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="keymap_bind",
                edge_src=f"<keymap:{head}>",
                skip_non_fn_literals=True,
            )
        return

    if head in ("run-with-timer", "run-with-idle-timer", "run-at-time"):
        cat = head.replace("-", "_")
        if len(node) >= 4:
            resolved_cb, _ = _classify_callable_expr(
                idx, cat, node[3], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="timer_schedule",
                edge_src=enclosing_fn,
            )
            if not in_macro and resolved_cb:
                delay_val = is_numeric_literal(node[1])
                rep_val = is_numeric_literal(node[2])
                rec = {
                    "fn": resolved_cb,
                    "scheduler": enclosing_fn,
                    "delay_s": delay_val,
                    "repeat_s": rep_val,
                    "file": relpath,
                    "line": line,
                }
                if head == "run-with-idle-timer":
                    idx.idle_timers.append(rec)
                else:
                    idx.timers.append(rec)
            _walk_body_forms(idx, node[4:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in ("set-process-filter", "set-process-sentinel"):
        if len(node) >= 3:
            _classify_callable_expr(
                idx, "set_process_filter_sentinel", node[2], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="process_callback",
                edge_src=enclosing_fn,
                skip_non_fn_literals=True,
            )
        return

    if head == "make-process":
        pos_i = 1
        while pos_i + 1 < len(node):
            kw = node[pos_i]
            val = node[pos_i + 1]
            if kw in (":filter", ":sentinel"):
                _classify_callable_expr(
                    idx, "set_process_filter_sentinel", val, lex_env, enclosing_fn,
                    relpath, line, lidx, in_macro, in_loop, loop_kind,
                    edge_kind="process_callback",
                    edge_src=enclosing_fn,
                    skip_non_fn_literals=True,
                )
            else:
                _walk_expr(idx, val, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
            pos_i += 2
        return

    if head in ("put", "puthash", "plist-put"):
        val_idx = 3 if head in ("put", "plist-put") else 2
        if len(node) > val_idx:
            _scan_box_store_value(idx, node[val_idx], lex_env, enclosing_fn, relpath, lidx, in_macro, head)
        _walk_body_forms(idx, node[1:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in ("funcall", "apply", "apply-partially"):
        if len(node) >= 2:
            cat = head.replace("-", "_")
            _classify_callable_expr(
                idx, cat, node[1], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="direct_call" if head in ("funcall", "apply") else "box_store",
                edge_src=enclosing_fn,
            )
            _walk_body_forms(idx, node[2:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in ("command-execute", "call-interactively"):
        if len(node) >= 2:
            _classify_callable_expr(
                idx, "command_execute_call_interactively", node[1], lex_env, enclosing_fn,
                relpath, line, lidx, in_macro, in_loop, loop_kind,
                edge_kind="direct_call",
                edge_src=enclosing_fn,
            )
            _walk_body_forms(idx, node[2:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    if head in MAPPER_FUNCTIONS:
        fn_arg_idx = MAPPER_FUNCTIONS[head] + 1
        if len(node) > fn_arg_idx:
            fn_arg = node[fn_arg_idx]
            qfn = is_quoted_sym(fn_arg)
            lam = is_lambda_expr(fn_arg)
            if qfn is not None and not in_macro:
                idx.add_edge(enclosing_fn, qfn, "direct_call", relpath, line, head)
                if qfn in N_PLUS_1_SINKS:
                    idx.direct_n_plus_1.append({
                        "fn": enclosing_fn,
                        "sink": qfn,
                        "sink_kind": N_PLUS_1_SINKS[qfn],
                        "loop_kind": head,
                        "file": relpath,
                        "line": line,
                    })
                else:
                    idx.loop_call_edges.append({
                        "fn": enclosing_fn,
                        "callee": qfn,
                        "loop_kind": head,
                        "file": relpath,
                        "line": line,
                    })
            elif lam is not None:
                lam_line = lidx.line_of(lam.pos)
                lam_name = idx.new_lambda_name(relpath, lam_line)
                if not in_macro:
                    idx.add_edge(enclosing_fn, lam_name, "direct_call", relpath, lam_line, head)
                arglist = lam[1] if len(lam) >= 2 else []
                nenv = lex_env | extract_bound_vars_from_arglist(arglist)
                _walk_body_forms(idx, lam[2:], lam_name, nenv, relpath, lidx, in_macro, True, head)
            else:
                # Dynamic function passed to mapper
                idx.classify_opaque(fn_arg, lex_env, idx.buckets["funcall"], "funcall", enclosing_fn, relpath, line, in_macro)
                idx.buckets["funcall"].total += 1
            for j in range(1, len(node)):
                if j != fn_arg_idx:
                    _walk_expr(idx, node[j], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return

    # --- Standard direct call ---
    if not in_macro:
        idx.add_edge(enclosing_fn, head, "direct_call", relpath, line, loop_kind if in_loop else "")
        if in_loop:
            if head in N_PLUS_1_SINKS:
                idx.direct_n_plus_1.append({
                    "fn": enclosing_fn,
                    "sink": head,
                    "sink_kind": N_PLUS_1_SINKS[head],
                    "loop_kind": loop_kind,
                    "file": relpath,
                    "line": line,
                })
            elif head not in ("car", "cdr", "caar", "cadr", "cdar", "cddr", "cons", "list",
                              "eq", "eql", "equal", "not", "null", "length", "concat",
                              "format", "symbol-name", "intern", "1+", "1-", "+", "-",
                              "*", "/", "<", ">", "<=", ">=", "=", "string=", "string-equal",
                              "memq", "assq", "member", "assoc", "nth", "aref", "aset",
                              "gethash", "puthash", "setcar", "setcdr", "point", "goto-char",
                              "forward-char", "forward-line", "insert", "looking-at",
                              "match-string", "match-beginning", "match-end", "line-beginning-position",
                              "line-end-position", "point-min", "point-max", "buffer-substring",
                              "buffer-substring-no-properties", "bobp", "eobp", "bolp", "eolp"):
                idx.loop_call_edges.append({
                    "fn": enclosing_fn,
                    "callee": head,
                    "loop_kind": loop_kind,
                    "file": relpath,
                    "line": line,
                })

    _walk_body_forms(idx, node[1:], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)


def _walk_backquote(
    idx: FactIndex,
    node: Any,
    enclosing_fn: str,
    lex_env: set[str],
    relpath: str,
    lidx: LineIndex,
    in_macro: bool,
    in_loop: bool,
    loop_kind: str,
) -> None:
    if not isinstance(node, L) or not node:
        return
    if node[0] in ("unquote", "unquote-splicing") and len(node) >= 2:
        _walk_expr(idx, node[1], enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)
        return
    for item in node:
        if isinstance(item, L):
            _walk_backquote(idx, item, enclosing_fn, lex_env, relpath, lidx, in_macro, in_loop, loop_kind)


def index_source_text(idx: FactIndex, relpath: str, text: str) -> None:
    idx.files_parsed += 1
    idx.total_bytes += len(text.encode("utf-8", errors="replace"))
    idx.total_loc += text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    forms, errs, lidx = parse_elisp(text)
    if errs:
        idx.parse_errors += errs
        idx.files_with_parse_errors += 1
    toplevel_id = f"<toplevel:{relpath}>"
    for form in forms:
        _walk_expr(idx, form, toplevel_id, set(), relpath, lidx, False, False, "")


def build_index(emacs_root: Path, inject_planted_bad: bool) -> FactIndex:
    t0 = time.perf_counter()
    lisp_dir = emacs_root / "lisp"
    if not lisp_dir.is_dir():
        raise FileNotFoundError(f"Expected Emacs lisp directory at {lisp_dir}")

    idx = FactIndex()
    el_files = sorted(lisp_dir.rglob("*.el"))
    for fpath in el_files:
        relpath = fpath.relative_to(lisp_dir).as_posix()
        raw = fpath.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        index_source_text(idx, relpath, text)

    if inject_planted_bad:
        index_source_text(idx, PLANTED_BAD_RELPATH, PLANTED_BAD_SOURCE)

    idx.parse_elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return idx


# ---------------------------------------------------------------------------
# Experiment A — Exact L1 Blind-Spot Census
# ---------------------------------------------------------------------------

def run_experiment_a(idx: FactIndex) -> dict[str, Any]:
    buckets_out = {k: v.to_dict() for k, v in idx.buckets.items()}
    total_callable = sum(v.resolved_total() + v.opaque_total() for v in idx.buckets.values())
    total_resolved = sum(v.resolved_total() for v in idx.buckets.values())
    total_opaque = sum(v.opaque_total() for v in idx.buckets.values())
    total_macro = sum(v.in_macro_def for v in idx.buckets.values())

    ind_callable = (
        idx.buckets["funcall"].resolved_total()
        + idx.buckets["funcall"].opaque_total()
        + idx.buckets["apply"].resolved_total()
        + idx.buckets["apply"].opaque_total()
    )
    ind_opaque = (
        idx.buckets["funcall"].opaque_total()
        + idx.buckets["apply"].opaque_total()
    )

    return {
        "buckets": buckets_out,
        "summary": {
            "total_teleport_sites_all": sum(v.total for v in idx.buckets.values()),
            "total_callable_sites": total_callable,
            "total_resolved": total_resolved,
            "total_opaque_unresolved": total_opaque,
            "opaque_share_pct": round(100.0 * total_opaque / total_callable, 2) if total_callable else 0.0,
            "indirect_dispatch_funcall_apply_callable": ind_callable,
            "indirect_dispatch_funcall_apply_opaque": ind_opaque,
            "indirect_dispatch_opaque_share_pct": round(100.0 * ind_opaque / ind_callable, 2) if ind_callable else 0.0,
            "sites_inside_defmacro": total_macro,
            "hook_vars_seen": len(idx.hook_vars_seen),
            "hook_registrations_with_opaque_hook_name": idx.hook_opaque_target_count,
            "advice_add_with_opaque_target": idx.advice_opaque_target_count,
            "remove_hook_calls": idx.remove_hook_count,
            "advice_remove_calls": idx.advice_remove_count,
        },
        "top_opaque_files": [
            {"file": f, "count": c} for f, c in idx.opaque_file_counts.most_common(20)
        ],
        "top_opaque_patterns": [
            {"pattern": p, "count": c} for p, c in idx.opaque_pattern_counts.most_common(20)
        ],
        "opaque_sample": idx.opaque_sites_sample[:40],
    }


# ---------------------------------------------------------------------------
# Experiment B — Bottom-Up Library Unwinding
# ---------------------------------------------------------------------------

def unwind_subsystem(
    idx: FactIndex,
    name: str,
    seeds: set[str],
    max_depth: int = 10,
    max_witnesses: int = 25,
) -> dict[str, Any]:
    """Reverse BFS from library seeds up through calls, aliases, advice, hooks, timers."""
    allowed_rev_kinds = {
        "direct_call",
        "alias",
        "advice_wrap",
        "hook_register",
        "hook_run",
        "timer_schedule",
        "keymap_bind",
    }

    # parent[node] = (next_node_towards_seed, edge_kind, file, line)
    visited: dict[str, int] = {}
    parent: dict[str, tuple[str, str, str, int] | None] = {}
    q: deque[str] = deque()

    active_seeds = sorted(s for s in seeds if s in idx.rev or s in idx.fn_defs)
    for s in active_seeds:
        visited[s] = 0
        parent[s] = None
        q.append(s)

    direct_callers: set[str] = set()
    reachable_files: set[str] = set()
    reachable_interactive: list[str] = []
    in_lib_interactive = 0
    ext_lib_interactive = 0
    reachable_hooks_timers: list[dict[str, Any]] = []
    depth_hist: Counter[int] = Counter()

    while q:
        cur = q.popleft()
        d = visited[cur]
        depth_hist[d] += 1
        meta = idx.fn_defs.get(cur)
        if meta:
            reachable_files.add(meta["file"])
        if d > 0:
            if cur in idx.interactive_fns:
                reachable_interactive.append(cur)
                if cur in seeds:
                    in_lib_interactive += 1
                else:
                    ext_lib_interactive += 1
            elif cur in idx.hook_vars_seen or cur in HOT_UI_HOOKS:
                reachable_hooks_timers.append({"kind": "hook", "name": cur, "depth": d})

        if d >= max_depth:
            continue

        for src, kind, relpath, line, _extra in idx.rev.get(cur, ()):
            if kind not in allowed_rev_kinds:
                continue
            if d == 0 and src not in seeds:
                direct_callers.add(src)
            if src not in visited:
                visited[src] = d + 1
                parent[src] = (cur, kind, relpath, line)
                q.append(src)

    # Also count interactive commands defined inside seeds themselves
    for s in active_seeds:
        if s in idx.interactive_fns:
            in_lib_interactive += 1

    def build_witness(start: str) -> dict[str, Any]:
        steps: list[dict[str, Any]] = []
        cur = start
        guard = 0
        while parent.get(cur) is not None and guard <= max_depth:
            nxt, kind, relpath, line = parent[cur]  # type: ignore[misc]
            steps.append({
                "from": cur,
                "edge": kind,
                "to": nxt,
                "file": relpath,
                "line": line,
            })
            cur = nxt
            guard += 1
        return {
            "command": start,
            "file": idx.fn_defs.get(start, {}).get("file", idx.autoloads.get(start, {}).get("target_file", "unknown")),
            "depth": visited[start],
            "seed": cur,
            "path": steps,
        }

    # Sort witnesses: prefer external interactive commands at shallowest depth first
    reachable_interactive.sort(key=lambda fn: (0 if fn not in seeds else 1, visited[fn], fn))
    witnesses = [build_witness(fn) for fn in reachable_interactive[:max_witnesses]]

    # Also collect idle/regular timers reaching this subsystem
    timer_hits: list[dict[str, Any]] = []
    for t in idx.idle_timers + idx.timers:
        if t["fn"] in visited:
            timer_hits.append({
                "fn": t["fn"],
                "depth": visited[t["fn"]],
                "file": t["file"],
                "line": t["line"],
                "delay_s": t["delay_s"],
            })

    return {
        "subsystem": name,
        "seed_count": len(seeds),
        "active_seed_count": len(active_seeds),
        "direct_external_callers_count": len(direct_callers),
        "direct_external_callers_sample": sorted(direct_callers)[:20],
        "total_reachable_nodes": len(visited),
        "total_reachable_files": len(reachable_files),
        "reachable_interactive_total": len(reachable_interactive) + sum(1 for s in active_seeds if s in idx.interactive_fns),
        "reachable_interactive_external": ext_lib_interactive,
        "reachable_interactive_in_library": in_lib_interactive,
        "reachable_hooks_count": len(reachable_hooks_timers),
        "reachable_hooks_sample": reachable_hooks_timers[:15],
        "reachable_timers_count": len(timer_hits),
        "reachable_timers_sample": timer_hits[:10],
        "depth_histogram": {str(k): depth_hist[k] for k in sorted(depth_hist)},
        "witnesses": witnesses,
    }


def run_experiment_b(idx: FactIndex) -> dict[str, Any]:
    return {
        "tramp": unwind_subsystem(idx, "tramp", idx.tramp_defined_fns, max_depth=8),
        "sqlite": unwind_subsystem(idx, "sqlite", SQLITE_SEEDS, max_depth=10),
        "gnutls": unwind_subsystem(idx, "gnutls", GNUTLS_SEEDS, max_depth=10),
        "call_process": unwind_subsystem(idx, "call-process", CALL_PROCESS_SEEDS, max_depth=8),
    }


# ---------------------------------------------------------------------------
# Experiment C — UI-Blocking I/O & N+1 Hazard Audit (PERT/CPM + M/M/1)
# ---------------------------------------------------------------------------

def mm1_metrics(arrival_hz: float, service_ms: float) -> dict[str, Any]:
    """Single-threaded UI loop M/M/1 queueing metrics (c = 1)."""
    if service_ms <= 0.0:
        return {"rho": 0.0, "saturated": False, "expected_wait_ms": 0.0, "p99_wait_ms": 0.0}
    mu_hz = 1000.0 / service_ms
    rho = arrival_hz / mu_hz
    if rho >= 1.0:
        return {
            "rho": round(rho, 4),
            "saturated": True,
            "expected_wait_ms": None,
            "p99_wait_ms": None,
            "fanout_p99_at_n10": round(1.0 - (1.0 - 0.01) ** 10, 4),
        }
    wq_ms = (rho / (mu_hz * (1.0 - rho))) * 1000.0
    p99_ms = (-math.log(0.01) / (mu_hz * (1.0 - rho))) * 1000.0
    return {
        "rho": round(rho, 4),
        "saturated": False,
        "expected_wait_ms": round(wq_ms, 2),
        "p99_wait_ms": round(p99_ms, 2),
        "fanout_p99_at_n10": round(1.0 - (1.0 - 0.01) ** 10, 4),
    }


def _trace_ui_root(
    idx: FactIndex,
    root: str,
    arrival_hz: float,
    max_depth: int = 10,
    max_chains: int = 30,
    direct_n1_fns: set[str] | None = None,
) -> dict[str, Any]:
    """BFS forward reachability from a UI hook/timer root to blocking I/O sinks."""
    sync_edge_kinds = {"hook_register", "direct_call", "alias", "advice_wrap", "box_store"}
    visited: dict[str, int] = {root: 0}
    parent: dict[str, tuple[str, str, str, int, str] | None] = {root: None}
    q: deque[str] = deque([root])
    chains: list[dict[str, Any]] = []
    seen_sink_pairs: set[tuple[str, str]] = set()
    n1_set = direct_n1_fns or set()

    while q:
        cur = q.popleft()
        d = visited[cur]
        if d >= max_depth:
            continue
        for dst, kind, relpath, line, extra in idx.fwd.get(cur, ()):
            if kind not in sync_edge_kinds:
                continue
            if dst in BLOCKING_SINKS:
                pair = (cur, dst)
                if pair not in seen_sink_pairs:
                    seen_sink_pairs.add(pair)
                    # Reconstruct full path
                    steps: list[dict[str, Any]] = [{
                        "from": cur,
                        "edge": kind,
                        "to": dst,
                        "file": relpath,
                        "line": line,
                        "extra": extra,
                    }]
                    back = cur
                    has_advice = (kind == "advice_wrap")
                    has_n1 = (cur in n1_set) or bool(extra in ("dolist", "while", "dotimes", "cl-loop") or extra in MAPPER_FUNCTIONS)
                    while parent.get(back) is not None:
                        pnode, pkind, pfile, pline, pextra = parent[back]  # type: ignore[misc]
                        steps.append({
                            "from": pnode,
                            "edge": pkind,
                            "to": back,
                            "file": pfile,
                            "line": pline,
                            "extra": pextra,
                        })
                        if pkind == "advice_wrap":
                            has_advice = True
                        if pnode in n1_set:
                            has_n1 = True
                        back = pnode
                    steps.reverse()
                    sink_meta = BLOCKING_SINKS[dst]
                    est_ms = sink_meta["est_ms"] * (10.0 if has_n1 else 1.0)
                    chains.append({
                        "root": root,
                        "sink": dst,
                        "severity": sink_meta["severity"],
                        "sink_kind": sink_meta["kind"],
                        "depth": len(steps),
                        "contains_advice_hop": has_advice,
                        "contains_n_plus_1_loop": has_n1,
                        "heuristic_critical_path_ms": est_ms,
                        "mm1_model": mm1_metrics(arrival_hz, est_ms),
                        "path": steps,
                    })
                continue
            if dst not in visited:
                visited[dst] = d + 1
                parent[dst] = (cur, kind, relpath, line, extra)
                q.append(dst)

    chains.sort(key=lambda c: (-c["heuristic_critical_path_ms"], -(1 if c["contains_n_plus_1_loop"] else 0), c["depth"]))
    max_cp = max((c["heuristic_critical_path_ms"] for c in chains), default=0.0)
    return {
        "root": root,
        "arrival_hz_prior": arrival_hz,
        "reachable_nodes": len(visited),
        "blocking_chains_found": len(chains),
        "max_heuristic_critical_path_ms": max_cp,
        "mm1_worst_case": mm1_metrics(arrival_hz, max_cp),
        "chains": chains[:max_chains],
    }


def _find_indirect_n_plus_1(idx: FactIndex, max_depth: int = 4) -> list[dict[str, Any]]:
    """Find loop call edges whose callee reaches a blocking subprocess sink."""
    sync_kinds = {"direct_call", "alias", "advice_wrap"}
    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    # Memoize callee -> (found_sink, relative_depth) to avoid redundant BFS
    callee_cache: dict[str, tuple[str | None, int]] = {}

    for rec in idx.loop_call_edges:
        callee = rec["callee"]
        if callee not in idx.fn_defs:
            continue
        cached = callee_cache.get(callee)
        if cached is None:
            q: deque[tuple[str, int]] = deque([(callee, 1)])
            seen_local = {callee}
            found_sink: str | None = None
            found_depth = 0
            while q and found_sink is None:
                cur, d = q.popleft()
                if d > max_depth:
                    continue
                for dst, kind, _f, _l, _e in idx.fwd.get(cur, ()):
                    if kind not in sync_kinds:
                        continue
                    if dst in BLOCKING_SINKS:
                        found_sink = dst
                        found_depth = d + 1
                        break
                    if dst not in seen_local:
                        seen_local.add(dst)
                        q.append((dst, d + 1))
            cached = (found_sink, found_depth)
            callee_cache[callee] = cached
        found_sink, found_depth = cached
        if found_sink:
            key = (rec["fn"], callee, found_sink)
            if key not in seen:
                seen.add(key)
                results.append({
                    "fn": rec["fn"],
                    "loop_kind": rec["loop_kind"],
                    "loop_callee": callee,
                    "sink": found_sink,
                    "sink_depth": found_depth,
                    "file": rec["file"],
                    "line": rec["line"],
                })
    return results


def run_experiment_c(idx: FactIndex) -> dict[str, Any]:
    direct_n1_subproc = [r for r in idx.direct_n_plus_1 if r["sink"] in BLOCKING_SINKS]
    direct_n1_filestat = [r for r in idx.direct_n_plus_1 if r["sink_kind"] == "file_stat"]
    direct_n1_vc = [r for r in idx.direct_n_plus_1 if r["sink_kind"] == "vc_dispatch"]
    direct_n1_fns = {r["fn"] for r in direct_n1_subproc}

    indirect_n1 = _find_indirect_n_plus_1(idx, max_depth=4)

    ui_hook_reports: dict[str, Any] = {}
    all_hook_chains: list[dict[str, Any]] = []
    for hook, meta in HOT_UI_HOOKS.items():
        rep = _trace_ui_root(
            idx, hook, meta["arrival_hz"], max_depth=10, max_chains=30, direct_n1_fns=direct_n1_fns
        )
        ui_hook_reports[hook] = rep
        all_hook_chains.extend(rep["chains"])

    # Idle timers report
    idle_reports: list[dict[str, Any]] = []
    for t in idx.idle_timers:
        rep = _trace_ui_root(
            idx, t["fn"], 0.2, max_depth=8, max_chains=5, direct_n1_fns=direct_n1_fns
        )
        if rep["blocking_chains_found"] > 0:
            idle_reports.append({
                "timer_fn": t["fn"],
                "delay_s": t["delay_s"],
                "registered_in": f'{t["file"]}:{t["line"]}',
                "blocking_chains_found": rep["blocking_chains_found"],
                "max_heuristic_critical_path_ms": rep["max_heuristic_critical_path_ms"],
                "top_chain": rep["chains"][0],
            })

    # Note: keep full chain list available for planted-bad verification
    return {
        "methodology_note": (
            "Critical-path latencies and M/M/1 arrival rates are explicit heuristic priors "
            "for static PERT/CPM ranking and saturation illustration, NOT measured runtime timings."
        ),
        "hot_ui_hooks": ui_hook_reports,
        "mode_line_eval_sites": len(idx.mode_line_eval_roots),
        "idle_timers_total": len(idx.idle_timers),
        "idle_timers_reaching_blocking_io": len(idle_reports),
        "idle_timer_hazards_sample": idle_reports[:20],
        "n_plus_1_summary": {
            "direct_subprocess_or_net": len(direct_n1_subproc),
            "direct_file_stat": len(direct_n1_filestat),
            "direct_vc_dispatch": len(direct_n1_vc),
            "indirect_subprocess_or_net": len(indirect_n1),
        },
        "direct_n_plus_1_subprocess_sample": direct_n1_subproc[:30],
        "direct_n_plus_1_file_stat_sample": direct_n1_filestat[:25],
        "direct_n_plus_1_vc_sample": direct_n1_vc[:15],
        "indirect_n_plus_1_sample": indirect_n1[:25],
        "total_ui_hook_blocking_chains": len(all_hook_chains),
    }


# ---------------------------------------------------------------------------
# Mandatory `--planted-bad` Negative Control Verifier
# ---------------------------------------------------------------------------

def verify_planted_bad(idx: FactIndex, exp_c: dict[str, Any]) -> dict[str, Any]:
    # 1. Check advice_wrap edge
    advice_edge_found = any(
        dst == "flp-h05-bad-advisor" and kind == "advice_wrap"
        for dst, kind, _f, _l, _e in idx.fwd.get("flp-h05-bad-target", ())
    )

    # 2. Check direct N+1 loop inside flp-h05-bad-inner-helper
    n1_found = any(
        r["fn"] == "flp-h05-bad-inner-helper"
        and r["loop_kind"] == "dolist"
        and r["sink"] == "call-process"
        for r in idx.direct_n_plus_1
    )

    # 3. Check opaque funcall flagged as unresolved_dynamic
    opaque_funcall_found = any(
        r["category"] == "funcall"
        and r["status"] == "unresolved_dynamic"
        and r["expr"] == "cb"
        for r in idx.opaque_sites_by_fn.get("flp-h05-bad-inner-helper", ())
    )

    # 4. Check full 4+ hop UI-blocking chain from post-command-hook through advice-add to call-process
    direct_n1_fns = {r["fn"] for r in idx.direct_n_plus_1 if r["sink"] in BLOCKING_SINKS}
    pch_full = _trace_ui_root(
        idx, "post-command-hook", 5.0, max_depth=10, max_chains=5000, direct_n1_fns=direct_n1_fns
    )
    matched_chain: dict[str, Any] | None = None
    for ch in pch_full["chains"]:
        nodes = [s["from"] for s in ch["path"]] + [ch["path"][-1]["to"]]
        if (
            "flp-h05-bad-hook-wrapper" in nodes
            and "flp-h05-bad-target" in nodes
            and "flp-h05-bad-advisor" in nodes
            and "flp-h05-bad-inner-helper" in nodes
            and ch["sink"] == "call-process"
            and ch["contains_advice_hop"]
            and ch["contains_n_plus_1_loop"]
            and ch["depth"] >= 4
        ):
            matched_chain = ch
            break

    passed = bool(advice_edge_found and n1_found and opaque_funcall_found and matched_chain is not None)
    return {
        "passed": passed,
        "checks": {
            "advice_wrap_edge_detected": advice_edge_found,
            "n_plus_1_dolist_call_process_detected": n1_found,
            "opaque_funcall_flagged_unresolved_dynamic": opaque_funcall_found,
            "ui_blocking_4hop_chain_detected": matched_chain is not None,
        },
        "witness_chain": matched_chain,
        "opaque_funcall_records": idx.opaque_sites_by_fn.get("flp-h05-bad-inner-helper", []),
        "exp_c_post_command_chains_count": exp_c["hot_ui_hooks"]["post-command-hook"]["blocking_chains_found"],
    }


# ---------------------------------------------------------------------------
# Main CLI Entrypoint
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="H05 (fLSP): Static Teleport Discovery, Library Unwinding & UI-Blocking Audit"
    )
    ap.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", "/home/veschin/work/bloodmacs/emacs"),
        help="Path to read-only GNU Emacs checkout (default: $EMACS_ROOT or /home/veschin/work/bloodmacs/emacs)",
    )
    ap.add_argument("--out", default=None, help="Output JSON report path")
    ap.add_argument(
        "--planted-bad",
        action="store_true",
        help="Inject synthetic 4-hop UI-blocking + N+1 + opaque funcall negative control and verify detection",
    )
    args = ap.parse_args(argv)

    emacs_root = Path(args.emacs_root)
    idx = build_index(emacs_root, inject_planted_bad=args.planted_bad)
    exp_a = run_experiment_a(idx)
    exp_b = run_experiment_b(idx)
    exp_c = run_experiment_c(idx)

    rss_mib = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 2)

    report: dict[str, Any] = {
        "hypothesis": "H05",
        "module": "fLSP",
        "corpus": {
            "emacs_root": str(emacs_root),
            "files_parsed": idx.files_parsed,
            "total_loc": idx.total_loc,
            "total_bytes": idx.total_bytes,
            "parse_errors": idx.parse_errors,
            "files_with_parse_errors": idx.files_with_parse_errors,
            "parse_elapsed_ms": idx.parse_elapsed_ms,
            "peak_rss_mib": rss_mib,
            "defun_count": len(idx.fn_defs),
            "macro_count": len(idx.macro_names),
            "interactive_fn_count": len(idx.interactive_fns),
            "autoload_count": len(idx.autoloads),
            "defvar_count": len(idx.defvars),
            "defcustom_count": len(idx.defcustoms),
            "total_graph_edges": sum(len(v) for v in idx.fwd.values()),
            "planted_bad_injected": bool(args.planted_bad),
        },
        "experiment_a_blind_spot_census": exp_a,
        "experiment_b_library_unwinding": exp_b,
        "experiment_c_ui_blocking_and_n_plus_1": exp_c,
    }

    exit_code = 0
    if args.planted_bad:
        pb = verify_planted_bad(idx, exp_c)
        report["planted_bad_control"] = pb
        if not pb["passed"]:
            exit_code = 1

    payload = json.dumps(report, indent=2, ensure_ascii=True)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
        print(
            f"H05 wrote {out_path} | files={idx.files_parsed} loc={idx.total_loc} "
            f"defuns={len(idx.fn_defs)} edges={report['corpus']['total_graph_edges']} "
            f"parse_ms={idx.parse_elapsed_ms} rss_mib={rss_mib} "
            f"opaque_pct={exp_a['summary']['opaque_share_pct']}%"
            + (f" planted_bad={'PASS' if exit_code == 0 else 'FAIL'}" if args.planted_bad else "")
        )
    else:
        print(payload)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
