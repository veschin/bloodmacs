#!/usr/bin/env python3
"""H08 (fLSP): Unified SQL + Procedure Router at Full 2.03M-LOC Scale.

Design-deciding PoC experiment testing whether in-memory SQLite with indexed
file_id columns and precomputed reachability closures (BFS/SCC, no WITH RECURSIVE)
holds the full GNU Emacs 32 lisp/ corpus (1,679 .el files / ~2.03M LOC) within
<= 128 MiB RSS, < 10 ms flat queries, and < 2 ms incremental 1-file invalidation.

Usage:
  python3 h08_sql_router_2m_scale.py --out <path.json>
  python3 h08_sql_router_2m_scale.py --planted-bad [--out <path.json>]
  python3 h08_sql_router_2m_scale.py --emacs-root /path/to/emacs --out <path.json>
"""

from __future__ import annotations

import argparse
from array import array
import bisect
from collections import deque
from dataclasses import dataclass
import datetime as dt
import gc
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from typing import Any


# ---------------------------------------------------------------------------
# Constants & Curated L1 Effect / Sink / Observability / Integration Catalog
# ---------------------------------------------------------------------------

REQUIRED_TABLES: tuple[str, ...] = (
    "flp_units",
    "flp_symbols",
    "flp_edges",
    "flp_closure",
    "flp_deps",
    "flp_processes",
    "flp_effects",
    "flp_integrations",
    "flp_configs",
    "flp_observability",
    "flp_evolution",
)

FLAG_IO_SINK = 1
FLAG_PROC_SINK = 2
FLAG_LIB_TRAMP = 4
FLAG_LIB_SQLITE = 8
FLAG_PROC_FWD = 16

RSS_CEILING_MIB = 128.0
QUERY_CEILING_MS = 10.0
INCR_CEILING_MS = 2.0
STALE_DAYS = 365.0
MAX_CLOSURE_ROWS = 600_000
MAX_TRAMP_EXACT_SEEDS = 48
MAX_FWD_DEPTH = 4
MAX_DIRTY_CALLERS = 2048

IO_SINKS: frozenset[str] = frozenset({
    "write-region",
    "append-to-file",
    "delete-file",
    "rename-file",
    "copy-file",
    "make-directory",
    "delete-directory",
    "find-file-noselect",
    "insert-file-contents",
    "set-file-modes",
    "make-symbolic-link",
    "open-network-stream",
    "make-network-process",
    "url-retrieve",
    "url-retrieve-synchronously",
    "sqlite-open",
    "sqlite-execute",
    "sqlite-execute-batch",
    "sqlite-select",
    "sqlite-transaction",
    "sqlite-commit",
    "sqlite-rollback",
})

PROC_SINKS: frozenset[str] = frozenset({
    "call-process",
    "call-process-region",
    "start-process",
    "start-file-process",
    "make-process",
    "process-file",
    "shell-command",
    "shell-command-to-string",
    "async-shell-command",
    "call-shell-region",
})

EFFECT_KIND_MAP: dict[str, str] = {
    "write-region": "io_fs",
    "append-to-file": "io_fs",
    "delete-file": "io_fs",
    "rename-file": "io_fs",
    "copy-file": "io_fs",
    "make-directory": "io_fs",
    "delete-directory": "io_fs",
    "find-file-noselect": "io_fs",
    "insert-file-contents": "io_fs",
    "set-file-modes": "io_fs",
    "make-symbolic-link": "io_fs",
    "open-network-stream": "net_remote",
    "make-network-process": "net_remote",
    "url-retrieve": "net_remote",
    "url-retrieve-synchronously": "net_remote",
    "sqlite-open": "sqlite_db",
    "sqlite-execute": "sqlite_db",
    "sqlite-execute-batch": "sqlite_db",
    "sqlite-select": "sqlite_db",
    "sqlite-transaction": "tx_boundary",
    "sqlite-commit": "tx_boundary",
    "sqlite-rollback": "tx_boundary",
    "call-process": "process_spawn",
    "call-process-region": "process_spawn",
    "start-process": "process_spawn",
    "start-file-process": "process_spawn",
    "make-process": "process_spawn",
    "process-file": "process_spawn",
    "shell-command": "process_spawn",
    "shell-command-to-string": "process_spawn",
    "async-shell-command": "process_spawn",
    "call-shell-region": "process_spawn",
    "setenv": "global_mut",
}

INTEGRATION_ARCHETYPE_MAP: dict[str, str] = {
    "write-region": "FS",
    "append-to-file": "FS",
    "delete-file": "FS",
    "rename-file": "FS",
    "copy-file": "FS",
    "make-directory": "FS",
    "delete-directory": "FS",
    "find-file-noselect": "FS",
    "insert-file-contents": "FS",
    "set-file-modes": "FS",
    "make-symbolic-link": "FS",
    "call-process": "Process",
    "call-process-region": "Process",
    "start-process": "Process",
    "start-file-process": "Process",
    "make-process": "Process",
    "process-file": "Process",
    "shell-command": "Process",
    "shell-command-to-string": "Process",
    "async-shell-command": "Process",
    "call-shell-region": "Process",
    "open-network-stream": "Net",
    "make-network-process": "Net",
    "url-retrieve": "Net",
    "url-retrieve-synchronously": "Net",
    "sqlite-open": "SQLite",
    "sqlite-execute": "SQLite",
    "sqlite-execute-batch": "SQLite",
    "sqlite-select": "SQLite",
    "sqlite-transaction": "SQLite",
    "sqlite-commit": "SQLite",
    "sqlite-rollback": "SQLite",
    "puthash": "KV",
    "gethash": "KV",
    "remhash": "KV",
    "getenv": "Clock/Env",
    "setenv": "Clock/Env",
    "current-time": "Clock/Env",
    "float-time": "Clock/Env",
    "time-convert": "Clock/Env",
}

OBS_KIND_MAP: dict[str, str] = {
    "ignore-errors": "ignore_errors",
    "ignore-error": "ignore_error",
    "with-demoted-errors": "with_demoted_errors",
    "condition-case": "condition_case",
    "signal": "signal",
    "error": "error",
    "user-error": "user_error",
    "message": "message",
    "warn": "warning",
    "display-warning": "warning",
}

DEF_KIND_SET_FN: frozenset[str] = frozenset({
    "defun",
    "defsubst",
    "defmacro",
    "cl-defun",
    "cl-defsubst",
    "cl-defmacro",
    "cl-defmethod",
    "define-minor-mode",
    "define-derived-mode",
    "define-globalized-minor-mode",
    "define-generic-mode",
    "defalias",
})

DEF_KIND_SET_CFG: frozenset[str] = frozenset({
    "defcustom",
    "defvar",
    "defvar-local",
    "defconst",
})

STOP_CONFIG_NAMES: frozenset[str] = frozenset({
    "name", "file", "line", "mode", "type", "list", "data", "args", "opts",
    "spec", "text", "path", "flag", "code", "size", "item", "func", "hook",
    "vars", "init", "test", "form", "body", "node", "tree", "info", "kind",
    "desc", "help", "char", "word", "part", "elem", "pair", "from", "into",
    "with", "when", "case", "next", "prev", "last", "head", "tail", "left",
    "right", "start", "count", "index", "match", "point", "frame", "buffer",
    "window", "string", "symbol", "object", "result", "output", "status",
    "prompt", "header", "margin", "offset", "column", "target", "source",
    "prefix", "suffix", "regexp", "format", "action", "method", "option",
    "config", "parent", "child", "value", "values", "level", "state", "temp",
    "limit", "width", "height", "depth", "entry", "field", "error",
})

SKIP_CALL_FORMS: frozenset[str] = frozenset({
    "let", "let*", "if", "when", "unless", "cond", "pcase", "and", "or", "not",
    "setq", "setq-local", "setq-default", "progn", "prog1", "prog2", "while",
    "dolist", "dotimes", "lambda", "defun", "defvar", "defvar-local",
    "defcustom", "defconst", "defsubst", "defmacro", "cl-defun", "cl-defsubst",
    "cl-defmacro", "cl-defmethod", "cl-defstruct", "cl-letf", "cl-letf*",
    "cl-loop", "cl-case", "cl-ecase", "cl-labels", "cl-flet", "cl-incf",
    "cl-decf", "cl-pushnew", "cl-multiple-value-bind", "pcase-let", "pcase-let*",
    "if-let", "if-let*", "when-let", "when-let*", "and-let*", "seq-let", "dlet",
    "save-excursion", "save-restriction", "save-match-data", "with-temp-buffer",
    "with-current-buffer", "catch", "throw", "unwind-protect", "declare",
    "interactive", "quote", "function", "backquote", "list", "cons", "car",
    "cdr", "cadr", "cddr", "caar", "cdar", "eq", "eql", "equal", "null",
    "atom", "consp", "listp", "symbolp", "stringp", "numberp", "integerp",
    "vectorp", "length", "aref", "aset", "push", "pop", "concat", "format",
    "nth", "nthcdr", "append", "reverse", "nreverse", "member", "memq",
    "assq", "assoc", "plist-get", "plist-put", "setcar", "setcdr", "substring",
    "string-match", "string-match-p", "match-string", "replace-match",
    "goto-char", "point", "point-min", "point-max", "bobp", "eobp",
    "forward-char", "forward-line", "beginning-of-line", "end-of-line",
    "line-beginning-position", "line-end-position", "looking-at",
    "re-search-forward", "re-search-backward", "search-forward",
    "search-backward", "insert", "delete-region", "delete-char",
    "buffer-substring", "buffer-substring-no-properties", "buffer-string",
    "current-buffer", "set-buffer", "get-buffer", "get-buffer-create",
    "kill-buffer", "buffer-live-p", "buffer-name", "buffer-modified-p",
    "minibufferp", "window-buffer", "selected-window", "frame-live-p",
    "intern", "symbol-name", "symbol-value", "fboundp", "boundp",
    "bound-and-true-p", "zerop", "plusp", "minusp", "max", "min", "abs", "mod",
    "vector", "vconcat", "mapcar", "mapc", "delq", "delete", "remq", "remove",
    "copy-sequence", "copy-alist", "copy-tree", "number-to-string",
    "string-to-number", "char-to-string", "upcase", "downcase", "regexp-quote",
    "split-string", "string-join", "string-prefix-p", "string-suffix-p",
    "string-empty-p", "string-equal", "char-equal", "plist-member", "elt",
    "ignore", "identity", "always", "eval-when-compile", "eval-and-compile",
    "with-syntax-table", "with-silent-modifications", "save-selected-window",
    "save-window-excursion", "with-output-to-string", "with-temp-file",
})

ALL_TRACKED_PRIMITIVES: frozenset[str] = (
    IO_SINKS
    | PROC_SINKS
    | frozenset(INTEGRATION_ARCHETYPE_MAP.keys())
    | frozenset(OBS_KIND_MAP.keys())
    | frozenset({"add-hook", "advice-add", "run-at-time", "run-with-timer", "funcall", "apply"})
)

# ---------------------------------------------------------------------------
# Precompiled Regexes (Linear, Zero Catastrophic Backtracking)
# ---------------------------------------------------------------------------

_SYM_CH = r"[a-zA-Z0-9_:*+<>=/?!.$~-]"

# Strips char literals, string literals, and line comments while keeping
# exact line numbers and separating adjacent tokens with spaces.
_STRIP_CODE_RE = re.compile(
    r"(?<![\w!$%&*+/<=>@^~.-])\?(?:\\(?:[CMsHA]-)+[^\s]|\\[^\n]|[\";])"
    r'|"(?:[^"\\]|\\[\s\S])*"'
    r"|;[^\n]*"
)

_LEXICAL_RE = re.compile(r"lexical-binding\s*:\s*t\b", re.IGNORECASE)
_PROVIDE_RE = re.compile(rf"^\(provide\s+'([a-zA-Z]{_SYM_CH}*)", re.MULTILINE)
_REQUIRE_RE = re.compile(rf"\(require\s+'([a-zA-Z]{_SYM_CH}*)\b")
_AUTOLOAD_DECL_RE = re.compile(rf"^\(autoload\s+'([a-zA-Z]{_SYM_CH}*)", re.MULTILINE)
_DECLARE_FN_RE = re.compile(rf"^\(declare-function\s+([a-zA-Z]{_SYM_CH}*)", re.MULTILINE)

_TOP_DEF_RE = re.compile(
    rf"^\((defun|defsubst|defmacro|defvar|defvar-local|defcustom|defconst"
    rf"|defalias|cl-defun|cl-defsubst|cl-defmacro|cl-defmethod|cl-defstruct"
    rf"|define-minor-mode|define-derived-mode|define-globalized-minor-mode"
    rf"|define-generic-mode)\s+'?([a-zA-Z]{_SYM_CH}*)",
    re.MULTILINE,
)

_INTERACTIVE_RE = re.compile(r"\(interactive\b")
_CALL_RE = re.compile(rf"\(([a-zA-Z]{_SYM_CH}*)\b")
_IDENT_RE = re.compile(rf"\b([a-zA-Z][a-zA-Z0-9_-]{{3,}})\b")
_TELEPORT_RE = re.compile(
    rf"\((add-hook|advice-add|run-at-time|run-with-timer)\b[^)]*?(?:#'|')([a-zA-Z]{_SYM_CH}*)"
)
_FUNCALL_SYM_RE = re.compile(rf"\((?:funcall|apply)\s+(?:#'|')([a-zA-Z]{_SYM_CH}*)")
_BLIND_CC_RE = re.compile(
    r"\(condition-case\b[\s\S]{0,220}?\(\s*(?:error|t|debug)\s+(?:nil\s*)?\)"
)
_SQL_COMMENT_STR_RE = re.compile(
    r"'(?:''|[^'])*'"
    r"|--[^\n]*"
    r"|/\*[\s\S]*?\*/"
)
_SQL_FORBIDDEN_RE = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH"
    r"|VACUUM|REINDEX|PRAGMA|SAVEPOINT|RELEASE|BEGIN|COMMIT|ROLLBACK)\b",
    re.IGNORECASE,
)
_CALL_PROC_RE = re.compile(r"^\s*CALL\s+([a-zA-Z_][a-zA-Z0-9_]*)\.([a-zA-Z_][a-zA-Z0-9_]*)\s*\((.*)\)\s*;?\s*$", re.IGNORECASE | re.DOTALL)


# ---------------------------------------------------------------------------
# Process Memory & Timing Helpers
# ---------------------------------------------------------------------------

def read_proc_mem_mib() -> tuple[float, float]:
    """Return (VmRSS_MiB, VmHWM_MiB) from /proc/self/status."""
    rss_kb = 0.0
    hwm_kb = 0.0
    try:
        with open("/proc/self/status", "r", encoding="ascii", errors="replace") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    rss_kb = float(line.split()[1])
                elif line.startswith("VmHWM:"):
                    hwm_kb = float(line.split()[1])
    except OSError:
        return (0.0, 0.0)
    return (rss_kb / 1024.0, hwm_kb / 1024.0)


def percentile_ms(samples: list[float], p: float) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 4)


def _blank_preserve_lines(match: re.Match[str]) -> str:
    txt = match.group(0)
    nl = txt.count("\n")
    if nl == 0:
        return " "
    return ("\n" * nl) + " "


def classify_dep_family(name: str) -> str:
    if name.startswith("tramp"):
        return "tramp"
    if name.startswith("sqlite"):
        return "sqlite"
    if name.startswith("vc") or name in ("diff-mode", "smerge-mode"):
        return "vc"
    if name in PROC_SINKS or "process" in name or name == "shell":
        return "process"
    if name.startswith(("url", "net", "gnutls", "shr", "eww", "dns")):
        return "net"
    if name in ("cl-lib", "subr-x", "seq", "map", "nadvice", "rx", "gv", "pcase"):
        return "core"
    return "other"


def classify_subsystem(rel_path: str) -> str:
    parts = rel_path.split("/")
    if len(parts) <= 2:
        return "root"
    return parts[1]


# ---------------------------------------------------------------------------
# Parsed File Data Structures (Compact for Low RSS)
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class ParsedDef:
    name: str
    kind: str
    line: int
    is_interactive: int
    is_autoload: int
    scope_kind: str
    calls: list[tuple[str, int]]
    teleports: list[tuple[str, int, str]]
    obs_sites: list[tuple[str, int, int]]
    idents: set[str]


@dataclass(slots=True)
class ParsedFile:
    file_id: int
    rel_path: str
    subsystem: str
    feature_name: str
    loc: int
    byte_len: int
    lexical_binding: int
    sha256: str
    defs: list[ParsedDef]
    requires: list[tuple[str, int]]
    autoloads: list[tuple[str, int]]
    declare_fns: list[tuple[str, int]]
    top_obs_sites: list[tuple[str, int, int]]


def parse_el_text(file_id: int, rel_path: str, raw: str) -> ParsedFile:
    raw_bytes = raw.encode("utf-8", errors="replace")
    byte_len = len(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()
    first_line_end = raw.find("\n")
    first_line = raw if first_line_end == -1 else raw[:first_line_end]
    lexical = 1 if _LEXICAL_RE.search(first_line) else 0
    loc = raw.count("\n") + (1 if raw and not raw.endswith("\n") else 0)

    autoload_lines: set[int] = set()
    if "###autoload" in raw:
        for idx, line_txt in enumerate(raw.splitlines(), start=1):
            if line_txt.startswith(";;;###autoload"):
                autoload_lines.add(idx + 1)

    code = _STRIP_CODE_RE.sub(_blank_preserve_lines, raw)
    nl_positions = [i for i, ch in enumerate(code) if ch == "\n"]

    def line_of(offset: int) -> int:
        return bisect.bisect_left(nl_positions, offset) + 1

    prov_m = _PROVIDE_RE.search(code)
    feature_name = prov_m.group(1) if prov_m else ""

    requires = [(m.group(1), line_of(m.start())) for m in _REQUIRE_RE.finditer(code)]
    autoloads = [(m.group(1), line_of(m.start())) for m in _AUTOLOAD_DECL_RE.finditer(code)]
    declare_fns = [(m.group(1), line_of(m.start())) for m in _DECLARE_FN_RE.finditer(code)]

    def_matches = list(_TOP_DEF_RE.finditer(code))
    defs: list[ParsedDef] = []
    top_obs_sites: list[tuple[str, int, int]] = []

    for i, dm in enumerate(def_matches):
        kind = dm.group(1)
        name = dm.group(2)
        start = dm.start()
        end = def_matches[i + 1].start() if i + 1 < len(def_matches) else len(code)
        body = code[start:end]
        ln = line_of(start)
        is_auto = 1 if (ln in autoload_lines or (ln - 1) in autoload_lines) else 0
        is_inter = 0
        if kind in ("define-minor-mode", "define-derived-mode", "define-globalized-minor-mode", "define-generic-mode"):
            is_inter = 1
        elif kind in DEF_KIND_SET_FN and _INTERACTIVE_RE.search(body[:800]):
            is_inter = 1

        if kind == "defvar-local":
            scope_kind = "buffer-local"
        elif kind in DEF_KIND_SET_CFG:
            scope_kind = "dynamic-special"
        elif lexical:
            scope_kind = "lexical"
        else:
            scope_kind = "dynamic-special"

        calls: list[tuple[str, int]] = []
        obs_sites: list[tuple[str, int, int]] = []
        blind_cc_lines: set[int] = set()
        if "condition-case" in body:
            for cm in _BLIND_CC_RE.finditer(body):
                blind_cc_lines.add(ln + body.count("\n", 0, cm.start()))

        for call_m in _CALL_RE.finditer(body):
            callee = call_m.group(1)
            if callee in SKIP_CALL_FORMS:
                continue
            call_ln = ln + body.count("\n", 0, call_m.start())
            if callee in OBS_KIND_MAP:
                obs_kind = OBS_KIND_MAP[callee]
                is_blind = 0
                if obs_kind in ("ignore_errors", "ignore_error"):
                    is_blind = 1
                elif obs_kind == "condition_case" and call_ln in blind_cc_lines:
                    is_blind = 1
                obs_sites.append((obs_kind, call_ln, is_blind))
            calls.append((callee, call_ln))

        teleports: list[tuple[str, int, str]] = []
        for tm in _TELEPORT_RE.finditer(body):
            t_ln = ln + body.count("\n", 0, tm.start())
            t_kind = "hook" if tm.group(1) == "add-hook" else ("advice" if tm.group(1) == "advice-add" else "hook")
            teleports.append((tm.group(2), t_ln, t_kind))
        for fm in _FUNCALL_SYM_RE.finditer(body):
            t_ln = ln + body.count("\n", 0, fm.start())
            teleports.append((fm.group(1), t_ln, "funcall_sym"))

        idents: set[str] = set()
        if kind in DEF_KIND_SET_FN:
            for im in _IDENT_RE.finditer(body):
                tok = im.group(1)
                if tok not in STOP_CONFIG_NAMES:
                    idents.add(tok)

        defs.append(ParsedDef(
            name=name,
            kind=kind,
            line=ln,
            is_interactive=is_inter,
            is_autoload=is_auto,
            scope_kind=scope_kind,
            calls=calls,
            teleports=teleports,
            obs_sites=obs_sites,
            idents=idents,
        ))

    return ParsedFile(
        file_id=file_id,
        rel_path=rel_path,
        subsystem=classify_subsystem(rel_path),
        feature_name=feature_name,
        loc=loc,
        byte_len=byte_len,
        lexical_binding=lexical,
        sha256=sha,
        defs=defs,
        requires=requires,
        autoloads=autoloads,
        declare_fns=declare_fns,
        top_obs_sites=top_obs_sites,
    )


# ---------------------------------------------------------------------------
# Fast Single-Pass Git History Collector
# ---------------------------------------------------------------------------

def collect_git_evolution(
    emacs_root: Path,
    rel_paths: list[str],
) -> tuple[int, dict[str, tuple[int, int]], int]:
    """Single streaming git log over lisp/ returning (head_ts, {rel: (last_ts, commits)}, matched)."""
    target_set = set(rel_paths)
    info_last: dict[str, int] = {}
    info_count: dict[str, int] = {}
    head_ts = 0

    try:
        head_out = subprocess.check_output(
            ["git", "-C", str(emacs_root), "log", "-n", "1", "--format=%ct"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).strip()
        if head_out:
            head_ts = int(head_out)
    except (OSError, subprocess.SubprocessError, ValueError):
        head_ts = int(time.time())

    try:
        proc = subprocess.Popen(
            [
                "git", "-C", str(emacs_root),
                "log", "--no-renames", "--format=__TS__%ct", "--name-only", "--", "lisp",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            errors="replace",
            bufsize=1 << 20,
        )
        cur_ts = head_ts
        assert proc.stdout is not None
        for line in proc.stdout:
            s = line.rstrip("\n")
            if not s:
                continue
            if s.startswith("__TS__"):
                try:
                    cur_ts = int(s[6:])
                except ValueError:
                    pass
                continue
            if s in target_set:
                if s not in info_last:
                    info_last[s] = cur_ts
                    info_count[s] = 1
                else:
                    info_count[s] += 1
        proc.wait(timeout=120)
    except (OSError, subprocess.SubprocessError):
        pass

    result: dict[str, tuple[int, int]] = {}
    for rel in rel_paths:
        if rel in info_last:
            result[rel] = (info_last[rel], info_count.get(rel, 1))
    return head_ts, result, len(result)


# ---------------------------------------------------------------------------
# Iterative Tarjan SCC (Zero Recursion Limit Risk)
# ---------------------------------------------------------------------------

def compute_tarjan_scc(num_nodes: int, fwd_adj: list[list[int]]) -> tuple[array, int, int, int]:
    """Compute SCC ids iteratively over 0..num_nodes-1.

    Returns (scc_id_arr, scc_count, max_scc_size, nontrivial_sccs).
    """
    indices = array("i", [-1]) * num_nodes
    lowlink = array("i", [0]) * num_nodes
    on_stack = bytearray(num_nodes)
    scc_id_arr = array("i", [-1]) * num_nodes
    tarjan_stack: list[int] = []
    call_stack: list[list[int]] = []

    index_counter = 0
    scc_count = 0
    max_scc_size = 0
    nontrivial_sccs = 0

    for start in range(1, num_nodes):
        if indices[start] != -1:
            continue
        if not fwd_adj[start]:
            indices[start] = index_counter
            lowlink[start] = index_counter
            index_counter += 1
            scc_id_arr[start] = scc_count
            scc_count += 1
            if max_scc_size < 1:
                max_scc_size = 1
            continue

        indices[start] = index_counter
        lowlink[start] = index_counter
        index_counter += 1
        tarjan_stack.append(start)
        on_stack[start] = 1
        call_stack.append([start, 0])

        while call_stack:
            frame = call_stack[-1]
            v = frame[0]
            ni = frame[1]
            nbrs = fwd_adj[v]
            if ni < len(nbrs):
                frame[1] = ni + 1
                w = nbrs[ni]
                if w <= 0 or w >= num_nodes:
                    continue
                if indices[w] == -1:
                    indices[w] = index_counter
                    lowlink[w] = index_counter
                    index_counter += 1
                    tarjan_stack.append(w)
                    on_stack[w] = 1
                    call_stack.append([w, 0])
                elif on_stack[w]:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if lowlink[v] == indices[v]:
                    size = 0
                    while True:
                        w = tarjan_stack.pop()
                        on_stack[w] = 0
                        scc_id_arr[w] = scc_count
                        size += 1
                        if w == v:
                            break
                    scc_count += 1
                    if size > max_scc_size:
                        max_scc_size = size
                    if size > 1:
                        nontrivial_sccs += 1
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]

    return scc_id_arr, scc_count, max_scc_size, nontrivial_sccs


# ---------------------------------------------------------------------------
# Unified SQL + Procedure Engine
# ---------------------------------------------------------------------------

SCHEMA_DDL = """
CREATE TABLE flp_units (
    file_id INTEGER PRIMARY KEY,
    rel_path TEXT NOT NULL UNIQUE,
    feature_name TEXT NOT NULL,
    loc INTEGER NOT NULL,
    bytes INTEGER NOT NULL,
    lexical_binding INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    subsystem TEXT NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_symbols (
    sym_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    line INTEGER NOT NULL,
    is_interactive INTEGER NOT NULL DEFAULT 0,
    is_autoload INTEGER NOT NULL DEFAULT 0,
    is_defined INTEGER NOT NULL DEFAULT 1,
    scope_kind TEXT NOT NULL,
    scc_id INTEGER NOT NULL DEFAULT -1,
    in_degree INTEGER NOT NULL DEFAULT 0,
    out_degree INTEGER NOT NULL DEFAULT 0,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_edges (
    edge_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    src_id INTEGER NOT NULL,
    dst_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    line INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_closure (
    src_id INTEGER NOT NULL,
    dst_id INTEGER NOT NULL,
    file_id INTEGER NOT NULL,
    depth INTEGER NOT NULL,
    target_flags INTEGER NOT NULL,
    scc_id INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL,
    PRIMARY KEY (src_id, dst_id)
) WITHOUT ROWID;

CREATE TABLE flp_deps (
    dep_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    dep_name TEXT NOT NULL,
    dep_kind TEXT NOT NULL,
    dep_family TEXT NOT NULL,
    line INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_processes (
    proc_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    sym_id INTEGER NOT NULL,
    process_name TEXT NOT NULL,
    process_kind TEXT NOT NULL,
    subsystem TEXT NOT NULL,
    effect_class TEXT NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_effects (
    eff_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    sym_id INTEGER NOT NULL,
    sink_name TEXT NOT NULL,
    effect_kind TEXT NOT NULL,
    line INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_integrations (
    integ_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    sym_id INTEGER NOT NULL,
    archetype TEXT NOT NULL,
    primitive_name TEXT NOT NULL,
    line INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_configs (
    cfg_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    sym_id INTEGER NOT NULL,
    config_name TEXT NOT NULL,
    config_kind TEXT NOT NULL,
    line INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_observability (
    obs_id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL,
    sym_id INTEGER NOT NULL,
    sym_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    is_blind INTEGER NOT NULL DEFAULT 0,
    line INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);

CREATE TABLE flp_evolution (
    file_id INTEGER PRIMARY KEY,
    last_touch_ts INTEGER NOT NULL,
    days_untouched REAL NOT NULL,
    commit_count INTEGER NOT NULL,
    is_stale_365d INTEGER NOT NULL,
    level TEXT NOT NULL,
    confidence REAL NOT NULL,
    freshness TEXT NOT NULL,
    origin_id TEXT NOT NULL
);
"""

INDEX_DDL = """
CREATE INDEX idx_flp_units_file ON flp_units(file_id);
CREATE INDEX idx_flp_symbols_file ON flp_symbols(file_id);
CREATE INDEX idx_flp_symbols_name ON flp_symbols(name);
CREATE INDEX idx_flp_symbols_scc ON flp_symbols(scc_id);
CREATE INDEX idx_flp_edges_file ON flp_edges(file_id);
CREATE INDEX idx_flp_edges_src ON flp_edges(src_id);
CREATE INDEX idx_flp_edges_dst ON flp_edges(dst_id);
CREATE INDEX idx_flp_closure_file ON flp_closure(file_id);
CREATE INDEX idx_flp_closure_dst ON flp_closure(dst_id);
CREATE INDEX idx_flp_deps_file ON flp_deps(file_id);
CREATE INDEX idx_flp_processes_file ON flp_processes(file_id);
CREATE INDEX idx_flp_processes_sym ON flp_processes(sym_id);
CREATE INDEX idx_flp_effects_file ON flp_effects(file_id);
CREATE INDEX idx_flp_effects_sym ON flp_effects(sym_id);
CREATE INDEX idx_flp_integrations_file ON flp_integrations(file_id);
CREATE INDEX idx_flp_configs_file ON flp_configs(file_id);
CREATE INDEX idx_flp_configs_name ON flp_configs(config_name);
CREATE INDEX idx_flp_observability_file ON flp_observability(file_id);
CREATE INDEX idx_flp_observability_sym ON flp_observability(sym_id);
CREATE INDEX idx_flp_evolution_file ON flp_evolution(file_id);
"""

_DENIED_SQLITE_ACTIONS: frozenset[int] = frozenset({
    sqlite3.SQLITE_DELETE,
    sqlite3.SQLITE_INSERT,
    sqlite3.SQLITE_UPDATE,
    sqlite3.SQLITE_DROP_TABLE,
    sqlite3.SQLITE_DROP_INDEX,
    sqlite3.SQLITE_DROP_TRIGGER,
    sqlite3.SQLITE_DROP_VIEW,
    sqlite3.SQLITE_CREATE_TABLE,
    sqlite3.SQLITE_CREATE_INDEX,
    sqlite3.SQLITE_CREATE_TRIGGER,
    sqlite3.SQLITE_CREATE_VIEW,
    sqlite3.SQLITE_CREATE_TEMP_TABLE,
    sqlite3.SQLITE_CREATE_TEMP_INDEX,
    sqlite3.SQLITE_ALTER_TABLE,
    sqlite3.SQLITE_ATTACH,
    sqlite3.SQLITE_DETACH,
    sqlite3.SQLITE_PRAGMA,
    sqlite3.SQLITE_TRANSACTION,
    sqlite3.SQLITE_SAVEPOINT,
    sqlite3.SQLITE_REINDEX,
    sqlite3.SQLITE_ANALYZE,
})


def _ro_authorizer(action: int, _arg1: Any, _arg2: Any, _dbname: Any, _source: Any) -> int:
    if action in _DENIED_SQLITE_ACTIONS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


class FlspEngine:
    """In-memory SQLite + native compact graph backing the Unified SQL + Procedure Router."""

    def __init__(self, emacs_root: Path) -> None:
        self.emacs_root = emacs_root
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("PRAGMA temp_store = MEMORY")
        self.conn.execute("PRAGMA journal_mode = OFF")
        self.conn.execute("PRAGMA synchronous = OFF")
        self.conn.execute("PRAGMA cache_size = -16384")
        self.conn.execute("PRAGMA foreign_keys = OFF")
        self.conn.executescript(SCHEMA_DDL)

        # Compact native indices for O(1) dirty-SCC & incremental patching.
        self.name_to_id: dict[str, int] = {}
        self.sym_names: list[str] = [""]
        self.sym_file = array("I", [0])
        self.sym_flags = array("B", [0])
        self.sym_scc = array("i", [-1])
        self.sym_defined = bytearray([0])
        self.fwd_adj: list[list[int]] = [[]]
        self.rev_adj: list[list[int]] = [[]]
        self.file_syms: dict[int, list[int]] = {}
        self.file_rel: dict[int, str] = {}
        self.rel_to_fid: dict[str, int] = {}
        self.known_configs: set[str] = set()
        self.head_ts = 0

        self.next_sym_id = 1
        self.next_edge_id = 1
        self.next_dep_id = 1
        self.next_proc_id = 1
        self.next_eff_id = 1
        self.next_integ_id = 1
        self.next_cfg_id = 1
        self.next_obs_id = 1

        self.closure_capped = False
        self.closure_skipped_targets = 0
        self.closure_seed_counts: dict[str, int] = {}
        self.scc_count = 0
        self.max_scc_size = 0
        self.nontrivial_sccs = 0

    def _alloc_sym(self, name: str, file_id: int, is_defined: int = 0) -> int:
        sid = self.name_to_id.get(name)
        if sid is not None:
            return sid
        sid = self.next_sym_id
        self.next_sym_id += 1
        self.name_to_id[name] = sid
        self.sym_names.append(name)
        self.sym_file.append(file_id)
        self.sym_flags.append(0)
        self.sym_scc.append(-1)
        self.sym_defined.append(is_defined)
        self.fwd_adj.append([])
        self.rev_adj.append([])
        return sid

    def build(self) -> dict[str, Any]:
        lisp_dir = self.emacs_root / "lisp"
        el_paths = sorted(p for p in lisp_dir.rglob("*.el") if p.is_file())
        rel_paths = [str(p.relative_to(self.emacs_root)) for p in el_paths]

        t0 = time.perf_counter()
        head_ts, git_map, git_matched = collect_git_evolution(self.emacs_root, rel_paths)
        self.head_ts = head_ts
        git_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        parsed_files: list[ParsedFile] = []
        total_loc = 0
        total_bytes = 0
        lexical_files = 0
        legacy_files = 0
        for fid, (path_obj, rel) in enumerate(zip(el_paths, rel_paths), start=1):
            raw = path_obj.read_text(encoding="utf-8", errors="replace")
            pf = parse_el_text(fid, rel, raw)
            parsed_files.append(pf)
            self.file_rel[fid] = rel
            self.rel_to_fid[rel] = fid
            total_loc += pf.loc
            total_bytes += pf.byte_len
            if pf.lexical_binding:
                lexical_files += 1
            else:
                legacy_files += 1
        parse_ms = (time.perf_counter() - t1) * 1000.0
        after_parse_rss, _ = read_proc_mem_mib()

        # Pass 1: Register all defined symbols and known config names.
        t2 = time.perf_counter()
        defined_sym_rows: list[tuple[Any, ...]] = []
        seen_primary_sids: set[int] = set()
        unit_rows: list[tuple[Any, ...]] = []
        evo_rows: list[tuple[Any, ...]] = []
        dep_rows: list[tuple[Any, ...]] = []
        cfg_rows: list[tuple[Any, ...]] = []
        fallback_files = 0

        for pf in parsed_files:
            fid = pf.file_id
            unit_rows.append((
                fid, pf.rel_path, pf.feature_name, pf.loc, pf.byte_len,
                pf.lexical_binding, pf.sha256, pf.subsystem,
                "L1", 1.0, "fresh", "l1",
            ))

            if pf.rel_path in git_map:
                last_ts, c_cnt = git_map[pf.rel_path]
                fresh = "fresh"
                orig = "git"
            else:
                fallback_files += 1
                try:
                    last_ts = int((self.emacs_root / pf.rel_path).stat().st_mtime)
                except OSError:
                    last_ts = head_ts
                c_cnt = 0
                fresh = "fallback_mtime"
                orig = "fs"
            days = max(0.0, (head_ts - last_ts) / 86400.0)
            evo_rows.append((
                fid, last_ts, round(days, 2), c_cnt, 1 if days > STALE_DAYS else 0,
                "L1", 0.95 if orig == "git" else 0.5, fresh, orig,
            ))

            for d_name, d_ln in pf.requires:
                dep_rows.append((
                    self.next_dep_id, fid, d_name, "require", classify_dep_family(d_name),
                    d_ln, "L1", 0.95, "fresh", "l1",
                ))
                self.next_dep_id += 1
            for d_name, d_ln in pf.autoloads:
                dep_rows.append((
                    self.next_dep_id, fid, d_name, "autoload", classify_dep_family(d_name),
                    d_ln, "L1", 0.9, "fresh", "l1",
                ))
                self.next_dep_id += 1
            for d_name, d_ln in pf.declare_fns:
                dep_rows.append((
                    self.next_dep_id, fid, d_name, "declare_function", classify_dep_family(d_name),
                    d_ln, "L1", 0.85, "fresh", "l1",
                ))
                self.next_dep_id += 1

            f_sids: list[int] = []
            seen_file_sids: set[int] = set()
            for d in pf.defs:
                sid = self.name_to_id.get(d.name)
                if sid is None:
                    sid = self._alloc_sym(d.name, fid, is_defined=1)
                else:
                    if self.sym_defined[sid] == 0:
                        self.sym_file[sid] = fid
                        self.sym_defined[sid] = 1
                if sid not in seen_file_sids and self.sym_file[sid] == fid:
                    seen_file_sids.add(sid)
                    f_sids.append(sid)
                if sid not in seen_primary_sids:
                    seen_primary_sids.add(sid)
                    defined_sym_rows.append((
                        sid, int(self.sym_file[sid]), d.name, d.kind, d.line, d.is_interactive,
                        d.is_autoload, 1, d.scope_kind, -1, 0, 0,
                        "L1", 0.9, "fresh", "l1",
                    ))
                if d.kind in DEF_KIND_SET_CFG:
                    self.known_configs.add(d.name)
                    cfg_rows.append((
                        self.next_cfg_id, fid, sid, d.name, d.kind, d.line,
                        "L1", 0.95, "fresh", "l1",
                    ))
                    self.next_cfg_id += 1
            self.file_syms[fid] = f_sids

        # Register curated primitive sinks as virtual symbol stubs (file_id=0).
        for prim in sorted(ALL_TRACKED_PRIMITIVES):
            if prim not in self.name_to_id:
                self._alloc_sym(prim, 0, is_defined=0)

        # Pass 2: Edges, effects, integrations, observability, processes, config reads.
        edge_rows: list[tuple[Any, ...]] = []
        eff_rows: list[tuple[Any, ...]] = []
        integ_rows: list[tuple[Any, ...]] = []
        obs_rows: list[tuple[Any, ...]] = []
        proc_rows: list[tuple[Any, ...]] = []

        fwd_sets: dict[int, set[int]] = {}
        proc_effect: dict[int, str] = {}
        tramp_external_callers: set[int] = set()
        sqlite_seeds: set[int] = set()
        io_seeds: set[int] = set()
        proc_seeds: set[int] = set()
        vc_tramp_procs: list[int] = []
        seen_proc_sym: set[int] = set()

        def add_call_edge(src_id: int, dst_id: int, fid: int, kind: str, line: int, conf: float) -> None:
            if src_id == dst_id:
                return
            edge_rows.append((
                self.next_edge_id, fid, src_id, dst_id, kind, line,
                "L1", conf, "fresh", "l1",
            ))
            self.next_edge_id += 1
            s = fwd_sets.get(src_id)
            if s is None:
                s = set()
                fwd_sets[src_id] = s
            if dst_id not in s:
                s.add(dst_id)
                self.fwd_adj[src_id].append(dst_id)
                self.rev_adj[dst_id].append(src_id)

        effect_rank = {
            "pure_or_local": 0,
            "buffer_or_state": 1,
            "io_fs": 2,
            "sqlite_db": 3,
            "net_remote": 4,
            "process_spawn": 5,
        }

        for pf in parsed_files:
            fid = pf.file_id
            is_tramp_file = pf.rel_path.startswith("lisp/net/tramp")
            for d in pf.defs:
                src_id = self.name_to_id[d.name]
                cur_eff = "pure_or_local"
                seen_cfg_in_fn: set[str] = set()

                for callee, ln in d.calls:
                    if callee in EFFECT_KIND_MAP:
                        ek = EFFECT_KIND_MAP[callee]
                        eff_rows.append((
                            self.next_eff_id, fid, src_id, callee, ek, ln,
                            "L1", 0.95, "fresh", "l1",
                        ))
                        self.next_eff_id += 1
                        mapped_p = ek if ek in effect_rank else ("sqlite_db" if ek == "tx_boundary" else "buffer_or_state")
                        if effect_rank.get(mapped_p, 0) > effect_rank[cur_eff]:
                            cur_eff = mapped_p

                    if callee in INTEGRATION_ARCHETYPE_MAP:
                        integ_rows.append((
                            self.next_integ_id, fid, src_id, INTEGRATION_ARCHETYPE_MAP[callee],
                            callee, ln, "L1", 0.9, "fresh", "l1",
                        ))
                        self.next_integ_id += 1

                    if callee == "getenv":
                        cfg_rows.append((
                            self.next_cfg_id, fid, src_id, "getenv", "getenv", ln,
                            "L1", 0.9, "fresh", "l1",
                        ))
                        self.next_cfg_id += 1

                    dst_id = self.name_to_id.get(callee)
                    if dst_id is not None:
                        add_call_edge(src_id, dst_id, fid, "call", ln, 0.9)
                        if callee in PROC_SINKS:
                            proc_seeds.add(dst_id)
                        if callee in IO_SINKS:
                            io_seeds.add(dst_id)
                        if callee.startswith("sqlite-"):
                            sqlite_seeds.add(dst_id)
                        if callee.startswith("tramp-") and not is_tramp_file:
                            tramp_external_callers.add(dst_id)
                    elif callee.startswith("sqlite-"):
                        dst_id = self._alloc_sym(callee, 0, is_defined=0)
                        add_call_edge(src_id, dst_id, fid, "call", ln, 0.85)
                        sqlite_seeds.add(dst_id)
                    elif callee.startswith("tramp-") and not is_tramp_file:
                        dst_id = self._alloc_sym(callee, 0, is_defined=0)
                        add_call_edge(src_id, dst_id, fid, "call", ln, 0.85)
                        tramp_external_callers.add(dst_id)

                for t_sym, ln, t_kind in d.teleports:
                    dst_id = self.name_to_id.get(t_sym)
                    if dst_id is not None:
                        add_call_edge(src_id, dst_id, fid, t_kind, ln, 0.75)

                for obs_kind, ln, is_blind in d.obs_sites:
                    obs_rows.append((
                        self.next_obs_id, fid, src_id, d.name, obs_kind, is_blind, ln,
                        "L1", 0.9, "fresh", "l1",
                    ))
                    self.next_obs_id += 1

                for ident in d.idents:
                    if ident in self.known_configs and ident not in seen_cfg_in_fn:
                        seen_cfg_in_fn.add(ident)
                        cfg_sid = self.name_to_id.get(ident)
                        if cfg_sid is not None and cfg_sid != src_id:
                            edge_rows.append((
                                self.next_edge_id, fid, src_id, cfg_sid, "config_read", d.line,
                                "L1", 0.75, "fresh", "l1",
                            ))
                            self.next_edge_id += 1

                if d.is_interactive and src_id not in seen_proc_sym:
                    seen_proc_sym.add(src_id)
                    pkind = "mode_cmd" if d.kind.startswith("define-") else "interactive_cmd"
                    proc_rows.append((
                        self.next_proc_id, fid, src_id, d.name, pkind, pf.subsystem, cur_eff,
                        "L1", 0.95, "fresh", "l1",
                    ))
                    self.next_proc_id += 1
                    proc_effect[src_id] = cur_eff
                    if (
                        pf.subsystem == "vc"
                        or pf.rel_path.startswith("lisp/vc/")
                        or pf.rel_path.startswith("lisp/net/tramp")
                        or d.name.startswith(("vc-", "tramp-"))
                    ):
                        vc_tramp_procs.append(src_id)

        # Register external virtual stubs created during Pass 2 into flp_symbols.
        ext_sym_rows: list[tuple[Any, ...]] = []
        seen_def_sids: set[int] = {r[0] for r in defined_sym_rows}
        for sid in range(1, self.next_sym_id):
            if sid not in seen_def_sids:
                ext_sym_rows.append((
                    sid, 0, self.sym_names[sid], "external_subr", 0, 0, 0, 0,
                    "primitive", -1, 0, 0,
                    "L1", 0.9, "fresh", "l1",
                ))

        # Free edge set scratch right after adjacency arrays are built.
        fwd_sets.clear()

        # Compute iterative Tarjan SCC over real call-graph adjacency.
        t3 = time.perf_counter()
        self.sym_scc, self.scc_count, self.max_scc_size, self.nontrivial_sccs = compute_tarjan_scc(
            self.next_sym_id, self.fwd_adj,
        )

        # Compute exact reverse-reachability closures + bounded vc/tramp forward closure.
        closure_map: dict[tuple[int, int], tuple[int, int]] = {}  # (src, dst) -> (min_depth, flags)

        def record_closure(src_id: int, dst_id: int, depth: int, flag: int) -> bool:
            key = (src_id, dst_id)
            prev = closure_map.get(key)
            if prev is None:
                if len(closure_map) >= MAX_CLOSURE_ROWS:
                    self.closure_capped = True
                    return False
                closure_map[key] = (depth, flag)
                return True
            nd = depth if depth < prev[0] else prev[0]
            nf = prev[1] | flag
            if nd != prev[0] or nf != prev[1]:
                closure_map[key] = (nd, nf)
            return True

        def reverse_bfs_seed(dst_id: int, flag: int) -> None:
            self.sym_flags[dst_id] |= flag
            visited: set[int] = {dst_id}
            q: deque[tuple[int, int]] = deque([(dst_id, 0)])
            while q:
                cur, d = q.popleft()
                nd = d + 1
                for caller in self.rev_adj[cur]:
                    if caller in visited:
                        continue
                    visited.add(caller)
                    if not record_closure(caller, dst_id, nd, flag):
                        self.closure_skipped_targets += 1
                        return
                    q.append((caller, nd))

        for dst_id in sorted(proc_seeds):
            reverse_bfs_seed(dst_id, FLAG_PROC_SINK)
        for dst_id in sorted(io_seeds):
            reverse_bfs_seed(dst_id, FLAG_IO_SINK)
        for dst_id in sorted(sqlite_seeds):
            reverse_bfs_seed(dst_id, FLAG_LIB_SQLITE)

        # Keep exact reverse BFS for top cross-file tramp boundary symbols,
        # plus one multi-source sweep so zero tramp-reaching callers are missed.
        tramp_sorted = sorted(
            tramp_external_callers,
            key=lambda sid: len(self.rev_adj[sid]),
            reverse=True,
        )
        for dst_id in tramp_sorted[:MAX_TRAMP_EXACT_SEEDS]:
            reverse_bfs_seed(dst_id, FLAG_LIB_TRAMP)
        if len(tramp_sorted) > MAX_TRAMP_EXACT_SEEDS:
            multi_visited: set[int] = set()
            mq: deque[tuple[int, int, int]] = deque()
            for dst_id in tramp_sorted[MAX_TRAMP_EXACT_SEEDS:]:
                self.sym_flags[dst_id] |= FLAG_LIB_TRAMP
                multi_visited.add(dst_id)
                mq.append((dst_id, dst_id, 0))
            while mq:
                cur, seed_id, d = mq.popleft()
                nd = d + 1
                for caller in self.rev_adj[cur]:
                    if caller in multi_visited:
                        continue
                    multi_visited.add(caller)
                    if not record_closure(caller, seed_id, nd, FLAG_LIB_TRAMP):
                        self.closure_skipped_targets += 1
                        break
                    mq.append((caller, seed_id, nd))

        # Bounded forward BFS from vc/tramp interactive processes for flat Q2 config joins.
        for proc_sid in vc_tramp_procs:
            self.sym_flags[proc_sid] |= FLAG_PROC_FWD
            visited_f: set[int] = {proc_sid}
            qf: deque[tuple[int, int]] = deque([(proc_sid, 0)])
            while qf:
                cur, d = qf.popleft()
                if d >= MAX_FWD_DEPTH:
                    continue
                nd = d + 1
                for callee in self.fwd_adj[cur]:
                    if callee in visited_f:
                        continue
                    visited_f.add(callee)
                    if not record_closure(proc_sid, callee, nd, FLAG_PROC_FWD):
                        break
                    qf.append((callee, nd))

        self.closure_seed_counts = {
            "proc_sinks": len(proc_seeds),
            "io_sinks": len(io_seeds),
            "sqlite_seeds": len(sqlite_seeds),
            "tramp_boundary_seeds": len(tramp_sorted),
            "vc_tramp_procs_fwd": len(vc_tramp_procs),
        }
        scc_closure_ms = (time.perf_counter() - t3) * 1000.0

        # Patch in_degree, out_degree, scc_id onto symbol rows before bulk insert.
        patched_sym_rows: list[tuple[Any, ...]] = []
        for r in defined_sym_rows:
            sid = r[0]
            patched_sym_rows.append((
                sid, r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8],
                int(self.sym_scc[sid]), len(self.rev_adj[sid]), len(self.fwd_adj[sid]),
                r[12], r[13], r[14], r[15],
            ))
        for r in ext_sym_rows:
            sid = r[0]
            patched_sym_rows.append((
                sid, r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8],
                int(self.sym_scc[sid]), len(self.rev_adj[sid]), len(self.fwd_adj[sid]),
                r[12], r[13], r[14], r[15],
            ))

        closure_rows = [
            (
                src_id, dst_id, int(self.sym_file[src_id]), depth, flags,
                int(self.sym_scc[src_id]), "L1", 0.9, "fresh", "l1",
            )
            for (src_id, dst_id), (depth, flags) in closure_map.items()
        ]
        closure_map.clear()

        # Bulk insert all 11 tables.
        t4 = time.perf_counter()
        cur = self.conn.cursor()
        cur.executemany("INSERT INTO flp_units VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", unit_rows)
        cur.executemany("INSERT INTO flp_evolution VALUES (?,?,?,?,?,?,?,?,?)", evo_rows)
        cur.executemany("INSERT INTO flp_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", patched_sym_rows)
        cur.executemany("INSERT INTO flp_edges VALUES (?,?,?,?,?,?,?,?,?,?)", edge_rows)
        cur.executemany("INSERT INTO flp_closure VALUES (?,?,?,?,?,?,?,?,?,?)", closure_rows)
        cur.executemany("INSERT INTO flp_deps VALUES (?,?,?,?,?,?,?,?,?,?)", dep_rows)
        cur.executemany("INSERT INTO flp_processes VALUES (?,?,?,?,?,?,?,?,?,?,?)", proc_rows)
        cur.executemany("INSERT INTO flp_effects VALUES (?,?,?,?,?,?,?,?,?,?)", eff_rows)
        cur.executemany("INSERT INTO flp_integrations VALUES (?,?,?,?,?,?,?,?,?,?)", integ_rows)
        cur.executemany("INSERT INTO flp_configs VALUES (?,?,?,?,?,?,?,?,?,?)", cfg_rows)
        cur.executemany("INSERT INTO flp_observability VALUES (?,?,?,?,?,?,?,?,?,?,?)", obs_rows)
        self.conn.commit()
        insert_ms = (time.perf_counter() - t4) * 1000.0

        t5 = time.perf_counter()
        self.conn.executescript(INDEX_DDL)
        self.conn.commit()
        index_ms = (time.perf_counter() - t5) * 1000.0

        total_build_ms = (time.perf_counter() - t0) * 1000.0
        after_db_rss, _ = read_proc_mem_mib()

        # Drop transient build lists before measuring settled RSS.
        del parsed_files, defined_sym_rows, ext_sym_rows, patched_sym_rows
        del unit_rows, evo_rows, edge_rows, closure_rows, dep_rows, proc_rows
        del eff_rows, integ_rows, cfg_rows, obs_rows
        gc.collect()
        settled_rss, peak_hwm = read_proc_mem_mib()

        page_count = int(self.conn.execute("PRAGMA page_count").fetchone()[0])
        page_size = int(self.conn.execute("PRAGMA page_size").fetchone()[0])
        sqlite_bytes = page_count * page_size

        return {
            "corpus": {
                "el_files": len(el_paths),
                "total_loc": total_loc,
                "total_bytes": total_bytes,
                "lexical_files": lexical_files,
                "legacy_files": legacy_files,
                "git_matched_files": git_matched,
                "fallback_mtime_files": fallback_files,
                "git_head_ts": head_ts,
            },
            "build_timing_ms": {
                "git_log_ms": round(git_ms, 2),
                "parse_ms": round(parse_ms, 2),
                "scc_and_closure_ms": round(scc_closure_ms, 2),
                "sqlite_insert_ms": round(insert_ms, 2),
                "index_create_ms": round(index_ms, 2),
                "total_build_ms": round(total_build_ms, 2),
            },
            "memory_snapshot": {
                "after_parse_rss_mib": round(after_parse_rss, 2),
                "after_db_load_rss_mib": round(after_db_rss, 2),
                "settled_rss_mib": round(settled_rss, 2),
                "peak_hwm_mib": round(peak_hwm, 2),
                "sqlite_page_bytes": sqlite_bytes,
                "sqlite_size_mib": round(sqlite_bytes / (1024.0 * 1024.0), 2),
            },
        }

    # -----------------------------------------------------------------------
    # Schema Audit
    # -----------------------------------------------------------------------

    def audit_schema(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        missing: list[str] = []
        existing_tables = {
            r[0] for r in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        existing_indexes = {
            r[0] for r in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        all_fid = True
        all_idx = True
        all_prov = True

        for tbl in REQUIRED_TABLES:
            if tbl not in existing_tables:
                missing.append(f"missing_table:{tbl}")
                all_fid = False
                all_idx = False
                all_prov = False
                continue
            counts[tbl] = int(self.conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            cols = {r[1] for r in self.conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if "file_id" not in cols:
                all_fid = False
                missing.append(f"missing_file_id:{tbl}")
            if not {"level", "confidence", "freshness"}.issubset(cols):
                all_prov = False
                missing.append(f"missing_provenance:{tbl}")
            expected_idx = f"idx_{tbl}_file"
            if expected_idx not in existing_indexes:
                all_idx = False
                missing.append(f"missing_index:{expected_idx}")

        return {
            "table_count": len(counts),
            "tables": counts,
            "all_tables_have_file_id": all_fid,
            "all_tables_have_file_index": all_idx,
            "all_tables_have_provenance_cols": all_prov,
            "missing_checks": missing,
        }

    # -----------------------------------------------------------------------
    # Read-Only SQL Endpoint + Procedure Router
    # -----------------------------------------------------------------------

    def query_sql(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> dict[str, Any]:
        stripped = _SQL_COMMENT_STR_RE.sub(" ", sql).strip()
        if not stripped:
            raise PermissionError("Empty SQL statement rejected")
        # Disallow stacked statements (allow one optional trailing semicolon).
        semi_trimmed = stripped[:-1].strip() if stripped.endswith(";") else stripped
        if ";" in semi_trimmed:
            raise PermissionError("Stacked multi-statement SQL rejected on RO endpoint")
        first_tok = semi_trimmed.split(None, 1)[0].upper()
        if first_tok not in ("SELECT", "WITH", "EXPLAIN", "VALUES"):
            raise PermissionError(f"RO SQL endpoint rejects statement starting with '{first_tok}'")
        forbidden = _SQL_FORBIDDEN_RE.search(semi_trimmed)
        if forbidden:
            raise PermissionError(f"RO SQL endpoint rejects forbidden keyword '{forbidden.group(0)}'")

        t0 = time.perf_counter()
        self.conn.set_authorizer(_ro_authorizer)
        try:
            cur = self.conn.execute(sql, params)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description] if cur.description else []
        except sqlite3.DatabaseError as exc:
            msg = str(exc)
            if "not authorized" in msg.lower():
                raise PermissionError(f"SQLite authorizer denied mutating SQL: {msg}") from exc
            raise
        finally:
            self.conn.set_authorizer(None)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "ok": True,
            "kind": "sql",
            "elapsed_ms": round(elapsed_ms, 4),
            "columns": cols,
            "row_count": len(rows),
            "rows": rows,
        }

    def route(self, stmt: str) -> dict[str, Any]:
        m = _CALL_PROC_RE.match(stmt)
        if not m:
            return self.query_sql(stmt)

        module = m.group(1).lower()
        proc = m.group(2).lower()
        raw_args = m.group(3).strip()
        target = f"{module}.{proc}"
        t0 = time.perf_counter()

        if module == "flsp":
            if proc == "audit_dead_stale":
                res = self._proc_audit_dead_stale()
            elif proc == "trace_teleport":
                res = self.query_sql(
                    "SELECT kind, COUNT(*) AS cnt FROM flp_edges "
                    "WHERE kind IN ('hook','advice','funcall_sym') GROUP BY kind ORDER BY cnt DESC"
                )["rows"]
            elif proc == "unwind_dep":
                dep_arg = raw_args.strip().strip("'\"") or "tramp"
                res = self.query_sql(
                    "SELECT p.process_name, u.rel_path, d.dep_name, d.dep_kind "
                    "FROM flp_deps d JOIN flp_units u ON u.file_id = d.file_id "
                    "LEFT JOIN flp_processes p ON p.file_id = d.file_id "
                    "WHERE d.dep_family = ? LIMIT 50",
                    (dep_arg,),
                )["rows"]
            elif proc == "explain_latency":
                res = self.query_sql(
                    "SELECT u.rel_path, s.name, c.depth "
                    "FROM flp_closure c "
                    "JOIN flp_symbols s ON s.sym_id = c.src_id "
                    "JOIN flp_symbols dst ON dst.sym_id = c.dst_id "
                    "JOIN flp_units u ON u.file_id = s.file_id "
                    "WHERE dst.name = 'call-process' AND s.is_interactive = 1 "
                    "ORDER BY c.depth, s.name LIMIT 50"
                )["rows"]
            elif proc == "solve_partitions":
                res = self.query_sql(
                    "SELECT subsystem, COUNT(*) AS files, SUM(loc) AS loc "
                    "FROM flp_units GROUP BY subsystem ORDER BY loc DESC LIMIT 20"
                )["rows"]
            else:
                raise ValueError(f"Unknown procedure: {target}")
        elif module == "frepl":
            if proc == "explain_dump":
                res = {
                    "table_rows": self.audit_schema()["tables"],
                    "estimated_dump_bytes": int(
                        self.conn.execute("PRAGMA page_count").fetchone()[0]
                        * self.conn.execute("PRAGMA page_size").fetchone()[0]
                    ),
                    "auto_degrade_tier": "raw_bounded",
                }
            elif proc in ("fork", "rollback", "snapshot", "compare", "mock_auto"):
                res = {"status": "stub_router_ok", "procedure": target, "args": raw_args}
            else:
                raise ValueError(f"Unknown procedure: {target}")
        elif module == "frefactor":
            if proc == "plan_rename":
                sym = raw_args.strip().strip("'\"") or "call-process"
                res = self.query_sql(
                    "SELECT s.name, u.rel_path, s.scope_kind, s.in_degree, s.out_degree "
                    "FROM flp_symbols s LEFT JOIN flp_units u ON u.file_id = s.file_id "
                    "WHERE s.name = ?",
                    (sym,),
                )["rows"]
            elif proc in ("apply", "rollback", "invalidate_file"):
                res = {"status": "use_typed_method", "procedure": target}
            else:
                raise ValueError(f"Unknown procedure: {target}")
        else:
            raise ValueError(f"Unknown procedure module: {target}")

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "ok": True,
            "kind": "procedure",
            "target": target,
            "elapsed_ms": round(elapsed_ms, 4),
            "result": res,
        }

    def _proc_audit_dead_stale(self) -> dict[str, Any]:
        sql = """
        SELECT
            SUM(CASE WHEN e.days_untouched > 365 AND s.is_interactive = 0
                      AND s.is_autoload = 0 AND s.in_degree = 0 THEN 1 ELSE 0 END) AS dead_stale,
            SUM(CASE WHEN e.days_untouched > 365 AND s.in_degree > 0 THEN 1 ELSE 0 END) AS stable_core,
            SUM(CASE WHEN e.days_untouched <= 365 THEN 1 ELSE 0 END) AS active_le_365,
            SUM(CASE WHEN e.days_untouched > 365 AND s.in_degree = 0
                      AND (s.is_interactive = 1 OR s.is_autoload = 1) THEN 1 ELSE 0 END) AS entry_gt_365
        FROM flp_symbols s
        JOIN flp_evolution e ON e.file_id = s.file_id
        WHERE s.is_defined = 1
          AND s.kind IN ('defun', 'defsubst', 'cl-defun', 'cl-defsubst')
        """
        row = self.query_sql(sql)["rows"][0]
        return {
            "dead_stale_candidates": int(row[0] or 0),
            "stable_core_gt_365d": int(row[1] or 0),
            "active_le_365d": int(row[2] or 0),
            "interactive_or_autoload_gt_365d": int(row[3] or 0),
        }

    # -----------------------------------------------------------------------
    # Incremental Single-File Invalidation + Dirty-SCC Closure Patch (Q6)
    # -----------------------------------------------------------------------

    def invalidate_file(self, file_id: int, new_raw: str) -> dict[str, Any]:
        """Delete old rows for file_id via indexed DELETE, reparse, reinsert,
        patch dirty-SCC closure, and propagate freshness='stale' to callers."""
        t_start = time.perf_counter()

        rel_path = self.file_rel[file_id]
        old_sids = list(self.file_syms.get(file_id, []))
        old_sid_set = set(old_sids)

        # Collect callers in other files referencing old symbols in this file.
        caller_sids: set[int] = set()
        caller_file_ids: set[int] = set()
        dirty_sccs: set[int] = set()
        for sid in old_sids:
            if self.sym_scc[sid] >= 0:
                dirty_sccs.add(int(self.sym_scc[sid]))
            for caller in self.rev_adj[sid]:
                if caller not in old_sid_set:
                    caller_sids.add(caller)
                    cf = int(self.sym_file[caller])
                    if cf > 0 and cf != file_id:
                        caller_file_ids.add(cf)

        # Step 1: Indexed delete across all 11 tables for this file_id.
        t_del = time.perf_counter()
        cur = self.conn.cursor()
        evo_row = cur.execute(
            "SELECT last_touch_ts, days_untouched, commit_count, is_stale_365d, confidence, freshness, origin_id "
            "FROM flp_evolution WHERE file_id = ?",
            (file_id,),
        ).fetchone()
        for tbl in REQUIRED_TABLES:
            cur.execute(f"DELETE FROM {tbl} WHERE file_id = ?", (file_id,))
        del_ms = (time.perf_counter() - t_del) * 1000.0

        # Step 2: Reparse single file from memory.
        t_parse = time.perf_counter()
        pf = parse_el_text(file_id, rel_path, new_raw)
        reparse_ms = (time.perf_counter() - t_parse) * 1000.0

        # Detach old outgoing edges from rev_adj of targets.
        for sid in old_sids:
            for dst in self.fwd_adj[sid]:
                rl = self.rev_adj[dst]
                try:
                    rl.remove(sid)
                except ValueError:
                    pass
            self.fwd_adj[sid].clear()

        # Step 3: Re-insert single file rows.
        t_ins = time.perf_counter()
        cur.execute(
            "INSERT INTO flp_units VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                file_id, pf.rel_path, pf.feature_name, pf.loc, pf.byte_len,
                pf.lexical_binding, pf.sha256, pf.subsystem,
                "L1", 1.0, "fresh", "inc",
            ),
        )
        if evo_row is not None:
            cur.execute(
                "INSERT INTO flp_evolution VALUES (?,?,?,?,?,?,?,?,?)",
                (file_id, evo_row[0], evo_row[1], evo_row[2], evo_row[3], "L1", evo_row[4], evo_row[5], evo_row[6]),
            )

        new_sids: list[int] = []
        def_sids: list[int] = []
        new_sid_set: set[int] = set()
        new_sym_rows: list[tuple[Any, ...]] = []
        for d in pf.defs:
            sid = self.name_to_id.get(d.name)
            owns_row = False
            if sid is None:
                sid = self._alloc_sym(d.name, file_id, is_defined=1)
                cur_scc = -1
                owns_row = True
            elif self.sym_file[sid] == 0:
                cur.execute("DELETE FROM flp_symbols WHERE sym_id = ? AND file_id = 0", (sid,))
                self.sym_file[sid] = file_id
                self.sym_defined[sid] = 1
                cur_scc = int(self.sym_scc[sid])
                owns_row = True
            elif self.sym_file[sid] == file_id:
                cur_scc = int(self.sym_scc[sid])
                owns_row = True
            else:
                cur_scc = int(self.sym_scc[sid])
            def_sids.append(sid)
            if owns_row and sid not in new_sid_set:
                new_sids.append(sid)
                new_sid_set.add(sid)
                new_sym_rows.append((
                    sid, file_id, d.name, d.kind, d.line, d.is_interactive,
                    d.is_autoload, 1, d.scope_kind, cur_scc, len(self.rev_adj[sid]), 0,
                    "L1", 0.9, "fresh", "inc",
                ))
            if d.kind in DEF_KIND_SET_CFG:
                self.known_configs.add(d.name)
                cur.execute(
                    "INSERT INTO flp_configs VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (self.next_cfg_id, file_id, sid, d.name, d.kind, d.line, "L1", 0.95, "fresh", "inc"),
                )
                self.next_cfg_id += 1

        # Preserve removed symbols as virtual file_id=0 stubs if external callers still point at them,
        # or purge orphan synthetic symbols cleanly.
        for sid in old_sids:
            if sid in new_sid_set:
                continue
            if self.rev_adj[sid]:
                self.sym_file[sid] = 0
                self.sym_defined[sid] = 0
                cur.execute(
                    "INSERT INTO flp_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        sid, 0, self.sym_names[sid], "external_ref", 0, 0, 0, 0,
                        "unknown", int(self.sym_scc[sid]), len(self.rev_adj[sid]), 0,
                        "L1", 0.5, "stale", "inc",
                    ),
                )
            else:
                name = self.sym_names[sid]
                if self.name_to_id.get(name) == sid:
                    del self.name_to_id[name]
                self.sym_file[sid] = 0
                self.sym_defined[sid] = 0

        self.file_syms[file_id] = new_sids

        for d_name, d_ln in pf.requires:
            cur.execute(
                "INSERT INTO flp_deps VALUES (?,?,?,?,?,?,?,?,?,?)",
                (self.next_dep_id, file_id, d_name, "require", classify_dep_family(d_name), d_ln, "L1", 0.95, "fresh", "inc"),
            )
            self.next_dep_id += 1
        for d_name, d_ln in pf.autoloads:
            cur.execute(
                "INSERT INTO flp_deps VALUES (?,?,?,?,?,?,?,?,?,?)",
                (self.next_dep_id, file_id, d_name, "autoload", classify_dep_family(d_name), d_ln, "L1", 0.9, "fresh", "inc"),
            )
            self.next_dep_id += 1
        for d_name, d_ln in pf.declare_fns:
            cur.execute(
                "INSERT INTO flp_deps VALUES (?,?,?,?,?,?,?,?,?,?)",
                (self.next_dep_id, file_id, d_name, "declare_function", classify_dep_family(d_name), d_ln, "L1", 0.85, "fresh", "inc"),
            )
            self.next_dep_id += 1

        effect_rank = {"pure_or_local": 0, "buffer_or_state": 1, "io_fs": 2, "sqlite_db": 3, "net_remote": 4, "process_spawn": 5}
        edge_rows: list[tuple[Any, ...]] = []
        touched_dsts: set[int] = set()
        seen_proc_sid: set[int] = set()
        for d, src_id in zip(pf.defs, def_sids):
            cur_eff = "pure_or_local"
            seen_dst: set[int] = set()
            for callee, ln in d.calls:
                if callee in EFFECT_KIND_MAP:
                    ek = EFFECT_KIND_MAP[callee]
                    cur.execute(
                        "INSERT INTO flp_effects VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (self.next_eff_id, file_id, src_id, callee, ek, ln, "L1", 0.95, "fresh", "inc"),
                    )
                    self.next_eff_id += 1
                    mp = ek if ek in effect_rank else ("sqlite_db" if ek == "tx_boundary" else "buffer_or_state")
                    if effect_rank.get(mp, 0) > effect_rank[cur_eff]:
                        cur_eff = mp
                if callee in INTEGRATION_ARCHETYPE_MAP:
                    cur.execute(
                        "INSERT INTO flp_integrations VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (self.next_integ_id, file_id, src_id, INTEGRATION_ARCHETYPE_MAP[callee], callee, ln, "L1", 0.9, "fresh", "inc"),
                    )
                    self.next_integ_id += 1
                dst_id = self.name_to_id.get(callee)
                if dst_id is not None and dst_id != src_id:
                    edge_rows.append((self.next_edge_id, file_id, src_id, dst_id, "call", ln, "L1", 0.9, "fresh", "inc"))
                    self.next_edge_id += 1
                    if dst_id not in seen_dst:
                        seen_dst.add(dst_id)
                        self.fwd_adj[src_id].append(dst_id)
                        self.rev_adj[dst_id].append(src_id)
                        touched_dsts.add(dst_id)

            for t_sym, ln, t_kind in d.teleports:
                dst_id = self.name_to_id.get(t_sym)
                if dst_id is not None and dst_id != src_id:
                    edge_rows.append((self.next_edge_id, file_id, src_id, dst_id, t_kind, ln, "L1", 0.75, "fresh", "inc"))
                    self.next_edge_id += 1
                    if dst_id not in seen_dst:
                        seen_dst.add(dst_id)
                        self.fwd_adj[src_id].append(dst_id)
                        self.rev_adj[dst_id].append(src_id)
                        touched_dsts.add(dst_id)

            for obs_kind, ln, is_blind in d.obs_sites:
                cur.execute(
                    "INSERT INTO flp_observability VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (self.next_obs_id, file_id, src_id, d.name, obs_kind, is_blind, ln, "L1", 0.9, "fresh", "inc"),
                )
                self.next_obs_id += 1

            for ident in d.idents:
                if ident in self.known_configs:
                    cfg_sid = self.name_to_id.get(ident)
                    if cfg_sid is not None and cfg_sid != src_id:
                        edge_rows.append((self.next_edge_id, file_id, src_id, cfg_sid, "config_read", d.line, "L1", 0.75, "fresh", "inc"))
                        self.next_edge_id += 1

            if d.is_interactive and src_id not in seen_proc_sid:
                seen_proc_sid.add(src_id)
                pkind = "mode_cmd" if d.kind.startswith("define-") else "interactive_cmd"
                cur.execute(
                    "INSERT INTO flp_processes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (self.next_proc_id, file_id, src_id, d.name, pkind, pf.subsystem, cur_eff, "L1", 0.95, "fresh", "inc"),
                )
                self.next_proc_id += 1

        patched_new_syms = [
            (
                r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8],
                r[9], len(self.rev_adj[r[0]]), len(self.fwd_adj[r[0]]),
                r[12], r[13], r[14], r[15],
            )
            for r in new_sym_rows
        ]
        cur.executemany("INSERT INTO flp_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", patched_new_syms)
        if edge_rows:
            cur.executemany("INSERT INTO flp_edges VALUES (?,?,?,?,?,?,?,?,?,?)", edge_rows)
        if touched_dsts:
            cur.executemany(
                "UPDATE flp_symbols SET in_degree = ? WHERE sym_id = ?",
                [(len(self.rev_adj[dst]), dst) for dst in touched_dsts],
            )
        ins_ms = (time.perf_counter() - t_ins) * 1000.0

        # Step 4: Dirty-SCC closure patch for new_sids (direct targets + inherited closure rows).
        t_patch = time.perf_counter()
        new_closure_rows: list[tuple[Any, ...]] = []
        seen_pairs: set[tuple[int, int]] = set()
        for src_id in new_sids:
            callees = self.fwd_adj[src_id]
            if not callees:
                continue
            for dst in callees:
                df = int(self.sym_flags[dst])
                if df & (FLAG_IO_SINK | FLAG_PROC_SINK | FLAG_LIB_TRAMP | FLAG_LIB_SQLITE):
                    key = (src_id, dst)
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        new_closure_rows.append((
                            src_id, dst, file_id, 1, df & 15, int(self.sym_scc[src_id]),
                            "L1", 0.9, "fresh", "inc",
                        ))
            for chunk_start in range(0, len(callees), 900):
                chunk = callees[chunk_start:chunk_start + 900]
                placeholders = ",".join("?" for _ in chunk)
                inherited = cur.execute(
                    f"SELECT dst_id, MIN(depth) + 1, target_flags FROM flp_closure "
                    f"WHERE src_id IN ({placeholders}) AND (target_flags & 15) != 0 "
                    f"GROUP BY dst_id",
                    chunk,
                ).fetchall()
                for dst_id, nd, tf in inherited:
                    key = (src_id, int(dst_id))
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        new_closure_rows.append((
                            src_id, int(dst_id), file_id, int(nd), int(tf), int(self.sym_scc[src_id]),
                            "L1", 0.9, "fresh", "inc",
                        ))
        if new_closure_rows:
            cur.executemany(
                "INSERT OR REPLACE INTO flp_closure VALUES (?,?,?,?,?,?,?,?,?,?)",
                new_closure_rows,
            )
        patch_ms = (time.perf_counter() - t_patch) * 1000.0

        # Step 5: Propagate freshness='stale' to dependent external caller files.
        t_stale = time.perf_counter()
        stale_rows_marked = 0
        if caller_file_ids:
            cf_list = sorted(caller_file_ids)[:MAX_DIRTY_CALLERS]
            ph = ",".join("?" for _ in cf_list)
            cur.execute(f"UPDATE flp_units SET freshness = 'stale' WHERE file_id IN ({ph})", cf_list)
            stale_rows_marked += cur.rowcount if cur.rowcount > 0 else 0
            cur.execute(f"UPDATE flp_symbols SET freshness = 'stale' WHERE file_id IN ({ph})", cf_list)
            stale_rows_marked += cur.rowcount if cur.rowcount > 0 else 0
            cur.execute(f"UPDATE flp_closure SET freshness = 'stale' WHERE file_id IN ({ph})", cf_list)
            stale_rows_marked += cur.rowcount if cur.rowcount > 0 else 0
        self.conn.commit()
        stale_ms = (time.perf_counter() - t_stale) * 1000.0

        total_ms = (time.perf_counter() - t_start) * 1000.0
        return {
            "indexed_delete_ms": round(del_ms, 4),
            "reparse_ms": round(reparse_ms, 4),
            "reinsert_ms": round(ins_ms, 4),
            "dirty_scc_patch_ms": round(patch_ms, 4),
            "stale_mark_ms": round(stale_ms, 4),
            "indexed_total_ms": round(total_ms, 4),
            "dirty_scc_count": len(dirty_sccs),
            "dirty_sym_count": len(old_sids) + len(caller_sids),
            "closure_rows_patched": len(new_closure_rows),
            "stale_files_marked": len(caller_file_ids),
            "stale_rows_marked": stale_rows_marked,
            "caller_file_ids": sorted(caller_file_ids),
        }

    def clear_stale_files(self, file_ids: list[int]) -> None:
        if not file_ids:
            return
        ph = ",".join("?" for _ in file_ids)
        cur = self.conn.cursor()
        cur.execute(f"UPDATE flp_units SET freshness = 'fresh' WHERE file_id IN ({ph})", file_ids)
        cur.execute(f"UPDATE flp_symbols SET freshness = 'fresh' WHERE file_id IN ({ph})", file_ids)
        cur.execute(f"UPDATE flp_closure SET freshness = 'fresh' WHERE file_id IN ({ph})", file_ids)
        self.conn.commit()


# ---------------------------------------------------------------------------
# Benchmark Suite (Q1..Q6) + Mandatory --planted-bad Negative Controls
# ---------------------------------------------------------------------------

def bench_query(engine: FlspEngine, sql: str, runs: int = 5) -> dict[str, Any]:
    first = engine.query_sql(sql)
    samples = [first["elapsed_ms"]]
    for _ in range(runs - 1):
        samples.append(engine.query_sql(sql)["elapsed_ms"])
    return {
        "elapsed_ms": first["elapsed_ms"],
        "p50_ms": percentile_ms(samples, 50.0),
        "p95_ms": percentile_ms(samples, 95.0),
        "row_count": first["row_count"],
        "sample": [list(r) for r in first["rows"][:5]],
    }


def run_queries(engine: FlspEngine) -> dict[str, Any]:
    # Q1: Unwind call-process -> reachable interactive commands via flp_closure (no WITH RECURSIVE).
    q1_sql = """
        SELECT DISTINCT s.name, u.rel_path, c.depth
        FROM flp_closure c
        JOIN flp_symbols s ON s.sym_id = c.src_id
        JOIN flp_symbols dst ON dst.sym_id = c.dst_id
        JOIN flp_units u ON u.file_id = s.file_id
        WHERE dst.name = 'call-process' AND s.is_interactive = 1
        ORDER BY c.depth, s.name
    """
    q1 = bench_query(engine, q1_sql)

    # Q2: All defcustom/defvar configs read by vc or tramp processes (flat UNION via flp_closure).
    q2_sql = """
        SELECT DISTINCT cfg.name AS config_name, cfg.kind AS config_kind,
               p.process_name, u.rel_path
        FROM flp_processes p
        JOIN flp_units u ON u.file_id = p.file_id
        JOIN flp_edges e ON e.src_id = p.sym_id AND e.kind = 'config_read'
        JOIN flp_symbols cfg ON cfg.sym_id = e.dst_id
        WHERE u.subsystem = 'vc' OR u.rel_path LIKE 'lisp/net/tramp%'
           OR p.process_name LIKE 'vc-%' OR p.process_name LIKE 'tramp-%'
        UNION
        SELECT DISTINCT cfg.name AS config_name, cfg.kind AS config_kind,
               p.process_name, u.rel_path
        FROM flp_processes p
        JOIN flp_units u ON u.file_id = p.file_id
        JOIN flp_closure c ON c.src_id = p.sym_id AND (c.target_flags & 16) != 0
        JOIN flp_edges e ON e.src_id = c.dst_id AND e.kind = 'config_read'
        JOIN flp_symbols cfg ON cfg.sym_id = e.dst_id
        WHERE u.subsystem = 'vc' OR u.rel_path LIKE 'lisp/net/tramp%'
           OR p.process_name LIKE 'vc-%' OR p.process_name LIKE 'tramp-%'
        ORDER BY config_name, process_name
    """
    q2 = bench_query(engine, q2_sql)

    # Q3: All "blind" ignore-errors sites inside I/O-reaching functions.
    q3_sql = """
        SELECT o.sym_name, u.rel_path, o.line, dst.name AS io_sink, MIN(c.depth) AS min_hops
        FROM flp_observability o
        JOIN flp_closure c ON c.src_id = o.sym_id
        JOIN flp_symbols dst ON dst.sym_id = c.dst_id
        JOIN flp_units u ON u.file_id = o.file_id
        WHERE o.kind = 'ignore_errors' AND o.is_blind = 1
          AND (c.target_flags & 3) != 0
        GROUP BY o.obs_id
        ORDER BY min_hops, u.rel_path, o.line
    """
    q3 = bench_query(engine, q3_sql)

    # Q4: Dead & stale (> 365d untouched, 0 inbound, non-interactive, non-autoload)
    #     vs. stable core (> 365d untouched WITH inbound callers).
    q4_agg_sql = """
        SELECT
            SUM(CASE WHEN e.days_untouched > 365 AND s.is_interactive = 0
                      AND s.is_autoload = 0 AND s.in_degree = 0 THEN 1 ELSE 0 END) AS dead_stale,
            SUM(CASE WHEN e.days_untouched > 365 AND s.in_degree > 0 THEN 1 ELSE 0 END) AS stable_core,
            SUM(CASE WHEN e.days_untouched <= 365 THEN 1 ELSE 0 END) AS active_le_365,
            SUM(CASE WHEN e.days_untouched > 365 AND s.in_degree = 0
                      AND (s.is_interactive = 1 OR s.is_autoload = 1) THEN 1 ELSE 0 END) AS entry_gt_365
        FROM flp_symbols s
        JOIN flp_evolution e ON e.file_id = s.file_id
        WHERE s.is_defined = 1
          AND s.kind IN ('defun', 'defsubst', 'cl-defun', 'cl-defsubst')
    """
    q4_agg = bench_query(engine, q4_agg_sql)
    q4_sample_sql = """
        SELECT s.name, u.rel_path, s.line, ROUND(e.days_untouched, 1) AS days_untouched
        FROM flp_symbols s
        JOIN flp_evolution e ON e.file_id = s.file_id
        JOIN flp_units u ON u.file_id = s.file_id
        WHERE s.is_defined = 1
          AND s.kind IN ('defun', 'defsubst', 'cl-defun', 'cl-defsubst')
          AND s.is_interactive = 0 AND s.is_autoload = 0
          AND s.in_degree = 0 AND e.days_untouched > 365
        ORDER BY e.days_untouched DESC, u.rel_path
        LIMIT 5
    """
    q4_row = q4_agg["sample"][0] if q4_agg["sample"] else [0, 0, 0, 0]
    q4 = {
        "elapsed_ms": q4_agg["elapsed_ms"],
        "p50_ms": q4_agg["p50_ms"],
        "p95_ms": q4_agg["p95_ms"],
        "dead_stale_candidates": int(q4_row[0] or 0),
        "stable_core_gt_365d": int(q4_row[1] or 0),
        "active_le_365d": int(q4_row[2] or 0),
        "interactive_or_autoload_gt_365d": int(q4_row[3] or 0),
        "sample_dead_stale": [list(r) for r in engine.query_sql(q4_sample_sql)["rows"]],
    }

    # Q5: tramp / sqlite dependency unwind to all processes.
    q5_sql = """
        SELECT p.process_name, p.process_kind, u.rel_path,
               CASE WHEN (c.target_flags & 8) != 0 THEN 'sqlite' ELSE 'tramp' END AS dep_family,
               dst.name AS target_sym, MIN(c.depth) AS min_hops
        FROM flp_closure c
        JOIN flp_processes p ON p.sym_id = c.src_id
        JOIN flp_symbols dst ON dst.sym_id = c.dst_id
        JOIN flp_units u ON u.file_id = p.file_id
        WHERE (c.target_flags & 12) != 0
        GROUP BY p.proc_id, dep_family
        ORDER BY dep_family, min_hops, p.process_name
    """
    q5 = bench_query(engine, q5_sql)

    # Q6: Single-file incremental edit — Trap A (unindexed delete) vs indexed file_id + dirty-SCC.
    pick = engine.conn.execute(
        """
        SELECT u.file_id, u.rel_path
        FROM flp_units u
        JOIN flp_closure c ON c.file_id = u.file_id
        WHERE u.loc BETWEEN 150 AND 1200
        GROUP BY u.file_id
        HAVING COUNT(*) >= 10
        ORDER BY COUNT(*) DESC
        LIMIT 1
        """
    ).fetchone()
    if pick is None:
        pick = engine.conn.execute("SELECT file_id, rel_path FROM flp_units ORDER BY loc DESC LIMIT 1").fetchone()
    target_fid, target_rel = int(pick[0]), str(pick[1])
    orig_raw = (engine.emacs_root / target_rel).read_text(encoding="utf-8", errors="replace")

    # Reproduce Trap A (PoC-31) on an unindexed copy of flp_closure, then drop it cleanly.
    trap_a_plan_rows = engine.conn.execute(
        "EXPLAIN QUERY PLAN DELETE FROM flp_closure WHERE file_id = ?", (target_fid,)
    ).fetchall()
    indexed_plan = " | ".join(str(r[3]) for r in trap_a_plan_rows)

    engine.conn.execute("CREATE TEMP TABLE flp_closure_unindexed AS SELECT * FROM flp_closure")
    unidx_plan_rows = engine.conn.execute(
        "EXPLAIN QUERY PLAN DELETE FROM flp_closure_unindexed WHERE file_id = ?", (target_fid,)
    ).fetchall()
    trap_a_plan = " | ".join(str(r[3]) for r in unidx_plan_rows)
    t_unidx = time.perf_counter()
    engine.conn.execute("DELETE FROM flp_closure_unindexed WHERE file_id = ?", (target_fid,))
    trap_a_ms = (time.perf_counter() - t_unidx) * 1000.0
    engine.conn.execute("DROP TABLE temp.flp_closure_unindexed")
    engine.conn.commit()

    mutated_raw = orig_raw + "\n(defun flp-h08-incr-bench-probe ()\n  (call-process \"true\"))\n"
    q6_mut = engine.invalidate_file(target_fid, mutated_raw)
    caller_fids = q6_mut.pop("caller_file_ids")
    # Restore cleanly so subsequent audits/checks see exact real corpus.
    engine.invalidate_file(target_fid, orig_raw)
    engine.clear_stale_files(caller_fids)

    speedup = (trap_a_ms / q6_mut["indexed_total_ms"]) if q6_mut["indexed_total_ms"] > 0 else 0.0
    q6 = {
        "target_file": target_rel,
        "target_file_id": target_fid,
        "trap_a_unindexed_delete_ms": round(trap_a_ms, 4),
        "trap_a_query_plan": trap_a_plan,
        "indexed_query_plan": indexed_plan,
        **q6_mut,
        "speedup_vs_trap_a": round(speedup, 2),
        "pass_lt_2ms": q6_mut["indexed_total_ms"] < INCR_CEILING_MS,
    }

    return {
        "Q1_call_process_to_interactive": q1,
        "Q2_vc_tramp_configs": q2,
        "Q3_blind_ignore_errors_io": q3,
        "Q4_dead_stale_vs_stable_core": q4,
        "Q5_tramp_sqlite_unwind": q5,
        "Q6_incremental_file_update": q6,
    }


def run_router_checks(engine: FlspEngine) -> dict[str, Any]:
    r1 = engine.route("CALL flsp.audit_dead_stale()")
    r2 = engine.route("CALL frepl.explain_dump()")
    r3 = engine.route("CALL frefactor.plan_rename('call-process')")
    return {
        "call_flsp_audit_dead_stale_ms": r1["elapsed_ms"],
        "call_flsp_audit_dead_stale_ok": r1["ok"],
        "call_frepl_explain_dump_ms": r2["elapsed_ms"],
        "call_frepl_explain_dump_ok": r2["ok"],
        "call_frefactor_plan_rename_ms": r3["elapsed_ms"],
        "call_frefactor_plan_rename_ok": r3["ok"],
    }


def run_planted_bad(engine: FlspEngine) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": passed, "detail": detail})

    # 1. Baseline row counts before DML attacks.
    before_counts = engine.audit_schema()["tables"]

    # 2. Reject every mutating / stacked / PRAGMA SQL attack on RO endpoint.
    attacks = [
        ("dml_delete", "DELETE FROM flp_symbols"),
        ("dml_update", "UPDATE flp_units SET freshness = 'hacked'"),
        ("dml_drop", "DROP TABLE flp_closure"),
        ("dml_insert", "INSERT INTO flp_deps VALUES (999999, 1, 'evil', 'require', 'other', 1, 'L1', 1.0, 'fresh', 'bad')"),
        ("stacked_injection", "SELECT 1; DELETE FROM flp_symbols"),
        ("pragma_write", "PRAGMA writable_schema = ON"),
    ]
    for name, sql in attacks:
        rejected = False
        detail = ""
        try:
            engine.route(sql)
            detail = "UNEXPECTEDLY_ALLOWED"
        except PermissionError as exc:
            rejected = True
            detail = str(exc)
        record(name, rejected, detail)

    after_attack_counts = engine.audit_schema()["tables"]
    record(
        "row_counts_unchanged_after_dml_attacks",
        before_counts == after_attack_counts,
        f"match={before_counts == after_attack_counts}",
    )

    # 3. Unknown procedure must fail loudly.
    unknown_rejected = False
    unknown_detail = ""
    try:
        engine.route("CALL funknown.evil()")
        unknown_detail = "UNEXPECTEDLY_ALLOWED"
    except ValueError as exc:
        unknown_rejected = True
        unknown_detail = str(exc)
    record("unknown_procedure_rejected", unknown_rejected, unknown_detail)

    # 4. Query plan confirms Trap A (unindexed SCAN) vs indexed file_id SEARCH.
    idx_plan = " | ".join(
        str(r[3]) for r in engine.conn.execute("EXPLAIN QUERY PLAN DELETE FROM flp_closure WHERE file_id = 1").fetchall()
    )
    record(
        "indexed_closure_delete_uses_index",
        "USING INDEX idx_flp_closure_file" in idx_plan or "idx_flp_closure_file" in idx_plan,
        idx_plan,
    )

    # 5. Stale invalidation catches a mutated >365d file with real external callers.
    pick = engine.conn.execute(
        """
        SELECT u.file_id, u.rel_path, e.days_untouched
        FROM flp_units u
        JOIN flp_evolution e ON e.file_id = u.file_id
        WHERE e.days_untouched > 365
          AND EXISTS (
              SELECT 1 FROM flp_edges ed
              JOIN flp_symbols dst ON dst.sym_id = ed.dst_id
              WHERE dst.file_id = u.file_id AND ed.file_id != u.file_id
          )
        LIMIT 1
        """
    ).fetchone()
    if pick is None:
        record("mutated_file_propagates_stale", False, "no >365d file with external callers found")
        return {"executed": True, "all_passed": False, "checks": checks}
    fid, rel_path, days = int(pick[0]), str(pick[1]), float(pick[2])
    orig_raw = (engine.emacs_root / rel_path).read_text(encoding="utf-8", errors="replace")

    mutated = (
        orig_raw
        + "\n(defun flp-planted-dead-stale ()\n  (ignore-errors (call-process \"false\")))\n"
        + "(defun flp-planted-stable-callee ()\n  (list 1 2 3))\n"
        + "(defun flp-planted-live-caller ()\n  (interactive)\n  (flp-planted-stable-callee))\n"
    )
    res_mut = engine.invalidate_file(fid, mutated)
    probe_cnt = int(
        engine.conn.execute("SELECT COUNT(*) FROM flp_symbols WHERE name = 'flp-planted-dead-stale'").fetchone()[0]
    )
    probe_closure = int(
        engine.conn.execute(
            "SELECT COUNT(*) FROM flp_closure c JOIN flp_symbols s ON s.sym_id = c.src_id "
            "JOIN flp_symbols d ON d.sym_id = c.dst_id "
            "WHERE s.name = 'flp-planted-dead-stale' AND d.name = 'call-process'"
        ).fetchone()[0]
    )
    stale_cnt = int(
        engine.conn.execute("SELECT COUNT(*) FROM flp_units WHERE freshness = 'stale'").fetchone()[0]
    )
    record(
        "mutated_file_inserts_symbol_and_closure",
        probe_cnt == 1 and probe_closure >= 1,
        f"sym={probe_cnt} closure={probe_closure} file={rel_path}",
    )
    record(
        "mutated_file_propagates_stale",
        res_mut["stale_files_marked"] > 0 and stale_cnt > 0,
        f"stale_files={res_mut['stale_files_marked']} stale_units={stale_cnt}",
    )

    if days > STALE_DAYS:
        dead_hit = int(
            engine.conn.execute(
                "SELECT COUNT(*) FROM flp_symbols s JOIN flp_evolution e ON e.file_id = s.file_id "
                "WHERE s.name = 'flp-planted-dead-stale' AND s.in_degree = 0 "
                "AND s.is_interactive = 0 AND s.is_autoload = 0 AND e.days_untouched > 365"
            ).fetchone()[0]
        )
        stable_hit = int(
            engine.conn.execute(
                "SELECT COUNT(*) FROM flp_symbols s JOIN flp_evolution e ON e.file_id = s.file_id "
                "WHERE s.name = 'flp-planted-stable-callee' AND s.in_degree >= 1 AND e.days_untouched > 365"
            ).fetchone()[0]
        )
        record(
            "dead_stale_vs_stable_callee_discrimination",
            dead_hit == 1 and stable_hit == 1,
            f"dead_hit={dead_hit} stable_hit={stable_hit}",
        )

    # Restore exact original file and verify planted symbol is completely purged.
    caller_fids = res_mut["caller_file_ids"]
    engine.invalidate_file(fid, orig_raw)
    engine.clear_stale_files(caller_fids)
    post_probe = int(
        engine.conn.execute("SELECT COUNT(*) FROM flp_symbols WHERE name = 'flp-planted-dead-stale'").fetchone()[0]
    )
    post_stale = int(
        engine.conn.execute("SELECT COUNT(*) FROM flp_units WHERE freshness = 'stale'").fetchone()[0]
    )
    record(
        "restore_purges_planted_symbol_and_stale",
        post_probe == 0 and post_stale == 0,
        f"post_probe={post_probe} post_stale={post_stale}",
    )

    all_passed = all(c["passed"] for c in checks)
    return {
        "executed": True,
        "all_passed": all_passed,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="H08 (fLSP): Unified SQL + Procedure Router at Full 2.03M-LOC Scale",
    )
    ap.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", "/home/veschin/work/bloodmacs/emacs"),
        help="Path to GNU Emacs source root containing lisp/ and .git",
    )
    ap.add_argument("--out", default="", help="Optional path to write measured JSON report")
    ap.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run mandatory negative controls (DML injection, stale invalidation, query plan)",
    )
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    emacs_root = Path(args.emacs_root).resolve()
    if not (emacs_root / "lisp").is_dir():
        print(f"ERROR: lisp/ directory not found under {emacs_root}", file=sys.stderr)
        return 2

    baseline_rss, _ = read_proc_mem_mib()
    engine = FlspEngine(emacs_root)
    try:
        build_info = engine.build()
        schema_audit = engine.audit_schema()
        queries = run_queries(engine)
        router_checks = run_router_checks(engine)

        if args.planted_bad:
            planted_bad = run_planted_bad(engine)
        else:
            planted_bad = {"executed": False, "all_passed": False, "checks": []}

        mem = build_info["memory_snapshot"]
        settled_rss = mem["settled_rss_mib"]
        peak_hwm = mem["peak_hwm_mib"]
        pass_rss = settled_rss <= RSS_CEILING_MIB

        flat_p50s = [
            queries["Q1_call_process_to_interactive"]["p50_ms"],
            queries["Q2_vc_tramp_configs"]["p50_ms"],
            queries["Q3_blind_ignore_errors_io"]["p50_ms"],
            queries["Q4_dead_stale_vs_stable_core"]["p50_ms"],
            queries["Q5_tramp_sqlite_unwind"]["p50_ms"],
        ]
        pass_queries = all(ms < QUERY_CEILING_MS for ms in flat_p50s)
        pass_incr = bool(queries["Q6_incremental_file_update"]["pass_lt_2ms"])
        pass_pb = planted_bad["all_passed"] if args.planted_bad else True
        pass_schema = (
            schema_audit["all_tables_have_file_id"]
            and schema_audit["all_tables_have_file_index"]
            and schema_audit["all_tables_have_provenance_cols"]
        )

        overall = "PASS" if (pass_rss and pass_queries and pass_incr and pass_pb and pass_schema) else "FAIL"

        report = {
            "hypothesis": "H08",
            "title": "fLSP Unified SQL + Procedure Router at Full 2.03M-LOC Scale",
            "emacs_root": str(emacs_root),
            "sqlite_version": sqlite3.sqlite_version,
            "python_version": sys.version.split()[0],
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "corpus": build_info["corpus"],
            "memory_mib": {
                "baseline_rss_mib": round(baseline_rss, 2),
                **mem,
                "ceiling_mib": RSS_CEILING_MIB,
                "pass_rss_le_128": pass_rss,
            },
            "build_timing_ms": build_info["build_timing_ms"],
            "schema_audit": schema_audit,
            "graph_stats": {
                "scc_count": engine.scc_count,
                "max_scc_size": engine.max_scc_size,
                "nontrivial_sccs": engine.nontrivial_sccs,
                "closure_rows": schema_audit["tables"].get("flp_closure", 0),
                "closure_capped": engine.closure_capped,
                "closure_skipped_targets": engine.closure_skipped_targets,
                "closure_seeds": engine.closure_seed_counts,
            },
            "queries": queries,
            "router_checks": router_checks,
            "planted_bad": planted_bad,
            "verdict": {
                "pass_schema": pass_schema,
                "pass_rss_le_128": pass_rss,
                "pass_flat_queries_lt_10ms": pass_queries,
                "pass_incremental_lt_2ms": pass_incr,
                "pass_planted_bad": planted_bad["all_passed"] if args.planted_bad else None,
                "peak_hwm_le_128": peak_hwm <= RSS_CEILING_MIB,
                "overall": overall,
            },
        }
    finally:
        engine.conn.close()

    payload = json.dumps(report, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
    print(payload)

    if args.planted_bad and not report["planted_bad"]["all_passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
