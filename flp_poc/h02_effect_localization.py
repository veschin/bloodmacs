#!/usr/bin/env python3
"""H02 (fLSP): Curated C-Subr Effect Lattice + Scope Localization vs. Naive Purity.

Design-deciding empirical PoC comparing:
  - Baseline A (Naive Binary Purity — Meta-Infer failure mode)
  - Model B (fLP 7-Level Effect Lattice + Curated C-Subr Summaries + Scope Localization)

Evaluated across all .el files in EMACS_ROOT/lisp/ (default: /home/veschin/work/bloodmacs/emacs),
plus a held-out 30-function ground-truth set verified from emacs/lisp/ and mandatory
synthetic negative-control traps (--planted-bad).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Tagged AST node constants (fast lightweight tuple representation)
# ---------------------------------------------------------------------------
TAG_QUOTE = 1
TAG_BQUOTE = 2
TAG_UNQUOTE = 3
TAG_SPLICE = 4
TAG_FN = 5
TAG_VEC = 6
TAG_STR = 7
TAG_ATOM = 8  # numbers, chars, nil/t literals other than symbols

# ---------------------------------------------------------------------------
# 7-Level Effect Lattice + Granular Sub-Bits
# ---------------------------------------------------------------------------
B_LOCAL_STATE = 1 << 0    # Fresh/local non-escaping mutations or discharged temps
B_BUF_POS = 1 << 1        # Point/mark/narrowing movement without mutating buffer text
B_MATCH_DATA = 1 << 2     # Regex match-data mutation (discharged by save-match-data)
B_BUF_READ = 1 << 3       # Reads buffer contents/properties/position
B_BUF_WRITE = 1 << 4      # Mutates buffer text, text properties, or buffer-local state
B_GLOBAL_MUT = 1 << 5     # Mutates global/special vars, hooks, advice, obarray, params
B_IO_FS_WRITE = 1 << 6    # Filesystem writes/deletes/renames
B_IO_FS_READ = 1 << 7     # Filesystem reads
B_IO_PROC = 1 << 8        # Subprocess spawning/execution
B_IO_NET = 1 << 9         # Network sockets / HTTP requests
B_IO_DB = 1 << 10         # SQLite / DB mutations
B_IO_UI = 1 << 11         # Terminal / display / prompt / interactive I/O
B_UNKNOWN = 1 << 12       # Dynamic dispatch / eval / load / unresolved callee

B_IO_ANY = (
    B_IO_FS_WRITE
    | B_IO_FS_READ
    | B_IO_PROC
    | B_IO_NET
    | B_IO_DB
    | B_IO_UI
)

# Scope-discharge context bits attached to each call site
S_SAVE_EXCURSION = 1 << 0
S_SAVE_MATCH_DATA = 1 << 1
S_SAVE_RESTRICTION = 1 << 2
S_WITH_TEMP_BUFFER = 1 << 3
S_OTHER_BUFFER = 1 << 4   # Entered with-current-buffer / set-buffer inside temp buffer

LATTICE_LEVELS = (
    "pure",
    "local_state_only",
    "buffer_read_pos",
    "buffer_write",
    "global_mut",
    "io_fs_proc",
    "unknown_dynamic",
)

OBSERVATIONALLY_PURE_LEVELS = frozenset({"pure", "local_state_only"})
READ_ONLY_LEVELS = frozenset({"pure", "local_state_only", "buffer_read_pos"})
MUTATING_LEVELS = frozenset({"buffer_write", "global_mut", "io_fs_proc", "unknown_dynamic"})


def effect_level(mask: int) -> str:
    """Map an effect bitmask to its primary 7-level lattice class."""
    if mask & B_UNKNOWN:
        return "unknown_dynamic"
    if mask & B_IO_ANY:
        return "io_fs_proc"
    if mask & B_GLOBAL_MUT:
        return "global_mut"
    if mask & B_BUF_WRITE:
        return "buffer_write"
    if mask & (B_BUF_READ | B_BUF_POS | B_MATCH_DATA):
        return "buffer_read_pos"
    if mask & B_LOCAL_STATE:
        return "local_state_only"
    return "pure"


def bitmask_names(mask: int) -> list[str]:
    names: list[str] = []
    mapping = (
        (B_LOCAL_STATE, "local_state"),
        (B_BUF_POS, "buffer_pos"),
        (B_MATCH_DATA, "match_data"),
        (B_BUF_READ, "buffer_read"),
        (B_BUF_WRITE, "buffer_write"),
        (B_GLOBAL_MUT, "global_mut"),
        (B_IO_FS_WRITE, "io_fs_write"),
        (B_IO_FS_READ, "io_fs_read"),
        (B_IO_PROC, "io_proc"),
        (B_IO_NET, "io_net"),
        (B_IO_DB, "io_db"),
        (B_IO_UI, "io_ui"),
        (B_UNKNOWN, "unknown_dynamic"),
    )
    for bit, label in mapping:
        if mask & bit:
            names.append(label)
    return names


def has_dual_write(mask: int) -> bool:
    """Detect combinations of distinct external write domains."""
    domains = 0
    if mask & B_IO_FS_WRITE:
        domains += 1
    if mask & B_IO_PROC:
        domains += 1
    if mask & B_IO_NET:
        domains += 1
    if mask & B_IO_DB:
        domains += 1
    if domains >= 2:
        return True
    # Buffer mutation coupled with filesystem/net/db write is also dual-write
    if (mask & B_BUF_WRITE) and (mask & (B_IO_FS_WRITE | B_IO_NET | B_IO_DB)):
        return True
    return False


def discharge_mask(mask: int, scope: int, *, bug_disable_se_guard: bool = False) -> int:
    """Apply sound lexical scope-localizer discharges to an effect bitmask.

    When bug_disable_se_guard is True (--planted-bad negative control),
    save-excursion erroneously discharges buffer_write and global_mut.
    """
    out = mask
    if scope & S_WITH_TEMP_BUFFER:
        if not (scope & S_OTHER_BUFFER):
            # Fresh temp buffer isolates point, buffer reads, and buffer writes.
            # It does NOT isolate match-data, globals, I/O, processes, or unknown calls.
            discharged = B_BUF_POS | B_BUF_READ | B_BUF_WRITE
            if out & discharged:
                out = (out & ~discharged) | B_LOCAL_STATE
    if scope & S_SAVE_EXCURSION:
        if bug_disable_se_guard:
            discharged = B_BUF_POS | B_BUF_WRITE | B_GLOBAL_MUT
        else:
            discharged = B_BUF_POS
        if out & discharged:
            out = (out & ~discharged) | B_LOCAL_STATE
    if scope & S_SAVE_RESTRICTION:
        if out & B_BUF_POS:
            out = (out & ~B_BUF_POS) | B_LOCAL_STATE
    if scope & S_SAVE_MATCH_DATA:
        if out & B_MATCH_DATA:
            out = (out & ~B_MATCH_DATA) | B_LOCAL_STATE
    return out


# ---------------------------------------------------------------------------
# Curated Emacs C-Subr & Core Special-Form Summary Table
# ---------------------------------------------------------------------------
PURE_SUBRS: frozenset[str] = frozenset({
    # Arithmetic & bitwise
    "+", "-", "*", "/", "%", "mod", "1+", "1-", "abs", "max", "min",
    "=", "/=", "<", "<=", ">", ">=", "eql", "zerop", "natnump", "cl-plusp",
    "cl-minusp", "cl-oddp", "cl-evenp", "lsh", "ash", "logand", "logior",
    "logxor", "lognot", "logcount", "floor", "ceiling", "round", "truncate",
    "ffloor", "fceiling", "fround", "ftruncate", "float", "expt", "sqrt",
    "sin", "cos", "tan", "asin", "acos", "atan", "exp", "log", "isnan",
    "frexp", "ldexp", "copysign", "fmod", "number-to-string", "string-to-number",
    "int-to-string", "char-to-string", "string-to-char", "format",
    "format-message", "prin1-to-string", "princ-to-string",
    # Identity, predicates, type checks
    "eq", "equal", "equal-including-properties", "not", "null", "identity",
    "ignore", "atom", "consp", "listp", "proper-list-p", "nlistp", "symbolp",
    "keywordp", "stringp", "string-or-null-p", "numberp", "integerp",
    "fixnump", "bignump", "floatp", "characterp", "vectorp", "arrayp",
    "sequencep", "recordp", "hash-table-p", "bool-vector-p", "char-table-p",
    "bufferp", "markerp", "windowp", "framep", "processp", "functionp",
    "subrp", "macrop", "commandp", "keymapp", "booleanp", "always", "never",
    "xor", "cl-typep",
    # Cons, list, sequence & alist/plist readers (C-subrs only; .el defuns analyzed via call graph)
    "car", "cdr", "car-safe", "cdr-safe", "caar", "cadr", "cdar", "cddr",
    "caaar", "caadr", "cadar", "caddr", "cdaar", "cdadr", "cddar", "cdddr",
    "cadddr", "nth", "nthcdr", "last", "butlast", "cons", "list", "list*",
    "make-list", "append", "reverse", "copy-sequence", "copy-alist", "copy-tree",
    "length", "safe-length", "length=", "length<", "length>", "elt", "aref",
    "memq", "member", "memql", "assq", "assoc", "rassq", "rassoc", "alist-get",
    "plist-get", "plist-member", "lax-plist-get", "delq", "delete", "remove",
    "remq", "take", "ntake",
    # String & regex non-mutating C-subrs
    "concat", "vconcat", "string", "make-string", "substring",
    "substring-no-properties", "split-string", "string-search",
    "string-match-p", "string-prefix-p", "string-suffix-p", "string-equal",
    "string=", "string<", "string>", "string-lessp", "string-greaterp",
    "string-collate-lessp", "string-collate-equalp", "string-version-lessp",
    "compare-strings", "string-distance", "string-width", "string-bytes",
    "replace-regexp-in-string",
    "upcase", "downcase", "capitalize", "upcase-initials", "regexp-quote",
    "regexp-opt", "regexp-opt-depth", "wildcard-to-regexp",
    "char-equal", "char-width", "char-charset", "multibyte-string-p",
    "string-to-multibyte", "string-to-unibyte", "string-make-multibyte",
    "string-make-unibyte", "string-to-list", "string-to-vector",
    "encode-coding-string", "decode-coding-string",
    "get-text-property", "text-properties-at", "text-property-any",
    "text-property-not-all", "next-property-change",
    "previous-property-change", "next-single-property-change",
    "previous-single-property-change", "propertize",
    "get-char-property", "char-displayable-p", "char-syntax",
    "matching-paren", "syntax-class", "char-table-parent",
    "char-table-range", "char-table-extra-slot", "bool-vector-count-population",
    "bool-vector-count-consecutive",
    # Symbols, metadata, records, hash-table readers
    "symbol-name", "symbol-plist", "get", "make-symbol", "gensym",
    "make-vector", "vector", "make-bool-vector", "make-char-table",
    "make-record", "record", "type-of", "cl-struct-slot-value",
    "make-hash-table", "gethash", "hash-table-count", "hash-table-size",
    "hash-table-test", "hash-table-weakness", "hash-table-rehash-size",
    "hash-table-rehash-threshold", "copy-hash-table", "sxhash", "sxhash-eq",
    "sxhash-equal", "sxhash-equal-including-properties",
    # File-name pure string manipulation (no filesystem syscall)
    "file-name-directory", "file-name-nondirectory", "file-name-extension",
    "file-name-sans-extension", "file-name-base", "file-name-as-directory",
    "directory-file-name", "file-name-absolute-p", "file-name-concat",
    "file-name-split", "file-name-sans-versions", "file-name-unquote",
    "file-name-quote", "file-name-quoted-p", "file-relative-name",
    "expand-file-name", "abbreviate-file-name", "convert-standard-filename",
    "substitute-in-file-name",
    # Error signaling (control flow, no heap/FS mutation)
    "error", "user-error", "signal", "cl-assert", "wrong-type-argument",
    # Pure constructors / misc
    "values", "cl-values", "rx", "rx-to-string", "purecopy",
    "emacs-version", "emacs-pid", "system-name", "featurep", "fboundp",
    "boundp", "default-boundp", "symbol-value", "symbol-function",
    "indirect-function", "provided-mode-derived-p", "match-string",
    "match-string-no-properties", "match-beginning", "match-end",
    "match-data", "listify-key-sequence", "key-description", "kbd",
    "single-key-description", "byte-code-function-p", "closurep",
    # Built-in local helpers for pure string/time/misc
    "format-time-string", "current-time", "float-time", "time-subtract",
    "time-add", "time-less-p", "time-equal-p", "time-convert", "decode-time",
    "encode-time", "date-to-time", "parse-time-string", "seconds-to-time",
})

# Higher-order combinators whose effect depends on their function argument(s)
HOF_SUBRS: dict[str, int] = {
    "mapcar": 0,
    "mapc": 0,
    "mapcan": 0,
    "mapconcat": 0,
    "maphash": 0,
    "cl-mapcar": 0,
    "cl-mapc": 0,
    "cl-mapcan": 0,
    "cl-remove-if": 0,
    "cl-remove-if-not": 0,
    "cl-delete-if": 0,
    "cl-delete-if-not": 0,
    "cl-find-if": 0,
    "cl-find-if-not": 0,
    "cl-position-if": 0,
    "cl-some": 0,
    "cl-every": 0,
    "cl-notany": 0,
    "cl-notevery": 0,
    "cl-count-if": 0,
    "cl-reduce": 0,
    "seq-map": 0,
    "seq-mapcat": 0,
    "seq-filter": 0,
    "seq-remove": 0,
    "seq-find": 0,
    "seq-some": 0,
    "seq-every-p": 0,
    "seq-count": 0,
    "seq-do": 0,
    "seq-reduce": 0,
    "seq-group-by": 0,
    "seq-sort": 0,
    "sort": 1,
    "cl-sort": 1,
}

# Exact primitive effect map (non-pure subrs)
SUBR_EFFECTS: dict[str, int] = {
    # Buffer reads (no text mutation, no point move)
    "point": B_BUF_READ,
    "point-min": B_BUF_READ,
    "point-max": B_BUF_READ,
    "buffer-size": B_BUF_READ,
    "buffer-string": B_BUF_READ,
    "buffer-substring": B_BUF_READ,
    "buffer-substring-no-properties": B_BUF_READ,
    "buffer-name": B_BUF_READ,
    "buffer-file-name": B_BUF_READ,
    "buffer-modified-p": B_BUF_READ,
    "buffer-list": B_BUF_READ,
    "buffer-live-p": B_BUF_READ,
    "buffer-base-buffer": B_BUF_READ,
    "buffer-local-value": B_BUF_READ,
    "buffer-enable-undo": B_BUF_WRITE,
    "buffer-disable-undo": B_BUF_WRITE,
    "buffer-chars-modified-tick": B_BUF_READ,
    "buffer-modified-tick": B_BUF_READ,
    "buffer-end": B_BUF_READ,
    "buffer-line-statistics": B_BUF_READ,
    "buffer-swap-text": B_BUF_WRITE,
    "current-buffer": B_BUF_READ,
    "current-column": B_BUF_READ,
    "current-indentation": B_BUF_READ,
    "line-beginning-position": B_BUF_READ,
    "line-end-position": B_BUF_READ,
    "pos-bol": B_BUF_READ,
    "pos-eol": B_BUF_READ,
    "line-number-at-pos": B_BUF_READ,
    "count-lines": B_BUF_READ,
    "bolp": B_BUF_READ,
    "eolp": B_BUF_READ,
    "bobp": B_BUF_READ,
    "eobp": B_BUF_READ,
    "following-char": B_BUF_READ,
    "preceding-char": B_BUF_READ,
    "char-after": B_BUF_READ,
    "char-before": B_BUF_READ,
    "char-to-byte": B_BUF_READ,
    "position-bytes": B_BUF_READ,
    "byte-to-position": B_BUF_READ,
    "region-beginning": B_BUF_READ,
    "region-end": B_BUF_READ,
    "region-active-p": B_BUF_READ,
    "mark": B_BUF_READ,
    "mark-marker": B_BUF_READ,
    "point-marker": B_BUF_READ,
    "copy-marker": B_BUF_READ,
    "marker-position": B_BUF_READ,
    "marker-buffer": B_BUF_READ,
    "syntax-ppss": B_BUF_READ | B_BUF_POS,
    "syntax-table": B_BUF_READ,
    "thing-at-point": B_BUF_READ,
    "word-at-point": B_BUF_READ,
    "symbol-at-point": B_BUF_READ,
    "get-buffer": B_BUF_READ,
    "get-file-buffer": B_BUF_READ,
    "find-buffer-visiting": B_BUF_READ,
    "local-variable-p": B_BUF_READ,
    "local-variable-if-set-p": B_BUF_READ,
    "narrowed-p": B_BUF_READ,
    "buffer-narrowed-p": B_BUF_READ,
    "overlays-at": B_BUF_READ,
    "overlays-in": B_BUF_READ,
    "overlay-get": B_BUF_READ,
    "overlay-start": B_BUF_READ,
    "overlay-end": B_BUF_READ,
    "overlay-buffer": B_BUF_READ,
    "overlay-properties": B_BUF_READ,
    "face-at-point": B_BUF_READ,
    "line-move-visual": B_BUF_POS,
    "looking-at-p": B_BUF_READ,
    "looking-back": B_BUF_READ | B_MATCH_DATA,
    "looking-at": B_BUF_READ | B_MATCH_DATA,
    "string-match": B_MATCH_DATA,
    "set-match-data": B_MATCH_DATA,
    # Buffer position / narrowing movement (discharged by save-excursion)
    "goto-char": B_BUF_POS,
    "goto-line": B_BUF_POS,
    "forward-char": B_BUF_POS,
    "backward-char": B_BUF_POS,
    "forward-word": B_BUF_POS,
    "backward-word": B_BUF_POS,
    "forward-line": B_BUF_POS,
    "beginning-of-line": B_BUF_POS,
    "end-of-line": B_BUF_POS,
    "beginning-of-buffer": B_BUF_POS,
    "end-of-buffer": B_BUF_POS,
    "forward-sexp": B_BUF_POS,
    "backward-sexp": B_BUF_POS,
    "forward-list": B_BUF_POS,
    "backward-list": B_BUF_POS,
    "up-list": B_BUF_POS,
    "down-list": B_BUF_POS,
    "backward-up-list": B_BUF_POS,
    "skip-chars-forward": B_BUF_POS,
    "skip-chars-backward": B_BUF_POS,
    "skip-syntax-forward": B_BUF_POS,
    "skip-syntax-backward": B_BUF_POS,
    "move-to-column": B_BUF_POS,
    "back-to-indentation": B_BUF_POS,
    "re-search-forward": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "re-search-backward": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "search-forward": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "search-backward": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "search-forward-regexp": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "search-backward-regexp": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "word-search-forward": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "word-search-backward": B_BUF_POS | B_MATCH_DATA | B_BUF_READ,
    "narrow-to-region": B_BUF_POS,
    "widen": B_BUF_POS,
    "set-point": B_BUF_POS,
    "set-marker": B_BUF_POS,
    "set-mark": B_BUF_POS,
    "push-mark": B_BUF_POS,
    "pop-mark": B_BUF_POS,
    "exchange-point-and-mark": B_BUF_POS,
    # Buffer mutation (NOT discharged by save-excursion; discharged by with-temp-buffer)
    "insert": B_BUF_WRITE,
    "insert-before-markers": B_BUF_WRITE,
    "insert-char": B_BUF_WRITE,
    "insert-and-inherit": B_BUF_WRITE,
    "insert-buffer-substring": B_BUF_WRITE,
    "insert-buffer-substring-no-properties": B_BUF_WRITE,
    "insert-buffer": B_BUF_WRITE,
    "insert-byte": B_BUF_WRITE,
    "delete-char": B_BUF_WRITE,
    "delete-backward-char": B_BUF_WRITE,
    "delete-region": B_BUF_WRITE,
    "delete-and-extract-region": B_BUF_WRITE,
    "delete-blank-lines": B_BUF_WRITE,
    "delete-horizontal-space": B_BUF_WRITE,
    "delete-indentation": B_BUF_WRITE,
    "delete-line": B_BUF_WRITE,
    "kill-region": B_BUF_WRITE | B_GLOBAL_MUT,
    "kill-line": B_BUF_WRITE | B_GLOBAL_MUT,
    "kill-whole-line": B_BUF_WRITE | B_GLOBAL_MUT,
    "erase-buffer": B_BUF_WRITE,
    "replace-match": B_BUF_WRITE,
    "replace-region-contents": B_BUF_WRITE,
    "subst-char-in-region": B_BUF_WRITE,
    "translate-region-internal": B_BUF_WRITE,
    "transpose-regions": B_BUF_WRITE,
    "newline": B_BUF_WRITE,
    "open-line": B_BUF_WRITE,
    "indent-to": B_BUF_WRITE,
    "indent-region": B_BUF_WRITE,
    "indent-according-to-mode": B_BUF_WRITE,
    "just-one-space": B_BUF_WRITE,
    "fixup-whitespace": B_BUF_WRITE,
    "put-text-property": B_BUF_WRITE,
    "add-text-properties": B_BUF_WRITE,
    "set-text-properties": B_BUF_WRITE,
    "remove-text-properties": B_BUF_WRITE,
    "remove-list-of-text-properties": B_BUF_WRITE,
    "add-face-text-property": B_BUF_WRITE,
    "put-image": B_BUF_WRITE,
    "remove-images": B_BUF_WRITE,
    "make-overlay": B_BUF_WRITE,
    "delete-overlay": B_BUF_WRITE,
    "move-overlay": B_BUF_WRITE,
    "overlay-put": B_BUF_WRITE,
    "set-buffer-modified-p": B_BUF_WRITE,
    "restore-buffer-modified-p": B_BUF_WRITE,
    "set-buffer-multibyte": B_BUF_WRITE,
    "set-syntax-table": B_BUF_WRITE,
    "set-visited-file-name": B_BUF_WRITE,
    "rename-buffer": B_BUF_WRITE,
    "make-local-variable": B_BUF_WRITE,
    "kill-local-variable": B_BUF_WRITE,
    "kill-all-local-variables": B_BUF_WRITE,
    "set-buffer": B_BUF_POS,
    "upcase-region": B_BUF_WRITE,
    "downcase-region": B_BUF_WRITE,
    "capitalize-region": B_BUF_WRITE,
    "fill-region": B_BUF_WRITE,
    "fill-paragraph": B_BUF_WRITE,
    "comment-region": B_BUF_WRITE,
    "uncomment-region": B_BUF_WRITE,
    "undo": B_BUF_WRITE,
    "prin1": B_BUF_WRITE,
    "princ": B_BUF_WRITE,
    "print": B_BUF_WRITE,
    "terpri": B_BUF_WRITE,
    "write-char": B_BUF_WRITE,
    "format-insert-file": B_BUF_WRITE,
    "set-buffer-major-mode": B_BUF_WRITE,
    "inhibit-read-only": B_BUF_WRITE,
    "goto-address-mode": B_BUF_WRITE,
    "yank": B_BUF_WRITE,
    "self-insert-command": B_BUF_WRITE,
    # Global / state / hook / advice / obarray mutators
    "fset": B_GLOBAL_MUT,
    "fmakunbound": B_GLOBAL_MUT,
    "defalias": B_GLOBAL_MUT,
    "set": B_GLOBAL_MUT,
    "set-default": B_GLOBAL_MUT,
    "set-default-toplevel-value": B_GLOBAL_MUT,
    "makunbound": B_GLOBAL_MUT,
    "put": B_GLOBAL_MUT,
    "cl-putf": B_GLOBAL_MUT,
    "intern": B_GLOBAL_MUT,
    "unintern": B_GLOBAL_MUT,
    "add-hook": B_GLOBAL_MUT,
    "remove-hook": B_GLOBAL_MUT,
    "add-function": B_GLOBAL_MUT,
    "remove-function": B_GLOBAL_MUT,
    "advice-add": B_GLOBAL_MUT,
    "advice-remove": B_GLOBAL_MUT,
    "define-key": B_GLOBAL_MUT,
    "keymap-set": B_GLOBAL_MUT,
    "keymap-unset": B_GLOBAL_MUT,
    "global-set-key": B_GLOBAL_MUT,
    "global-unset-key": B_GLOBAL_MUT,
    "local-set-key": B_GLOBAL_MUT,
    "local-unset-key": B_GLOBAL_MUT,
    "set-keymap-parent": B_GLOBAL_MUT,
    "provide": B_GLOBAL_MUT,
    "autoload": B_GLOBAL_MUT,
    "puthash": B_GLOBAL_MUT,       # Downgraded to B_LOCAL_STATE when target is fresh local hash
    "remhash": B_GLOBAL_MUT,       # Downgraded to B_LOCAL_STATE when target is fresh local hash
    "clrhash": B_GLOBAL_MUT,       # Downgraded to B_LOCAL_STATE when target is fresh local hash
    "setcar": B_GLOBAL_MUT,        # Downgraded to B_LOCAL_STATE when target is fresh local cons
    "setcdr": B_GLOBAL_MUT,        # Downgraded to B_LOCAL_STATE when target is fresh local cons
    "aset": B_GLOBAL_MUT,          # Downgraded to B_LOCAL_STATE when target is fresh local vec
    "nconc": B_GLOBAL_MUT,         # Downgraded when first arg is fresh local
    "nreverse": B_GLOBAL_MUT,      # Downgraded when arg is fresh local
    "store-substring": B_GLOBAL_MUT,
    "set-char-table-range": B_GLOBAL_MUT,
    "set-char-table-parent": B_GLOBAL_MUT,
    "set-char-table-extra-slot": B_GLOBAL_MUT,
    "get-buffer-create": B_GLOBAL_MUT,
    "generate-new-buffer": B_GLOBAL_MUT,
    "kill-buffer": B_GLOBAL_MUT,
    "bury-buffer": B_GLOBAL_MUT,
    "switch-to-buffer": B_IO_UI | B_GLOBAL_MUT,
    "switch-to-buffer-other-window": B_IO_UI | B_GLOBAL_MUT,
    "pop-to-buffer": B_IO_UI | B_GLOBAL_MUT,
    "display-buffer": B_IO_UI,
    "set-window-buffer": B_IO_UI,
    "set-window-point": B_IO_UI,
    "select-window": B_IO_UI,
    "delete-window": B_IO_UI,
    "split-window": B_IO_UI,
    "make-frame": B_IO_UI,
    "delete-frame": B_IO_UI,
    "select-frame": B_IO_UI,
    "redraw-display": B_IO_UI,
    "redisplay": B_IO_UI,
    "sit-for": B_IO_UI,
    "sleep-for": B_IO_UI,
    "message": B_IO_UI,
    "ding": B_IO_UI,
    "beep": B_IO_UI,
    "send-string-to-terminal": B_IO_UI,
    "read-string": B_IO_UI,
    "read-from-minibuffer": B_IO_UI,
    "read-char": B_IO_UI,
    "read-event": B_IO_UI,
    "read-key": B_IO_UI,
    "read-file-name": B_IO_UI,
    "read-directory-name": B_IO_UI,
    "completing-read": B_IO_UI,
    "y-or-n-p": B_IO_UI,
    "yes-or-no-p": B_IO_UI,
    "run-at-time": B_GLOBAL_MUT,
    "run-with-timer": B_GLOBAL_MUT,
    "run-with-idle-timer": B_GLOBAL_MUT,
    "cancel-timer": B_GLOBAL_MUT,
    "set-process-filter": B_IO_PROC,
    "set-process-sentinel": B_IO_PROC,
    "set-process-buffer": B_IO_PROC,
    "process-send-string": B_IO_PROC,
    "process-send-region": B_IO_PROC,
    "process-send-eof": B_IO_PROC,
    "kill-process": B_IO_PROC,
    "delete-process": B_IO_PROC,
    "interrupt-process": B_IO_PROC,
    "signal-process": B_IO_PROC,
    "stop-process": B_IO_PROC,
    "continue-process": B_IO_PROC,
    "accept-process-output": B_IO_PROC,
    "setenv": B_GLOBAL_MUT,
    "getenv": B_IO_FS_READ,
    "set-face-attribute": B_GLOBAL_MUT,
    "set-face-foreground": B_GLOBAL_MUT,
    "set-face-background": B_GLOBAL_MUT,
    "add-to-list": B_GLOBAL_MUT,
    "random": B_GLOBAL_MUT,
    "abort-recursive-edit": B_GLOBAL_MUT,
    "exit-recursive-edit": B_GLOBAL_MUT,
    "recursive-edit": B_IO_UI | B_GLOBAL_MUT,
    "throw": B_LOCAL_STATE,
    # Filesystem I/O
    "write-region": B_IO_FS_WRITE,
    "append-to-file": B_IO_FS_WRITE,
    "write-file": B_IO_FS_WRITE,
    "save-buffer": B_IO_FS_WRITE,
    "basic-save-buffer": B_IO_FS_WRITE,
    "delete-file": B_IO_FS_WRITE,
    "delete-directory": B_IO_FS_WRITE,
    "rename-file": B_IO_FS_WRITE,
    "copy-file": B_IO_FS_WRITE,
    "copy-directory": B_IO_FS_WRITE,
    "make-directory": B_IO_FS_WRITE,
    "make-symbolic-link": B_IO_FS_WRITE,
    "make-temp-file": B_IO_FS_WRITE,
    "make-temp-file-internal": B_IO_FS_WRITE,
    "set-file-modes": B_IO_FS_WRITE,
    "set-file-times": B_IO_FS_WRITE,
    "set-file-selinux-context": B_IO_FS_WRITE,
    "insert-file-contents": B_IO_FS_READ | B_BUF_WRITE,
    "insert-file-contents-literally": B_IO_FS_READ | B_BUF_WRITE,
    "insert-file": B_IO_FS_READ | B_BUF_WRITE,
    "find-file-noselect": B_IO_FS_READ,
    "find-file": B_IO_FS_READ | B_IO_UI,
    "file-exists-p": B_IO_FS_READ,
    "file-readable-p": B_IO_FS_READ,
    "file-writable-p": B_IO_FS_READ,
    "file-executable-p": B_IO_FS_READ,
    "file-directory-p": B_IO_FS_READ,
    "file-regular-p": B_IO_FS_READ,
    "file-symlink-p": B_IO_FS_READ,
    "file-truename": B_IO_FS_READ,
    "file-attributes": B_IO_FS_READ,
    "file-modes": B_IO_FS_READ,
    "file-newer-than-file-p": B_IO_FS_READ,
    "file-equal-p": B_IO_FS_READ,
    "directory-files": B_IO_FS_READ,
    "directory-files-and-attributes": B_IO_FS_READ,
    "directory-files-recursively": B_IO_FS_READ,
    "file-expand-wildcards": B_IO_FS_READ,
    "locate-file": B_IO_FS_READ,
    "executable-find": B_IO_FS_READ,
    "file-local-copy": B_IO_FS_READ,
    "access-file": B_IO_FS_READ,
    "require": B_IO_FS_READ | B_GLOBAL_MUT,
    # Subprocess I/O
    "call-process": B_IO_PROC,
    "call-process-region": B_IO_PROC,
    "call-process-shell-command": B_IO_PROC,
    "process-file": B_IO_PROC,
    "process-lines": B_IO_PROC,
    "start-process": B_IO_PROC,
    "start-file-process": B_IO_PROC,
    "start-process-shell-command": B_IO_PROC,
    "make-process": B_IO_PROC,
    "shell-command": B_IO_PROC,
    "shell-command-to-string": B_IO_PROC,
    "async-shell-command": B_IO_PROC,
    # Network I/O
    "make-network-process": B_IO_NET,
    "open-network-stream": B_IO_NET,
    "url-retrieve": B_IO_NET,
    "url-retrieve-synchronously": B_IO_NET,
    "open-gnutls-stream": B_IO_NET,
    # SQLite / DB I/O
    "sqlite-open": B_IO_DB,
    "sqlite-close": B_IO_DB,
    "sqlite-execute": B_IO_DB,
    "sqlite-select": B_IO_DB,
    "sqlite-transaction": B_IO_DB,
    "sqlite-commit": B_IO_DB,
    "sqlite-rollback": B_IO_DB,
    "sqlite-pragma": B_IO_DB,
    # Dynamic dispatch / reflection / eval
    "funcall": B_UNKNOWN,
    "apply": B_UNKNOWN,
    "eval": B_UNKNOWN,
    "load": B_UNKNOWN,
    "load-file": B_UNKNOWN,
    "run-hooks": B_UNKNOWN,
    "run-hook-with-args": B_UNKNOWN,
    "run-hook-with-args-until-success": B_UNKNOWN,
    "run-hook-with-args-until-failure": B_UNKNOWN,
    "run-mode-hooks": B_UNKNOWN,
    "funcall-interactively": B_UNKNOWN,
    "call-interactively": B_UNKNOWN,
    "command-execute": B_UNKNOWN,
    "autoload-do-load": B_UNKNOWN,
    "read": B_BUF_READ,
    "read-from-string": 0,
}

# Fresh-object-returning constructors (for local escape/mutation analysis)
FRESH_CONSTRUCTORS: frozenset[str] = frozenset({
    "make-hash-table",
    "copy-hash-table",
    "make-vector",
    "vector",
    "make-list",
    "list",
    "cons",
    "copy-sequence",
    "copy-alist",
    "copy-tree",
    "make-bool-vector",
    "make-char-table",
    "make-record",
    "record",
    "cl-copy-list",
    "cl-copy-tree",
})

# Baseline A naive impure triggers (Meta-Infer failure mode)
NAIVE_IMPURE_PRIMS: frozenset[str] = frozenset({
    "setq", "setq-local", "setq-default", "psetq", "set", "set-default",
    "insert", "insert-before-markers", "insert-char", "insert-and-inherit",
    "insert-buffer-substring", "delete-char", "delete-backward-char",
    "delete-region", "delete-and-extract-region", "erase-buffer",
    "replace-match", "put-text-property", "add-text-properties",
    "remove-text-properties", "set-text-properties", "set-buffer-modified-p",
    "restore-buffer-modified-p", "set-buffer-multibyte",
    "set-match-data", "string-match", "looking-at", "looking-back",
    "goto-char", "goto-line", "forward-char", "backward-char", "forward-line",
    "forward-word", "backward-word", "forward-sexp", "backward-sexp",
    "skip-chars-forward", "skip-chars-backward", "skip-syntax-forward",
    "skip-syntax-backward", "re-search-forward", "re-search-backward",
    "search-forward", "search-backward", "narrow-to-region", "widen",
    "set-buffer", "push", "pop", "nreverse", "nconc", "aset", "puthash",
    "remhash", "clrhash", "setcar", "setcdr", "add-to-list",
    "fset", "defalias", "put", "add-hook", "remove-hook", "advice-add",
    "advice-remove", "define-key", "keymap-set", "global-set-key",
    "call-process", "call-process-region", "start-process", "make-process",
    "shell-command", "shell-command-to-string", "write-region",
    "append-to-file", "delete-file", "rename-file", "copy-file",
    "make-directory", "make-temp-file", "url-retrieve",
    "url-retrieve-synchronously", "insert-file-contents",
    "insert-file-contents-literally", "sqlite-execute", "sqlite-open",
    "funcall", "apply", "eval", "load", "load-file", "run-hooks",
    "message", "prin1", "princ", "print", "terpri", "read",
    "switch-to-buffer", "display-buffer", "pop-to-buffer",
    "get-buffer-create", "generate-new-buffer", "kill-buffer",
    "require", "provide", "autoload", "intern", "unintern",
    "setf", "cl-incf", "cl-decf", "with-temp-file",
})

# Special control/binding forms handled structurally by both analyzers
CONTROL_FORMS: frozenset[str] = frozenset({
    "progn", "prog1", "prog2", "if", "when", "unless", "cond", "and", "or",
    "while", "dolist", "dotimes", "catch", "unwind-protect",
    "condition-case", "condition-case-unless-debug", "ignore-errors",
    "with-demoted-errors", "with-no-warnings", "eval-and-compile",
    "eval-when-compile", "save-current-buffer", "with-selected-window",
    "with-selected-frame", "with-silent-modifications", "with-output-to-string",
    "pcase", "pcase-let", "pcase-let*", "cl-case", "cl-ecase", "cl-typecase",
    "cl-etypecase", "cl-block", "cl-return", "cl-return-from", "cl-tagbody",
    "cl-prog", "cl-prog*", "cl-dolist", "cl-dotimes", "cl-destructuring-bind",
    "cl-multiple-value-bind", "while-let", "when-let", "when-let*", "if-let",
    "if-let*", "and-let*", "dlet", "track-mouse", "combine-after-change-calls",
    "combine-change-calls", "inhibit-modification-hooks", "with-local-quit",
    "with-timeout", "with-mutex", "with-tramp-file-property",
    "with-case-table", "with-syntax-table", "with-category-table",
    "with-coding-priority", "with-environment-variables",
    "with-file-modes", "with-auto-compression-mode",
})


# ---------------------------------------------------------------------------
# Fast, Error-Resilient Elisp S-Expression Reader
# ---------------------------------------------------------------------------
def parse_elisp(text: str) -> tuple[list[Any], int]:
    """Parse an Elisp file into top-level forms. Returns (forms, error_count)."""
    n = len(text)
    i = 0
    errors = 0
    forms: list[Any] = []
    # Stack of open frames: (kind, list_of_items, prefix_tag_or_none)
    # kind: '(' or '['
    stack: list[list[Any]] = []
    # Pending reader-macro prefix stack attached to the next datum
    prefix_stack: list[int] = []

    def emit(obj: Any) -> None:
        while prefix_stack:
            obj = (prefix_stack.pop(), obj)
        if stack:
            stack[-1][1].append(obj)
        else:
            forms.append(obj)

    while i < n:
        c = text[i]
        # Fast whitespace skip
        if c <= " ":
            i += 1
            continue
        # Line comment
        if c == ";":
            j = text.find("\n", i + 1)
            i = n if j == -1 else j + 1
            continue
        # String literal
        if c == '"':
            i += 1
            start = i
            while i < n:
                ch = text[i]
                if ch == "\\":
                    i += 2
                elif ch == '"':
                    break
                else:
                    i += 1
            if i >= n:
                errors += 1
                break
            emit((TAG_STR, text[start:i]))
            i += 1
            continue
        # Character literal (?a, ?\n, ?\(, ?\C-x, etc.)
        if c == "?":
            i += 1
            if i < n:
                if text[i] == "\\":
                    i += 1
                    if i < n:
                        i += 1
                        while i < n and (text[i].isalnum() or text[i] in "-+"):
                            # Stop at delimiter for short escapes like ?\n or ?\s
                            i += 1
                else:
                    i += 1
            emit((TAG_ATOM, "char"))
            continue
        # Open paren / vector
        if c == "(":
            saved = prefix_stack[:]
            prefix_stack.clear()
            stack.append(["(", [], saved])
            i += 1
            continue
        if c == "[":
            saved = prefix_stack[:]
            prefix_stack.clear()
            stack.append(["[", [], saved])
            i += 1
            continue
        # Close paren / vector
        if c == ")" or c == "]":
            expected = "(" if c == ")" else "["
            prefix_stack.clear()
            if not stack:
                errors += 1
                i += 1
                continue
            kind, items, saved = stack.pop()
            if kind != expected:
                errors += 1
            node: Any = items if kind == "(" else (TAG_VEC, items)
            while saved:
                node = (saved.pop(), node)
            if stack:
                stack[-1][1].append(node)
            else:
                forms.append(node)
            i += 1
            continue
        # Reader quote macros
        if c == "'":
            prefix_stack.append(TAG_QUOTE)
            i += 1
            continue
        if c == "`":
            prefix_stack.append(TAG_BQUOTE)
            i += 1
            continue
        if c == ",":
            if i + 1 < n and text[i + 1] == "@":
                prefix_stack.append(TAG_SPLICE)
                i += 2
            else:
                prefix_stack.append(TAG_UNQUOTE)
                i += 1
            continue
        # Hash dispatch (#', #s(...), #[...], #:sym, #x10, #N=, #N#, #(...))
        if c == "#":
            i += 1
            if i >= n:
                errors += 1
                break
            nxt = text[i]
            if nxt == "'":
                prefix_stack.append(TAG_FN)
                i += 1
                continue
            if nxt == ":":
                i += 1
                start = i
                while i < n and text[i] > " " and text[i] not in "()[]\"';`,":
                    if text[i] == "\\":
                        i += 2
                    else:
                        i += 1
                emit(text[start:i])
                continue
            if nxt in "sS" and i + 1 < n and text[i + 1] == "(":
                i += 1
                continue
            if nxt == "[":
                continue
            if nxt == "(":
                continue
            if nxt == "^":
                i += 1
                if i < n and text[i] == "^":
                    i += 1
                continue
            if nxt == "$":
                i += 1
                emit((TAG_ATOM, "#$"))
                continue
            if nxt in "xXbBoO":
                i += 1
                while i < n and (text[i].isalnum() or text[i] in "+-"):
                    i += 1
                emit((TAG_ATOM, "num"))
                continue
            if nxt.isdigit():
                while i < n and text[i].isdigit():
                    i += 1
                if i < n and text[i] == "#":
                    i += 1
                    emit((TAG_ATOM, "ref"))
                    continue
                if i < n and text[i] == "=":
                    i += 1
                    continue
                if i < n and text[i] in "rR":
                    i += 1
                    while i < n and text[i].isalnum():
                        i += 1
                    emit((TAG_ATOM, "num"))
                    continue
                emit((TAG_ATOM, "num"))
                continue
            # Fallback # token (e.g., #_ or #!)
            if nxt == "!":
                j = text.find("\n", i + 1)
                i = n if j == -1 else j + 1
                continue
            emit((TAG_ATOM, "#"))
            i += 1
            continue
        # Dotted pair dot
        if c == "." and (i + 1 >= n or text[i + 1] <= " " or text[i + 1] in "()[]\";'`,"):
            i += 1
            continue
        # Symbol or number atom
        start = i
        escaped = False
        while i < n:
            ch = text[i]
            if ch == "\\":
                escaped = True
                i += 2
            elif ch <= " " or ch in "()[]\"';`,":
                break
            else:
                i += 1
        tok = text[start:i]
        if not tok:
            i += 1
            continue
        if escaped:
            tok = tok.replace("\\", "")
            if not tok:
                continue
        if tok[0].isdigit() or (
            len(tok) > 1 and tok[0] in "+-" and (tok[1].isdigit() or tok[1] == ".")
        ):
            emit((TAG_ATOM, tok))
        else:
            emit(tok)

    if stack:
        errors += len(stack)
    return forms, errors


# ---------------------------------------------------------------------------
# AST Helpers & Corpus Extraction
# ---------------------------------------------------------------------------
def is_sym(node: Any) -> bool:
    return isinstance(node, str)


def parse_arglist(args_node: Any) -> list[str]:
    """Extract parameter symbol names from a defun/lambda argument list."""
    params: list[str] = []
    if not isinstance(args_node, list):
        return params
    for item in args_node:
        if isinstance(item, str) and item not in ("&optional", "&rest", "&aux"):
            params.append(item)
    return params


def detect_lexical_cookie(text: str) -> bool:
    """Check first line for lexical-binding: t."""
    nl = text.find("\n")
    head = text[:nl] if nl != -1 else text
    return "lexical-binding: t" in head or "lexical-binding:t" in head


class FuncDef:
    __slots__ = (
        "key",
        "name",
        "relpath",
        "kind",
        "params",
        "body",
        "lexical",
        "declared_pure",
        "declared_sef",
        # Local intraprocedural analysis results (Model B)
        "local_mask",
        "calls",          # list[(callee_name, scope_mask)]
        "escaping_se",    # bool: direct buffer_write/global_mut/io inside save-excursion
        "macro_calls",    # int
        # Final propagated results (Model B)
        "final_mask",
        "final_level",
        "has_dual_write",
        "has_escaping_se",
        # Baseline A (Naive binary purity)
        "naive_local_impure",
        "naive_callees",  # set[str]
        "naive_impure",
    )

    def __init__(
        self,
        key: str,
        name: str,
        relpath: str,
        kind: str,
        params: list[str],
        body: list[Any],
        lexical: bool,
        declared_pure: bool,
        declared_sef: bool,
    ) -> None:
        self.key = key
        self.name = name
        self.relpath = relpath
        self.kind = kind
        self.params = params
        self.body = body
        self.lexical = lexical
        self.declared_pure = declared_pure
        self.declared_sef = declared_sef
        self.local_mask = 0
        self.calls = []
        self.escaping_se = False
        self.macro_calls = 0
        self.final_mask = 0
        self.final_level = "pure"
        self.has_dual_write = False
        self.has_escaping_se = False
        self.naive_local_impure = False
        self.naive_callees = set()
        self.naive_impure = False


def extract_declare_flags(body: list[Any]) -> tuple[bool, bool, list[Any]]:
    """Strip docstring, interactive spec, and (declare ...) metadata from body."""
    idx = 0
    if idx < len(body) and isinstance(body[idx], tuple) and body[idx][0] == TAG_STR:
        idx += 1
    declared_pure = False
    declared_sef = False
    while idx < len(body):
        form = body[idx]
        if isinstance(form, list) and form and isinstance(form[0], str):
            head = form[0]
            if head == "declare":
                for spec in form[1:]:
                    if isinstance(spec, list) and spec and isinstance(spec[0], str):
                        if spec[0] == "pure" and len(spec) > 1 and spec[1] is not None:
                            declared_pure = True
                        elif spec[0] == "side-effect-free" and len(spec) > 1 and spec[1] is not None:
                            declared_sef = True
                idx += 1
                continue
            if head == "interactive":
                idx += 1
                continue
        break
    return declared_pure, declared_sef, body[idx:]


def collect_defs_from_form(
    form: Any,
    relpath: str,
    lexical: bool,
    funcs: list[FuncDef],
    special_vars: set[str],
    macros: set[str],
) -> None:
    if not isinstance(form, list) or not form or not isinstance(form[0], str):
        return
    head = form[0]
    if head in ("defun", "defsubst") and len(form) >= 3 and isinstance(form[1], str):
        name = form[1]
        params = parse_arglist(form[2])
        d_pure, d_sef, body = extract_declare_flags(form[3:])
        funcs.append(
            FuncDef(
                key=f"{relpath}::{name}",
                name=name,
                relpath=relpath,
                kind=head,
                params=params,
                body=body,
                lexical=lexical,
                declared_pure=d_pure,
                declared_sef=d_sef,
            )
        )
    elif head in ("defvar", "defvar-local", "defcustom", "defconst") and len(form) >= 2:
        if isinstance(form[1], str):
            special_vars.add(form[1])
    elif head == "defmacro" and len(form) >= 2 and isinstance(form[1], str):
        macros.add(form[1])
    elif head in ("progn", "eval-and-compile", "eval-when-compile", "with-no-warnings"):
        for sub in form[1:]:
            collect_defs_from_form(sub, relpath, lexical, funcs, special_vars, macros)


def load_corpus(emacs_root: Path) -> tuple[list[FuncDef], set[str], set[str], dict[str, Any]]:
    """Parse all .el files under EMACS_ROOT/lisp/."""
    lisp_dir = emacs_root / "lisp"
    if not lisp_dir.is_dir():
        raise FileNotFoundError(f"Emacs lisp directory not found: {lisp_dir}")

    t0 = time.perf_counter()
    el_files = sorted(lisp_dir.rglob("*.el"))
    funcs: list[FuncDef] = []
    special_vars: set[str] = set()
    macros: set[str] = set()
    total_errors = 0
    total_lines = 0
    lexical_files = 0

    for path in el_files:
        relpath = str(path.relative_to(lisp_dir))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            total_errors += 1
            continue
        total_lines += text.count("\n") + 1
        lex = detect_lexical_cookie(text)
        if lex:
            lexical_files += 1
        forms, errs = parse_elisp(text)
        total_errors += errs
        for form in forms:
            collect_defs_from_form(form, relpath, lex, funcs, special_vars, macros)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    stats = {
        "el_files": len(el_files),
        "lexical_files": lexical_files,
        "legacy_files": len(el_files) - lexical_files,
        "total_lines": total_lines,
        "defun_defsubst_count": len(funcs),
        "declared_special_vars": len(special_vars),
        "defmacro_count": len(macros),
        "parse_errors": total_errors,
        "parse_time_ms": elapsed_ms,
    }
    return funcs, special_vars, macros, stats


# ---------------------------------------------------------------------------
# Baseline A: Naive Binary Purity Analyzer (Meta-Infer Failure Mode)
# ---------------------------------------------------------------------------
def analyze_naive_local(fd: FuncDef, all_func_names: set[str]) -> None:
    """Walk AST without scope localization or local-variable awareness."""
    impure = False
    callees: set[str] = set()

    def walk(node: Any) -> None:
        nonlocal impure
        if isinstance(node, tuple):
            tag, val = node
            if tag == TAG_BQUOTE:
                walk_bquote(val)
            elif tag == TAG_FN and isinstance(val, str):
                if val in NAIVE_IMPURE_PRIMS:
                    impure = True
                elif val in all_func_names:
                    callees.add(val)
            elif tag == TAG_VEC:
                for elt in val:
                    walk(elt)
            return
        if not isinstance(node, list) or not node:
            return
        head = node[0]
        if not isinstance(head, str):
            # Calling a computed expression / lambda
            if isinstance(head, list) and head and head[0] == "lambda":
                for sub in head[2:]:
                    walk(sub)
                for arg in node[1:]:
                    walk(arg)
            else:
                impure = True
            return
        if head in ("quote", "function"):
            if head == "function" and len(node) > 1 and isinstance(node[1], str):
                sym = node[1]
                if sym in NAIVE_IMPURE_PRIMS:
                    impure = True
                elif sym in all_func_names:
                    callees.add(sym)
            return
        if head == "lambda":
            for sub in node[2:]:
                walk(sub)
            return
        if head in ("let", "let*"):
            if len(node) > 1 and isinstance(node[1], list):
                for b in node[1]:
                    if isinstance(b, list) and len(b) > 1:
                        walk(b[1])
            for sub in node[2:]:
                walk(sub)
            return
        if head in ("condition-case", "condition-case-unless-debug"):
            if len(node) > 2:
                walk(node[2])
            for handler in node[3:]:
                if isinstance(handler, list):
                    for sub in handler[1:]:
                        walk(sub)
            return
        if head in ("setq", "setq-local", "setq-default", "psetq"):
            impure = True
            for i in range(1, len(node)):
                if i % 2 == 0:
                    walk(node[i])
            return
        if head in ("save-excursion", "save-match-data", "save-restriction", "with-temp-buffer"):
            # Baseline A has NO scope localization — walks right through!
            for sub in node[1:]:
                walk(sub)
            return
        if head in NAIVE_IMPURE_PRIMS:
            impure = True
        elif head in PURE_SUBRS or head in CONTROL_FORMS:
            pass
        elif head in all_func_names:
            callees.add(head)
        elif head in SUBR_EFFECTS:
            eff = SUBR_EFFECTS[head]
            if eff != 0:
                impure = True
        else:
            # Unmodeled subr/callee marks IMPURE (Meta-Infer conservative rule)
            impure = True
        for arg in node[1:]:
            walk(arg)

    def walk_bquote(node: Any) -> None:
        if isinstance(node, tuple):
            tag, val = node
            if tag in (TAG_UNQUOTE, TAG_SPLICE):
                walk(val)
            elif tag == TAG_VEC:
                for elt in val:
                    walk_bquote(elt)
        elif isinstance(node, list):
            for elt in node:
                walk_bquote(elt)

    for form in fd.body:
        walk(form)

    fd.naive_local_impure = impure
    fd.naive_callees = callees


# ---------------------------------------------------------------------------
# Model B: fLP 7-Level Effect Lattice + Scope Localization Analyzer
# ---------------------------------------------------------------------------
def is_fresh_alloc_expr(expr: Any) -> bool:
    """Return True if expr evaluates to a freshly allocated mutable container or nil."""
    if expr == "nil":
        return True
    if isinstance(expr, tuple) and expr[0] == TAG_QUOTE and expr[1] in ([], "nil"):
        return True
    if isinstance(expr, list):
        if not expr:
            return True
        head = expr[0]
        if head == "quote" and len(expr) == 2 and expr[1] in ([], "nil"):
            return True
        if isinstance(head, str) and head in FRESH_CONSTRUCTORS:
            return True
    return False


def analyze_localized_local(
    fd: FuncDef,
    all_func_names: set[str],
    special_vars: set[str],
    macros: set[str],
    *,
    bug_disable_se_guard: bool = False,
) -> None:
    """Intraprocedural effect extraction with scope localization and local escape tracking."""
    local_mask = 0
    calls: list[tuple[str, int]] = []
    escaping_se = False
    macro_calls = 0

    def record_effect(bitmask: int, scope: int) -> None:
        nonlocal local_mask, escaping_se
        if (scope & S_SAVE_EXCURSION) and (
            bitmask & (B_BUF_WRITE | B_GLOBAL_MUT | B_IO_ANY)
        ):
            escaping_se = True
        local_mask |= discharge_mask(bitmask, scope, bug_disable_se_guard=bug_disable_se_guard)

    def extract_sym(expr: Any) -> str | None:
        if isinstance(expr, str):
            return expr
        if isinstance(expr, tuple) and expr[0] in (TAG_QUOTE, TAG_FN) and isinstance(expr[1], str):
            return expr[1]
        if isinstance(expr, list) and len(expr) == 2 and expr[0] in ("quote", "function"):
            if isinstance(expr[1], str):
                return expr[1]
        return None

    def is_lambda_expr(expr: Any) -> list[Any] | None:
        if isinstance(expr, list) and len(expr) >= 2 and expr[0] == "lambda":
            return expr
        if (
            isinstance(expr, tuple)
            and expr[0] == TAG_FN
            and isinstance(expr[1], list)
            and len(expr[1]) >= 2
            and expr[1][0] == "lambda"
        ):
            return expr[1]
        if (
            isinstance(expr, list)
            and len(expr) == 2
            and expr[0] == "function"
            and isinstance(expr[1], list)
            and len(expr[1]) >= 2
            and expr[1][0] == "lambda"
        ):
            return expr[1]
        return None

    def invoke_target(
        sym: str,
        args: list[Any],
        locals_set: frozenset[str],
        fresh_set: frozenset[str],
        scope: int,
    ) -> None:
        nonlocal macro_calls
        if sym in PURE_SUBRS:
            return
        if sym in HOF_SUBRS:
            fn_idx = HOF_SUBRS[sym]
            if fn_idx < len(args):
                fn_arg = args[fn_idx]
                lam = is_lambda_expr(fn_arg)
                if lam is not None:
                    lam_params = frozenset(parse_arglist(lam[1]))
                    sub_locals = locals_set | lam_params
                    # Parameters shadow fresh names
                    sub_fresh = fresh_set - lam_params
                    for st in lam[2:]:
                        walk(st, sub_locals, sub_fresh, scope)
                else:
                    target = extract_sym(fn_arg)
                    if target is not None:
                        if target in PURE_SUBRS:
                            pass
                        elif target in SUBR_EFFECTS:
                            record_effect(SUBR_EFFECTS[target], scope)
                        elif target in all_func_names:
                            calls.append((target, scope))
                        else:
                            record_effect(B_UNKNOWN, scope)
                    else:
                        record_effect(B_UNKNOWN, scope)
            # In-place sort mutates its sequence unless fresh
            if sym in ("sort", "cl-sort"):
                if args and isinstance(args[0], str) and args[0] in fresh_set:
                    record_effect(B_LOCAL_STATE, scope)
                elif args and is_fresh_alloc_expr(args[0]):
                    record_effect(B_LOCAL_STATE, scope)
                elif args:
                    # Wait: Emacs `sort` is documented destructive, mark local_state if literal/arg?
                    # Be conservative when sequence is not demonstrably fresh.
                    record_effect(B_GLOBAL_MUT, scope)
            return
        if sym in ("puthash", "remhash", "clrhash"):
            # Target hash table is the LAST argument in Elisp puthash/clrhash/remhash
            target_arg = args[-1] if args else None
            if (isinstance(target_arg, str) and target_arg in fresh_set) or is_fresh_alloc_expr(target_arg):
                record_effect(B_LOCAL_STATE, scope)
            else:
                record_effect(B_GLOBAL_MUT, scope)
            return
        if sym in ("setcar", "setcdr", "aset"):
            target_arg = args[0] if args else None
            if isinstance(target_arg, str) and target_arg in fresh_set:
                record_effect(B_LOCAL_STATE, scope)
            elif is_fresh_alloc_expr(target_arg):
                record_effect(B_LOCAL_STATE, scope)
            else:
                record_effect(B_GLOBAL_MUT, scope)
            return
        if sym == "nreverse":
            target_arg = args[0] if args else None
            if (isinstance(target_arg, str) and target_arg in fresh_set) or is_fresh_alloc_expr(target_arg):
                record_effect(B_LOCAL_STATE, scope)
            else:
                record_effect(B_GLOBAL_MUT, scope)
            return
        if sym == "nconc":
            if args and (
                (isinstance(args[0], str) and args[0] in fresh_set)
                or is_fresh_alloc_expr(args[0])
            ):
                record_effect(B_LOCAL_STATE, scope)
            else:
                record_effect(B_GLOBAL_MUT, scope)
            return
        if sym in SUBR_EFFECTS:
            record_effect(SUBR_EFFECTS[sym], scope)
            return
        if sym in all_func_names:
            calls.append((sym, scope))
            return
        if sym in macros:
            macro_calls += 1
            record_effect(B_UNKNOWN, scope)
            return
        record_effect(B_UNKNOWN, scope)

    def walk(
        node: Any,
        locals_set: frozenset[str],
        fresh_set: frozenset[str],
        scope: int,
    ) -> None:
        if isinstance(node, tuple):
            tag, val = node
            if tag == TAG_BQUOTE:
                walk_bquote(val, locals_set, fresh_set, scope)
            elif tag == TAG_VEC:
                for elt in val:
                    walk(elt, locals_set, fresh_set, scope)
            return
        if not isinstance(node, list) or not node:
            return
        head = node[0]
        if not isinstance(head, str):
            lam = is_lambda_expr(head)
            if lam is not None:
                lam_params = frozenset(parse_arglist(lam[1]))
                for arg in node[1:]:
                    walk(arg, locals_set, fresh_set, scope)
                for st in lam[2:]:
                    walk(st, locals_set | lam_params, fresh_set - lam_params, scope)
            else:
                record_effect(B_UNKNOWN, scope)
            return

        # Quotes & function literals carry no immediate effect
        if head in ("quote", "function", "declare", "declare-function"):
            return

        # Anonymous lambda literal (closure creation itself is pure unless invoked)
        if head == "lambda":
            return

        # Scope-localizing wrappers
        if head == "save-excursion":
            new_scope = scope | S_SAVE_EXCURSION
            for sub in node[1:]:
                walk(sub, locals_set, fresh_set, new_scope)
            return
        if head == "save-match-data":
            new_scope = scope | S_SAVE_MATCH_DATA
            for sub in node[1:]:
                walk(sub, locals_set, fresh_set, new_scope)
            return
        if head == "save-restriction":
            new_scope = scope | S_SAVE_RESTRICTION
            for sub in node[1:]:
                walk(sub, locals_set, fresh_set, new_scope)
            return
        if head == "with-temp-buffer":
            # Fresh buffer starts clean (clear any outer S_OTHER_BUFFER flag for this scope)
            new_scope = (scope | S_WITH_TEMP_BUFFER) & ~S_OTHER_BUFFER
            for sub in node[1:]:
                walk(sub, locals_set, fresh_set, new_scope)
            return
        if head == "with-current-buffer":
            if len(node) > 1:
                walk(node[1], locals_set, fresh_set, scope)
            # Switching to an arbitrary buffer inside with-temp-buffer defeats temp-buffer isolation!
            new_scope = scope | S_OTHER_BUFFER if (scope & S_WITH_TEMP_BUFFER) else scope
            for sub in node[2:]:
                walk(sub, locals_set, fresh_set, new_scope)
            return
        if head == "set-buffer":
            for arg in node[1:]:
                walk(arg, locals_set, fresh_set, scope)
            record_effect(B_BUF_POS, scope)
            return

        # Lexical variable bindings (`let` / `let*`)
        if head in ("let", "let*"):
            new_locals = set(locals_set)
            new_fresh = set(fresh_set)
            bindings = node[1] if len(node) > 1 and isinstance(node[1], list) else []
            for b in bindings:
                if isinstance(b, str):
                    var = b
                    init = "nil"
                elif isinstance(b, list) and b and isinstance(b[0], str):
                    var = b[0]
                    init = b[1] if len(b) > 1 else "nil"
                    eval_locals = frozenset(new_locals) if head == "let*" else locals_set
                    eval_fresh = frozenset(new_fresh) if head == "let*" else fresh_set
                    walk(init, eval_locals, eval_fresh, scope)
                else:
                    continue
                if var in special_vars and not fd.lexical:
                    # Dynamically binding a special variable affects callees transiently
                    record_effect(B_LOCAL_STATE, scope)
                new_locals.add(var)
                if is_fresh_alloc_expr(init):
                    new_fresh.add(var)
                else:
                    new_fresh.discard(var)
            fl = frozenset(new_locals)
            ff = frozenset(new_fresh)
            for sub in node[2:]:
                walk(sub, fl, ff, scope)
            return

        # `setq` / `psetq` / `setq-local` / `setq-default`
        if head in ("setq", "psetq"):
            args = node[1:]
            cur_fresh = set(fresh_set)
            for idx in range(0, len(args), 2):
                var = args[idx]
                val = args[idx + 1] if idx + 1 < len(args) else "nil"
                walk(val, locals_set, frozenset(cur_fresh), scope)
                if isinstance(var, str) and var in locals_set and (
                    fd.lexical or var not in special_vars
                ):
                    record_effect(B_LOCAL_STATE, scope)
                    if is_fresh_alloc_expr(val):
                        cur_fresh.add(var)
                    elif isinstance(val, str) and val in cur_fresh:
                        pass
                    else:
                        cur_fresh.discard(var)
                else:
                    record_effect(B_GLOBAL_MUT, scope)
            return
        if head == "setq-local":
            for idx in range(1, len(node), 2):
                if idx + 1 < len(node):
                    walk(node[idx + 1], locals_set, fresh_set, scope)
            record_effect(B_BUF_WRITE, scope)
            return
        if head == "setq-default":
            for idx in range(1, len(node), 2):
                if idx + 1 < len(node):
                    walk(node[idx + 1], locals_set, fresh_set, scope)
            record_effect(B_GLOBAL_MUT, scope)
            return

        # `push` / `pop` macros on local vs global places
        if head == "push":
            if len(node) >= 3:
                walk(node[1], locals_set, fresh_set, scope)
                place = node[2]
                if isinstance(place, str) and place in locals_set and (
                    fd.lexical or place not in special_vars
                ):
                    record_effect(B_LOCAL_STATE, scope)
                else:
                    record_effect(B_GLOBAL_MUT, scope)
            return
        if head == "pop":
            if len(node) >= 2:
                place = node[1]
                if isinstance(place, str) and place in locals_set and (
                    fd.lexical or place not in special_vars
                ):
                    record_effect(B_LOCAL_STATE, scope)
                else:
                    record_effect(B_GLOBAL_MUT, scope)
            return

        # Loop binders (`dolist` / `dotimes` / `cl-dolist` / `cl-dotimes`)
        if head in ("dolist", "dotimes", "cl-dolist", "cl-dotimes"):
            if len(node) >= 2 and isinstance(node[1], list) and node[1]:
                spec = node[1]
                var = spec[0] if isinstance(spec[0], str) else None
                if len(spec) > 1:
                    walk(spec[1], locals_set, fresh_set, scope)
                sub_locals = locals_set | ({var} if var else frozenset())
                sub_fresh = fresh_set - ({var} if var else frozenset())
                if len(spec) > 2:
                    walk(spec[2], sub_locals, sub_fresh, scope)
                for st in node[2:]:
                    walk(st, sub_locals, sub_fresh, scope)
            return

        # `condition-case`
        if head in ("condition-case", "condition-case-unless-debug"):
            var = node[1] if len(node) > 1 and isinstance(node[1], str) else None
            if len(node) > 2:
                walk(node[2], locals_set, fresh_set, scope)
            h_locals = locals_set | ({var} if var and var != "nil" else frozenset())
            for handler in node[3:]:
                if isinstance(handler, list):
                    for sub in handler[1:]:
                        walk(sub, h_locals, fresh_set, scope)
            return

        # `when-let` / `if-let` / `while-let` / `when-let*` / `if-let*` / `and-let*`
        if head in ("when-let", "when-let*", "if-let", "if-let*", "while-let", "and-let*"):
            new_locals = set(locals_set)
            new_fresh = set(fresh_set)
            if len(node) > 1 and isinstance(node[1], list):
                for b in node[1]:
                    if isinstance(b, list) and len(b) >= 2 and isinstance(b[0], str):
                        walk(b[1], frozenset(new_locals), frozenset(new_fresh), scope)
                        new_locals.add(b[0])
                        if is_fresh_alloc_expr(b[1]):
                            new_fresh.add(b[0])
                    elif isinstance(b, list) and len(b) == 1:
                        walk(b[0], frozenset(new_locals), frozenset(new_fresh), scope)
            for sub in node[2:]:
                walk(sub, frozenset(new_locals), frozenset(new_fresh), scope)
            return

        # `setf` / `cl-incf` / `cl-decf`
        if head in ("setf", "cl-incf", "cl-decf"):
            args = node[1:]
            for idx in range(0, len(args), 2):
                place = args[idx]
                if idx + 1 < len(args):
                    walk(args[idx + 1], locals_set, fresh_set, scope)
                if isinstance(place, str) and place in locals_set:
                    record_effect(B_LOCAL_STATE, scope)
                else:
                    record_effect(B_GLOBAL_MUT, scope)
            return

        # `cl-destructuring-bind`
        if head == "cl-destructuring-bind" and len(node) >= 3:
            walk(node[2], locals_set, fresh_set, scope)
            bound = frozenset(_collect_pattern_vars(node[1]))
            for sub in node[3:]:
                walk(sub, locals_set | bound, fresh_set - bound, scope)
            return

        # `pcase`
        if head == "pcase" and len(node) >= 2:
            walk(node[1], locals_set, fresh_set, scope)
            for branch in node[2:]:
                if isinstance(branch, list) and branch:
                    pvars = frozenset(_collect_pcase_vars(branch[0]))
                    for sub in branch[1:]:
                        walk(sub, locals_set | pvars, fresh_set - pvars, scope)
            return

        # `cl-loop` — structural scan for common safe/mutating keywords
        if head == "cl-loop":
            for arg in node[1:]:
                if isinstance(arg, str) and arg in ("with", "for", "as"):
                    continue
                if isinstance(arg, list):
                    walk(arg, locals_set, fresh_set, scope)
            return

        # `with-output-to-string` — captures standard output locally
        if head == "with-output-to-string":
            new_scope = (scope | S_WITH_TEMP_BUFFER) & ~S_OTHER_BUFFER
            for sub in node[1:]:
                walk(sub, locals_set, fresh_set, new_scope)
            record_effect(B_LOCAL_STATE, scope)
            return

        # `with-temp-file` — writes to filesystem explicitly
        if head == "with-temp-file":
            record_effect(B_IO_FS_WRITE, scope)
            new_scope = (scope | S_WITH_TEMP_BUFFER) & ~S_OTHER_BUFFER
            for sub in node[2:]:
                walk(sub, locals_set, fresh_set, new_scope)
            return

        # Generic control forms
        if head in CONTROL_FORMS:
            for arg in node[1:]:
                walk(arg, locals_set, fresh_set, scope)
            return

        # Evaluate arguments first (note: for HOFs we avoid double-counting the lambda body)
        if head in HOF_SUBRS:
            fn_idx = HOF_SUBRS[head]
            for i, arg in enumerate(node[1:]):
                if i == fn_idx:
                    continue
                walk(arg, locals_set, fresh_set, scope)
            invoke_target(head, node[1:], locals_set, fresh_set, scope)
            return

        # Special handling for `funcall` / `apply` when callee is statically known (`#'sym` or `'sym`)
        if head in ("funcall", "apply") and len(node) >= 2:
            target = extract_sym(node[1])
            for arg in node[2:]:
                walk(arg, locals_set, fresh_set, scope)
            if target is not None:
                invoke_target(target, node[2:], locals_set, fresh_set, scope)
            else:
                record_effect(B_UNKNOWN, scope)
            return

        for arg in node[1:]:
            walk(arg, locals_set, fresh_set, scope)
        invoke_target(head, node[1:], locals_set, fresh_set, scope)

    def walk_bquote(
        node: Any,
        locals_set: frozenset[str],
        fresh_set: frozenset[str],
        scope: int,
    ) -> None:
        if isinstance(node, tuple):
            tag, val = node
            if tag in (TAG_UNQUOTE, TAG_SPLICE):
                walk(val, locals_set, fresh_set, scope)
            elif tag == TAG_VEC:
                for elt in val:
                    walk_bquote(elt, locals_set, fresh_set, scope)
        elif isinstance(node, list):
            for elt in node:
                walk_bquote(elt, locals_set, fresh_set, scope)

    init_locals = frozenset(fd.params)
    # Parameters are NOT freshly allocated locally (caller owns them).
    init_fresh: frozenset[str] = frozenset()
    for form in fd.body:
        walk(form, init_locals, init_fresh, 0)

    fd.local_mask = local_mask
    fd.calls = calls
    fd.escaping_se = escaping_se
    fd.macro_calls = macro_calls


def _collect_pattern_vars(pat: Any) -> list[str]:
    out: list[str] = []
    if isinstance(pat, str) and pat not in ("&optional", "&rest", "&aux", "&key", "nil", "t"):
        out.append(pat)
    elif isinstance(pat, list):
        for item in pat:
            out.extend(_collect_pattern_vars(item))
    return out


def _collect_pcase_vars(pat: Any) -> list[str]:
    out: list[str] = []
    if isinstance(pat, tuple):
        tag, val = pat
        if tag == TAG_UNQUOTE and isinstance(val, str):
            out.append(val)
        elif tag == TAG_BQUOTE:
            out.extend(_collect_pcase_vars(val))
    elif isinstance(pat, list):
        for item in pat:
            out.extend(_collect_pcase_vars(item))
    return out


# ---------------------------------------------------------------------------
# Bottom-Up Fixed-Point Propagation (Shared Call Graph)
# ---------------------------------------------------------------------------
def propagate_naive(funcs: list[FuncDef]) -> int:
    by_name: dict[str, list[FuncDef]] = defaultdict(list)
    for fd in funcs:
        by_name[fd.name].append(fd)
        fd.naive_impure = fd.naive_local_impure

    rev_graph: dict[str, list[FuncDef]] = defaultdict(list)
    worklist: deque[FuncDef] = deque()
    in_q: set[int] = set()

    for fd in funcs:
        for callee in fd.naive_callees:
            rev_graph[callee].append(fd)
        if fd.naive_impure:
            worklist.append(fd)
            in_q.add(id(fd))

    iterations = 0
    while worklist:
        cur = worklist.popleft()
        in_q.discard(id(cur))
        iterations += 1
        for caller in rev_graph.get(cur.name, ()):
            if not caller.naive_impure:
                caller.naive_impure = True
                if id(caller) not in in_q:
                    worklist.append(caller)
                    in_q.add(id(caller))
    return iterations


def propagate_localized(
    funcs: list[FuncDef],
    *,
    bug_disable_se_guard: bool = False,
) -> int:
    by_name: dict[str, list[FuncDef]] = defaultdict(list)
    name_mask: dict[str, int] = defaultdict(int)
    rev_graph: dict[str, list[FuncDef]] = defaultdict(list)

    for fd in funcs:
        by_name[fd.name].append(fd)
        fd.final_mask = fd.local_mask
        name_mask[fd.name] |= fd.local_mask

    for fd in funcs:
        seen_callees: set[str] = set()
        for callee, _scope in fd.calls:
            if callee not in seen_callees:
                seen_callees.add(callee)
                rev_graph[callee].append(fd)

    worklist: deque[FuncDef] = deque(funcs)
    in_q: set[int] = {id(fd) for fd in funcs}
    iterations = 0
    max_iters = max(200000, len(funcs) * 30)

    while worklist and iterations < max_iters:
        fd = worklist.popleft()
        in_q.discard(id(fd))
        iterations += 1

        new_mask = fd.local_mask
        esc_se = fd.escaping_se
        for callee, scope in fd.calls:
            cmask = name_mask.get(callee, B_UNKNOWN)
            if (scope & S_SAVE_EXCURSION) and (cmask & (B_BUF_WRITE | B_GLOBAL_MUT | B_IO_ANY)):
                esc_se = True
            new_mask |= discharge_mask(cmask, scope, bug_disable_se_guard=bug_disable_se_guard)

        fd.has_escaping_se = esc_se
        if new_mask != fd.final_mask:
            fd.final_mask = new_mask
            old_name = name_mask[fd.name]
            merged = old_name | new_mask
            if merged != old_name:
                name_mask[fd.name] = merged
                for caller in rev_graph.get(fd.name, ()):
                    cid = id(caller)
                    if cid not in in_q:
                        worklist.append(caller)
                        in_q.add(cid)

    for fd in funcs:
        fd.final_level = effect_level(fd.final_mask)
        fd.has_dual_write = has_dual_write(fd.final_mask)

    return iterations


# ---------------------------------------------------------------------------
# Held-Out Ground-Truth Evaluation (30 Verified Real Functions in emacs/lisp/)
# ---------------------------------------------------------------------------
GROUND_TRUTH_30: list[tuple[str, str, str, bool, str]] = [
    # (relpath, defun_name, expected_level, expected_dual_write, rationale)
    ("subr.el", "ensure-list", "pure", False, "pure conditional list wrap"),
    ("emacs-lisp/subr-x.el", "string-blank-p", "pure", False, "pure string-match-p"),
    ("emacs-lisp/subr-x.el", "string-pad", "pure", False, "pure concat/make-string"),
    ("emacs-lisp/subr-x.el", "string-chop-newline", "pure", False, "pure string-remove-suffix"),
    ("subr.el", "flatten-tree", "local_state_only", False, "let + pop + push + setq + nreverse"),
    ("emacs-lisp/cl-lib.el", "cl-ldiff", "local_state_only", False, "let + push + pop + nreverse"),
    ("emacs-lisp/cl-lib.el", "cl-copy-list", "local_state_only", False, "fresh local res with push/nreverse/setcdr"),
    ("emacs-lisp/subr-x.el", "hash-table-keys", "local_state_only", False, "maphash pushing into local list"),
    ("emacs-lisp/subr-x.el", "hash-table-values", "local_state_only", False, "maphash pushing into local list"),
    ("emacs-lisp/ert-x.el", "ert-filter-string", "local_state_only", False, "with-temp-buffer string transformer"),
    ("ecomplete.el", "ecomplete-highlight-match-line", "local_state_only", False, "with-temp-buffer text-property builder"),
    ("calendar/icalendar-parser.el", "ical:unescape-text-string", "local_state_only", False, "with-temp-buffer string unescaper"),
    ("calendar/icalendar-parser.el", "ical:escape-text-string", "local_state_only", False, "with-temp-buffer string escaper"),
    ("emacs-lisp/smie.el", "smie-bnf--classify", "local_state_only", False, "fresh local hash-table + alist builder"),
    # save-excursion read/position inspectors (non-mutating)
    ("cedet/ede/project-am.el", "project-am-extract-shell-variable", "buffer_read_pos", False, "save-excursion regex buffer reader"),
    ("calc/calc-prog.el", "calc-edit-macro-command-type", "buffer_read_pos", False, "save-excursion line reader"),
    # Real buffer_write editors (including inside save-excursion!)
    ("arc-mode.el", "archive-unmark-all-files", "buffer_write", False, "delete-char + insert inside save-excursion"),
    ("calc/calc-misc.el", "calc-temp-minibuffer-message", "buffer_write", False, "insert inside save-excursion + delete-region"),
    ("abbrev.el", "abbrev--write", "buffer_write", False, "insert + prin1 to current buffer"),
    ("array.el", "array-copy-once-vertically", "buffer_write", False, "delete-region + insert"),
    # Real global_mut / caller-object mutators
    ("subr.el", "delete-dups", "global_mut", False, "destructive setcdr on parameter list"),
    ("allout-widgets.el", "allout-widgets-mode-enable", "global_mut", False, "add-hook global mutation"),
    ("allout.el", "allout-institute-keymap", "global_mut", False, "setq global + fset"),
    ("allout.el", "allout-setup", "global_mut", False, "add-hook / remove-hook"),
    ("calc/calc-keypd.el", "calc-keypad-show-input", "global_mut", False, "buffer_write in save-excursion + global setq"),
    # Real io_fs_proc & dual-write callers
    ("desktop.el", "desktop-claim-lock", "io_fs_proc", False, "write-region lockfile write"),
    ("epg-config.el", "epg-config--make-gpgsm-configuration", "io_fs_proc", False, "call-process inside with-temp-buffer"),
    ("ffap.el", "ffap--gcc-is-clang-p", "io_fs_proc", False, "call-process inside with-temp-buffer"),
    ("arc-mode.el", "archive-rar-exe-summarize", "io_fs_proc", True, "write-region + call-process + delete-file"),
    ("arc-mode.el", "archive-try-jka-compr", "io_fs_proc", True, "write-region + erase-buffer + insert-file-contents + delete-file"),
]


def _prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
    }


def evaluate_ground_truth(funcs: list[FuncDef]) -> dict[str, Any]:
    by_key = {fd.key: fd for fd in funcs}
    rows: list[dict[str, Any]] = []
    missing: list[str] = []

    naive_pur_tp = naive_pur_fp = naive_pur_fn = 0
    loc_pur_tp = loc_pur_fp = loc_pur_fn = 0

    naive_mut_tp = naive_mut_fp = naive_mut_fn = 0
    loc_mut_tp = loc_mut_fp = loc_mut_fn = 0

    exact_level_hits = 0
    dual_write_tp = dual_write_fp = dual_write_fn = 0

    for relpath, name, exp_level, exp_dw, rationale in GROUND_TRUTH_30:
        key = f"{relpath}::{name}"
        fd = by_key.get(key)
        if fd is None:
            missing.append(key)
            continue

        exp_is_pure = exp_level in OBSERVATIONALLY_PURE_LEVELS
        exp_is_mut = exp_level in MUTATING_LEVELS

        naive_is_pure = not fd.naive_impure
        naive_is_mut = fd.naive_impure

        loc_is_pure = fd.final_level in OBSERVATIONALLY_PURE_LEVELS
        loc_is_mut = fd.final_level in MUTATING_LEVELS

        if naive_is_pure and exp_is_pure:
            naive_pur_tp += 1
        elif naive_is_pure and not exp_is_pure:
            naive_pur_fp += 1
        elif not naive_is_pure and exp_is_pure:
            naive_pur_fn += 1

        if loc_is_pure and exp_is_pure:
            loc_pur_tp += 1
        elif loc_is_pure and not exp_is_pure:
            loc_pur_fp += 1
        elif not loc_is_pure and exp_is_pure:
            loc_pur_fn += 1

        if naive_is_mut and exp_is_mut:
            naive_mut_tp += 1
        elif naive_is_mut and not exp_is_mut:
            naive_mut_fp += 1
        elif not naive_is_mut and exp_is_mut:
            naive_mut_fn += 1

        if loc_is_mut and exp_is_mut:
            loc_mut_tp += 1
        elif loc_is_mut and not exp_is_mut:
            loc_mut_fp += 1
        elif not loc_is_mut and exp_is_mut:
            loc_mut_fn += 1

        if fd.final_level == exp_level:
            exact_level_hits += 1

        if fd.has_dual_write and exp_dw:
            dual_write_tp += 1
        elif fd.has_dual_write and not exp_dw:
            dual_write_fp += 1
        elif not fd.has_dual_write and exp_dw:
            dual_write_fn += 1

        rows.append({
            "key": key,
            "expected_level": exp_level,
            "expected_dual_write": exp_dw,
            "naive_pred": "impure" if fd.naive_impure else "pure",
            "localized_pred": fd.final_level,
            "localized_bits": bitmask_names(fd.final_mask),
            "localized_dual_write": fd.has_dual_write,
            "escaping_save_excursion": fd.has_escaping_se,
            "exact_level_match": fd.final_level == exp_level,
            "purity_match": loc_is_pure == exp_is_pure,
            "mutation_match": loc_is_mut == exp_is_mut,
            "rationale": rationale,
        })

    found = len(rows)
    return {
        "total_labeled": len(GROUND_TRUTH_30),
        "found_in_corpus": found,
        "missing": missing,
        "exact_7_level_accuracy": round(exact_level_hits / found, 4) if found else 0.0,
        "purity_detection": {
            "naive_a": _prf(naive_pur_tp, naive_pur_fp, naive_pur_fn),
            "localized_b": _prf(loc_pur_tp, loc_pur_fp, loc_pur_fn),
        },
        "mutation_detection": {
            "naive_a": _prf(naive_mut_tp, naive_mut_fp, naive_mut_fn),
            "localized_b": _prf(loc_mut_tp, loc_mut_fp, loc_mut_fn),
        },
        "dual_write_detection": _prf(dual_write_tp, dual_write_fp, dual_write_fn),
        "details": rows,
    }


# ---------------------------------------------------------------------------
# Mandatory Synthetic Negative-Control Traps (--planted-bad)
# ---------------------------------------------------------------------------
PLANTED_TRAPS: list[tuple[str, str, str, bool, bool]] = [
    # (name, elisp_source, expected_level, expected_dual_write, expected_escaping_se)
    (
        "flp-planted-se-write",
        '(defun flp-planted-se-write (s) (save-excursion (goto-char (point-min)) (insert s)))',
        "buffer_write",
        False,
        True,
    ),
    (
        "flp-planted-se-global",
        "(defun flp-planted-se-global () (save-excursion (goto-char (point-min)) (add-hook 'find-file-hook #'ignore)))",
        "global_mut",
        False,
        True,
    ),
    (
        "flp-planted-dual-write",
        '(defun flp-planted-dual-write (file) (write-region "payload" nil file) (call-process "true" nil nil nil))',
        "io_fs_proc",
        True,
        False,
    ),
    (
        "flp-planted-wtb-escape",
        "(defun flp-planted-wtb-escape (buf s) (with-temp-buffer (with-current-buffer buf (insert s))))",
        "buffer_write",
        False,
        False,
    ),
]


def run_planted_traps(
    special_vars: set[str],
    macros: set[str],
    *,
    bug_disable_se_guard: bool = False,
    bug_disable_dual_write: bool = False,
) -> dict[str, Any]:
    trap_funcs: list[FuncDef] = []
    for name, src, _exp_lvl, _exp_dw, _exp_se in PLANTED_TRAPS:
        forms, _ = parse_elisp(src)
        for form in forms:
            collect_defs_from_form(form, "<planted>", True, trap_funcs, set(), set())

    trap_names = {fd.name for fd in trap_funcs}
    for fd in trap_funcs:
        analyze_localized_local(
            fd,
            trap_names,
            special_vars,
            macros,
            bug_disable_se_guard=bug_disable_se_guard,
        )
    propagate_localized(trap_funcs, bug_disable_se_guard=bug_disable_se_guard)
    if bug_disable_dual_write:
        for fd in trap_funcs:
            fd.has_dual_write = False

    by_name = {fd.name: fd for fd in trap_funcs}
    results: list[dict[str, Any]] = []
    all_caught = True
    for name, _src, exp_lvl, exp_dw, exp_se in PLANTED_TRAPS:
        fd = by_name[name]
        ok_lvl = fd.final_level == exp_lvl
        ok_dw = fd.has_dual_write == exp_dw
        ok_se = fd.has_escaping_se == exp_se
        caught = ok_lvl and ok_dw and ok_se
        if not caught:
            all_caught = False
        results.append({
            "name": name,
            "expected_level": exp_lvl,
            "actual_level": fd.final_level,
            "expected_dual_write": exp_dw,
            "actual_dual_write": fd.has_dual_write,
            "expected_escaping_se": exp_se,
            "actual_escaping_se": fd.has_escaping_se,
            "bits": bitmask_names(fd.final_mask),
            "caught": caught,
        })

    return {
        "all_caught": all_caught,
        "caught_count": sum(1 for r in results if r["caught"]),
        "total_traps": len(results),
        "bug_disable_se_guard": bug_disable_se_guard,
        "bug_disable_dual_write": bug_disable_dual_write,
        "traps": results,
    }


# ---------------------------------------------------------------------------
# Verdict Computation (Strictly Derived From Measured Data)
# ---------------------------------------------------------------------------
def compute_verdict(
    naive_pure_pct: float,
    loc_dist_pct: dict[str, float],
    gt: dict[str, Any],
    traps: dict[str, Any],
) -> tuple[str, list[str]]:
    reasons: list[str] = []
    obs_pure_pct = loc_dist_pct["pure"] + loc_dist_pct["local_state_only"]
    non_mut_pct = obs_pure_pct + loc_dist_pct["buffer_read_pos"]
    loc_prec = gt["purity_detection"]["localized_b"]["precision"]
    loc_rec = gt["purity_detection"]["localized_b"]["recall"]

    if not traps["all_caught"]:
        reasons.append(
            f"Negative-control traps missed ({traps['caught_count']}/{traps['total_traps']})."
        )
        return "REFUTED", reasons
    if loc_prec < 0.75:
        reasons.append(f"Held-out purity precision too low: {loc_prec:.4f} < 0.75.")
        return "REFUTED", reasons
    if obs_pure_pct <= naive_pure_pct + 2.0:
        reasons.append(
            f"Localization failed to lift observationally pure share ({obs_pure_pct:.2f}% vs naive {naive_pure_pct:.2f}%)."
        )
        return "REFUTED", reasons

    if (
        loc_prec >= 0.90
        and obs_pure_pct >= 15.0
        and non_mut_pct >= naive_pure_pct + 10.0
    ):
        reasons.append(
            f"Held-out purity precision {loc_prec:.4f} >= 0.90 (recall {loc_rec:.4f}); "
            f"obs-pure {obs_pure_pct:.2f}% (non-mutating {non_mut_pct:.2f}%) vs naive {naive_pure_pct:.2f}%; "
            f"{traps['caught_count']}/{traps['total_traps']} planted traps caught."
        )
        return "CONFIRMED", reasons

    reasons.append(
        f"Precision {loc_prec:.4f}, recall {loc_rec:.4f}, obs-pure {obs_pure_pct:.2f}% "
        f"(non-mutating {non_mut_pct:.2f}%) vs naive {naive_pure_pct:.2f}%; "
        f"unknown_dynamic ceiling {loc_dist_pct['unknown_dynamic']:.2f}%."
    )
    return "CONSTRAINED", reasons


# ---------------------------------------------------------------------------
# Main Entrypoint
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="H02: fLSP Effect Lattice & Scope Localization PoC")
    parser.add_argument(
        "--emacs-root",
        default=os.environ.get("EMACS_ROOT", "/home/veschin/work/bloodmacs/emacs"),
        help="Path to GNU Emacs source root (containing lisp/)",
    )
    parser.add_argument("--out", default="", help="Optional path to write JSON report")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Disable save-excursion non-discharge & dual-write detection to verify detector fails non-zero",
    )
    args = parser.parse_args()

    emacs_root = Path(args.emacs_root)
    t_total = time.perf_counter()

    funcs, special_vars, macros, corpus_stats = load_corpus(emacs_root)
    all_func_names = {fd.name for fd in funcs}

    # --- Baseline A: Naive Binary Purity ---
    t_a = time.perf_counter()
    for fd in funcs:
        analyze_naive_local(fd, all_func_names)
    naive_iters = propagate_naive(funcs)
    naive_ms = round((time.perf_counter() - t_a) * 1000.0, 2)

    naive_pure = sum(1 for fd in funcs if not fd.naive_impure)
    naive_impure = len(funcs) - naive_pure
    n_funcs = len(funcs) or 1
    naive_pure_pct = round(100.0 * naive_pure / n_funcs, 2)
    naive_impure_pct = round(100.0 * naive_impure / n_funcs, 2)

    # --- Model B: Localized 7-Level Effect Lattice ---
    t_b = time.perf_counter()
    bug_se = args.planted_bad
    bug_dw = args.planted_bad
    for fd in funcs:
        analyze_localized_local(
            fd,
            all_func_names,
            special_vars,
            macros,
            bug_disable_se_guard=bug_se,
        )
    loc_iters = propagate_localized(funcs, bug_disable_se_guard=bug_se)
    if bug_dw:
        for fd in funcs:
            fd.has_dual_write = False
    loc_ms = round((time.perf_counter() - t_b) * 1000.0, 2)

    dist_counts = Counter(fd.final_level for fd in funcs)
    loc_dist_counts = {lvl: dist_counts.get(lvl, 0) for lvl in LATTICE_LEVELS}
    loc_dist_pct = {lvl: round(100.0 * loc_dist_counts[lvl] / n_funcs, 2) for lvl in LATTICE_LEVELS}

    obs_pure_count = loc_dist_counts["pure"] + loc_dist_counts["local_state_only"]
    read_only_count = obs_pure_count + loc_dist_counts["buffer_read_pos"]
    dual_write_count = sum(1 for fd in funcs if fd.has_dual_write)
    escaping_se_count = sum(1 for fd in funcs if fd.has_escaping_se)
    declared_pure_count = sum(1 for fd in funcs if fd.declared_pure or fd.declared_sef)
    declared_pure_confirmed = sum(
        1
        for fd in funcs
        if (fd.declared_pure or fd.declared_sef) and fd.final_level in OBSERVATIONALLY_PURE_LEVELS
    )

    # --- Held-Out 30-Function Evaluation ---
    gt = evaluate_ground_truth(funcs)

    # --- Planted Negative-Control Traps ---
    traps = run_planted_traps(
        special_vars,
        macros,
        bug_disable_se_guard=bug_se,
        bug_disable_dual_write=bug_dw,
    )

    verdict, verdict_reasons = compute_verdict(naive_pure_pct, loc_dist_pct, gt, traps)
    total_ms = round((time.perf_counter() - t_total) * 1000.0, 2)

    report: dict[str, Any] = {
        "hypothesis": "H02",
        "title": "Curated C-Subr Effect Lattice + Scope Localization vs. Naive Binary Purity",
        "emacs_root": str(emacs_root),
        "planted_bad_mode": args.planted_bad,
        "corpus": corpus_stats,
        "timings_ms": {
            "parse": corpus_stats["parse_time_ms"],
            "baseline_a": naive_ms,
            "model_b": loc_ms,
            "total": total_ms,
        },
        "baseline_a_naive": {
            "pure_count": naive_pure,
            "pure_pct": naive_pure_pct,
            "impure_count": naive_impure,
            "impure_pct": naive_impure_pct,
            "propagation_iterations": naive_iters,
        },
        "model_b_localized": {
            "distribution_counts": loc_dist_counts,
            "distribution_pct": loc_dist_pct,
            "obs_pure_count": obs_pure_count,
            "obs_pure_pct": round(100.0 * obs_pure_count / n_funcs, 2),
            "read_only_total_count": read_only_count,
            "read_only_total_pct": round(100.0 * read_only_count / n_funcs, 2),
            "dual_write_count": dual_write_count,
            "escaping_save_excursion_count": escaping_se_count,
            "declared_pure_or_sef_count": declared_pure_count,
            "declared_pure_confirmed_count": declared_pure_confirmed,
            "propagation_iterations": loc_iters,
            "curated_pure_subrs": len(PURE_SUBRS),
            "curated_effect_subrs": len(SUBR_EFFECTS),
            "curated_hof_subrs": len(HOF_SUBRS),
        },
        "lift_vs_naive": {
            "obs_pure_delta_pct": round(100.0 * obs_pure_count / n_funcs - naive_pure_pct, 2),
            "read_only_delta_pct": round(100.0 * read_only_count / n_funcs - naive_pure_pct, 2),
        },
        "held_out_ground_truth_30": gt,
        "negative_control_traps": traps,
        "verdict": verdict,
        "verdict_reasons": verdict_reasons,
    }

    payload = json.dumps(report, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")

    print(
        f"[H02] verdict={verdict} | files={corpus_stats['el_files']} "
        f"defuns={len(funcs)} | naive_pure={naive_pure_pct}% | "
        f"obs_pure={report['model_b_localized']['obs_pure_pct']}% | "
        f"read_only={report['model_b_localized']['read_only_total_pct']}% | "
        f"unknown={loc_dist_pct['unknown_dynamic']}% | "
        f"gt_prec={gt['purity_detection']['localized_b']['precision']} "
        f"gt_rec={gt['purity_detection']['localized_b']['recall']} | "
        f"traps={traps['caught_count']}/{traps['total_traps']} | "
        f"total_ms={total_ms}"
    )

    if args.planted_bad:
        # Must fail non-zero because the intentionally broken detector misses traps.
        return 1 if not traps["all_caught"] else 2
    return 0 if traps["all_caught"] else 1


if __name__ == "__main__":
    sys.exit(main())
