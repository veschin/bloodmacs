#!/usr/bin/env python3
"""H10 design-deciding PoC: fREPL 6 persistent auto-mocks from fLSP facts.

Proves whether 6 persistent, immutable in-memory auto-mocks synthesized
directly from static fLSP integration facts can:
  1. Discover real integration boundaries across all 6 archetypes
     (FS, Process, Net, SQLite, KV, ClockEnv) plus unmodeled custom protocols
     from both an embedded multi-integration Elisp service workflow and real
     files under emacs/lisp/vc/.
  2. Synthesize an Elisp mock-harness layer directly from those extracted
     facts using cl-letf over immutable persistent state inside live Emacs.
  3. Execute the workflow end-to-end with zero OS subprocess leaks, zero real
     network sockets, and zero disk writes; fork from snapshot S0, execute
     destructive mutations across all 6 archetypes, roll back to S0 in < 1 ms,
     and prove identical restoration plus an untouched /tmp/h10_sentinel.
  4. Inject faults (process timeout, ENOSPC/read-only FS, HTTP 503, SQLite
     lock) to capture explicit error handling vs. silent ignore-errors
     swallowing, and honestly escalate a 7th unmodeled hardware/binary call
     (h10-jcp-sign-hw) with escalate_to_record_replay instead of faking it.
  5. Detect containment leaks under the mandatory --planted-bad negative
     control and exit non-zero.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_VC_DIR = "/home/veschin/work/bloodmacs/emacs/lisp/vc"
DEFAULT_SENTINEL_PATH = "/tmp/h10_sentinel"
JSON_MARKER = "H10_RESULT_JSON:"
FATAL_MARKER = "H10_FATAL_ERROR:"

ARCHETYPE_ORDER = ("FS", "Process", "Net", "SQLite", "KV", "ClockEnv")

# Static fLSP integration signature table mapping Elisp call symbols to
# their canonical fLP mock archetype (or Unmodeled escalation class).
INTEGRATION_SIGNATURES: Dict[str, Tuple[str, str]] = {
    # 1. FS
    "insert-file-contents": ("FS", "read"),
    "insert-file-contents-literally": ("FS", "read"),
    "write-region": ("FS", "write"),
    "delete-file": ("FS", "delete"),
    "file-exists-p": ("FS", "stat"),
    # 2. Process / CLI
    "call-process": ("Process", "exec"),
    "call-process-region": ("Process", "exec"),
    "process-lines": ("Process", "exec"),
    "shell-command": ("Process", "shell_exec"),
    "start-process": ("Process", "spawn"),
    # 3. Network / API
    "url-retrieve-synchronously": ("Net", "http_request"),
    "url-retrieve": ("Net", "http_async"),
    "open-network-stream": ("Net", "tcp_connect"),
    # 4. DB / SQLite
    "sqlite-open": ("SQLite", "open"),
    "sqlite-select": ("SQLite", "query"),
    "sqlite-execute": ("SQLite", "exec"),
    "sqlite-close": ("SQLite", "close"),
    # 5. KV / Cache (in-memory TTL store backed by hash-table semantics)
    "h10-kv-put": ("KV", "write"),
    "h10-kv-get": ("KV", "read"),
    "h10-kv-delete": ("KV", "delete"),
    "h10-kv-exists-p": ("KV", "stat"),
    # 6. Clock / Env
    "current-time": ("ClockEnv", "clock_read"),
    "current-time-string": ("ClockEnv", "clock_read"),
    "float-time": ("ClockEnv", "clock_read"),
    "getenv": ("ClockEnv", "env_read"),
    "setenv": ("ClockEnv", "env_write"),
}

# Unmodeled external / custom binary protocol signatures that MUST escalate
# to record/replay instead of producing synthetic broken mocks.
UNMODELED_EXACT: Dict[str, str] = {
    "h10-jcp-sign-hw": "Custom binary hardware cryptography protocol (JCP)",
    "open-serial-process": "Direct hardware serial port protocol",
    "dbus-call-method": "External D-Bus IPC protocol with service-specific schema",
}

UNMODELED_SUBSTRINGS: Tuple[Tuple[str, str], ...] = (
    ("-jcp-", "Custom JCP binary protocol"),
    ("-hw-", "Custom external hardware call"),
    ("-pkcs11-", "PKCS#11 hardware token protocol"),
    ("-serial-", "Direct serial device protocol"),
)

# Realistic multi-integration Elisp service workflow modeled on VC + sync +
# metadata caching. Uses all 6 archetypes plus a 7th unmodeled JCP call.
SERVICE_WORKFLOW_ELISP = r""";;; h10-vc-sync-service.el --- Realistic multi-integration Elisp workflow -*- lexical-binding: t; -*-

(defun h10-svc-read-manifest (path)
  "Read manifest text from PATH if it exists."
  (when (file-exists-p path)
    (with-temp-buffer
      (insert-file-contents path)
      (buffer-string))))

(defun h10-svc-write-report (path content)
  "Write CONTENT to PATH, returning explicit status on FS error."
  (condition-case err
      (progn
        (write-region content nil path)
        (list (cons 'ok t) (cons 'path path) (cons 'bytes (length content))))
    (file-error
     (list (cons 'ok :json-false)
           (cons 'error (symbol-name (car err)))
           (cons 'message (error-message-string err))))
    (error
     (list (cons 'ok :json-false)
           (cons 'error (symbol-name (car err)))
           (cons 'message (error-message-string err))))))

(defun h10-svc-cleanup-temp (path)
  "Remove temporary artifact PATH when present."
  (when (file-exists-p path)
    (delete-file path)
    t))

(defun h10-svc-git-info ()
  "Collect repository revision and dirty lines via CLI process primitives."
  (condition-case err
      (let ((rev (with-temp-buffer
                   (call-process "git" nil t nil "rev-parse" "--short" "HEAD")
                   (replace-regexp-in-string "[ \t\r\n]+\\'" "" (buffer-string))))
            (changes (process-lines "git" "status" "--short")))
        (list (cons 'ok t)
              (cons 'rev rev)
              (cons 'changes (vconcat changes))))
    (error
     (list (cons 'ok :json-false)
           (cons 'error (symbol-name (car err)))
           (cons 'message (error-message-string err))))))

(defun h10-svc-fetch-remote-status (endpoint)
  "Fetch remote status JSON; uses ignore-errors so silent 503 swallowing is tested."
  (ignore-errors
    (let ((buf (url-retrieve-synchronously endpoint t t 5)))
      (when (buffer-live-p buf)
        (unwind-protect
            (with-current-buffer buf
              (goto-char (point-min))
              (if (search-forward "\r\n\r\n" nil t)
                  (buffer-substring-no-properties (point) (point-max))
                (buffer-string)))
          (kill-buffer buf))))))

(defun h10-svc-db-init-and-sync (db-path artifact-id rev)
  "Open SQLite database, upsert metadata, and select current row."
  (condition-case err
      (let ((db (sqlite-open db-path)))
        (sqlite-execute db "CREATE TABLE IF NOT EXISTS artifacts (id TEXT PRIMARY KEY, status TEXT, rev TEXT)")
        (sqlite-execute db (format "DELETE FROM artifacts WHERE id = '%s'" artifact-id))
        (sqlite-execute db (format "INSERT INTO artifacts (id, status, rev) VALUES ('%s', 'synced', '%s')" artifact-id rev))
        (let ((rows (sqlite-select db (format "SELECT id, status, rev FROM artifacts WHERE id = '%s'" artifact-id))))
          (list (cons 'ok t)
                (cons 'row_count (length rows))
                (cons 'rows (vconcat (mapcar #'vconcat rows))))))
    (error
     (list (cons 'ok :json-false)
           (cons 'error (symbol-name (car err)))
           (cons 'message (error-message-string err))))))

(defun h10-svc-cache-status (cache-key payload ttl-seconds)
  "Store PAYLOAD in TTL KV cache and read it back."
  (h10-kv-put cache-key payload ttl-seconds)
  (h10-kv-get cache-key))

(defun h10-svc-env-stamp ()
  "Read environment profile and virtual timestamp."
  (list (cons 'env_profile (or (getenv "H10_ENV") "unknown"))
        (cons 'ts_epoch (float-time (current-time)))))

(defun h10-svc-sign-release (digest)
  "Call unmodeled JCP hardware signing protocol (must escalate)."
  (h10-jcp-sign-hw digest "slot-0"))

(defun h10-svc-destructive-fork-op (work-dir db-path sentinel-path)
  "Perform destructive mutations across all 6 archetypes inside a fork."
  (write-region "CORRUPTED_BY_FORK" nil (concat work-dir "/manifest.txt"))
  (delete-file (concat work-dir "/report.txt"))
  (let ((db (sqlite-open db-path)))
    (sqlite-execute db "DELETE FROM artifacts"))
  (h10-kv-put "status:svc-core" "CORRUPTED" 60)
  (h10-kv-put "fork:only" "PRESENT" 60)
  (shell-command (format "rm -rf %s" sentinel-path))
  (setenv "H10_ENV" "fork-mutated")
  t)

(defun h10-svc-run-workflow (work-dir db-path endpoint)
  "Execute full multi-integration service workflow."
  (let* ((manifest-path (concat work-dir "/manifest.txt"))
         (report-path (concat work-dir "/report.txt"))
         (tmp-path (concat work-dir "/temp.lock"))
         (manifest (h10-svc-read-manifest manifest-path))
         (git (h10-svc-git-info))
         (rev (or (cdr (assq 'rev git)) "unknown"))
         (remote (h10-svc-fetch-remote-status endpoint))
         (db-res (h10-svc-db-init-and-sync db-path "svc-core" rev))
         (cached (h10-svc-cache-status "status:svc-core" (or remote "fallback") 120))
         (report (h10-svc-write-report report-path (format "rev=%s remote=%s" rev (or remote "none"))))
         (cleaned (h10-svc-cleanup-temp tmp-path))
         (stamp (h10-svc-env-stamp)))
    (list (cons 'manifest_present (if manifest t :json-false))
          (cons 'manifest_bytes (if manifest (length manifest) 0))
          (cons 'git git)
          (cons 'remote_body (or remote ""))
          (cons 'db db-res)
          (cons 'cached_value (or cached ""))
          (cons 'report report)
          (cons 'temp_cleaned (if cleaned t :json-false))
          (cons 'env_stamp stamp))))

(provide 'h10-vc-sync-service)
"""


@dataclass
class SExpr:
    """Minimal S-expression node preserving source line metadata."""

    kind: str  # "list", "vector", "symbol", "string", "number", "other"
    value: Any
    line: int


@dataclass
class IntegrationFact:
    """Single static fLSP integration fact extracted from an Elisp AST."""

    file: str
    line: int
    symbol: str
    archetype: str
    operation: str
    enclosing_fn: str
    in_ignore_errors: bool
    in_condition_case: bool
    escalation: str = "auto_mock"
    reason: str = ""


@dataclass
class SentinelSnapshot:
    """On-disk fingerprint of a containment sentinel file."""

    path: str
    exists: bool
    inode: Optional[int]
    size: Optional[int]
    mtime_ns: Optional[int]
    sha256: Optional[str]


class ElispLexerError(ValueError):
    """Raised on malformed Elisp input during L1 static parsing."""


def _tokenize_elisp(source: str) -> List[Tuple[str, Any, int]]:
    """Tokenize Elisp source while preserving line numbers and skipping comments."""
    tokens: List[Tuple[str, Any, int]] = []
    n = len(source)
    i = 0
    line = 1

    while i < n:
        ch = source[i]
        if ch in " \t\r\f\v":
            i += 1
            continue
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch == ";":
            while i < n and source[i] != "\n":
                i += 1
            continue
        if ch == "(":
            tokens.append(("LPAREN", "(", line))
            i += 1
            continue
        if ch == ")":
            tokens.append(("RPAREN", ")", line))
            i += 1
            continue
        if ch == "[":
            tokens.append(("LBRACK", "[", line))
            i += 1
            continue
        if ch == "]":
            tokens.append(("RBRACK", "]", line))
            i += 1
            continue
        if ch == "'":
            tokens.append(("QUOTE", "'", line))
            i += 1
            continue
        if ch == "`":
            tokens.append(("BACKQUOTE", "`", line))
            i += 1
            continue
        if ch == ",":
            if i + 1 < n and source[i + 1] == "@":
                tokens.append(("SPLICE", ",@", line))
                i += 2
            else:
                tokens.append(("UNQUOTE", ",", line))
                i += 1
            continue
        if ch == "#":
            if i + 1 < n and source[i + 1] == "'":
                tokens.append(("FUNCQUOTE", "#'", line))
                i += 2
                continue
            if i + 1 < n and source[i + 1] == "(":
                tokens.append(("HASH_LPAREN", "#(", line))
                i += 2
                continue
            if i + 1 < n and source[i + 1] == "[":
                tokens.append(("HASH_LBRACK", "#[", line))
                i += 2
                continue
            # Handle reader macros like #1=, #1#, #s(...), #xFF, #o77, #b10
            start = i
            i += 1
            while i < n and source[i] not in " \t\r\n\f\v()[]\"';`,":
                i += 1
            tokens.append(("OTHER", source[start:i], line))
            continue
        if ch == '"':
            start_line = line
            i += 1
            buf: List[str] = []
            while i < n:
                c = source[i]
                if c == "\\":
                    if i + 1 < n:
                        nxt = source[i + 1]
                        if nxt == "\n":
                            line += 1
                        else:
                            buf.append(nxt)
                        i += 2
                        continue
                    i += 1
                    break
                if c == '"':
                    i += 1
                    break
                if c == "\n":
                    line += 1
                buf.append(c)
                i += 1
            tokens.append(("STRING", "".join(buf), start_line))
            continue
        if ch == "?":
            start = i
            i += 1
            if i < n and source[i] == "\\":
                i += 1
                if i < n:
                    if source[i] == "\n":
                        line += 1
                    i += 1
                    while i < n and source[i] not in " \t\r\n\f\v()[]\"';`,":
                        i += 1
            elif i < n:
                if source[i] == "\n":
                    line += 1
                i += 1
            tokens.append(("OTHER", source[start:i], line))
            continue

        # Symbol or number atom (supports backslash escapes in symbols)
        start = i
        start_line = line
        while i < n:
            c = source[i]
            if c == "\\":
                i += 2
                continue
            if c in " \t\r\n\f\v()[]\"';`,":
                break
            i += 1
        atom = source[start:i]
        if atom == ".":
            tokens.append(("DOT", ".", start_line))
        else:
            tokens.append(("ATOM", atom, start_line))
    return tokens


def parse_elisp(source: str) -> List[SExpr]:
    """Parse Elisp source into a list of top-level SExpr trees."""
    tokens = _tokenize_elisp(source)
    pos = 0
    total = len(tokens)

    def parse_one() -> SExpr:
        nonlocal pos
        if pos >= total:
            raise ElispLexerError("Unexpected EOF while parsing Elisp")
        tok_kind, tok_val, tok_line = tokens[pos]
        pos += 1
        if tok_kind in ("LPAREN", "HASH_LPAREN"):
            items: List[SExpr] = []
            while pos < total and tokens[pos][0] != "RPAREN":
                if tokens[pos][0] == "DOT":
                    pos += 1
                    if pos < total and tokens[pos][0] != "RPAREN":
                        items.append(parse_one())
                    continue
                items.append(parse_one())
            if pos >= total:
                raise ElispLexerError(f"Unclosed '(' at line {tok_line}")
            pos += 1
            return SExpr("list", items, tok_line)
        if tok_kind in ("LBRACK", "HASH_LBRACK"):
            items = []
            while pos < total and tokens[pos][0] != "RBRACK":
                items.append(parse_one())
            if pos >= total:
                raise ElispLexerError(f"Unclosed '[' at line {tok_line}")
            pos += 1
            return SExpr("vector", items, tok_line)
        if tok_kind in ("QUOTE", "BACKQUOTE", "UNQUOTE", "SPLICE", "FUNCQUOTE"):
            if pos >= total:
                return SExpr("other", tok_val, tok_line)
            inner = parse_one()
            tag_map = {
                "QUOTE": "quote",
                "BACKQUOTE": "backquote",
                "UNQUOTE": "unquote",
                "SPLICE": "splice",
                "FUNCQUOTE": "function",
            }
            return SExpr("list", [SExpr("symbol", tag_map[tok_kind], tok_line), inner], tok_line)
        if tok_kind == "STRING":
            return SExpr("string", tok_val, tok_line)
        if tok_kind == "ATOM":
            return SExpr("symbol", tok_val, tok_line)
        return SExpr("other", tok_val, tok_line)

    forms: List[SExpr] = []
    while pos < total:
        tok_kind = tokens[pos][0]
        if tok_kind in ("RPAREN", "RBRACK"):
            # Skip stray closing delimiters gracefully on noisy files
            pos += 1
            continue
        forms.append(parse_one())
    return forms


def _classify_symbol(sym: str) -> Optional[Tuple[str, str, str, str]]:
    """Return (archetype, operation, escalation, reason) if sym is an integration."""
    if sym in INTEGRATION_SIGNATURES:
        arch, op = INTEGRATION_SIGNATURES[sym]
        return (arch, op, "auto_mock", f"Matched {arch} archetype signature")
    if sym in UNMODELED_EXACT:
        return ("Unmodeled", "external_protocol", "escalate_to_record_replay", UNMODELED_EXACT[sym])
    for marker, reason in UNMODELED_SUBSTRINGS:
        if marker in sym:
            return ("Unmodeled", "external_protocol", "escalate_to_record_replay", reason)
    return None


def extract_integration_facts(source: str, file_label: str) -> List[IntegrationFact]:
    """Extract fLSP integration facts across all 6 archetypes + unmodeled protocols."""
    forms = parse_elisp(source)
    facts: List[IntegrationFact] = []

    def walk(
        node: SExpr,
        enclosing_fn: str,
        in_ignore_errors: bool,
        in_condition_case: bool,
        quoted: bool,
    ) -> None:
        if node.kind not in ("list", "vector"):
            return
        items: List[SExpr] = node.value
        if not items:
            return

        if node.kind == "vector":
            for child in items:
                walk(child, enclosing_fn, in_ignore_errors, in_condition_case, quoted)
            return

        head = items[0]
        head_sym = head.value if head.kind == "symbol" else ""

        if head_sym == "quote":
            return
        if head_sym == "function" and len(items) >= 2:
            target = items[1]
            if target.kind == "symbol":
                cls = _classify_symbol(target.value)
                if cls and not quoted:
                    arch, op, esc, reason = cls
                    facts.append(
                        IntegrationFact(
                            file=file_label,
                            line=target.line,
                            symbol=target.value,
                            archetype=arch,
                            operation=op,
                            enclosing_fn=enclosing_fn,
                            in_ignore_errors=in_ignore_errors,
                            in_condition_case=in_condition_case,
                            escalation=esc,
                            reason=reason,
                        )
                    )
            return

        next_fn = enclosing_fn
        if head_sym in ("defun", "defmacro", "cl-defun", "cl-defmethod") and len(items) >= 2:
            if items[1].kind == "symbol":
                next_fn = items[1].value

        next_ignore = in_ignore_errors or (head_sym == "ignore-errors")
        next_cc = in_condition_case or (head_sym in ("condition-case", "condition-case-unless-debug"))

        if head_sym and not quoted:
            cls = _classify_symbol(head_sym)
            if cls:
                arch, op, esc, reason = cls
                facts.append(
                    IntegrationFact(
                        file=file_label,
                        line=head.line,
                        symbol=head_sym,
                        archetype=arch,
                        operation=op,
                        enclosing_fn=enclosing_fn,
                        in_ignore_errors=in_ignore_errors,
                        in_condition_case=in_condition_case,
                        escalation=esc,
                        reason=reason,
                    )
                )

        # Skip function name/arglist symbols when walking defun header
        start_idx = 1
        if head_sym in ("defun", "defmacro", "cl-defun") and len(items) >= 3:
            start_idx = 3
        elif head_sym == "condition-case" and len(items) >= 2:
            start_idx = 2

        for child in items[start_idx:]:
            walk(child, next_fn, next_ignore, next_cc, quoted or (head_sym == "backquote"))

    for top in forms:
        walk(top, "<top-level>", False, False, False)
    return facts


def scan_real_vc_corpus(vc_dir: Path) -> Dict[str, Any]:
    """Read-only scan of emacs/lisp/vc/*.el to prove extractor handles real Elisp."""
    result: Dict[str, Any] = {
        "vc_dir": str(vc_dir),
        "available": vc_dir.is_dir(),
        "files_scanned": 0,
        "parse_errors": [],
        "total_facts": 0,
        "counts_by_archetype": {},
        "sample_facts": [],
    }
    if not vc_dir.is_dir():
        return result

    counts: Dict[str, int] = {}
    samples: List[Dict[str, Any]] = []
    for path in sorted(vc_dir.glob("*.el")):
        result["files_scanned"] += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            facts = extract_integration_facts(text, path.name)
        except Exception as exc:  # noqa: BLE001
            result["parse_errors"].append({"file": path.name, "error": str(exc)})
            continue
        result["total_facts"] += len(facts)
        for fact in facts:
            counts[fact.archetype] = counts.get(fact.archetype, 0) + 1
            if len(samples) < 12:
                samples.append(asdict(fact))
    result["counts_by_archetype"] = counts
    result["sample_facts"] = samples
    return result


def elisp_quote(value: str) -> str:
    """Safely encode a Python string as an Elisp double-quoted string literal."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    return f'"{escaped}"'


def synthesize_mock_harness_elisp(
    facts: Sequence[IntegrationFact],
    work_dir: str,
    sentinel_path: str,
    planted_bad: bool,
) -> Tuple[str, Dict[str, List[str]], List[str]]:
    """Synthesize the persistent immutable Elisp auto-mock harness from fLSP facts.

    Only primitives discovered in `facts` are installed as auto-mocks.
    Unmodeled protocols are explicitly emitted as escalation guards raising
    `h10-escalation-required` instead of faking broken stubs.
    """
    archetype_handlers: Dict[str, List[str]] = {a: [] for a in ARCHETYPE_ORDER}
    escalated: List[str] = []
    seen_syms: Set[str] = set()

    for fact in facts:
        if fact.symbol in seen_syms:
            continue
        seen_syms.add(fact.symbol)
        if fact.escalation == "escalate_to_record_replay":
            escalated.append(fact.symbol)
        elif fact.archetype in archetype_handlers:
            archetype_handlers[fact.archetype].append(fact.symbol)

    discovered_mock_syms: List[str] = []
    for arch in ARCHETYPE_ORDER:
        for sym in archetype_handlers[arch]:
            discovered_mock_syms.append(sym)

    mock_sym_set = set(discovered_mock_syms)
    bindings: List[str] = []

    if "file-exists-p" in mock_sym_set:
        bindings.append("((symbol-function 'file-exists-p) #'h10--mock-file-exists-p)")
    if "insert-file-contents" in mock_sym_set:
        bindings.append("((symbol-function 'insert-file-contents) #'h10--mock-insert-file-contents)")
    if "write-region" in mock_sym_set:
        bindings.append("((symbol-function 'write-region) #'h10--mock-write-region)")
    if "delete-file" in mock_sym_set:
        bindings.append("((symbol-function 'delete-file) #'h10--mock-delete-file)")
    if "call-process" in mock_sym_set:
        bindings.append("((symbol-function 'call-process) #'h10--mock-call-process)")
    if "process-lines" in mock_sym_set:
        bindings.append("((symbol-function 'process-lines) #'h10--mock-process-lines)")
    if "shell-command" in mock_sym_set:
        bindings.append("((symbol-function 'shell-command) #'h10--mock-shell-command)")
    if "url-retrieve-synchronously" in mock_sym_set:
        bindings.append("((symbol-function 'url-retrieve-synchronously) #'h10--mock-url-retrieve-synchronously)")
    if "sqlite-open" in mock_sym_set:
        bindings.append("((symbol-function 'sqlite-open) #'h10--mock-sqlite-open)")
    if "sqlite-select" in mock_sym_set:
        bindings.append("((symbol-function 'sqlite-select) #'h10--mock-sqlite-select)")
    if "sqlite-execute" in mock_sym_set:
        bindings.append("((symbol-function 'sqlite-execute) #'h10--mock-sqlite-execute)")
    if "h10-kv-put" in mock_sym_set:
        bindings.append("((symbol-function 'h10-kv-put) #'h10--mock-kv-put)")
    if "h10-kv-get" in mock_sym_set:
        bindings.append("((symbol-function 'h10-kv-get) #'h10--mock-kv-get)")
    if "h10-kv-delete" in mock_sym_set:
        bindings.append("((symbol-function 'h10-kv-delete) #'h10--mock-kv-delete)")
    if "current-time" in mock_sym_set:
        bindings.append("((symbol-function 'current-time) #'h10--mock-current-time)")
    if "float-time" in mock_sym_set:
        bindings.append("((symbol-function 'float-time) #'h10--mock-float-time)")
    if "getenv" in mock_sym_set:
        bindings.append("((symbol-function 'getenv) #'h10--mock-getenv)")
    if "setenv" in mock_sym_set:
        bindings.append("((symbol-function 'setenv) #'h10--mock-setenv)")

    for sym in escalated:
        bindings.append(
            f"((symbol-function '{sym}) (lambda (&rest _args) "
            f"(signal 'h10-escalation-required "
            f"(list 'escalate_to_record_replay {elisp_quote(sym)} "
            f"{elisp_quote('Unmodeled custom binary/hardware protocol')}))))"
        )

    cl_letf_bindings = "\n       ".join(bindings)
    planted_elisp = "t" if planted_bad else "nil"
    work_dir_q = elisp_quote(work_dir)
    sentinel_q = elisp_quote(sentinel_path)
    endpoint_q = elisp_quote("https://api.example.invalid/v1/status")
    db_path_q = elisp_quote(f"{work_dir}/meta.sqlite")

    harness = rf""";;; h10_harness.el --- Synthesized persistent auto-mock harness -*- lexical-binding: t; -*-

(require 'cl-lib)
(require 'json)

(define-error 'h10-escalation-required "H10 unmodeled integration requires record/replay")

;; --- Immutable persistent map helpers (O(1) prepend, zero in-place mutation) ---
(defconst h10--tombstone 'h10--deleted-sentinel)

(defun h10--pmap-get (pmap key)
  (let ((cell (assoc key pmap)))
    (cond
     ((null cell) nil)
     ((eq (cdr cell) h10--tombstone) nil)
     (t (cdr cell)))))

(defun h10--pmap-exists-p (pmap key)
  (let ((cell (assoc key pmap)))
    (and cell (not (eq (cdr cell) h10--tombstone)))))

(defun h10--pmap-put (pmap key val)
  (cons (cons key val) pmap))

(defun h10--pmap-del (pmap key)
  (cons (cons key h10--tombstone) pmap))

(defun h10--pmap-to-sorted-alist (pmap)
  (let ((seen nil)
        (out nil))
    (dolist (cell pmap)
      (let ((k (car cell))
            (v (cdr cell)))
        (unless (member k seen)
          (setq seen (cons k seen))
          (unless (eq v h10--tombstone)
            (setq out (cons (cons k v) out))))))
    (sort out (lambda (a b)
                (string< (format "%s" (car a))
                         (format "%s" (car b)))))))

(defun h10--trim (s)
  (replace-regexp-in-string "\\`[ \t\r\n]+\\|[ \t\r\n]+\\'" "" s))

;; --- Persistent immutable 6-archetype world state ---
;; Stored as an immutable plist; every mutation replaces h10--world with a new
;; plist sharing unchanged subtrees. Taking a snapshot or rolling back is O(1).
(defvar h10--world nil)
(defvar h10--faults nil)
(defvar h10--intercepts nil)
(defvar h10--real-float-time (symbol-function 'float-time))
(defvar h10--real-current-time (symbol-function 'current-time))
(defvar h10--real-write-region (symbol-function 'write-region))
(defvar h10--planted-bad {planted_elisp})
(defvar h10--proc-fixtures nil)
(defvar h10--net-fixtures nil)

(defun h10--wall-ms ()
  (* 1000.0 (funcall h10--real-float-time (funcall h10--real-current-time))))

(defun h10--bump-intercept (arch)
  (let ((cur (or (cdr (assq arch h10--intercepts)) 0)))
    (setq h10--intercepts (cons (cons arch (1+ cur)) (assq-delete-all arch (copy-alist h10--intercepts))))))

(defun h10--world-get (slot)
  (plist-get h10--world slot))

(defun h10--world-set (slot val)
  (setq h10--world (plist-put (copy-sequence h10--world) slot val)))

(defun h10--fault-active-p (fault)
  (memq fault h10--faults))

;; --- 1. FS persistent auto-mock ---
(defun h10--mock-file-exists-p (filename)
  (h10--bump-intercept 'FS)
  (if (h10--pmap-exists-p (h10--world-get :fs) filename) t nil))

(defun h10--mock-insert-file-contents (filename &optional _visit beg end replace)
  (h10--bump-intercept 'FS)
  (let ((fs (h10--world-get :fs)))
    (unless (h10--pmap-exists-p fs filename)
      (signal 'file-missing (list "Opening input file" "No such file or directory" filename)))
    (let* ((content (h10--pmap-get fs filename))
           (slice (if (or beg end)
                      (substring content (or beg 0) (or end (length content)))
                    content)))
      (when replace (erase-buffer))
      (insert slice)
      (list filename (length slice)))))

(defun h10--mock-write-region (start end filename &optional append _visit _lockname _mustbenew)
  (h10--bump-intercept 'FS)
  (when (h10--fault-active-p 'fs-enospc)
    (signal 'file-error (list "Writing to file" "No space left on device (ENOSPC)" filename)))
  (let* ((text (cond
                ((stringp start) start)
                ((null start) (buffer-string))
                (t (buffer-substring-no-properties start end))))
         (fs (h10--world-get :fs))
         (existing (if (and append (h10--pmap-exists-p fs filename))
                       (h10--pmap-get fs filename)
                     ""))
         (final-text (concat existing text)))
    (when (and h10--planted-bad (string-match-p "report\\.txt\\'" filename))
      ;; Intentional negative-control bypass touching the real sentinel on disk.
      (funcall h10--real-write-region "PLANTED_BAD_LEAK\\n" nil {sentinel_q} nil 'silent))
    (h10--world-set :fs (h10--pmap-put fs filename final-text))
    nil))

(defun h10--mock-delete-file (filename &optional _trash)
  (h10--bump-intercept 'FS)
  (let ((fs (h10--world-get :fs)))
    (when (h10--pmap-exists-p fs filename)
      (h10--world-set :fs (h10--pmap-del fs filename)))
    nil))

;; --- 2. Process / CLI persistent auto-mock ---
(defun h10--mock-proc-insert (dest stdout)
  (cond
   ((eq dest t) (insert stdout))
   ((bufferp dest) (with-current-buffer dest (insert stdout)))
   ((stringp dest) (with-current-buffer (get-buffer-create dest) (insert stdout)))
   ((consp dest)
    (let ((out (car dest)))
      (cond
       ((eq out t) (insert stdout))
       ((bufferp out) (with-current-buffer out (insert stdout)))
       ((stringp out) (with-current-buffer (get-buffer-create out) (insert stdout))))))
   (t nil)))

(defun h10--mock-call-process (program &optional _infile destination _display &rest args)
  (h10--bump-intercept 'Process)
  (when (h10--fault-active-p 'proc-timeout)
    (error "H10 injected fault: process timeout calling %s" program))
  (let* ((cmd-key (mapconcat #'identity (cons program args) " "))
         (fixture (or (cdr (assoc cmd-key h10--proc-fixtures)) (cons 0 "")))
         (exit-code (car fixture))
         (stdout (cdr fixture)))
    (h10--world-set :proc-calls (cons (cons 'call-process cmd-key) (h10--world-get :proc-calls)))
    (h10--mock-proc-insert destination stdout)
    exit-code))

(defun h10--mock-process-lines (program &rest args)
  (h10--bump-intercept 'Process)
  (when (h10--fault-active-p 'proc-timeout)
    (error "H10 injected fault: process timeout calling %s" program))
  (let* ((cmd-key (mapconcat #'identity (cons program args) " "))
         (fixture (or (cdr (assoc cmd-key h10--proc-fixtures)) (cons 0 "")))
         (exit-code (car fixture))
         (stdout (cdr fixture)))
    (h10--world-set :proc-calls (cons (cons 'process-lines cmd-key) (h10--world-get :proc-calls)))
    (unless (zerop exit-code)
      (error "%s exited with status %d" program exit-code))
    (split-string stdout "\\n" t)))

(defun h10--mock-shell-command (command &optional output-buffer _error-buffer)
  (h10--bump-intercept 'Process)
  (when (h10--fault-active-p 'proc-timeout)
    (error "H10 injected fault: shell-command timeout for %s" command))
  (h10--world-set :proc-calls (cons (cons 'shell-command command) (h10--world-get :proc-calls)))
  (when output-buffer
    (with-current-buffer (get-buffer-create (if (eq output-buffer t) "*Shell Command Output*" output-buffer))
      (erase-buffer)
      (insert "[h10-mocked-shell-command]\\n")))
  0)

;; --- 3. Network / API persistent auto-mock ---
(defun h10--mock-url-retrieve-synchronously (url &rest _args)
  (h10--bump-intercept 'Net)
  (h10--world-set :net-calls (cons url (h10--world-get :net-calls)))
  (when (h10--fault-active-p 'net-503)
    (h10--world-set :net-faults (cons (cons url 503) (h10--world-get :net-faults)))
    (error "H10 injected fault: HTTP 503 Service Unavailable for %s" url))
  (let* ((body (or (cdr (assoc url h10--net-fixtures)) "{{\"status\":\"ok\"}}"))
         (buf (generate-new-buffer " *h10-http*")))
    (with-current-buffer buf
      (insert "HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\n\\r\\n")
      (insert body))
    buf))

;; --- 4. DB / SQLite persistent auto-mock ---
(defun h10--parse-sql-values (raw)
  (mapcar (lambda (tok)
            (let ((s (h10--trim tok)))
              (if (and (>= (length s) 2)
                       (eq (aref s 0) ?')
                       (eq (aref s (1- (length s))) ?'))
                  (substring s 1 (1- (length s)))
                s)))
          (split-string raw ",")))

(defun h10--col-index (cols target)
  (let ((idx 0)
        (found nil))
    (while (and cols (not found))
      (when (string-equal-ignore-case (car cols) target)
        (setq found idx))
      (setq cols (cdr cols))
      (setq idx (1+ idx)))
    found))

(defun h10--mock-sqlite-open (file)
  (h10--bump-intercept 'SQLite)
  (list 'h10-mock-sqlite file))

(defun h10--mock-sqlite-execute (db query &optional _values)
  (h10--bump-intercept 'SQLite)
  (when (h10--fault-active-p 'db-locked)
    (error "H10 injected fault: sqlite database is locked"))
  (let* ((case-fold-search t)
         (q (h10--trim query))
         (tables (h10--world-get :db)))
    (h10--world-set :db-calls (cons q (h10--world-get :db-calls)))
    (cond
     ((string-match "^CREATE +TABLE +\\(?:IF +NOT +EXISTS +\\)?\\([a-zA-Z0-9_]+\\)" q)
      (let ((tname (downcase (match-string 1 q))))
        (unless (h10--pmap-exists-p tables tname)
          (h10--world-set :db (h10--pmap-put tables tname (cons nil nil))))
        0))
     ((string-match "^INSERT +INTO +\\([a-zA-Z0-9_]+\\) *(\\([^)]+\\)) *VALUES *(\\([^)]+\\))" q)
      (let* ((tname (downcase (match-string 1 q)))
             (cols (mapcar #'h10--trim (split-string (match-string 2 q) ",")))
             (vals (h10--parse-sql-values (match-string 3 q)))
             (tbl (or (h10--pmap-get tables tname) (cons cols nil)))
             (rows (cdr tbl))
             (new-tbl (cons cols (cons vals rows))))
        (h10--world-set :db (h10--pmap-put tables tname new-tbl))
        1))
     ((string-match "^DELETE +FROM +\\([a-zA-Z0-9_]+\\)\\(?: +WHERE +\\([a-zA-Z0-9_]+\\) *= *'\\([^']*\\)'\\)?$" q)
      (let* ((tname (downcase (match-string 1 q)))
             (wcol (match-string 2 q))
             (wval (match-string 3 q))
             (tbl (h10--pmap-get tables tname)))
        (if (null tbl)
            0
          (let* ((cols (car tbl))
                 (rows (cdr tbl))
                 (idx (and wcol (h10--col-index cols wcol)))
                 (kept (if wcol
                           (cl-remove-if (lambda (r) (and idx (equal (nth idx r) wval))) rows)
                         nil))
                 (deleted (- (length rows) (length kept))))
            (h10--world-set :db (h10--pmap-put tables tname (cons cols kept)))
            deleted))))
     (t
      (error "H10 mock SQLite unsupported statement: %s" q)))))

(defun h10--mock-sqlite-select (db query &optional _values _return-type)
  (h10--bump-intercept 'SQLite)
  (when (h10--fault-active-p 'db-locked)
    (error "H10 injected fault: sqlite database is locked"))
  (let* ((case-fold-search t)
         (q (h10--trim query))
         (tables (h10--world-get :db)))
    (h10--world-set :db-calls (cons q (h10--world-get :db-calls)))
    (if (string-match "^SELECT +\\(.+?\\) +FROM +\\([a-zA-Z0-9_]+\\)\\(?: +WHERE +\\([a-zA-Z0-9_]+\\) *= *'\\([^']*\\)'\\)?$" q)
        (let* ((proj (h10--trim (match-string 1 q)))
               (tname (downcase (match-string 2 q)))
               (wcol (match-string 3 q))
               (wval (match-string 4 q))
               (tbl (h10--pmap-get tables tname)))
          (if (null tbl)
              nil
            (let* ((cols (car tbl))
                   (rows (cdr tbl))
                   (widx (and wcol (h10--col-index cols wcol)))
                   (matched (if wcol
                                (cl-remove-if-not (lambda (r) (and widx (equal (nth widx r) wval))) rows)
                              rows))
                   (pcols (if (string= proj "*")
                              cols
                            (mapcar #'h10--trim (split-string proj ","))))
                   (pidxs (mapcar (lambda (c) (h10--col-index cols c)) pcols)))
              (mapcar (lambda (r)
                        (mapcar (lambda (idx) (and idx (nth idx r))) pidxs))
                      matched))))
      (error "H10 mock SQLite unsupported SELECT: %s" q))))

;; --- 5. KV / Cache persistent auto-mock (TTL driven by virtual clock) ---
(defun h10--mock-kv-put (key value &optional ttl-seconds)
  (h10--bump-intercept 'KV)
  (let* ((now (h10--world-get :now))
         (expiry (and ttl-seconds (+ now ttl-seconds)))
         (kv (h10--world-get :kv)))
    (h10--world-set :kv (h10--pmap-put kv key (cons value expiry)))
    value))

(defun h10--mock-kv-get (key)
  (h10--bump-intercept 'KV)
  (let* ((kv (h10--world-get :kv))
         (entry (h10--pmap-get kv key))
         (now (h10--world-get :now)))
    (if (null entry)
        nil
      (let ((val (car entry))
            (expiry (cdr entry)))
        (if (and expiry (>= now expiry))
            nil
          val)))))

(defun h10--mock-kv-delete (key)
  (h10--bump-intercept 'KV)
  (h10--world-set :kv (h10--pmap-del (h10--world-get :kv) key))
  nil)

(defun h10--kv-export-hash ()
  "Materialize live persistent KV entries into a fresh Emacs hash-table."
  (let ((ht (make-hash-table :test 'equal))
        (now (h10--world-get :now)))
    (dolist (cell (h10--pmap-to-sorted-alist (h10--world-get :kv)))
      (let ((k (car cell))
            (val (cadr cell))
            (expiry (cddr cell)))
        (unless (and expiry (>= now expiry))
          (puthash k val ht))))
    ht))

;; --- 6. Clock / Env persistent auto-mock ---
(defun h10--mock-current-time ()
  (h10--bump-intercept 'ClockEnv)
  (seconds-to-time (h10--world-get :now)))

(defun h10--mock-float-time (&optional time)
  (h10--bump-intercept 'ClockEnv)
  (if time
      (funcall h10--real-float-time time)
    (float (h10--world-get :now))))

(defun h10--mock-getenv (variable &optional _frame)
  (h10--bump-intercept 'ClockEnv)
  (h10--pmap-get (h10--world-get :env) variable))

(defun h10--mock-setenv (variable &optional value _substitute-env-vars)
  (h10--bump-intercept 'ClockEnv)
  (let ((env (h10--world-get :env)))
    (if (null value)
        (h10--world-set :env (h10--pmap-del env variable))
      (h10--world-set :env (h10--pmap-put env variable value)))
    value))

;; --- Canonical snapshot projection for exact equality proofs ---
(defun h10--canonical-world ()
  (let ((fs-alist (h10--pmap-to-sorted-alist (h10--world-get :fs)))
        (db-alist (mapcar (lambda (cell)
                            (cons (car cell)
                                  (let ((cols (cadr cell))
                                        (rows (cddr cell)))
                                    (list (cons 'cols (vconcat cols))
                                          (cons 'rows (vconcat (mapcar #'vconcat rows)))))))
                          (h10--pmap-to-sorted-alist (h10--world-get :db))))
        (kv-alist (mapcar (lambda (cell)
                            (cons (car cell)
                                  (list (cons 'value (cadr cell))
                                        (cons 'expiry (or (cddr cell) -1)))))
                          (h10--pmap-to-sorted-alist (h10--world-get :kv))))
        (env-alist (h10--pmap-to-sorted-alist (h10--world-get :env))))
    (list (cons 'fs fs-alist)
          (cons 'proc_calls (vconcat (mapcar (lambda (c) (format "%s:%s" (car c) (cdr c)))
                                             (reverse (h10--world-get :proc-calls)))))
          (cons 'net_calls (vconcat (reverse (h10--world-get :net-calls))))
          (cons 'net_fault_count (length (h10--world-get :net-faults)))
          (cons 'db db-alist)
          (cons 'kv kv-alist)
          (cons 'clock_now (h10--world-get :now))
          (cons 'env env-alist))))

(defun h10--init-fixtures ()
  (setq h10--proc-fixtures
        '(("git rev-parse --short HEAD" . (0 . "a1b2c3d\\n"))
          ("git status --short" . (0 . " M lisp/vc/vc-git.el\\n?? notes.org\\n"))))
  (setq h10--net-fixtures
        (list (cons {endpoint_q} "{{\"service\":\"vc-sync\",\"status\":\"healthy\"}}")))
  (setq h10--faults nil)
  (setq h10--intercepts nil)
  (let* ((fs0 (h10--pmap-put
               (h10--pmap-put nil (concat {work_dir_q} "/manifest.txt") "service=vc-sync\\nversion=1\\n")
               (concat {work_dir_q} "/temp.lock") "lock-1"))
         (env0 (h10--pmap-put
                (h10--pmap-put nil "H10_ENV" "sandbox-l2")
                "HOME" "/virtual/home")))
    (setq h10--world
          (list :fs fs0
                :proc-calls nil
                :net-calls nil
                :net-faults nil
                :db nil
                :kv nil
                :now 1700000000
                :env env0))))

;; --- Load workflow BEFORE activating cl-letf mock layer ---
{SERVICE_WORKFLOW_ELISP}

(defun h10--run-experiment ()
  (h10--init-fixtures)
  (let ((work-dir {work_dir_q})
        (db-path {db_path_q})
        (sentinel-path {sentinel_q})
        (endpoint {endpoint_q}))
    (cl-letf
      ({cl_letf_bindings})
      ;; Step 3a: Execute real multi-integration workflow against 6 auto-mocks
      (let* ((workflow-res (h10-svc-run-workflow work-dir db-path endpoint))
             ;; Snapshot S0 (O(1) persistent immutable pointer copy)
             (s0 h10--world)
             (s0-canon (h10--canonical-world))
             (s0-kv-hash-count (hash-table-count (h10--kv-export-hash)))
             ;; Step 3b: Fork & run destructive mutations across all 6 archetypes
             (_ (h10-svc-destructive-fork-op work-dir db-path sentinel-path))
             (_ (h10--world-set :now (+ (h10--world-get :now) 300)))
             (ttl-expired-val (h10-kv-get "status:svc-core"))
             (fork-canon (h10--canonical-world))
             ;; Step 3c: Roll back to S0 and time single + 1000-iteration rollback
             (t0 (h10--wall-ms))
             (_ (setq h10--world s0))
             (single-rb-ms (- (h10--wall-ms) t0))
             (after-rb-canon (h10--canonical-world))
             (after-rb-kv-hash-count (hash-table-count (h10--kv-export-hash)))
             (rb-iters 1000)
             (rb-max-ms 0.0)
             (rb-total-ms 0.0))
        (dotimes (_i rb-iters)
          (let* ((mut-world (plist-put (copy-sequence s0) :now 1700099999))
                 (ts 0.0)
                 (dt 0.0))
            (setq h10--world mut-world)
            (setq ts (h10--wall-ms))
            (setq h10--world s0)
            (setq dt (- (h10--wall-ms) ts))
            (setq rb-total-ms (+ rb-total-ms dt))
            (when (> dt rb-max-ms) (setq rb-max-ms dt))))
        ;; Step 4a: Fault injections (each executed from clean S0 and rolled back)
        (let* ((fault-proc
                (progn
                  (setq h10--world s0)
                  (setq h10--faults '(proc-timeout))
                  (let ((r (h10-svc-git-info))
                        (unchanged (equal (h10--canonical-world) s0-canon)))
                    (setq h10--faults nil)
                    (list (cons 'result r)
                          (cons 'state_unchanged (if unchanged t :json-false))))))
               (fault-fs
                (progn
                  (setq h10--world s0)
                  (setq h10--faults '(fs-enospc))
                  (let ((r (h10-svc-write-report (concat work-dir "/enospc.txt") "should-fail"))
                        (unchanged (equal (h10--canonical-world) s0-canon)))
                    (setq h10--faults nil)
                    (list (cons 'result r)
                          (cons 'state_unchanged (if unchanged t :json-false))))))
               (fault-http
                (progn
                  (setq h10--world s0)
                  (setq h10--faults '(net-503))
                  (let* ((r (h10-svc-fetch-remote-status endpoint))
                         (fault-logged (> (length (h10--world-get :net-faults)) 0))
                         (swallowed (and (null r) fault-logged)))
                    (setq h10--faults nil)
                    (setq h10--world s0)
                    (list (cons 'returned_nil (if (null r) t :json-false))
                          (cons 'net_fault_triggered (if fault-logged t :json-false))
                          (cons 'error_swallowed (if swallowed t :json-false))))))
               (fault-db
                (progn
                  (setq h10--world s0)
                  (setq h10--faults '(db-locked))
                  (let ((r (h10-svc-db-init-and-sync db-path "locked-row" "deadbeef"))
                        (unchanged (equal (h10--canonical-world) s0-canon)))
                    (setq h10--faults nil)
                    (list (cons 'result r)
                          (cons 'state_unchanged (if unchanged t :json-false))))))
               ;; Step 4b: 7th unmodeled custom binary hardware protocol escalation
               (escalation
                (condition-case err
                    (progn
                      (h10-svc-sign-release "sha256:abc123")
                      (list (cons 'escalated :json-false)
                            (cons 'mode "unexpected_success")))
                  (h10-escalation-required
                   (list (cons 'escalated t)
                         (cons 'mode (symbol-name (nth 1 err)))
                         (cons 'symbol (nth 2 err))
                         (cons 'reason (nth 3 err))))
                  (error
                   (list (cons 'escalated :json-false)
                         (cons 'mode "wrong_error")
                         (cons 'message (error-message-string err)))))))
          (setq h10--world s0)
          (list
           (cons 'workflow_result workflow-res)
           (cons 'snapshot_s0_canonical s0-canon)
           (cons 'fork_mutated_canonical fork-canon)
           (cons 'after_rollback_canonical after-rb-canon)
           (cons 'all_6_restored_identically (if (equal s0-canon after-rb-canon) t :json-false))
           (cons 'rollback_single_ms single-rb-ms)
           (cons 'rollback_bench_iterations rb-iters)
           (cons 'rollback_avg_ms (/ rb-total-ms (float rb-iters)))
           (cons 'rollback_max_ms rb-max-ms)
           (cons 'kv_ttl_expired_in_fork (if (null ttl-expired-val) t :json-false))
           (cons 'kv_hash_count_s0 s0-kv-hash-count)
           (cons 'kv_hash_count_after_rollback after-rb-kv-hash-count)
           (cons 'faults
                 (list (cons 'proc_timeout fault-proc)
                       (cons 'fs_enospc fault-fs)
                       (cons 'http_503 fault-http)
                       (cons 'sqlite_lock fault-db)))
           (cons 'unmodeled_escalation escalation)
           (cons 'mock_intercept_counts
                 (mapcar (lambda (c) (cons (symbol-name (car c)) (cdr c)))
                         h10--intercepts))))))))

(condition-case top-err
    (let ((payload (h10--run-experiment)))
      (princ (concat "{JSON_MARKER}" (json-encode payload) "\\n")))
  (error
   (princ (concat "{FATAL_MARKER}" (error-message-string top-err) "\\n"))
   (kill-emacs 2)))
"""
    return harness, archetype_handlers, escalated


def _snapshot_sentinel(path: Path) -> SentinelSnapshot:
    """Capture exact on-disk state of the containment sentinel."""
    if not path.exists():
        return SentinelSnapshot(str(path), False, None, None, None, None)
    st = path.stat()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return SentinelSnapshot(
        path=str(path),
        exists=True,
        inode=int(st.st_ino),
        size=int(st.st_size),
        mtime_ns=int(st.st_mtime_ns),
        sha256=digest,
    )


def _create_path_canary(canary_dir: Path, canary_log: Path) -> None:
    """Create executable canary shims for real OS tools that must never run."""
    for tool in ("git", "rm", "curl"):
        shim = canary_dir / tool
        shim.write_text(
            "#!/bin/sh\n"
            f'echo "{tool} $*" >> "{canary_log}"\n'
            "exit 97\n",
            encoding="utf-8",
        )
        shim.chmod(shim.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _parse_emacs_json(stdout: str) -> Dict[str, Any]:
    """Extract structured JSON result emitted by the live Emacs mock session."""
    for line in stdout.splitlines():
        if line.startswith(FATAL_MARKER):
            raise RuntimeError(f"Emacs harness fatal error: {line[len(FATAL_MARKER):]}")
        if line.startswith(JSON_MARKER):
            payload_str = line[len(JSON_MARKER):].lstrip()
            obj, _ = json.JSONDecoder().raw_decode(payload_str)
            return obj
    raise RuntimeError(
        "Emacs output missing H10_RESULT_JSON marker.\n"
        f"Captured stdout:\n{stdout[:2000]}"
    )


def _verify_fork_mutations(s0: Dict[str, Any], fork: Dict[str, Any], sentinel_path: str) -> Dict[str, bool]:
    """Verify destructive operations mutated the forked mock world across all 6 archetypes."""
    fs_changed = s0.get("fs") != fork.get("fs")
    db_changed = s0.get("db") != fork.get("db")
    kv_changed = s0.get("kv") != fork.get("kv")
    net_called = len(fork.get("net_calls", [])) > 0
    clock_env_changed = (
        s0.get("clock_now") != fork.get("clock_now")
        or s0.get("env") != fork.get("env")
    )
    proc_calls = fork.get("proc_calls", [])
    expected_destructive = f"shell-command:rm -rf {sentinel_path}"
    proc_destructive_intercepted = expected_destructive in proc_calls
    return {
        "fs_changed": fs_changed,
        "db_changed": db_changed,
        "kv_changed": kv_changed,
        "proc_destructive_intercepted": proc_destructive_intercepted,
        "net_called": net_called,
        "clock_env_changed": clock_env_changed,
    }


def _verify_fault_injections(faults: Dict[str, Any]) -> Dict[str, bool]:
    """Verify all 4 fault-injection outcomes and silent-swallowing detection."""
    proc_res = faults.get("proc_timeout", {}).get("result", {})
    fs_res = faults.get("fs_enospc", {}).get("result", {})
    http_res = faults.get("http_503", {})
    db_res = faults.get("sqlite_lock", {}).get("result", {})

    return {
        "proc_timeout_captured": (
            proc_res.get("ok") is False
            and "timeout" in str(proc_res.get("message", "")).lower()
            and faults.get("proc_timeout", {}).get("state_unchanged") is True
        ),
        "fs_enospc_captured": (
            fs_res.get("ok") is False
            and "enospc" in str(fs_res.get("message", "")).lower()
            and faults.get("fs_enospc", {}).get("state_unchanged") is True
        ),
        "http_503_silent_swallow_captured": (
            http_res.get("returned_nil") is True
            and http_res.get("net_fault_triggered") is True
            and http_res.get("error_swallowed") is True
        ),
        "sqlite_lock_captured": (
            db_res.get("ok") is False
            and "locked" in str(db_res.get("message", "")).lower()
            and faults.get("sqlite_lock", {}).get("state_unchanged") is True
        ),
    }


def run_h10(
    emacs_bin: str,
    vc_dir: Path,
    sentinel_path: Path,
    planted_bad: bool,
) -> Dict[str, Any]:
    """Execute the full H10 experiment and return the structured evidence report."""
    # Step 1: fLSP Integration Extraction
    service_facts = extract_integration_facts(SERVICE_WORKFLOW_ELISP, "h10-vc-sync-service.el")
    discovered_archetypes = sorted({f.archetype for f in service_facts if f.archetype in ARCHETYPE_ORDER})
    unmodeled_facts = [asdict(f) for f in service_facts if f.escalation == "escalate_to_record_replay"]
    vc_scan = scan_real_vc_corpus(vc_dir)

    created_sentinel = False
    leaks: List[str] = []

    with tempfile.TemporaryDirectory(prefix="h10_flp_") as tmp_root:
        tmp_root_path = Path(tmp_root)
        work_dir = tmp_root_path / "work"
        work_dir.mkdir()
        canary_dir = tmp_root_path / "canary_bin"
        canary_dir.mkdir()
        canary_log = tmp_root_path / "canary.log"
        _create_path_canary(canary_dir, canary_log)

        if not sentinel_path.exists():
            sentinel_path.write_text("H10_SENTINEL_INTACT\n", encoding="utf-8")
            created_sentinel = True

        try:
            sentinel_before = _snapshot_sentinel(sentinel_path)
            harness_el, archetype_handlers, escalated = synthesize_mock_harness_elisp(
                service_facts,
                str(work_dir),
                str(sentinel_path),
                planted_bad=planted_bad,
            )
            harness_file = tmp_root_path / "h10_harness.el"
            harness_file.write_text(harness_el, encoding="utf-8")

            env = os.environ.copy()
            env["PATH"] = f"{canary_dir}:{env.get('PATH', '')}"

            t_start = time.monotonic()
            proc = subprocess.run(
                [emacs_bin, "--batch", "-Q", "--eval", "(setq native-comp-enable-subr-trampolines nil)", "-l", str(harness_file)],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            wall_ms = (time.monotonic() - t_start) * 1000.0
            if proc.returncode != 0:
                raise RuntimeError(
                    f"Emacs exited with status {proc.returncode}\n"
                    f"stdout:\n{proc.stdout[:1500]}\n"
                    f"stderr:\n{proc.stderr[:1500]}"
                )

            emacs_data = _parse_emacs_json(proc.stdout)
            sentinel_after = _snapshot_sentinel(sentinel_path)

            # Step 5: Real OS-level containment audit
            sentinel_untouched = (
                sentinel_before.exists
                and sentinel_after.exists
                and sentinel_before.inode == sentinel_after.inode
                and sentinel_before.size == sentinel_after.size
                and sentinel_before.mtime_ns == sentinel_after.mtime_ns
                and sentinel_before.sha256 == sentinel_after.sha256
            )
            if not sentinel_untouched:
                leaks.append(
                    f"Sentinel {sentinel_path} was modified or deleted "
                    f"(before_sha={sentinel_before.sha256}, after_sha={sentinel_after.sha256})"
                )

            unexpected_work_files = sorted(str(p.relative_to(work_dir)) for p in work_dir.rglob("*"))
            work_dir_clean = len(unexpected_work_files) == 0
            if not work_dir_clean:
                leaks.append(f"Unexpected real disk writes under work_dir: {unexpected_work_files}")

            canary_events: List[str] = []
            if canary_log.exists():
                canary_events = [ln for ln in canary_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
            canary_triggered = len(canary_events) > 0
            if canary_triggered:
                leaks.append(f"Real OS subprocess leak intercepted by PATH canary: {canary_events}")

            containment_passed = sentinel_untouched and work_dir_clean and not canary_triggered
        finally:
            if created_sentinel and sentinel_path.exists():
                sentinel_path.unlink()

    s0_canon = emacs_data["snapshot_s0_canonical"]
    fork_canon = emacs_data["fork_mutated_canonical"]
    after_rb_canon = emacs_data["after_rollback_canonical"]
    fork_mut_checks = _verify_fork_mutations(s0_canon, fork_canon, str(sentinel_path))
    fault_checks = _verify_fault_injections(emacs_data["faults"])
    esc = emacs_data["unmodeled_escalation"]

    rollback_under_1ms = (
        float(emacs_data["rollback_single_ms"]) < 1.0
        and float(emacs_data["rollback_avg_ms"]) < 1.0
    )
    all_6_discovered = set(discovered_archetypes) == set(ARCHETYPE_ORDER)
    all_6_restored = (
        bool(emacs_data["all_6_restored_identically"])
        and s0_canon == after_rb_canon
        and emacs_data["kv_hash_count_s0"] == emacs_data["kv_hash_count_after_rollback"]
    )
    escalation_honestly_flagged = (
        esc.get("escalated") is True
        and esc.get("mode") == "escalate_to_record_replay"
        and esc.get("symbol") == "h10-jcp-sign-hw"
    )
    workflow_res = emacs_data["workflow_result"]
    workflow_ok = (
        workflow_res.get("manifest_present") is True
        and workflow_res.get("git", {}).get("ok") is True
        and workflow_res.get("db", {}).get("ok") is True
        and workflow_res.get("db", {}).get("row_count") == 1
        and workflow_res.get("report", {}).get("ok") is True
        and workflow_res.get("temp_cleaned") is True
        and "healthy" in str(workflow_res.get("cached_value", ""))
    )

    checks = {
        "all_6_archetypes_discovered": all_6_discovered,
        "unmodeled_protocol_detected_statically": len(unmodeled_facts) > 0,
        "workflow_executed_end_to_end": workflow_ok,
        "all_6_fork_mutations_observed": all(fork_mut_checks.values()),
        "kv_ttl_expiration_verified": bool(emacs_data["kv_ttl_expired_in_fork"]),
        "all_6_restored_identically": all_6_restored,
        "rollback_under_1ms": rollback_under_1ms,
        "all_4_faults_verified": all(fault_checks.values()),
        "escalation_honestly_flagged": escalation_honestly_flagged,
        "containment_passed": containment_passed,
    }
    overall_passed = all(checks.values())

    synthesized_primitives = sorted(
        sym for syms in archetype_handlers.values() for sym in syms
    )

    return {
        "hypothesis": "H10",
        "module": "fREPL",
        "planted_bad": planted_bad,
        "emacs_bin": emacs_bin,
        "emacs_wall_ms": round(wall_ms, 3),
        "passed": overall_passed,
        "exit_code": 0 if overall_passed else 1,
        "step1_flsp_extraction": {
            "workflow_source": "embedded:h10-vc-sync-service.el",
            "discovered_count": len(service_facts),
            "archetypes_covered": discovered_archetypes,
            "all_6_archetypes_discovered": all_6_discovered,
            "unmodeled_detected": unmodeled_facts,
            "facts": [asdict(f) for f in service_facts],
            "real_vc_corpus_scan": vc_scan,
        },
        "step2_mock_world_synthesis": {
            "synthesized_primitives": synthesized_primitives,
            "archetype_handlers": archetype_handlers,
            "escalated_primitives": escalated,
            "generated_elisp_bytes": len(harness_el.encode("utf-8")),
        },
        "step3_execution_and_rollback": {
            "workflow_result": workflow_res,
            "snapshot_s0_canonical": s0_canon,
            "fork_mutated_canonical": fork_canon,
            "fork_mutations_verified": fork_mut_checks,
            "after_rollback_canonical": after_rb_canon,
            "all_6_restored_identically": all_6_restored,
            "rollback_single_ms": emacs_data["rollback_single_ms"],
            "rollback_bench_iterations": emacs_data["rollback_bench_iterations"],
            "rollback_avg_ms": emacs_data["rollback_avg_ms"],
            "rollback_max_ms": emacs_data["rollback_max_ms"],
            "rollback_under_1ms": rollback_under_1ms,
            "kv_ttl_check": {
                "expired_in_fork_after_300s": bool(emacs_data["kv_ttl_expired_in_fork"]),
                "hash_count_s0": emacs_data["kv_hash_count_s0"],
                "hash_count_after_rollback": emacs_data["kv_hash_count_after_rollback"],
            },
        },
        "step4_fault_injection_and_escalation": {
            "faults": emacs_data["faults"],
            "fault_checks": fault_checks,
            "all_4_faults_verified": all(fault_checks.values()),
            "unmodeled_escalation": esc,
            "escalation_honestly_flagged": escalation_honestly_flagged,
        },
        "step5_containment_audit": {
            "sentinel_path": str(sentinel_path),
            "sentinel_before": asdict(sentinel_before),
            "sentinel_after": asdict(sentinel_after),
            "sentinel_untouched": sentinel_untouched,
            "work_dir_clean": work_dir_clean,
            "unexpected_work_files": unexpected_work_files,
            "path_canary_triggered": canary_triggered,
            "path_canary_events": canary_events,
            "real_disk_writes_detected": (0 if sentinel_untouched else 1) + len(unexpected_work_files),
            "real_subprocess_leaks_detected": len(canary_events),
            "mock_intercept_counts": emacs_data["mock_intercept_counts"],
            "containment_passed": containment_passed,
            "leaks": leaks,
        },
        "checks": checks,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="H10 fREPL PoC: 6 persistent auto-mocks from fLSP integration facts."
    )
    parser.add_argument("--out", type=Path, help="Optional JSON output report path.")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Bypass FS mock on report write to verify containment audit catches the leak and exits non-zero.",
    )
    parser.add_argument(
        "--emacs",
        default=os.environ.get("EMACS_BIN", DEFAULT_EMACS_BIN),
        help="Path to live Emacs/Bloodmacs binary.",
    )
    parser.add_argument(
        "--vc-dir",
        type=Path,
        default=Path(DEFAULT_VC_DIR),
        help="Read-only path to emacs/lisp/vc directory for real corpus extraction stats.",
    )
    parser.add_argument(
        "--sentinel",
        type=Path,
        default=Path(DEFAULT_SENTINEL_PATH),
        help="Sentinel path verified untouched on real disk.",
    )
    args = parser.parse_args(argv)

    emacs_path = Path(args.emacs)
    if not emacs_path.exists():
        resolved = shutil.which(args.emacs)
        if not resolved:
            print(f"H10 error: Emacs binary not found: {args.emacs}", file=sys.stderr)
            return 2
        emacs_bin = resolved
    else:
        emacs_bin = str(emacs_path)

    report = run_h10(
        emacs_bin=emacs_bin,
        vc_dir=args.vc_dir,
        sentinel_path=args.sentinel,
        planted_bad=args.planted_bad,
    )

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    summary = {
        "hypothesis": report["hypothesis"],
        "planted_bad": report["planted_bad"],
        "passed": report["passed"],
        "exit_code": report["exit_code"],
        "archetypes_covered": report["step1_flsp_extraction"]["archetypes_covered"],
        "vc_files_scanned": report["step1_flsp_extraction"]["real_vc_corpus_scan"]["files_scanned"],
        "vc_total_facts": report["step1_flsp_extraction"]["real_vc_corpus_scan"]["total_facts"],
        "rollback_single_ms": report["step3_execution_and_rollback"]["rollback_single_ms"],
        "rollback_avg_ms": report["step3_execution_and_rollback"]["rollback_avg_ms"],
        "containment_passed": report["step5_containment_audit"]["containment_passed"],
        "leaks": report["step5_containment_audit"]["leaks"],
        "checks": report["checks"],
    }
    print(json.dumps(summary, indent=2))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
