#!/usr/bin/env python3
"""H15 PoC: fSynth branch-guided buffer-state synthesis, @hole ERT TDD harness,
and Lattix-style SQL Live Pin conformance gate.

Experiments:
  A. Blind random vs. AST branch-guided buffer-state synthesis
     (point, mark, narrow-to-region, magic literal, UTF-8 multibyte)
     executed inside live GNU Emacs batch mode.
  B. Seed-deterministic @hole Elisp scaffold + ERT TDD harness with
     buffer-invariant guards (current-buffer, point, mark, match-data),
     verified across 0/N RED -> buggy fills caught -> N/N GREEN +
     0 byte-compile warnings.
  C. Declarative architectural rules compiled into SQLite Live Pins over
     flp_* tables, tested on a clean graph (PASS, 0 violations) and after
     injecting a 3-hop call-process chain + crypto-backend bypass (FAIL,
     exact call chains, < 5 ms).

Mandatory negative control:
  --planted-bad breaks Live Pin evaluation and buffer-invariant guards and
  exits non-zero when the verifier detects missed violations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_BLOODMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/tools/bloodmacs"
DEFAULT_SEED = 20261231

# Non-ASCII test payloads constructed via escape sequences so this source file
# stays strictly ASCII / English-only.
CYR_UPPER_START = "\u0410"
CYR_UPPER_END = "\u042f"
CYR_LOWER_START = "\u0430"
CYR_LOWER_END = "\u044f"
CYR_SAMPLE = "\u041f\u0440\u0438\u0432\u0435\u0442"
CJK_HELLO = "\u4f60\u597d"
EMOJI_ROCKET = "\U0001f680"

SAFE_SQL_IDENT_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")


# ---------------------------------------------------------------------------
# Process helpers
# ---------------------------------------------------------------------------


def resolve_emacs_bin(explicit: str | None) -> str:
    if explicit:
        return explicit
    env_bin = os.environ.get("EMACS_BIN")
    if env_bin:
        return env_bin
    if os.path.isfile(DEFAULT_EMACS_BIN) and os.access(DEFAULT_EMACS_BIN, os.X_OK):
        return DEFAULT_EMACS_BIN
    found = shutil.which("emacs")
    if found:
        return found
    raise FileNotFoundError("No usable Emacs binary found (set EMACS_BIN or --emacs-bin)")


def resolve_bloodmacs_bin(explicit: str | None) -> str | None:
    candidate = explicit or os.environ.get("BLOODMACS_BIN") or DEFAULT_BLOODMACS_BIN
    if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
        return candidate
    return None


def elisp_quote_string(value: str) -> str:
    out: list[str] = ['"']
    for ch in value:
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
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_batch(
    binary: str,
    args: list[str],
    timeout_s: int = 30,
) -> tuple[int, str, str, float]:
    t0 = time.perf_counter()
    proc = subprocess.run(
        [binary, "--batch", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return proc.returncode, proc.stdout, proc.stderr, elapsed_ms


# ---------------------------------------------------------------------------
# Minimal Elisp S-expression parser & AST utilities (used by Experiment A)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Sym:
    name: str


@dataclass(frozen=True)
class QuoteExpr:
    tag: str
    value: Any


class SexpParser:
    """Lossless enough Elisp S-expression reader for static AST extraction."""

    def __init__(self, src: str) -> None:
        self.src = src
        self.n = len(src)
        self.pos = 0

    def _skip_ws_and_comments(self) -> None:
        while self.pos < self.n:
            ch = self.src[self.pos]
            if ch in " \t\r\n\f":
                self.pos += 1
            elif ch == ";":
                while self.pos < self.n and self.src[self.pos] != "\n":
                    self.pos += 1
            else:
                break

    def parse_all(self) -> list[Any]:
        forms: list[Any] = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n:
                break
            forms.append(self.parse_one())
        return forms

    def parse_one(self) -> Any:
        self._skip_ws_and_comments()
        if self.pos >= self.n:
            raise ValueError("Unexpected EOF while parsing Elisp S-expression")
        ch = self.src[self.pos]
        if ch == "(":
            return self._parse_seq(")")
        if ch == "[":
            return self._parse_seq("]")
        if ch == '"':
            return self._parse_string()
        if ch == "'":
            self.pos += 1
            return QuoteExpr("quote", self.parse_one())
        if ch == "`":
            self.pos += 1
            return QuoteExpr("backquote", self.parse_one())
        if ch == ",":
            self.pos += 1
            if self.pos < self.n and self.src[self.pos] == "@":
                self.pos += 1
                return QuoteExpr("unquote-splicing", self.parse_one())
            return QuoteExpr("unquote", self.parse_one())
        if ch == "#" and self.pos + 1 < self.n and self.src[self.pos + 1] == "'":
            self.pos += 2
            return QuoteExpr("function", self.parse_one())
        if ch == "?":
            return self._parse_char()
        return self._parse_atom()

    def _parse_seq(self, closing: str) -> list[Any]:
        self.pos += 1
        items: list[Any] = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n:
                raise ValueError(f"Unclosed delimiter expecting {closing!r}")
            if self.src[self.pos] == closing:
                self.pos += 1
                return items
            items.append(self.parse_one())

    def _parse_string(self) -> str:
        self.pos += 1
        out: list[str] = []
        while self.pos < self.n:
            ch = self.src[self.pos]
            self.pos += 1
            if ch == '"':
                return "".join(out)
            if ch == "\\" and self.pos < self.n:
                esc = self.src[self.pos]
                self.pos += 1
                if esc == "n":
                    out.append("\n")
                elif esc == "r":
                    out.append("\r")
                elif esc == "t":
                    out.append("\t")
                elif esc == "\\":
                    out.append("\\")
                elif esc == '"':
                    out.append('"')
                elif esc == "u" and self.pos + 4 <= self.n:
                    code = self.src[self.pos : self.pos + 4]
                    self.pos += 4
                    out.append(chr(int(code, 16)))
                elif esc == "U" and self.pos + 8 <= self.n:
                    code = self.src[self.pos : self.pos + 8]
                    self.pos += 8
                    out.append(chr(int(code, 16)))
                elif esc in ("(", ")", "|", "+", "*", "?", "{", "}", "`", "'"):
                    out.append("\\" + esc)
                else:
                    out.append(esc)
            else:
                out.append(ch)
        raise ValueError("Unterminated string literal")

    def _parse_char(self) -> int:
        self.pos += 1
        if self.pos >= self.n:
            raise ValueError("Unterminated character literal")
        if self.src[self.pos] == "\\" and self.pos + 1 < self.n:
            self.pos += 1
            esc = self.src[self.pos]
            self.pos += 1
            return {"n": 10, "t": 9, "r": 13, "s": 32}.get(esc, ord(esc))
        val = ord(self.src[self.pos])
        self.pos += 1
        return val

    def _parse_atom(self) -> Any:
        start = self.pos
        while self.pos < self.n and self.src[self.pos] not in " \t\r\n\f()[];\"'`,":
            self.pos += 1
        tok = self.src[start : self.pos]
        try:
            return int(tok)
        except ValueError:
            return Sym(tok)


def is_call(node: Any, head_name: str) -> bool:
    return (
        isinstance(node, list)
        and len(node) >= 1
        and isinstance(node[0], Sym)
        and node[0].name == head_name
    )


def regex_to_sample(pattern: str) -> str:
    """Convert a simple Emacs regex into a concrete matching sample string."""
    out: list[str] = []
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "\\" and i + 1 < n:
            nxt = pattern[i + 1]
            if nxt in ("(", ")", "|", "`", "'", "<", ">", "=", "b", "B"):
                i += 2
                continue
            if nxt in ("+", "*", "?"):
                i += 2
                continue
            out.append(nxt)
            i += 2
            continue
        if ch == "[":
            end = pattern.find("]", i + 1)
            if end != -1:
                body = pattern[i + 1 : end]
                if body and body[0] != "^":
                    out.append(body[0])
                else:
                    out.append("x")
                i = end + 1
                continue
        if ch in ("+", "*", "?", "^", "$"):
            i += 1
            continue
        if ch == ".":
            out.append("a")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_regex_capture_prefix(pattern: str) -> tuple[str, str | None]:
    """Return (prefix_before_capture, inner_group_regex_or_None)."""
    idx = pattern.find("\\(")
    if idx == -1:
        return regex_to_sample(pattern), None
    end = pattern.find("\\)", idx + 2)
    if end == -1:
        return regex_to_sample(pattern[:idx]), None
    prefix = regex_to_sample(pattern[:idx])
    group = pattern[idx + 2 : end]
    return prefix, group


# ---------------------------------------------------------------------------
# Experiment A: Branch-guided buffer-state synthesis
# ---------------------------------------------------------------------------


EXPECTED_BRANCHES = (
    "b01-eob",
    "b02-narrowed-vip",
    "b03-narrowed-emoji",
    "b04-narrowed-other",
    "b05-vip-gold",
    "b06-vip-silver",
    "b07-vip-other-tier",
    "b08-vip-wide-region",
    "b09-vip-bare",
    "b10-cyrillic-marked-before",
    "b11-cjk-hello",
    "b12-emoji-at-point",
    "b13-midbuffer-digits",
    "b14-default",
)


def build_classifier_elisp() -> str:
    cyr_range = f"[{CYR_UPPER_START}-{CYR_UPPER_END}{CYR_LOWER_START}-{CYR_LOWER_END}]+"
    return f""";;; flp-h15-classifier.el --- Branch-coverage target -*- lexical-binding: t; coding: utf-8 -*-

(defvar flp-h15--hit-branches nil
  "Branch symbols observed in the active synthesis run.")

(defun flp-h15--hit (branch)
  "Record BRANCH and return it."
  (unless (memq branch flp-h15--hit-branches)
    (push branch flp-h15--hit-branches))
  branch)

(defun flp-h15-classify-buffer ()
  "Classify current buffer state using cond, pcase, narrowing, point, mark, and UTF-8."
  (cond
   ((eobp)
    (flp-h15--hit 'b01-eob))
   ((and (buffer-narrowed-p) (looking-at "VIP-777"))
    (flp-h15--hit 'b02-narrowed-vip))
   ((and (buffer-narrowed-p) (looking-at {elisp_quote_string(EMOJI_ROCKET)}))
    (flp-h15--hit 'b03-narrowed-emoji))
   ((buffer-narrowed-p)
    (flp-h15--hit 'b04-narrowed-other))
   ((looking-at "VIP-777:\\\\([A-Z0-9-]+\\\\)")
    (pcase (match-string 1)
      ("GOLD" (flp-h15--hit 'b05-vip-gold))
      ("SILVER" (flp-h15--hit 'b06-vip-silver))
      (_ (flp-h15--hit 'b07-vip-other-tier))))
   ((and (looking-at "VIP-777")
         (mark t)
         (>= (abs (- (point) (mark t))) 4))
    (flp-h15--hit 'b08-vip-wide-region))
   ((looking-at "VIP-777")
    (flp-h15--hit 'b09-vip-bare))
   ((and (looking-at {elisp_quote_string(cyr_range)})
         (mark t)
         (< (mark t) (point)))
    (flp-h15--hit 'b10-cyrillic-marked-before))
   ((looking-at {elisp_quote_string(CJK_HELLO)})
    (flp-h15--hit 'b11-cjk-hello))
   ((looking-at {elisp_quote_string(EMOJI_ROCKET)})
    (flp-h15--hit 'b12-emoji-at-point))
   ((and (> (point) 1) (looking-at "[0-9]+"))
    (flp-h15--hit 'b13-midbuffer-digits))
   (t
    (flp-h15--hit 'b14-default))))

(provide 'flp-h15-classifier)
;;; flp-h15-classifier.el ends here
"""


@dataclass
class BufferCase:
    label: str
    content: str
    point: int
    mark: int | None
    narrow_start: int | None = None
    narrow_end: int | None = None


def _extract_conjuncts(expr: Any) -> list[Any]:
    if is_call(expr, "and"):
        out: list[Any] = []
        for sub in expr[1:]:
            out.extend(_extract_conjuncts(sub))
        return out
    return [expr]


def _constraints_to_case(
    label: str,
    conjuncts: list[Any],
    forced_text: str | None = None,
) -> BufferCase:
    narrow = False
    at_eob = False
    require_mid = False
    mark_mode = "none"
    wide_delta = 4
    text_at_point = forced_text if forced_text is not None else "abc"

    for c in conjuncts:
        if is_call(c, "eobp"):
            at_eob = True
        elif is_call(c, "buffer-narrowed-p"):
            narrow = True
        elif is_call(c, "looking-at") and len(c) == 2 and isinstance(c[1], str):
            if forced_text is None:
                text_at_point = regex_to_sample(c[1])
        elif is_call(c, ">") and len(c) == 3 and is_call(c[1], "point"):
            require_mid = True
        elif is_call(c, ">=") and len(c) == 3 and isinstance(c[2], int):
            if is_call(c[1], "abs"):
                mark_mode = "after_wide"
                wide_delta = max(wide_delta, c[2])
        elif is_call(c, "<") and len(c) == 3:
            if is_call(c[1], "mark") and is_call(c[2], "point"):
                mark_mode = "before"
                require_mid = True

    if at_eob:
        return BufferCase(label=label, content="", point=1, mark=None)

    prefix = "xx" if require_mid else ""
    suffix = "X" * wide_delta if mark_mode == "after_wide" else ""
    core = prefix + text_at_point + suffix
    core_point = 1 + len(prefix)

    mark_pos: int | None = None
    if mark_mode == "before":
        mark_pos = 1
    elif mark_mode == "after_wide":
        mark_pos = core_point + wide_delta

    if narrow:
        pad_pre = "PAD\n"
        pad_post = "\nPAD"
        full = pad_pre + core + pad_post
        narrow_start = 1 + len(pad_pre)
        narrow_end = narrow_start + len(core)
        point_pos = narrow_start + len(prefix)
        if mark_pos is not None:
            mark_pos = narrow_start + (mark_pos - 1)
        return BufferCase(
            label=label,
            content=full,
            point=point_pos,
            mark=mark_pos,
            narrow_start=narrow_start,
            narrow_end=narrow_end,
        )

    return BufferCase(label=label, content=core, point=core_point, mark=mark_pos)


def synthesize_branch_guided_cases(elisp_src: str, target_fn: str) -> list[BufferCase]:
    """Parse target_fn AST and derive buffer-state cases covering each branch."""
    forms = SexpParser(elisp_src).parse_all()
    target_body: list[Any] | None = None
    for form in forms:
        if (
            is_call(form, "defun")
            and len(form) >= 4
            and isinstance(form[1], Sym)
            and form[1].name == target_fn
        ):
            target_body = form[3:]
            break
    if target_body is None:
        raise ValueError(f"Function {target_fn} not found in AST")

    cases: list[BufferCase] = []
    idx = 0

    def walk_cond(cond_form: list[Any]) -> None:
        nonlocal idx
        for clause in cond_form[1:]:
            if not isinstance(clause, list) or len(clause) < 2:
                continue
            guard = clause[0]
            body = clause[1:]
            conjuncts = _extract_conjuncts(guard)

            # Handle nested pcase dispatched on a regex capture group.
            nested_pcase = next((b for b in body if is_call(b, "pcase")), None)
            regex_guard = next(
                (c[1] for c in conjuncts if is_call(c, "looking-at") and len(c) == 2 and isinstance(c[1], str)),
                None,
            )
            if nested_pcase is not None and regex_guard is not None:
                prefix, group_re = split_regex_capture_prefix(regex_guard)
                seen_literals: set[str] = set()
                for pclause in nested_pcase[2:]:
                    if not isinstance(pclause, list) or len(pclause) < 1:
                        continue
                    pat = pclause[0]
                    idx += 1
                    if isinstance(pat, str):
                        seen_literals.add(pat)
                        cases.append(
                            _constraints_to_case(
                                f"guided-{idx:02d}",
                                conjuncts,
                                forced_text=prefix + pat,
                            )
                        )
                    elif isinstance(pat, Sym) and pat.name == "_":
                        fallback = regex_to_sample(group_re) if group_re else "OTHER"
                        if fallback in seen_literals:
                            fallback = "OTHER"
                        cases.append(
                            _constraints_to_case(
                                f"guided-{idx:02d}",
                                conjuncts,
                                forced_text=prefix + fallback,
                            )
                        )
            else:
                idx += 1
                cases.append(_constraints_to_case(f"guided-{idx:02d}", conjuncts))

    for stmt in target_body:
        if is_call(stmt, "cond"):
            walk_cond(stmt)
    return cases


def generate_blind_random_cases(seed: int, count: int) -> list[BufferCase]:
    rng = random.Random(seed)
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789 _-:\n"
    cases: list[BufferCase] = []
    for i in range(count):
        length = rng.randint(1, 24)
        content = "".join(rng.choice(alphabet) for _ in range(length))
        point = rng.randint(1, len(content) + 1)
        mark = rng.randint(1, len(content) + 1) if rng.random() < 0.5 else None
        if rng.random() < 0.35 and len(content) >= 4:
            ns = rng.randint(1, max(1, len(content) - 2))
            ne = rng.randint(ns + 1, len(content) + 1)
            point = min(max(point, ns), ne)
            cases.append(
                BufferCase(
                    label=f"blind-{i + 1:02d}",
                    content=content,
                    point=point,
                    mark=mark,
                    narrow_start=ns,
                    narrow_end=ne,
                )
            )
        else:
            cases.append(BufferCase(label=f"blind-{i + 1:02d}", content=content, point=point, mark=mark))
    return cases


def _case_to_elisp_form(case: BufferCase) -> str:
    narrow_expr = ""
    if case.narrow_start is not None and case.narrow_end is not None:
        narrow_expr = f"  (narrow-to-region {case.narrow_start} {case.narrow_end})"
    mark_expr = f"  (set-mark {case.mark})" if case.mark is not None else "  (set-mark nil)"
    return (
        f"(with-temp-buffer\n"
        f"  (insert {elisp_quote_string(case.content)})\n"
        f"{narrow_expr}\n"
        f"{mark_expr}\n"
        f"  (goto-char {case.point})\n"
        f"  (flp-h15-classify-buffer))"
    )


def execute_buffer_cases(
    emacs_bin: str,
    classifier_path: Path,
    cases: list[BufferCase],
    work_dir: Path,
    tag: str,
) -> dict[str, Any]:
    runner_path = work_dir / f"run_{tag}.el"
    forms = "\n".join(_case_to_elisp_form(c) for c in cases)
    runner_src = f""";;; -*- lexical-binding: t; coding: utf-8 -*-
(load-file {elisp_quote_string(str(classifier_path))})
(setq flp-h15--hit-branches nil)
{forms}
(princ (concat "FLP_H15_BRANCHES|"
               (mapconcat #'symbol-name (sort flp-h15--hit-branches #'string<) ",")
               "\\n"))
"""
    runner_path.write_text(runner_src, encoding="utf-8")
    rc, stdout, stderr, elapsed_ms = run_batch(emacs_bin, ["-l", str(runner_path)])
    if rc != 0:
        raise RuntimeError(f"Emacs failed running {tag} cases (rc={rc}): {stderr.strip()}")
    hit: list[str] = []
    for line in stdout.splitlines():
        if line.startswith("FLP_H15_BRANCHES|"):
            raw = line.split("|", 1)[1].strip()
            if raw:
                hit = [item for item in raw.split(",") if item]
            break
    hit_set = set(hit)
    expected_set = set(EXPECTED_BRANCHES)
    covered = sorted(hit_set & expected_set)
    missed = sorted(expected_set - hit_set)
    pct = round(100.0 * len(covered) / len(expected_set), 2)
    return {
        "case_count": len(cases),
        "covered_count": len(covered),
        "total_branches": len(expected_set),
        "coverage_pct": pct,
        "covered_branches": covered,
        "missed_branches": missed,
        "elapsed_ms": round(elapsed_ms, 2),
    }


def run_experiment_a(emacs_bin: str, seed: int, work_dir: Path) -> dict[str, Any]:
    classifier_el = build_classifier_elisp()
    classifier_path = work_dir / "flp-h15-classifier.el"
    classifier_path.write_text(classifier_el, encoding="utf-8")

    guided_cases = synthesize_branch_guided_cases(classifier_el, "flp-h15-classify-buffer")
    blind_budget = 64
    blind_cases = generate_blind_random_cases(seed, blind_budget)

    blind_res = execute_buffer_cases(emacs_bin, classifier_path, blind_cases, work_dir, "blind")
    guided_res = execute_buffer_cases(emacs_bin, classifier_path, guided_cases, work_dir, "guided")

    gain_pct = round(guided_res["coverage_pct"] - blind_res["coverage_pct"], 2)
    passed = (
        guided_res["coverage_pct"] == 100.0
        and blind_res["coverage_pct"] < guided_res["coverage_pct"]
    )
    return {
        "status": "PASS" if passed else "FAIL",
        "target_function": "flp-h15-classify-buffer",
        "total_branches": len(EXPECTED_BRANCHES),
        "blind_random": blind_res,
        "branch_guided": guided_res,
        "coverage_gain_pct": gain_pct,
    }


# ---------------------------------------------------------------------------
# Experiment B: Deterministic @hole ERT TDD harness + buffer invariants
# ---------------------------------------------------------------------------


@dataclass
class SynthArtifacts:
    module_name: str
    scaffold_el: str
    ert_test_el: str
    scaffold_sha256: str
    ert_test_sha256: str
    total_tests: int


def synthesize_hole_tdd(seed: int, disable_buffer_invariants: bool = False) -> SynthArtifacts:
    """Deterministically generate a typed @hole skeleton and ERT test suite."""
    rng = random.Random(seed)
    extra_vip = rng.randint(100, 99999)
    extra_vip_expected = (extra_vip * 75) // 100
    extra_neg = -rng.randint(1, 5000)

    module_name = "flp-h15-discount"
    scaffold_el = f""";;; {module_name}.el --- Typed @hole scaffold -*- lexical-binding: t; -*-

;;; Commentary:
;; Deterministic seed={seed} scaffold generated by fSynth (0 LLM calls).

;;; Code:

(defun flp-h15-discount-apply (code amount)
  "Apply discount CODE to integer cents AMOUNT.
Typed contract: (-> (or null string) integer integer).
Buffer invariants: preserves current-buffer, point, mark, and match-data."
  (ignore code amount)
  (error "@hole:discount-apply (code:(or null string) amount:integer) -> integer"))

(provide '{module_name})
;;; {module_name}.el ends here
"""

    invariant_tests = ""
    invariant_count = 0
    if not disable_buffer_invariants:
        invariant_count = 3
        invariant_tests = """
(ert-deftest flp-h15-invariant-preserves-point-and-buffer ()
  (with-temp-buffer
    (insert "alpha beta gamma delta")
    (goto-char 7)
    (let ((saved-buf (current-buffer))
          (saved-pt (point)))
      (should (equal (flp-h15-discount-apply "VIP-777" 1000) 750))
      (should (eq (current-buffer) saved-buf))
      (should (= (point) saved-pt)))))

(ert-deftest flp-h15-invariant-preserves-mark ()
  (with-temp-buffer
    (insert "0123456789abcdef")
    (set-mark 4)
    (goto-char 12)
    (let ((saved-mark (mark t)))
      (should (equal (flp-h15-discount-apply "SAVE20" 1000) 800))
      (should (equal (mark t) saved-mark)))))

(ert-deftest flp-h15-invariant-preserves-match-data ()
  (let ((sample "keep-42"))
    (should (numberp (string-match "keep-\\\\([0-9]+\\\\)" sample)))
    (let ((saved-md (match-data)))
      (should (equal (flp-h15-discount-apply "VIP-777" 1000) 750))
      (should (equal (match-data) saved-md))
      (should (string= (match-string 1 sample) "42")))))
"""

    ert_test_el = f""";;; {module_name}-test.el --- Synthesized ERT TDD harness -*- lexical-binding: t; -*-

;;; Commentary:
;; Deterministic seed={seed} ERT tests generated by fSynth (0 LLM calls).

;;; Code:

(require 'ert)
(require '{module_name})

(ert-deftest flp-h15-boundary-zero-amount ()
  (should (equal (flp-h15-discount-apply "VIP-777" 0) 0)))

(ert-deftest flp-h15-boundary-negative-amount ()
  (should (equal (flp-h15-discount-apply "VIP-777" -500) 0))
  (should (equal (flp-h15-discount-apply "SAVE10" {extra_neg}) 0)))

(ert-deftest flp-h15-boundary-vip-code ()
  (should (equal (flp-h15-discount-apply "VIP-777" 1000) 750))
  (should (equal (flp-h15-discount-apply "VIP-001" {extra_vip}) {extra_vip_expected})))

(ert-deftest flp-h15-boundary-save20 ()
  (should (equal (flp-h15-discount-apply "SAVE20" 1000) 800)))

(ert-deftest flp-h15-boundary-save10 ()
  (should (equal (flp-h15-discount-apply "SAVE10" 1000) 900)))

(ert-deftest flp-h15-boundary-unknown-and-nil ()
  (should (equal (flp-h15-discount-apply nil 1000) 1000))
  (should (equal (flp-h15-discount-apply "" 1000) 1000))
  (should (equal (flp-h15-discount-apply "UNKNOWN" 1000) 1000)))
{invariant_tests}
(provide '{module_name}-test)
;;; {module_name}-test.el ends here
"""

    total_tests = 6 + invariant_count
    return SynthArtifacts(
        module_name=module_name,
        scaffold_el=scaffold_el,
        ert_test_el=ert_test_el,
        scaffold_sha256=sha256_text(scaffold_el),
        ert_test_sha256=sha256_text(ert_test_el),
        total_tests=total_tests,
    )


def build_hole_fill_variant(variant: str) -> str:
    if variant == "clean_green":
        body = """  (save-excursion
    (save-match-data
      (cond
       ((or (not (integerp amount)) (<= amount 0)) 0)
       ((and (stringp code) (string-match-p "\\\\`VIP-[0-9]+\\\\'" code))
        (/ (* amount 75) 100))
       ((and (stringp code) (string= code "SAVE20"))
        (/ (* amount 80) 100))
       ((and (stringp code) (string= code "SAVE10"))
        (/ (* amount 90) 100))
       (t amount))))"""
    elif variant == "buggy_match_data_clobber":
        body = """  (save-excursion
    (cond
     ((or (not (integerp amount)) (<= amount 0)) 0)
     ((and (stringp code) (string-match "\\\\`VIP-[0-9]+\\\\'" code))
      (/ (* amount 75) 100))
     ((and (stringp code) (string= code "SAVE20"))
      (/ (* amount 80) 100))
     ((and (stringp code) (string= code "SAVE10"))
      (/ (* amount 90) 100))
     (t amount)))"""
    elif variant == "buggy_point_clobber":
        body = """  (save-match-data
    (when (not (bobp))
      (goto-char (point-min)))
    (cond
     ((or (not (integerp amount)) (<= amount 0)) 0)
     ((and (stringp code) (string-match-p "\\\\`VIP-[0-9]+\\\\'" code))
      (/ (* amount 75) 100))
     ((and (stringp code) (string= code "SAVE20"))
      (/ (* amount 80) 100))
     ((and (stringp code) (string= code "SAVE10"))
      (/ (* amount 90) 100))
     (t amount)))"""
    else:
        raise ValueError(f"Unknown @hole fill variant: {variant}")

    return f""";;; flp-h15-discount.el --- Discount implementation -*- lexical-binding: t; -*-

;;; Commentary:
;; Variant: {variant}

;;; Code:

(defun flp-h15-discount-apply (code amount)
  "Apply discount CODE to integer cents AMOUNT.
Typed contract: (-> (or null string) integer integer).
Buffer invariants: preserves current-buffer, point, mark, and match-data."
{body})

(provide 'flp-h15-discount)
;;; flp-h15-discount.el ends here
"""


def run_ert_suite(
    binary: str,
    module_path: Path,
    test_path: Path,
    work_dir: Path,
    label: str,
) -> dict[str, Any]:
    runner_path = work_dir / f"ert_runner_{label}.el"
    runner_src = f""";;; -*- lexical-binding: t; -*-
(require 'ert)
(add-to-list 'load-path {elisp_quote_string(str(module_path.parent))})
(load-file {elisp_quote_string(str(module_path))})
(load-file {elisp_quote_string(str(test_path))})
(let ((passed 0)
      (failed 0)
      (hole-failed 0)
      (fail-names nil))
  (ert-run-tests-batch nil)
  (dolist (test (ert-select-tests t t))
    (let ((result (ert-test-most-recent-result test)))
      (if (ert-test-passed-p result)
          (setq passed (1+ passed))
        (setq failed (1+ failed))
        (push (symbol-name (ert-test-name test)) fail-names)
        (let ((msg (prin1-to-string result)))
          (when (string-match-p "@hole:discount-apply" msg)
            (setq hole-failed (1+ hole-failed)))))))
  (princ (format "FLP_H15_ERT|passed=%d|failed=%d|total=%d|hole_failed=%d|fails=%s\\n"
                 passed failed (+ passed failed) hole-failed
                 (mapconcat #'identity (sort fail-names #'string<) ","))))
"""
    runner_path.write_text(runner_src, encoding="utf-8")
    rc, stdout, stderr, elapsed_ms = run_batch(binary, ["-l", str(runner_path)])
    marker = next((line for line in stdout.splitlines() if line.startswith("FLP_H15_ERT|")), None)
    if marker is None:
        return {
            "status": "ERROR",
            "exit_code": rc,
            "elapsed_ms": round(elapsed_ms, 2),
            "stdout_tail": stdout[-400:],
            "stderr_tail": stderr[-400:],
        }
    kv: dict[str, str] = {}
    for part in marker.split("|")[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            kv[k] = v
    fails = [f for f in kv.get("fails", "").split(",") if f]
    return {
        "status": "OK",
        "exit_code": rc,
        "passed": int(kv["passed"]),
        "failed": int(kv["failed"]),
        "total": int(kv["total"]),
        "hole_failed": int(kv["hole_failed"]),
        "failed_tests": fails,
        "elapsed_ms": round(elapsed_ms, 2),
    }


def run_byte_compile_check(emacs_bin: str, module_path: Path, work_dir: Path) -> dict[str, Any]:
    checker_path = work_dir / "byte_compile_check.el"
    checker_src = f""";;; -*- lexical-binding: t; -*-
(require 'bytecomp)
(require 'subr-x)
(setq byte-compile-error-on-warn t)
(let* ((src {elisp_quote_string(str(module_path))})
       (ok (byte-compile-file src))
       (log-buf (get-buffer "*Compile-Log*"))
       (log-text (if log-buf
                     (with-current-buffer log-buf
                       (string-trim (buffer-string)))
                   ""))
       (warn-count 0))
  (with-temp-buffer
    (insert log-text)
    (goto-char (point-min))
    (while (re-search-forward "\\\\(Warning\\\\|Error\\\\):" nil t)
      (setq warn-count (1+ warn-count))))
  (princ (format "FLP_H15_BC|ok=%s|warnings=%d|log=%s\\n"
                 (if ok "t" "nil")
                 warn-count
                 (replace-regexp-in-string "[\\r\\n|]+" " " log-text))))
"""
    checker_path.write_text(checker_src, encoding="utf-8")
    rc, stdout, stderr, elapsed_ms = run_batch(emacs_bin, ["-l", str(checker_path)])
    marker = next((line for line in stdout.splitlines() if line.startswith("FLP_H15_BC|")), None)
    if marker is None:
        return {
            "status": "ERROR",
            "exit_code": rc,
            "warnings": -1,
            "stderr_tail": stderr[-400:],
            "elapsed_ms": round(elapsed_ms, 2),
        }
    kv: dict[str, str] = {}
    for part in marker.split("|")[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            kv[k] = v
    warnings = int(kv.get("warnings", "-1"))
    ok = kv.get("ok") == "t" and warnings == 0 and rc == 0
    return {
        "status": "PASS" if ok else "FAIL",
        "exit_code": rc,
        "byte_compile_ok": kv.get("ok") == "t",
        "warnings": warnings,
        "log": kv.get("log", ""),
        "elapsed_ms": round(elapsed_ms, 2),
    }


def run_experiment_b(
    emacs_bin: str,
    bloodmacs_bin: str | None,
    seed: int,
    work_dir: Path,
    planted_bad: bool = False,
) -> dict[str, Any]:
    run1 = synthesize_hole_tdd(seed, disable_buffer_invariants=planted_bad)
    run2 = synthesize_hole_tdd(seed, disable_buffer_invariants=planted_bad)
    other_seed = synthesize_hole_tdd(seed + 1, disable_buffer_invariants=planted_bad)

    reproducible = (
        run1.scaffold_sha256 == run2.scaffold_sha256
        and run1.ert_test_sha256 == run2.ert_test_sha256
        and run1.ert_test_sha256 != other_seed.ert_test_sha256
    )

    variant_dir = work_dir / "exp_b"
    variant_dir.mkdir(parents=True, exist_ok=True)
    test_path = variant_dir / f"{run1.module_name}-test.el"
    test_path.write_text(run1.ert_test_el, encoding="utf-8")

    # 1. Scaffold (0/N RED on @hole)
    mod_path = variant_dir / f"{run1.module_name}.el"
    mod_path.write_text(run1.scaffold_el, encoding="utf-8")
    scaffold_red = run_ert_suite(emacs_bin, mod_path, test_path, work_dir, "scaffold_red")

    # 2. Buggy fill: clobbers match-data
    mod_path.write_text(build_hole_fill_variant("buggy_match_data_clobber"), encoding="utf-8")
    buggy_md = run_ert_suite(emacs_bin, mod_path, test_path, work_dir, "buggy_md")

    # 3. Buggy fill: clobbers point
    mod_path.write_text(build_hole_fill_variant("buggy_point_clobber"), encoding="utf-8")
    buggy_pt = run_ert_suite(emacs_bin, mod_path, test_path, work_dir, "buggy_pt")

    # 4. Clean fill (N/N GREEN + 0 byte-compile warnings)
    mod_path.write_text(build_hole_fill_variant("clean_green"), encoding="utf-8")
    clean_green = run_ert_suite(emacs_bin, mod_path, test_path, work_dir, "clean_green")
    byte_compile = run_byte_compile_check(emacs_bin, mod_path, work_dir)

    # Optional secondary verification on Bloodmacs if binary exists
    bloodmacs_report: dict[str, Any]
    if bloodmacs_bin:
        bm_green = run_ert_suite(bloodmacs_bin, mod_path, test_path, work_dir, "bloodmacs_clean")
        bloodmacs_report = {"present": True, "binary": bloodmacs_bin, "clean_green": bm_green}
    else:
        bloodmacs_report = {"present": False, "status": "SKIPPED"}

    scaffold_ok = (
        scaffold_red.get("status") == "OK"
        and scaffold_red["passed"] == 0
        and scaffold_red["failed"] == run1.total_tests
        and scaffold_red["hole_failed"] == run1.total_tests
    )
    buggy_md_caught = (
        buggy_md.get("status") == "OK"
        and "flp-h15-invariant-preserves-match-data" in buggy_md["failed_tests"]
    )
    buggy_pt_caught = (
        buggy_pt.get("status") == "OK"
        and "flp-h15-invariant-preserves-point-and-buffer" in buggy_pt["failed_tests"]
    )
    clean_ok = (
        clean_green.get("status") == "OK"
        and clean_green["passed"] == run1.total_tests
        and clean_green["failed"] == 0
        and byte_compile.get("status") == "PASS"
    )
    passed = reproducible and scaffold_ok and buggy_md_caught and buggy_pt_caught and clean_ok
    return {
        "status": "PASS" if passed else "FAIL",
        "seed": seed,
        "reproducible_sha256": reproducible,
        "scaffold_sha256": run1.scaffold_sha256,
        "ert_test_sha256": run1.ert_test_sha256,
        "total_tests": run1.total_tests,
        "invariants_enabled": not planted_bad,
        "scaffold_red": scaffold_red,
        "buggy_match_data_clobber": buggy_md,
        "buggy_point_clobber": buggy_pt,
        "clean_green": clean_green,
        "byte_compile_clean_green": byte_compile,
        "checks": {
            "scaffold_0_of_n_hole_only": scaffold_ok,
            "buggy_match_data_caught": buggy_md_caught,
            "buggy_point_caught": buggy_pt_caught,
            "clean_n_of_n_and_0_warnings": clean_ok,
        },
        "bloodmacs": bloodmacs_report,
    }


# ---------------------------------------------------------------------------
# Experiment C: Lattix-style SQL architectural rules compiled into Live Pins
# ---------------------------------------------------------------------------


def _sql_quote(value: str) -> str:
    if not SAFE_SQL_IDENT_RE.match(value):
        raise ValueError(f"Unsafe SQL identifier/value: {value!r}")
    return "'" + value.replace("'", "''") + "'"


def compile_live_pin_sql(rule: dict[str, Any], planted_bad: bool = False) -> str:
    kind = rule["rule_kind"]
    if kind == "forbidden_reachable":
        source_sym = _sql_quote(rule["source_symbol"])
        target_sym = _sql_quote(rule["target_symbol"])
        edge_kinds = rule.get("edge_kinds", ["call", "hook", "advice", "funcall"])
        if planted_bad:
            # Deliberately broken rule: omits intermediate call edges so multi-hop
            # violations become invisible (false PASS).
            max_depth = 1
        else:
            max_depth = int(rule.get("max_depth", 16))
        kinds_sql = ", ".join(_sql_quote(k) for k in edge_kinds)
        return f"""WITH RECURSIVE reach(sym_id, sym_name, depth, chain, visited) AS (
    SELECT s.sym_id, s.name, 0, s.name, '|' || s.name || '|'
    FROM flp_symbols s
    WHERE s.name = {source_sym}
    UNION ALL
    SELECT d.sym_id, d.name, r.depth + 1,
           r.chain || ' -> ' || d.name,
           r.visited || d.name || '|'
    FROM reach r
    JOIN flp_edges e ON e.src_sym_id = r.sym_id
    JOIN flp_symbols d ON d.sym_id = e.dst_sym_id
    WHERE r.depth < {max_depth}
      AND e.edge_kind IN ({kinds_sql})
      AND instr(r.visited, '|' || d.name || '|') = 0
)
SELECT chain, depth
FROM reach
WHERE sym_name = {target_sym}
ORDER BY depth ASC, chain ASC"""

    if kind == "forbidden_direct_dep":
        target_unit = _sql_quote(rule["target_unit"])
        allowed_units = list(rule["allowed_units"])
        allowed_sql = ", ".join(_sql_quote(u) for u in allowed_units)
        return f"""SELECT us.name || ':' || ss.name || ' -> ' || ud.name || ':' || sd.name AS chain,
       1 AS depth
FROM flp_edges e
JOIN flp_symbols ss ON ss.sym_id = e.src_sym_id
JOIN flp_units us ON us.unit_id = ss.unit_id
JOIN flp_symbols sd ON sd.sym_id = e.dst_sym_id
JOIN flp_units ud ON ud.unit_id = sd.unit_id
WHERE ud.name = {target_unit}
  AND us.name NOT IN ({allowed_sql})
ORDER BY chain ASC"""

    raise ValueError(f"Unsupported Live Pin rule_kind: {kind}")


def create_flp_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE flp_units (
            unit_id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            path TEXT NOT NULL,
            layer TEXT NOT NULL,
            is_wrapper INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE flp_symbols (
            sym_id INTEGER PRIMARY KEY,
            unit_id INTEGER NOT NULL REFERENCES flp_units(unit_id),
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            visibility TEXT NOT NULL,
            UNIQUE(unit_id, name)
        );
        CREATE TABLE flp_edges (
            edge_id INTEGER PRIMARY KEY,
            src_sym_id INTEGER NOT NULL REFERENCES flp_symbols(sym_id),
            dst_sym_id INTEGER NOT NULL REFERENCES flp_symbols(sym_id),
            edge_kind TEXT NOT NULL,
            line_no INTEGER NOT NULL
        );
        CREATE TABLE flp_processes (
            proc_id INTEGER PRIMARY KEY,
            sym_id INTEGER NOT NULL UNIQUE REFERENCES flp_symbols(sym_id),
            entry_kind TEXT NOT NULL
        );
        CREATE TABLE flp_pins (
            pin_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            rule_kind TEXT NOT NULL,
            description TEXT NOT NULL,
            compiled_sql TEXT NOT NULL,
            severity TEXT NOT NULL
        );
        CREATE INDEX idx_flp_edges_src ON flp_edges(src_sym_id);
        CREATE INDEX idx_flp_edges_dst ON flp_edges(dst_sym_id);
        CREATE INDEX idx_flp_symbols_name ON flp_symbols(name);
        """
    )


def seed_clean_module_graph(conn: sqlite3.Connection) -> dict[str, int]:
    units = [
        (1, "ui-loop", "lisp/ui-loop.el", "ui", 0),
        (2, "ui-helpers", "lisp/ui-helpers.el", "ui", 0),
        (3, "vcs-sync", "lisp/vcs-sync.el", "service", 0),
        (4, "emacs-subr", "src/callproc.c", "runtime", 0),
        (5, "crypto-adapter", "lisp/crypto-adapter.el", "adapter", 1),
        (6, "crypto-backend", "lisp/crypto-backend.el", "dependency", 0),
        (7, "billing-service", "lisp/billing-service.el", "service", 0),
        (8, "app-service", "lisp/app-service.el", "service", 0),
    ]
    conn.executemany("INSERT INTO flp_units VALUES (?, ?, ?, ?, ?)", units)

    symbols = [
        (1, 1, "post-command-hook", "hook", "public"),
        (2, 2, "ui-refresh-helper", "defun", "internal"),
        (3, 2, "ui-format-buffer", "defun", "internal"),
        (4, 2, "ui-cycle-a", "defun", "internal"),
        (5, 2, "ui-cycle-b", "defun", "internal"),
        (6, 3, "git-status-sync", "defun", "internal"),
        (7, 4, "call-process", "subr", "public"),
        (8, 5, "crypto-adapter-seal", "defun", "public"),
        (9, 6, "crypto-backend-encrypt", "defun", "public"),
        (10, 6, "crypto-backend-pad", "defun", "internal"),
        (11, 7, "billing-charge", "defun", "public"),
        (12, 8, "app-save-token", "defun", "public"),
    ]
    conn.executemany("INSERT INTO flp_symbols VALUES (?, ?, ?, ?, ?)", symbols)

    edges = [
        (1, 1, 2, "hook", 12),
        (2, 2, 3, "call", 34),
        # Benign cycle proving recursive CTE cycle guard terminates cleanly
        (3, 4, 5, "call", 50),
        (4, 5, 4, "call", 60),
        (5, 2, 4, "call", 40),
        # Clean crypto wrapper architecture: app-service -> crypto-adapter -> crypto-backend
        (6, 12, 8, "call", 19),
        (7, 8, 9, "call", 28),
        (8, 9, 10, "call", 44),
        (9, 11, 8, "call", 71),
    ]
    conn.executemany("INSERT INTO flp_edges VALUES (?, ?, ?, ?, ?)", edges)
    conn.execute("INSERT INTO flp_processes VALUES (1, 1, 'ui-hook')")
    conn.commit()
    return {name: sid for sid, _, name, _, _ in symbols}


def evaluate_live_pins(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT pin_id, name, description, compiled_sql, severity FROM flp_pins ORDER BY pin_id"
    ).fetchall()
    t0 = time.perf_counter()
    results: list[dict[str, Any]] = []
    all_passed = True
    for pin_id, name, description, sql, severity in rows:
        pt0 = time.perf_counter()
        violations = conn.execute(sql).fetchall()
        p_ms = (time.perf_counter() - pt0) * 1000.0
        status = "PASS" if not violations else "FAIL"
        if violations:
            all_passed = False
        results.append(
            {
                "pin_id": pin_id,
                "name": name,
                "severity": severity,
                "description": description,
                "status": status,
                "violation_count": len(violations),
                "violations": [{"chain": v[0], "depth": v[1]} for v in violations],
                "elapsed_ms": round(p_ms, 3),
            }
        )
    total_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "overall_status": "PASS" if all_passed else "FAIL",
        "total_elapsed_ms": round(total_ms, 3),
        "pins": results,
    }


def run_experiment_c(planted_bad: bool = False) -> dict[str, Any]:
    conn = sqlite3.connect(":memory:")
    try:
        create_flp_schema(conn)
        sym = seed_clean_module_graph(conn)

        pin_specs = [
            {
                "pin_id": "PIN-01",
                "name": "no-call-process-from-post-command-hook",
                "rule_kind": "forbidden_reachable",
                "description": "No call-process reachable from post-command-hook",
                "source_symbol": "post-command-hook",
                "target_symbol": "call-process",
                "edge_kinds": ["call", "hook", "advice", "funcall"],
                "max_depth": 16,
                "severity": "error",
            },
            {
                "pin_id": "PIN-02",
                "name": "crypto-backend-adapter-boundary",
                "rule_kind": "forbidden_direct_dep",
                "description": "No direct calls to wrapped dependency crypto-backend outside crypto-adapter",
                "target_unit": "crypto-backend",
                "allowed_units": ["crypto-adapter", "crypto-backend"],
                "severity": "error",
            },
        ]

        for spec in pin_specs:
            sql = compile_live_pin_sql(spec, planted_bad=(planted_bad and spec["pin_id"] == "PIN-01"))
            conn.execute(
                "INSERT INTO flp_pins VALUES (?, ?, ?, ?, ?, ?)",
                (
                    spec["pin_id"],
                    spec["name"],
                    spec["rule_kind"],
                    spec["description"],
                    sql,
                    spec["severity"],
                ),
            )
        conn.commit()

        clean_eval = evaluate_live_pins(conn)

        # Inject planted 3-hop UI blocking violation + direct crypto-backend bypass
        conn.executemany(
            "INSERT INTO flp_edges VALUES (?, ?, ?, ?, ?)",
            [
                (100, sym["ui-refresh-helper"], sym["git-status-sync"], "call", 88),
                (101, sym["git-status-sync"], sym["call-process"], "call", 99),
                (102, sym["billing-charge"], sym["crypto-backend-encrypt"], "call", 112),
            ],
        )
        conn.commit()

        violated_eval = evaluate_live_pins(conn)

        pin1_after = next(p for p in violated_eval["pins"] if p["pin_id"] == "PIN-01")
        pin2_after = next(p for p in violated_eval["pins"] if p["pin_id"] == "PIN-02")

        expected_chain = "post-command-hook -> ui-refresh-helper -> git-status-sync -> call-process"
        expected_bypass = "billing-service:billing-charge -> crypto-backend:crypto-backend-encrypt"

        clean_ok = clean_eval["overall_status"] == "PASS" and clean_eval["total_elapsed_ms"] < 5.0
        pin1_caught = (
            pin1_after["status"] == "FAIL"
            and any(v["chain"] == expected_chain and v["depth"] == 3 for v in pin1_after["violations"])
        )
        pin2_caught = (
            pin2_after["status"] == "FAIL"
            and any(v["chain"] == expected_bypass for v in pin2_after["violations"])
            and all("crypto-adapter:" not in v["chain"] for v in pin2_after["violations"])
        )
        latency_ok = violated_eval["total_elapsed_ms"] < 5.0
        passed = clean_ok and pin1_caught and pin2_caught and latency_ok

        return {
            "status": "PASS" if passed else "FAIL",
            "planted_bad_mode": planted_bad,
            "clean_run": clean_eval,
            "violated_run": violated_eval,
            "checks": {
                "clean_pass_under_5ms": clean_ok,
                "pin1_caught_exact_3hop_chain": pin1_caught,
                "pin2_caught_exact_bypass_no_fp": pin2_caught,
                "violated_run_under_5ms": latency_ok,
            },
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="H15 PoC: fSynth branch-guided synthesis, @hole ERT TDD, and SQL Live Pins."
    )
    parser.add_argument("--out", type=Path, help="Optional JSON output report path.")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Negative control: break Live Pin + buffer invariants; must exit non-zero.",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Deterministic seed.")
    parser.add_argument("--emacs-bin", type=str, default=None, help="Path to GNU Emacs binary.")
    parser.add_argument("--bloodmacs-bin", type=str, default=None, help="Path to Bloodmacs binary.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    emacs_bin = resolve_emacs_bin(args.emacs_bin)
    bloodmacs_bin = resolve_bloodmacs_bin(args.bloodmacs_bin)

    with tempfile.TemporaryDirectory(prefix="flp_h15_") as tmp:
        work_dir = Path(tmp)
        exp_a = run_experiment_a(emacs_bin, args.seed, work_dir)
        exp_b = run_experiment_b(
            emacs_bin,
            bloodmacs_bin,
            args.seed,
            work_dir,
            planted_bad=args.planted_bad,
        )
        exp_c = run_experiment_c(planted_bad=args.planted_bad)

    overall_ok = (
        exp_a["status"] == "PASS"
        and exp_b["status"] == "PASS"
        and exp_c["status"] == "PASS"
    )
    report: dict[str, Any] = {
        "experiment": "H15",
        "title": "fSynth: Branch-Guided Buffer-State Synthesis + @hole ERT TDD + SQL Live Pins",
        "seed": args.seed,
        "planted_bad": args.planted_bad,
        "emacs_bin": emacs_bin,
        "bloodmacs_bin": bloodmacs_bin,
        "overall_status": "PASS" if overall_ok else "FAIL",
        "experiments": {
            "A_branch_guided_buffer_synthesis": exp_a,
            "B_hole_ert_tdd_invariants": exp_b,
            "C_sql_live_pins": exp_c,
        },
    }

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2))
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
