#!/usr/bin/env python3
"""PoC-H4: Interactive PTY (-nw) Differential Cell + ANSI SGR + Cursor + *Messages* Audit.

Drives identical keystroke journeys on BOTH GNU Emacs 32.0.50 (-Q -nw) and Bloodmacs (-Q -nw)
via capture-tui.py, comparing:
  - visible screen text & mode-line
  - ANSI SGR color-run richness (syntax highlighting parity)
  - cursor (row, col) exact coordinates
  - *Messages* / *Warnings* / *Backtrace* error cleanliness
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORACLE_BIN = ROOT / "artifacts/oracle/install/bin/emacs"
CAP_SCRIPT = ROOT / ".agents/skills/bloodmacs-debug/scripts/capture-tui.py"
SGR_RE = re.compile(r"\x1b\[[0-9;]*m")


def run_capture(extra_args: str, keys: str, wait: int = 4) -> dict[str, Any]:
    cmd = [
        "nice", "-n", "19", "python3", str(CAP_SCRIPT),
        "--bloodmacs", str(BM_BIN),
        "--emacs", str(ORACLE_BIN),
        "--extra-args", extra_args,
        "--wait", str(wait),
        "--inspect",
    ]
    if keys:
        cmd.extend(["--keys", keys])
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise RuntimeError(f"capture-tui failed ({p.returncode}): {p.stderr[:300]}")
    return json.loads(p.stdout)


def sgr_count(ansi_lines: list[str]) -> int:
    return sum(len(SGR_RE.findall(l)) for l in ansi_lines)


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out_pos", nargs="?", help="Optional output JSON path")
    ap.add_argument("--out", help="Output JSON path")
    ap.add_argument("--strict", action="store_true", help="Exit 2 on any cursor, menu-bar/text, mode-line, error, or startup stall divergence")
    ns = ap.parse_args()

    sample = tempfile.mktemp(prefix="bm_h4_", suffix=".el")
    try:
        with open(sample, "w") as f:
            f.write(
                ";; Sample Elisp file for differential TUI audit\n"
                "(defun h4-add (a b)\n"
                "  \"Add A and B.\"\n"
                "  (if (and (integerp a) (integerp b))\n"
                "      (+ a b)\n"
                "    0))\n"
            )

        scenarios = [
            ("elisp_fontlock_and_motion", f"-Q {sample}", "C-n,C-n,C-f,C-f"),
            ("mx_minibuffer_cancel", f"-Q {sample}", "M-x,TEXT:emacs-ver,C-g"),
            ("isearch_and_cancel", f"-Q {sample}", "C-s,TEXT:integerp,C-g"),
        ]
        results = []
        strict_failures: list[str] = []
        for name, extra, keys in scenarios:
            cap = run_capture(extra, keys)
            ora = cap["oracle_emacs"]
            bm = cap["bloodmacs"]
            oscr = ora.get("final_screen") or ora.get("initial_screen") or {}
            bscr = bm.get("final_screen") or bm.get("initial_screen") or {}
            om = oscr.get("meta") or {}
            bm_m = bscr.get("meta") or {}
            o_cur = [om.get("cursor_x"), om.get("cursor_y")]
            b_cur = [bm_m.get("cursor_x"), bm_m.get("cursor_y")]
            o_sgr = oscr.get("sgr_rich_count", 0)
            b_sgr = bscr.get("sgr_rich_count", 0)
            o_sgr_u = oscr.get("sgr_unique_count", 0)
            b_sgr_u = bscr.get("sgr_unique_count", 0)
            o_insp = ora.get("inspect_sexp") or ""
            b_insp = bm.get("inspect_sexp") or ""
            o_all_lines = oscr.get("plain_lines") or []
            b_all_lines = bscr.get("plain_lines") or []
            o_lines = o_all_lines[:6]
            b_lines = b_all_lines[:6]
            text_diffs = [
                {"row": i, "ora": o_lines[i], "bm": b_lines[i]}
                for i in range(min(len(o_lines), len(b_lines)))
                if o_lines[i].rstrip() != b_lines[i].rstrip()
            ]
            bm_echo = b_all_lines[-1].rstrip() if b_all_lines else ""
            bm_ml = b_all_lines[-2].rstrip() if len(b_all_lines) >= 2 else ""
            rec = {
                "scenario": name,
                "cursor_ora": o_cur,
                "cursor_bm": b_cur,
                "cursor_match": o_cur == b_cur,
                "sgr_rich_ora": o_sgr,
                "sgr_rich_bm": b_sgr,
                "sgr_unique_ora": o_sgr_u,
                "sgr_unique_bm": b_sgr_u,
                "top6_text_diffs": text_diffs,
                "bm_mode_line": bm_ml,
                "bm_echo": bm_echo,
                "bm_has_backtrace": "(backtrace . \"\")" not in b_insp and "(backtrace ." in b_insp,
                "bm_has_warnings": "(warnings . \"\")" not in b_insp and "(warnings ." in b_insp,
                "ora_first_render_ms": ora.get("first_render_ms"),
                "bm_first_render_ms": bm.get("first_render_ms"),
                "key_steps_ora": ora.get("key_steps", []),
                "key_steps_bm": bm.get("key_steps", []),
            }
            results.append(rec)
            print(
                f"[{name}] cursor_match={rec['cursor_match']} (ORA={o_cur} BM={b_cur}) | "
                f"SGR_rich ORA={o_sgr}(u={o_sgr_u}) BM={b_sgr}(u={b_sgr_u}) | "
                f"text_diffs={len(text_diffs)} | "
                f"first_render ORA={rec['ora_first_render_ms']}ms BM={rec['bm_first_render_ms']}ms",
                flush=True,
            )
            if not rec["cursor_match"]:
                strict_failures.append(f"{name}: cursor mismatch ORA={o_cur} BM={b_cur}")
            if text_diffs:
                strict_failures.append(f"{name}: top6_text_diffs={text_diffs}")
            if rec["bm_has_backtrace"]:
                strict_failures.append(f"{name}: backtrace present")
            if "Wrong type argument" in bm_echo:
                strict_failures.append(f"{name}: error in echo area: {bm_echo!r}")
            if "-%-" in bm_ml or "-U::" in bm_ml:
                strict_failures.append(f"{name}: broken mode-line: {bm_ml!r}")
            if (
                rec["ora_first_render_ms"] is not None
                and rec["bm_first_render_ms"] is not None
                and rec["bm_first_render_ms"] > rec["ora_first_render_ms"] + 40.0
            ):
                strict_failures.append(
                    f"{name}: startup stall BM={rec['bm_first_render_ms']}ms > ORA={rec['ora_first_render_ms']}ms + 40ms"
                )

        out_arg = ns.out or ns.out_pos
        if out_arg:
            out_p = pathlib.Path(out_arg)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps({"scenarios": results}, indent=2))
            print(f"Wrote interactive TUI diff report to {out_p}")
        if ns.strict and strict_failures:
            for fmsg in strict_failures:
                print(f"STRICT FAIL: {fmsg}", file=sys.stderr)
            return 2
    finally:
        if os.path.exists(sample):
            os.remove(sample)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
