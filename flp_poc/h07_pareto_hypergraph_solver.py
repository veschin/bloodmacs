#!/usr/bin/env python3
"""H07 PoC: Weighted Hypergraph Pareto Solver for Bloodmacs fLSP.

Compares:
  1. Baseline 1: Naive Louvain community detection on the raw call/require graph
     (no hub stripping, no shared-state hyperedges, no co-change, no refinement).
  2. Solver (fLP): Bunch omnipresent hub stripping + Leiden-refined clustering
     + exact KaHyPar (lambda - 1) shared-defvar hyperedges + real Git co-change
     + multi-objective Pareto front over (ICP, lambda - 1, broken co-change, NED).

Targets three real GNU Emacs 32 subsystems in EMACS_ROOT/lisp/:
  - vc/          (39 .el files)
  - emacs-lisp/  (111 .el files)
  - org/         (129 .el files)

Includes a controlled 6-module synthetic validation graph and a mandatory
--planted-bad negative control that verifies detection of disconnected clusters,
severed shared-state hyperedges, broken co-change, and horizontal-layer traps.

Pure Python stdlib only. Read-only access to EMACS_ROOT.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time
from typing import Any


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_EMACS_ROOT = "/home/veschin/work/bloodmacs/emacs"
TARGET_SUBSYSTEMS = ("vc", "emacs-lisp", "org")

COMMON_EXTERNAL_UTILS = frozenset(
    {
        "cl-lib",
        "cl-macs",
        "cl-seq",
        "seq",
        "subr",
        "subr-x",
        "map",
        "gv",
        "pcase",
        "rx",
        "compat",
        "macroexp",
        "nadvice",
        "easymenu",
        "ring",
        "avl-tree",
        "dash",
        "s",
        "f",
    }
)

DEF_FN_HEADS = frozenset(
    {
        "defun",
        "defsubst",
        "defmacro",
        "cl-defun",
        "cl-defsubst",
        "cl-defmacro",
        "cl-defgeneric",
        "cl-defmethod",
        "define-minor-mode",
        "define-derived-mode",
        "define-globalized-minor-mode",
        "define-generic-mode",
        "ert-deftest",
    }
)

DEF_VAR_HEADS = frozenset(
    {
        "defvar",
        "defvar-local",
        "defcustom",
        "defconst",
    }
)

WRITE_VAR_HEADS = frozenset(
    {
        "setq",
        "setq-default",
        "setq-local",
    }
)

MUTATE_VAR_HEADS = frozenset(
    {
        "push",
        "pop",
        "cl-incf",
        "cl-decf",
        "cl-pushnew",
        "add-to-list",
    }
)

DARK_MATTER_HEADS = frozenset(
    {
        "advice-add",
        "advice-remove",
        "define-advice",
        "add-hook",
        "remove-hook",
        "run-hooks",
        "run-hook-with-args",
        "run-hook-with-args-until-failure",
        "run-hook-with-args-until-success",
        "funcall",
        "apply",
    }
)

WRAPPER_HEADS = frozenset(
    {
        "progn",
        "prog1",
        "prog2",
        "eval-when-compile",
        "eval-and-compile",
        "cl-eval-when",
        "with-eval-after-load",
        "eval-after-load",
        "when",
        "unless",
        "if",
        "cond",
        "condition-case",
        "ignore-errors",
        "unwind-protect",
        "save-excursion",
        "save-restriction",
        "save-match-data",
        "with-temp-buffer",
        "with-current-buffer",
        "while",
        "dotimes",
        "dolist",
    }
)

SPECIAL_BINDING_SKIP = frozenset(
    {
        "&optional",
        "&rest",
        "&key",
        "&aux",
        "&body",
        "&environment",
        "&whole",
        "&allow-other-keys",
    }
)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class Sym:
    name: str


@dataclass
class StrLit:
    value: str


@dataclass
class Quote:
    kind: str  # "'", "`", "#'", ",", ",@"
    expr: Any


@dataclass
class FileFacts:
    node_id: int
    rel_path: str
    short_name: str
    stem: str
    provided_features: list[str] = field(default_factory=list)
    defined_fns: list[str] = field(default_factory=list)
    defined_vars: dict[str, str] = field(default_factory=dict)  # var -> kind
    requires: list[str] = field(default_factory=list)
    autoloads: list[tuple[str, str]] = field(default_factory=list)  # (fn, file)
    called_syms: Counter[str] = field(default_factory=Counter)
    var_reads: Counter[str] = field(default_factory=Counter)
    var_writes: Counter[str] = field(default_factory=Counter)
    dark_matter_counts: Counter[str] = field(default_factory=Counter)
    dark_matter_targets: list[tuple[str, str]] = field(default_factory=list)
    external_utils: set[str] = field(default_factory=set)
    defines_mode_or_face: bool = False
    calls_subprocess: bool = False
    parse_error: str | None = None
    layer_tag: str = "core"


@dataclass
class Hyperedge:
    net_id: int
    name: str
    kind: str
    decl_file: int | None
    pins: list[int]
    writers: set[int]
    weight: float = 1.0


@dataclass
class SubsystemGraph:
    name: str
    node_names: list[str]
    node_paths: list[str]
    node_layers: list[str]
    dir_edges: dict[tuple[int, int], float]
    call_adj: list[dict[int, float]]
    hyperedges: list[Hyperedge]
    cochange_edges: dict[tuple[int, int], tuple[int, float]]  # (u<v) -> (support, jaccard)
    cochange_adj: list[dict[int, float]]
    dark_matter_node_counts: list[int]
    dark_matter_edges: list[tuple[int, int, str, str]]  # (src, dst, kind, target_sym)
    external_util_counts: dict[str, int]
    fan_in: list[int]
    fan_out: list[int]
    hub_nodes: list[int]
    isolated_nodes: list[int]
    parse_errors: int = 0
    git_stats: dict[str, Any] = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.node_names)


@dataclass
class PartitionMetrics:
    k: int
    node_count: int
    cluster_sizes: list[int]
    clusters: list[list[str]]
    turbomq_weighted: float
    turbomq_weighted_norm: float
    turbomq_unweighted: float
    turbomq_unweighted_norm: float
    icp: float
    cut_call_weight: float
    total_call_weight: float
    active_hyperedges: int
    cut_hyperedges: int
    lambda_minus_1: int
    weighted_lambda_minus_1: float
    broken_writer_hyperedges: int
    total_cochange_pairs: int
    broken_cochange_pairs: int
    broken_cochange_support: int
    total_cochange_support: int
    broken_cochange_ratio: float
    ned: float
    size_balance_ned: float
    max_cluster_ratio: float
    disconnected_clusters_clustering_graph: int
    disconnected_clusters_call_graph: int
    badly_connected_clusters_call_graph: int
    horizontal_layer_violation: bool
    horizontal_violation_clusters: list[int]
    hub_in_clusters_count: int
    dark_matter_edges_cut: int
    dark_matter_edges_total: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "k": self.k,
            "node_count": self.node_count,
            "cluster_sizes": self.cluster_sizes,
            "clusters": self.clusters,
            "turbomq_weighted": round(self.turbomq_weighted, 4),
            "turbomq_weighted_norm": round(self.turbomq_weighted_norm, 4),
            "turbomq_unweighted": round(self.turbomq_unweighted, 4),
            "turbomq_unweighted_norm": round(self.turbomq_unweighted_norm, 4),
            "icp": round(self.icp, 4),
            "cut_call_weight": round(self.cut_call_weight, 4),
            "total_call_weight": round(self.total_call_weight, 4),
            "active_hyperedges": self.active_hyperedges,
            "cut_hyperedges": self.cut_hyperedges,
            "lambda_minus_1": self.lambda_minus_1,
            "weighted_lambda_minus_1": round(self.weighted_lambda_minus_1, 4),
            "broken_writer_hyperedges": self.broken_writer_hyperedges,
            "total_cochange_pairs": self.total_cochange_pairs,
            "broken_cochange_pairs": self.broken_cochange_pairs,
            "broken_cochange_support": self.broken_cochange_support,
            "total_cochange_support": self.total_cochange_support,
            "broken_cochange_ratio": round(self.broken_cochange_ratio, 4),
            "ned": round(self.ned, 4),
            "size_balance_ned": round(self.size_balance_ned, 4),
            "max_cluster_ratio": round(self.max_cluster_ratio, 4),
            "disconnected_clusters_clustering_graph": self.disconnected_clusters_clustering_graph,
            "disconnected_clusters_call_graph": self.disconnected_clusters_call_graph,
            "badly_connected_clusters_call_graph": self.badly_connected_clusters_call_graph,
            "horizontal_layer_violation": self.horizontal_layer_violation,
            "horizontal_violation_clusters": self.horizontal_violation_clusters,
            "hub_in_clusters_count": self.hub_in_clusters_count,
            "dark_matter_edges_cut": self.dark_matter_edges_cut,
            "dark_matter_edges_total": self.dark_matter_edges_total,
        }


# ---------------------------------------------------------------------------
# Iterative Emacs Lisp S-expression parser (zero eval, comment/string safe)
# ---------------------------------------------------------------------------

def _is_delim(ch: str) -> bool:
    return ch in "()[]'`,;\"" or ch.isspace()


def parse_elisp_forms(text: str) -> list[Any]:
    """Parse Emacs Lisp source text into lightweight S-expressions.

    Handles line comments, double-quoted strings with escapes, Emacs char
    literals (?\\;, ?\\\", etc.), function quotes (#'), vectors ([...]), and
    arbitrary nesting depth iteratively without hitting Python recursion limits.
    """
    n = len(text)
    i = 0
    # Stack frames hold tuples: (container_type, items_list, pending_quotes)
    # container_type is 'root', 'list', or 'vec'.
    stack: list[tuple[str, list[Any], list[str]]] = [("root", [], [])]
    pending_quotes: list[str] = []

    def emit(obj: Any) -> None:
        nonlocal pending_quotes
        while pending_quotes:
            obj = Quote(pending_quotes.pop(), obj)
        stack[-1][1].append(obj)

    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == ";":
            nl = text.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        if ch == '"':
            j = i + 1
            buf: list[str] = []
            while j < n:
                c = text[j]
                if c == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                elif c == '"':
                    j += 1
                    break
                else:
                    buf.append(c)
                    j += 1
            emit(StrLit("".join(buf)))
            i = j
            continue
        if ch == "?":
            # Emacs character literal: ?a, ?\n, ?\;, ?\", ?\(, ?\C-a, ?\M-\C-x, ?\N{...}
            j = i + 1
            if j < n:
                if text[j] == "\\":
                    j += 1
                    while j + 1 < n and text[j] in "CMSAHs" and text[j + 1] == "-":
                        j += 2
                        if j < n and text[j] == "\\":
                            j += 1
                    if j < n:
                        if text[j] == "N" and j + 1 < n and text[j + 1] == "{":
                            end_b = text.find("}", j + 2)
                            j = (end_b + 1) if end_b != -1 else n
                        elif text[j] in "ux" and j + 1 < n:
                            j += 1
                            while j < n and text[j] in "0123456789abcdefABCDEF":
                                j += 1
                        else:
                            j += 1
                else:
                    j += 1
            emit(Sym("?<char>"))
            i = j
            continue
        if ch == "#":
            if i + 1 < n:
                nxt = text[i + 1]
                if nxt == "'":
                    pending_quotes.append("#'")
                    i += 2
                    continue
                if nxt == "(":
                    # Propertized string or char-table literal: treat as list
                    stack.append(("list", [], pending_quotes))
                    pending_quotes = []
                    i += 2
                    continue
                if nxt == "[":
                    # Byte-code vector: parse as vector
                    stack.append(("vec", [], pending_quotes))
                    pending_quotes = []
                    i += 2
                    continue
                if nxt == "^":
                    # Char-table / bool-vector prefix
                    i += 2
                    continue
                if nxt in "bBoOxX":
                    j = i + 2
                    while j < n and not _is_delim(text[j]):
                        j += 1
                    emit(Sym(text[i:j]))
                    i = j
                    continue
            pending_quotes = []
            i += 1
            continue
        if ch == "'":
            pending_quotes.append("'")
            i += 1
            continue
        if ch == "`":
            pending_quotes.append("`")
            i += 1
            continue
        if ch == ",":
            if i + 1 < n and text[i + 1] == "@":
                pending_quotes.append(",@")
                i += 2
            else:
                pending_quotes.append(",")
                i += 1
            continue
        if ch == "(":
            stack.append(("list", [], pending_quotes))
            pending_quotes = []
            i += 1
            continue
        if ch == "[":
            stack.append(("vec", [], pending_quotes))
            pending_quotes = []
            i += 1
            continue
        if ch == ")" or ch == "]":
            pending_quotes = []
            if len(stack) > 1:
                ctype, items, qlist = stack.pop()
                # Keep list/vec wrapper distinct with tuple marker if vec
                obj: Any = items if ctype == "list" else ("__vec__", items)
                while qlist:
                    obj = Quote(qlist.pop(), obj)
                stack[-1][1].append(obj)
            i += 1
            continue
        # Symbol or number
        j = i
        while j < n and not _is_delim(text[j]):
            if text[j] == "\\" and j + 1 < n:
                j += 2
            else:
                j += 1
        token = text[i:j]
        # Skip dotted-pair dot and bare numbers
        if token == "." or (token and (token[0].isdigit() or (token[0] in "+-" and len(token) > 1 and token[1].isdigit()))):
            pending_quotes = []
        else:
            emit(Sym(token))
        i = j

    # Close any unclosed frames gracefully on malformed EOF
    while len(stack) > 1:
        ctype, items, qlist = stack.pop()
        obj = items if ctype == "list" else ("__vec__", items)
        while qlist:
            obj = Quote(qlist.pop(), obj)
        stack[-1][1].append(obj)
    return stack[0][1]


def _quoted_sym(expr: Any) -> str | None:
    if isinstance(expr, Quote) and expr.kind in ("'", "#'") and isinstance(expr.expr, Sym):
        return expr.expr.name
    return None


def _extract_param_names(param_form: Any) -> set[str]:
    names: set[str] = set()
    if not isinstance(param_form, list):
        return names
    for item in param_form:
        if isinstance(item, Sym) and item.name not in SPECIAL_BINDING_SKIP:
            names.add(item.name)
        elif isinstance(item, list) and item and isinstance(item[0], Sym):
            if item[0].name not in SPECIAL_BINDING_SKIP:
                names.add(item[0].name)
    return names


def extract_file_facts(path: Path, emacs_root: Path, subsys_dir: Path, node_id: int) -> FileFacts:
    rel_emacs = path.relative_to(emacs_root).as_posix()
    rel_sub = path.relative_to(subsys_dir).as_posix()
    short_name = rel_sub[:-3] if rel_sub.endswith(".el") else rel_sub
    stem = path.stem

    facts = FileFacts(
        node_id=node_id,
        rel_path=rel_emacs,
        short_name=short_name,
        stem=stem,
    )

    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        facts.parse_error = str(exc)
        return facts

    try:
        forms = parse_elisp_forms(raw)
    except Exception as exc:  # pragma: no cover - defensive guard
        facts.parse_error = str(exc)
        return facts

    # Iterative AST walk: stack items are (expr, local_scope, is_top_level)
    def walk_expr(expr: Any, scope: frozenset[str], top_level: bool) -> None:
        if isinstance(expr, Quote):
            if expr.kind == "#'" and isinstance(expr.expr, Sym):
                facts.called_syms[expr.expr.name] += 1
            return
        if isinstance(expr, Sym):
            name = expr.name
            if not name.startswith(":") and name not in ("t", "nil") and name not in scope:
                facts.var_reads[name] += 1
            return
        if isinstance(expr, tuple) and len(expr) == 2 and expr[0] == "__vec__":
            for item in expr[1]:
                walk_expr(item, scope, False)
            return
        if not isinstance(expr, list) or not expr:
            return

        head_node = expr[0]
        if not isinstance(head_node, Sym):
            for item in expr:
                walk_expr(item, scope, False)
            return

        head = head_node.name
        args = expr[1:]

        if head in DARK_MATTER_HEADS:
            facts.dark_matter_counts[head] += 1
            if head in ("advice-add", "advice-remove") and len(args) >= 1:
                tgt = _quoted_sym(args[0])
                if tgt:
                    facts.dark_matter_targets.append((head, tgt))
                if len(args) >= 3:
                    adv = _quoted_sym(args[2])
                    if adv:
                        facts.called_syms[adv] += 1
            elif head == "define-advice" and len(args) >= 1 and isinstance(args[0], Sym):
                facts.dark_matter_targets.append((head, args[0].name))
            elif head in ("add-hook", "remove-hook") and len(args) >= 2:
                hook_sym = _quoted_sym(args[0])
                fn_sym = _quoted_sym(args[1])
                if hook_sym:
                    facts.var_writes[hook_sym] += 1
                    facts.dark_matter_targets.append((head, hook_sym))
                if fn_sym:
                    facts.called_syms[fn_sym] += 1
                    facts.dark_matter_targets.append((head, fn_sym))
            elif head in ("run-hooks", "run-hook-with-args", "run-hook-with-args-until-failure", "run-hook-with-args-until-success"):
                for a in args:
                    hs = _quoted_sym(a)
                    if hs:
                        facts.var_reads[hs] += 1
                        facts.dark_matter_targets.append((head, hs))
            elif head in ("funcall", "apply") and args:
                fs = _quoted_sym(args[0])
                if fs:
                    facts.called_syms[fs] += 1

        if head in ("call-process", "call-process-region", "shell-command", "start-process"):
            facts.calls_subprocess = True
        if head in ("define-derived-mode", "define-minor-mode", "defface", "easy-menu-define"):
            facts.defines_mode_or_face = True

        if head == "provide" and args:
            feat = _quoted_sym(args[0])
            if feat:
                facts.provided_features.append(feat)
            return

        if head == "require" and args:
            feat = _quoted_sym(args[0])
            if feat:
                facts.requires.append(feat)
                if feat in COMMON_EXTERNAL_UTILS:
                    facts.external_utils.add(feat)
            return

        if head == "autoload" and len(args) >= 2:
            fn = _quoted_sym(args[0])
            fstr = args[1].value if isinstance(args[1], StrLit) else None
            if fn and fstr:
                facts.autoloads.append((fn, fstr))
            return

        if head in DEF_FN_HEADS and args and isinstance(args[0], Sym):
            fn_name = args[0].name
            facts.defined_fns.append(fn_name)
            idx = 1
            new_scope = scope
            if idx < len(args) and isinstance(args[idx], list):
                new_scope = scope | _extract_param_names(args[idx])
                idx += 1
            elif head == "cl-defmethod":
                # Skip qualifiers like :before/:after/:around
                while idx < len(args) and isinstance(args[idx], Sym) and args[idx].name.startswith(":"):
                    idx += 1
                if idx < len(args) and isinstance(args[idx], list):
                    new_scope = scope | _extract_param_names(args[idx])
                    idx += 1
            if idx < len(args) and isinstance(args[idx], StrLit):
                idx += 1  # docstring
            for body_form in args[idx:]:
                walk_expr(body_form, new_scope, False)
            return

        if head in DEF_VAR_HEADS and args and isinstance(args[0], Sym):
            vname = args[0].name
            if top_level or vname not in scope:
                facts.defined_vars[vname] = head
            if len(args) >= 2:
                walk_expr(args[1], scope, False)
            # Skip docstring at args[2], inspect keyword args like :set/:get if any
            if len(args) >= 4:
                for kw_form in args[3:]:
                    walk_expr(kw_form, scope, False)
            return

        if head in WRITE_VAR_HEADS:
            for k in range(0, len(args), 2):
                if isinstance(args[k], Sym):
                    vname = args[k].name
                    if head != "setq" or vname not in scope:
                        facts.var_writes[vname] += 1
                if k + 1 < len(args):
                    walk_expr(args[k + 1], scope, False)
            return

        if head in MUTATE_VAR_HEADS and args:
            if head in ("push", "cl-pushnew", "cl-incf", "cl-decf"):
                if head in ("push", "cl-pushnew") and len(args) >= 2:
                    walk_expr(args[0], scope, False)
                    if isinstance(args[1], Sym) and args[1].name not in scope:
                        facts.var_writes[args[1].name] += 1
                elif isinstance(args[0], Sym) and args[0].name not in scope:
                    facts.var_writes[args[0].name] += 1
                    for rest in args[1:]:
                        walk_expr(rest, scope, False)
            elif head == "add-to-list":
                vs = _quoted_sym(args[0])
                if vs:
                    facts.var_writes[vs] += 1
                for rest in args[1:]:
                    walk_expr(rest, scope, False)
            elif head == "pop" and isinstance(args[0], Sym) and args[0].name not in scope:
                facts.var_writes[args[0].name] += 1
            return

        if head in ("boundp", "symbol-value", "default-value", "buffer-local-value") and args:
            vs = _quoted_sym(args[0])
            if vs:
                facts.var_reads[vs] += 1
            for rest in args[1:]:
                walk_expr(rest, scope, False)
            return

        if head in ("let", "let*", "if-let", "if-let*", "when-let", "when-let*") and args:
            bindings = args[0]
            cur_scope = scope
            is_seq = head.endswith("*")
            if isinstance(bindings, list):
                pending_names: set[str] = set()
                for b in bindings:
                    if isinstance(b, Sym):
                        if is_seq:
                            cur_scope = cur_scope | {b.name}
                        else:
                            pending_names.add(b.name)
                    elif isinstance(b, list) and b and isinstance(b[0], Sym):
                        for init_expr in b[1:]:
                            walk_expr(init_expr, cur_scope, False)
                        if is_seq:
                            cur_scope = cur_scope | {b[0].name}
                        else:
                            pending_names.add(b[0].name)
                if not is_seq:
                    cur_scope = cur_scope | pending_names
            for body_form in args[1:]:
                walk_expr(body_form, cur_scope, False)
            return

        if head in ("lambda", "cl-function") and args:
            new_scope = scope | (_extract_param_names(args[0]) if isinstance(args[0], list) else set())
            idx = 1
            if idx < len(args) and isinstance(args[idx], StrLit):
                idx += 1
            for body_form in args[idx:]:
                walk_expr(body_form, new_scope, False)
            return

        if head == "declare":
            return

        if head == "quote":
            return

        # General call form
        if head not in scope:
            facts.called_syms[head] += 1

        next_top = top_level and head in WRAPPER_HEADS
        for a in args:
            walk_expr(a, scope, next_top)

    # Convert recursive walk calls to explicit stack for very deep forms
    # (Elisp nesting rarely exceeds ~80, but guard safely via recursion limit headroom.)
    old_limit = sys.getrecursionlimit()
    if old_limit < 2000:
        sys.setrecursionlimit(2000)
    try:
        for form in forms:
            walk_expr(form, frozenset(), True)
    finally:
        if old_limit < 2000:
            sys.setrecursionlimit(old_limit)

    # Assign coarse framework stereotype tag for horizontal-layer checks
    if stem.endswith("-tests") or stem.endswith("-test"):
        facts.layer_tag = "test"
    elif any(tok in stem for tok in ("-compat", "-macs", "-init", "-loaddefs")):
        facts.layer_tag = "util"
    elif facts.defines_mode_or_face:
        facts.layer_tag = "ui"
    elif facts.calls_subprocess:
        facts.layer_tag = "backend"
    else:
        facts.layer_tag = "core"

    return facts


# ---------------------------------------------------------------------------
# Real Git co-change extraction (single streaming pass across full history)
# ---------------------------------------------------------------------------

def extract_git_cochange(
    emacs_root: Path,
    subsystem_paths: dict[str, set[str]],
    max_commit_files: int = 20,
    min_support: int = 2,
    min_jaccard: float = 0.05,
) -> tuple[dict[str, dict[tuple[str, str], tuple[int, float]]], dict[str, dict[str, Any]]]:
    """Stream git log once across the entire Emacs history for true co-change.

    Filters out bulk commits touching > max_commit_files files repo-wide
    (removing copyright bumps, reformats, and tree-wide renames).
    """
    cochange_by_sub: dict[str, dict[tuple[str, str], tuple[int, float]]] = {
        s: {} for s in subsystem_paths
    }
    stats_by_sub: dict[str, dict[str, Any]] = {}

    if not (emacs_root / ".git").exists():
        for s in subsystem_paths:
            stats_by_sub[s] = {
                "available": False,
                "reason": "no .git directory",
                "total_repo_commits": 0,
            }
        return cochange_by_sub, stats_by_sub

    # Exact total commits (including merges) for transparent provenance.
    total_repo_commits = 0
    try:
        rc = subprocess.run(
            ["git", "-C", str(emacs_root), "rev-list", "--count", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        total_repo_commits = int(rc.stdout.strip())
    except Exception:
        total_repo_commits = 0

    file_to_sub: dict[str, str] = {}
    for sub, pset in subsystem_paths.items():
        for p in pset:
            file_to_sub[p] = sub

    file_counts: dict[str, Counter[str]] = {s: Counter() for s in subsystem_paths}
    pair_counts: dict[str, Counter[tuple[str, str]]] = {s: Counter() for s in subsystem_paths}
    sub_kept_commits: Counter[str] = Counter()
    sub_bulk_commits_touched: Counter[str] = Counter()

    non_merge_commits = 0
    bulk_commits_filtered = 0

    def process_commit(files: list[str]) -> None:
        nonlocal non_merge_commits, bulk_commits_filtered
        if not files:
            return
        non_merge_commits += 1
        # Deduplicate files within a commit
        uniq = set(files)
        if len(uniq) > max_commit_files:
            bulk_commits_filtered += 1
            touched_subs = {file_to_sub[f] for f in uniq if f in file_to_sub}
            for s in touched_subs:
                sub_bulk_commits_touched[s] += 1
            return

        by_sub: dict[str, list[str]] = defaultdict(list)
        for f in uniq:
            sub = file_to_sub.get(f)
            if sub is not None:
                by_sub[sub].append(f)

        for s, sfiles in by_sub.items():
            sub_kept_commits[s] += 1
            sfiles.sort()
            fc = file_counts[s]
            pc = pair_counts[s]
            for f in sfiles:
                fc[f] += 1
            m = len(sfiles)
            for i in range(m):
                a = sfiles[i]
                for j in range(i + 1, m):
                    pc[(a, sfiles[j])] += 1

    cmd = [
        "git",
        "-C",
        str(emacs_root),
        "log",
        "--no-merges",
        "--name-only",
        "--pretty=format:__FLP_COMMIT__%H",
    ]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1 << 20,
    )
    current_files: list[str] = []
    assert proc.stdout is not None
    try:
        for line in proc.stdout:
            line = line.rstrip("\n")
            if not line:
                continue
            if line.startswith("__FLP_COMMIT__"):
                process_commit(current_files)
                current_files = []
            else:
                current_files.append(line)
        process_commit(current_files)
    finally:
        proc.stdout.close()
        proc.wait(timeout=60)

    for s in subsystem_paths:
        fc = file_counts[s]
        pc = pair_counts[s]
        edges: dict[tuple[str, str], tuple[int, float]] = {}
        for (a, b), sup in pc.items():
            if sup < min_support:
                continue
            denom = fc[a] + fc[b] - sup
            jacc = (sup / denom) if denom > 0 else 0.0
            if jacc >= min_jaccard:
                edges[(a, b)] = (sup, jacc)
        cochange_by_sub[s] = edges
        stats_by_sub[s] = {
            "available": True,
            "total_repo_commits": total_repo_commits,
            "non_merge_commits_scanned": non_merge_commits,
            "bulk_commits_filtered_repo_wide": bulk_commits_filtered,
            "max_commit_files_threshold": max_commit_files,
            "min_support": min_support,
            "min_jaccard": min_jaccard,
            "subsystem_kept_commits": sub_kept_commits[s],
            "subsystem_bulk_commits_skipped": sub_bulk_commits_touched[s],
            "cochange_edges_kept": len(edges),
            "cochange_support_total": sum(sup for sup, _ in edges.values()),
        }

    return cochange_by_sub, stats_by_sub


# ---------------------------------------------------------------------------
# Graph builder for a real Emacs Lisp subsystem
# ---------------------------------------------------------------------------

def detect_omnipresent_hubs(fan_in: list[int], fan_out: list[int], n: int) -> list[int]:
    """Bunch-style automatic omnipresent supplier/utility hub detection.

    Identifies nodes whose fan-in is an extreme outlier relative to the rest
    of the subsystem (mean + 1.5 * std and >= 30% of peer nodes), capped so
    at most floor(n / 6) nodes are stripped in small subsystems.
    """
    if n < 5:
        return []
    mean_fi = statistics.mean(fan_in)
    std_fi = statistics.pstdev(fan_in)
    min_abs = max(3, int(math.ceil(0.30 * (n - 1))))
    threshold = max(min_abs, mean_fi + 1.5 * std_fi)
    candidates = [
        (fan_in[i], fan_in[i] + fan_out[i], i)
        for i in range(n)
        if fan_in[i] >= threshold
    ]
    candidates.sort(reverse=True)
    cap = max(1, n // 6)
    return [i for _, _, i in candidates[:cap]]


def build_subsystem_graph(
    name: str,
    emacs_root: Path,
    cochange_edges_by_path: dict[tuple[str, str], tuple[int, float]],
    git_stats: dict[str, Any],
) -> SubsystemGraph:
    sub_dir = emacs_root / "lisp" / name
    el_files = sorted(sub_dir.rglob("*.el"))

    facts_list: list[FileFacts] = []
    for idx, p in enumerate(el_files):
        facts_list.append(extract_file_facts(p, emacs_root, sub_dir, idx))

    n = len(facts_list)
    node_names = [f.short_name for f in facts_list]
    node_paths = [f.rel_path for f in facts_list]
    node_layers = [f.layer_tag for f in facts_list]
    path_to_id = {f.rel_path: f.node_id for f in facts_list}

    # Build symbol / feature resolution tables
    feature_to_id: dict[str, int] = {}
    stem_to_id: dict[str, int] = {}
    fn_to_id: dict[str, int] = {}
    ambiguous_fns: set[str] = set()
    var_decls: dict[str, tuple[int, str]] = {}  # var -> (decl_file, kind)

    for f in facts_list:
        for feat in f.provided_features:
            feature_to_id.setdefault(feat, f.node_id)
        stem_to_id.setdefault(f.stem, f.node_id)
        stem_to_id.setdefault(f.short_name, f.node_id)
        for fn in f.defined_fns:
            if fn in fn_to_id and fn_to_id[fn] != f.node_id:
                ambiguous_fns.add(fn)
            else:
                fn_to_id[fn] = f.node_id
        for vname, vkind in f.defined_vars.items():
            if vname not in var_decls:
                var_decls[vname] = (f.node_id, vkind)

    for fn in ambiguous_fns:
        fn_to_id.pop(fn, None)

    # Directed call/require/autoload edges
    dir_edges: dict[tuple[int, int], float] = defaultdict(float)
    call_adj: list[dict[int, float]] = [defaultdict(float) for _ in range(n)]
    dark_matter_node_counts = [sum(f.dark_matter_counts.values()) for f in facts_list]
    dark_matter_edges: list[tuple[int, int, str, str]] = []
    ext_utils: Counter[str] = Counter()

    for f in facts_list:
        u = f.node_id
        for util in f.external_utils:
            ext_utils[util] += 1

        for feat in f.requires:
            v = feature_to_id.get(feat)
            if v is None:
                v = stem_to_id.get(feat)
            if v is not None and v != u:
                dir_edges[(u, v)] += 3.0

        for fn_sym, file_str in f.autoloads:
            v = fn_to_id.get(fn_sym)
            if v is None:
                norm = file_str[:-3] if file_str.endswith(".el") else file_str
                v = stem_to_id.get(norm)
            if v is not None and v != u:
                dir_edges[(u, v)] += 2.0

        for sym, count in f.called_syms.items():
            v = fn_to_id.get(sym)
            if v is not None and v != u:
                dir_edges[(u, v)] += 1.0 + math.log1p(count)

        for dm_kind, target_sym in f.dark_matter_targets:
            v = fn_to_id.get(target_sym)
            if v is None and target_sym in var_decls:
                v = var_decls[target_sym][0]
            if v is not None and v != u:
                dark_matter_edges.append((u, v, dm_kind, target_sym))

    # Build symmetrized call adjacency and degree stats
    in_sets: list[set[int]] = [set() for _ in range(n)]
    out_sets: list[set[int]] = [set() for _ in range(n)]
    for (u, v), w in dir_edges.items():
        call_adj[u][v] += w
        call_adj[v][u] += w
        in_sets[v].add(u)
        out_sets[u].add(v)

    fan_in = [len(s) for s in in_sets]
    fan_out = [len(s) for s in out_sets]
    hub_nodes = detect_omnipresent_hubs(fan_in, fan_out, n)

    # Shared mutable state hyperedges (defvar / defvar-local / defcustom)
    # Skip defconst (immutable) and require >= 2 files touching the variable
    # with at least 1 write site.
    var_pins: dict[str, set[int]] = defaultdict(set)
    var_writers: dict[str, set[int]] = defaultdict(set)
    for f in facts_list:
        u = f.node_id
        for vname in f.var_writes:
            if vname in var_decls and var_decls[vname][1] != "defconst":
                var_pins[vname].add(u)
                var_writers[vname].add(u)
        for vname in f.var_reads:
            if vname in var_decls and var_decls[vname][1] != "defconst":
                var_pins[vname].add(u)

    hyperedges: list[Hyperedge] = []
    net_id = 0
    for vname in sorted(var_pins):
        pins = sorted(var_pins[vname])
        writers = var_writers[vname]
        if len(pins) >= 2 and writers:
            decl_file, vkind = var_decls[vname]
            # Weight multi-writer mutable globals higher (data-gravity risk)
            weight = 1.0 + 0.5 * max(0, len(writers) - 1)
            if vkind == "defvar-local":
                weight *= 1.15
            hyperedges.append(
                Hyperedge(
                    net_id=net_id,
                    name=vname,
                    kind=vkind,
                    decl_file=decl_file,
                    pins=pins,
                    writers=set(writers),
                    weight=round(weight, 3),
                )
            )
            net_id += 1

    # Map Git co-change edges onto node indices
    cochange_edges: dict[tuple[int, int], tuple[int, float]] = {}
    cochange_adj: list[dict[int, float]] = [defaultdict(float) for _ in range(n)]
    for (pa, pb), (sup, jacc) in cochange_edges_by_path.items():
        ua = path_to_id.get(pa)
        ub = path_to_id.get(pb)
        if ua is None or ub is None or ua == ub:
            continue
        key = (ua, ub) if ua < ub else (ub, ua)
        cochange_edges[key] = (sup, jacc)
        w = sup * (0.5 + jacc)
        cochange_adj[ua][ub] += w
        cochange_adj[ub][ua] += w

    # Identify completely isolated non-hub nodes (no call, hyperedge, or cochange)
    hub_set = set(hub_nodes)
    has_signal = [False] * n
    for (u, v) in dir_edges:
        if u not in hub_set and v not in hub_set:
            has_signal[u] = True
            has_signal[v] = True
    for (u, v) in cochange_edges:
        if u not in hub_set and v not in hub_set:
            has_signal[u] = True
            has_signal[v] = True
    for he in hyperedges:
        active = [u for u in he.pins if u not in hub_set]
        if len(active) >= 2:
            for u in active:
                has_signal[u] = True
    isolated_nodes = [i for i in range(n) if i not in hub_set and not has_signal[i]]

    return SubsystemGraph(
        name=name,
        node_names=node_names,
        node_paths=node_paths,
        node_layers=node_layers,
        dir_edges=dict(dir_edges),
        call_adj=[dict(d) for d in call_adj],
        hyperedges=hyperedges,
        cochange_edges=cochange_edges,
        cochange_adj=[dict(d) for d in cochange_adj],
        dark_matter_node_counts=dark_matter_node_counts,
        dark_matter_edges=dark_matter_edges,
        external_util_counts=dict(ext_utils.most_common(15)),
        fan_in=fan_in,
        fan_out=fan_out,
        hub_nodes=hub_nodes,
        isolated_nodes=isolated_nodes,
        parse_errors=sum(1 for f in facts_list if f.parse_error is not None),
        git_stats=git_stats,
    )


# ---------------------------------------------------------------------------
# Graph connectivity & evaluation metrics
# ---------------------------------------------------------------------------

def _connected_components(nodes: set[int], adj: list[dict[int, float]]) -> list[list[int]]:
    seen: set[int] = set()
    comps: list[list[int]] = []
    for start in sorted(nodes):
        if start in seen:
            continue
        q: deque[int] = deque([start])
        seen.add(start)
        comp: list[int] = []
        while q:
            u = q.popleft()
            comp.append(u)
            for v in adj[u]:
                if v in nodes and v not in seen:
                    seen.add(v)
                    q.append(v)
        comps.append(comp)
    return comps


def build_combined_adj(
    graph: SubsystemGraph,
    node_set: set[int],
    w_call: float = 1.0,
    w_cochange: float = 1.0,
    w_hyper: float = 1.0,
) -> list[dict[int, float]]:
    """Build combined undirected multi-signal adjacency for connectivity/Leiden."""
    n = graph.n
    adj: list[dict[int, float]] = [defaultdict(float) for _ in range(n)]

    # Median positive call weight used to normalize co-change scale fairly
    call_weights = [
        w for (u, v), w in graph.dir_edges.items() if u in node_set and v in node_set and w > 0
    ]
    med_call = statistics.median(call_weights) if call_weights else 1.0

    co_weights = [
        sup * (0.5 + jacc)
        for (u, v), (sup, jacc) in graph.cochange_edges.items()
        if u in node_set and v in node_set
    ]
    med_co = statistics.median(co_weights) if co_weights else 1.0
    co_scale = (med_call / med_co) if med_co > 0 else 1.0

    if w_call > 0:
        for u in node_set:
            for v, w in graph.call_adj[u].items():
                if v in node_set and u < v:
                    cw = w_call * w
                    adj[u][v] += cw
                    adj[v][u] += cw

    if w_cochange > 0:
        for (u, v), (sup, jacc) in graph.cochange_edges.items():
            if u in node_set and v in node_set:
                cw = w_cochange * sup * (0.5 + jacc) * co_scale
                adj[u][v] += cw
                adj[v][u] += cw

    if w_hyper > 0:
        # Mild clique hint for connectivity checks; exact (lambda - 1) governs
        # move deltas and Pareto scoring.
        for he in graph.hyperedges:
            pins = [u for u in he.pins if u in node_set]
            m = len(pins)
            if m < 2 or m > 18:
                continue
            hw = w_hyper * (he.weight * med_call) / max(1, m - 1)
            for i in range(m):
                a = pins[i]
                for j in range(i + 1, m):
                    b = pins[j]
                    adj[a][b] += hw
                    adj[b][a] += hw

    return [dict(d) for d in adj]


def evaluate_partition(
    graph: SubsystemGraph,
    partition: dict[int, int],
    clustering_adj: list[dict[int, float]] | None = None,
) -> PartitionMetrics:
    """Evaluate a partition across all structural, hyperedge, co-change, and balance metrics."""
    node_set = set(partition.keys())
    clusters_map: dict[int, list[int]] = defaultdict(list)
    for u, cid in partition.items():
        clusters_map[cid].append(u)

    ordered_cids = sorted(clusters_map.keys())
    cluster_lists = [sorted(clusters_map[cid]) for cid in ordered_cids]
    k = len(cluster_lists)
    n_eval = len(node_set)

    # TurboMQ (weighted and unweighted) over directed call edges inside node_set
    mu_w: dict[int, float] = defaultdict(float)
    eps_w: dict[int, float] = defaultdict(float)
    mu_u: dict[int, float] = defaultdict(float)
    eps_u: dict[int, float] = defaultdict(float)
    cut_call_w = 0.0
    total_call_w = 0.0

    for (u, v), w in graph.dir_edges.items():
        if u not in node_set or v not in node_set or u == v:
            continue
        cu = partition[u]
        cv = partition[v]
        total_call_w += w
        if cu == cv:
            mu_w[cu] += w
            mu_u[cu] += 1.0
        else:
            cut_call_w += w
            eps_w[cu] += w
            eps_w[cv] += w
            eps_u[cu] += 1.0
            eps_u[cv] += 1.0

    turbomq_w = 0.0
    turbomq_u = 0.0
    for cid in ordered_cids:
        dw = mu_w[cid] + 0.5 * eps_w[cid]
        if dw > 0:
            turbomq_w += mu_w[cid] / dw
        du = mu_u[cid] + 0.5 * eps_u[cid]
        if du > 0:
            turbomq_u += mu_u[cid] / du

    icp = (cut_call_w / total_call_w) if total_call_w > 0 else 0.0

    # Exact KaHyPar (lambda - 1) connectivity metric for shared-state hyperedges
    active_nets = 0
    cut_nets = 0
    lam_minus_1 = 0
    weighted_lam_minus_1 = 0.0
    broken_writer_nets = 0
    for he in graph.hyperedges:
        pins = [u for u in he.pins if u in node_set]
        if len(pins) < 2:
            continue
        active_nets += 1
        blocks = {partition[u] for u in pins}
        lam = len(blocks)
        if lam > 1:
            cut_nets += 1
            lam_minus_1 += lam - 1
            weighted_lam_minus_1 += he.weight * (lam - 1)
        writer_blocks = {partition[u] for u in he.writers if u in node_set}
        if len(writer_blocks) > 1:
            broken_writer_nets += 1

    # Evolutionary Git co-change breakage
    total_co_pairs = 0
    broken_co_pairs = 0
    total_co_sup = 0
    broken_co_sup = 0
    for (u, v), (sup, _jacc) in graph.cochange_edges.items():
        if u not in node_set or v not in node_set:
            continue
        total_co_pairs += 1
        total_co_sup += sup
        if partition[u] != partition[v]:
            broken_co_pairs += 1
            broken_co_sup += sup
    broken_co_ratio = (broken_co_sup / total_co_sup) if total_co_sup > 0 else 0.0

    # NED (Mono2Micro Non-Extreme Distribution) scaled to target ideal size
    ideal = (n_eval / k) if k > 0 else 1.0
    low = max(1, int(math.floor(0.5 * ideal + 1e-9)))
    high = max(low + 1, int(math.ceil(1.5 * ideal - 1e-9)))
    if n_eval <= 12 and k >= 2:
        # Ensure small graphs (e.g., 3+2) treat balanced splits as non-extreme
        low = max(1, int(math.floor(0.6 * ideal + 1e-9)))
        high = max(2, int(math.ceil(1.4 * ideal - 1e-9)))
    non_extreme_nodes = sum(len(c) for c in cluster_lists if low <= len(c) <= high)
    ned = (non_extreme_nodes / n_eval) if n_eval > 0 else 0.0
    max_cluster_ratio = (max((len(c) for c in cluster_lists), default=0) / n_eval) if n_eval > 0 else 0.0

    # Connectivity checks (clustering graph AND call graph)
    check_adj = clustering_adj if clustering_adj is not None else graph.call_adj
    disc_cluster_graph = 0
    disc_call_graph = 0
    badly_conn_call = 0
    for clist in cluster_lists:
        if len(clist) <= 1:
            continue
        cset = set(clist)
        if len(_connected_components(cset, check_adj)) > 1:
            disc_cluster_graph += 1
        call_comps = _connected_components(cset, graph.call_adj)
        if len(call_comps) > 1:
            disc_call_graph += 1
        else:
            # Check for internal articulation/weakly attached nodes (degree <= 0 already caught)
            # or low internal edge density (< 1 edge per node - 1 -> impossible if connected;
            # flag if largest core degree share is brittle on >= 4-node clusters).
            if len(clist) >= 4:
                internal_edges = sum(
                    1
                    for u in cset
                    for v in graph.call_adj[u]
                    if v in cset and u < v
                )
                if internal_edges == len(clist) - 1:
                    # Tree-like cluster (every edge is a bridge)
                    badly_conn_call += 1

    # Horizontal-layer trap detection:
    # A cluster of size >= 2 whose members share one non-core framework layer
    # while cross-cluster hyperedge/co-change coupling strictly exceeds internal.
    horiz_clusters: list[int] = []
    for c_idx, clist in enumerate(cluster_lists):
        if len(clist) < 2:
            continue
        layers = {graph.node_layers[u] for u in clist}
        if len(layers) == 1:
            layer = next(iter(layers))
            if layer in ("api", "service", "store", "ui", "backend"):
                cset = set(clist)
                internal_co = sum(
                    sup
                    for (u, v), (sup, _) in graph.cochange_edges.items()
                    if u in cset and v in cset
                )
                external_co = sum(
                    sup
                    for (u, v), (sup, _) in graph.cochange_edges.items()
                    if (u in cset) ^ (v in cset) and u in node_set and v in node_set
                )
                cut_he_touch = sum(
                    1
                    for he in graph.hyperedges
                    if any(u in cset for u in he.pins)
                    and any(u in node_set and u not in cset for u in he.pins)
                )
                int_he_touch = sum(
                    1
                    for he in graph.hyperedges
                    if sum(1 for u in he.pins if u in cset) >= 2
                    and all(u in cset for u in he.pins if u in node_set)
                )
                if (external_co > internal_co) or (cut_he_touch > int_he_touch):
                    horiz_clusters.append(c_idx)

    # Hub leakage and dark-matter edge cuts
    hub_set = set(graph.hub_nodes)
    hub_in_clusters = sum(1 for u in node_set if u in hub_set)
    dm_total = 0
    dm_cut = 0
    for src, dst, _kind, _sym in graph.dark_matter_edges:
        if src in node_set and dst in node_set:
            dm_total += 1
            if partition[src] != partition[dst]:
                dm_cut += 1

    return PartitionMetrics(
        k=k,
        node_count=n_eval,
        cluster_sizes=[len(c) for c in cluster_lists],
        clusters=[[graph.node_names[u] for u in c] for c in cluster_lists],
        turbomq_weighted=turbomq_w,
        turbomq_weighted_norm=(turbomq_w / k) if k > 0 else 0.0,
        turbomq_unweighted=turbomq_u,
        turbomq_unweighted_norm=(turbomq_u / k) if k > 0 else 0.0,
        icp=icp,
        cut_call_weight=cut_call_w,
        total_call_weight=total_call_w,
        active_hyperedges=active_nets,
        cut_hyperedges=cut_nets,
        lambda_minus_1=lam_minus_1,
        weighted_lambda_minus_1=weighted_lam_minus_1,
        broken_writer_hyperedges=broken_writer_nets,
        total_cochange_pairs=total_co_pairs,
        broken_cochange_pairs=broken_co_pairs,
        broken_cochange_support=broken_co_sup,
        total_cochange_support=total_co_sup,
        broken_cochange_ratio=broken_co_ratio,
        ned=ned,
        size_balance_ned=1.0 - ned,
        max_cluster_ratio=max_cluster_ratio,
        disconnected_clusters_clustering_graph=disc_cluster_graph,
        disconnected_clusters_call_graph=disc_call_graph,
        badly_connected_clusters_call_graph=badly_conn_call,
        horizontal_layer_violation=bool(horiz_clusters),
        horizontal_violation_clusters=horiz_clusters,
        hub_in_clusters_count=hub_in_clusters,
        dark_matter_edges_cut=dm_cut,
        dark_matter_edges_total=dm_total,
    )


# ---------------------------------------------------------------------------
# Baseline 1: Naive Louvain (Blondel et al., 2008) — NO refinement phase
# ---------------------------------------------------------------------------

def run_naive_louvain(
    adj: list[dict[int, float]],
    nodes: list[int],
    resolution: float = 1.0,
    seed: int = 42,
    max_levels: int = 10,
    max_passes: int = 30,
) -> dict[int, int]:
    """Faithful Naive Louvain modularity maximization without Leiden refinement.

    Operates on the supplied undirected adjacency matrix over `nodes`. Can
    produce internally disconnected communities when a bridge vertex moves out
    (Traag et al., 2019).
    """
    if not nodes:
        return {}
    rng = random.Random(seed)
    node_set = set(nodes)
    # Build compressed graph 0..m-1
    orig_to_cur = {u: idx for idx, u in enumerate(nodes)}
    m_nodes = len(nodes)
    cur_adj: list[dict[int, float]] = [defaultdict(float) for _ in range(m_nodes)]
    for u in nodes:
        iu = orig_to_cur[u]
        for v, w in adj[u].items():
            if v in node_set and w > 0:
                cur_adj[iu][orig_to_cur[v]] += w

    # Map each original node to its current super-node index
    membership = list(range(m_nodes))

    for _level in range(max_levels):
        sz = len(cur_adj)
        deg = [sum(d.values()) for d in cur_adj]
        two_m = sum(deg)
        if two_m <= 1e-12:
            break

        comm = list(range(sz))
        comm_tot = list(deg)
        improved_any = False

        for _pass in range(max_passes):
            order = list(range(sz))
            rng.shuffle(order)
            moved = False
            for u in order:
                c_old = comm[u]
                ku = deg[u]
                if ku <= 0:
                    continue
                # Weight from u to each neighboring community
                nbr_w: dict[int, float] = defaultdict(float)
                self_w = cur_adj[u].get(u, 0.0)
                for v, w in cur_adj[u].items():
                    if v != u:
                        nbr_w[comm[v]] += w

                comm_tot[c_old] -= ku
                best_c = c_old
                # Gain of returning to c_old (baseline)
                best_gain = nbr_w.get(c_old, 0.0) - resolution * (ku * comm_tot[c_old]) / two_m

                for c_cand, kw in nbr_w.items():
                    if c_cand == c_old:
                        continue
                    gain = kw - resolution * (ku * comm_tot[c_cand]) / two_m
                    if gain > best_gain + 1e-12:
                        best_gain = gain
                        best_c = c_cand

                comm[u] = best_c
                comm_tot[best_c] += ku
                if best_c != c_old:
                    moved = True
                    improved_any = True
                _ = self_w
            if not moved:
                break

        if not improved_any:
            break

        # Renumber communities densely and aggregate
        uniq = sorted(set(comm))
        if len(uniq) == sz:
            break
        remap = {c: idx for idx, c in enumerate(uniq)}
        new_sz = len(uniq)
        new_adj: list[dict[int, float]] = [defaultdict(float) for _ in range(new_sz)]
        for u in range(sz):
            cu = remap[comm[u]]
            for v, w in cur_adj[u].items():
                cv = remap[comm[v]]
                new_adj[cu][cv] += w
        membership = [remap[comm[c]] for c in membership]
        cur_adj = new_adj

    # Dense renumbering of final communities
    uniq_final = sorted(set(membership))
    final_map = {c: idx for idx, c in enumerate(uniq_final)}
    return {nodes[i]: final_map[membership[i]] for i in range(m_nodes)}


# ---------------------------------------------------------------------------
# fLP Leiden-refined + exact KaHyPar (lambda - 1) hypergraph solver
# ---------------------------------------------------------------------------

def _is_cluster_connected_without(
    cluster: set[int],
    removed: int,
    adj: list[dict[int, float]],
) -> bool:
    rem = cluster - {removed}
    if len(rem) <= 1:
        return True
    start = next(iter(rem))
    seen = {start}
    q: deque[int] = deque([start])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v in rem and v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen) == len(rem)


def _leiden_refine_partition(
    parent_comm: dict[int, int],
    adj: list[dict[int, float]],
    nodes: list[int],
    resolution: float,
    rng: random.Random,
) -> dict[int, int]:
    """Leiden refinement phase (Traag et al., 2019).

    Inside each parent community, rebuilds well-connected sub-communities from
    singletons so every resulting refined community is guaranteed internally
    connected.
    """
    node_set = set(nodes)
    by_parent: dict[int, list[int]] = defaultdict(list)
    for u in nodes:
        by_parent[parent_comm[u]].append(u)

    two_m = sum(w for u in nodes for v, w in adj[u].items() if v in node_set and u != v)
    if two_m <= 1e-12:
        return {u: i for i, u in enumerate(nodes)}

    next_cid = 0
    refined: dict[int, int] = {}

    for _pc, members in sorted(by_parent.items()):
        mset = set(members)
        if len(members) <= 1:
            for u in members:
                refined[u] = next_cid
                next_cid += 1
            continue

        # Start every node as its own refined singleton community
        local_comm: dict[int, int] = {}
        local_nodes: dict[int, set[int]] = {}
        local_vol: dict[int, float] = {}
        for u in members:
            cid = next_cid
            next_cid += 1
            local_comm[u] = cid
            local_nodes[cid] = {u}
            local_vol[cid] = sum(w for v, w in adj[u].items() if v in mset and v != u)

        # Total degree inside parent community
        parent_vol = sum(local_vol.values())
        order = list(members)
        rng.shuffle(order)

        for u in order:
            c_old = local_comm[u]
            if len(local_nodes[c_old]) != 1:
                continue  # only merge singletons, matching Leiden refinement
            ku = local_vol[c_old]
            # Find well-connected candidate sub-communities inside same parent
            nbr_w: dict[int, float] = defaultdict(float)
            for v, w in adj[u].items():
                if v in mset and v != u:
                    cv = local_comm[v]
                    if cv != c_old:
                        nbr_w[cv] += w
            if not nbr_w:
                continue

            best_c = c_old
            best_score = 0.0
            for c_cand, cut_w in nbr_w.items():
                vol_cand = local_vol[c_cand]
                # Well-connectedness gate (gamma-weighted internal cut threshold)
                gain = cut_w - resolution * (ku * vol_cand) / max(1e-12, two_m)
                if parent_vol > 0 and cut_w >= 0.05 * ku and gain > best_score + 1e-12:
                    best_score = gain
                    best_c = c_cand

            if best_c != c_old:
                local_nodes[best_c].add(u)
                local_vol[best_c] += ku
                local_nodes.pop(c_old, None)
                local_vol.pop(c_old, None)
                local_comm[u] = best_c

        for u, cid in local_comm.items():
            refined[u] = cid

    # Dense renumbering
    uniq = sorted(set(refined.values()))
    remap = {c: i for i, c in enumerate(uniq)}
    return {u: remap[refined[u]] for u in nodes}


def run_leiden(
    adj: list[dict[int, float]],
    nodes: list[int],
    resolution: float = 1.0,
    seed: int = 42,
    max_passes: int = 25,
) -> dict[int, int]:
    """Leiden community detection (local move + refinement + connected repair)."""
    if not nodes:
        return {}
    rng = random.Random(seed)
    node_set = set(nodes)
    deg = {u: sum(w for v, w in adj[u].items() if v in node_set and v != u) for u in nodes}
    two_m = sum(deg.values())
    if two_m <= 1e-12:
        return {u: i for i, u in enumerate(nodes)}

    # Phase 1: fast local moving
    comm = {u: i for i, u in enumerate(nodes)}
    comm_tot = {comm[u]: deg[u] for u in nodes}

    for _ in range(max_passes):
        order = list(nodes)
        rng.shuffle(order)
        moved = False
        for u in order:
            c_old = comm[u]
            ku = deg[u]
            if ku <= 0:
                continue
            nbr_w: dict[int, float] = defaultdict(float)
            for v, w in adj[u].items():
                if v in node_set and v != u:
                    nbr_w[comm[v]] += w
            comm_tot[c_old] -= ku
            best_c = c_old
            best_gain = nbr_w.get(c_old, 0.0) - resolution * (ku * comm_tot[c_old]) / two_m
            for c_cand, kw in nbr_w.items():
                if c_cand == c_old:
                    continue
                gain = kw - resolution * (ku * comm_tot[c_cand]) / two_m
                if gain > best_gain + 1e-12:
                    best_gain = gain
                    best_c = c_cand
            comm[u] = best_c
            comm_tot[best_c] = comm_tot.get(best_c, 0.0) + ku
            if best_c != c_old:
                moved = True
        if not moved:
            break

    # Phase 2: Leiden refinement guarantees internal connectivity
    refined = _leiden_refine_partition(comm, adj, nodes, resolution, rng)

    # Phase 3: merge refined sub-communities back together ONLY when they remain
    # connected and improve modularity (prevents over-fragmentation).
    uniq = sorted(set(refined.values()))
    clusters: dict[int, set[int]] = {c: set() for c in uniq}
    for u, c in refined.items():
        clusters[c].add(u)
    ctot = {c: sum(deg[u] for u in ms) for c, ms in clusters.items()}

    merged_any = True
    while merged_any and len(clusters) > 1:
        merged_any = False
        best_pair: tuple[int, int] | None = None
        best_gain = 1e-12
        cids = sorted(clusters.keys())
        for i in range(len(cids)):
            ca = cids[i]
            for j in range(i + 1, len(cids)):
                cb = cids[j]
                cut_ab = sum(
                    w for u in clusters[ca] for v, w in adj[u].items() if v in clusters[cb]
                )
                if cut_ab <= 0:
                    continue
                gain = cut_ab - resolution * (ctot[ca] * ctot[cb]) / two_m
                if gain > best_gain:
                    best_gain = gain
                    best_pair = (ca, cb)
        if best_pair is not None:
            ca, cb = best_pair
            clusters[ca] |= clusters[cb]
            ctot[ca] += ctot[cb]
            del clusters[cb]
            del ctot[cb]
            merged_any = True

    return _repair_connectivity_and_renumber(clusters, adj, nodes)


def _repair_connectivity_and_renumber(
    clusters: dict[int, set[int]],
    adj: list[dict[int, float]],
    nodes: list[int],
) -> dict[int, int]:
    """Guarantee every returned cluster has strictly 1 connected component."""
    node_set = set(nodes)
    new_clusters: list[set[int]] = []
    for cid in sorted(clusters.keys()):
        cset = clusters[cid] & node_set
        if not cset:
            continue
        comps = _connected_components(cset, adj)
        for comp in comps:
            new_clusters.append(set(comp))
    part: dict[int, int] = {}
    for idx, cset in enumerate(new_clusters):
        for u in cset:
            part[u] = idx
    return part


def _coerce_k_clusters(
    init_part: dict[int, int],
    target_k: int,
    graph: SubsystemGraph,
    combined_adj: list[dict[int, float]],
    w_call: float,
    w_hyper: float,
    w_cochange: float,
    w_balance: float,
) -> dict[int, int]:
    """Adjust partition to target_k clusters while preserving connectivity."""
    nodes = sorted(init_part.keys())
    if not nodes or target_k <= 0:
        return init_part
    target_k = max(1, min(target_k, len(nodes)))

    clusters: dict[int, set[int]] = defaultdict(set)
    for u, c in init_part.items():
        clusters[c].add(u)

    # Precompute node -> active hyperedges for exact (lambda - 1) deltas
    node_set = set(nodes)
    active_hes: list[tuple[Hyperedge, list[int]]] = []
    node_to_hes: dict[int, list[int]] = defaultdict(list)
    for he in graph.hyperedges:
        pins = [u for u in he.pins if u in node_set]
        if len(pins) >= 2:
            idx = len(active_hes)
            active_hes.append((he, pins))
            for u in pins:
                node_to_hes[u].append(idx)

    # If too few clusters, repeatedly split the largest/lowest-cohesion cluster
    # using a 2-way connected cut (BFS bisection from highest-degree vs farthest).
    next_cid = max(clusters.keys(), default=0) + 1
    while len(clusters) < target_k:
        splittable = [cid for cid, cs in clusters.items() if len(cs) >= 2]
        if not splittable:
            break
        # Pick largest cluster
        pick = max(splittable, key=lambda c: len(clusters[c]))
        cset = clusters[pick]
        comps = _connected_components(cset, combined_adj)
        if len(comps) > 1:
            part_a = set(comps[0])
            part_b = cset - part_a
        else:
            # Farthest-node BFS seed split inside cset
            s0 = min(cset, key=lambda u: sum(combined_adj[u].get(v, 0.0) for v in cset))
            q: deque[int] = deque([s0])
            dist: dict[int, int] = {s0: 0}
            while q:
                u = q.popleft()
                for v in combined_adj[u]:
                    if v in cset and v not in dist:
                        dist[v] = dist[u] + 1
                        q.append(v)
            s1 = max(dist, key=lambda u: dist[u])
            part_a = {s0}
            part_b = {s1}
            rem = set(cset) - {s0, s1}
            # Grow connected seeds greedily maximizing internal attraction
            while rem:
                best_u = None
                best_side = 0
                best_score = -1e18
                for u in rem:
                    conn_a = sum(combined_adj[u].get(v, 0.0) for v in part_a)
                    conn_b = sum(combined_adj[u].get(v, 0.0) for v in part_b)
                    if conn_a > 0:
                        sc = conn_a - conn_b - 0.1 * (len(part_a) - len(part_b))
                        if sc > best_score:
                            best_score = sc
                            best_u = u
                            best_side = 0
                    if conn_b > 0:
                        sc = conn_b - conn_a - 0.1 * (len(part_b) - len(part_a))
                        if sc > best_score:
                            best_score = sc
                            best_u = u
                            best_side = 1
                if best_u is None:
                    best_u = next(iter(rem))
                    best_side = 0 if len(part_a) <= len(part_b) else 1
                if best_side == 0:
                    part_a.add(best_u)
                else:
                    part_b.add(best_u)
                rem.remove(best_u)
        clusters[pick] = part_a
        clusters[next_cid] = part_b
        next_cid += 1

    # If too many clusters, merge connected pairs minimizing total cut/balance penalty
    n_eval = len(nodes)
    ideal = n_eval / target_k
    while len(clusters) > target_k:
        cids = sorted(clusters.keys())
        best_pair: tuple[int, int] | None = None
        best_score = -1e18
        # Prefer merging adjacent clusters first
        for i in range(len(cids)):
            ca = cids[i]
            sa = clusters[ca]
            for j in range(i + 1, len(cids)):
                cb = cids[j]
                sb = clusters[cb]
                adj_w = sum(
                    combined_adj[u].get(v, 0.0) for u in sa for v in sb
                )
                if adj_w <= 0:
                    continue
                # Shared hyperedges saved by merging ca and cb
                he_saved = 0.0
                for he, pins in active_hes:
                    has_a = any(u in sa for u in pins)
                    has_b = any(u in sb for u in pins)
                    if has_a and has_b:
                        he_saved += he.weight
                bal_pen = abs((len(sa) + len(sb)) - ideal) / max(1.0, ideal)
                score = adj_w + w_hyper * he_saved * 2.0 - w_balance * bal_pen * 3.0
                if score > best_score:
                    best_score = score
                    best_pair = (ca, cb)
        if best_pair is None:
            # Graph itself has > target_k disconnected components; merge smallest pair
            # only if forced? No: stop merging rather than fabricate a disconnected cluster!
            break
        ca, cb = best_pair
        clusters[ca] |= clusters[cb]
        del clusters[cb]

    # Exact (lambda - 1) + multi-signal boundary refinement with connectivity lock
    part: dict[int, int] = {}
    for cid, cset in clusters.items():
        for u in cset:
            part[u] = cid

    # Normalization constants so weights behave uniformly across small/large subsystems
    total_call = sum(
        w for (u, v), w in graph.dir_edges.items() if u in node_set and v in node_set and u != v
    ) or 1.0
    total_co = sum(
        sup for (u, v), (sup, _) in graph.cochange_edges.items() if u in node_set and v in node_set
    ) or 1.0
    total_he_w = sum(he.weight for he, _ in active_hes) or 1.0

    def he_block_counts(he_idx: int) -> Counter[int]:
        _he, pins = active_hes[he_idx]
        return Counter(part[u] for u in pins)

    he_counts = [he_block_counts(i) for i in range(len(active_hes))]

    for _pass in range(20):
        improved = False
        for u in nodes:
            c_old = part[u]
            if len(clusters[c_old]) <= 1:
                continue
            # Neighboring clusters only (preserves connectivity of destination)
            cand_cids = {
                part[v]
                for v in combined_adj[u]
                if v in node_set and part[v] != c_old
            }
            if not cand_cids:
                continue
            # Must not disconnect source cluster
            if not _is_cluster_connected_without(clusters[c_old], u, combined_adj):
                continue

            best_c = c_old
            best_delta = 1e-9  # strictly better objective (higher is better)

            for c_new in sorted(cand_cids):
                # Delta call locality (positive = saves cut call weight)
                d_call = (
                    sum(graph.call_adj[u].get(v, 0.0) for v in clusters[c_new])
                    - sum(graph.call_adj[u].get(v, 0.0) for v in clusters[c_old] if v != u)
                ) / total_call

                # Delta co-change locality (positive = saves broken co-change support)
                d_co = 0.0
                for v in graph.cochange_adj[u]:
                    if v not in node_set or v == u:
                        continue
                    key = (u, v) if u < v else (v, u)
                    sup = graph.cochange_edges[key][0]
                    if part[v] == c_new:
                        d_co += sup
                    elif part[v] == c_old:
                        d_co -= sup
                d_co /= total_co

                # Exact KaHyPar (lambda - 1) delta (positive = reduces cut lambda - 1)
                d_he = 0.0
                for he_idx in node_to_hes.get(u, ()):
                    cnt = he_counts[he_idx]
                    he_w = active_hes[he_idx][0].weight
                    # Leaving c_old frees 1 block iff u was the sole pin in c_old
                    if cnt[c_old] == 1:
                        d_he += he_w
                    # Entering c_new adds 1 block iff c_new currently has 0 pins
                    if cnt[c_new] == 0:
                        d_he -= he_w
                d_he /= total_he_w

                # Size balance delta (positive = moves sizes closer to ideal)
                old_sz = len(clusters[c_old])
                new_sz = len(clusters[c_new])
                old_err = abs(old_sz - ideal) + abs(new_sz - ideal)
                new_err = abs((old_sz - 1) - ideal) + abs((new_sz + 1) - ideal)
                d_bal = (old_err - new_err) / max(1.0, n_eval)

                delta = (
                    w_call * d_call
                    + w_cochange * d_co
                    + w_hyper * d_he
                    + w_balance * d_bal
                )
                if delta > best_delta:
                    best_delta = delta
                    best_c = c_new

            if best_c != c_old:
                clusters[c_old].remove(u)
                clusters[best_c].add(u)
                for he_idx in node_to_hes.get(u, ()):
                    cnt = he_counts[he_idx]
                    cnt[c_old] -= 1
                    if cnt[c_old] == 0:
                        del cnt[c_old]
                    cnt[best_c] += 1
                part[u] = best_c
                improved = True
        if not improved:
            break

    return _repair_connectivity_and_renumber(clusters, combined_adj, nodes)


def _dominates(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
    """True if minimization objective vector `a` Pareto-dominates `b`."""
    return all(x <= y + 1e-12 for x, y in zip(a, b)) and any(x < y - 1e-12 for x, y in zip(a, b))


def _pareto_filter_and_select(
    candidates: list[tuple[str, PartitionMetrics]],
    max_options: int = 5,
) -> list[dict[str, Any]]:
    """Filter candidates to the 4-objective non-dominated Pareto front.

    Objectives (all minimized):
      (icp, weighted_lambda_minus_1, broken_cochange_ratio, size_balance_ned)
    Hard filter: prefers candidates with 0 disconnected clusters on clustering graph.
    """
    if not candidates:
        return []

    # Strictly enforce 0 disconnected clusters whenever any valid candidate exists
    connected = [c for c in candidates if c[1].disconnected_clusters_clustering_graph == 0]
    pool = connected if connected else candidates

    def obj(m: PartitionMetrics) -> tuple[float, float, float, float]:
        return (m.icp, m.weighted_lambda_minus_1, m.broken_cochange_ratio, m.size_balance_ned)

    front: list[tuple[str, PartitionMetrics, tuple[float, float, float, float]]] = []
    for label, m in pool:
        ov = obj(m)
        if any(_dominates(obj(om), ov) for _, om in pool):
            continue
        front.append((label, m, ov))

    # Sort deterministically by (k, weighted_lambda_minus_1, icp)
    front.sort(key=lambda item: (item[1].k, item[1].weighted_lambda_minus_1, item[1].icp))

    if len(front) <= max_options:
        selected = front
    else:
        # Compute normalized distance to ideal point (0,0,0,0) over front ranges
        mins = [min(item[2][d] for item in front) for d in range(4)]
        maxs = [max(item[2][d] for item in front) for d in range(4)]

        def norm_dist(ov: tuple[float, float, float, float]) -> float:
            s = 0.0
            for d in range(4):
                span = maxs[d] - mins[d]
                val = (ov[d] - mins[d]) / span if span > 1e-12 else 0.0
                s += val * val
            return math.sqrt(s)

        picked_idxs: list[int] = []
        # Include best extreme on each objective
        for d in range(4):
            best_i = min(range(len(front)), key=lambda i: (front[i][2][d], front[i][1].k))
            if best_i not in picked_idxs:
                picked_idxs.append(best_i)
        # Fill remaining slots by knee distance
        for i in sorted(range(len(front)), key=lambda idx: norm_dist(front[idx][2])):
            if len(picked_idxs) >= max_options:
                break
            if i not in picked_idxs:
                picked_idxs.append(i)
        selected = [front[i] for i in picked_idxs]

    # Mark the single knee recommendation
    mins = [min(item[2][d] for item in selected) for d in range(4)]
    maxs = [max(item[2][d] for item in selected) for d in range(4)]

    def knee_score(item: tuple[str, PartitionMetrics, tuple[float, float, float, float]]) -> tuple[float, float, float]:
        s = 0.0
        for d in range(4):
            span = maxs[d] - mins[d]
            val = (item[2][d] - mins[d]) / span if span > 1e-12 else 0.0
            s += val * val
        return (math.sqrt(s), item[1].weighted_lambda_minus_1, -item[1].turbomq_weighted_norm)

    best_idx = min(range(len(selected)), key=lambda i: knee_score(selected[i]))

    out: list[dict[str, Any]] = []
    for i, (label, m, ov) in enumerate(selected):
        d = m.to_dict()
        d["profile"] = label
        d["is_knee_recommendation"] = (i == best_idx)
        d["objectives"] = {
            "cut_calls_icp": round(ov[0], 4),
            "shared_defvar_weighted_lambda_minus_1": round(ov[1], 4),
            "broken_cochange_ratio": round(ov[2], 4),
            "size_balance_ned": round(ov[3], 4),
        }
        out.append(d)
    return out


def solve_pareto_flp(
    graph: SubsystemGraph,
    k_values: tuple[int, ...] = (2, 3, 4, 5, 6),
    seed: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run the fLP Leiden + Hub-Stripped + Weighted Hypergraph + Co-Change Pareto Solver."""
    hub_set = set(graph.hub_nodes)
    iso_set = set(graph.isolated_nodes)
    domain_nodes = [i for i in range(graph.n) if i not in hub_set and i not in iso_set]
    domain_set = set(domain_nodes)

    if len(domain_nodes) < 2:
        return [], {"domain_node_count": len(domain_nodes), "candidates_evaluated": 0}

    profiles: list[tuple[str, float, float, float, float]] = [
        ("balanced", 1.0, 1.4, 1.0, 0.55),
        ("data_gravity", 0.7, 2.2, 0.9, 0.40),
        ("cochange_focused", 0.8, 1.2, 2.0, 0.45),
        ("call_locality", 2.0, 0.9, 0.7, 0.40),
        ("size_balanced", 0.9, 1.3, 0.9, 1.25),
    ]

    # Precompute combined adjacency per profile
    profile_adjs = {
        label: build_combined_adj(graph, domain_set, w_call=wc, w_cochange=wco, w_hyper=wh)
        for label, wc, wh, wco, _wb in profiles
    }

    seen_sigs: set[frozenset[frozenset[int]]] = set()
    candidates: list[tuple[str, PartitionMetrics]] = []

    for label, wc, wh, wco, wb in profiles:
        comb_adj = profile_adjs[label]
        # Initial Leiden clustering (varies resolution mildly for natural diversity)
        for gamma in (0.85, 1.15):
            base_part = run_leiden(comb_adj, domain_nodes, resolution=gamma, seed=seed)
            for k in k_values:
                if k > len(domain_nodes):
                    continue
                part = _coerce_k_clusters(base_part, k, graph, comb_adj, wc, wh, wco, wb)
                clusters_map: dict[int, list[int]] = defaultdict(list)
                for u, cid in part.items():
                    clusters_map[cid].append(u)
                sig = frozenset(frozenset(vs) for vs in clusters_map.values())
                if sig in seen_sigs:
                    continue
                seen_sigs.add(sig)
                metrics = evaluate_partition(graph, part, clustering_adj=comb_adj)
                candidates.append((f"{label}@k={metrics.k},g={gamma}", metrics))

    # Re-evaluate final Pareto front using neutral balanced combined adjacency
    # so disconnected-cluster check is identical for every option.
    neutral_adj = build_combined_adj(graph, domain_set, w_call=1.0, w_cochange=1.0, w_hyper=1.0)
    name_to_id = {nm: idx for idx, nm in enumerate(graph.node_names)}
    normalized_candidates: list[tuple[str, PartitionMetrics]] = []
    for label, m in candidates:
        part = {
            name_to_id[nm]: cid
            for cid, cl in enumerate(m.clusters)
            for nm in cl
        }
        normalized_candidates.append((label, evaluate_partition(graph, part, clustering_adj=neutral_adj)))

    pareto_options = _pareto_filter_and_select(normalized_candidates, max_options=5)
    meta = {
        "domain_node_count": len(domain_nodes),
        "stripped_hubs": [graph.node_names[i] for i in graph.hub_nodes],
        "isolated_nodes": [graph.node_names[i] for i in graph.isolated_nodes],
        "candidates_evaluated": len(normalized_candidates),
        "pareto_zero_disconnected": all(
            opt["disconnected_clusters_clustering_graph"] == 0 for opt in pareto_options
        ),
    }
    return pareto_options, meta


# ---------------------------------------------------------------------------
# Controlled 6-module synthetic graph & --planted-bad negative control
# ---------------------------------------------------------------------------

def build_synthetic_6mod_graph() -> SubsystemGraph:
    """Build the controlled tangled 6-module validation graph:

      0: logger_util   (omnipresent hub, fan-in = 5/5 = 100%)
      1: order_api     (Domain A, layer=api)
      2: order_service (Domain A, layer=service)
      3: order_store   (Domain A, layer=store)
      4: auth_api      (Domain B, layer=api)
      5: auth_store    (Domain B, layer=store)

    Domain A (3) and Domain B (2) are bound internally by strong calls,
    shared-state hyperedges, and co-change, while cross-domain horizontal-layer
    edges (order_api<->auth_api, order_store<->auth_store) act as a trap.
    """
    names = ["logger_util", "order_api", "order_service", "order_store", "auth_api", "auth_store"]
    paths = [f"synth/{nm}.el" for nm in names]
    layers = ["util", "api", "service", "store", "api", "store"]
    n = 6

    dir_edges: dict[tuple[int, int], float] = {
        # Omnipresent hub pull (breaks naive call-graph clustering)
        (1, 0): 8.0,
        (2, 0): 8.0,
        (3, 0): 8.0,
        (4, 0): 8.0,
        (5, 0): 8.0,
        # True Domain A (order)
        (1, 2): 5.0,
        (2, 3): 6.0,
        (1, 3): 3.0,
        # True Domain B (auth)
        (4, 5): 6.0,
        # Horizontal-layer trap edges
        (1, 4): 3.0,
        (3, 5): 3.0,
    }
    call_adj: list[dict[int, float]] = [defaultdict(float) for _ in range(n)]
    in_sets: list[set[int]] = [set() for _ in range(n)]
    out_sets: list[set[int]] = [set() for _ in range(n)]
    for (u, v), w in dir_edges.items():
        call_adj[u][v] += w
        call_adj[v][u] += w
        in_sets[v].add(u)
        out_sets[u].add(v)

    fan_in = [len(s) for s in in_sets]
    fan_out = [len(s) for s in out_sets]
    hub_nodes = detect_omnipresent_hubs(fan_in, fan_out, n)

    hyperedges = [
        Hyperedge(
            net_id=0,
            name="orders-ledger-state",
            kind="defvar",
            decl_file=3,
            pins=[1, 2, 3],
            writers={2, 3},
            weight=4.0,
        ),
        Hyperedge(
            net_id=1,
            name="session-token-state",
            kind="defvar",
            decl_file=5,
            pins=[4, 5],
            writers={4, 5},
            weight=4.0,
        ),
    ]

    cochange_edges: dict[tuple[int, int], tuple[int, float]] = {
        (1, 2): (12, 0.70),
        (2, 3): (14, 0.78),
        (1, 3): (9, 0.55),
        (4, 5): (15, 0.88),
    }
    cochange_adj: list[dict[int, float]] = [defaultdict(float) for _ in range(n)]
    for (u, v), (sup, jacc) in cochange_edges.items():
        w = sup * (0.5 + jacc)
        cochange_adj[u][v] += w
        cochange_adj[v][u] += w

    return SubsystemGraph(
        name="synthetic_6mod",
        node_names=names,
        node_paths=paths,
        node_layers=layers,
        dir_edges=dir_edges,
        call_adj=[dict(d) for d in call_adj],
        hyperedges=hyperedges,
        cochange_edges=cochange_edges,
        cochange_adj=[dict(d) for d in cochange_adj],
        dark_matter_node_counts=[0, 1, 0, 0, 1, 0],
        dark_matter_edges=[(1, 2, "add-hook", "order-saved-hook")],
        external_util_counts={"logger_util": 5},
        fan_in=fan_in,
        fan_out=fan_out,
        hub_nodes=hub_nodes,
        isolated_nodes=[],
        git_stats={"available": True, "synthetic": True},
    )


def run_synthetic_validation(run_planted_bad: bool = False) -> dict[str, Any]:
    """Validate the solver on the controlled 6-module graph and optional --planted-bad control."""
    graph = build_synthetic_6mod_graph()
    expected_clusters = frozenset(
        {
            frozenset({"order_api", "order_service", "order_store"}),
            frozenset({"auth_api", "auth_store"}),
        }
    )

    # Baseline 1: Naive Louvain on raw graph (hub NOT stripped)
    raw_nodes = list(range(graph.n))
    louvain_part = run_naive_louvain(graph.call_adj, raw_nodes, resolution=1.0, seed=42)
    louvain_metrics = evaluate_partition(graph, louvain_part, clustering_adj=graph.call_adj)

    # Solver: fLP Pareto solver (hub stripped, hyperedges + co-change + Leiden)
    pareto_opts, meta = solve_pareto_flp(graph, k_values=(2, 3), seed=42)

    matched_3_2 = None
    for opt in pareto_opts:
        cs = frozenset(frozenset(c) for c in opt["clusters"])
        if cs == expected_clusters:
            matched_3_2 = opt
            break

    positive_checks = {
        "hub_stripped_is_logger_util": meta.get("stripped_hubs") == ["logger_util"],
        "found_true_3_plus_2_split": matched_3_2 is not None,
        "zero_broken_shared_state_hyperedges": (
            matched_3_2 is not None and matched_3_2["lambda_minus_1"] == 0
        ),
        "zero_disconnected_clusters": (
            matched_3_2 is not None
            and matched_3_2["disconnected_clusters_clustering_graph"] == 0
            and matched_3_2["disconnected_clusters_call_graph"] == 0
        ),
        "zero_broken_cochange": (
            matched_3_2 is not None and matched_3_2["broken_cochange_pairs"] == 0
        ),
        "no_horizontal_layer_trap": (
            matched_3_2 is not None and not matched_3_2["horizontal_layer_violation"]
        ),
    }

    result: dict[str, Any] = {
        "graph": graph.name,
        "nodes": graph.node_names,
        "expected_hub": "logger_util",
        "expected_domain_split": [sorted(c) for c in sorted(expected_clusters, key=len, reverse=True)],
        "baseline_naive_louvain": louvain_metrics.to_dict(),
        "flp_solver_meta": meta,
        "flp_pareto_options": pareto_opts,
        "positive_checks": positive_checks,
        "positive_passed": all(positive_checks.values()),
    }

    if run_planted_bad:
        domain_nodes = {1, 2, 3, 4, 5}
        comb_adj = build_combined_adj(graph, domain_nodes, w_call=1.0, w_cochange=1.0, w_hyper=1.0)

        # Deliberate planted-bad cut #1: horizontal-layer slice (api vs service+store)
        bad_horizontal_part = {
            1: 0,  # order_api
            4: 0,  # auth_api
            2: 1,  # order_service
            3: 1,  # order_store
            5: 1,  # auth_store
        }
        bad_horiz_metrics = evaluate_partition(graph, bad_horizontal_part, clustering_adj=comb_adj)

        # Deliberate planted-bad cut #2: disconnected cluster + broken shared state
        # {order_service(2), auth_api(4)} has NO edge on call/combined graph!
        bad_disconnected_part = {
            2: 0,  # order_service
            4: 0,  # auth_api
            1: 1,  # order_api
            3: 1,  # order_store
            5: 1,  # auth_store
        }
        bad_disc_metrics = evaluate_partition(graph, bad_disconnected_part, clustering_adj=comb_adj)

        # Deliberate planted-bad cut #3: unstripped hub included inside a cluster
        bad_hub_part = {
            0: 0,  # logger_util (unstripped hub!)
            1: 0,
            2: 0,
            3: 1,
            4: 1,
            5: 1,
        }
        bad_hub_metrics = evaluate_partition(graph, bad_hub_part, clustering_adj=graph.call_adj)

        # Verify Pareto solver rejects all planted-bad cuts
        bad_sigs = {
            frozenset(frozenset(c) for c in m.clusters)
            for m in (bad_horiz_metrics, bad_disc_metrics, bad_hub_metrics)
        }
        solver_sigs = {frozenset(frozenset(c) for c in opt["clusters"]) for opt in pareto_opts}

        planted_bad_detections = {
            "caught_horizontal_layer_trap": bad_horiz_metrics.horizontal_layer_violation,
            "caught_horizontal_broken_hyperedges": bad_horiz_metrics.lambda_minus_1 >= 2,
            "caught_horizontal_broken_cochange": bad_horiz_metrics.broken_cochange_pairs >= 2,
            "caught_disconnected_cluster": (
                bad_disc_metrics.disconnected_clusters_clustering_graph >= 1
                and bad_disc_metrics.disconnected_clusters_call_graph >= 1
            ),
            "caught_disconnected_broken_hyperedges": bad_disc_metrics.lambda_minus_1 >= 2,
            "caught_unstripped_hub_leak": bad_hub_metrics.hub_in_clusters_count >= 1,
            "solver_rejected_all_planted_bad_cuts": bad_sigs.isdisjoint(solver_sigs),
        }

        result["planted_bad_control"] = {
            "bad_horizontal_cut": bad_horiz_metrics.to_dict(),
            "bad_disconnected_cut": bad_disc_metrics.to_dict(),
            "bad_unstripped_hub_cut": bad_hub_metrics.to_dict(),
            "detections": planted_bad_detections,
            "passed": all(planted_bad_detections.values()),
        }

    return result


# ---------------------------------------------------------------------------
# Head-to-head real subsystem analysis
# ---------------------------------------------------------------------------

def analyze_subsystem(graph: SubsystemGraph, seed: int = 42) -> dict[str, Any]:
    """Run head-to-head comparison: Naive Louvain vs fLP Pareto Solver."""
    # Baseline 1: Naive Louvain on raw call/require graph (ALL nodes, no hub stripping)
    all_nodes = list(range(graph.n))
    louvain_raw_part = run_naive_louvain(graph.call_adj, all_nodes, resolution=1.0, seed=seed)
    louvain_raw_metrics = evaluate_partition(graph, louvain_raw_part, clustering_adj=graph.call_adj)

    # Secondary diagnostic: Naive Louvain on the exact same non-hub domain nodes
    # so the Pareto deltas cannot be blamed on excluding hubs alone.
    hub_set = set(graph.hub_nodes)
    iso_set = set(graph.isolated_nodes)
    domain_nodes = [i for i in range(graph.n) if i not in hub_set and i not in iso_set]
    domain_set = set(domain_nodes)
    louvain_domain_part = run_naive_louvain(graph.call_adj, domain_nodes, resolution=1.0, seed=seed)
    neutral_adj = build_combined_adj(graph, domain_set, w_call=1.0, w_cochange=1.0, w_hyper=1.0)
    louvain_domain_metrics = evaluate_partition(
        graph, louvain_domain_part, clustering_adj=neutral_adj
    )

    # Solver: fLP Leiden + hub-stripped + weighted hypergraph + co-change Pareto front
    pareto_opts, solver_meta = solve_pareto_flp(graph, k_values=(2, 3, 4, 5, 6), seed=seed)
    knee = next((o for o in pareto_opts if o.get("is_knee_recommendation")), pareto_opts[0] if pareto_opts else None)

    head_to_head: dict[str, Any] = {}
    if knee is not None:
        head_to_head = {
            "vs_naive_louvain_raw": {
                "disconnected_delta": (
                    knee["disconnected_clusters_clustering_graph"]
                    - louvain_raw_metrics.disconnected_clusters_clustering_graph
                ),
                "lambda_minus_1_delta": knee["lambda_minus_1"] - louvain_raw_metrics.lambda_minus_1,
                "weighted_lambda_minus_1_delta": round(
                    knee["weighted_lambda_minus_1"] - louvain_raw_metrics.weighted_lambda_minus_1, 4
                ),
                "broken_cochange_ratio_delta": round(
                    knee["broken_cochange_ratio"] - louvain_raw_metrics.broken_cochange_ratio, 4
                ),
                "turbomq_weighted_norm_delta": round(
                    knee["turbomq_weighted_norm"] - louvain_raw_metrics.turbomq_weighted_norm, 4
                ),
                "ned_delta": round(knee["ned"] - louvain_raw_metrics.ned, 4),
            },
            "vs_naive_louvain_domain_only": {
                "disconnected_delta": (
                    knee["disconnected_clusters_clustering_graph"]
                    - louvain_domain_metrics.disconnected_clusters_clustering_graph
                ),
                "lambda_minus_1_delta": knee["lambda_minus_1"] - louvain_domain_metrics.lambda_minus_1,
                "weighted_lambda_minus_1_delta": round(
                    knee["weighted_lambda_minus_1"] - louvain_domain_metrics.weighted_lambda_minus_1, 4
                ),
                "broken_cochange_ratio_delta": round(
                    knee["broken_cochange_ratio"] - louvain_domain_metrics.broken_cochange_ratio, 4
                ),
                "turbomq_weighted_norm_delta": round(
                    knee["turbomq_weighted_norm"] - louvain_domain_metrics.turbomq_weighted_norm, 4
                ),
                "ned_delta": round(knee["ned"] - louvain_domain_metrics.ned, 4),
            },
        }

    # Top hub candidates & dark-matter summary
    top_hubs_detail = [
        {
            "name": graph.node_names[i],
            "path": graph.node_paths[i],
            "fan_in": graph.fan_in[i],
            "fan_out": graph.fan_out[i],
        }
        for i in graph.hub_nodes
    ]
    top_hyperedges = [
        {
            "name": he.name,
            "kind": he.kind,
            "pins": len(he.pins),
            "writers": len(he.writers),
            "weight": he.weight,
        }
        for he in sorted(graph.hyperedges, key=lambda h: (h.weight, len(h.pins)), reverse=True)[:15]
    ]

    return {
        "subsystem": graph.name,
        "graph_stats": {
            "files": graph.n,
            "parse_errors": graph.parse_errors,
            "directed_call_require_edges": len(graph.dir_edges),
            "shared_defvar_hyperedges": len(graph.hyperedges),
            "cochange_edges": len(graph.cochange_edges),
            "omnipresent_hubs_stripped": top_hubs_detail,
            "isolated_nodes": [graph.node_names[i] for i in graph.isolated_nodes],
            "external_utils_top": graph.external_util_counts,
            "dark_matter_node_hits": sum(graph.dark_matter_node_counts),
            "dark_matter_cross_file_edges": len(graph.dark_matter_edges),
            "top_shared_defvar_hyperedges": top_hyperedges,
            "git": graph.git_stats,
        },
        "baseline_naive_louvain_raw": louvain_raw_metrics.to_dict(),
        "baseline_naive_louvain_domain_only": louvain_domain_metrics.to_dict(),
        "flp_solver_meta": solver_meta,
        "flp_pareto_front": pareto_opts,
        "head_to_head_knee": head_to_head,
    }


def _print_summary(report: dict[str, Any]) -> None:
    print("=== H07 Weighted Hypergraph Pareto Solver Summary ===")
    synth = report.get("synthetic_validation")
    if synth:
        print(
            f"[synthetic_6mod] positive_passed={synth['positive_passed']} "
            f"hubs={synth['flp_solver_meta'].get('stripped_hubs', [])}"
        )
        pb = synth.get("planted_bad_control")
        if pb:
            print(f"[planted-bad] passed={pb['passed']} detections={pb['detections']}")

    for name, data in report.get("subsystems", {}).items():
        gs = data["graph_stats"]
        lr = data["baseline_naive_louvain_raw"]
        pareto = data["flp_pareto_front"]
        knee = next((o for o in pareto if o.get("is_knee_recommendation")), None)
        print(
            f"[{name}] files={gs['files']} edges={gs['directed_call_require_edges']} "
            f"hyperedges={gs['shared_defvar_hyperedges']} cochange={gs['cochange_edges']} "
            f"hubs={len(gs['omnipresent_hubs_stripped'])}"
        )
        print(
            f"  Naive Louvain (raw): k={lr['k']} disc={lr['disconnected_clusters_call_graph']} "
            f"lambda-1={lr['lambda_minus_1']} cochange_brk={lr['broken_cochange_ratio']:.3f} "
            f"TurboMQ={lr['turbomq_weighted']:.3f} NED={lr['ned']:.3f}"
        )
        if knee:
            print(
                f"  fLP Pareto (knee):   k={knee['k']} "
                f"disc={knee['disconnected_clusters_clustering_graph']} "
                f"lambda-1={knee['lambda_minus_1']} cochange_brk={knee['broken_cochange_ratio']:.3f} "
                f"TurboMQ={knee['turbomq_weighted']:.3f} NED={knee['ned']:.3f} "
                f"(front_size={len(pareto)})"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="H07: Weighted Hypergraph Pareto Solver (Leiden + lambda-1 + Bunch + Git Co-Change)"
    )
    parser.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", DEFAULT_EMACS_ROOT),
        help="Path to read-only GNU Emacs 32 repository checkout",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional output path for JSON results",
    )
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run the mandatory --planted-bad negative control against the 6-module synthetic graph",
    )
    parser.add_argument(
        "--max-commit-files",
        type=int,
        default=20,
        help="Filter out bulk git commits modifying more than this many files repo-wide (default: 20)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed for Louvain/Leiden traversal ordering",
    )
    args = parser.parse_args(argv)

    t0 = time.monotonic()
    synth_report = run_synthetic_validation(run_planted_bad=args.planted_bad)

    report: dict[str, Any] = {
        "experiment": "H07",
        "title": "Weighted Hypergraph Pareto Solver (Leiden + lambda-1 + Bunch + Git Co-Change)",
        "mode": "planted_bad" if args.planted_bad else "full_corpus",
        "emacs_root": args.emacs_root,
        "seed": args.seed,
        "max_commit_files": args.max_commit_files,
        "synthetic_validation": synth_report,
        "subsystems": {},
    }

    exit_code = 0
    if args.planted_bad:
        pb_passed = bool(synth_report.get("planted_bad_control", {}).get("passed"))
        pos_passed = bool(synth_report.get("positive_passed"))
        exit_code = 0 if (pos_passed and pb_passed) else 1
    else:
        emacs_root = Path(args.emacs_root)
        sub_paths: dict[str, set[str]] = {}
        for sub in TARGET_SUBSYSTEMS:
            sub_dir = emacs_root / "lisp" / sub
            if not sub_dir.is_dir():
                report["subsystems"][sub] = {"error": f"missing directory: {sub_dir}"}
                exit_code = 1
                continue
            sub_paths[sub] = {
                p.relative_to(emacs_root).as_posix() for p in sorted(sub_dir.rglob("*.el"))
            }

        cochange_by_sub, git_stats_by_sub = extract_git_cochange(
            emacs_root,
            sub_paths,
            max_commit_files=args.max_commit_files,
            min_support=2,
            min_jaccard=0.05,
        )

        for sub in sub_paths:
            graph = build_subsystem_graph(
                sub,
                emacs_root,
                cochange_by_sub.get(sub, {}),
                git_stats_by_sub.get(sub, {}),
            )
            report["subsystems"][sub] = analyze_subsystem(graph, seed=args.seed)

        if not synth_report.get("positive_passed"):
            exit_code = 1

    report["elapsed_seconds"] = round(time.monotonic() - t0, 3)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    _print_summary(report)
    if args.out:
        print(f"Wrote JSON report to {args.out}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
