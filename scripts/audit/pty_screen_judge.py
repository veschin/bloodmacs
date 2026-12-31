#!/usr/bin/env python3
"""Track 3 Interactive 80x24 `-Q -nw` PTY Screen & Cursor Differential Judge.

Runs identical interactive `-Q -nw` sessions on frozen Oracle GNU Emacs 32.0.50
and Bloodmacs inside a real 80x24 controlling PTY (`TIOCSCTTY`), replays exact
keystrokes (with automatic `C-l` redraw sync when `keys` is empty), renders ANSI
output onto a built-in deterministic `MiniVT100` screen grid, and compares:
  1. Strict Oracle self-calibration (0% false positives): `expect_present` and
     `expect_absent` MUST hold on Oracle first, else `INVALID_PROBE`.
  2. Rendered screen text + exact cursor `(row, col)` parity (`check_cursor`
     enabled cleanly).
  3. Headless isolation (`WAYLAND_DISPLAY` and `DISPLAY` unset) and sequential
     lowest-priority execution (`nice -n 19`, `BLOOD_JOBS=1`, `BLOOD_THREADS=1`).

Modes:
  - `pty_screen_judge.py <probe.json...> [--out report.json] [--strict]`
  - `pty_screen_judge.py --verify-minibuf-cursor` (XD-09 + KM-03 cursor parity)
  - `pty_screen_judge.py --planted-bad` (detects planted missing screen text &
    planted cursor mismatch, verifies 0% FP on Oracle-broken probe, exits 2)
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import pathlib
import pty
import select
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import termios
import time
from typing import Any


def resolve_repo_root() -> pathlib.Path:
    """Resolve repository root containing Oracle/Bloodmacs assets across git worktrees."""
    local_root = pathlib.Path(__file__).resolve().parent.parent.parent
    if (local_root / "artifacts" / "oracle" / "install" / "bin" / "emacs").exists():
        return local_root
    git_entry = local_root / ".git"
    if git_entry.is_file():
        text = git_entry.read_text(encoding="utf-8", errors="ignore").strip()
        if text.startswith("gitdir:"):
            gitdir = pathlib.Path(text.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = (local_root / gitdir).resolve()
            common_file = gitdir / "commondir"
            if common_file.is_file():
                rel = common_file.read_text(encoding="utf-8", errors="ignore").strip()
                candidate = (gitdir / rel).resolve().parent
                if (candidate / "artifacts" / "oracle" / "install" / "bin" / "emacs").exists():
                    return candidate
    return local_root


ROOT = resolve_repo_root()
DEFAULT_ORACLE = ROOT / "artifacts/oracle/install/bin/emacs"
DEFAULT_BLOODMACS = ROOT / "artifacts/tools/bloodmacs"

KEY_MAP: dict[str, bytes] = {
    "RET": b"\r",
    "TAB": b"\t",
    "ESC": b"\x1b",
    "SPC": b" ",
    "DEL": b"\x7f",
    "BS": b"\x7f",
    "UP": b"\x1b[A",
    "DOWN": b"\x1b[B",
    "RIGHT": b"\x1b[C",
    "LEFT": b"\x1b[D",
}


def encode_key(token: str) -> bytes:
    if token in KEY_MAP:
        return KEY_MAP[token]
    if token.startswith("C-") and len(token) == 3:
        ch = token[2].lower()
        code = ord(ch) - ord("a") + 1
        if 1 <= code <= 26:
            return bytes([code])
    if token.startswith("M-") and len(token) == 3:
        return b"\x1b" + token[2].encode("utf-8")
    if token.startswith("WAIT:"):
        return b""
    return token.encode("utf-8")


class MiniVT100:
    """Minimal deterministic VT100/xterm 80x24 screen grid for diffing `-nw` UI."""

    def __init__(self, cols: int = 80, rows: int = 24) -> None:
        self.cols = cols
        self.rows = rows
        self.grid = [[" "] * cols for _ in range(rows)]
        self.cx = 0
        self.cy = 0
        self._saved_cx = 0
        self._saved_cy = 0
        self.sgr_seen = False
        self._buf = ""

    def feed(self, text: str) -> None:
        s = self._buf + text
        self._buf = ""
        i = 0
        n = len(s)
        while i < n:
            ch = s[i]
            if ch == "\x1b":
                if i + 1 >= n:
                    self._buf = s[i:]
                    break
                nxt = s[i + 1]
                if nxt == "[":
                    j = i + 2
                    while j < n and not ("@" <= s[j] <= "~"):
                        j += 1
                    if j >= n:
                        self._buf = s[i:]
                        break
                    params = s[i + 2 : j]
                    cmd = s[j]
                    self._handle_csi(params, cmd)
                    i = j + 1
                    continue
                elif nxt == "]":
                    j = i + 2
                    while j < n and s[j] != "\x07" and not (s[j] == "\x1b" and j + 1 < n and s[j + 1] == "\\"):
                        j += 1
                    if j >= n:
                        self._buf = s[i:]
                        break
                    i = j + (2 if s[j] == "\x1b" else 1)
                    continue
                elif nxt in ("(", ")"):
                    if i + 2 >= n:
                        self._buf = s[i:]
                        break
                    i += 3
                    continue
                elif nxt == "7":
                    self._saved_cx, self._saved_cy = self.cx, self.cy
                    i += 2
                    continue
                elif nxt == "8":
                    self.cx, self.cy = self._saved_cx, self._saved_cy
                    i += 2
                    continue
                elif nxt == "M":
                    # Reverse index
                    if self.cy > 0:
                        self.cy -= 1
                    else:
                        self.grid.insert(0, [" "] * self.cols)
                        self.grid.pop()
                    i += 2
                    continue
                else:
                    i += 2
                    continue
            elif ch == "\r":
                self.cx = 0
            elif ch == "\n":
                if self.cy < self.rows - 1:
                    self.cy += 1
                else:
                    self.grid.pop(0)
                    self.grid.append([" "] * self.cols)
            elif ch == "\b":
                self.cx = max(0, self.cx - 1)
            elif ch == "\t":
                self.cx = min(self.cols - 1, (self.cx // 8 + 1) * 8)
            elif ord(ch) >= 32:
                if 0 <= self.cy < self.rows and 0 <= self.cx < self.cols:
                    self.grid[self.cy][self.cx] = ch
                self.cx += 1
                if self.cx >= self.cols:
                    self.cx = self.cols - 1
            i += 1

    def _nums(self, params: str) -> list[int]:
        clean = params.lstrip("?>=!")
        if not clean:
            return []
        out = []
        for p in clean.split(";"):
            try:
                out.append(int(p) if p else 0)
            except ValueError:
                out.append(0)
        return out

    def _handle_csi(self, params: str, cmd: str) -> None:
        nums = self._nums(params)
        if cmd in ("H", "f"):
            r = (nums[0] if len(nums) >= 1 and nums[0] > 0 else 1) - 1
            c = (nums[1] if len(nums) >= 2 and nums[1] > 0 else 1) - 1
            self.cy = max(0, min(self.rows - 1, r))
            self.cx = max(0, min(self.cols - 1, c))
        elif cmd == "A":
            self.cy = max(0, self.cy - (nums[0] if nums and nums[0] > 0 else 1))
        elif cmd == "B":
            self.cy = min(self.rows - 1, self.cy + (nums[0] if nums and nums[0] > 0 else 1))
        elif cmd == "C":
            self.cx = min(self.cols - 1, self.cx + (nums[0] if nums and nums[0] > 0 else 1))
        elif cmd == "D":
            self.cx = max(0, self.cx - (nums[0] if nums and nums[0] > 0 else 1))
        elif cmd == "G":
            c = (nums[0] if nums and nums[0] > 0 else 1) - 1
            self.cx = max(0, min(self.cols - 1, c))
        elif cmd == "d":
            r = (nums[0] if nums and nums[0] > 0 else 1) - 1
            self.cy = max(0, min(self.rows - 1, r))
        elif cmd == "s":
            self._saved_cx, self._saved_cy = self.cx, self.cy
        elif cmd == "u":
            self.cx, self.cy = self._saved_cx, self._saved_cy
        elif cmd == "X":
            cnt = nums[0] if nums and nums[0] > 0 else 1
            for x in range(self.cx, min(self.cols, self.cx + cnt)):
                self.grid[self.cy][x] = " "
        elif cmd == "J":
            mode = nums[0] if nums else 0
            if mode == 2:
                self.grid = [[" "] * self.cols for _ in range(self.rows)]
            elif mode == 0:
                for x in range(self.cx, self.cols):
                    self.grid[self.cy][x] = " "
                for y in range(self.cy + 1, self.rows):
                    self.grid[y] = [" "] * self.cols
            elif mode == 1:
                for y in range(0, self.cy):
                    self.grid[y] = [" "] * self.cols
                for x in range(0, self.cx + 1):
                    self.grid[self.cy][x] = " "
        elif cmd == "K":
            mode = nums[0] if nums else 0
            if mode == 0:
                for x in range(self.cx, self.cols):
                    self.grid[self.cy][x] = " "
            elif mode == 1:
                for x in range(0, self.cx + 1):
                    self.grid[self.cy][x] = " "
            elif mode == 2:
                self.grid[self.cy] = [" "] * self.cols
        elif cmd == "L":
            cnt = nums[0] if nums and nums[0] > 0 else 1
            for _ in range(min(cnt, self.rows - self.cy)):
                self.grid.insert(self.cy, [" "] * self.cols)
                self.grid.pop()
        elif cmd == "M":
            cnt = nums[0] if nums and nums[0] > 0 else 1
            for _ in range(min(cnt, self.rows - self.cy)):
                self.grid.pop(self.cy)
                self.grid.append([" "] * self.cols)
        elif cmd == "P":
            cnt = nums[0] if nums and nums[0] > 0 else 1
            row = self.grid[self.cy]
            self.grid[self.cy] = (
                row[: self.cx] + row[self.cx + cnt :] + [" "] * min(cnt, self.cols - self.cx)
            )
        elif cmd == "@":
            cnt = nums[0] if nums and nums[0] > 0 else 1
            row = self.grid[self.cy]
            self.grid[self.cy] = (row[: self.cx] + [" "] * cnt + row[self.cx :])[: self.cols]
        elif cmd == "m":
            if any(x != 0 for x in nums):
                self.sgr_seen = True

    def lines(self) -> list[str]:
        return ["".join(r).rstrip() for r in self.grid]

    def text(self) -> str:
        return "\n".join(self.lines())


def run_pty_interactive(
    binary: pathlib.Path,
    setup_elisp: str,
    keys: list[str],
    cols: int = 80,
    rows: int = 24,
    settle_s: float = 0.30,
) -> dict[str, Any]:
    """Run an interactive 80x24 `-Q -nw` session in a controlling PTY and capture grid + cursor."""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    # Strict headless isolation: never touch live WAYLAND_DISPLAY / DISPLAY
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)

    wrapper = (
        "(progn "
        "(setq inhibit-startup-screen t inhibit-startup-echo-area-message t "
        "initial-scratch-message nil) "
        f"{setup_elisp} "
        "(redisplay t))"
    )

    def _child_ctty() -> None:
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

    t0 = time.monotonic()
    proc = subprocess.Popen(
        ["nice", "-n", "19", str(binary), "-Q", "-nw", "--eval", wrapper],
        cwd=ROOT,
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        preexec_fn=_child_ctty,
    )
    os.close(slave)

    vt = MiniVT100(cols=cols, rows=rows)
    raw_bytes = 0

    def drain(duration: float, quiet_exit: float = 0.12) -> None:
        nonlocal raw_bytes
        deadline = time.monotonic() + duration
        last_rx = time.monotonic()
        while time.monotonic() < deadline:
            rem = deadline - time.monotonic()
            r, _, _ = select.select([master], [], [], min(0.03, rem))
            if r:
                try:
                    data = os.read(master, 8192)
                except OSError:
                    break
                if not data:
                    break
                raw_bytes += len(data)
                vt.feed(data.decode("utf-8", errors="replace"))
                last_rx = time.monotonic()
            else:
                if raw_bytes > 0 and (time.monotonic() - last_rx) >= quiet_exit:
                    break

    try:
        # Initial boot + setup settle
        drain(1.4, quiet_exit=0.22)
        # Send C-l redraw sync when keys is empty so initial frame is guaranteed flushed
        eff_keys = list(keys) if keys else ["C-l"]
        for tok in eff_keys:
            if tok.startswith("WAIT:"):
                try:
                    w = float(tok.split(":", 1)[1])
                except ValueError:
                    w = 0.2
                drain(min(w, 1.5), quiet_exit=min(w, 1.5))
                continue
            payload = encode_key(tok)
            if payload:
                try:
                    os.write(master, payload)
                except OSError:
                    break
            drain(settle_s, quiet_exit=0.12)

        # Final screen capture BEFORE sending quit
        drain(0.35, quiet_exit=0.18)
        snap_lines = vt.lines()
        snap_cursor = [vt.cy, vt.cx]
        snap_sgr = vt.sgr_seen
        alive_before_quit = proc.poll() is None

        if alive_before_quit:
            for q in (b"\x07", b"\x07", b"\x18\x03"):
                try:
                    os.write(master, q)
                    time.sleep(0.05)
                except OSError:
                    break
        try:
            proc.wait(timeout=0.6)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                proc.kill()
            proc.wait(timeout=1.0)
    finally:
        os.close(master)

    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
    non_empty = [f"R{i:02d}: {ln}" for i, ln in enumerate(snap_lines) if ln.strip()]
    return {
        "ok": raw_bytes > 0 and alive_before_quit,
        "raw_bytes": raw_bytes,
        "elapsed_ms": elapsed_ms,
        "cursor": snap_cursor,
        "sgr_seen": snap_sgr,
        "non_empty_lines": non_empty,
        "full_text": "\n".join(snap_lines),
    }


def judge_contracts(
    contracts: list[dict[str, Any]],
    source_name: str,
    oracle: pathlib.Path,
    bloodmacs: pathlib.Path,
    force_cursor: bool = False,
) -> dict[str, Any]:
    """Run Track 3 interactive contracts against Oracle and Bloodmacs."""
    counts = {"TOTAL": 0, "MATCH": 0, "UI_GAP": 0, "INVALID_PROBE": 0}
    results: list[dict[str, Any]] = []

    for c in contracts:
        counts["TOTAL"] += 1
        cid = str(c.get("id", f"UI-{counts['TOTAL']:02d}"))
        setup = str(c.get("setup_elisp", ""))
        keys = list(c.get("keys", []))
        exp_pres = list(c.get("expect_present", []))
        exp_abs = list(c.get("expect_absent", []))
        # Cursor checking enabled by default; probe may opt out unless --force-cursor is set
        check_cursor = True if force_cursor else bool(c.get("check_cursor", True))

        ora = run_pty_interactive(oracle, setup, keys)
        if not ora["ok"]:
            counts["INVALID_PROBE"] += 1
            results.append(
                {
                    "id": cid,
                    "status": "INVALID_PROBE",
                    "reason": "oracle_failed_to_render",
                    "claim": c.get("claim", ""),
                }
            )
            continue

        ora_txt = ora["full_text"]
        bad_pres = [s for s in exp_pres if s not in ora_txt]
        bad_abs = [s for s in exp_abs if s in ora_txt]
        if bad_pres or bad_abs:
            counts["INVALID_PROBE"] += 1
            results.append(
                {
                    "id": cid,
                    "status": "INVALID_PROBE",
                    "reason": f"oracle_mismatch(missing_pres={bad_pres}, present_abs={bad_abs})",
                    "claim": c.get("claim", ""),
                    "oracle_cursor": ora["cursor"],
                    "oracle_lines": ora["non_empty_lines"][:10],
                }
            )
            continue

        bm = run_pty_interactive(bloodmacs, setup, keys)
        bm_txt = bm["full_text"]
        bm_miss_pres = [s for s in exp_pres if s not in bm_txt]
        bm_hit_abs = [s for s in exp_abs if s in bm_txt]
        cursor_diff = check_cursor and (bm["cursor"] != ora["cursor"])

        if not bm["ok"] or bm_miss_pres or bm_hit_abs or cursor_diff:
            counts["UI_GAP"] += 1
            status = "UI_GAP"
        else:
            counts["MATCH"] += 1
            status = "MATCH"

        results.append(
            {
                "id": cid,
                "status": status,
                "claim": c.get("claim", ""),
                "source_ref": c.get("source_ref", ""),
                "diff_summary": {
                    "bm_ok": bm["ok"],
                    "bm_missing_expected": bm_miss_pres,
                    "bm_unexpected_present": bm_hit_abs,
                    "check_cursor": check_cursor,
                    "cursor_diff": cursor_diff,
                    "cursor_ora": ora["cursor"],
                    "cursor_bm": bm["cursor"],
                    "exact_lines_match": ora["non_empty_lines"] == bm["non_empty_lines"],
                },
                "oracle_lines": ora["non_empty_lines"][:12],
                "bm_lines": bm["non_empty_lines"][:12],
            }
        )

    return {"probe_file": source_name, "counts": counts, "results": results}


def judge_file(
    probe_path: pathlib.Path,
    oracle: pathlib.Path = DEFAULT_ORACLE,
    bloodmacs: pathlib.Path = DEFAULT_BLOODMACS,
    force_cursor: bool = False,
) -> dict[str, Any]:
    raw = json.loads(probe_path.read_text(encoding="utf-8"))
    contracts = raw["contracts"] if isinstance(raw, dict) else raw
    return judge_contracts(
        contracts,
        source_name=str(probe_path),
        oracle=oracle,
        bloodmacs=bloodmacs,
        force_cursor=force_cursor,
    )


MINIBUF_CURSOR_PROBES: list[dict[str, Any]] = [
    {
        "id": "XD-09",
        "source_ref": "xdisp.c:resize_mini_window",
        "claim": (
            "Expanded multi-line after-string minibuffer matches Oracle GNU Emacs 32.0.50 "
            "cursor (row, col) parity"
        ),
        "setup_elisp": (
            '(progn (switch-to-buffer (get-buffer-create "*t*")) (erase-buffer) '
            '(insert "BASE_BUF") (setq resize-mini-windows t) '
            '(local-set-key (kbd "C-c m") (lambda () (interactive) '
            "(minibuffer-with-setup-hook (lambda () "
            "(let ((ov (make-overlay (point-max) (point-max)))) "
            '(overlay-put ov \'after-string "\\nMINI_CAND_1\\nMINI_CAND_2\\nMINI_CAND_3"))) '
            '(read-from-minibuffer "MB_PROMPT: ")))))'
        ),
        "keys": ["C-c", "m", "WAIT:0.2"],
        "expect_present": ["MB_PROMPT:", "MINI_CAND_1", "MINI_CAND_2", "MINI_CAND_3"],
        "expect_absent": [],
        "check_cursor": True,
    },
    {
        "id": "KM-03",
        "source_ref": "minibuf.c:read_minibuf",
        "claim": (
            "Live post-command-hook after-string minibuffer matches Oracle GNU Emacs 32.0.50 "
            "cursor (row, col) parity"
        ),
        "setup_elisp": (
            '(progn (switch-to-buffer (get-buffer-create "*t*")) (erase-buffer) '
            "(setq my-mb-ov nil) "
            "(add-hook 'minibuffer-setup-hook (lambda () "
            "(setq my-mb-ov (make-overlay (point-max) (point-max))) "
            "(add-hook 'post-command-hook (lambda () "
            "(when (overlayp my-mb-ov) "
            "(move-overlay my-mb-ov (point-max) (point-max)) "
            '(overlay-put my-mb-ov \'after-string (concat " | LIVE_FILTER:" (minibuffer-contents))))) '
            "nil t))) "
            '(local-set-key (kbd "C-c f") (lambda () (interactive) (read-from-minibuffer "FILTER: "))))'
        ),
        "keys": ["C-c", "f", "a", "b"],
        "expect_present": ["FILTER:", "LIVE_FILTER:ab"],
        "expect_absent": ["LIVE_FILTER:a "],
        "check_cursor": True,
    },
]


def run_verify_minibuf_cursor(
    oracle: pathlib.Path,
    bloodmacs: pathlib.Path,
    out_path: pathlib.Path | None = None,
) -> int:
    """Run XD-09 and KM-03 differential cursor regression checks against Oracle."""
    report = judge_contracts(
        MINIBUF_CURSOR_PROBES,
        source_name="<verify-minibuf-cursor>",
        oracle=oracle,
        bloodmacs=bloodmacs,
        force_cursor=True,
    )
    all_match = (
        report["counts"]["MATCH"] == len(MINIBUF_CURSOR_PROBES)
        and report["counts"]["UI_GAP"] == 0
        and report["counts"]["INVALID_PROBE"] == 0
    )
    payload = {
        "mode": "verify-minibuf-cursor",
        "pass": all_match,
        "counts": report["counts"],
        "results": report["results"],
    }
    if out_path:
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if all_match else 1


def run_planted_bad(oracle: pathlib.Path, out_path: pathlib.Path | None = None) -> int:
    """Run planted-bad Track 3 UI calibration against real Oracle GNU Emacs 32.0.50.

    Verifies:
      1. PB-UI-TEXT    -> UI_GAP (planted missing screen string)
      2. PB-UI-CURSOR  -> UI_GAP (exact screen text matches, planted cursor row/col diverges)
      3. PB-UI-INVALID -> INVALID_PROBE (probe fails on Oracle -> 0% FP)
      4. PB-UI-MATCH   -> MATCH (control screen + cursor check against Oracle)

    Exits 2 when all planted UI defects are caught and 0% FP holds.
    Exits 0 if any planted check fails so `test $? -ne 0` detects a broken judge.
    """
    if not oracle.exists():
        print(f"ERROR: Oracle binary not found: {oracle}", file=sys.stderr)
        return 1

    sim_script = """#!/usr/bin/env python3
import select, sys, termios, tty

expr = sys.argv[-1]
fd = sys.stdin.fileno()
try:
    old = termios.tcgetattr(fd)
    tty.setraw(fd)
except Exception:
    old = None

def emit(seq: str) -> None:
    sys.stdout.write(seq)
    sys.stdout.flush()

if "PB_UI_TEXT_TAG" in expr:
    # Deliberately omit expected screen string
    emit("\\x1b[2J\\x1b[1;1HWRONG_PLANTED_SCREEN_TEXT\\x1b[1;1H")
elif "PB_UI_CURSOR_TAG" in expr:
    # Match visible screen string, but place cursor at wrong (row=6, col=10) -> (5, 9)
    emit("\\x1b[2J\\x1b[1;1HPB_UI_CURSOR_TAG\\x1b[6;10H")
elif "PB_UI_MATCH_TAG" in expr:
    # Match both text and exact Oracle cursor (row=2, col=17 -> [1, 16], below row-0 menu bar)
    emit("\\x1b[2J\\x1b[2;1HPB_UI_MATCH_TAG!\\x1b[2;17H")
else:
    emit("\\x1b[2J\\x1b[1;1HUNKNOWN")

# Stay alive in PTY until judge sends C-x C-c (0x18 0x03)
buf = b""
while True:
    r, _, _ = select.select([fd], [], [], 3.0)
    if not r:
        break
    ch = sys.stdin.buffer.read(1)
    if not ch:
        break
    buf += ch
    if b"\\x18\\x03" in buf:
        break
if old is not None:
    try:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except Exception:
        pass
"""

    planted_contracts = [
        {
            "id": "PB-UI-TEXT",
            "claim": "Planted missing expected screen string must be classified as UI_GAP",
            "setup_elisp": (
                '(progn (switch-to-buffer (get-buffer-create "*t*")) '
                '(erase-buffer) (insert "PB_UI_TEXT_TAG"))'
            ),
            "keys": [],
            "expect_present": ["PB_UI_TEXT_TAG"],
            "expect_absent": [],
            "check_cursor": False,
        },
        {
            "id": "PB-UI-CURSOR",
            "claim": "Planted cursor (row, col) mismatch with matching text must be classified as UI_GAP",
            "setup_elisp": (
                '(progn (switch-to-buffer (get-buffer-create "*t*")) '
                '(erase-buffer) (insert "PB_UI_CURSOR_TAG"))'
            ),
            "keys": [],
            "expect_present": ["PB_UI_CURSOR_TAG"],
            "expect_absent": [],
            "check_cursor": True,
        },
        {
            "id": "PB-UI-INVALID",
            "claim": "Probe whose expectation is absent on Oracle must be INVALID_PROBE (0% FP)",
            "setup_elisp": (
                '(progn (switch-to-buffer (get-buffer-create "*t*")) '
                '(erase-buffer) (insert "ORACLE_VISIBLE_ONLY"))'
            ),
            "keys": [],
            "expect_present": ["IMPOSSIBLE_ORACLE_STRING_99999"],
            "expect_absent": [],
            "check_cursor": True,
        },
        {
            "id": "PB-UI-MATCH",
            "claim": "Control probe with matching screen text and exact cursor (row, col) must MATCH",
            "setup_elisp": (
                '(progn (switch-to-buffer (get-buffer-create "*t*")) '
                '(erase-buffer) (insert "PB_UI_MATCH_TAG!"))'
            ),
            "keys": [],
            "expect_present": ["PB_UI_MATCH_TAG!"],
            "expect_absent": [],
            "check_cursor": True,
        },
    ]

    with tempfile.TemporaryDirectory(prefix="bloodmacs_pty_judge_planted_") as tmp:
        sim_bin = pathlib.Path(tmp) / "planted_bad_tui.py"
        sim_bin.write_text(sim_script, encoding="utf-8")
        sim_bin.chmod(sim_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        report = judge_contracts(
            planted_contracts,
            source_name="<planted-bad-ui-calibration>",
            oracle=oracle,
            bloodmacs=sim_bin,
        )

    by_id = {r["id"]: r for r in report["results"]}
    checks = {
        "missing_screen_text_detected": (
            by_id["PB-UI-TEXT"]["status"] == "UI_GAP"
            and "PB_UI_TEXT_TAG" in by_id["PB-UI-TEXT"]["diff_summary"]["bm_missing_expected"]
        ),
        "cursor_mismatch_detected": (
            by_id["PB-UI-CURSOR"]["status"] == "UI_GAP"
            and not by_id["PB-UI-CURSOR"]["diff_summary"]["bm_missing_expected"]
            and by_id["PB-UI-CURSOR"]["diff_summary"]["cursor_diff"] is True
        ),
        "oracle_broken_invalid_probe": by_id["PB-UI-INVALID"]["status"] == "INVALID_PROBE",
        "control_match_ok": by_id["PB-UI-MATCH"]["status"] == "MATCH",
    }
    calibration_ok = all(checks.values())
    payload = {
        "mode": "planted-bad",
        "calibration_ok": calibration_ok,
        "checks": checks,
        "counts": report["counts"],
        "results": report["results"],
    }
    if out_path:
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    if calibration_ok:
        return 2
    print("CALIBRATION_FAILURE: Track 3 judge missed a planted UI defect or misclassified a probe", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Track 3 Interactive 80x24 -Q -nw PTY Screen & Cursor Differential Judge"
    )
    ap.add_argument("files", nargs="*", type=pathlib.Path, help="Interactive probe JSON files")
    ap.add_argument("--out", type=pathlib.Path, default=None, help="Optional JSON report output path")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any UI_GAP is found or 0 valid probes ran")
    ap.add_argument(
        "--force-cursor",
        action="store_true",
        help="Enforce cursor (row, col) parity even when a probe sets check_cursor=false",
    )
    ap.add_argument(
        "--verify-minibuf-cursor",
        action="store_true",
        help="Run built-in XD-09 & KM-03 minibuffer cursor parity regression checks vs Oracle",
    )
    ap.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run planted-bad UI calibration (missing screen string + cursor mismatch + zero-FP guard; exits 2)",
    )
    ap.add_argument("--oracle", type=pathlib.Path, default=DEFAULT_ORACLE, help="Path to Oracle Emacs binary")
    ap.add_argument("--bloodmacs", type=pathlib.Path, default=DEFAULT_BLOODMACS, help="Path to Bloodmacs binary")
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad(oracle=args.oracle, out_path=args.out)

    if args.verify_minibuf_cursor:
        return run_verify_minibuf_cursor(oracle=args.oracle, bloodmacs=args.bloodmacs, out_path=args.out)

    if not args.files:
        ap.error("Provide at least one probe JSON file, or use --verify-minibuf-cursor / --planted-bad")

    reports = [
        judge_file(f, oracle=args.oracle, bloodmacs=args.bloodmacs, force_cursor=args.force_cursor)
        for f in args.files
    ]
    if args.out:
        args.out.write_text(json.dumps({"reports": reports}, indent=2), encoding="utf-8")

    total_gaps = 0
    total_valid = 0
    for r in reports:
        c = r["counts"]
        total_gaps += c["UI_GAP"]
        total_valid += c["TOTAL"] - c["INVALID_PROBE"]
        print(f"=== {pathlib.Path(r['probe_file']).name} ===")
        print(json.dumps(c, indent=2))
        for item in r["results"]:
            if item["status"] != "MATCH":
                print(f"  [{item['status']:13s}] {item['id']} | {item['claim'][:80]}")
                if item["status"] == "UI_GAP":
                    print(f"      DIFF: {item['diff_summary']}")
                    print(f"      ORA : {item['oracle_lines'][:6]}")
                    print(f"      BM  : {item['bm_lines'][:6]}")
                else:
                    print(f"      WHY : {item.get('reason')}")

    if args.strict and (total_gaps > 0 or total_valid == 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
