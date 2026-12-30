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
            # Compare first 6 buffer lines verbatim
            o_lines = (oscr.get("plain_lines") or [])[:6]
            b_lines = (bscr.get("plain_lines") or [])[:6]
            text_diffs = [
                {"row": i, "ora": o_lines[i], "bm": b_lines[i]}
                for i in range(min(len(o_lines), len(b_lines)))
                if o_lines[i].rstrip() != b_lines[i].rstrip()
            ]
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

        if len(sys.argv) > 1:
            out_p = pathlib.Path(sys.argv[1])
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps({"scenarios": results}, indent=2))
            print(f"Wrote interactive TUI diff report to {out_p}")
    finally:
        if os.path.exists(sample):
            os.remove(sample)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
