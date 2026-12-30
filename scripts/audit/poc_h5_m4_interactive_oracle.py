#!/usr/bin/env python3
"""PoC-W1B-HARD: Zero-Fudging Real Oracle Differential Interactive Harness.

Drives REAL `./artifacts/tools/bloodmacs -Q -nw` AND REAL
`./artifacts/oracle/install/bin/emacs -Q -nw` side-by-side inside isolated
`tmux` PTYs (`-L <unique_sock> -f /dev/null`, 80x26), exercising real
unmodified Emacs Elisp (`minibuffer.el`, `simple.el`, `recursive-edit`,
`read-from-minibuffer`, `C-g`, live async `make-process`, `M-x` + `TAB`,
and raw ECMA-48 DCS/OSC injection).

Tests:
  1. T1_NESTED_MINIBUFFER_D2                 (nested recursive-edit depth 0->1->2->1->0)
  2. T2_CG_ABORT_DEPTH_2                     (C-g 0x07 abort depth 2->1->0, outer buf intact)
  3. T3_ASYNC_PROC_MID_MINIBUFFER            (live make-process arriving mid-minibuffer)
  4. T4_MX_TAB_COMPLETION_AND_HOOKS          (real M-x + TAB completion + pre/post hooks)
  5. T5_TMUX_DCS_AND_MALFORMED_CSI_IN_MINIBUFFER (raw tmux XTVERSION DCS + OSC 11 via -H)

Exit codes:
  0 : All 5 tests passed Oracle verification AND matched Bloodmacs 1:1
  2 : Any test failed Oracle verification OR diverged between Oracle and Bloodmacs
  1 : Harness invocation / prerequisite error (e.g. missing tmux or binary)
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_BM = REPO_ROOT / "artifacts/tools/bloodmacs"
DEFAULT_ORACLE = REPO_ROOT / "artifacts/oracle/install/bin/emacs"
DEFAULT_OUT = Path("/tmp/poc_w1b_hard_report.json")
HELPER_EL = Path(__file__).resolve().parent / "m4_oracle_helper.el"

COLS = 80
ROWS = 26


def resolve_tmux() -> str:
    found = shutil.which("tmux")
    if found:
        return found
    brew_tmux = Path("/home/linuxbrew/.linuxbrew/bin/tmux")
    if brew_tmux.exists() and os.access(brew_tmux, os.X_OK):
        return str(brew_tmux)
    raise RuntimeError("tmux not found in PATH or /home/linuxbrew/.linuxbrew/bin/tmux")


def get_tmux_version(tmux_bin: str) -> str:
    r = subprocess.run([tmux_bin, "-V"], capture_output=True, text=True, timeout=5)
    return r.stdout.strip() if r.returncode == 0 else "unknown"


class IsolatedTmuxSession:
    """Isolated 80x26 tmux server (`-L <unique_sock> -f /dev/null`) per editor run."""

    def __init__(self, tmux_bin: str, sock_name: str, session_name: str, cols: int = COLS, rows: int = ROWS):
        self.tmux_bin = tmux_bin
        self.sock_name = sock_name
        self.session_name = session_name
        self.cols = cols
        self.rows = rows

    @property
    def target(self) -> str:
        return f"={self.session_name}"

    @property
    def pane_target(self) -> str:
        return f"={self.session_name}:"

    def _run(self, args: list[str], timeout: float = 5.0) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.tmux_bin, "-L", self.sock_name, "-f", "/dev/null", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )

    def start(self, shell_cmd: str) -> None:
        self._run(["kill-server"])
        r = self._run(
            [
                "new-session",
                "-d",
                "-s",
                self.session_name,
                "-x",
                str(self.cols),
                "-y",
                str(self.rows),
                shell_cmd,
            ],
            timeout=10.0,
        )
        if r.returncode != 0:
            raise RuntimeError(f"tmux new-session failed ({r.returncode}): {r.stderr.strip()}")

    def stop(self) -> None:
        try:
            self._run(["kill-session", "-t", self.target])
        except Exception:
            pass
        try:
            self._run(["kill-server"])
        except Exception:
            pass

    def is_dead(self) -> bool:
        hs = self._run(["has-session", "-t", self.target])
        if hs.returncode != 0:
            return True
        r = self._run(["display-message", "-t", self.pane_target, "-p", "#{pane_dead}"])
        return r.returncode != 0 or r.stdout.strip() == "1"

    def cursor(self) -> list[int]:
        r = self._run(["display-message", "-t", self.pane_target, "-p", "#{cursor_x}\t#{cursor_y}"])
        if r.returncode != 0:
            return [-1, -1]
        parts = r.stdout.strip().split("\t")
        if len(parts) != 2:
            return [-1, -1]
        return [int(parts[0]), int(parts[1])]

    def plain_lines(self) -> list[str]:
        r = self._run(["capture-pane", "-t", self.pane_target, "-p"])
        return r.stdout.splitlines() if r.returncode == 0 else []

    def send_key(self, key: str, delay: float = 0.25) -> None:
        self._run(["send-keys", "-t", self.pane_target, key])
        if delay > 0:
            time.sleep(delay)

    def send_text(self, text: str, delay: float = 0.25) -> None:
        self._run(["send-keys", "-t", self.pane_target, "-l", text])
        if delay > 0:
            time.sleep(delay)

    def send_chord_cc(self, letter: str, delay: float = 0.30) -> None:
        self._run(["send-keys", "-t", self.pane_target, "C-c"])
        time.sleep(0.12)
        self._run(["send-keys", "-t", self.pane_target, "-l", letter])
        if delay > 0:
            time.sleep(delay)

    def send_hex_bytes(self, payload: bytes, delay: float = 0.20) -> None:
        hex_args = [f"{b:02x}" for b in payload]
        self._run(["send-keys", "-t", self.pane_target, "-H", *hex_args])
        if delay > 0:
            time.sleep(delay)

    def capture_state(self) -> dict[str, Any]:
        lines = self.plain_lines()
        return {
            "cursor": self.cursor(),
            "dead": self.is_dead(),
            "non_empty_lines": sum(1 for ln in lines if ln.strip()),
            "mode_line": lines[-2].rstrip() if len(lines) >= 2 else "",
            "echo_line": lines[-1].rstrip() if lines else "",
            "plain_lines": lines,
        }


def wait_for_file(path: Path, timeout_sec: float) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.05)
    return path.exists()


def read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    raw = path.read_text("utf-8", errors="replace").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        return {"_json_decode_error": str(exc), "_raw": raw[:1000]}


def run_editor_test(
    tmux_bin: str,
    binary: Path,
    tag: str,
    test_sym: str,
    driver_fn: Callable[[IsolatedTmuxSession, Path], None],
    boot_timeout: float,
    report_timeout: float,
    fallback_on_missing: bool = True,
    seq_id: int = 0,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix=f"poc_w1b_{test_sym}_{tag}_") as tmp_s:
        tmp = Path(tmp_s)
        report_path = tmp / "report.json"
        loaded_path = tmp / "loaded.ok"
        ready_path = tmp / "ready.ok"

        eval_form = (
            f"(m4-init '{test_sym} "
            f"{json.dumps(str(report_path))} "
            f"{json.dumps(str(loaded_path))} "
            f"{json.dumps(str(ready_path))})"
        )
        argv = [str(binary), "-Q", "-nw", "-l", str(HELPER_EL), "--eval", eval_form]
        shell_cmd = "TERM=xterm-256color " + " ".join(shlex.quote(a) for a in argv)

        sock = f"bm_w1b_{test_sym}_{tag}_{os.getpid()}_{seq_id}"
        sess_name = f"s_{test_sym}_{tag}"
        sess = IsolatedTmuxSession(tmux_bin, sock, sess_name, COLS, ROWS)

        t0 = time.monotonic()
        boot_ms: float | None = None
        loaded_ok = False
        ready_timer_fired = False
        error: str | None = None
        initial_screen: dict[str, Any] = {}
        final_screen: dict[str, Any] = {}

        try:
            sess.start(shell_cmd)
            deadline = t0 + boot_timeout
            first_render_at: float | None = None
            while time.monotonic() < deadline:
                if loaded_path.exists():
                    loaded_ok = True
                if ready_path.exists():
                    ready_timer_fired = True
                lines = sess.plain_lines()
                if any(ln.strip() for ln in lines) and first_render_at is None:
                    first_render_at = time.monotonic()
                    boot_ms = round((first_render_at - t0) * 1000.0, 2)
                if loaded_ok and ready_timer_fired and first_render_at is not None:
                    break
                if loaded_ok and first_render_at is not None and (time.monotonic() - first_render_at) >= 2.0:
                    # Proceed even if timer did not fire so broken timers do not mask other tests.
                    break
                if sess.is_dead():
                    error = "process_exited_during_boot"
                    break
                time.sleep(0.08)

            # Settle briefly so terminal-init-xterm DA/XTVERSION startup replies finish cleanly.
            time.sleep(0.40)
            initial_screen = sess.capture_state()

            if not loaded_ok and error is None:
                error = f"helper_not_loaded_within_{boot_timeout}s"
            elif error is None:
                driver_fn(sess, report_path)
                got = wait_for_file(report_path, report_timeout)
                if not got and fallback_on_missing and not sess.is_dead():
                    sess.send_chord_cc("w", delay=0.45)
                    wait_for_file(report_path, 1.5)

            final_screen = sess.capture_state()
            lisp_report = read_json_if_exists(report_path)
            if lisp_report is None and error is None:
                error = f"report_not_written_within_{report_timeout}s"

            return {
                "binary": str(binary),
                "tag": tag,
                "boot_ms": boot_ms,
                "loaded_ok": loaded_ok,
                "ready_timer_fired": ready_timer_fired,
                "error": error,
                "lisp": lisp_report,
                "initial_screen": initial_screen,
                "final_screen": final_screen,
            }
        finally:
            sess.stop()


# ---------------------------------------------------------------------------
# Test Drivers (identical keystrokes sent to Oracle Emacs and Bloodmacs)
# ---------------------------------------------------------------------------

def drive_t1(sess: IsolatedTmuxSession, _report_path: Path) -> None:
    # Outer read-from-minibuffer (depth 1) -> "abc" -> C-c n (depth 2) -> "xyz" -> RET -> RET
    sess.send_chord_cc("o", delay=0.35)
    sess.send_text("abc", delay=0.20)
    sess.send_chord_cc("n", delay=0.35)
    sess.send_text("xyz", delay=0.20)
    sess.send_key("Enter", delay=0.35)
    sess.send_key("Enter", delay=0.45)


def drive_t2(sess: IsolatedTmuxSession, _report_path: Path) -> None:
    # Depth 1 ("junk1") -> Depth 2 ("junk2") -> 1st C-g (0x07) -> probe -> 2nd C-g (0x07) -> probe -> dump
    sess.send_chord_cc("o", delay=0.35)
    sess.send_text("junk1", delay=0.20)
    sess.send_chord_cc("n", delay=0.35)
    sess.send_text("junk2", delay=0.20)
    sess.send_hex_bytes(b"\x07", delay=0.35)
    sess.send_chord_cc("d", delay=0.25)
    sess.send_hex_bytes(b"\x07", delay=0.35)
    sess.send_chord_cc("d", delay=0.25)
    sess.send_chord_cc("w", delay=0.45)


def drive_t3(sess: IsolatedTmuxSession, _report_path: Path) -> None:
    # Start async sh process (sleep 0.25; printf ASYNC_OK) + enter minibuffer -> "hel" -> wait 0.6s -> "lo" -> RET
    sess.send_chord_cc("p", delay=0.15)
    sess.send_text("hel", delay=0.60)
    sess.send_text("lo", delay=0.20)
    sess.send_key("Enter", delay=0.45)


def drive_t4(sess: IsolatedTmuxSession, _report_path: Path) -> None:
    # Real M-x -> "forward-ch" -> TAB -> RET -> dump hooks & point
    sess.send_key("M-x", delay=0.35)
    sess.send_text("forward-ch", delay=0.25)
    sess.send_key("Tab", delay=0.40)
    sess.send_key("Enter", delay=0.40)
    sess.send_chord_cc("w", delay=0.45)


def drive_t5(sess: IsolatedTmuxSession, _report_path: Path) -> None:
    # Enter read-from-minibuffer -> "ok" -> raw DCS XTVERSION + raw OSC 11 via -H -> "42" -> RET
    sess.send_chord_cc("o", delay=0.35)
    sess.send_text("ok", delay=0.20)
    sess.send_hex_bytes(b"\x1bP>|tmux 3.6b\x1b\\", delay=0.20)
    sess.send_hex_bytes(b"\x1b]11;rgb:0000/0000/0000\x07", delay=0.20)
    sess.send_text("42", delay=0.20)
    sess.send_key("Enter", delay=0.45)


# ---------------------------------------------------------------------------
# Oracle Verifiers & 1:1 Differs
# ---------------------------------------------------------------------------

def diff_keys(ora_lisp: dict[str, Any] | None, bm_lisp: dict[str, Any] | None, keys: list[str]) -> list[dict[str, Any]]:
    diffs: list[dict[str, Any]] = []
    if ora_lisp is None or bm_lisp is None:
        diffs.append({"field": "<lisp_report>", "oracle": ora_lisp is not None, "bloodmacs": bm_lisp is not None})
        return diffs
    for k in keys:
        ov = ora_lisp.get(k)
        bv = bm_lisp.get(k)
        if ov != bv:
            diffs.append({"field": k, "oracle": ov, "bloodmacs": bv})
    return diffs


def check_t1(ora: dict[str, Any], bm: dict[str, Any]) -> tuple[bool, list[str], bool, list[dict[str, Any]], str, str]:
    ol = ora.get("lisp") or {}
    bl = bm.get("lisp") or {}
    o_errs: list[str] = []
    if ora.get("error"):
        o_errs.append(f"oracle_error={ora['error']}")
    if ol.get("completed") is not True:
        o_errs.append(f"completed={ol.get('completed')!r} != True")
    if ol.get("result") != "abc[xyz]":
        o_errs.append(f"result={ol.get('result')!r} != 'abc[xyz]'")
    if ol.get("depth_log") != [1, 2]:
        o_errs.append(f"depth_log={ol.get('depth_log')!r} != [1, 2]")
    if ol.get("final_depth") != 0:
        o_errs.append(f"final_depth={ol.get('final_depth')!r} != 0")

    diffs = diff_keys(ora.get("lisp"), bm.get("lisp"), ["completed", "result", "depth_log", "final_depth"])
    if bm.get("error"):
        diffs.append({"field": "error", "oracle": ora.get("error"), "bloodmacs": bm.get("error")})
    if bl.get("fallback_dump"):
        diffs.append({"field": "fallback_dump", "oracle": False, "bloodmacs": True})

    o_sum = f"res={ol.get('result')!r} depths={ol.get('depth_log')} final={ol.get('final_depth')}"
    b_sum = f"res={bl.get('result')!r} depths={bl.get('depth_log')} final={bl.get('final_depth')}"
    if bm.get("error"):
        b_sum += f" err={bm['error']}"
    return (len(o_errs) == 0, o_errs, len(o_errs) == 0 and len(diffs) == 0, diffs, o_sum, b_sum)


def check_t2(ora: dict[str, Any], bm: dict[str, Any]) -> tuple[bool, list[str], bool, list[dict[str, Any]], str, str]:
    ol = ora.get("lisp") or {}
    bl = bm.get("lisp") or {}
    o_errs: list[str] = []
    if ora.get("error"):
        o_errs.append(f"oracle_error={ora['error']}")
    if ol.get("depth_log") != [1, 2]:
        o_errs.append(f"depth_log={ol.get('depth_log')!r} != [1, 2]")
    if ol.get("probe_depths") != [1, 0]:
        o_errs.append(f"probe_depths={ol.get('probe_depths')!r} != [1, 0]")
    if ol.get("final_depth") != 0:
        o_errs.append(f"final_depth={ol.get('final_depth')!r} != 0")
    if ol.get("outer_buffer_text") != "KEEP_OUTER":
        o_errs.append(f"outer_buffer_text={ol.get('outer_buffer_text')!r} != 'KEEP_OUTER'")
    if ol.get("outer_point") != 5:
        o_errs.append(f"outer_point={ol.get('outer_point')!r} != 5")
    if ol.get("current_buffer_name") != "*m4-t2*":
        o_errs.append(f"current_buffer_name={ol.get('current_buffer_name')!r} != '*m4-t2*'")
    if ol.get("current_point") != 5:
        o_errs.append(f"current_point={ol.get('current_point')!r} != 5")

    diffs = diff_keys(
        ora.get("lisp"),
        bm.get("lisp"),
        [
            "depth_log",
            "probe_depths",
            "final_depth",
            "outer_buffer_text",
            "outer_point",
            "current_buffer_name",
            "current_point",
        ],
    )
    if bm.get("error"):
        diffs.append({"field": "error", "oracle": ora.get("error"), "bloodmacs": bm.get("error")})

    o_sum = (
        f"cg={ol.get('probe_depths')} final={ol.get('final_depth')} "
        f"buf={ol.get('outer_buffer_text')!r}@{ol.get('outer_point')}"
    )
    b_sum = (
        f"cg={bl.get('probe_depths')} final={bl.get('final_depth')} "
        f"buf={bl.get('outer_buffer_text')!r}@{bl.get('outer_point')}"
    )
    if bm.get("error"):
        b_sum += f" err={bm['error']}"
    return (len(o_errs) == 0, o_errs, len(o_errs) == 0 and len(diffs) == 0, diffs, o_sum, b_sum)


def check_t3(ora: dict[str, Any], bm: dict[str, Any]) -> tuple[bool, list[str], bool, list[dict[str, Any]], str, str]:
    ol = ora.get("lisp") or {}
    bl = bm.get("lisp") or {}
    o_errs: list[str] = []
    if ora.get("error"):
        o_errs.append(f"oracle_error={ora['error']}")
    if ol.get("completed") is not True:
        o_errs.append(f"completed={ol.get('completed')!r} != True")
    if ol.get("minibuf_result") != "hello":
        o_errs.append(f"minibuf_result={ol.get('minibuf_result')!r} != 'hello'")
    if ol.get("proc_joined") != "ASYNC_OK":
        o_errs.append(f"proc_joined={ol.get('proc_joined')!r} != 'ASYNC_OK'")
    if not ol.get("chunk_depths") or 1 not in ol.get("chunk_depths", []):
        o_errs.append(f"chunk_depths={ol.get('chunk_depths')!r} missing depth 1 (not received mid-minibuffer)")
    if ol.get("final_depth") != 0:
        o_errs.append(f"final_depth={ol.get('final_depth')!r} != 0")

    diffs = diff_keys(
        ora.get("lisp"),
        bm.get("lisp"),
        ["completed", "minibuf_result", "proc_joined", "final_depth"],
    )
    # Also require async output to arrive while minibuffer depth == 1 (matching Oracle).
    bm_mid = isinstance(bl.get("chunk_depths"), list) and (1 in bl.get("chunk_depths", []))
    ora_mid = isinstance(ol.get("chunk_depths"), list) and (1 in ol.get("chunk_depths", []))
    if bm_mid != ora_mid:
        diffs.append(
            {
                "field": "received_at_depth_1",
                "oracle": {"mid_minibuf": ora_mid, "chunk_depths": ol.get("chunk_depths")},
                "bloodmacs": {"mid_minibuf": bm_mid, "chunk_depths": bl.get("chunk_depths")},
            }
        )
    if bm.get("error"):
        diffs.append({"field": "error", "oracle": ora.get("error"), "bloodmacs": bm.get("error")})
    if bl.get("fallback_dump"):
        diffs.append({"field": "fallback_dump", "oracle": False, "bloodmacs": True})

    o_sum = f"res={ol.get('minibuf_result')!r} proc={ol.get('proc_joined')!r} cdepth={ol.get('chunk_depths')}"
    b_sum = f"res={bl.get('minibuf_result')!r} proc={bl.get('proc_joined')!r} cdepth={bl.get('chunk_depths')}"
    if bm.get("error"):
        b_sum += f" err={bm['error']}"
    return (len(o_errs) == 0, o_errs, len(o_errs) == 0 and len(diffs) == 0, diffs, o_sum, b_sum)


def check_t4(ora: dict[str, Any], bm: dict[str, Any]) -> tuple[bool, list[str], bool, list[dict[str, Any]], str, str]:
    ol = ora.get("lisp") or {}
    bl = bm.get("lisp") or {}
    o_errs: list[str] = []
    if ora.get("error"):
        o_errs.append(f"oracle_error={ora['error']}")
    if not (isinstance(ol.get("pre_hooks"), int) and ol["pre_hooks"] > 0):
        o_errs.append(f"pre_hooks={ol.get('pre_hooks')!r} <= 0")
    if not (isinstance(ol.get("post_hooks"), int) and ol["post_hooks"] > 0):
        o_errs.append(f"post_hooks={ol.get('post_hooks')!r} <= 0")
    if ol.get("last_command") != "forward-char":
        o_errs.append(f"last_command={ol.get('last_command')!r} != 'forward-char'")
    if ol.get("point") != 2:
        o_errs.append(f"point={ol.get('point')!r} != 2")
    if ol.get("buffer_text") != "abcdef":
        o_errs.append(f"buffer_text={ol.get('buffer_text')!r} != 'abcdef'")
    if ol.get("final_depth") != 0:
        o_errs.append(f"final_depth={ol.get('final_depth')!r} != 0")

    diffs = diff_keys(
        ora.get("lisp"),
        bm.get("lisp"),
        ["last_command", "ran_forward_char", "point", "buffer_text", "current_buffer_name", "final_depth"],
    )
    bm_pre_ok = isinstance(bl.get("pre_hooks"), int) and bl["pre_hooks"] > 0
    bm_post_ok = isinstance(bl.get("post_hooks"), int) and bl["post_hooks"] > 0
    if not bm_pre_ok:
        diffs.append({"field": "pre_hooks>0", "oracle": ol.get("pre_hooks"), "bloodmacs": bl.get("pre_hooks")})
    if not bm_post_ok:
        diffs.append({"field": "post_hooks>0", "oracle": ol.get("post_hooks"), "bloodmacs": bl.get("post_hooks")})
    if bm.get("error"):
        diffs.append({"field": "error", "oracle": ora.get("error"), "bloodmacs": bm.get("error")})

    o_sum = (
        f"cmd={ol.get('last_command')!r} pt={ol.get('point')} "
        f"hooks=({ol.get('pre_hooks')},{ol.get('post_hooks')})"
    )
    b_sum = (
        f"cmd={bl.get('last_command')!r} pt={bl.get('point')} "
        f"hooks=({bl.get('pre_hooks')},{bl.get('post_hooks')})"
    )
    if bm.get("error"):
        b_sum += f" err={bm['error']}"
    return (len(o_errs) == 0, o_errs, len(o_errs) == 0 and len(diffs) == 0, diffs, o_sum, b_sum)


def check_t5(ora: dict[str, Any], bm: dict[str, Any]) -> tuple[bool, list[str], bool, list[dict[str, Any]], str, str]:
    ol = ora.get("lisp") or {}
    bl = bm.get("lisp") or {}
    o_errs: list[str] = []
    if ora.get("error"):
        o_errs.append(f"oracle_error={ora['error']}")
    if ol.get("completed") is not True:
        o_errs.append(f"completed={ol.get('completed')!r} != True")
    if ol.get("minibuf_result") != "ok42":
        o_errs.append(f"minibuf_result={ol.get('minibuf_result')!r} != 'ok42'")
    if ol.get("final_depth") != 0:
        o_errs.append(f"final_depth={ol.get('final_depth')!r} != 0")

    diffs = diff_keys(
        ora.get("lisp"),
        bm.get("lisp"),
        ["completed", "minibuf_result", "final_depth"],
    )
    if bm.get("error"):
        diffs.append({"field": "error", "oracle": ora.get("error"), "bloodmacs": bm.get("error")})
    if bl.get("fallback_dump"):
        diffs.append({"field": "fallback_dump", "oracle": False, "bloodmacs": True})

    o_sum = f"res={ol.get('minibuf_result')!r} done={ol.get('completed')} final={ol.get('final_depth')}"
    b_sum = f"res={bl.get('minibuf_result')!r} done={bl.get('completed')} final={bl.get('final_depth')}"
    if bm.get("error"):
        b_sum += f" err={bm['error']}"
    return (len(o_errs) == 0, o_errs, len(o_errs) == 0 and len(diffs) == 0, diffs, o_sum, b_sum)


TESTS: list[tuple[str, str, Callable[[IsolatedTmuxSession, Path], None], Callable[..., Any]]] = [
    ("T1_NESTED_MINIBUFFER_D2", "t1", drive_t1, check_t1),
    ("T2_CG_ABORT_DEPTH_2", "t2", drive_t2, check_t2),
    ("T3_ASYNC_PROC_MID_MINIBUFFER", "t3", drive_t3, check_t3),
    ("T4_MX_TAB_COMPLETION_AND_HOOKS", "t4", drive_t4, check_t4),
    ("T5_TMUX_DCS_AND_MALFORMED_CSI_IN_MINIBUFFER", "t5", drive_t5, check_t5),
]


def format_table(rows: list[tuple[str, str, str, str]]) -> str:
    headers = ("Test", "Oracle", "Bloodmacs", "Status")
    all_rows = [headers, *rows]
    widths = [max(len(r[i]) for r in all_rows) for i in range(4)]
    sep = "-+-".join("-" * w for w in widths)
    lines = [
        " | ".join(headers[i].ljust(widths[i]) for i in range(4)),
        sep,
    ]
    for r in rows:
        lines.append(" | ".join(r[i].ljust(widths[i]) for i in range(4)))
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--oracle", type=Path, default=DEFAULT_ORACLE, help="Path to Oracle GNU Emacs 32 binary")
    ap.add_argument("--bloodmacs", type=Path, default=DEFAULT_BM, help="Path to Bloodmacs binary")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to write full JSON report")
    ap.add_argument("--boot-timeout", type=float, default=10.0, help="Seconds to wait for -Q -nw startup")
    ap.add_argument("--report-timeout", type=float, default=4.0, help="Seconds to wait for Lisp report write")
    ap.add_argument("--only", help="Optional comma-separated subset of test ids (e.g. t1,t2)")
    args = ap.parse_args()

    try:
        tmux_bin = resolve_tmux()
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for label, path in (("oracle", args.oracle), ("bloodmacs", args.bloodmacs), ("helper_el", HELPER_EL)):
        if not path.exists():
            print(f"ERROR: missing {label}: {path}", file=sys.stderr)
            return 1
        if label != "helper_el" and not os.access(path, os.X_OK):
            print(f"ERROR: {label} not executable: {path}", file=sys.stderr)
            return 1

    only_set = {tok.strip().lower() for tok in args.only.split(",") if tok.strip()} if args.only else None
    selected = [t for t in TESTS if only_set is None or t[1] in only_set or t[0].lower() in only_set]
    if not selected:
        print(f"ERROR: no tests matched --only={args.only!r}", file=sys.stderr)
        return 1

    tmux_ver = get_tmux_version(tmux_bin)
    results: list[dict[str, Any]] = []
    table_rows: list[tuple[str, str, str, str]] = []
    oracle_ok_count = 0
    match_count = 0

    for idx, (test_name, test_sym, driver_fn, checker_fn) in enumerate(selected, start=1):
        # Always run Oracle FIRST to prove the test itself is valid before blaming Bloodmacs.
        ora_res = run_editor_test(
            tmux_bin=tmux_bin,
            binary=args.oracle,
            tag="ora",
            test_sym=test_sym,
            driver_fn=driver_fn,
            boot_timeout=args.boot_timeout,
            report_timeout=args.report_timeout,
            seq_id=idx * 10 + 1,
        )
        bm_res = run_editor_test(
            tmux_bin=tmux_bin,
            binary=args.bloodmacs,
            tag="bm",
            test_sym=test_sym,
            driver_fn=driver_fn,
            boot_timeout=args.boot_timeout,
            report_timeout=args.report_timeout,
            seq_id=idx * 10 + 2,
        )

        oracle_ok, oracle_errs, matched, field_diffs, o_sum, b_sum = checker_fn(ora_res, bm_res)
        if oracle_ok:
            oracle_ok_count += 1
        if matched:
            match_count += 1

        if not oracle_ok:
            status = "ORACLE_FAIL" if not field_diffs else "ORACLE_FAIL+DIVERGENT"
        elif matched:
            status = "MATCH"
        else:
            status = "DIVERGENT"

        table_rows.append((test_name, o_sum, b_sum, status))
        results.append(
            {
                "test": test_name,
                "test_sym": test_sym,
                "oracle_ok": oracle_ok,
                "oracle_errors": oracle_errs,
                "match": matched,
                "status": status,
                "field_diffs": field_diffs,
                "oracle": ora_res,
                "bloodmacs": bm_res,
            }
        )

    total = len(selected)
    all_matched = (oracle_ok_count == total) and (match_count == total)
    summary_line = (
        f"POC_W1B_HARD: {match_count}/{total} MATCH"
        if all_matched
        else f"POC_W1B_HARD: {match_count}/{total} MATCH ({oracle_ok_count}/{total} ORACLE_OK)"
    )

    report = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "geometry": f"{COLS}x{ROWS}",
        "tmux_bin": tmux_bin,
        "tmux_version": tmux_ver,
        "oracle_bin": str(args.oracle),
        "bloodmacs_bin": str(args.bloodmacs),
        "helper_el": str(HELPER_EL),
        "summary": {
            "total": total,
            "oracle_ok_count": oracle_ok_count,
            "match_count": match_count,
            "all_matched": all_matched,
            "verdict": summary_line,
        },
        "tests": results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(format_table(table_rows))
    print()

    for rec in results:
        if rec["status"] != "MATCH":
            print(f"=== ORACLE vs BLOODMACS DIFF: {rec['test']} [{rec['status']}] ===")
            if rec["oracle_errors"]:
                print(f"  ORACLE CHECK ERRORS: {rec['oracle_errors']}")
            for d in rec["field_diffs"]:
                print(f"  FIELD {d['field']}: ORACLE={d['oracle']!r} | BLOODMACS={d['bloodmacs']!r}")
            for side_name in ("oracle", "bloodmacs"):
                side = rec[side_name]
                fs = side.get("final_screen") or {}
                lisp = side.get("lisp") or {}
                print(
                    f"  [{side_name.upper()}] boot={side.get('boot_ms')}ms "
                    f"ready_timer={side.get('ready_timer_fired')} "
                    f"cursor={fs.get('cursor')} dead={fs.get('dead')} "
                    f"mode_line={fs.get('mode_line')!r} echo={fs.get('echo_line')!r}"
                )
                if lisp.get("messages_tail"):
                    tail_clean = lisp["messages_tail"].replace("\n", " | ")[:240]
                    print(f"    *Messages*: {tail_clean}")
                if lisp.get("backtrace_tail"):
                    bt_clean = lisp["backtrace_tail"].replace("\n", " | ")[:240]
                    print(f"    *Backtrace*: {bt_clean}")
            print()

    print(summary_line)
    print(f"Report JSON: {args.out}")
    return 0 if all_matched else 2


if __name__ == "__main__":
    raise SystemExit(main())
