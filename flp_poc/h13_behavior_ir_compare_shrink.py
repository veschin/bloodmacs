#!/usr/bin/env python3
"""H13 (fREPL): Cross-implementation Compare(A, B) over canonical Behavior IR
with Hypothesis-style integrated choice-stream shrinking.

Validates:
1. Canonical Behavior IR captured from live EMACS_BIN --batch execution:
   (input, return_value, error_symbol, buffer_after_text, buffer_point,
    match_data_preserved, global_var_deltas, ordered_io_effects).
2. Realistic legacy recursive Elisp (Impl-A) vs rewritten iterative Elisp
   (Impl-B) with 6 planted divergences (D1..D6) and 3 held-out hidden
   divergences (H7..H9) defined in a separate module block excluded from
   AST branch-guided literal extraction.
3. Hypothesis-style integrated choice-stream shrinking (shrinking the raw
   byte stream and re-running the generator so structural invariants always
   hold) paired with context-aware AST literal extraction from Impl-A/Impl-B.
4. Mandatory negative control:
   - Self-comparison Compare(Impl-A, Impl-A) must report 0 divergences.
   - --planted-bad strips side-effect and error-symbol comparison (return
     values only), proves blindness to point/match-data/I/O bugs, and exits
     non-zero.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Any, Callable

DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
RESPONSE_PREFIX = "__FLP_H13_JSON__:"

ALL_BEHAVIOR_FIELDS = [
    "return_value",
    "error_symbol",
    "buffer_after_text",
    "buffer_point",
    "match_data_preserved",
    "global_var_deltas",
    "ordered_io_effects",
]

PLANTED_BAD_FIELDS = ["return_value"]

# Pure ASCII escapes representing real 2-byte and 3-byte UTF-8 characters.
GENERAL_UNICODE_CHARS = [
    "\u00e9",  # Latin small letter e with acute (2 bytes UTF-8)
    "\u00fc",  # Latin small letter u with diaeresis (2 bytes UTF-8)
    "\u03b1",  # Greek small letter alpha (2 bytes UTF-8)
    "\u03bb",  # Greek small letter lambda (2 bytes UTF-8)
    "\u20ac",  # Euro sign (3 bytes UTF-8)
    "\u4e2d",  # CJK unified ideograph (3 bytes UTF-8)
    "\u2603",  # Snowman (3 bytes UTF-8)
]

GENERAL_ASCII_CHARS = list("abcdefghijklmnopqrstuvwxyz0123456789 =:-_/")
GENERAL_FLAGS = ["strict", "dry-run", "normalize", "verbose", "audit"]
GENERAL_MODES = ["quote", "apply", "transform", "validate"]
GENERAL_CONFIG_KEYS = ["tax", "tier", "limit", "cap"]

# ---------------------------------------------------------------------------
# Harness + Impl-A (legacy messy recursive) + Impl-B (clean iterative)
# ---------------------------------------------------------------------------

HARNESS_ELISP = r""";;; -*- lexical-binding: t -*-
;;; H13 Behavior IR execution harness for live Emacs 32 --batch.

(defvar flp-h13--audit-count 0)
(defvar flp-h13--last-tag nil)
(defvar flp-h13--last-offset 0)
(defvar flp-h13--cache-dirty nil)
(defvar flp-h13--total-cents 0)
(defvar flp-h13--io-log nil)

(defconst flp-h13--tracked-globals
  '(flp-h13--audit-count
    flp-h13--last-tag
    flp-h13--last-offset
    flp-h13--cache-dirty
    flp-h13--total-cents))

(defun flp-h13--io-emit (event)
  "Append ordered I/O effect EVENT to the in-memory mock sink."
  (push event flp-h13--io-log))

(defun flp-h13--reset-state ()
  "Reset all tracked global state and the mock I/O sink before a run."
  (setq flp-h13--audit-count 0
        flp-h13--last-tag nil
        flp-h13--last-offset 0
        flp-h13--cache-dirty nil
        flp-h13--total-cents 0
        flp-h13--io-log nil))

(defun flp-h13--snapshot-globals ()
  (mapcar (lambda (sym) (cons sym (symbol-value sym)))
          flp-h13--tracked-globals))

(defun flp-h13--json-escape-string (s)
  "Encode string S as a pure 7-bit ASCII JSON string literal."
  (let ((parts (list "\""))
        (len (length s))
        (i 0))
    (while (< i len)
      (let ((c (aref s i)))
        (push
         (cond
          ((= c 34) "\\\"")
          ((= c 92) "\\\\")
          ((= c 8) "\\b")
          ((= c 12) "\\f")
          ((= c 10) "\\n")
          ((= c 13) "\\r")
          ((= c 9) "\\t")
          ((< c 32) (format "\\u%04x" c))
          ((< c 128) (char-to-string c))
          ((<= c #xFFFF) (format "\\u%04x" c))
          (t
           (let* ((u (- c #x10000))
                  (hi (logior #xD800 (ash u -10)))
                  (lo (logior #xDC00 (logand u #x3FF))))
             (format "\\u%04x\\u%04x" hi lo))))
         parts))
      (setq i (1+ i)))
    (push "\"" parts)
    (apply #'concat (nreverse parts))))

(defun flp-h13--float-repr (f)
  "Exact IEEE-754 string preserving -0.0 vs 0.0, NaN, and Inf."
  (cond
   ((isnan f) "NaN")
   ((= f 1.0e+INF) "Inf")
   ((= f -1.0e+INF) "-Inf")
   ((= f 0.0)
    (if (< (copysign 1.0 f) 0.0) "-0.0" "0.0"))
   (t (format "%.17g" f))))

(defun flp-h13--val-to-json (v depth)
  "Encode arbitrary Elisp value V into a canonical typed JSON object."
  (cond
   ((> depth 32) "{\"t\":\"max_depth\"}")
   ((null v) "{\"t\":\"nil\"}")
   ((integerp v) (format "{\"t\":\"int\",\"v\":%d}" v))
   ((floatp v)
    (format "{\"t\":\"float\",\"s\":%s}"
            (flp-h13--json-escape-string (flp-h13--float-repr v))))
   ((stringp v)
    (format "{\"t\":\"str\",\"v\":%s}" (flp-h13--json-escape-string v)))
   ((symbolp v)
    (format "{\"t\":\"sym\",\"v\":%s}"
            (flp-h13--json-escape-string (symbol-name v))))
   ((consp v)
    (if (listp (cdr v))
        (let ((items nil)
              (cur v)
              (n 0))
          (while (and (consp cur) (< n 128))
            (push (flp-h13--val-to-json (car cur) (1+ depth)) items)
            (setq cur (cdr cur))
            (setq n (1+ n)))
          (if (null cur)
              (format "{\"t\":\"list\",\"v\":[%s]}"
                      (mapconcat #'identity (nreverse items) ","))
            (format "{\"t\":\"cons\",\"car\":%s,\"cdr\":%s}"
                    (flp-h13--val-to-json (car v) (1+ depth))
                    (flp-h13--val-to-json (cdr v) (1+ depth)))))
      (format "{\"t\":\"cons\",\"car\":%s,\"cdr\":%s}"
              (flp-h13--val-to-json (car v) (1+ depth))
              (flp-h13--val-to-json (cdr v) (1+ depth)))))
   ((vectorp v)
    (let ((items nil)
          (len (length v))
          (i 0))
      (while (< i len)
        (push (flp-h13--val-to-json (aref v i) (1+ depth)) items)
        (setq i (1+ i)))
      (format "{\"t\":\"vec\",\"v\":[%s]}"
              (mapconcat #'identity (nreverse items) ","))))
   (t
    (format "{\"t\":\"other\",\"v\":%s}"
            (flp-h13--json-escape-string (prin1-to-string v))))))

(defun flp-h13--globals-delta-json (before after)
  "Encode only changed globals between BEFORE and AFTER snapshots."
  (let ((entries nil))
    (while (and before after)
      (let* ((sym (caar before))
             (bv (cdar before))
             (av (cdar after)))
        (when (or (not (equal bv av))
                  (and (floatp bv) (floatp av) (not (eql bv av))))
          (push (format "%s:{\"before\":%s,\"after\":%s}"
                        (flp-h13--json-escape-string (symbol-name sym))
                        (flp-h13--val-to-json bv 0)
                        (flp-h13--val-to-json av 0))
                entries)))
      (setq before (cdr before))
      (setq after (cdr after)))
    (format "{%s}" (mapconcat #'identity (nreverse entries) ","))))

(defun flp-h13--io-list-json (events)
  (format "[%s]"
          (mapconcat #'flp-h13--json-escape-string events ",")))

(defun flp-h13--run-one (impl-fn mode config-alist tree buf-text cursor-offset adj flags)
  "Execute IMPL-FN in a clean buffer and emit a canonical Behavior IR JSON object."
  (flp-h13--reset-state)
  (let ((sentinel "__FLP_MD_SENTINEL__=987654")
        (before-globals (flp-h13--snapshot-globals))
        (ret nil)
        (err-sym nil)
        (buf-after "")
        (pt-after 1)
        (md-preserved nil)
        (after-globals nil)
        (io-events nil))
    (with-temp-buffer
      (insert buf-text)
      (goto-char (min (point-max) (+ (point-min) cursor-offset)))
      (string-match "__FLP_MD_SENTINEL__=\\([0-9]+\\)" sentinel)
      (let ((md-before (match-data t)))
        (condition-case err
            (setq ret (funcall impl-fn mode config-alist tree adj flags))
          (error
           (setq err-sym (symbol-name (car err)))))
        (setq md-preserved (equal md-before (match-data t))))
      (setq buf-after (buffer-string))
      (setq pt-after (point)))
    (setq after-globals (flp-h13--snapshot-globals))
    (setq io-events (nreverse flp-h13--io-log))
    (format
     "{\"return_value\":%s,\"error_symbol\":%s,\"buffer_after_text\":%s,\"buffer_point\":%d,\"match_data_preserved\":%s,\"global_var_deltas\":%s,\"ordered_io_effects\":%s}"
     (flp-h13--val-to-json ret 0)
     (if err-sym (flp-h13--json-escape-string err-sym) "null")
     (flp-h13--json-escape-string buf-after)
     pt-after
     (if md-preserved "true" "false")
     (flp-h13--globals-delta-json before-globals after-globals)
     (flp-h13--io-list-json io-events))))

(defun flp-h13--run-pair (fn-a fn-b mode config-alist tree buf-text cursor-offset adj flags)
  (let ((ja (flp-h13--run-one fn-a mode config-alist tree buf-text cursor-offset adj flags))
        (jb (flp-h13--run-one fn-b mode config-alist tree buf-text cursor-offset adj flags)))
    (format "{\"ok\":true,\"a\":%s,\"b\":%s}" ja jb)))

(defun flp-h13--batch-loop ()
  (let ((done nil))
    (while (not done)
      (let ((line (condition-case nil
                      (read-from-minibuffer "")
                    (error nil))))
        (cond
         ((null line) (setq done t))
         ((string= line "QUIT") (setq done t))
         ((= (length line) 0) nil)
         (t
          (let ((resp
                 (condition-case err
                     (eval (read line) t)
                   (error
                    (format "{\"ok\":false,\"error\":%s}"
                            (flp-h13--json-escape-string
                             (error-message-string err)))))))
            (princ "__FLP_H13_JSON__:")
            (princ resp)
            (terpri)
            (flush-standard-output))))))))
"""

# Impl-A and Impl-B are kept strictly separate from HELDOUT_ELISP_PATCH.
# Only IMPL_A_ELISP + IMPL_B_ELISP are scanned by the AST literal extractor.

IMPL_A_ELISP = r""";;; Impl-A: Legacy messy recursive config/pricing & buffer transformer.

(defun flp-h13--a-config-lookup (key alist)
  "Legacy alist lookup using assq (first key wins)."
  (let ((cell (assq key alist)))
    (and cell (cdr cell))))

(defun flp-h13--a-cursor-col ()
  "Legacy character offset from point-min."
  (- (point) (point-min)))

(defun flp-h13--a-normalize-adj (adj)
  "Legacy signed adjustment preserving negative credits."
  adj)

(defun flp-h13--legacy-fold-tree (node depth)
  "Legacy recursive tree sum with depth guard at 6."
  (cond
   ((null node) 0)
   ((>= depth 6) 0)
   ((integerp node) node)
   ((consp node)
    (let ((acc 0)
          (cur node))
      (while (consp cur)
        (setq acc (+ acc (flp-h13--legacy-fold-tree (car cur) (1+ depth))))
        (setq cur (cdr cur)))
      (when cur
        (setq acc (+ acc (flp-h13--legacy-fold-tree cur (1+ depth)))))
      acc))
   (t 0)))

(defun flp-h13--impl-a (mode config-alist tree adj flags)
  "Legacy implementation Impl-A."
  (let* ((buf-text (buffer-string))
         (cursor-col (flp-h13--a-cursor-col))
         (raw-tax (flp-h13--a-config-lookup 'tax config-alist))
         (raw-tier (flp-h13--a-config-lookup 'tier config-alist))
         (raw-limit (flp-h13--a-config-lookup 'limit config-alist))
         (raw-cap (flp-h13--a-config-lookup 'cap config-alist))
         (tax (if (integerp raw-tax) raw-tax 0))
         (tier (if (integerp raw-tier) raw-tier 0))
         (cap (if (integerp raw-cap) raw-cap 0))
         (net-adj (flp-h13--a-normalize-adj adj))
         (tree-sum 0)
         (quote-val 0.0)
         (todo-found nil)
         (cfg-tag nil))
    ;; D4 guard: legacy code signals wrong-type-argument on non-positive limit.
    (when (and (eq mode 'apply) raw-limit (= raw-limit 0))
      (signal 'wrong-type-argument (list 'positive-integer-p raw-limit)))
    ;; D1 calculation: signed +0.0 preserved for quote with zero adjustment.
    (setq quote-val
          (if (and (eq mode 'quote) (= adj 0) (> tax 0))
              (+ 0.0 (* (float adj) (/ (float tax) 100.0)))
            (* (float adj) (/ (float (max 0 tax)) 100.0))))
    ;; D6 recursive fold capped at depth 6.
    (setq tree-sum (flp-h13--legacy-fold-tree tree 0))
    ;; D2 buffer scan: preserves point via save-excursion and match-data via save-match-data.
    (when (eq mode 'transform)
      (save-excursion
        (save-match-data
          (goto-char (point-min))
          (when (search-forward "TODO:" nil t)
            (setq todo-found t)))))
    ;; D3 config tag match: preserves caller match-data via save-match-data.
    (when (eq mode 'validate)
      (save-match-data
        (when (string-match "CFG=\\([0-9a-z]*\\)" buf-text)
          (setq cfg-tag (match-string 1 buf-text)))))
    ;; D5 ordered I/O sequence: single write:ledger emit.
    (when (and (eq mode 'apply) (memq 'audit flags) (= tier 3))
      (flp-h13--io-emit "write:ledger")
      (flp-h13--io-emit "audit:commit")
      (setq flp-h13--audit-count (1+ flp-h13--audit-count))
      (flp-h13--io-emit "notify:ops"))
    ;; Update tracked globals identically across both implementations.
    (setq flp-h13--last-offset cursor-col)
    (setq flp-h13--last-tag cfg-tag)
    (setq flp-h13--cache-dirty todo-found)
    (setq flp-h13--total-cents (round (* quote-val 100.0)))
    (list
     (cons 'quote quote-val)
     (cons 'tree-sum tree-sum)
     (cons 'cursor-col cursor-col)
     (cons 'net-adj net-adj)
     (cons 'cfg-tax tax)
     (cons 'cfg-tier tier)
     (cons 'cfg-cap cap)
     (cons 'todo-found todo-found)
     (cons 'cfg-tag cfg-tag))))
"""

IMPL_B_ELISP = r""";;; Impl-B: Rewritten clean iterative config/pricing & buffer transformer.
;;; Contains 6 known planted divergences (D1..D6).
;;; The 3 held-out helper bugs (H7..H9) are loaded separately after AST extraction.

(defun flp-h13--b-config-lookup (key alist)
  "Baseline clean alist lookup (overridden by held-out patch)."
  (let ((cell (assq key alist)))
    (and cell (cdr cell))))

(defun flp-h13--b-cursor-col ()
  "Baseline cursor column helper (overridden by held-out patch)."
  (- (point) (point-min)))

(defun flp-h13--b-normalize-adj (adj)
  "Baseline adjustment helper (overridden by held-out patch)."
  adj)

(defun flp-h13--clean-fold-tree (root)
  "Clean iterative worklist fold with no recursion depth cap (D6)."
  (let ((stack (list root))
        (acc 0))
    (while stack
      (let ((node (pop stack)))
        (cond
         ((null node) nil)
         ((integerp node) (setq acc (+ acc node)))
         ((consp node)
          (push (cdr node) stack)
          (push (car node) stack))
         (t nil))))
    acc))

(defun flp-h13--impl-b (mode config-alist tree adj flags)
  "Rewritten iterative implementation Impl-B."
  (let* ((buf-text (buffer-string))
         (cursor-col (flp-h13--b-cursor-col))
         (raw-tax (flp-h13--b-config-lookup 'tax config-alist))
         (raw-tier (flp-h13--b-config-lookup 'tier config-alist))
         (raw-limit (flp-h13--b-config-lookup 'limit config-alist))
         (raw-cap (flp-h13--b-config-lookup 'cap config-alist))
         (tax (if (integerp raw-tax) raw-tax 0))
         (tier (if (integerp raw-tier) raw-tier 0))
         (cap (if (integerp raw-cap) raw-cap 0))
         (net-adj (flp-h13--b-normalize-adj adj))
         (tree-sum 0)
         (quote-val 0.0)
         (todo-found nil)
         (cfg-tag nil))
    ;; D4 divergence: signals user-error instead of wrong-type-argument.
    (when (and (eq mode 'apply) raw-limit (= raw-limit 0))
      (user-error "Limit must be positive"))
    ;; D1 divergence: negated rate produces -0.0 when adj is 0 and tax > 0.
    (setq quote-val
          (if (and (eq mode 'quote) (= adj 0) (> tax 0))
              (* (float adj) (- (/ (float tax) 100.0)))
            (* (float adj) (/ (float (max 0 tax)) 100.0))))
    ;; D6 divergence: iterative fold has no depth-6 cap.
    (setq tree-sum (flp-h13--clean-fold-tree tree))
    ;; D2 divergence: forgot save-excursion (point moves to end of TODO:).
    (when (eq mode 'transform)
      (save-match-data
        (goto-char (point-min))
        (when (search-forward "TODO:" nil t)
          (setq todo-found t))))
    ;; D3 divergence: forgot save-match-data (clobbers caller match-data).
    (when (eq mode 'validate)
      (when (string-match "CFG=\\([0-9a-z]*\\)" buf-text)
        (setq cfg-tag (match-string 1 buf-text))))
    ;; D5 divergence: duplicate write:ledger emit on audit tier-3 apply path.
    (when (and (eq mode 'apply) (memq 'audit flags) (= tier 3))
      (flp-h13--io-emit "write:ledger")
      (flp-h13--io-emit "write:ledger")
      (flp-h13--io-emit "audit:commit")
      (setq flp-h13--audit-count (1+ flp-h13--audit-count))
      (flp-h13--io-emit "notify:ops"))
    ;; Update tracked globals identically.
    (setq flp-h13--last-offset cursor-col)
    (setq flp-h13--last-tag cfg-tag)
    (setq flp-h13--cache-dirty todo-found)
    (setq flp-h13--total-cents (round (* quote-val 100.0)))
    (list
     (cons 'quote quote-val)
     (cons 'tree-sum tree-sum)
     (cons 'cursor-col cursor-col)
     (cons 'net-adj net-adj)
     (cons 'cfg-tax tax)
     (cons 'cfg-tier tier)
     (cons 'cfg-cap cap)
     (cons 'todo-found todo-found)
     (cons 'cfg-tag cfg-tag))))
"""

# ---------------------------------------------------------------------------
# Held-out hidden divergences module (NEVER passed to AST hint extractor!)
# ---------------------------------------------------------------------------

HELDOUT_ELISP_PATCH = r""";;; Held-out hidden divergences patch (excluded from AST literal extraction).
;;; Tested strictly blindly by general-purpose generators.

;; H7: UTF-8 byte offset instead of character offset on multibyte buffer text.
(defun flp-h13--b-cursor-col ()
  (string-bytes (buffer-substring-no-properties (point-min) (point))))

;; H8: Negative integer adjustment erroneously clamped to 0.
(defun flp-h13--b-normalize-adj (adj)
  (if (< adj 0) 0 adj))

;; H9: Hash-table conversion reverses duplicate alist key precedence (last-wins).
(defun flp-h13--b-config-lookup (key alist)
  (let ((ht (make-hash-table :test 'eq)))
    (dolist (kv alist)
      (when (consp kv)
        (puthash (car kv) (cdr kv) ht)))
    (gethash key ht)))
"""

# ---------------------------------------------------------------------------
# Lightweight Elisp AST tokenizer, parser, and branch-guided literal extractor
# ---------------------------------------------------------------------------


@dataclass
class SymTok:
    name: str


@dataclass
class BranchHints:
    strings: list[str]
    ints: list[int]
    neighbor_ints: list[int]
    mode_symbols: list[str]
    flag_symbols: list[str]
    config_keys: list[str]


def tokenize_elisp(src: str) -> list[Any]:
    tokens: list[Any] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        if ch.isspace():
            i += 1
            continue
        if ch == ";":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch in ("(", ")", "'"):
            tokens.append(ch)
            i += 1
            continue
        if ch == '"':
            i += 1
            buf: list[str] = []
            while i < n and src[i] != '"':
                if src[i] == "\\" and i + 1 < n:
                    nxt = src[i + 1]
                    if nxt == "n":
                        buf.append("\n")
                    elif nxt == "t":
                        buf.append("\t")
                    elif nxt == "r":
                        buf.append("\r")
                    else:
                        buf.append(nxt)
                    i += 2
                else:
                    buf.append(src[i])
                    i += 1
            if i < n:
                i += 1
            tokens.append("".join(buf))
            continue
        j = i
        while j < n and not src[j].isspace() and src[j] not in "();'\"":
            j += 1
        atom = src[i:j]
        i = j
        if re.fullmatch(r"-?[0-9]+", atom):
            tokens.append(int(atom))
        elif re.fullmatch(r"-?[0-9]+\.[0-9]+", atom):
            tokens.append(float(atom))
        else:
            tokens.append(SymTok(atom))
    return tokens


def parse_elisp_forms(src: str) -> list[Any]:
    toks = tokenize_elisp(src)
    pos = 0

    def parse_one() -> Any:
        nonlocal pos
        tok = toks[pos]
        pos += 1
        if tok == "(":
            lst: list[Any] = []
            while pos < len(toks) and toks[pos] != ")":
                lst.append(parse_one())
            if pos < len(toks):
                pos += 1
            return lst
        if tok == "'":
            return [SymTok("quote"), parse_one()]
        return tok

    forms: list[Any] = []
    while pos < len(toks):
        if toks[pos] == ")":
            pos += 1
            continue
        forms.append(parse_one())
    return forms


def _quoted_sym(node: Any) -> str | None:
    if (
        isinstance(node, list)
        and len(node) == 2
        and isinstance(node[0], SymTok)
        and node[0].name == "quote"
        and isinstance(node[1], SymTok)
    ):
        return node[1].name
    return None


def _regex_literal_prefix(pattern: str) -> str:
    """Extract clean literal prefix from an Elisp regex string."""
    # Stop at the first regex metacharacter or backslash group/escape.
    m = re.match(r"^([^\\^$*+?.\[\]]+)", pattern)
    return m.group(1) if m else ""


def extract_branch_hints(elisp_source: str) -> BranchHints:
    """Extract comparison literals and branch tokens from Impl-A/Impl-B ASTs.

    Strictly operates ONLY on the provided source text (never sees held-out
    patch definitions).
    """
    forms = parse_elisp_forms(elisp_source)
    strings: set[str] = set()
    ints: set[int] = set()
    modes: set[str] = set()
    flags: set[str] = set()
    config_keys: set[str] = set()

    def walk(node: Any) -> None:
        if not isinstance(node, list) or not node:
            return
        head = node[0].name if isinstance(node[0], SymTok) else None
        if head == "search-forward" and len(node) >= 2 and isinstance(node[1], str):
            if node[1]:
                strings.add(node[1])
        elif head == "string-match" and len(node) >= 2 and isinstance(node[1], str):
            prefix = _regex_literal_prefix(node[1])
            if prefix:
                strings.add(prefix)
        elif head in ("=", "<", ">", "<=", ">=", "eql") and len(node) >= 3:
            for arg in node[1:]:
                if isinstance(arg, int) and not isinstance(arg, bool):
                    ints.add(arg)
        elif head == "eq" and len(node) == 3:
            sym = _quoted_sym(node[2])
            if sym and isinstance(node[1], SymTok) and node[1].name == "mode":
                modes.add(sym)
        elif head == "memq" and len(node) == 3:
            sym = _quoted_sym(node[1])
            if sym and isinstance(node[2], SymTok) and node[2].name == "flags":
                flags.add(sym)
        elif head in (
            "flp-h13--a-config-lookup",
            "flp-h13--b-config-lookup",
            "assq",
        ) and len(node) >= 2:
            sym = _quoted_sym(node[1])
            if sym and sym != "key":
                config_keys.add(sym)
        for child in node:
            walk(child)

    for form in forms:
        walk(form)

    neighbor_ints: set[int] = set()
    for val in ints:
        if abs(val) <= 20:
            neighbor_ints.add(val - 1)
            neighbor_ints.add(val + 1)
    neighbor_ints -= ints

    return BranchHints(
        strings=sorted(strings),
        ints=sorted(ints),
        neighbor_ints=sorted(neighbor_ints),
        mode_symbols=sorted(modes),
        flag_symbols=sorted(flags),
        config_keys=sorted(config_keys),
    )


# ---------------------------------------------------------------------------
# Elisp wire encoding & persistent live Emacs 32 --batch worker
# ---------------------------------------------------------------------------


def elisp_quote_str(s: str) -> str:
    out: list[str] = ['"']
    for ch in s:
        cp = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= cp < 127:
            out.append(ch)
        elif cp <= 0xFFFF:
            out.append(f"\\u{cp:04x}")
        else:
            out.append(f"\\U{cp:08x}")
    out.append('"')
    return "".join(out)


def to_elisp_data(val: Any) -> str:
    if val is None:
        return "nil"
    if isinstance(val, bool):
        return "t" if val else "nil"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, str):
        return elisp_quote_str(val)
    if isinstance(val, list):
        if not val:
            return "nil"
        return "(" + " ".join(to_elisp_data(x) for x in val) + ")"
    raise TypeError(f"Unsupported value for Elisp serialization: {type(val)!r}")


def format_run_pair_expr(
    fn_a: str, fn_b: str, inp: dict[str, Any]
) -> str:
    mode_expr = f"'{inp['mode']}"
    cfg_items = " ".join(
        f"({k} . {v})" for k, v in inp["config_alist"]
    )
    cfg_expr = f"'({cfg_items})" if cfg_items else "nil"
    tree_expr = f"'{to_elisp_data(inp['tree'])}" if inp["tree"] else "nil"
    buf_expr = elisp_quote_str(inp["buffer_text"])
    cursor_expr = str(inp["cursor_offset"])
    adj_expr = str(inp["adjustment"])
    flags_items = " ".join(inp["flags"])
    flags_expr = f"'({flags_items})" if flags_items else "nil"
    return (
        f"(flp-h13--run-pair #'{fn_a} #'{fn_b} {mode_expr} {cfg_expr} "
        f"{tree_expr} {buf_expr} {cursor_expr} {adj_expr} {flags_expr})"
    )


class EmacsBatchWorker:
    """Persistent live EMACS_BIN --batch subprocess over pure-ASCII pipe."""

    def __init__(self, emacs_bin: str, load_heldout: bool = True) -> None:
        if not os.path.isfile(emacs_bin) or not os.access(emacs_bin, os.X_OK):
            raise FileNotFoundError(f"EMACS_BIN not executable: {emacs_bin}")
        self.emacs_bin = emacs_bin
        self._tmpdir = tempfile.TemporaryDirectory(prefix="flp_h13_")
        self._harness_path = os.path.join(self._tmpdir.name, "harness.el")
        self._impl_a_path = os.path.join(self._tmpdir.name, "impl_a.el")
        self._impl_b_path = os.path.join(self._tmpdir.name, "impl_b.el")
        self._heldout_path = os.path.join(self._tmpdir.name, "heldout_patch.el")

        with open(self._harness_path, "w", encoding="ascii") as f:
            f.write(HARNESS_ELISP)
        with open(self._impl_a_path, "w", encoding="ascii") as f:
            f.write(IMPL_A_ELISP)
        with open(self._impl_b_path, "w", encoding="ascii") as f:
            f.write(IMPL_B_ELISP)
        if load_heldout:
            with open(self._heldout_path, "w", encoding="ascii") as f:
                f.write(HELDOUT_ELISP_PATCH)

        self._stderr_file = tempfile.TemporaryFile(mode="w+")
        cmd = [
            emacs_bin,
            "--batch",
            "--quick",
            "--load",
            self._harness_path,
            "--load",
            self._impl_a_path,
            "--load",
            self._impl_b_path,
        ]
        if load_heldout:
            cmd.extend(["--load", self._heldout_path])
        cmd.extend(["--eval", "(flp-h13--batch-loop)"])

        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._stderr_file,
            text=True,
            encoding="ascii",
            bufsize=1,
        )
        self.eval_count = 0

    def run_pair(
        self, fn_a: str, fn_b: str, inp: dict[str, Any]
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        expr = format_run_pair_expr(fn_a, fn_b, inp)
        self.proc.stdin.write(expr + "\n")
        self.proc.stdin.flush()
        self.eval_count += 1

        while True:
            line = self.proc.stdout.readline()
            if not line:
                self._stderr_file.seek(0)
                stderr_text = self._stderr_file.read()
                raise RuntimeError(
                    f"Emacs batch worker exited unexpectedly (rc={self.proc.poll()}): {stderr_text}"
                )
            if line.startswith(RESPONSE_PREFIX):
                payload = json.loads(line[len(RESPONSE_PREFIX) :].strip())
                if not payload.get("ok"):
                    raise RuntimeError(f"Emacs eval error: {payload.get('error')}")
                return payload["a"], payload["b"]

    def close(self) -> None:
        try:
            if self.proc.poll() is None and self.proc.stdin is not None:
                self.proc.stdin.write("QUIT\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=5)
        except Exception:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=5)
        finally:
            self._stderr_file.close()
            self._tmpdir.cleanup()

    def __enter__(self) -> "EmacsBatchWorker":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Hypothesis-style ChoiceStream & invariant-preserving generator
# ---------------------------------------------------------------------------


class Overrun(Exception):
    """Raised when a candidate byte stream is too short to finish generation."""


class ChoiceBuffer:
    """PRNG byte stream supporting recording (fuzz) and replay (shrink)."""

    def __init__(
        self,
        data: list[int] | tuple[int, ...] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self._replay = data is not None
        self.data: list[int] = list(data) if data is not None else []
        self._pos = 0
        self._rng = rng

    def draw_byte(self) -> int:
        if self._replay:
            if self._pos >= len(self.data):
                raise Overrun()
            b = self.data[self._pos]
            self._pos += 1
            return b
        assert self._rng is not None
        b = self._rng.randint(0, 255)
        self.data.append(b)
        self._pos += 1
        return b

    def draw_signed(self, lo: int, hi: int) -> int:
        """Zigzag byte mapping so lowering byte toward 0 shrinks toward 0."""
        b = self.draw_byte()
        mag = (b + 1) // 2
        val = -mag if (b % 2 == 1) else mag
        if val < lo:
            return lo + (b % (hi - lo + 1))
        if val > hi:
            return lo + (b % (hi - lo + 1))
        return val

    def consumed(self) -> tuple[int, ...]:
        return tuple(self.data[: self._pos])


def tree_depth(node: Any) -> int:
    if isinstance(node, list):
        if not node:
            return 1
        return 1 + max(tree_depth(x) for x in node)
    return 0


def tree_node_count(node: Any) -> int:
    if isinstance(node, list):
        return 1 + sum(tree_node_count(x) for x in node)
    return 1


def input_size_bytes(inp: dict[str, Any]) -> int:
    return len(json.dumps(inp, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def check_generator_invariants(inp: dict[str, Any]) -> bool:
    """Verify every structural invariant embedded in generate_input."""
    if inp.get("mode") not in GENERAL_MODES:
        return False
    if not isinstance(inp.get("adjustment"), int) or isinstance(inp["adjustment"], bool):
        return False
    buf = inp.get("buffer_text")
    cur = inp.get("cursor_offset")
    if not isinstance(buf, str) or not isinstance(cur, int):
        return False
    if not (0 <= cur <= len(buf)):
        return False
    cfg = inp.get("config_alist")
    if not isinstance(cfg, list):
        return False
    for pair in cfg:
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or not isinstance(pair[0], str)
            or not isinstance(pair[1], int)
        ):
            return False
    flags = inp.get("flags")
    if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
        return False
    tree = inp.get("tree")
    if not isinstance(tree, list):
        return False
    if tree_depth(tree) > 8 or tree_node_count(tree) > 48:
        return False

    def _valid_tree(n: Any) -> bool:
        if isinstance(n, int) and not isinstance(n, bool):
            return True
        if isinstance(n, list):
            return all(_valid_tree(c) for c in n)
        return False

    return _valid_tree(tree)


def generate_input(buf: ChoiceBuffer, hints: BranchHints) -> dict[str, Any]:
    """Generate a structurally valid input from ChoiceBuffer + AST hints.

    Combines context-aware AST hints (from Impl-A/Impl-B ONLY) with blind
    general-purpose pools (Unicode multibyte chars, signed ints, repeated
    alist keys, nested trees).
    """
    mode_pool = hints.mode_symbols if hints.mode_symbols else GENERAL_MODES
    mode = mode_pool[buf.draw_byte() % len(mode_pool)]

    # Adjustment: standard Hypothesis-style boundary bias toward 0/-1/1,
    # mixed with AST ints and wide signed zigzag range.
    adj_kind = buf.draw_byte() % 20
    adj_raw = buf.draw_byte()
    if adj_kind < 4:
        adjustment = (0, -1, 1)[adj_raw % 3]
    elif adj_kind < 10 and hints.ints:
        adjustment = hints.ints[adj_raw % len(hints.ints)]
    else:
        mag = (adj_raw + 1) // 2
        signed = -mag if (adj_raw % 2 == 1) else mag
        adjustment = max(-25, min(25, signed))

    # Buffer text: length 0..10 segments; each segment takes fixed 2 bytes so
    # deletion shrinking stays aligned. Includes blind Unicode multibyte pool.
    seg_count = buf.draw_byte() % 11
    segs: list[str] = []
    for _ in range(seg_count):
        kind = buf.draw_byte() % 10
        val = buf.draw_byte()
        if kind == 0 and hints.strings:
            segs.append(hints.strings[val % len(hints.strings)])
        elif kind in (1, 2, 3):
            segs.append(GENERAL_UNICODE_CHARS[val % len(GENERAL_UNICODE_CHARS)])
        else:
            segs.append(GENERAL_ASCII_CHARS[val % len(GENERAL_ASCII_CHARS)])
    buffer_text = "".join(segs)

    # Structural invariant: cursor_offset is ALWAYS in [0, len(buffer_text)].
    cur_raw = buf.draw_byte()
    cursor_offset = 0 if not buffer_text else cur_raw % (len(buffer_text) + 1)

    # Config alist: length 0..6, keys from pool (allows duplicates naturally).
    cfg_keys = hints.config_keys if hints.config_keys else GENERAL_CONFIG_KEYS
    cfg_len = buf.draw_byte() % 7
    config_alist: list[list[Any]] = []
    for _ in range(cfg_len):
        key_b = buf.draw_byte()
        val_b = buf.draw_byte()
        key = cfg_keys[key_b % len(cfg_keys)]
        if val_b % 10 < 3 and hints.ints:
            if val_b % 10 < 2 or not hints.neighbor_ints:
                val = hints.ints[(val_b // 3) % len(hints.ints)]
            else:
                val = hints.neighbor_ints[(val_b // 3) % len(hints.neighbor_ints)]
        else:
            # Zigzag signed small int in [-5, 10] with 0 at byte 0.
            shifted = val_b % 16
            mag = (shifted + 1) // 2
            val = -mag if (shifted % 2 == 1) else mag
            val = max(-5, min(10, val))
        config_alist.append([key, val])

    # Flags: length 0..3 mixing hinted and general flags.
    flags_len = buf.draw_byte() % 4
    flags: list[str] = []
    for _ in range(flags_len):
        fb = buf.draw_byte()
        if fb % 2 == 0 and hints.flag_symbols:
            flags.append(hints.flag_symbols[(fb // 2) % len(hints.flag_symbols)])
        else:
            flags.append(GENERAL_FLAGS[(fb // 2) % len(GENERAL_FLAGS)])

    # Tree: depth 0..8 spine with optional sibling leaves (bounded size).
    target_depth = buf.draw_byte() % 9
    tree: list[Any]
    if target_depth == 0:
        tree = []
    else:
        leaf_b = buf.draw_byte()
        if leaf_b % 5 == 0 and hints.ints:
            leaf = hints.ints[(leaf_b // 5) % len(hints.ints)]
        else:
            mag = ((leaf_b % 19) + 1) // 2
            leaf = -mag if (leaf_b % 2 == 1) else mag
        node: list[Any] = [leaf]
        for _ in range(target_depth - 1):
            sib_kind = buf.draw_byte() % 3
            sib_b = buf.draw_byte()
            mag = ((sib_b % 11) + 1) // 2
            sib = -mag if (sib_b % 2 == 1) else mag
            if sib_kind == 1:
                node = [node, sib]
            elif sib_kind == 2:
                node = [sib, node]
            else:
                node = [node]
        tree = node

    return {
        "mode": mode,
        "adjustment": adjustment,
        "buffer_text": buffer_text,
        "cursor_offset": cursor_offset,
        "config_alist": config_alist,
        "flags": flags,
        "tree": tree,
    }


# ---------------------------------------------------------------------------
# Generic canonical Behavior IR comparator (zero knowledge of bug IDs)
# ---------------------------------------------------------------------------


def _alist_to_dict(val: Any) -> dict[str, Any] | None:
    if not isinstance(val, dict) or val.get("t") != "list":
        return None
    out: dict[str, Any] = {}
    for item in val.get("v", []):
        if (
            not isinstance(item, dict)
            or item.get("t") != "cons"
            or not isinstance(item.get("car"), dict)
            or item["car"].get("t") != "sym"
        ):
            return None
        out[item["car"]["v"]] = item["cdr"]
    return out


def _is_signed_zero_diff(a: Any, b: Any) -> bool:
    if (
        isinstance(a, dict)
        and isinstance(b, dict)
        and a.get("t") == "float"
        and b.get("t") == "float"
    ):
        return {a.get("s"), b.get("s")} == {"0.0", "-0.0"}
    return False


def diff_behavior_ir(
    ir_a: dict[str, Any], ir_b: dict[str, Any], compare_fields: list[str]
) -> tuple[list[str], dict[str, Any]]:
    """Compare two Behavior IR records over compare_fields.

    Returns (diff_atoms, field_diffs). Completely generic and unaware of any
    planted or held-out bug definitions.
    """
    atoms: list[str] = []
    details: dict[str, Any] = {}

    if "return_value" in compare_fields:
        va = ir_a["return_value"]
        vb = ir_b["return_value"]
        if va != vb:
            da = _alist_to_dict(va)
            db = _alist_to_dict(vb)
            if da is not None and db is not None and set(da.keys()) == set(db.keys()):
                for k in sorted(da.keys()):
                    if da[k] != db[k]:
                        kind = "signed_zero" if _is_signed_zero_diff(da[k], db[k]) else "value"
                        atom = f"return_value.{k}:{kind}"
                        atoms.append(atom)
                        details[atom] = {"a": da[k], "b": db[k]}
            else:
                kind = "signed_zero" if _is_signed_zero_diff(va, vb) else "value"
                atom = f"return_value:{kind}"
                atoms.append(atom)
                details[atom] = {"a": va, "b": vb}

    if "error_symbol" in compare_fields:
        ea = ir_a["error_symbol"]
        eb = ir_b["error_symbol"]
        if ea != eb:
            atom = f"error_symbol:{ea}!={eb}"
            atoms.append(atom)
            details[atom] = {"a": ea, "b": eb}

    if "buffer_after_text" in compare_fields:
        if ir_a["buffer_after_text"] != ir_b["buffer_after_text"]:
            atom = "buffer_after_text:mismatch"
            atoms.append(atom)
            details[atom] = {
                "a": ir_a["buffer_after_text"],
                "b": ir_b["buffer_after_text"],
            }

    if "buffer_point" in compare_fields:
        if ir_a["buffer_point"] != ir_b["buffer_point"]:
            atom = "buffer_point:mismatch"
            atoms.append(atom)
            details[atom] = {"a": ir_a["buffer_point"], "b": ir_b["buffer_point"]}

    if "match_data_preserved" in compare_fields:
        if ir_a["match_data_preserved"] != ir_b["match_data_preserved"]:
            atom = "match_data_preserved:mismatch"
            atoms.append(atom)
            details[atom] = {
                "a": ir_a["match_data_preserved"],
                "b": ir_b["match_data_preserved"],
            }

    if "global_var_deltas" in compare_fields:
        ga = ir_a["global_var_deltas"]
        gb = ir_b["global_var_deltas"]
        if ga != gb:
            for k in sorted(set(ga.keys()) | set(gb.keys())):
                if ga.get(k) != gb.get(k):
                    atom = f"global_var_deltas.{k}:mismatch"
                    atoms.append(atom)
                    details[atom] = {"a": ga.get(k), "b": gb.get(k)}

    if "ordered_io_effects" in compare_fields:
        ia = ir_a["ordered_io_effects"]
        ib = ir_b["ordered_io_effects"]
        if ia != ib:
            kind = "length_mismatch" if len(ia) != len(ib) else "order_or_content"
            atom = f"ordered_io_effects:{kind}"
            atoms.append(atom)
            details[atom] = {"a": ia, "b": ib}

    return atoms, details


# ---------------------------------------------------------------------------
# Integrated Choice-Stream Shrinker (Hypothesis / Conjecture style)
# ---------------------------------------------------------------------------


def shrink_choice_stream(
    initial_stream: tuple[int, ...],
    initial_inp: dict[str, Any],
    hints: BranchHints,
    predicate: Callable[[dict[str, Any]], bool],
    max_evals: int = 160,
) -> tuple[tuple[int, ...], dict[str, Any], int, int]:
    """Shrink the underlying byte stream while re-running generate_input.

    Returns (best_stream, best_input, evals_used, invariant_violations).
    """
    best_stream = list(initial_stream)
    best_inp = initial_inp
    best_key = (input_size_bytes(best_inp), len(best_stream), sum(best_stream))
    evals_used = 0
    invariant_violations = 0
    seen_streams: set[tuple[int, ...]] = {initial_stream}

    def try_candidate(cand: list[int]) -> bool:
        nonlocal best_stream, best_inp, best_key, evals_used, invariant_violations
        if evals_used >= max_evals:
            return False
        t_cand = tuple(cand)
        if t_cand in seen_streams:
            return False
        seen_streams.add(t_cand)
        try:
            cb = ChoiceBuffer(data=cand)
            cand_inp = generate_input(cb, hints)
            trimmed = list(cb.consumed())
        except Overrun:
            return False
        if not check_generator_invariants(cand_inp):
            invariant_violations += 1
            return False
        cand_key = (input_size_bytes(cand_inp), len(trimmed), sum(trimmed))
        if cand_key >= best_key:
            return False
        evals_used += 1
        if predicate(cand_inp):
            best_stream = trimmed
            best_inp = cand_inp
            best_key = cand_key
            return True
        return False

    improved = True
    while improved and evals_used < max_evals:
        improved = False

        # Pass 1: Zero out slices of decreasing width.
        width = max(1, len(best_stream) // 2)
        while width >= 1 and evals_used < max_evals:
            i = 0
            while i < len(best_stream) and evals_used < max_evals:
                if any(best_stream[i : i + width]):
                    cand = list(best_stream)
                    for j in range(i, min(i + width, len(cand))):
                        cand[j] = 0
                    if try_candidate(cand):
                        improved = True
                        continue
                i += width
            width //= 2

        # Pass 2: Delete aligned chunks (size 2, then 1).
        for chunk in (4, 2, 1):
            i = 0
            while i + chunk <= len(best_stream) and evals_used < max_evals:
                cand = best_stream[:i] + best_stream[i + chunk :]
                if try_candidate(cand):
                    improved = True
                    continue
                i += 1

        # Pass 3: Binary-search lower individual bytes toward 0.
        i = 0
        while i < len(best_stream) and evals_used < max_evals:
            cur_val = best_stream[i]
            if cur_val > 0:
                lo = 0
                hi = cur_val
                while lo < hi and evals_used < max_evals:
                    mid = (lo + hi) // 2
                    cand = list(best_stream)
                    cand[i] = mid
                    if try_candidate(cand):
                        hi = best_stream[i]
                        improved = True
                    else:
                        lo = mid + 1
            i += 1

        # Pass 4: Swap adjacent descending bytes for canonical ordering.
        i = 0
        while i + 1 < len(best_stream) and evals_used < max_evals:
            if best_stream[i] > best_stream[i + 1]:
                cand = list(best_stream)
                cand[i], cand[i + 1] = cand[i + 1], cand[i]
                if try_candidate(cand):
                    improved = True
            i += 1

    return tuple(best_stream), best_inp, evals_used, invariant_violations


# ---------------------------------------------------------------------------
# Post-hoc ground-truth evaluator (separate from blind Compare(A, B))
# ---------------------------------------------------------------------------

PLANTED_BUG_IDS = [
    "D1_return_signed_zero",
    "D2_buffer_point_no_save_excursion",
    "D3_match_data_clobbered",
    "D4_error_symbol_mismatch",
    "D5_io_effect_duplicate_or_missing",
    "D6_recursion_depth_boundary",
]

HELDOUT_BUG_IDS = [
    "H7_unicode_char_vs_byte_offset",
    "H8_negative_integer_boundary",
    "H9_duplicate_key_alist_precedence",
]


def _has_multibyte_prefix(text: str, cursor_offset: int) -> bool:
    prefix = text[:cursor_offset]
    return len(prefix.encode("utf-8")) != len(prefix)


def _has_duplicate_distinct_key(config_alist: list[list[Any]]) -> bool:
    seen: dict[str, int] = {}
    for k, v in config_alist:
        if k in seen and seen[k] != v:
            return True
        seen[k] = v
    return False


def classify_ground_truth_bugs(
    inp: dict[str, Any],
    ir_a: dict[str, Any],
    ir_b: dict[str, Any],
    atoms: list[str],
    compare_fields: list[str],
) -> list[str]:
    """Map an observed Behavior IR diff witness to ground-truth bug IDs."""
    hits: list[str] = []
    atom_set = set(atoms)

    if "return_value.quote:signed_zero" in atom_set:
        hits.append("D1_return_signed_zero")

    if (
        "buffer_point" in compare_fields
        and "buffer_point:mismatch" in atom_set
        and inp["mode"] == "transform"
        and "TODO:" in inp["buffer_text"]
    ):
        hits.append("D2_buffer_point_no_save_excursion")

    if (
        "match_data_preserved" in compare_fields
        and "match_data_preserved:mismatch" in atom_set
        and ir_a["match_data_preserved"] is True
        and ir_b["match_data_preserved"] is False
    ):
        hits.append("D3_match_data_clobbered")

    if (
        "error_symbol" in compare_fields
        and ir_a["error_symbol"] == "wrong-type-argument"
        and ir_b["error_symbol"] == "user-error"
    ):
        hits.append("D4_error_symbol_mismatch")

    if (
        "ordered_io_effects" in compare_fields
        and ir_a["ordered_io_effects"] != ir_b["ordered_io_effects"]
        and ir_b["ordered_io_effects"].count("write:ledger")
        > ir_a["ordered_io_effects"].count("write:ledger")
    ):
        hits.append("D5_io_effect_duplicate_or_missing")

    if "return_value.tree-sum:value" in atom_set and tree_depth(inp["tree"]) >= 6:
        hits.append("D6_recursion_depth_boundary")

    if (
        (
            "return_value.cursor-col:value" in atom_set
            or "global_var_deltas.flp-h13--last-offset:mismatch" in atom_set
        )
        and _has_multibyte_prefix(inp["buffer_text"], inp["cursor_offset"])
    ):
        hits.append("H7_unicode_char_vs_byte_offset")

    if "return_value.net-adj:value" in atom_set and inp["adjustment"] < 0:
        hits.append("H8_negative_integer_boundary")

    cfg_diff = any(
        k in atom_set
        for k in (
            "return_value.cfg-tax:value",
            "return_value.cfg-tier:value",
            "return_value.cfg-cap:value",
        )
    )
    dup_limit_err = (
        "error_symbol" in compare_fields
        and ir_a["error_symbol"] != ir_b["error_symbol"]
        and any(k == "limit" for k, _ in inp["config_alist"])
        and ir_b["error_symbol"] != "user-error"
    )
    if (cfg_diff or dup_limit_err) and _has_duplicate_distinct_key(
        inp["config_alist"]
    ):
        hits.append("H9_duplicate_key_alist_precedence")

    return hits


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Experiment driver
# ---------------------------------------------------------------------------


def run_experiment(
    emacs_bin: str,
    trials: int,
    seed: int,
    planted_bad: bool,
    max_shrink_evals: int,
) -> tuple[dict[str, Any], int]:
    t0 = time.monotonic()
    compare_fields = PLANTED_BAD_FIELDS if planted_bad else ALL_BEHAVIOR_FIELDS

    # Phase 1: AST branch-guided literal extraction on Impl-A + Impl-B ONLY.
    # HELDOUT_ELISP_PATCH is strictly excluded from extraction.
    scanned_source = IMPL_A_ELISP + "\n" + IMPL_B_ELISP
    hints = extract_branch_hints(scanned_source)

    ast_audit = {
        "impl_source_sha256": _sha256_text(scanned_source),
        "heldout_patch_sha256": _sha256_text(HELDOUT_ELISP_PATCH),
        "extracted_strings": hints.strings,
        "extracted_ints": hints.ints,
        "extracted_neighbor_ints": hints.neighbor_ints,
        "extracted_mode_symbols": hints.mode_symbols,
        "extracted_flag_symbols": hints.flag_symbols,
        "extracted_config_keys": hints.config_keys,
        "heldout_loaded_after_extraction": True,
    }

    rng = random.Random(seed)
    eval_cache: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    cache_hits = 0

    with EmacsBatchWorker(emacs_bin=emacs_bin, load_heldout=True) as worker:

        def eval_cached(inp: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
            nonlocal cache_hits
            key = json.dumps(inp, sort_keys=True, ensure_ascii=False)
            if key in eval_cache:
                cache_hits += 1
                return eval_cache[key]
            pair = worker.run_pair("flp-h13--impl-a", "flp-h13--impl-b", inp)
            eval_cache[key] = pair
            return pair

        # Phase 2: Blind discovery via integrated choice-stream generation.
        discovered_by_atom: dict[str, tuple[tuple[int, ...], dict[str, Any]]] = {}
        witness_by_bug: dict[
            str, tuple[tuple[int, ...], dict[str, Any], list[str]]
        ] = {}
        self_check_pool: list[dict[str, Any]] = []
        invariant_violations = 0

        for idx in range(trials):
            cb = ChoiceBuffer(rng=rng)
            inp = generate_input(cb, hints)
            stream = cb.consumed()
            if not check_generator_invariants(inp):
                invariant_violations += 1
                continue
            if idx < 50:
                self_check_pool.append(inp)

            ir_a, ir_b = eval_cached(inp)
            atoms, _ = diff_behavior_ir(ir_a, ir_b, compare_fields)
            for atom in atoms:
                if atom not in discovered_by_atom:
                    discovered_by_atom[atom] = (stream, inp)

            # Separate post-hoc witness recording (does not influence generation).
            bug_hits = classify_ground_truth_bugs(
                inp, ir_a, ir_b, atoms, compare_fields
            )
            for bug_id in bug_hits:
                if bug_id not in witness_by_bug:
                    witness_by_bug[bug_id] = (stream, inp, atoms)

        # Phase 3: Mandatory self-comparison control Compare(Impl-A, Impl-A).
        self_check_inputs = list(self_check_pool)
        for _, inp, _ in witness_by_bug.values():
            self_check_inputs.append(inp)
        self_divergences = 0
        for inp in self_check_inputs:
            sa, sb = worker.run_pair("flp-h13--impl-a", "flp-h13--impl-a", inp)
            s_atoms, _ = diff_behavior_ir(sa, sb, ALL_BEHAVIOR_FIELDS)
            if s_atoms:
                self_divergences += 1

        # Phase 4: Hypothesis-style integrated choice-stream shrinking per bug.
        def build_bug_report(bug_id: str) -> dict[str, Any]:
            nonlocal invariant_violations
            if bug_id not in witness_by_bug:
                return {
                    "caught": False,
                    "initial_size": None,
                    "shrunk_size": None,
                    "compression_ratio": None,
                    "reduction_pct": None,
                    "diff_fields": [],
                    "shrink_evals": 0,
                    "initial_input": None,
                    "minimal_input": None,
                    "minimal_ir_diff": None,
                }
            init_stream, init_inp, _ = witness_by_bug[bug_id]
            init_size = input_size_bytes(init_inp)

            def still_hits(cand_inp: dict[str, Any]) -> bool:
                ca, cb_ir = eval_cached(cand_inp)
                c_atoms, _ = diff_behavior_ir(ca, cb_ir, compare_fields)
                return bug_id in classify_ground_truth_bugs(
                    cand_inp, ca, cb_ir, c_atoms, compare_fields
                )

            min_stream, min_inp, s_evals, s_viol = shrink_choice_stream(
                initial_stream=init_stream,
                initial_inp=init_inp,
                hints=hints,
                predicate=still_hits,
                max_evals=max_shrink_evals,
            )
            invariant_violations += s_viol
            ma, mb = eval_cached(min_inp)
            m_atoms, m_details = diff_behavior_ir(ma, mb, compare_fields)
            shrunk_size = input_size_bytes(min_inp)
            ratio = round(init_size / shrunk_size, 3) if shrunk_size > 0 else 0.0
            reduction_pct = (
                round((1.0 - shrunk_size / init_size) * 100.0, 2)
                if init_size > 0
                else 0.0
            )
            return {
                "caught": True,
                "initial_size": init_size,
                "shrunk_size": shrunk_size,
                "initial_choice_len": len(init_stream),
                "shrunk_choice_len": len(min_stream),
                "compression_ratio": ratio,
                "reduction_pct": reduction_pct,
                "diff_fields": sorted(m_atoms),
                "shrink_evals": s_evals,
                "initial_input": init_inp,
                "minimal_input": min_inp,
                "minimal_ir_diff": m_details,
            }

        planted_results = {bid: build_bug_report(bid) for bid in PLANTED_BUG_IDS}
        heldout_results = {bid: build_bug_report(bid) for bid in HELDOUT_BUG_IDS}
        emacs_evals_total = worker.eval_count

    wall_seconds = round(time.monotonic() - t0, 3)

    planted_caught = sum(1 for r in planted_results.values() if r["caught"])
    heldout_caught = sum(1 for r in heldout_results.values() if r["caught"])
    all_results = {**planted_results, **heldout_results}
    missed_bugs = [bid for bid, r in all_results.items() if not r["caught"]]
    ratios = [
        r["compression_ratio"]
        for r in all_results.values()
        if r["caught"] and r["compression_ratio"] is not None
    ]
    avg_ratio = round(sum(ratios) / len(ratios), 3) if ratios else 0.0

    side_effect_required_misses = [
        "D2_buffer_point_no_save_excursion",
        "D3_match_data_clobbered",
        "D5_io_effect_duplicate_or_missing",
    ]

    if planted_bad:
        missed_side_effects = [
            b for b in side_effect_required_misses if not planted_results[b]["caught"]
        ]
        if self_divergences == 0 and len(missed_side_effects) == len(
            side_effect_required_misses
        ):
            control_status = "PASS_PROVED_BLINDNESS"
            verdict = "PLANTED_BAD_CONTROL_PROVED"
            exit_code = 2  # Mandatory non-zero exit under --planted-bad.
        else:
            control_status = "FAIL_CONTROL_UNEXPECTED"
            verdict = "FAIL"
            exit_code = 3
    else:
        if (
            self_divergences == 0
            and invariant_violations == 0
            and planted_caught == len(PLANTED_BUG_IDS)
            and heldout_caught == len(HELDOUT_BUG_IDS)
        ):
            control_status = "PASS"
            verdict = "PASS"
            exit_code = 0
        else:
            control_status = "FAIL"
            verdict = "FAIL"
            exit_code = 1

    report = {
        "experiment": "H13",
        "title": (
            "fREPL Cross-Implementation Compare(A, B) Over Canonical Behavior IR "
            "+ Hypothesis-Style Choice-Stream Shrinking"
        ),
        "emacs_bin": emacs_bin,
        "seed": seed,
        "trials_run": trials,
        "wall_clock_seconds": wall_seconds,
        "planted_bad_mode": planted_bad,
        "compare_fields": compare_fields,
        "ast_hint_audit": ast_audit,
        "self_comparison": {
            "inputs_checked": len(self_check_inputs),
            "divergences": self_divergences,
            "status": "PASS" if self_divergences == 0 else "FAIL",
        },
        "planted_results": planted_results,
        "heldout_results": heldout_results,
        "summary": {
            "planted_caught": planted_caught,
            "planted_total": len(PLANTED_BUG_IDS),
            "heldout_caught": heldout_caught,
            "heldout_total": len(HELDOUT_BUG_IDS),
            "total_caught": planted_caught + heldout_caught,
            "total_bugs": len(PLANTED_BUG_IDS) + len(HELDOUT_BUG_IDS),
            "missed_bugs": missed_bugs,
            "invariant_violations_during_shrink": invariant_violations,
            "avg_compression_ratio": avg_ratio,
            "raw_diff_atoms_discovered": sorted(discovered_by_atom.keys()),
            "emacs_evals_total": emacs_evals_total,
            "cache_hits": cache_hits,
            "control_status": control_status,
        },
        "verdict": verdict,
    }
    return report, exit_code


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "H13: Cross-implementation Compare(A, B) over canonical Behavior IR "
            "with Hypothesis-style choice-stream shrinking."
        )
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Path to write JSON experiment report.",
    )
    parser.add_argument(
        "--emacs",
        default=os.environ.get("EMACS_BIN", DEFAULT_EMACS_BIN),
        help="Path to live GNU Emacs 32 binary.",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=600,
        help="Number of random choice-stream trials for discovery (default: 600).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20270101,
        help="Deterministic PRNG seed (default: 20270101).",
    )
    parser.add_argument(
        "--max-shrink-evals",
        type=int,
        default=160,
        help="Maximum shrink evaluations per discovered bug (default: 160).",
    )
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help=(
            "Negative control: compare return values only (strip side-effect "
            "and error-symbol checks) and exit non-zero."
        ),
    )
    args = parser.parse_args()

    report, exit_code = run_experiment(
        emacs_bin=args.emacs,
        trials=args.trials,
        seed=args.seed,
        planted_bad=args.planted_bad,
        max_shrink_evals=args.max_shrink_evals,
    )

    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            f.write("\n")

    s = report["summary"]
    print(
        f"H13 verdict={report['verdict']} "
        f"planted={s['planted_caught']}/{s['planted_total']} "
        f"heldout={s['heldout_caught']}/{s['heldout_total']} "
        f"self_div={report['self_comparison']['divergences']} "
        f"inv_viol={s['invariant_violations_during_shrink']} "
        f"avg_shrink_ratio={s['avg_compression_ratio']}x "
        f"time={report['wall_clock_seconds']}s"
    )
    if s["missed_bugs"]:
        print(f"missed_bugs={','.join(s['missed_bugs'])}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
