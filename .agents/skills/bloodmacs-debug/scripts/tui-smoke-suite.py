#!/usr/bin/env python3
"""Automated differential interactive TUI test suite on warmed Emacs (-nw).

Runs identical real-world interactive user scenarios on BOTH warmed Oracle Emacs
and warmed Bloodmacs inside isolated 120x35 tmux PTYs, using temporary files in /tmp
so user files and repository state are never mutated.

Dual-Oracle Contract:
  --emacs      : GNU Emacs 32.0.50 (--without-x) for Vanilla `-Q -nw`
  --doom-emacs : system Emacs (default `/usr/bin/emacs` if executable else `--emacs`) for Doom `-nw`

Modes:
  --mode vanilla : `-Q -nw` core interactive parity (9 scenarios)
  --mode doom    : real `~/.config/emacs` + `~/.config/doom` `-nw` (19 scenarios)
  --mode all     : runs both vanilla and doom suites

Exit codes:
  0 : completed (and all requested strict gates passed)
  1 : --strict or --oracle-strict failed (or tmux missing)
  2 : --planted-bad negative calibration triggered
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path("/home/veschin/work/bloodmacs")
DEFAULT_BM = ROOT / "artifacts/tools/bloodmacs"
DEFAULT_EMACS = ROOT / "artifacts/oracle/install/bin/emacs"
DEFAULT_SYS_EMACS = Path("/usr/bin/emacs")
SGR_RE = re.compile(r"\x1b\[[0-9;]*m")


def tmux_run(args: list[str], timeout: float = 5.0) -> subprocess.CompletedProcess:
    return subprocess.run(["tmux", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)


class TuiHarness:
    def __init__(self, binary: Path, extra_args: list[str], cols: int, rows: int, tag: str):
        self.binary = binary
        self.extra_args = extra_args
        self.cols = cols
        self.rows = rows
        self.session = f"bm_smoke_{tag}_{os.getpid()}"
        self.boot_ms: float | None = None

    @property
    def target(self) -> str:
        return f"={self.session}"

    @property
    def pane_target(self) -> str:
        return f"={self.session}:"

    def start(self, wait_sec: float) -> bool:
        tmux_run(["kill-session", "-t", self.target])
        cmd = "TERM=xterm-256color " + " ".join(shlex.quote(a) for a in [str(self.binary), "-nw", *self.extra_args])
        t0 = time.monotonic()
        r = tmux_run(["new-session", "-d", "-s", self.session, "-x", str(self.cols), "-y", str(self.rows), cmd])
        if r.returncode != 0:
            return False
        deadline = t0 + wait_sec
        while time.monotonic() < deadline:
            lines = self.plain_lines()
            if any(ln.strip() for ln in lines):
                self.boot_ms = round((time.monotonic() - t0) * 1000.0, 2)
                time.sleep(0.5)
                return True
            if self.is_dead():
                return False
            time.sleep(0.1)
        return False

    def stop(self) -> None:
        tmux_run(["kill-session", "-t", self.target])

    def is_dead(self) -> bool:
        hs = tmux_run(["has-session", "-t", self.target])
        if hs.returncode != 0:
            return True
        r = tmux_run(["display-message", "-t", self.pane_target, "-p", "#{pane_dead}"])
        return r.returncode != 0 or r.stdout.strip() == "1"

    def cursor(self) -> tuple[int, int]:
        r = tmux_run(["display-message", "-t", self.pane_target, "-p", "#{cursor_x}\t#{cursor_y}"])
        if r.returncode != 0:
            return (-1, -1)
        p = r.stdout.strip().split("\t")
        if len(p) != 2:
            return (-1, -1)
        return (int(p[0]), int(p[1]))

    def plain_lines(self) -> list[str]:
        return tmux_run(["capture-pane", "-t", self.pane_target, "-p"]).stdout.splitlines()

    def ansi_text(self) -> str:
        return tmux_run(["capture-pane", "-t", self.pane_target, "-p", "-e"]).stdout

    def resize(self, cols: int, rows: int) -> bool:
        r = tmux_run(["resize-window", "-t", self.pane_target, "-x", str(cols), "-y", str(rows)])
        return r.returncode == 0

    def send(self, *keys: str, delay: float = 0.25) -> None:
        for k in keys:
            if k.startswith("TEXT:"):
                tmux_run(["send-keys", "-t", self.pane_target, "-l", k[5:]])
            else:
                tmux_run(["send-keys", "-t", self.pane_target, k])
            time.sleep(delay)

    def quit_cleanly(self, timeout: float = 4.0) -> bool:
        self.send("C-g", "C-g", delay=0.15)
        self.send("C-x", "C-c", delay=0.4)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.is_dead():
                return True
            last = (self.plain_lines() or [""])[-1].lower()
            if "yes or no" in last:
                self.send("TEXT:yes", "Enter", delay=0.25)
            elif "save file" in last:
                self.send("TEXT:n", delay=0.25)
            elif "y or n" in last or "really exit" in last or "quit emacs" in last or "quit doom" in last or "modified buffers exist" in last or "kill anyway" in last:
                self.send("TEXT:y", delay=0.25)
            elif "minibuffer" in last or "find file:" in last or "m-x" in last or "eval:" in last:
                self.send("C-g", "C-g", delay=0.15)
                self.send("C-x", "C-c", delay=0.35)
            time.sleep(0.15)
        return self.is_dead()


def count_sgr(ansi: str) -> tuple[int, int]:
    codes = SGR_RE.findall(ansi)
    rich = [c for c in codes if c not in ("\x1b[m", "\x1b[0m", "\x1b[39;49m")]
    return len(rich), len(set(rich))


FALLBACK_ML_RE = re.compile(r"L\d+\s+C\d+\s+\(Emacs\)")


def eval_mode_line_real(ml_line: str, expected_token: str | None, require_visible: bool) -> dict:
    has_fallback = bool(FALLBACK_ML_RE.search(ml_line)) or ("(Emacs)" in ml_line and "-UUU:" in ml_line)
    if require_visible:
        ok = bool(ml_line) and (expected_token is None or expected_token in ml_line) and (not has_fallback)
    else:
        ok = not has_fallback
    return {
        "pass": ok,
        "detail": (ml_line.strip()[:100] if ml_line else "<hidden by hide-mode-line-mode>"),
    }


def eval_doom_banner_centered(lines: list[str]) -> dict:
    banner_line = next((ln for ln in lines if "=================" in ln), "")
    leading_spaces = len(banner_line) - len(banner_line.lstrip(" ")) if banner_line else 0
    return {
        "pass": leading_spaces >= 10,
        "detail": f"banner_leading_cols={leading_spaces} (expected >=10 on 120-col TTY)",
    }


def eval_doom_buttons_and_hints(full_text: str) -> dict:
    has_items = "Recently opened files" in full_text
    has_hints = ("SPC f r" in full_text) or ("SPC q l" in full_text)
    return {
        "pass": has_items and has_hints,
        "detail": f"items_visible={has_items}, shortcut_hints_visible={has_hints}",
    }


def eval_ansi_faces(rich_cnt: int, rich_uniq: int, min_cnt: int, min_uniq: int) -> dict:
    return {
        "pass": rich_cnt >= min_cnt and rich_uniq >= min_uniq,
        "detail": f"rich_sgr={rich_cnt}, unique_sgr={rich_uniq}",
    }


def eval_doom_leader_spc(pre_text: str, post_text: str, echo_spc: str) -> dict:
    spc_undef = "is undefined" in echo_spc.lower()
    tokens = ("+file", "+buffer", "+code", "which-key")
    newly_shown = any((tok in post_text.lower()) and (tok not in pre_text.lower()) for tok in tokens)
    spc_prefix = ("SPC-" in echo_spc) and ("SPC-" not in pre_text)
    leader_signal = spc_prefix or newly_shown
    return {
        "pass": (not spc_undef) and leader_signal,
        "detail": f"echo={echo_spc.strip()[:90]!r}, leader_popup={leader_signal}",
    }


def eval_dashboard_ret(pre_lines: list[str], pre_cursor: tuple[int, int], post_lines: list[str], post_cursor: tuple[int, int], echo_ret: str) -> dict:
    ret_low = echo_ret.strip().lower()
    ret_err = (
        ("no search pattern" in ret_low)
        or ("is undefined" in ret_low)
        or ("error" in ret_low)
        or ("void" in ret_low)
        or ("wrong-type" in ret_low)
    )
    pre_body = pre_lines[:-1] if len(pre_lines) > 1 else pre_lines
    post_body = post_lines[:-1] if len(post_lines) > 1 else post_lines
    echo_meaningful = bool(ret_low) and (ret_low != "quit")
    positive_effect = (post_body != pre_body) or (post_cursor != pre_cursor) or echo_meaningful
    return {
        "pass": (not ret_err) and positive_effect,
        "detail": f"echo={echo_ret.strip()[:70]!r}, changed={positive_effect}",
    }


def eval_edit_undo_save(disk_text: str, keep_tok: str, undo_tok: str, ml_line: str = "") -> dict:
    saved = keep_tok in disk_text
    undone = undo_tok not in disk_text
    first_ln = (disk_text.splitlines() or [""])[0]
    extra = f", ml={ml_line.strip()[:50]!r}" if ml_line else ""
    return {
        "pass": saved and undone,
        "detail": f"first_line={first_ln!r} (saved={saved}, undo={undone}){extra}",
    }


def eval_doom_magit_status(magit_text: str, magit_last: str) -> dict:
    low_last = magit_last.lower()
    low_text = magit_text.lower()
    err_tokens = ("is undefined", "no match", "symbol's value as variable is void", "wrong-type-argument", "invalid-function")
    magit_err = any(e in low_last for e in ("is undefined", "no match", "error", "void", "wrong-type")) or any(
        e in low_text for e in err_tokens
    )
    has_hdr = ("Head:" in magit_text) or ("magit: bloodmacs" in low_text)
    return {
        "pass": bool(has_hdr and not magit_err),
        "detail": f"has_hdr={has_hdr}, last={magit_last.strip()[:60]!r}",
    }


def eval_doom_dired_open(dired_lines: list[str], dired_text: str, dired_last: str) -> dict:
    low_last = dired_last.lower()
    dired_err = any(e in low_last for e in ("is undefined", "error", "void", "wrong-type", "no such file"))
    has_header = ("/tmp:" in dired_text) or (bool(dired_lines) and "tmp" in dired_lines[0])
    # Accept both classic Dired (`total N` / POSIX mode bits, optional Dirvish `▸ ` overlay chevron) and Dirvish `..`
    has_classic = bool(re.search(r"(^|\n)\s*(?:[▸▾]\s+)?(total\s+\d+|[-dclpsb][-rwxstST]{9}\s+\d+)", dired_text))
    has_dirvish = bool(re.search(r"(^|\n)[^\n]*\s\.\.(\s|$)", dired_text)) and (
        sum(1 for ln in dired_lines[1:-2] if ln.strip()) >= 3
    )
    has_tmp = has_header and (has_classic or has_dirvish)
    return {
        "pass": bool(has_tmp and not dired_err),
        "detail": f"has_tmp_listing={has_tmp}, last={dired_last.strip()[:60]!r}",
    }


def eval_doom_org_fold(org_open: str, org_tab1: str, org_tab2: str, last1: str, last2: str) -> dict:
    l1, l2 = last1.lower(), last2.lower()
    org_err = any(e in l1 or e in l2 for e in ("is undefined", "error", "void", "wrong-type", "missing spec"))
    vis0 = "Body line secret" in org_open
    vis1 = "Body line secret" in org_tab1
    vis2 = "Body line secret" in org_tab2
    toggled = (vis0 != vis1) or (vis1 != vis2)
    return {
        "pass": bool(toggled and not org_err),
        "detail": f"init_vis={vis0}, toggled={toggled}, last={last2.strip()[:50]!r}",
    }


def eval_doom_treesit_rust(rs_text: str, rs_last: str) -> dict:
    rs_loaded = ("fn main()" in rs_text) and ("let x = 1;" in rs_text)
    low = rs_last.lower()
    rs_err = any(e in low for e in ("error", "void", "wrong-type", "invalid-function", "minibuffer must be active"))
    st = rs_last.strip()
    ts_ok = (st == "t") or st.startswith("t ")
    return {
        "pass": bool(rs_loaded and ts_ok and not rs_err),
        "detail": f"rs_loaded={rs_loaded}, ts_rust={st[:60]!r}",
    }


def run_vanilla_suite(binary: Path, tag: str, wait_sec: float) -> dict:
    if not (binary.exists() and os.access(binary, os.X_OK)):
        return {"ok": False, "error": "binary_missing", "passed": 0, "total": 0, "scenarios": {}}

    tmp = Path(tempfile.mkdtemp(prefix=f"bm_smoke_van_{tag}_"))
    h: TuiHarness | None = None
    results: dict[str, dict] = {}
    try:
        test_file = tmp / "sample.txt"
        test_file.write_text("alpha line one\nbeta needle_xyz here\ngamma line three\n", encoding="utf-8")
        h = TuiHarness(binary, ["-Q", str(test_file)], 120, 35, f"van_{tag}")
        booted = h.start(wait_sec)
        lines = h.plain_lines()
        ansi = h.ansi_text()
        rich_cnt, rich_uniq = count_sgr(ansi)

        # 1. Boot & file visible
        has_content = any("alpha line one" in ln for ln in lines) and any("needle_xyz" in ln for ln in lines)
        results["boot_and_open_file"] = {
            "pass": bool(booted and has_content),
            "boot_ms": h.boot_ms,
            "detail": f"boot_ms={h.boot_ms}, file_visible={has_content}",
        }

        if not booted:
            return {"ok": False, "passed": 0, "total": 1, "boot_ms": None, "scenarios": results}

        # 2. Mode-line uses real format-mode-line (not fallback "(Emacs)")
        ml_line = lines[-2] if len(lines) >= 2 else ""
        results["mode_line_real"] = eval_mode_line_real(ml_line, "sample.txt", require_visible=True)

        # 3. ANSI styling (at least inverse mode-line + colors/attributes)
        results["ansi_sgr_present"] = eval_ansi_faces(rich_cnt, rich_uniq, min_cnt=2, min_uniq=1)

        # 4. M-x emacs-version
        h.send("Escape", "x", delay=0.25)
        h.send("TEXT:emacs-version", "Enter", delay=0.35)
        echo_after_mx = (h.plain_lines() or [""])[-1]
        mx_ok = ("32.0.50" in echo_after_mx) or ("Emacs" in echo_after_mx) or ("Bloodmacs" in echo_after_mx)
        results["minibuffer_mx"] = {
            "pass": mx_ok,
            "detail": f"echo={echo_after_mx.strip()[:90]!r}",
        }

        # 5. Isearch forward (`C-s needle_xyz Enter`)
        h.send("C-g", delay=0.2)
        h.send("Escape", "<", delay=0.2)
        c_before = h.cursor()
        base_row = c_before[1]
        h.send("C-s", "TEXT:needle_xyz", "Enter", delay=0.3)
        c_after = h.cursor()
        results["isearch_forward"] = {
            "pass": (c_after[1] == base_row + 1) and (c_after[0] >= 5),
            "detail": f"cursor {c_before} -> {c_after} (expected row={base_row + 1}, col>=5)",
        }

        # 6. Edit, undo, and save (`C-x C-s`) verified on disk
        h.send("Escape", "<", delay=0.2)
        h.send("TEXT:EDITED_", delay=0.2)
        h.send("Left", "Right", delay=0.15)
        h.send("TEXT:TEMP_", delay=0.2)
        h.send("C-_", delay=0.25)
        h.send("C-x", "C-s", delay=0.45)
        disk_text = test_file.read_text("utf-8", errors="replace")
        results["edit_undo_save"] = eval_edit_undo_save(disk_text, "EDITED_", "TEMP_")

        # 6b. Menu-bar parity in -Q -nw
        has_menubar = bool(lines) and ("File" in lines[0] and "Edit" in lines[0] and "Help" in lines[0])
        results["menu_bar_rendered"] = {
            "pass": has_menubar,
            "detail": f"row0={lines[0].strip()[:60]!r}" if lines else "empty",
        }

        # 7. Window split (`C-x 2`, `C-x o`, `C-x 1`)
        h.send("C-x", "2", delay=0.35)
        lines_split = h.plain_lines()
        ml_count_split = sum(1 for ln in lines_split if "sample.txt" in ln and ("-" in ln or "UUU" in ln or "%" in ln))
        h.send("C-x", "o", delay=0.25)
        c_other = h.cursor()
        h.send("C-x", "1", delay=0.35)
        lines_unsplit = h.plain_lines()
        ml_count_unsplit = sum(1 for ln in lines_unsplit if "sample.txt" in ln and ("-" in ln or "UUU" in ln or "%" in ln))
        results["window_splits"] = {
            "pass": ml_count_split >= 2 and ml_count_unsplit == 1,
            "detail": f"mode_lines split={ml_count_split}, unsplit={ml_count_unsplit}, cursor_after_other={c_other}",
        }

        # 8. Clean quit (`C-x C-c`)
        quit_ok = h.quit_cleanly(timeout=3.0)
        results["clean_quit"] = {
            "pass": quit_ok,
            "detail": f"exited_cleanly={quit_ok}",
        }
    finally:
        if h is not None:
            h.stop()
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for v in results.values() if v["pass"])
    return {
        "ok": passed == len(results),
        "passed": passed,
        "total": len(results),
        "boot_ms": h.boot_ms if h is not None else None,
        "scenarios": results,
    }


def run_doom_suite(binary: Path, tag: str, wait_sec: float, boot_budget_ms: float = 5000.0) -> dict:
    if not (binary.exists() and os.access(binary, os.X_OK)):
        return {"ok": False, "error": "binary_missing", "passed": 0, "total": 0, "scenarios": {}}

    tmp = Path(tempfile.mkdtemp(prefix=f"bm_smoke_doom_{tag}_"))
    h: TuiHarness | None = None
    results: dict[str, dict] = {}
    try:
        note_file = tmp / "note.txt"
        note_file.write_text("DOOM_INIT_LINE\nneedle_doom here\nthird line\n", encoding="utf-8")
        h = TuiHarness(binary, [], 120, 35, f"doom_{tag}")
        booted = h.start(wait_sec)
        if booted:
            time.sleep(1.0)
        lines = h.plain_lines()
        ansi = h.ansi_text()
        full_text = "\n".join(lines)
        rich_cnt, rich_uniq = count_sgr(ansi)

        # 1. Boot within budget and real dashboard banner visible (not just "*doom*" in a mode-line)
        has_banner = ("E M A C S" in full_text) or ("Recently opened files" in full_text)
        results["boot_doom_first_frame"] = {
            "pass": bool(booted and has_banner and (h.boot_ms or 99999) <= boot_budget_ms),
            "boot_ms": h.boot_ms,
            "detail": f"boot_ms={h.boot_ms} (budget={boot_budget_ms}), banner_visible={has_banner}",
        }
        if not booted:
            return {"ok": False, "passed": 0, "total": 1, "boot_ms": None, "scenarios": results}

        # 2. Banner centering (leading spaces >= 10 on 120-col screen)
        results["dashboard_centered"] = eval_doom_banner_centered(lines)

        # 3. Dashboard buttons AND shortcut hints (`SPC f r`, `SPC q l`)
        results["dashboard_buttons_and_hints"] = eval_doom_buttons_and_hints(full_text)

        # 4. Rich ANSI colors/faces
        results["ansi_faces_and_colors"] = eval_ansi_faces(rich_cnt, rich_uniq, min_cnt=10, min_uniq=3)

        # 5. Real Doom mode-line (reject hardcoded fallback regardless of L/C; require dashboard content rendered)
        ml_line = next((ln for ln in lines if "*doom*" in ln or "(Emacs)" in ln), "")
        ml_res = eval_mode_line_real(ml_line, expected_token=None, require_visible=False)
        ml_res["pass"] = bool(ml_res["pass"] and has_banner)
        results["mode_line_real"] = ml_res

        # 6. Dashboard navigation (`Down` / `j` moves cursor across buttons)
        c0 = h.cursor()
        h.send("Down", delay=0.35)
        c1 = h.cursor()
        h.send("j", delay=0.35)
        c2 = h.cursor()
        moved = (c1 != c0) or (c2 != c1)
        results["dashboard_navigation"] = {
            "pass": moved,
            "detail": f"cursor init={c0} -> Down={c1} -> j={c2}",
        }

        # 7. Doom leader key `SPC` (verify leader tokens appear NEWLY after pressing Space)
        h.send("C-g", delay=0.2)
        pre_spc_text = "\n".join(h.plain_lines())
        h.send("Space", delay=0.7)
        lines_spc = h.plain_lines()
        echo_spc = (lines_spc or [""])[-1]
        text_spc = "\n".join(lines_spc)
        results["doom_leader_spc"] = eval_doom_leader_spc(pre_spc_text, text_spc, echo_spc)
        h.send("C-g", delay=0.2)

        # 8. M-x emacs-version
        h.send("M-x", delay=0.45)
        h.send("TEXT:emacs-version", delay=0.55)
        h.send("Enter", delay=0.65)
        echo_mx = (h.plain_lines() or [""])[-1]
        mx_ok = (
            ("31.1" in echo_mx)
            or ("32.0.50" in echo_mx)
            or ("Emacs" in echo_mx)
            or ("Bloodmacs" in echo_mx)
        )
        results["minibuffer_mx"] = {
            "pass": mx_ok,
            "detail": f"echo={echo_mx.strip()[:90]!r}",
        }

        # 9. Dashboard RET button activation (must have positive effect AND zero error)
        h.send("C-g", delay=0.2)
        pre_ret_lines = h.plain_lines()
        pre_ret_cursor = h.cursor()
        h.send("Enter", delay=0.6)
        post_ret_lines = h.plain_lines()
        post_ret_cursor = h.cursor()
        echo_ret = (post_ret_lines or [""])[-1]
        results["dashboard_ret_button"] = eval_dashboard_ret(
            pre_ret_lines, pre_ret_cursor, post_ret_lines, post_ret_cursor, echo_ret
        )

        # 10. Open temp file, Evil insert + undo boundary + TEMP_ + undo (`u`) + save (`C-x C-s`), verify on disk
        h.send("C-g", "C-g", delay=0.2)
        h.send("C-x", "C-f", delay=0.45)
        h.send(f"TEXT:{note_file}", delay=0.45)
        h.send("Enter", delay=0.75)
        h.send("i", delay=0.25)
        h.send("TEXT:DOOM_OK_", delay=0.25)
        h.send("Escape", delay=0.3)
        h.send("a", delay=0.25)
        h.send("TEXT:TEMP_", delay=0.25)
        h.send("Escape", delay=0.3)
        h.send("u", delay=0.35)
        h.send("C-x", "C-s", delay=0.55)
        disk_text = note_file.read_text("utf-8", errors="replace")
        file_ml = next((ln for ln in h.plain_lines() if "note.txt" in ln), "")
        results["doom_edit_undo_save"] = eval_edit_undo_save(disk_text, "DOOM_OK_", "TEMP_", file_ml)

        # 11. Isearch forward in temp file (`C-s needle_doom Enter`)
        h.send("Escape", "<", delay=0.25)
        c_before_is = h.cursor()
        h.send("C-s", "TEXT:needle_doom", delay=0.35)
        h.send("Enter", delay=0.35)
        c_after_is = h.cursor()
        echo_is = (h.plain_lines() or [""])[-1]
        is_err = "failing isearch" in echo_is.lower() or "error" in echo_is.lower()
        results["doom_isearch"] = {
            "pass": (c_after_is != c_before_is) and (not is_err),
            "detail": f"cursor {c_before_is} -> {c_after_is}, echo={echo_is.strip()[:60]!r}",
        }

        # 12. Window splits (`C-x 2`, `C-x o`, `C-x 1`)
        h.send("C-g", delay=0.2)
        h.send("C-x", "2", delay=0.45)
        lines_split = h.plain_lines()
        ml_split = sum(1 for ln in lines_split if "note.txt" in ln and "(Emacs)" not in ln)
        h.send("C-x", "o", delay=0.3)
        c_other = h.cursor()
        h.send("C-x", "1", delay=0.45)
        lines_unsplit = h.plain_lines()
        ml_unsplit = sum(1 for ln in lines_unsplit if "note.txt" in ln and "(Emacs)" not in ln)
        results["doom_window_splits"] = {
            "pass": (ml_split >= 2) and (ml_unsplit == 1),
            "detail": f"note_mode_lines split={ml_split}, unsplit={ml_unsplit}, cursor_other={c_other}",
        }

        # 13. Resize / SIGWINCH (`100x30` -> `120x35`) keeps editor alive and responsive
        r1 = h.resize(100, 30)
        time.sleep(0.35)
        alive_small = not h.is_dead()
        r2 = h.resize(120, 35)
        time.sleep(0.35)
        alive_back = not h.is_dead()
        has_content_after = any("note.txt" in ln or "DOOM_OK_" in ln for ln in h.plain_lines())
        results["doom_resize_sigwinch"] = {
            "pass": bool(r1 and r2 and alive_small and alive_back and has_content_after),
            "detail": f"r1={r1}, r2={r2}, alive_small={alive_small}, alive_back={alive_back}, content={has_content_after}",
        }

        # 14. Cancel open prompt with `C-g` (handles both plain minibuffer and Vertico `N/M M-x` lines)
        h.send("M-x", delay=0.45)
        open_lines = h.plain_lines()
        mx_re = re.compile(r"\bM-x\b")
        open_match = next((ln.strip() for ln in open_lines if mx_re.search(ln)), "")
        prompt_open = bool(open_match)
        h.send("C-g", delay=0.35)
        closed_lines = h.plain_lines()
        closed_last = (closed_lines or [""])[-1]
        prompt_closed = not any(mx_re.search(ln) for ln in closed_lines)
        results["doom_cancel_cg"] = {
            "pass": prompt_open and prompt_closed,
            "detail": f"open={open_match[:45]!r} -> after_cg={closed_last.strip()[:45]!r}",
        }

        # 15. Magit status on /home/veschin/work/bloodmacs via M-x magit-status
        h.send("C-g", "C-g", delay=0.2)
        h.send("C-x", "C-f", delay=0.45)
        h.send(f"TEXT:{ROOT}/AGENTS.md", delay=0.35)
        h.send("Enter", delay=0.9)
        h.send("M-x", delay=0.45)
        h.send("TEXT:magit-status", delay=0.45)
        h.send("Enter", delay=1.8)
        magit_lines = h.plain_lines()
        magit_text = "\n".join(magit_lines)
        magit_last = (magit_lines or [""])[-1]
        results["doom_magit_status"] = eval_doom_magit_status(magit_text, magit_last)
        h.send("q", delay=0.4)

        # 16. Dired open /tmp (C-x d //tmp Enter)
        h.send("C-g", "C-g", delay=0.2)
        h.send("C-x", "d", delay=0.45)
        h.send("TEXT://tmp", delay=0.35)
        h.send("Enter", delay=1.2)
        dired_lines = h.plain_lines()
        dired_text = "\n".join(dired_lines)
        dired_last = (dired_lines or [""])[-1]
        results["doom_dired_open"] = eval_doom_dired_open(dired_lines, dired_text, dired_last)

        # 17. Org-mode TAB folding/unfolding (org-cycle)
        org_file = tmp / "sample.org"
        org_file.write_text("* Heading 1\nBody line secret\n* Heading 2\n", encoding="utf-8")
        h.send("C-g", "C-g", delay=0.2)
        h.send("C-x", "C-f", delay=0.45)
        h.send(f"TEXT:{org_file}", delay=0.45)
        h.send("Enter", delay=1.0)
        h.send("M-<", delay=0.2)
        org_open_text = "\n".join(h.plain_lines())
        h.send("Tab", delay=0.45)
        org_after_tab1 = "\n".join(h.plain_lines())
        org_last1 = (h.plain_lines() or [""])[-1]
        # Org may start folded (CHILDREN/OVERVIEW) or unfolded; toggle twice to verify state change
        h.send("Tab", delay=0.45)
        org_after_tab2 = "\n".join(h.plain_lines())
        org_last2 = (h.plain_lines() or [""])[-1]
        results["doom_org_fold"] = eval_doom_org_fold(
            org_open_text, org_after_tab1, org_after_tab2, org_last1, org_last2
        )

        # 18. Tree-sitter Rust buffer load + availability check via M-:
        rs_file = tmp / "sample.rs"
        rs_file.write_text("fn main() { let x = 1; }\n", encoding="utf-8")
        h.send("C-g", "C-g", delay=0.2)
        h.send("C-x", "C-f", delay=0.45)
        h.send(f"TEXT:{rs_file}", delay=0.45)
        h.send("Enter", delay=1.0)
        rs_lines = h.plain_lines()
        rs_text = "\n".join(rs_lines)
        h.send("M-:", delay=0.35)
        h.send("TEXT:(and (fboundp 'treesit-available-p) (treesit-available-p) (treesit-language-available-p 'rust))", delay=0.35)
        h.send("Enter", delay=0.6)
        rs_last = (h.plain_lines() or [""])[-1]
        results["doom_treesit_rust"] = eval_doom_treesit_rust(rs_text, rs_last)

        # 19. Clean quit (`C-x C-c`)
        quit_ok = h.quit_cleanly(timeout=4.0)
        results["clean_quit"] = {
            "pass": quit_ok,
            "detail": f"exited_cleanly={quit_ok}",
        }
    finally:
        if h is not None:
            h.stop()
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for v in results.values() if v["pass"])
    return {
        "ok": passed == len(results),
        "passed": passed,
        "total": len(results),
        "boot_ms": h.boot_ms if h is not None else None,
        "scenarios": results,
    }


def make_planted_bad_result(mode_name: str) -> dict:
    """Exercise the REAL scenario evaluators against planted defective captures."""
    if mode_name == "vanilla":
        scenarios = {
            "mode_line_real": eval_mode_line_real("-UUU:----F1  sample.txt   L7 C2  (Emacs)", "sample.txt", require_visible=True),
            "ansi_sgr_present": eval_ansi_faces(rich_cnt=1, rich_uniq=1, min_cnt=2, min_uniq=1),
            "edit_undo_save": eval_edit_undo_save("EDITED_TEMP_alpha\n", "EDITED_", "TEMP_"),
        }
    else:
        bad_lines = [
            "=================     ===============",
            " Recently opened files",
            "-UUU:----F1  *doom*   L9 C0  (Emacs)",
        ]
        bad_text = "\n".join(bad_lines)
        scenarios = {
            "dashboard_centered": eval_doom_banner_centered(bad_lines),
            "dashboard_buttons_and_hints": eval_doom_buttons_and_hints(bad_text),
            "ansi_faces_and_colors": eval_ansi_faces(rich_cnt=1, rich_uniq=1, min_cnt=10, min_uniq=3),
            "mode_line_real": eval_mode_line_real(bad_lines[-1], None, require_visible=False),
            "doom_leader_spc": eval_doom_leader_spc(bad_text, bad_text, ""),
            "dashboard_ret_button_noop_quit": eval_dashboard_ret(bad_lines + ["Quit"], (4, 21), bad_lines + [""], (4, 21), ""),
            "dashboard_ret_button_undef": eval_dashboard_ret(bad_lines + [""], (4, 21), bad_lines + ["<return> is undefined"], (4, 21), "<return> is undefined"),
            "doom_edit_undo_save": eval_edit_undo_save("DOOM_OK_TEMP_INIT\n", "DOOM_OK_", "TEMP_"),
            "doom_magit_status": eval_doom_magit_status("Head: main", "symbol's value as variable is void: $"),
            "doom_dired_open": eval_doom_dired_open(["/tmp:"], "/tmp:\n  ...", ""),
            "doom_org_fold": eval_doom_org_fold("* H1\nBody line secret\n...", "* H1\nBody line secret\n...", "* H1\nBody line secret\n...", "", ""),
            "doom_treesit_rust": eval_doom_treesit_rust("fn main() { let x = 1; }\n", "nil"),
        }
    passed = sum(1 for v in scenarios.values() if v["pass"])
    return {
        "ok": passed == len(scenarios),
        "passed": passed,
        "total": len(scenarios),
        "boot_ms": None,
        "scenarios": scenarios,
    }


def print_table(report: dict) -> None:
    for mode_name in ("vanilla", "doom"):
        if mode_name not in report:
            continue
        m = report[mode_name]
        em = m.get("oracle_emacs", {})
        bm = m.get("bloodmacs", {})
        print(f"\n=== TUI SMOKE SUITE: {mode_name.upper()} (Oracle {em.get('passed', 0)}/{em.get('total', 0)} vs Bloodmacs {bm.get('passed', 0)}/{bm.get('total', 0)}) ===")
        keys = list(dict.fromkeys(list((em.get("scenarios") or {}).keys()) + list((bm.get("scenarios") or {}).keys())))
        print(f"{'Scenario':<28} | {'Oracle':<6} | {'Bloodmacs':<9} | Bloodmacs Detail")
        print("-" * 105)
        for k in keys:
            es = (em.get("scenarios") or {}).get(k, {})
            bs = (bm.get("scenarios") or {}).get(k, {})
            eo = "PASS" if es.get("pass") else ("FAIL" if es else "-")
            bo = "PASS" if bs.get("pass") else ("FAIL" if bs else "-")
            print(f"{k:<28} | {eo:<6} | {bo:<9} | {bs.get('detail', '')}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Warmed-Emacs differential interactive TUI test suite")
    ap.add_argument("--mode", choices=("vanilla", "doom", "all"), default="all")
    ap.add_argument("--bloodmacs", type=Path, default=DEFAULT_BM)
    ap.add_argument("--emacs", type=Path, default=DEFAULT_EMACS, help="Oracle Emacs for vanilla -Q -nw")
    ap.add_argument("--doom-emacs", type=Path, default=None, help="Oracle Emacs for Doom -nw (default: /usr/bin/emacs if executable else --emacs)")
    ap.add_argument("--wait-vanilla", type=float, default=6.0)
    ap.add_argument("--wait-doom", type=float, default=15.0)
    ap.add_argument("--doom-boot-budget-ms", type=float, default=5000.0, help="Max Doom first-frame boot ms (use 1500.0 for strict Wave 1+ perf gates)")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if Bloodmacs fails any scenario")
    ap.add_argument("--oracle-strict", action="store_true", help="Exit 1 if Oracle Emacs fails any scenario")
    ap.add_argument("--planted-bad", action="store_true", help="Run real scenario evaluators against planted defective captures and exit 2 iff all reject")
    ap.add_argument("--table", action="store_true", help="Print human-readable table instead of JSON")
    args = ap.parse_args()

    doom_emacs = args.doom_emacs
    if doom_emacs is None:
        doom_emacs = DEFAULT_SYS_EMACS if (DEFAULT_SYS_EMACS.exists() and os.access(DEFAULT_SYS_EMACS, os.X_OK)) else args.emacs

    if args.planted_bad:
        report: dict = {"ok": False, "mode": args.mode, "planted_bad": True}
        selected = ("vanilla", "doom") if args.mode == "all" else (args.mode,)
        any_leaked = False
        for mode_name in selected:
            pb = make_planted_bad_result(mode_name)
            if pb["passed"] != 0 or pb["ok"]:
                any_leaked = True
            report[mode_name] = {
                "oracle_emacs": {"ok": True, "passed": 0, "total": 0, "scenarios": {}},
                "bloodmacs": pb,
            }
        if args.table:
            print_table(report)
        else:
            print(json.dumps(report, indent=2))
        return 0 if any_leaked else 2

    if not shutil.which("tmux"):
        print(json.dumps({"ok": False, "error": "tmux_not_found"}))
        return 1

    report = {
        "ok": True,
        "mode": args.mode,
        "oracles": {"vanilla": str(args.emacs), "doom": str(doom_emacs)},
    }
    selected = ("vanilla", "doom") if args.mode == "all" else (args.mode,)
    if "vanilla" in selected:
        report["vanilla"] = {
            "oracle_emacs": run_vanilla_suite(args.emacs, "em", args.wait_vanilla),
            "bloodmacs": run_vanilla_suite(args.bloodmacs, "bm", args.wait_vanilla),
        }
    if "doom" in selected:
        report["doom"] = {
            "oracle_emacs": run_doom_suite(doom_emacs, "em", args.wait_doom, args.doom_boot_budget_ms),
            "bloodmacs": run_doom_suite(args.bloodmacs, "bm", args.wait_doom, args.doom_boot_budget_ms),
        }

    oracle_ok = all(report[m]["oracle_emacs"].get("ok", False) for m in selected)
    bm_ok = all(report[m]["bloodmacs"].get("ok", False) for m in selected)
    report["ok"] = bool(oracle_ok and bm_ok)

    if args.table:
        print_table(report)
    else:
        print(json.dumps(report, indent=2))

    if args.oracle_strict and not oracle_ok:
        return 1
    if args.strict and not bm_ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
