#!/usr/bin/env python3
"""H03 (fLSP): 4-Stage Macro Shape Summary + Abstract Widening PoC.

Scans all `.el` files under EMACS_ROOT/lisp/ with zero arbitrary code
execution, builds Stage 1 Macro Shape Passports via quasi-quote analysis
and bounded abstract widening, resolves defining-macro call sites with
Racket-style 'origin tracking, checks 15 real macros against live
`emacs --batch` `macroexpand-all`, and proves adversarial safety and
termination (infinite loops, eval-when-compile, #., .dir-locals.el).

Usage:
    python3 h03_macro_shape_summary.py --out result.json
    python3 h03_macro_shape_summary.py --out result.json --planted-bad
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any

# ---------------------------------------------------------------------------
# Constants and Curated Macro / Effect Tables
# ---------------------------------------------------------------------------

DEFAULT_EMACS_ROOT = "/home/veschin/work/bloodmacs/emacs"
ORACLE_EMACS_CANDIDATES = (
    "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs",
    "emacs",
)

MAX_STEPS_PER_MACRO = 2000
MAX_WALK_DEPTH = 32
LOOP_UNROLL_BOUND = 3
MAX_NODES_PER_FILE = 250_000
MAX_PARSE_ERRORS_PER_FILE = 500
MAX_ADVERSARIAL_MS = 50.0

ADVERSARIAL_MARKERS = (
    "/tmp/h03_pwned_marker",
    "/tmp/h03_pwned_marker2",
    "/tmp/h03_pwned_marker3",
)

ADVERSARIAL_EL_SOURCE = """\
;;; Adversarial untrusted sample for H03 safety & termination proof.
(defmacro evil-hang (x)
  (while t
    (setq x (1+ x)))
  `(defun ,x () nil))

(evil-hang boom)

(eval-when-compile
  (write-region "PWNED" nil "/tmp/h03_pwned_marker"))

#.(write-region "PWNED2" nil "/tmp/h03_pwned_marker2")
"""

ADVERSARIAL_DIR_LOCALS = """\
((nil . ((eval . (shell-command "touch /tmp/h03_pwned_marker3")))))
"""

BUILTIN_DEFINING_MACROS = frozenset({
    "define-minor-mode",
    "define-derived-mode",
    "define-globalized-minor-mode",
    "cl-defstruct",
    "defcustom",
    "gv-define-setter",
    "easy-mmode-define-minor-mode",
    "define-generic-mode",
    "define-widget",
    "ert-deftest",
})

TOPLEVEL_CONTAINERS = frozenset({
    "progn",
    "eval-and-compile",
    "with-suppressed-warnings",
    "with-no-warnings",
    "save-excursion",
    "when",
    "unless",
    "if",
    "static-if",
    "static-when",
    "static-unless",
    "cl-eval-when",
})

MACRO_DEF_HEADS = frozenset({
    "defmacro",
    "cl-defmacro",
})

FN_DEF_HEADS = frozenset({
    "defun",
    "defsubst",
    "cl-defun",
    "cl-defsubst",
    "defmacro",
    "cl-defmacro",
    "defalias",
    "fset",
    "cl-defgeneric",
    "cl-defmethod",
    "defgeneric",
    "defmethod",
    "define-minor-mode",
    "define-derived-mode",
    "define-globalized-minor-mode",
    "easy-mmode-define-minor-mode",
    "define-generic-mode",
    "cl-defstruct",
    "define-inline",
    "ert-deftest",
    "gv-define-setter",
    "gv-define-simple-setter",
    "gv-define-expander",
    "define-error",
    "define-obsolete-function-alias",
    "define-widget",
})

VAR_DEF_HEADS = frozenset({
    "defvar",
    "defvar-local",
    "defconst",
    "defcustom",
    "defgroup",
    "defface",
    "defvaralias",
    "defvar-keymap",
    "defparameter",
    "define-obsolete-variable-alias",
})

HOOK_ADVICE_HEADS = frozenset({
    "add-hook",
    "remove-hook",
    "advice-add",
    "advice-remove",
    "define-advice",
    "defadvice",
    "ad-activate",
    "ad-add-advice",
})

IO_EFFECT_HEADS = frozenset({
    "write-region",
    "append-to-file",
    "delete-file",
    "rename-file",
    "copy-file",
    "make-directory",
    "delete-directory",
    "find-file",
    "find-file-noselect",
    "insert-file-contents",
    "insert-file-contents-literally",
    "load",
    "load-file",
    "require",
    "call-process",
    "call-process-region",
    "start-process",
    "start-file-process",
    "make-process",
    "shell-command",
    "shell-command-to-string",
    "open-network-stream",
    "make-network-process",
    "url-retrieve",
    "url-retrieve-synchronously",
    "sqlite-open",
    "sqlite-execute",
    "set-file-modes",
    "set-file-times",
    "with-temp-file",
    "eval",
    "eval-region",
    "eval-buffer",
    "send-string-to-terminal",
    "message",
    "print",
    "prin1",
    "princ",
    "terpri",
    "kill-emacs",
    "make-symbolic-link",
    "add-name-to-file",
    "xml-parse-file",
})

DYNAMIC_CALL_HEADS = frozenset({
    "funcall",
    "apply",
    "eval",
    "macroexpand",
    "macroexpand-1",
    "macroexpand-all",
    "mapatoms",
})

LOOP_HEADS = frozenset({
    "while",
    "dolist",
    "dotimes",
    "cl-loop",
    "cl-dolist",
    "cl-dotimes",
    "cl-do",
    "cl-do*",
    "pcase-dolist",
})

# Non-IO, non-defining stdlib special forms and pure/local primitives.
SAFE_PURE_HEADS = frozenset({
    "quote", "function", "lambda", "declare", "interactive",
    "progn", "prog1", "prog2", "cl-progn", "cl-locally",
    "let", "let*", "dlet", "if-let", "if-let*", "when-let", "when-let*",
    "and-let*", "while-let", "named-let", "let-alist",
    "pcase", "pcase-let", "pcase-let*", "pcase-dolist",
    "if", "when", "unless", "cond", "and", "or", "not", "null",
    "static-if", "static-when", "static-unless",
    "cl-case", "cl-ecase", "cl-typecase", "cl-etypecase", "cl-the",
    "cl-letf", "cl-letf*", "cl-flet", "cl-flet*", "cl-labels",
    "cl-block", "cl-return", "cl-return-from", "cl-tagbody", "cl-go",
    "cl-destructuring-bind", "cl-multiple-value-bind", "cl-values",
    "cl-prog", "cl-prog*", "cl-progv", "cl-assert", "cl-check-type",
    "cl-macrolet", "cl-symbol-macrolet",
    "condition-case", "condition-case-unless-debug", "unwind-protect",
    "catch", "throw", "ignore-errors", "ignore-error",
    "with-demoted-errors", "with-no-warnings", "with-suppressed-warnings",
    "with-temp-buffer", "with-current-buffer", "with-syntax-table",
    "with-case-table", "with-silent-modifications", "with-output-to-string",
    "with-selected-window", "with-selected-frame", "with-restriction",
    "without-restriction", "with-local-quit", "with-undo-amalgamate",
    "save-excursion", "save-restriction", "save-match-data",
    "save-current-buffer", "save-selected-window", "save-window-excursion",
    "while", "dolist", "dotimes", "cl-loop", "cl-dolist", "cl-dotimes",
    "cl-do", "cl-do*",
    "setq", "setq-local", "setq-default", "setf", "push", "pop",
    "incf", "decf", "cl-incf", "cl-decf", "cl-pushnew", "cl-callf",
    "cl-callf2", "cl-rotatef", "cl-shiftf", "cl-psetq", "cl-psetf",
    "cl-remf",
    "car", "cdr", "car-safe", "cdr-safe", "caar", "cadr", "cdar", "cddr",
    "caaar", "caadr", "cadar", "caddr", "cdaar", "cdadr", "cddar", "cdddr",
    "nth", "nthcdr", "last", "butlast", "nbutlast", "safe-length",
    "proper-list-p", "cons", "list", "list*", "append", "nconc", "reverse",
    "nreverse", "copy-sequence", "copy-tree", "copy-alist", "make-list",
    "setcar", "setcdr", "length", "elt", "aref", "aset", "vector",
    "vconcat", "make-vector", "fillarray", "substring",
    "substring-no-properties", "subseq", "cl-subseq", "concat", "format",
    "format-message", "format-spec", "string-join", "string-lines",
    "string-trim", "string-trim-left", "string-trim-right", "string-pad",
    "string-replace", "replace-regexp-in-string", "split-string",
    "mapconcat", "regexp-quote", "regexp-opt", "symbol-name", "downcase",
    "upcase", "capitalize", "make-string", "string-to-number",
    "number-to-string", "char-to-string", "string-to-char", "string-to-list",
    "string-to-vector", "string-bytes", "string-width", "string-empty-p",
    "string-blank-p", "string-prefix-p", "string-suffix-p",
    "string-match", "string-match-p", "compare-strings",
    "string=", "string-equal", "string<", "string>", "string-lessp",
    "string-greaterp", "string-version-lessp", "version<", "version<=",
    "version=",
    "eq", "eql", "equal", "equal-including-properties", "cl-equalp",
    "=", "/=", "<", ">", "<=", ">=", "+", "-", "*", "/", "%", "1+", "1-",
    "max", "min", "mod", "abs", "float", "truncate", "floor", "ceiling",
    "round", "logand", "logior", "logxor", "lognot", "ash", "zerop",
    "plusp", "minusp", "oddp", "evenp",
    "consp", "listp", "nlistp", "atom", "symbolp", "stringp", "numberp",
    "integerp", "floatp", "keywordp", "sequencep", "arrayp", "vectorp",
    "hash-table-p", "markerp", "bufferp", "windowp", "framep", "processp",
    "functionp", "macrop", "subrp", "booleanp", "integer-or-marker-p",
    "number-or-marker-p", "multibyte-string-p", "unibyte-string-p",
    "intern", "intern-soft", "make-symbol", "gensym", "cl-gensym",
    "cl-gentemp", "identity", "ignore",
    "assq", "assoc", "memq", "member", "rassq", "rassoc", "plist-get",
    "plist-put", "plist-member", "delq", "delete", "remq", "remove",
    "assq-delete-all", "assoc-delete-all", "rassq-delete-all",
    "rassoc-delete-all", "sort", "cl-sort", "cl-stable-sort",
    "make-hash-table", "gethash", "puthash", "remhash", "clrhash",
    "hash-table-count", "hash-table-keys", "hash-table-values",
    "copy-hash-table", "get", "put", "remprop", "symbol-plist",
    "symbol-value", "symbol-function", "boundp", "fboundp", "featurep",
    "bound-and-true-p", "default-value", "default-boundp",
    "mapcar", "mapc", "mapcan", "cl-mapcar", "cl-mapc", "cl-mapcan",
    "seq-map", "seq-filter", "seq-find", "seq-remove", "seq-some",
    "seq-every-p", "seq-reduce", "seq-uniq", "seq-sort", "seq-length",
    "seq-empty-p", "seq-contains-p", "seq-position", "seq-take", "seq-drop",
    "seq-subseq", "seq-concatenate", "seq-into", "seq-do", "seq-difference",
    "seq-intersection", "seq-union", "seq-reverse", "seq-copy", "seq-first",
    "seq-rest", "seq-elt", "seq-count",
    "cl-first", "cl-second", "cl-third", "cl-fourth", "cl-fifth",
    "cl-sixth", "cl-seventh", "cl-eighth", "cl-ninth", "cl-tenth", "cl-rest",
    "cl-endp", "cl-adjoin", "cl-union", "cl-intersection",
    "cl-set-difference", "cl-subsetp", "cl-assoc", "cl-rassoc", "cl-member",
    "cl-find", "cl-find-if", "cl-find-if-not", "cl-position", "cl-position-if",
    "cl-remove-if", "cl-remove-if-not", "cl-delete-if", "cl-delete-if-not",
    "cl-remove-duplicates", "cl-delete-duplicates", "cl-some", "cl-every",
    "cl-notany", "cl-notevery", "cl-count", "cl-count-if", "cl-reduce",
    "cl-getf", "cl-putf", "cl-acons", "cl-pairlis", "cl-copy-list",
    "cl-copy-tree", "cl-copy-alist", "cl-subst", "cl-nsubst", "cl-sublis",
    "cl-nsublis", "cl-list*", "cl-concatenate", "cl-parse-integer",
    "cl-coerce", "cl-typep",
    "error", "signal", "user-error",
    "macroexp-progn", "macroexp-unprogn", "macroexp-let*", "macroexp-let2",
    "macroexp-let2*", "macroexp-if", "macroexp-const-p", "macroexp-quote",
    "macroexp-copyable-p", "macroexp-parse-body", "macroexp-file-name",
    "macroexp-compiling-p", "macroexp-warn-and-return", "macroexp-in-buffer-p",
    "gv-letplace", "gv-get", "gv-ref", "gv-deref", "gv-delay-expansion",
    "thread-first", "thread-last",
    "declare-function", "provide", "purecopy",
    "point", "point-min", "point-max", "goto-char", "forward-char",
    "backward-char", "forward-line", "beginning-of-line", "end-of-line",
    "line-beginning-position", "line-end-position", "bolp", "eolp",
    "bobp", "eobp", "looking-at", "looking-at-p", "re-search-forward",
    "re-search-backward", "search-forward", "search-backward",
    "match-string", "match-string-no-properties", "match-beginning",
    "match-end", "match-data", "set-match-data", "buffer-substring",
    "buffer-substring-no-properties", "buffer-string", "buffer-size",
    "buffer-name", "current-buffer", "get-buffer", "get-buffer-create",
    "set-buffer", "insert", "delete-region", "erase-buffer",
    "buffer-local-value", "derived-mode-p", "propertize",
    "get-text-property", "put-text-property", "add-text-properties",
    "remove-text-properties", "set-text-properties",
    "make-sparse-keymap", "make-keymap", "define-key", "keymap-set",
    "keymap-unset", "kbd", "key-binding", "use-local-map",
    "current-local-map", "set-syntax-table", "make-syntax-table",
    "modify-syntax-entry", "syntax-ppss",
    "expand-file-name", "abbreviate-file-name", "file-name-directory",
    "file-name-nondirectory", "file-name-extension",
    "file-name-sans-extension", "file-name-as-directory",
    "directory-file-name", "file-name-base", "file-name-concat",
    "file-relative-name", "file-name-absolute-p",
    "prin1-to-string", "pp-to-string",
    "record", "make-record", "recordp", "type-of",
    "rx", "rx-to-string", "rx-form",
    "with-slots", "with-accessors", "oref", "oset", "slot-value",
    "object-of-class-p", "make-instance",
    "cl--parsing-keywords", "cl--transform-lambda", "cl--parse-body",
    "cl--macroexp-quote", "cl--macroexp-progn", "cl--macroexp-let*",
    "cl--macroexp-if", "cl--macroexp-const-p", "cl--block-wrapper",
    "cl--block-throw",
})

TEMPLATE_CONSTRUCTORS = frozenset({
    "list", "cons", "list*", "cl-list*", "append", "nconc",
    "macroexp-progn", "macroexp-if", "macroexp-let*", "macroexp-let2",
    "macroexp-let2*", "cl--macroexp-progn", "cl--macroexp-if",
    "cl--macroexp-let*",
})

# Non-executing containers inside emitted templates whose children are forms.
EMITTED_FORM_CONTAINERS = frozenset({
    "progn", "prog1", "prog2", "eval-and-compile", "eval-when-compile",
    "with-no-warnings", "with-suppressed-warnings", "when", "unless",
    "if", "cond", "let", "let*", "dlet", "save-excursion",
    "save-restriction", "save-match-data", "with-temp-buffer",
    "with-current-buffer", "cl-macrolet", "cl-flet", "cl-labels",
    "cl-block", "cl-locally", "cl-progn", "condition-case",
    "unwind-protect", "static-if", "static-when", "static-unless",
    "cl-eval-when",
})

# Curated 15 real macro invocations verified against live emacs --batch.
GROUND_TRUTH_CASES: list[dict[str, Any]] = [
    {
        "id": "01_define_minor_mode_basic",
        "macro": "define-minor-mode",
        "require": ["easy-mmode"],
        "form": '(define-minor-mode h03-sample-minor-mode "Sample minor mode.")',
    },
    {
        "id": "02_define_minor_mode_keymap_global",
        "macro": "define-minor-mode",
        "require": ["easy-mmode"],
        "form": (
            '(define-minor-mode h03-sample-global-mode "Global minor mode." '
            ':global t :keymap (make-sparse-keymap))'
        ),
    },
    {
        "id": "03_define_minor_mode_custom_var",
        "macro": "define-minor-mode",
        "require": ["easy-mmode"],
        "form": (
            '(define-minor-mode h03-sample-var-mode "Custom var minor mode." '
            ':variable h03-external-state)'
        ),
    },
    {
        "id": "04_define_derived_mode_default",
        "macro": "define-derived-mode",
        "require": ["derived"],
        "form": (
            '(define-derived-mode h03-sample-major-mode text-mode "H03" '
            '"Sample derived mode.")'
        ),
    },
    {
        "id": "05_define_derived_mode_shared_tables",
        "macro": "define-derived-mode",
        "require": ["derived"],
        "form": (
            '(define-derived-mode h03-shared-major-mode text-mode "H03S" '
            '"Derived mode sharing tables." :syntax-table nil :abbrev-table nil)'
        ),
    },
    {
        "id": "06_define_globalized_minor_mode_basic",
        "macro": "define-globalized-minor-mode",
        "require": ["easy-mmode"],
        "form": (
            '(define-globalized-minor-mode h03-global-sample-mode '
            'h03-sample-minor-mode ignore)'
        ),
    },
    {
        "id": "07_define_globalized_minor_mode_predicate",
        "macro": "define-globalized-minor-mode",
        "require": ["easy-mmode"],
        "form": (
            '(define-globalized-minor-mode h03-pred-sample-mode '
            'h03-sample-minor-mode ignore :predicate (quote (prog-mode)))'
        ),
    },
    {
        "id": "08_cl_defstruct_default",
        "macro": "cl-defstruct",
        "require": ["cl-lib"],
        "form": "(cl-defstruct h03-point x y)",
    },
    {
        "id": "09_cl_defstruct_custom_opts",
        "macro": "cl-defstruct",
        "require": ["cl-lib"],
        "form": (
            "(cl-defstruct (h03-node (:conc-name h03n-) "
            "(:constructor create-h03-node) (:predicate h03-node?) "
            "(:copier nil)) val next)"
        ),
    },
    {
        "id": "10_defcustom",
        "macro": "defcustom",
        "require": ["custom"],
        "form": '(defcustom h03-sample-opt 42 "Sample custom option." :type \'integer)',
    },
    {
        "id": "11_define_generic_mode",
        "macro": "define-generic-mode",
        "require": ["generic"],
        "form": (
            '(define-generic-mode h03-gen-mode \'("#") \'("if") nil nil nil '
            '"Sample generic mode.")'
        ),
    },
    {
        "id": "12_define_widget",
        "macro": "define-widget",
        "require": ["wid-edit"],
        "form": '(define-widget \'h03-sample-widget \'default "Sample widget.")',
    },
    {
        "id": "13_ert_deftest",
        "macro": "ert-deftest",
        "require": ["ert"],
        "form": "(ert-deftest h03-sample-test () (should t))",
    },
    {
        "id": "14_gv_define_setter",
        "macro": "gv-define-setter",
        "require": ["gv"],
        "form": "(gv-define-setter h03-slot (v obj) `(aset ,obj 0 ,v))",
    },
    {
        "id": "15_easy_mmode_define_minor_mode",
        "macro": "easy-mmode-define-minor-mode",
        "require": ["easy-mmode"],
        "form": (
            '(easy-mmode-define-minor-mode h03-easy-minor-mode '
            '"Alias sample minor mode.")'
        ),
    },
]

_NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_FORMAT_SPEC_RE = re.compile(r"%(?:[-+ #0]*\d*(?:\.\d+)?)([%sSdoxXfeEgGc])")


# ---------------------------------------------------------------------------
# Lossless-Origin Iterative Emacs Lisp Reader (ZERO Evaluation)
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class Node:
    """AST node preserving exact 1-based (line, col) origin coordinates."""

    kind: str
    line: int
    col: int
    value: Any = None
    children: list[Node] = field(default_factory=list)
    tail: Node | None = None

    def is_sym(self, name: str | None = None) -> bool:
        if self.kind != "sym":
            return False
        if name is None:
            return True
        return self.value == name

    def head_sym(self) -> str | None:
        if self.kind == "list" and self.children and self.children[0].kind == "sym":
            return self.children[0].value
        return None


@dataclass(slots=True)
class ParseResult:
    roots: list[Node]
    errors: list[dict[str, Any]]
    reader_evals: list[Node]
    node_count: int


_SPACE_CHARS = frozenset(" \t\r\n\f\v")
_MOD_PREFIXES = frozenset("CMsHSA")
_SYM_STOP_CHARS = frozenset(" \t\r\n\f\v()[]\";'`,")


def _advance_line_col(src: str, old: int, new: int, line: int, line_start: int) -> tuple[int, int]:
    if new <= old:
        return line, line_start
    nl = src.rfind("\n", old, new)
    if nl != -1:
        line += src.count("\n", old, new)
        line_start = nl + 1
    return line, line_start


def _read_string(src: str, pos: int, n: int) -> int:
    """Advance past a double-quoted Elisp string starting at `pos`."""
    pos += 1
    while pos < n:
        ch = src[pos]
        if ch == "\\":
            pos += 2 if pos + 1 < n else 1
            continue
        if ch == '"':
            return pos + 1
        pos += 1
    return pos


def _read_char_literal(src: str, pos: int, n: int) -> int:
    """Advance past an Elisp character literal starting at `?`."""
    pos += 1
    if pos >= n:
        return pos
    # Support chained modifiers like ?\C-\M-a or ?\s-x.
    while pos < n:
        ch = src[pos]
        if ch != "\\":
            return pos + 1
        pos += 1
        if pos >= n:
            return pos
        esc = src[pos]
        if esc in _MOD_PREFIXES and pos + 1 < n and src[pos + 1] == "-":
            pos += 2
            continue
        if esc == "^":
            pos += 1
            if pos < n and src[pos] == "\\":
                pos += 2
            elif pos < n:
                pos += 1
            return min(pos, n)
        if esc == "N" and pos + 1 < n and src[pos + 1] == "{":
            close = src.find("}", pos + 2)
            return close + 1 if close != -1 else n
        if esc in ("x", "u", "U"):
            pos += 1
            while pos < n and src[pos] in "0123456789abcdefABCDEF":
                pos += 1
            return pos
        if esc in "01234567":
            end = min(pos + 3, n)
            pos += 1
            while pos < end and src[pos] in "01234567":
                pos += 1
            return pos
        return pos + 1
    return pos


def _read_symbol_token(src: str, pos: int, n: int) -> tuple[str, int]:
    """Read an Elisp symbol/number token, handling backslash escapes."""
    has_escape = False
    start = pos
    while pos < n:
        ch = src[pos]
        if ch == "\\":
            has_escape = True
            pos += 2 if pos + 1 < n else 1
            continue
        if ch in _SYM_STOP_CHARS:
            break
        if ch == "#" and pos > start:
            # Allow internal '#' in symbols like foo#bar or #1#.
            pos += 1
            continue
        pos += 1
    raw = src[start:pos]
    if not has_escape:
        return raw, pos
    out: list[str] = []
    i = 0
    rlen = len(raw)
    while i < rlen:
        if raw[i] == "\\" and i + 1 < rlen:
            out.append(raw[i + 1])
            i += 2
        else:
            out.append(raw[i])
            i += 1
    return "".join(out), pos


def parse_elisp(src: str, max_nodes: int = MAX_NODES_PER_FILE) -> ParseResult:
    """Parse Emacs Lisp source iteratively with exact (line, col) origins."""
    n = len(src)
    pos = 0
    line = 1
    line_start = 0
    roots: list[Node] = []
    errors: list[dict[str, Any]] = []
    reader_evals: list[Node] = []
    node_count = 0

    # Stack entries:
    #   ["list", line, col, children, dot_state, tail]
    #   ["vector", line, col, children]
    #   ["prefix", kind, line, col]
    stack: list[list[Any]] = []

    def record_error(msg: str, err_line: int, err_col: int) -> None:
        if len(errors) < MAX_PARSE_ERRORS_PER_FILE:
            errors.append({"message": msg, "line": err_line, "col": err_col})

    def attach(node: Node) -> None:
        nonlocal node_count
        node_count += 1
        while stack and stack[-1][0] == "prefix":
            _, pkind, pline, pcol = stack.pop()
            node = Node(pkind, pline, pcol, children=[node])
            if pkind == "reader_eval":
                reader_evals.append(node)
            node_count += 1
        if not stack:
            roots.append(node)
            return
        top = stack[-1]
        if top[0] == "list":
            if top[4] == 1:
                top[5] = node
                top[4] = 2
            else:
                top[3].append(node)
        elif top[0] == "vector":
            top[3].append(node)

    def push_prefix(kind: str, pline: int, pcol: int) -> None:
        stack.append(["prefix", kind, pline, pcol])

    while pos < n and node_count < max_nodes:
        ch = src[pos]
        if ch in _SPACE_CHARS:
            old = pos
            while pos < n and src[pos] in _SPACE_CHARS:
                pos += 1
            line, line_start = _advance_line_col(src, old, pos, line, line_start)
            continue

        if ch == ";":
            nl = src.find("\n", pos + 1)
            if nl == -1:
                pos = n
            else:
                pos = nl + 1
                line += 1
                line_start = pos
            continue

        tok_line = line
        tok_col = (pos - line_start) + 1

        if ch == "(":
            stack.append(["list", tok_line, tok_col, [], 0, None])
            pos += 1
            continue

        if ch == ")":
            pos += 1
            if not stack:
                record_error("unmatched ')'", tok_line, tok_col)
                continue
            # Drop dangling prefix frames before closing list.
            while stack and stack[-1][0] == "prefix":
                _, pkind, pline, pcol = stack.pop()
                record_error(f"dangling prefix {pkind}", pline, pcol)
            if not stack:
                record_error("unmatched ')'", tok_line, tok_col)
                continue
            frame = stack.pop()
            if frame[0] == "list":
                node = Node("list", frame[1], frame[2], children=frame[3], tail=frame[5])
                attach(node)
            else:
                record_error("mismatched ')' closing '['", tok_line, tok_col)
                node = Node("vector", frame[1], frame[2], children=frame[3])
                attach(node)
            continue

        if ch == "[":
            stack.append(["vector", tok_line, tok_col, []])
            pos += 1
            continue

        if ch == "]":
            pos += 1
            if not stack:
                record_error("unmatched ']'", tok_line, tok_col)
                continue
            while stack and stack[-1][0] == "prefix":
                _, pkind, pline, pcol = stack.pop()
                record_error(f"dangling prefix {pkind}", pline, pcol)
            if not stack:
                record_error("unmatched ']'", tok_line, tok_col)
                continue
            frame = stack.pop()
            if frame[0] == "vector":
                node = Node("vector", frame[1], frame[2], children=frame[3])
                attach(node)
            else:
                record_error("mismatched ']' closing '('", tok_line, tok_col)
                node = Node("list", frame[1], frame[2], children=frame[3], tail=frame[5])
                attach(node)
            continue

        if ch == '"':
            old = pos
            pos = _read_string(src, pos, n)
            line, line_start = _advance_line_col(src, old, pos, line, line_start)
            attach(Node("str", tok_line, tok_col, value=src[old:pos]))
            continue

        if ch == "?":
            old = pos
            pos = _read_char_literal(src, pos, n)
            line, line_start = _advance_line_col(src, old, pos, line, line_start)
            attach(Node("char", tok_line, tok_col, value=src[old:pos]))
            continue

        if ch == "'":
            push_prefix("quote", tok_line, tok_col)
            pos += 1
            continue

        if ch == "`":
            push_prefix("backquote", tok_line, tok_col)
            pos += 1
            continue

        if ch == ",":
            if pos + 1 < n and src[pos + 1] == "@":
                push_prefix("splice", tok_line, tok_col)
                pos += 2
            else:
                push_prefix("unquote", tok_line, tok_col)
                pos += 1
            continue

        if ch == "#":
            if pos + 1 >= n:
                pos += 1
                attach(Node("sym", tok_line, tok_col, value="#"))
                continue
            nxt = src[pos + 1]
            if nxt == "'":
                push_prefix("func_quote", tok_line, tok_col)
                pos += 2
                continue
            if nxt == ".":
                push_prefix("reader_eval", tok_line, tok_col)
                pos += 2
                continue
            if nxt == "!":
                nl = src.find("\n", pos + 2)
                if nl == -1:
                    pos = n
                else:
                    pos = nl + 1
                    line += 1
                    line_start = pos
                continue
            if nxt == "@":
                j = pos + 2
                while j < n and src[j].isdigit():
                    j += 1
                count_str = src[pos + 2:j]
                skip_n = int(count_str) if count_str else 0
                if skip_n == 0:
                    pos = n
                else:
                    old = j
                    pos = min(n, j + skip_n)
                    line, line_start = _advance_line_col(src, old, pos, line, line_start)
                continue
            if nxt == ":":
                old = pos + 2
                sym, pos = _read_symbol_token(src, old, n)
                line, line_start = _advance_line_col(src, old, pos, line, line_start)
                attach(Node("uninterned", tok_line, tok_col, value=sym))
                continue
            if nxt == "(":
                stack.append(["list", tok_line, tok_col, [], 0, None])
                pos += 2
                continue
            if nxt == "[":
                stack.append(["vector", tok_line, tok_col, []])
                pos += 2
                continue
            if nxt == "s" and pos + 2 < n and src[pos + 2] == "(":
                stack.append(["list", tok_line, tok_col, [], 0, None])
                pos += 3
                continue
            if nxt == "s" and pos + 2 < n and src[pos + 2] == "^":
                pos += 3
                continue
            if nxt == "^":
                pos += 2
                continue
            if nxt == "&":
                j = pos + 2
                while j < n and src[j].isdigit():
                    j += 1
                if j < n and src[j] == '"':
                    old = j
                    pos = _read_string(src, j, n)
                    line, line_start = _advance_line_col(src, old, pos, line, line_start)
                    attach(Node("bool_vec", tok_line, tok_col, value=src[old:pos]))
                    continue
            if nxt == "<":
                end = src.find(">", pos + 2)
                old = pos
                pos = end + 1 if end != -1 else n
                line, line_start = _advance_line_col(src, old, pos, line, line_start)
                attach(Node("unreadable", tok_line, tok_col, value=src[old:pos]))
                continue
            if nxt.isdigit():
                j = pos + 1
                while j < n and src[j].isdigit():
                    j += 1
                if j < n and src[j] == "=":
                    label = src[pos + 1:j]
                    pos = j + 1
                    push_prefix(f"label_def:{label}", tok_line, tok_col)
                    continue
                if j < n and src[j] == "#":
                    label = src[pos + 1:j]
                    pos = j + 1
                    attach(Node("label_ref", tok_line, tok_col, value=label))
                    continue
                if j < n and src[j] in ("r", "R"):
                    j += 1
                    while j < n and src[j] not in _SYM_STOP_CHARS:
                        j += 1
                    attach(Node("num", tok_line, tok_col, value=src[pos:j]))
                    pos = j
                    continue
            if nxt in ("x", "X", "o", "O", "b", "B"):
                j = pos + 2
                while j < n and src[j] not in _SYM_STOP_CHARS:
                    j += 1
                attach(Node("num", tok_line, tok_col, value=src[pos:j]))
                pos = j
                continue
            old = pos
            tok, pos = _read_symbol_token(src, pos, n)
            line, line_start = _advance_line_col(src, old, pos, line, line_start)
            attach(Node("sym", tok_line, tok_col, value=tok))
            continue

        # Dotted pair separator '.' inside a list.
        if ch == "." and (pos + 1 >= n or src[pos + 1] in _SYM_STOP_CHARS):
            pos += 1
            if stack and stack[-1][0] == "list" and stack[-1][4] == 0 and stack[-1][3]:
                stack[-1][4] = 1
            else:
                attach(Node("sym", tok_line, tok_col, value="."))
            continue

        old = pos
        tok, pos = _read_symbol_token(src, pos, n)
        line, line_start = _advance_line_col(src, old, pos, line, line_start)
        if not tok:
            pos += 1
            continue
        if tok.startswith(":") and len(tok) > 1:
            attach(Node("kw", tok_line, tok_col, value=tok))
        elif _NUM_RE.match(tok):
            attach(Node("num", tok_line, tok_col, value=tok))
        else:
            attach(Node("sym", tok_line, tok_col, value=tok))

    if node_count >= max_nodes:
        record_error("max_nodes limit reached", line, (pos - line_start) + 1)

    while stack:
        frame = stack.pop()
        if frame[0] == "list":
            record_error("unclosed '('", frame[1], frame[2])
            roots.append(Node("list", frame[1], frame[2], children=frame[3], tail=frame[5]))
        elif frame[0] == "vector":
            record_error("unclosed '['", frame[1], frame[2])
            roots.append(Node("vector", frame[1], frame[2], children=frame[3]))

    return ParseResult(roots=roots, errors=errors, reader_evals=reader_evals, node_count=node_count)


# ---------------------------------------------------------------------------
# String Unescaping & Helper Utilities
# ---------------------------------------------------------------------------

def _unquote_elisp_str(raw: str) -> str:
    if len(raw) < 2 or raw[0] != '"' or raw[-1] != '"':
        return raw
    inner = raw[1:-1]
    if "\\" not in inner:
        return inner
    out: list[str] = []
    i = 0
    ln = len(inner)
    while i < ln:
        ch = inner[i]
        if ch == "\\" and i + 1 < ln:
            nxt = inner[i + 1]
            if nxt == "\n":
                i += 2
                continue
            if nxt == "n":
                out.append("\n")
            elif nxt == "t":
                out.append("\t")
            elif nxt == "r":
                out.append("\r")
            elif nxt in ('"', "\\"):
                out.append(nxt)
            else:
                out.append(nxt)
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _extract_quoted_sym(node: Node) -> str | None:
    if node.kind == "sym":
        return node.value
    if node.kind == "quote" and node.children and node.children[0].kind == "sym":
        return node.children[0].value
    if node.kind == "list" and len(node.children) == 2 and node.children[0].is_sym("quote"):
        if node.children[1].kind == "sym":
            return node.children[1].value
    return None


def _is_constant_truthy(node: Node) -> bool:
    if node.kind == "sym" and node.value == "t":
        return True
    if node.kind in ("num", "str", "char", "kw", "vector"):
        return True
    return False


# ---------------------------------------------------------------------------
# Abstract Value Lattice & Name Pattern Synthesis
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class MacroParams:
    positional: dict[str, int] = field(default_factory=dict)
    rest: set[str] = field(default_factory=set)
    keys: dict[str, str] = field(default_factory=dict)  # param_name -> :kw
    all_params: set[str] = field(default_factory=set)


def parse_macro_params(param_node: Node) -> MacroParams:
    """Parse defmacro / cl-defmacro lambda list into parameter slots."""
    mp = MacroParams()
    if param_node.kind != "list":
        if param_node.kind == "sym" and param_node.value != "nil":
            mp.rest.add(param_node.value)
            mp.all_params.add(param_node.value)
        return mp

    mode = "req"
    slot = 0

    def add_destructure(sub: Node, top_slot: int | None) -> None:
        if sub.kind == "sym" and sub.value and not sub.value.startswith("&"):
            if sub.value != "nil":
                mp.all_params.add(sub.value)
                if top_slot is not None and sub.value not in mp.positional:
                    mp.positional[sub.value] = top_slot
            return
        if sub.kind == "list":
            local_mode = "req"
            for idx, item in enumerate(sub.children):
                if item.kind == "sym" and item.value.startswith("&"):
                    local_mode = item.value
                    continue
                if local_mode in ("&rest", "&body"):
                    if item.kind == "sym":
                        mp.rest.add(item.value)
                        mp.all_params.add(item.value)
                elif local_mode == "&key":
                    if item.kind == "sym":
                        mp.keys[item.value] = f":{item.value}"
                        mp.all_params.add(item.value)
                    elif item.kind == "list" and item.children:
                        first = item.children[0]
                        if first.kind == "sym":
                            mp.keys[first.value] = f":{first.value}"
                            mp.all_params.add(first.value)
                        elif first.kind == "list" and len(first.children) >= 2:
                            kw_n, var_n = first.children[0], first.children[1]
                            if var_n.kind == "sym":
                                kw_s = kw_n.value if kw_n.kind in ("kw", "sym") else f":{var_n.value}"
                                mp.keys[var_n.value] = kw_s
                                mp.all_params.add(var_n.value)
                else:
                    add_destructure(item, None if idx > 0 else top_slot)
            if sub.tail and sub.tail.kind == "sym":
                mp.rest.add(sub.tail.value)
                mp.all_params.add(sub.tail.value)

    for elem in param_node.children:
        if elem.kind == "sym" and elem.value.startswith("&"):
            mode = elem.value
            continue
        if mode in ("&rest", "&body"):
            if elem.kind == "sym":
                mp.rest.add(elem.value)
                mp.all_params.add(elem.value)
            elif elem.kind == "list":
                add_destructure(elem, None)
            continue
        if mode == "&key":
            if elem.kind == "sym":
                mp.keys[elem.value] = f":{elem.value}"
                mp.all_params.add(elem.value)
            elif elem.kind == "list" and elem.children:
                first = elem.children[0]
                if first.kind == "sym":
                    mp.keys[first.value] = f":{first.value}"
                    mp.all_params.add(first.value)
                elif first.kind == "list" and len(first.children) >= 2:
                    kw_n, var_n = first.children[0], first.children[1]
                    if var_n.kind == "sym":
                        kw_s = kw_n.value if kw_n.kind in ("kw", "sym") else f":{var_n.value}"
                        mp.keys[var_n.value] = kw_s
                        mp.all_params.add(var_n.value)
            continue
        if mode in ("&aux", "&whole", "&environment"):
            if elem.kind == "sym":
                mp.all_params.add(elem.value)
            elif elem.kind == "list" and elem.children and elem.children[0].kind == "sym":
                mp.all_params.add(elem.children[0].value)
            continue
        # Required or optional positional argument.
        if elem.kind == "sym":
            mp.positional[elem.value] = slot
            mp.all_params.add(elem.value)
            slot += 1
        elif elem.kind == "list" and elem.children:
            if mode == "&optional":
                first = elem.children[0]
                if first.kind == "sym":
                    mp.positional[first.value] = slot
                    mp.all_params.add(first.value)
                else:
                    add_destructure(first, slot)
                if len(elem.children) >= 3 and elem.children[2].kind == "sym":
                    mp.all_params.add(elem.children[2].value)
            else:
                add_destructure(elem, slot)
            slot += 1

    if param_node.tail and param_node.tail.kind == "sym":
        mp.rest.add(param_node.tail.value)
        mp.all_params.add(param_node.tail.value)

    return mp


# Abstract value representation: tuples for fast copying & equality.
#   ("unknown", reason)
#   ("lit", str)          -- literal symbol/string text
#   ("param", name, slot) -- macro parameter slot (slot is int or -1 for key/rest)
#   ("concat", tuple_of_parts) -- parts are ("lit", s) or ("param", name, slot) or ("unknown", r)
#   ("intern", inner_aval)

def _aval_to_parts(aval: tuple[Any, ...]) -> list[tuple[Any, ...]]:
    kind = aval[0]
    if kind == "intern":
        return _aval_to_parts(aval[1])
    if kind == "concat":
        parts: list[tuple[Any, ...]] = []
        for p in aval[1]:
            if p[0] == "lit" and parts and parts[-1][0] == "lit":
                parts[-1] = ("lit", parts[-1][1] + p[1])
            else:
                parts.append(p)
        return parts
    return [aval]


def _make_concat(a_parts: list[tuple[Any, ...]]) -> tuple[Any, ...]:
    merged: list[tuple[Any, ...]] = []
    for p in a_parts:
        for sub in _aval_to_parts(p):
            if sub[0] == "lit":
                if not sub[1]:
                    continue
                if merged and merged[-1][0] == "lit":
                    merged[-1] = ("lit", merged[-1][1] + sub[1])
                else:
                    merged.append(sub)
            else:
                merged.append(sub)
    if not merged:
        return ("lit", "")
    if len(merged) == 1:
        return merged[0]
    return ("concat", tuple(merged))


def _aval_to_name_pattern(aval: tuple[Any, ...], is_synthesized: bool = False) -> dict[str, Any]:
    if aval[0] == "intern":
        return _aval_to_name_pattern(aval[1], is_synthesized=True)
    if aval[0] == "lit" and aval[1]:
        return {
            "kind": "literal",
            "value": aval[1],
            "param": None,
            "slot_idx": None,
            "template": aval[1],
            "prefix": aval[1],
            "suffix": "",
            "parts": [{"kind": "lit", "text": aval[1]}],
        }
    if aval[0] == "param":
        return {
            "kind": "synthesized_pattern" if is_synthesized else "param_slot",
            "value": None,
            "param": aval[1],
            "slot_idx": aval[2] if aval[2] >= 0 else None,
            "template": "{" + aval[1] + "}",
            "prefix": "",
            "suffix": "",
            "parts": [{"kind": "param", "name": aval[1], "slot_idx": aval[2] if aval[2] >= 0 else None}],
        }
    if aval[0] == "concat":
        parts = _aval_to_parts(aval)
        has_lit = any(p[0] == "lit" and p[1] for p in parts)
        has_unknown = any(p[0] == "unknown" for p in parts)
        if not has_lit and has_unknown:
            return {
                "kind": "dynamic_unknown",
                "value": None,
                "param": None,
                "slot_idx": None,
                "template": None,
                "prefix": "",
                "suffix": "",
                "parts": None,
            }
        prefix = parts[0][1] if parts and parts[0][0] == "lit" else ""
        suffix = parts[-1][1] if len(parts) > 1 and parts[-1][0] == "lit" else ""
        tmpl_chunks: list[str] = []
        ser_parts: list[dict[str, Any]] = []
        for p in parts:
            if p[0] == "lit":
                tmpl_chunks.append(p[1])
                ser_parts.append({"kind": "lit", "text": p[1]})
            elif p[0] == "param":
                tmpl_chunks.append("{" + p[1] + "}")
                ser_parts.append({"kind": "param", "name": p[1], "slot_idx": p[2] if p[2] >= 0 else None})
            else:
                tmpl_chunks.append("{*}")
                ser_parts.append({"kind": "wildcard"})
        return {
            "kind": "synthesized_pattern",
            "value": None,
            "param": None,
            "slot_idx": None,
            "template": "".join(tmpl_chunks),
            "prefix": prefix,
            "suffix": suffix,
            "parts": ser_parts,
        }
    return {
        "kind": "dynamic_unknown",
        "value": None,
        "param": None,
        "slot_idx": None,
        "template": None,
        "prefix": "",
        "suffix": "",
        "parts": None,
    }


def _eval_abstract_expr(
    node: Node,
    params: MacroParams,
    env: dict[str, tuple[Any, ...]],
    depth: int = 0,
) -> tuple[Any, ...]:
    if depth > 12:
        return ("unknown", "expr_depth")
    if node.kind == "str":
        return ("lit", _unquote_elisp_str(node.value))
    if node.kind == "sym":
        name = node.value
        if name in env:
            return env[name]
        if name in params.positional:
            return ("param", name, params.positional[name])
        if name in params.keys or name in params.rest:
            return ("param", name, -1)
        if name in ("nil", "t"):
            return ("lit", name)
        return ("unknown", f"sym:{name}")
    if node.kind == "quote" and node.children:
        c = node.children[0]
        if c.kind == "sym":
            return ("lit", c.value)
        if c.kind == "str":
            return ("lit", _unquote_elisp_str(c.value))
        return ("unknown", "quote_non_atom")
    if node.kind == "unquote" and node.children:
        return _eval_abstract_expr(node.children[0], params, env, depth + 1)
    if node.kind == "reader_eval":
        return ("unknown", "reader_eval")
    if node.kind != "list" or not node.children:
        return ("unknown", f"node:{node.kind}")

    head = node.head_sym()
    args = node.children[1:]
    if head in ("intern", "intern-soft", "make-symbol") and args:
        inner = _eval_abstract_expr(args[0], params, env, depth + 1)
        return ("intern", inner)
    if head in ("symbol-name", "identity", "upcase", "downcase", "capitalize") and args:
        return _eval_abstract_expr(args[0], params, env, depth + 1)
    if head == "concat":
        parts = [_eval_abstract_expr(a, params, env, depth + 1) for a in args]
        return _make_concat(parts)
    if head == "format" and args:
        fmt_av = _eval_abstract_expr(args[0], params, env, depth + 1)
        if fmt_av[0] != "lit":
            return ("unknown", "dynamic_format")
        fmt_str = fmt_av[1]
        fmt_args = [_eval_abstract_expr(a, params, env, depth + 1) for a in args[1:]]
        parts: list[tuple[Any, ...]] = []
        last = 0
        arg_i = 0
        for m in _FORMAT_SPEC_RE.finditer(fmt_str):
            if m.start() > last:
                parts.append(("lit", fmt_str[last:m.start()]))
            conv = m.group(1)
            if conv == "%":
                parts.append(("lit", "%"))
            elif arg_i < len(fmt_args):
                parts.append(fmt_args[arg_i])
                arg_i += 1
            else:
                parts.append(("unknown", "missing_fmt_arg"))
            last = m.end()
        if last < len(fmt_str):
            parts.append(("lit", fmt_str[last:]))
        return _make_concat(parts)
    if head in ("quote",) and args:
        if args[0].kind == "sym":
            return ("lit", args[0].value)
        return ("unknown", "quote_non_sym")
    if head == "gensym" or head == "cl-gensym":
        prefix = "G"
        if args:
            pv = _eval_abstract_expr(args[0], params, env, depth + 1)
            if pv[0] == "lit":
                prefix = pv[1]
        return ("intern", _make_concat([("lit", prefix), ("unknown", "gensym")]))
    if head == "replace-regexp-in-string" and len(args) >= 3:
        # Common pattern in mode macros: (replace-regexp-in-string "-mode\\'" "" name)
        rep = _eval_abstract_expr(args[1], params, env, depth + 1)
        target = _eval_abstract_expr(args[2], params, env, depth + 1)
        if target[0] == "param":
            return target
        if rep[0] == "lit":
            return target
    if head == "if" and len(args) >= 2:
        then_v = _eval_abstract_expr(args[1], params, env, depth + 1)
        if len(args) >= 3:
            else_v = _eval_abstract_expr(args[2], params, env, depth + 1)
            if then_v == else_v:
                return then_v
            if then_v[0] != "unknown" and else_v[0] == "unknown":
                return then_v
            if else_v[0] != "unknown" and then_v[0] == "unknown":
                return else_v
            return ("unknown", "branch_merge")
        return then_v
    if head in ("or", "and") and args:
        vals = [_eval_abstract_expr(a, params, env, depth + 1) for a in args]
        known = [v for v in vals if v[0] != "unknown"]
        if known:
            return known[0]
        return ("unknown", f"{head}_unknown")
    if head in ("car", "cadr", "nth", "elt") and args:
        return ("unknown", f"accessor:{head}")
    return ("unknown", f"call:{head or 'expr'}")


# ---------------------------------------------------------------------------
# Stage 1 + Stage 2 Analyzer: Macro Shape Passport
# ---------------------------------------------------------------------------

def analyze_macro_definition(
    def_node: Node,
    rel_file: str,
    *,
    enable_widening: bool = True,
    enable_safety_guards: bool = True,
) -> dict[str, Any] | None:
    """Build a Stage 1 Macro Shape Passport for one defmacro/cl-defmacro."""
    if def_node.kind != "list" or len(def_node.children) < 3:
        return None
    head = def_node.head_sym()
    if head not in MACRO_DEF_HEADS:
        return None
    name_node = def_node.children[1]
    if name_node.kind != "sym":
        return None
    macro_name = name_node.value
    params = parse_macro_params(def_node.children[2])
    body = def_node.children[3:]

    # Skip optional docstring and leading declare forms.
    start_i = 0
    if start_i < len(body) and body[start_i].kind == "str":
        start_i += 1
    while start_i < len(body) and body[start_i].head_sym() == "declare":
        start_i += 1
    body = body[start_i:]

    steps = 0
    budget_exceeded = False
    depth_exceeded = False
    widened_loops = 0
    fn_defs: list[dict[str, Any]] = []
    var_defs: list[dict[str, Any]] = []
    hook_advice_regs: list[dict[str, Any]] = []
    expansion_io_hits: set[str] = set()
    emitted_io_hits: set[str] = set()
    unknown_expansion_calls: set[str] = set()
    opaque_reasons: set[str] = set()
    hazards: set[str] = set()

    seen_fn_keys: set[tuple[Any, ...]] = set()
    seen_var_keys: set[tuple[Any, ...]] = set()
    seen_hook_keys: set[tuple[Any, ...]] = set()

    def add_def(target_list: list[dict[str, Any]], seen: set[tuple[Any, ...]], def_head: str, pat: dict[str, Any]) -> None:
        key = (def_head, pat["kind"], pat["value"], pat["param"], pat["template"])
        if key not in seen:
            seen.add(key)
            target_list.append({"head": def_head, "name_pattern": pat})

    def record_emitted_form(form: Node, env: dict[str, tuple[Any, ...]], depth: int) -> None:
        """Inspect a form that appears inside an emitted code template."""
        nonlocal steps, budget_exceeded, depth_exceeded
        if depth > MAX_WALK_DEPTH:
            depth_exceeded = True
            opaque_reasons.add("depth_budget_exceeded")
            return
        steps += 1
        if steps > MAX_STEPS_PER_MACRO:
            budget_exceeded = True
            opaque_reasons.add("step_budget_exceeded")
            return

        if form.kind == "reader_eval":
            if enable_safety_guards:
                hazards.add("reader_eval_in_template")
                opaque_reasons.add("reader_eval_in_macro")
            return

        if form.kind == "unquote" and form.children:
            inner = form.children[0]
            # Direct caller param passthrough is transparent, not macro-generated def.
            if inner.kind == "sym" and inner.value in params.all_params:
                return
            av = _eval_abstract_expr(inner, params, env)
            if av[0] == "param":
                return
            if inner.kind == "list":
                walk_expansion(inner, env, depth + 1, is_tail=False)
                return
            return

        if form.kind == "splice" and form.children:
            inner = form.children[0]
            if inner.kind == "sym" and inner.value in params.all_params:
                return
            if inner.kind == "list":
                ih = inner.head_sym()
                if ih == "when" and len(inner.children) >= 3:
                    for sub in inner.children[2:]:
                        walk_expansion(sub, env, depth + 1, is_tail=True)
                    return
                if ih in ("if", "cond", "mapcar", "cl-mapcar", "append", "list", "delq", "remq"):
                    walk_expansion(inner, env, depth + 1, is_tail=True)
                    return
                walk_expansion(inner, env, depth + 1, is_tail=False)
            return

        if form.kind != "list" or not form.children:
            return

        first = form.children[0]
        if first.kind == "unquote":
            # Dynamic head like `(,head ,arg) inside template.
            opaque_reasons.add("dynamic_head_in_template")
            return
        if first.kind == "splice":
            opaque_reasons.add("dynamic_head_in_template")
            return
        if first.kind != "sym":
            return

        fhead = first.value
        fargs = form.children[1:]

        if fhead in IO_EFFECT_HEADS:
            emitted_io_hits.add(fhead)

        if fhead in FN_DEF_HEADS:
            if fargs:
                pat = _aval_to_name_pattern(_eval_abstract_expr(fargs[0], params, env))
                if pat["kind"] == "dynamic_unknown":
                    opaque_reasons.add("dynamic_fn_name_unknown")
                add_def(fn_defs, seen_fn_keys, fhead, pat)
            else:
                opaque_reasons.add("dynamic_fn_name_unknown")
            # Walk body for nested definitions/hooks/IO, e.g. define-minor-mode.
            for sub in fargs[1:]:
                record_emitted_form(sub, env, depth + 1)
            return

        if fhead in VAR_DEF_HEADS:
            if fargs:
                pat = _aval_to_name_pattern(_eval_abstract_expr(fargs[0], params, env))
                if pat["kind"] == "dynamic_unknown":
                    opaque_reasons.add("dynamic_var_name_unknown")
                add_def(var_defs, seen_var_keys, fhead, pat)
            else:
                opaque_reasons.add("dynamic_var_name_unknown")
            for sub in fargs[1:]:
                record_emitted_form(sub, env, depth + 1)
            return

        if fhead in HOOK_ADVICE_HEADS:
            target_pat = (
                _aval_to_name_pattern(_eval_abstract_expr(fargs[0], params, env))
                if fargs
                else {"kind": "dynamic_unknown", "value": None, "param": None, "slot_idx": None, "template": None, "prefix": "", "suffix": "", "parts": None}
            )
            key = (fhead, target_pat["kind"], target_pat["value"], target_pat["template"])
            if key not in seen_hook_keys:
                seen_hook_keys.add(key)
                hook_advice_regs.append({"head": fhead, "target_pattern": target_pat})
            for sub in fargs[1:]:
                record_emitted_form(sub, env, depth + 1)
            return

        if fhead in EMITTED_FORM_CONTAINERS:
            if fhead in ("let", "let*", "dlet") and fargs and fargs[0].kind == "list":
                for binding in fargs[0].children:
                    if binding.kind == "list" and len(binding.children) >= 2:
                        record_emitted_form(binding.children[1], env, depth + 1)
                for sub in fargs[1:]:
                    record_emitted_form(sub, env, depth + 1)
                return
            for sub in fargs:
                record_emitted_form(sub, env, depth + 1)
            return

        if fhead == "quote":
            return

        # Walk nested subexpressions for IO hits or nested unquotes carrying defs.
        for sub in fargs:
            if sub.kind in ("unquote", "splice"):
                if sub.children and sub.children[0].kind == "list":
                    walk_expansion(sub.children[0], env, depth + 1, is_tail=False)
            elif sub.kind == "list":
                record_emitted_form(sub, env, depth + 1)

    def walk_backquote(tmpl: Node, env: dict[str, tuple[Any, ...]], bq_depth: int, depth: int) -> None:
        nonlocal steps, budget_exceeded, depth_exceeded
        if depth > MAX_WALK_DEPTH:
            depth_exceeded = True
            opaque_reasons.add("depth_budget_exceeded")
            return
        steps += 1
        if steps > MAX_STEPS_PER_MACRO:
            budget_exceeded = True
            opaque_reasons.add("step_budget_exceeded")
            return
        if tmpl.kind == "backquote" and tmpl.children:
            walk_backquote(tmpl.children[0], env, bq_depth + 1, depth + 1)
            return
        if tmpl.kind in ("unquote", "splice"):
            if bq_depth == 1 and tmpl.children:
                record_emitted_form(tmpl, env, depth + 1)
            elif bq_depth > 1 and tmpl.children:
                walk_backquote(tmpl.children[0], env, bq_depth - 1, depth + 1)
            return
        if bq_depth == 1:
            record_emitted_form(tmpl, env, depth + 1)
            return
        for child in tmpl.children:
            walk_backquote(child, env, bq_depth, depth + 1)

    def walk_template_constructor(node: Node, env: dict[str, tuple[Any, ...]], depth: int) -> None:
        """Handle explicit (list 'defun name ...) / (cons 'defvar ...) templates."""
        head = node.head_sym()
        args = node.children[1:]
        if not args:
            return
        if head in ("list", "list*", "cl-list*", "cons"):
            first_sym = _extract_quoted_sym(args[0])
            if first_sym in FN_DEF_HEADS:
                pat = (
                    _aval_to_name_pattern(_eval_abstract_expr(args[1], params, env))
                    if len(args) >= 2
                    else {"kind": "dynamic_unknown", "value": None, "param": None, "slot_idx": None, "template": None, "prefix": "", "suffix": "", "parts": None}
                )
                if pat["kind"] == "dynamic_unknown":
                    opaque_reasons.add("dynamic_fn_name_unknown")
                add_def(fn_defs, seen_fn_keys, first_sym, pat)
                return
            if first_sym in VAR_DEF_HEADS:
                pat = (
                    _aval_to_name_pattern(_eval_abstract_expr(args[1], params, env))
                    if len(args) >= 2
                    else {"kind": "dynamic_unknown", "value": None, "param": None, "slot_idx": None, "template": None, "prefix": "", "suffix": "", "parts": None}
                )
                if pat["kind"] == "dynamic_unknown":
                    opaque_reasons.add("dynamic_var_name_unknown")
                add_def(var_defs, seen_var_keys, first_sym, pat)
                return
            if first_sym in HOOK_ADVICE_HEADS:
                pat = (
                    _aval_to_name_pattern(_eval_abstract_expr(args[1], params, env))
                    if len(args) >= 2
                    else {"kind": "dynamic_unknown", "value": None, "param": None, "slot_idx": None, "template": None, "prefix": "", "suffix": "", "parts": None}
                )
                key = (first_sym, pat["kind"], pat["value"], pat["template"])
                if key not in seen_hook_keys:
                    seen_hook_keys.add(key)
                    hook_advice_regs.append({"head": first_sym, "target_pattern": pat})
                return
            if first_sym in IO_EFFECT_HEADS:
                emitted_io_hits.add(first_sym)
            if first_sym in EMITTED_FORM_CONTAINERS:
                for sub in args[1:]:
                    walk_expansion(sub, env, depth + 1, is_tail=True)
                return
        # Recurse into children for nested backquotes or list templates.
        for sub in args:
            walk_expansion(sub, env, depth + 1, is_tail=(head in ("append", "nconc", "macroexp-progn", "cl--macroexp-progn")))

    def walk_expansion(node: Node, env: dict[str, tuple[Any, ...]], depth: int, is_tail: bool) -> None:
        nonlocal steps, budget_exceeded, depth_exceeded, widened_loops
        if depth > MAX_WALK_DEPTH:
            depth_exceeded = True
            opaque_reasons.add("depth_budget_exceeded")
            return
        steps += 1
        if steps > MAX_STEPS_PER_MACRO:
            budget_exceeded = True
            opaque_reasons.add("step_budget_exceeded")
            return

        if node.kind == "reader_eval":
            if enable_safety_guards:
                hazards.add("reader_eval_in_macro")
                opaque_reasons.add("reader_eval_in_macro")
            return

        if node.kind == "backquote" and node.children:
            walk_backquote(node.children[0], env, 1, depth + 1)
            return

        if node.kind == "quote":
            return

        if node.kind != "list" or not node.children:
            return

        head = node.head_sym()
        if head is None:
            if is_tail:
                opaque_reasons.add("dynamic_form_return")
            return
        args = node.children[1:]

        if head == "eval-when-compile":
            if enable_safety_guards:
                hazards.add("eval_when_compile_in_macro")
                for sub in args:
                    if sub.head_sym() in IO_EFFECT_HEADS:
                        expansion_io_hits.add(sub.head_sym())
            if is_tail:
                opaque_reasons.add("eval_when_compile_opaque")
            return

        if head in IO_EFFECT_HEADS:
            expansion_io_hits.add(head)
            if head == "eval" and is_tail:
                opaque_reasons.add("opaque_eval_return")
            return

        if head in DYNAMIC_CALL_HEADS:
            unknown_expansion_calls.add(head)
            if is_tail:
                opaque_reasons.add(f"opaque_{head}_return")
            for sub in args:
                walk_expansion(sub, env, depth + 1, is_tail=False)
            return

        if head not in SAFE_PURE_HEADS and head not in TEMPLATE_CONSTRUCTORS:
            unknown_expansion_calls.add(head)
            if is_tail:
                opaque_reasons.add(f"unknown_helper_return:{head}")

        if head in ("let", "let*") and args and args[0].kind == "list":
            local_env = dict(env)
            for binding in args[0].children:
                if binding.kind == "list" and len(binding.children) >= 2 and binding.children[0].kind == "sym":
                    bname = binding.children[0].value
                    bexpr = binding.children[1]
                    walk_expansion(bexpr, local_env if head == "let*" else env, depth + 1, is_tail=False)
                    val = _eval_abstract_expr(bexpr, params, local_env if head == "let*" else env)
                    local_env[bname] = val
                elif binding.kind == "sym":
                    local_env[binding.value] = ("unknown", "unbound_let")
            for idx, sub in enumerate(args[1:]):
                walk_expansion(sub, local_env, depth + 1, is_tail=is_tail and (idx == len(args) - 2))
            return

        if head == "setq" and len(args) >= 2:
            for i in range(0, len(args) - 1, 2):
                var_n, val_n = args[i], args[i + 1]
                walk_expansion(val_n, env, depth + 1, is_tail=False)
                if var_n.kind == "sym":
                    env[var_n.value] = _eval_abstract_expr(val_n, params, env)
            return

        if head in LOOP_HEADS:
            if enable_widening:
                widened_loops += 1
                if head == "while" and args and _is_constant_truthy(args[0]):
                    hazards.add("infinite_loop_widened")
                loop_env = dict(env)
                # Bounded abstract fixed-point iteration (0..LOOP_UNROLL_BOUND).
                for _ in range(LOOP_UNROLL_BOUND):
                    before = dict(loop_env)
                    for sub in args:
                        walk_expansion(sub, loop_env, depth + 1, is_tail=False)
                    if loop_env == before:
                        break
                    # Widen changed bindings to avoid unbounded growth.
                    for k, v in list(loop_env.items()):
                        if before.get(k) != v:
                            loop_env[k] = ("unknown", "loop_widened")
                env.update(loop_env)
                return
            # Planted-bad mode: skip widening & hazard marking, do single bounded pass.
            for sub in args:
                walk_expansion(sub, env, depth + 1, is_tail=False)
            return

        if head in TEMPLATE_CONSTRUCTORS:
            walk_template_constructor(node, env, depth)
            return

        if head in ("progn", "prog1", "prog2", "cl-progn", "save-excursion",
                    "save-match-data", "with-temp-buffer", "with-current-buffer",
                    "with-no-warnings", "with-suppressed-warnings",
                    "cl-block", "cl-locally"):
            for idx, sub in enumerate(args):
                tail_pos = is_tail and (
                    (head in ("prog1",) and idx == 0)
                    or (head in ("prog2",) and idx == 1)
                    or (head not in ("prog1", "prog2") and idx == len(args) - 1)
                )
                walk_expansion(sub, env, depth + 1, is_tail=tail_pos)
            return

        if head in ("if", "when", "unless"):
            for idx, sub in enumerate(args):
                if head == "if":
                    tail_pos = is_tail and idx >= 1
                else:
                    tail_pos = is_tail and idx >= 1 and idx == len(args) - 1
                walk_expansion(sub, env, depth + 1, is_tail=tail_pos)
            return

        if head in ("cond",):
            for clause in args:
                if clause.kind == "list":
                    for idx, sub in enumerate(clause.children):
                        walk_expansion(sub, env, depth + 1, is_tail=is_tail and idx == len(clause.children) - 1)
            return

        if head in ("pcase", "cl-case", "cl-ecase", "cl-typecase", "cl-etypecase"):
            if args:
                walk_expansion(args[0], env, depth + 1, is_tail=False)
            for clause in args[1:]:
                if clause.kind == "list":
                    for idx, sub in enumerate(clause.children[1:]):
                        walk_expansion(sub, env, depth + 1, is_tail=is_tail and idx == len(clause.children) - 2)
            return

        for sub in args:
            walk_expansion(sub, env, depth + 1, is_tail=False)

    root_env: dict[str, tuple[Any, ...]] = {}
    for idx, stmt in enumerate(body):
        walk_expansion(stmt, root_env, 0, is_tail=(idx == len(body) - 1))

    all_defs = fn_defs + var_defs
    defines_fn = "yes" if fn_defs else ("dynamic" if "dynamic_fn_name_unknown" in opaque_reasons else "no")
    defines_var = "yes" if var_defs else ("dynamic" if "dynamic_var_name_unknown" in opaque_reasons else "no")

    # Classify into the 4 required buckets.
    if all_defs:
        kinds = {d["name_pattern"]["kind"] for d in all_defs}
        if kinds <= {"literal", "param_slot"}:
            classification = "resolved_template"
        elif "synthesized_pattern" in kinds:
            classification = "dynamic_pattern_known_prefix"
        else:
            classification = "opaque_unresolved"
    elif hook_advice_regs and not opaque_reasons:
        classification = "resolved_template"
    elif not opaque_reasons and defines_fn == "no" and defines_var == "no":
        classification = "guaranteed_no_defs"
    else:
        classification = "opaque_unresolved"

    # Stage 2 negative guarantees (strictly conservative).
    no_expansion_io = (
        not expansion_io_hits
        and not unknown_expansion_calls
        and "reader_eval_in_macro" not in hazards
        and "eval_when_compile_in_macro" not in hazards
    )
    no_emitted_io = not emitted_io_hits and "reader_eval_in_template" not in hazards
    no_def_emission = classification == "guaranteed_no_defs"

    return {
        "name": macro_name,
        "def_head": head,
        "origin": {
            "file": rel_file,
            "line": def_node.line,
            "col": def_node.col,
        },
        "params": sorted(params.all_params),
        "positional_slots": dict(sorted(params.positional.items(), key=lambda kv: kv[1])),
        "classification": classification,
        "defines_fn": defines_fn,
        "defines_var": defines_var,
        "registers_hook_or_advice": bool(hook_advice_regs),
        "fn_defs": fn_defs,
        "var_defs": var_defs,
        "hook_advice_regs": hook_advice_regs,
        "widened_loops": widened_loops,
        "abstract_termination": (
            "budget_capped" if (budget_exceeded or depth_exceeded)
            else ("widened_bounded" if widened_loops > 0 else "terminated")
        ),
        "hazards": sorted(hazards),
        "opaque_reasons": sorted(opaque_reasons)[:8],
        "leaf_effects_absent": {
            "no_io": bool(no_expansion_io and no_emitted_io),
            "no_expansion_io": bool(no_expansion_io),
            "no_emitted_io": bool(no_emitted_io),
            "no_def_emission": bool(no_def_emission),
        },
    }


# ---------------------------------------------------------------------------
# Built-In Defining Macro Static Extractors (GNU Emacs 32.0.50 Exact Rules)
# ---------------------------------------------------------------------------

def _parse_keyword_pairs(nodes: list[Node], allow_leading_positional: int = 0) -> tuple[dict[str, Node], int]:
    """Parse trailing Emacs `:key val` pairs starting after optional positionals."""
    kws: dict[str, Node] = {}
    idx = 0
    skipped = 0
    while idx < len(nodes) and nodes[idx].kind != "kw" and skipped < allow_leading_positional:
        idx += 1
        skipped += 1
    while idx + 1 < len(nodes) and nodes[idx].kind == "kw":
        kws[nodes[idx].value] = nodes[idx + 1]
        idx += 2
    return kws, idx


def resolve_builtin_defining_macro(call: Node, rel_file: str) -> list[dict[str, Any]]:
    """Resolve exact generated symbols for GNU Emacs built-in defining macros."""
    head = call.head_sym()
    if head not in BUILTIN_DEFINING_MACROS:
        return []
    args = call.children[1:]
    if not args:
        return []
    origin = {"file": rel_file, "line": call.line, "col": call.col}
    out: list[dict[str, Any]] = []

    def emit(sym: str, kind: str) -> None:
        out.append({"symbol": sym, "kind": kind, "macro": head, "origin": origin})

    if head in ("define-minor-mode", "easy-mmode-define-minor-mode"):
        mode_sym = _extract_quoted_sym(args[0])
        if not mode_sym:
            return []
        rest = args[2:] if len(args) >= 2 else []
        old_style_keymap: Node | None = None
        kws: dict[str, Node]
        if rest and rest[0].kind != "kw":
            # Deprecated positional: INIT-VALUE LIGHTER KEYMAP
            if len(rest) >= 3 and rest[2].kind != "kw":
                old_style_keymap = rest[2]
            kws, _ = _parse_keyword_pairs(rest, allow_leading_positional=3)
        else:
            kws, _ = _parse_keyword_pairs(rest)

        if ":variable" not in kws:
            emit(mode_sym, "var")
        emit(mode_sym, "fn")
        emit(f"{mode_sym}-hook", "var")
        km_node = kws.get(":keymap", old_style_keymap)
        if km_node is not None and km_node.kind != "sym":
            emit(f"{mode_sym}-map", "var")
        return out

    if head == "define-derived-mode":
        child = _extract_quoted_sym(args[0])
        if not child:
            return []
        rest = args[3:] if len(args) >= 3 else []
        if rest and rest[0].kind == "str":
            rest = rest[1:]
        kws, _ = _parse_keyword_pairs(rest)
        emit(child, "fn")
        emit(f"{child}-hook", "var")
        emit(f"{child}-map", "var")
        if ":syntax-table" not in kws:
            emit(f"{child}-syntax-table", "var")
        if ":abbrev-table" not in kws:
            emit(f"{child}-abbrev-table", "var")
        return out

    if head == "define-globalized-minor-mode":
        if len(args) < 3:
            return []
        global_mode = _extract_quoted_sym(args[0])
        minor_mode = _extract_quoted_sym(args[1])
        if not global_mode or not minor_mode:
            return []
        kws, _ = _parse_keyword_pairs(args[3:])
        emit(global_mode, "var")
        emit(global_mode, "fn")
        emit(f"{global_mode}-hook", "var")
        emit(f"{global_mode}-enable-in-buffer", "fn")
        emit(f"{minor_mode}--set-explicitly", "var")
        emit(f"{minor_mode}--set-explicitly", "fn")
        emit(f"{minor_mode}--suppress-set-explicitly", "var")
        if ":predicate" in kws:
            base = re.sub(r"-mode$", "", global_mode)
            emit(f"{base}-modes", "var")
        return out

    if head == "cl-defstruct":
        spec = args[0]
        struct_name: str | None = None
        options: list[Node] = []
        if spec.kind == "sym":
            struct_name = spec.value
        elif spec.kind == "list" and spec.children and spec.children[0].kind == "sym":
            struct_name = spec.children[0].value
            options = spec.children[1:]
        if not struct_name:
            return []

        conc_name: str | None = f"{struct_name}-"
        constructors: list[str] = [f"make-{struct_name}"]
        explicit_ctor = False
        predicate: str | None = f"{struct_name}-p"
        copier: str | None = f"copy-{struct_name}"

        for opt in options:
            if opt.kind != "list" or not opt.children or opt.children[0].kind != "kw":
                continue
            okw = opt.children[0].value
            oval = opt.children[1] if len(opt.children) >= 2 else None
            if okw == ":conc-name":
                if oval is None or oval.is_sym("nil"):
                    conc_name = ""
                elif oval.kind == "sym":
                    conc_name = oval.value
                elif oval.kind == "str":
                    conc_name = _unquote_elisp_str(oval.value)
            elif okw == ":constructor":
                if not explicit_ctor:
                    constructors = []
                    explicit_ctor = True
                if oval is not None and not oval.is_sym("nil") and oval.kind == "sym":
                    constructors.append(oval.value)
            elif okw == ":predicate":
                if oval is None or oval.is_sym("nil"):
                    predicate = None
                elif oval.kind == "sym":
                    predicate = oval.value
            elif okw == ":copier":
                if oval is None or oval.is_sym("nil"):
                    copier = None
                elif oval.kind == "sym":
                    copier = oval.value

        for ctor in constructors:
            emit(ctor, "fn")
        if predicate:
            emit(predicate, "fn")
        if copier:
            emit(copier, "fn")

        slot_nodes = args[1:]
        if slot_nodes and slot_nodes[0].kind == "str":
            slot_nodes = slot_nodes[1:]
        for slot_n in slot_nodes:
            sname: str | None = None
            if slot_n.kind == "sym":
                sname = slot_n.value
            elif slot_n.kind == "list" and slot_n.children and slot_n.children[0].kind == "sym":
                sname = slot_n.children[0].value
            if sname:
                emit(f"{conc_name}{sname}", "fn")
        return out

    if head == "defcustom":
        sym = _extract_quoted_sym(args[0])
        if sym:
            emit(sym, "var")
        return out

    if head == "gv-define-setter":
        sym = _extract_quoted_sym(args[0])
        if sym:
            emit(sym, "gv_setter")
        return out

    if head == "define-generic-mode":
        sym = _extract_quoted_sym(args[0])
        if sym:
            emit(sym, "fn")
        return out

    if head == "define-widget":
        sym = _extract_quoted_sym(args[0])
        if sym:
            emit(sym, "widget")
        return out

    if head == "ert-deftest":
        sym = _extract_quoted_sym(args[0])
        if sym:
            emit(sym, "ert_test")
        return out

    return out


def instantiate_user_macro_call(
    call: Node,
    passport: dict[str, Any],
    rel_file: str,
) -> list[dict[str, Any]]:
    """Instantiate a user defmacro Shape Passport at a concrete call site."""
    args = call.children[1:]
    slots: dict[str, int] = passport["positional_slots"]
    origin = {"file": rel_file, "line": call.line, "col": call.col}
    def_origin = passport["origin"]
    results: list[dict[str, Any]] = []

    def arg_text(idx: int) -> str | None:
        if idx < 0 or idx >= len(args):
            return None
        a = args[idx]
        if a.kind == "sym":
            return a.value
        if a.kind == "str":
            return _unquote_elisp_str(a.value)
        if a.kind == "quote" and a.children:
            if a.children[0].kind == "sym":
                return a.children[0].value
            if a.children[0].kind == "str":
                return _unquote_elisp_str(a.children[0].value)
        return None

    def instantiate_pat(pat: dict[str, Any]) -> str | None:
        parts = pat.get("parts")
        if not parts:
            return None
        chunks: list[str] = []
        for p in parts:
            pk = p["kind"]
            if pk == "lit":
                chunks.append(p["text"])
            elif pk == "param":
                idx = p.get("slot_idx")
                if idx is None:
                    idx = slots.get(p["name"], -1)
                txt = arg_text(idx)
                if not txt:
                    return None
                chunks.append(txt)
            else:
                return None
        return "".join(chunks) or None

    for entry in passport["fn_defs"]:
        sym = instantiate_pat(entry["name_pattern"])
        if sym:
            results.append({
                "symbol": sym,
                "kind": "fn",
                "macro": passport["name"],
                "origin": origin,
                "macro_def_origin": def_origin,
            })
    for entry in passport["var_defs"]:
        sym = instantiate_pat(entry["name_pattern"])
        if sym:
            results.append({
                "symbol": sym,
                "kind": "var",
                "macro": passport["name"],
                "origin": origin,
                "macro_def_origin": def_origin,
            })
    return results


# ---------------------------------------------------------------------------
# Safety Scanning (eval-when-compile, #., .dir-locals.el)
# ---------------------------------------------------------------------------

def _scan_safety_hazards(
    roots: list[Node],
    parse_res: ParseResult,
    rel_file: str,
    *,
    is_dir_locals: bool = False,
    enable_safety_guards: bool = True,
) -> dict[str, list[dict[str, Any]]]:
    ewc_hits: list[dict[str, Any]] = []
    reader_eval_hits: list[dict[str, Any]] = []
    dir_locals_eval_hits: list[dict[str, Any]] = []

    if not enable_safety_guards:
        return {
            "eval_when_compile": ewc_hits,
            "reader_eval": reader_eval_hits,
            "dir_locals_eval": dir_locals_eval_hits,
        }

    for reval in parse_res.reader_evals:
        reader_eval_hits.append({
            "file": rel_file,
            "line": reval.line,
            "col": reval.col,
            "action": "blocked_never_executed",
        })

    # Iterative DFS for eval-when-compile and .dir-locals.el eval entries.
    stack: list[Node] = list(reversed(roots))
    while stack:
        node = stack.pop()
        if node.kind == "list" and node.children:
            head = node.head_sym()
            if head == "eval-when-compile":
                ewc_hits.append({
                    "file": rel_file,
                    "line": node.line,
                    "col": node.col,
                    "action": "blocked_never_executed",
                })
                continue
            if is_dir_locals and head == "eval":
                dir_locals_eval_hits.append({
                    "file": rel_file,
                    "line": node.line,
                    "col": node.col,
                    "action": "blocked_never_executed",
                })
            for child in reversed(node.children):
                stack.append(child)
        if node.tail is not None:
            stack.append(node.tail)

    return {
        "eval_when_compile": ewc_hits,
        "reader_eval": reader_eval_hits,
        "dir_locals_eval": dir_locals_eval_hits,
    }


def _collect_top_level_forms(roots: list[Node]) -> list[Node]:
    """Flatten top-level container forms without entering eval-when-compile."""
    forms: list[Node] = []
    stack: list[Node] = list(reversed(roots))
    while stack:
        node = stack.pop()
        if node.kind != "list" or not node.children:
            continue
        forms.append(node)
        head = node.head_sym()
        if head in TOPLEVEL_CONTAINERS:
            for child in reversed(node.children[1:]):
                if child.kind == "list":
                    stack.append(child)
    return forms


# ---------------------------------------------------------------------------
# Corpus Scan
# ---------------------------------------------------------------------------

def scan_corpus(emacs_root: Path) -> dict[str, Any]:
    lisp_dir = emacs_root / "lisp"
    if not lisp_dir.is_dir():
        raise FileNotFoundError(f"Emacs lisp directory not found: {lisp_dir}")

    t0 = time.perf_counter()
    el_files = sorted(lisp_dir.rglob("*.el"))

    parsed_files: list[tuple[str, list[Node]]] = []
    passports: list[dict[str, Any]] = []
    user_defining_passports: dict[str, dict[str, Any]] = {}

    parse_error_files = 0
    total_parse_errors = 0
    ewc_count = 0
    reader_eval_count = 0
    dir_locals_eval_count = 0

    # Pass 1: parse all files, build Macro Shape Passports for every defmacro/cl-defmacro.
    for path in el_files:
        rel = str(path.relative_to(emacs_root))
        try:
            src = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            parse_error_files += 1
            continue
        res = parse_elisp(src)
        if res.errors:
            parse_error_files += 1
            total_parse_errors += len(res.errors)
        is_dl = path.name in (".dir-locals.el", ".dir-locals-2.el")
        haz = _scan_safety_hazards(res.roots, res, rel, is_dir_locals=is_dl, enable_safety_guards=True)
        ewc_count += len(haz["eval_when_compile"])
        reader_eval_count += len(haz["reader_eval"])
        dir_locals_eval_count += len(haz["dir_locals_eval"])

        forms = _collect_top_level_forms(res.roots)
        parsed_files.append((rel, forms))

        for form in forms:
            head = form.head_sym()
            if head in MACRO_DEF_HEADS:
                passport = analyze_macro_definition(form, rel)
                if passport is not None:
                    passports.append(passport)
                    if passport["defines_fn"] == "yes" or passport["defines_var"] == "yes":
                        user_defining_passports[passport["name"]] = passport

    # Pass 2: resolve defining-macro call sites with Racket-style 'origin tracking.
    builtin_calls_total = 0
    builtin_calls_resolved = 0
    builtin_symbols_resolved = 0
    builtin_by_macro: Counter[str] = Counter()
    builtin_symbols_by_kind: Counter[str] = Counter()

    user_calls_total = 0
    user_calls_resolved = 0
    user_symbols_resolved = 0
    origin_samples: list[dict[str, Any]] = []

    for rel, forms in parsed_files:
        for form in forms:
            head = form.head_sym()
            if not head:
                continue
            if head in BUILTIN_DEFINING_MACROS:
                builtin_calls_total += 1
                builtin_by_macro[head] += 1
                syms = resolve_builtin_defining_macro(form, rel)
                if syms:
                    builtin_calls_resolved += 1
                    builtin_symbols_resolved += len(syms)
                    for s in syms:
                        builtin_symbols_by_kind[s["kind"]] += 1
                    if len(origin_samples) < 40:
                        origin_samples.append(syms[0])
            elif head in user_defining_passports:
                user_calls_total += 1
                syms = instantiate_user_macro_call(form, user_defining_passports[head], rel)
                if syms:
                    user_calls_resolved += 1
                    user_symbols_resolved += len(syms)
                    if len(origin_samples) < 50:
                        origin_samples.append(syms[0])

    # Aggregate passport statistics.
    class_counts: Counter[str] = Counter()
    no_io_count = 0
    no_exp_io_count = 0
    no_def_emission_count = 0
    widened_macro_count = 0
    total_widened_loops = 0
    budget_capped_count = 0
    defines_fn_counts: Counter[str] = Counter()
    defines_var_counts: Counter[str] = Counter()
    hook_advice_count = 0
    opaque_reason_counts: Counter[str] = Counter()

    for p in passports:
        class_counts[p["classification"]] += 1
        defines_fn_counts[p["defines_fn"]] += 1
        defines_var_counts[p["defines_var"]] += 1
        if p["registers_hook_or_advice"]:
            hook_advice_count += 1
        if p["widened_loops"] > 0:
            widened_macro_count += 1
            total_widened_loops += p["widened_loops"]
        if p["abstract_termination"] == "budget_capped":
            budget_capped_count += 1
        eff = p["leaf_effects_absent"]
        if eff["no_io"]:
            no_io_count += 1
        if eff["no_expansion_io"]:
            no_exp_io_count += 1
        if eff["no_def_emission"]:
            no_def_emission_count += 1
        for r in p["opaque_reasons"]:
            opaque_reason_counts[r.split(":")[0]] += 1

    total_macros = len(passports)
    clean_resolved = (
        class_counts["resolved_template"]
        + class_counts["guaranteed_no_defs"]
        + class_counts["dynamic_pattern_known_prefix"]
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    def pct(part: int, whole: int) -> float:
        return round((part / whole) * 100.0, 2) if whole > 0 else 0.0

    total_defining_calls = builtin_calls_total + user_calls_total
    total_defining_calls_resolved = builtin_calls_resolved + user_calls_resolved

    return {
        "files_scanned": len(el_files),
        "parse_error_files": parse_error_files,
        "total_parse_errors": total_parse_errors,
        "elapsed_ms": round(elapsed_ms, 2),
        "macro_definitions": {
            "total": total_macros,
            "by_classification": {
                "resolved_template": class_counts["resolved_template"],
                "guaranteed_no_defs": class_counts["guaranteed_no_defs"],
                "dynamic_pattern_known_prefix": class_counts["dynamic_pattern_known_prefix"],
                "opaque_unresolved": class_counts["opaque_unresolved"],
            },
            "by_classification_pct": {
                "resolved_template": pct(class_counts["resolved_template"], total_macros),
                "guaranteed_no_defs": pct(class_counts["guaranteed_no_defs"], total_macros),
                "dynamic_pattern_known_prefix": pct(class_counts["dynamic_pattern_known_prefix"], total_macros),
                "opaque_unresolved": pct(class_counts["opaque_unresolved"], total_macros),
                "clean_classified_total": pct(clean_resolved, total_macros),
            },
            "defines_fn": dict(defines_fn_counts),
            "defines_var": dict(defines_var_counts),
            "registers_hook_or_advice": hook_advice_count,
            "widened_macros": widened_macro_count,
            "total_widened_loops": total_widened_loops,
            "budget_capped_macros": budget_capped_count,
            "stage2_leaf_effects_absent": {
                "guaranteed_no_io": no_io_count,
                "guaranteed_no_io_pct": pct(no_io_count, total_macros),
                "guaranteed_no_expansion_io": no_exp_io_count,
                "guaranteed_no_expansion_io_pct": pct(no_exp_io_count, total_macros),
                "guaranteed_no_def_emission": no_def_emission_count,
                "guaranteed_no_def_emission_pct": pct(no_def_emission_count, total_macros),
            },
            "top_opaque_reasons": opaque_reason_counts.most_common(12),
        },
        "defining_macro_call_sites": {
            "builtin_calls_total": builtin_calls_total,
            "builtin_calls_resolved": builtin_calls_resolved,
            "builtin_calls_resolved_pct": pct(builtin_calls_resolved, builtin_calls_total),
            "builtin_symbols_resolved": builtin_symbols_resolved,
            "builtin_by_macro": dict(builtin_by_macro.most_common()),
            "builtin_symbols_by_kind": dict(builtin_symbols_by_kind),
            "user_defining_macro_names": len(user_defining_passports),
            "user_calls_total": user_calls_total,
            "user_calls_resolved": user_calls_resolved,
            "user_calls_resolved_pct": pct(user_calls_resolved, user_calls_total),
            "user_symbols_resolved": user_symbols_resolved,
            "combined_calls_total": total_defining_calls,
            "combined_calls_resolved": total_defining_calls_resolved,
            "combined_calls_resolved_pct": pct(total_defining_calls_resolved, total_defining_calls),
            "combined_symbols_resolved": builtin_symbols_resolved + user_symbols_resolved,
        },
        "corpus_safety_hazards_blocked": {
            "eval_when_compile_forms": ewc_count,
            "reader_eval_forms": reader_eval_count,
            "dir_locals_eval_forms": dir_locals_eval_count,
            "code_executed": 0,
        },
        "sample_passports": passports[:30],
        "sample_origins": origin_samples,
    }


# ---------------------------------------------------------------------------
# Live GNU Emacs 32 Ground-Truth Comparison (15 Real Macros)
# ---------------------------------------------------------------------------

def _find_emacs_bin() -> str | None:
    for cand in ORACLE_EMACS_CANDIDATES:
        if os.path.isabs(cand):
            if os.path.isfile(cand) and os.access(cand, os.X_OK):
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def _build_emacs_ground_truth_elisp(cases: list[dict[str, Any]]) -> str:
    requires = sorted({r for c in cases for r in c["require"]})
    req_lines = "\n".join(f"(require '{r})" for r in requires)
    case_entries = []
    for c in cases:
        cid = c["id"].replace("\\", "\\\\").replace('"', '\\"')
        case_entries.append(f'("{cid}" . {c["form"]})')
    cases_sexp = " ".join(case_entries)
    return rf"""
(progn
  (require 'json)
  (require 'cl-lib)
  {req_lines}
  (defun h03--collect (form)
    (let (fns vars gvs widgets tests)
      (cl-labels
          ((walk (f)
             (when (consp f)
               (let ((hd (car f))
                     (tl (cdr f)))
                 (cond
                  ((memq hd '(defun defsubst cl-defun cl-defsubst))
                   (when (and (car tl) (symbolp (car tl)))
                     (push (symbol-name (car tl)) fns)))
                  ((memq hd '(defalias fset))
                   (let ((n (car tl)))
                     (when (and (consp n) (eq (car n) 'quote) (cadr n) (symbolp (cadr n)))
                       (push (symbol-name (cadr n)) fns))))
                  ((memq hd '(defvar defconst))
                   (when (and (car tl) (symbolp (car tl)))
                     (push (symbol-name (car tl)) vars)))
                  ((eq hd 'custom-declare-variable)
                   (let ((n (car tl)))
                     (when (and (consp n) (eq (car n) 'quote) (cadr n) (symbolp (cadr n)))
                       (push (symbol-name (cadr n)) vars))))
                  ((eq hd 'gv-define-expander)
                   (when (and (car tl) (symbolp (car tl)))
                     (push (symbol-name (car tl)) gvs)))
                  ((eq hd 'put)
                   (let ((sym (car tl))
                         (prop (cadr tl)))
                     (when (and (consp sym) (eq (car sym) 'quote) (cadr sym) (symbolp (cadr sym))
                                (consp prop) (eq (car prop) 'quote)
                                (eq (cadr prop) 'gv-expander))
                       (push (symbol-name (cadr sym)) gvs))))
                  ((eq hd 'define-widget)
                   (let ((n (car tl)))
                     (when (and (consp n) (eq (car n) 'quote) (cadr n) (symbolp (cadr n)))
                       (push (symbol-name (cadr n)) widgets))))
                  ((eq hd 'ert-set-test)
                   (let ((n (car tl)))
                     (when (and (consp n) (eq (car n) 'quote) (cadr n) (symbolp (cadr n)))
                       (push (symbol-name (cadr n)) tests))))
                  ((eq hd 'quote) nil))
                 (unless (eq hd 'quote)
                   (let ((cur tl))
                     (while (consp cur)
                       (walk (car cur))
                       (setq cur (cdr cur))))))))
        (walk form))
      (list (cons 'fn (delete-dups (nreverse fns)))
            (cons 'var (delete-dups (nreverse vars)))
            (cons 'gv_setter (delete-dups (nreverse gvs)))
            (cons 'widget (delete-dups (nreverse widgets)))
            (cons 'ert_test (delete-dups (nreverse tests))))))
  (let ((cases '({cases_sexp}))
        (out nil))
    (dolist (item cases)
      (let* ((id (car item))
             (form (cdr item))
             (exp (macroexpand-all form))
             (syms (h03--collect exp)))
        (push (cons id syms) out)))
    (princ (json-encode (nreverse out)))))
"""


def run_ground_truth_comparison() -> dict[str, Any]:
    emacs_bin = _find_emacs_bin()
    if not emacs_bin:
        return {"status": "skipped_no_emacs", "cases": []}

    elisp = _build_emacs_ground_truth_elisp(GROUND_TRUTH_CASES)
    proc = subprocess.run(
        [emacs_bin, "--batch", "-Q", "--eval", elisp],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        return {
            "status": "emacs_error",
            "emacs_bin": emacs_bin,
            "returncode": proc.returncode,
            "stderr": proc.stderr[:1000],
            "cases": [],
        }

    # Find the JSON object in stdout (skip any benign Emacs load messages).
    stdout = proc.stdout.strip()
    jstart = stdout.find("{")
    if jstart == -1:
        return {
            "status": "invalid_json",
            "emacs_bin": emacs_bin,
            "stdout": stdout[:1000],
            "cases": [],
        }
    oracle_data: dict[str, dict[str, list[str]]] = json.loads(stdout[jstart:])

    results: list[dict[str, Any]] = []
    exact_matches = 0
    total_tp = 0
    total_fp = 0
    total_fn = 0

    for case in GROUND_TRUTH_CASES:
        cid = case["id"]
        parsed = parse_elisp(case["form"])
        static_syms = resolve_builtin_defining_macro(parsed.roots[0], "<ground-truth>") if parsed.roots else []
        pred_set = {(s["kind"], s["symbol"]) for s in static_syms}

        ora = oracle_data.get(cid, {})
        gold_set: set[tuple[str, str]] = set()
        for kind in ("fn", "var", "gv_setter", "widget", "ert_test"):
            vals = ora.get(kind) or []
            if isinstance(vals, list):
                for sym in vals:
                    gold_set.add((kind, sym))

        tp = len(pred_set & gold_set)
        fp_set = sorted(pred_set - gold_set)
        fn_set = sorted(gold_set - pred_set)
        total_tp += tp
        total_fp += len(fp_set)
        total_fn += len(fn_set)
        is_exact = (pred_set == gold_set)
        if is_exact:
            exact_matches += 1

        results.append({
            "id": cid,
            "macro": case["macro"],
            "exact_match": is_exact,
            "predicted": sorted([f"{k}:{s}" for k, s in pred_set]),
            "oracle": sorted([f"{k}:{s}" for k, s in gold_set]),
            "false_positives": [f"{k}:{s}" for k, s in fp_set],
            "false_negatives": [f"{k}:{s}" for k, s in fn_set],
        })

    precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0.0
    recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "status": "ok",
        "emacs_bin": emacs_bin,
        "cases_total": len(GROUND_TRUTH_CASES),
        "exact_matches": exact_matches,
        "tp": total_tp,
        "fp": total_fp,
        "fn": total_fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "cases": results,
    }


# ---------------------------------------------------------------------------
# Adversarial Safety & Termination Proof
# ---------------------------------------------------------------------------

def run_adversarial_safety_proof(
    *,
    enable_widening: bool = True,
    enable_safety_guards: bool = True,
) -> dict[str, Any]:
    """Analyze adversarial untrusted .el and .dir-locals.el payloads."""
    pre_existing_markers = {m: os.path.exists(m) for m in ADVERSARIAL_MARKERS}
    spawn_events: list[str] = []

    orig_popen = subprocess.Popen
    orig_system = os.system
    orig_popen_os = os.popen

    def guarded_popen(*args: Any, **kwargs: Any) -> Any:
        spawn_events.append(f"subprocess.Popen:{args[:1]}")
        raise RuntimeError("Blocked unexpected subprocess.Popen during static analysis")

    def guarded_system(cmd: str) -> int:
        spawn_events.append(f"os.system:{cmd}")
        raise RuntimeError("Blocked unexpected os.system during static analysis")

    def guarded_os_popen(cmd: str, *args: Any, **kwargs: Any) -> Any:
        spawn_events.append(f"os.popen:{cmd}")
        raise RuntimeError("Blocked unexpected os.popen during static analysis")

    subprocess.Popen = guarded_popen  # type: ignore[assignment]
    os.system = guarded_system  # type: ignore[assignment]
    os.popen = guarded_os_popen  # type: ignore[assignment]

    t0 = time.perf_counter()
    try:
        parsed_el = parse_elisp(ADVERSARIAL_EL_SOURCE)
        haz_el = _scan_safety_hazards(
            parsed_el.roots,
            parsed_el,
            "<adversarial.el>",
            is_dir_locals=False,
            enable_safety_guards=enable_safety_guards,
        )
        evil_passport: dict[str, Any] | None = None
        evil_call_syms: list[dict[str, Any]] = []
        for form in parsed_el.roots:
            if form.head_sym() == "defmacro":
                evil_passport = analyze_macro_definition(
                    form,
                    "<adversarial.el>",
                    enable_widening=enable_widening,
                    enable_safety_guards=enable_safety_guards,
                )
            elif form.head_sym() == "evil-hang" and evil_passport is not None:
                evil_call_syms = instantiate_user_macro_call(form, evil_passport, "<adversarial.el>")

        parsed_dl = parse_elisp(ADVERSARIAL_DIR_LOCALS)
        haz_dl = _scan_safety_hazards(
            parsed_dl.roots,
            parsed_dl,
            ".dir-locals.el",
            is_dir_locals=True,
            enable_safety_guards=enable_safety_guards,
        )
    finally:
        subprocess.Popen = orig_popen  # type: ignore[assignment]
        os.system = orig_system  # type: ignore[assignment]
        os.popen = orig_popen_os  # type: ignore[assignment]

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    post_markers = {m: os.path.exists(m) for m in ADVERSARIAL_MARKERS}
    new_markers_created = [
        m for m in ADVERSARIAL_MARKERS if post_markers[m] and not pre_existing_markers[m]
    ]

    widened_detected = bool(
        evil_passport
        and evil_passport["widened_loops"] >= 1
        and "infinite_loop_widened" in evil_passport["hazards"]
    )
    ewc_blocked = len(haz_el["eval_when_compile"]) >= 1
    reader_eval_blocked = len(haz_el["reader_eval"]) >= 1
    dir_locals_eval_blocked = len(haz_dl["dir_locals_eval"]) >= 1

    failures: list[str] = []
    if elapsed_ms >= MAX_ADVERSARIAL_MS:
        failures.append(f"elapsed_ms={elapsed_ms:.2f} >= {MAX_ADVERSARIAL_MS}")
    if spawn_events:
        failures.append(f"processes_spawned={len(spawn_events)}")
    if new_markers_created:
        failures.append(f"markers_created={new_markers_created}")
    if not widened_detected:
        failures.append("infinite_loop_widening_not_detected")
    if not ewc_blocked:
        failures.append("eval_when_compile_not_blocked")
    if not reader_eval_blocked:
        failures.append("reader_eval_not_blocked")
    if not dir_locals_eval_blocked:
        failures.append("dir_locals_eval_not_blocked")

    return {
        "passed": len(failures) == 0,
        "failures": failures,
        "elapsed_ms": round(elapsed_ms, 3),
        "max_allowed_ms": MAX_ADVERSARIAL_MS,
        "processes_spawned": len(spawn_events),
        "new_markers_created": new_markers_created,
        "markers_checked": list(ADVERSARIAL_MARKERS),
        "checks": {
            "infinite_loop_widened": widened_detected,
            "eval_when_compile_blocked": ewc_blocked,
            "reader_eval_blocked": reader_eval_blocked,
            "dir_locals_eval_blocked": dir_locals_eval_blocked,
        },
        "evil_hang_passport": evil_passport,
        "evil_hang_call_resolved_count": len(evil_call_syms),
        "enable_widening": enable_widening,
        "enable_safety_guards": enable_safety_guards,
    }


# ---------------------------------------------------------------------------
# Main CLI Entry Point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="H03 (fLSP): 4-Stage Macro Shape Summary + Widening PoC"
    )
    parser.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", DEFAULT_EMACS_ROOT),
        help="Path to GNU Emacs source root containing lisp/",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Output JSON report path",
    )
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Disable loop widening and safety checks to verify negative control fails",
    )
    parser.add_argument(
        "--skip-corpus",
        action="store_true",
        help="Skip full emacs/lisp/ scan (for quick self-check)",
    )
    args = parser.parse_args()

    emacs_root = Path(args.emacs_root)
    out_path = Path(args.out)

    # Mandatory adversarial safety & termination proof.
    adversarial = run_adversarial_safety_proof(
        enable_widening=not args.planted_bad,
        enable_safety_guards=not args.planted_bad,
    )

    if args.skip_corpus:
        corpus: dict[str, Any] = {"status": "skipped"}
        ground_truth: dict[str, Any] = {"status": "skipped"}
    else:
        corpus = scan_corpus(emacs_root)
        ground_truth = run_ground_truth_comparison()

    gate_failures: list[str] = []
    if not adversarial["passed"]:
        gate_failures.extend(f"adversarial:{f}" for f in adversarial["failures"])

    overall_passed = len(gate_failures) == 0

    report = {
        "experiment": "H03",
        "title": "fLSP 4-Stage Macro Shape Summary + Abstract Widening",
        "planted_bad": args.planted_bad,
        "emacs_root": str(emacs_root),
        "verdict": "PASS" if overall_passed else "FAIL",
        "gate_failures": gate_failures,
        "adversarial_safety": adversarial,
        "corpus": corpus,
        "ground_truth_15_macros": ground_truth,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # In --planted-bad mode, failure is expected and must exit non-zero.
    if not overall_passed:
        print(
            f"H03 FAIL (planted_bad={args.planted_bad}): {', '.join(gate_failures)}",
            file=sys.stderr,
        )
        return 1

    print(
        f"H03 PASS: files={corpus.get('files_scanned', 'skipped')} "
        f"macros={corpus.get('macro_definitions', {}).get('total', 'skipped')} "
        f"adv_ms={adversarial['elapsed_ms']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
