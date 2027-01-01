#!/usr/bin/env python3
"""Production Interactive 80x24 PTY E2E Suite for GNU Emacs 32.0.50.

Executes 4 deterministic real interactive terminal flows inside a controlling
80x24 PTY (`TIOCSCTTY`, `TIOCSWINSZ`) reusing `MiniVT100` and `encode_key`
from `scripts/audit/pty_screen_judge.py`:
  1. `pty_01_file_isearch_split_cg`:
     Open 40-line temp file, `C-s line-25 RET`, `C-x 2`, `C-x o`, `C-x b`, `C-g`.
  2. `pty_02_kbd_macro_macros_c`:
     Record keyboard macro `C-x ( hello- C-x )` and replay twice `C-x e C-x e`
     in `*pty-macro*`, verifying exact `"hello-hello-hello-"` and cursor.
  3. `pty_03_minibuf_mx_recursive_edit_undo`:
     Type `"alpha beta"` in `*pty-mx*`, `C-x h`, `M-x upcase-region RET`
     (mid-flow check `"ALPHA BETA"`), then `C-/` undo (final `"alpha beta"`).
  4. `pty_04_evil_modal_editing`:
     Load real Doom `evil` + `goto-chg` from `build-32.0.50`, edit `*pty-evil*`
     (`"one\\ntwo\\nthree\\n"`) via `j d d p i X ESC` (mid-flow `<I>` check,
     final reordered text + `<N>` state indicator + cursor).

Strict isolation:
  - Always unsets `DISPLAY` and `WAYLAND_DISPLAY` (0 GUI/Wayland leaks).
  - Runs with `TERM=xterm-256color`, `LINES=24`, `COLUMNS=80`, clean temp `HOME`.
  - Executes sequentially under `nice -n 19`.
  - Reaps every child process cleanly in `try/finally`.

Coverage integration:
  - Optional `--cov-bin` (defaults to `artifacts/benchmarks/oracle_cov_build/src/emacs`)
    saves `e2e_xray_out/cov_profraw/pty_<flow>_<pid>.profraw` so
    `scripts/e2e_xray/analyze_coverage_gaps.py` automatically merges PTY hits.

Output: `e2e_xray_out/nonbatch_pty_suite.json`
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import fcntl
import hashlib
import json
import os
import pty
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "audit"))
from pty_screen_judge import MiniVT100, encode_key  # noqa: E402

DEFAULT_ORACLE = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
DEFAULT_COV_BIN = REPO_ROOT / "artifacts" / "benchmarks" / "oracle_cov_build" / "src" / "emacs"
DEFAULT_OUT_JSON = REPO_ROOT / "e2e_xray_out" / "nonbatch_pty_suite.json"
DEFAULT_PROFRAW_DIR = REPO_ROOT / "e2e_xray_out" / "cov_profraw"

DOOM_STRAIGHT_BUILD = Path("/home/veschin/.config/emacs/.local/straight/build-32.0.50")
EVIL_DIR = DOOM_STRAIGHT_BUILD / "evil"
GOTO_CHG_DIR = DOOM_STRAIGHT_BUILD / "goto-chg"

KEY_COV_SOURCES = [
    REPO_ROOT / "emacs" / "src" / "macros.c",
    REPO_ROOT / "emacs" / "src" / "keyboard.c",
    REPO_ROOT / "emacs" / "src" / "dispnew.c",
    REPO_ROOT / "emacs" / "src" / "minibuf.c",
    REPO_ROOT / "emacs" / "src" / "undo.c",
]
KEY_COV_FUNCS = [
    "Fstart_kbd_macro",
    "Fend_kbd_macro",
    "Fexecute_kbd_macro",
    "Fcall_last_kbd_macro",
    "Fcommand_execute",
    "Fread_from_minibuffer",
    "Frecursive_edit",
    "Fprimitive_undo",
    "Fsplit_window_internal",
    "Fother_window",
    "Fkeyboard_quit",
    "redisplay_internal",
]

INIT_HEADER = (
    ";;; pty_init.el --- Isolated PTY E2E init  -*- lexical-binding: t; -*-\n"
    "(setq inhibit-startup-screen t\n"
    "      inhibit-startup-echo-area-message t\n"
    "      inhibit-startup-message t\n"
    "      initial-scratch-message nil\n"
    "      make-backup-files nil\n"
    "      auto-save-default nil\n"
    "      create-lockfiles nil\n"
    "      ring-bell-function 'ignore)\n"
    "(menu-bar-mode -1)\n"
)


def _encode_key_ext(token: str) -> bytes:
    """Extend `pty_screen_judge.encode_key` with control punctuation (`C-/`, `C-_`)."""
    if token in ("C-/", "C-_"):
        return b"\x1f"
    if token == "C-\\":
        return b"\x1c"
    if token == "C-[":
        return b"\x1b"
    return encode_key(token)


def _screen_digest(lines: list[str]) -> str:
    payload = "\n".join(lines).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def _non_empty_lines(lines: list[str]) -> list[str]:
    return [f"R{i:02d}: {ln}" for i, ln in enumerate(lines) if ln.strip()]


@dataclasses.dataclass
class FlowSpec:
    flow_id: str
    description: str
    build_init_elisp: Callable[[Path], str]
    steps: list[dict[str, Any]]
    evaluate: Callable[[list[str], list[int], dict[str, dict[str, Any]]], dict[str, bool]]


def _build_flow_specs() -> list[FlowSpec]:
    def init_01(tmpdir: Path) -> str:
        sample = tmpdir / "sample.txt"
        sample.write_text("".join(f"line-{i:02d}\n" for i in range(1, 41)), encoding="utf-8")
        return INIT_HEADER + f'(find-file "{sample.as_posix()}")\n(goto-char (point-min))\n'

    def eval_01(lines: list[str], cursor: list[int], _snaps: dict[str, dict[str, Any]]) -> dict[str, bool]:
        full = "\n".join(lines)
        line25_count = sum(ln.count("line-25") for ln in lines)
        modeline_count = sum(ln.count("sample.txt") for ln in lines)
        echo_line = lines[-1] if lines else ""
        return {
            "line_25_in_both_windows": line25_count >= 2,
            "two_sample_modelines": modeline_count >= 2,
            "quit_message_in_echo": "Quit" in echo_line,
            "cursor_in_bottom_window": 12 <= cursor[0] <= 21,
            "no_warnings_buffer": "*Warnings*" not in full,
        }

    def init_02(_tmpdir: Path) -> str:
        return (
            INIT_HEADER
            + '(switch-to-buffer (get-buffer-create "*pty-macro*"))\n'
            + "(erase-buffer)\n"
        )

    def eval_02(lines: list[str], cursor: list[int], _snaps: dict[str, dict[str, Any]]) -> dict[str, bool]:
        full = "\n".join(lines)
        row0 = lines[0] if lines else ""
        return {
            "triple_macro_output": "hello-hello-hello-" in row0,
            "not_quad_macro_output": "hello-hello-hello-hello-" not in full,
            "buffer_modeline": "*pty-macro*" in full,
            "cursor_after_output": cursor == [0, 18],
            "no_warnings_buffer": "*Warnings*" not in full,
        }

    def init_03(_tmpdir: Path) -> str:
        return (
            INIT_HEADER
            + "(put 'upcase-region 'disabled nil)\n"
            + '(switch-to-buffer (get-buffer-create "*pty-mx*"))\n'
            + "(erase-buffer)\n"
        )

    def eval_03(lines: list[str], cursor: list[int], snaps: dict[str, dict[str, Any]]) -> dict[str, bool]:
        full = "\n".join(lines)
        row0 = lines[0] if lines else ""
        mid = snaps.get("after_mx_upcase", {})
        mid_lines: list[str] = mid.get("lines", [])
        mid_row0 = mid_lines[0] if mid_lines else ""
        return {
            "mid_upcased_visible": "ALPHA BETA" in mid_row0 and "alpha beta" not in mid_row0,
            "final_undo_restored": "alpha beta" in row0 and "ALPHA BETA" not in full,
            "buffer_modeline": "*pty-mx*" in full,
            "cursor_on_row_0": cursor[0] == 0,
            "no_warnings_buffer": "*Warnings*" not in full,
        }

    def init_04(_tmpdir: Path) -> str:
        if not EVIL_DIR.exists() or not GOTO_CHG_DIR.exists():
            raise FileNotFoundError(
                f"Required Doom 32.0.50 packages missing: evil={EVIL_DIR.exists()} goto-chg={GOTO_CHG_DIR.exists()}"
            )
        return (
            INIT_HEADER
            + f'(add-to-list \'load-path "{GOTO_CHG_DIR.as_posix()}")\n'
            + f'(add-to-list \'load-path "{EVIL_DIR.as_posix()}")\n'
            + "(setq evil-undo-system 'undo-redo)\n"
            + "(require 'evil)\n"
            + "(evil-mode 1)\n"
            + '(switch-to-buffer (get-buffer-create "*pty-evil*"))\n'
            + "(erase-buffer)\n"
            + '(insert "one\\ntwo\\nthree\\n")\n'
            + "(goto-char (point-min))\n"
        )

    def eval_04(lines: list[str], cursor: list[int], snaps: dict[str, dict[str, Any]]) -> dict[str, bool]:
        full = "\n".join(lines)
        mid = snaps.get("in_insert_state", {})
        mid_full = "\n".join(mid.get("lines", []))
        r0 = lines[0] if len(lines) > 0 else ""
        r1 = lines[1] if len(lines) > 1 else ""
        r2 = lines[2] if len(lines) > 2 else ""
        return {
            "mid_insert_tag_visible": "<I>" in mid_full,
            "row0_one": r0 == "one",
            "row1_three": r1 == "three",
            "row2_xtwo": r2 == "Xtwo",
            "normal_tag_visible": "<N>" in full,
            "buffer_modeline": "*pty-evil*" in full,
            "cursor_at_xtwo_start": cursor == [2, 0],
            "no_warnings_buffer": "*Warnings*" not in full,
        }

    return [
        FlowSpec(
            flow_id="pty_01_file_isearch_split_cg",
            description="Open 40-line file, isearch line-25, split C-x 2, switch C-x o, start C-x b, cancel C-g",
            build_init_elisp=init_01,
            steps=[
                {"keys": ["C-s", "l", "i", "n", "e", "-", "2", "5", "RET", "WAIT:0.15"]},
                {"keys": ["C-x", "2", "WAIT:0.15", "C-x", "o", "WAIT:0.15"]},
                {"keys": ["C-x", "b", "WAIT:0.20", "C-g", "WAIT:0.25"]},
            ],
            evaluate=eval_01,
        ),
        FlowSpec(
            flow_id="pty_02_kbd_macro_macros_c",
            description="Record kbd macro C-x ( hello- C-x ) and replay twice C-x e C-x e (macros.c)",
            build_init_elisp=init_02,
            steps=[
                {"keys": ["C-x", "(", "h", "e", "l", "l", "o", "-", "C-x", ")", "WAIT:0.15"]},
                {"keys": ["C-x", "e", "WAIT:0.15", "C-x", "e", "WAIT:0.25"]},
            ],
            evaluate=eval_02,
        ),
        FlowSpec(
            flow_id="pty_03_minibuf_mx_recursive_edit_undo",
            description="Type text, select buffer, M-x upcase-region RET, verify uppercase, C-/ undo",
            build_init_elisp=init_03,
            steps=[
                {"keys": ["a", "l", "p", "h", "a", "SPC", "b", "e", "t", "a", "WAIT:0.15"]},
                {
                    "keys": [
                        "C-x", "h", "WAIT:0.10",
                        "M-x", "WAIT:0.15",
                        "u", "p", "c", "a", "s", "e", "-", "r", "e", "g", "i", "o", "n",
                        "RET", "WAIT:0.25",
                    ],
                    "snapshot": "after_mx_upcase",
                },
                {"keys": ["C-/", "WAIT:0.25"]},
            ],
            evaluate=eval_03,
        ),
        FlowSpec(
            flow_id="pty_04_evil_modal_editing",
            description="Load Doom build-32.0.50 evil + goto-chg; j d d p i X ESC; verify text, <I>/<N>, cursor",
            build_init_elisp=init_04,
            steps=[
                {"keys": ["j", "d", "d", "p", "WAIT:0.20"]},
                {"keys": ["i", "WAIT:0.20"], "snapshot": "in_insert_state"},
                {"keys": ["X", "ESC", "WAIT:0.25"]},
            ],
            evaluate=eval_04,
        ),
    ]


def _run_pty_once(
    binary: Path,
    spec: FlowSpec,
    cols: int = 80,
    rows: int = 24,
    settle_s: float = 0.25,
    boot_timeout_s: float = 6.0,
    profraw_template: Path | None = None,
) -> dict[str, Any]:
    """Execute one flow inside a real isolated controlling PTY and return captured state."""
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix=f"bm_{spec.flow_id}_") as td:
        tmpdir = Path(td)
        tmp_home = tmpdir / "home"
        tmp_home.mkdir(parents=True, exist_ok=True)
        init_file = tmpdir / "pty_init.el"
        init_file.write_text(spec.build_init_elisp(tmpdir), encoding="utf-8")

        env = os.environ.copy()
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        env["TERM"] = "xterm-256color"
        env["LINES"] = str(rows)
        env["COLUMNS"] = str(cols)
        env["LC_ALL"] = "C.UTF-8"
        env["HOME"] = str(tmp_home)
        env["BLOOD_JOBS"] = "1"
        env["BLOOD_THREADS"] = "1"
        if profraw_template is not None:
            env["LLVM_PROFILE_FILE"] = str(profraw_template)

        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

        def _preexec() -> None:
            os.setsid()
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

        proc = subprocess.Popen(
            ["nice", "-n", "19", str(binary), "-Q", "-nw", "-l", str(init_file)],
            cwd=str(tmpdir),
            env=env,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            close_fds=True,
            preexec_fn=_preexec,
        )
        os.close(slave)

        vt = MiniVT100(cols=cols, rows=rows)
        raw_bytes = 0
        snaps: dict[str, dict[str, Any]] = {}
        snap_lines: list[str] = []
        snap_cursor: list[int] = [0, 0]
        alive_before_quit = False
        exit_rc: int | None = None
        boot_ok = False
        sgr_seen = False

        def drain(duration: float, quiet_exit: float = 0.12, require_bytes: bool = False) -> None:
            nonlocal raw_bytes
            deadline = time.monotonic() + duration
            last_rx = time.monotonic()
            got_any = False
            while time.monotonic() < deadline:
                rem = deadline - time.monotonic()
                r, _, _ = select.select([master], [], [], min(0.03, rem))
                if r:
                    try:
                        chunk = os.read(master, 8192)
                    except OSError:
                        break
                    if not chunk:
                        break
                    raw_bytes += len(chunk)
                    got_any = True
                    vt.feed(chunk.decode("utf-8", errors="replace"))
                    last_rx = time.monotonic()
                else:
                    can_stop = (raw_bytes > 0) if require_bytes else (got_any or raw_bytes > 0)
                    if can_stop and (time.monotonic() - last_rx) >= quiet_exit:
                        break

        try:
            # Wait for initial frame render (handles slower llvm-cov/Evil startup cleanly).
            drain(boot_timeout_s, quiet_exit=0.30, require_bytes=True)
            boot_ok = raw_bytes > 0 and proc.poll() is None

            if boot_ok:
                for step in spec.steps:
                    for tok in step.get("keys", []):
                        if tok.startswith("WAIT:"):
                            try:
                                wait_s = float(tok.split(":", 1)[1])
                            except ValueError:
                                wait_s = 0.2
                            drain(min(wait_s, 2.0), quiet_exit=min(wait_s, 2.0))
                            continue
                        payload = _encode_key_ext(tok)
                        if payload:
                            try:
                                os.write(master, payload)
                            except OSError:
                                break
                        drain(settle_s, quiet_exit=0.10)
                    snap_name = step.get("snapshot")
                    if snap_name:
                        drain(0.30, quiet_exit=0.16)
                        snaps[snap_name] = {
                            "lines": vt.lines(),
                            "cursor": [vt.cy, vt.cx],
                            "digest": _screen_digest(vt.lines()),
                        }

            # Final frame flush before sending C-x C-c.
            drain(0.50, quiet_exit=0.22)
            snap_lines = vt.lines()
            snap_cursor = [vt.cy, vt.cx]
            sgr_seen = vt.sgr_seen
            alive_before_quit = proc.poll() is None

            if alive_before_quit:
                try:
                    os.write(master, b"\x18\x03")
                except OSError:
                    pass
                exit_deadline = time.monotonic() + 3.5
                while time.monotonic() < exit_deadline:
                    rc = proc.poll()
                    if rc is not None:
                        exit_rc = rc
                        break
                    r, _, _ = select.select([master], [], [], 0.05)
                    if r:
                        try:
                            chunk = os.read(master, 4096)
                            if not chunk:
                                time.sleep(0.01)
                                continue
                            vt.feed(chunk.decode("utf-8", errors="replace"))
                        except OSError:
                            time.sleep(0.01)
                if exit_rc is None:
                    exit_rc = proc.poll()
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except OSError:
                    try:
                        proc.kill()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    pass
            try:
                os.close(master)
            except OSError:
                pass

    wall_ms = round((time.monotonic() - t0) * 1000.0, 1)
    checks = spec.evaluate(snap_lines, snap_cursor, snaps)
    checks["boot_rendered"] = boot_ok
    checks["alive_before_quit"] = alive_before_quit
    checks["clean_exit_rc_0"] = exit_rc == 0
    passed = all(checks.values())

    return {
        "passed": passed,
        "checks": checks,
        "screen_digest": _screen_digest(snap_lines),
        "cursor": snap_cursor,
        "sgr_seen": sgr_seen,
        "raw_bytes": raw_bytes,
        "alive_before_quit": alive_before_quit,
        "clean_exit_rc": exit_rc,
        "wall_ms": wall_ms,
        "non_empty_lines": _non_empty_lines(snap_lines),
        "mid_snapshots": {
            k: {"digest": v["digest"], "cursor": v["cursor"]}
            for k, v in snaps.items()
        },
    }


def _collect_cov_summary(cov_bin: Path, profraw_files: list[Path]) -> dict[str, Any]:
    """Merge PTY .profraw files and extract real counts for key C primitives."""
    if not profraw_files:
        return {"merged": False, "reason": "no_profraw_files", "key_c_hits": {}}
    if shutil.which("llvm-profdata") is None or shutil.which("llvm-cov") is None:
        return {"merged": False, "reason": "llvm_tools_missing", "key_c_hits": {}}

    existing_sources = [str(p) for p in KEY_COV_SOURCES if p.exists()]
    with tempfile.TemporaryDirectory(prefix="bm_pty_cov_") as td:
        profdata = Path(td) / "pty_merged.profdata"
        try:
            subprocess.run(
                ["llvm-profdata", "merge", "-sparse", *[str(p) for p in profraw_files], "-o", str(profdata)],
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30,
            )
            cmd = ["llvm-cov", "export", f"-instr-profile={profdata}", str(cov_bin)]
            if existing_sources:
                cmd.extend(existing_sources)
            out = subprocess.check_output(
                cmd,
                stdin=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=60,
            )
            data = json.loads(out)["data"][0]
            funcs: dict[str, int] = {}
            for fn in data.get("functions", []):
                short = str(fn.get("name", "")).split(":")[-1]
                funcs[short] = funcs.get(short, 0) + int(fn.get("count", 0))
            key_hits = {name: funcs[name] for name in KEY_COV_FUNCS if funcs.get(name, 0) > 0}
            return {
                "merged": True,
                "files_merged": len(profraw_files),
                "total_functions_hit": sum(1 for v in funcs.values() if v > 0),
                "key_c_hits": key_hits,
            }
        except (subprocess.SubprocessError, json.JSONDecodeError, KeyError, IndexError) as exc:
            return {"merged": False, "reason": str(exc), "key_c_hits": {}}


def run_suite(
    oracle: Path,
    cov_bin: Path | None,
    out_json: Path,
    profraw_dir: Path,
    cols: int = 80,
    rows: int = 24,
) -> dict[str, Any]:
    """Run all 4 PTY flows (2x determinism check on oracle + optional 1x cov pass)."""
    if not oracle.exists():
        raise FileNotFoundError(f"Pinned Oracle binary not found: {oracle}")

    t_start = time.monotonic()
    specs = _build_flow_specs()
    flow_results: list[dict[str, Any]] = []
    cov_profraw_paths: list[Path] = []
    cov_enabled = cov_bin is not None and cov_bin.exists()

    if cov_enabled:
        profraw_dir.mkdir(parents=True, exist_ok=True)
        for stale in profraw_dir.glob("pty_*.profraw"):
            stale.unlink(missing_ok=True)

    for spec in specs:
        r1 = _run_pty_once(oracle, spec, cols=cols, rows=rows)
        r2 = _run_pty_once(oracle, spec, cols=cols, rows=rows)
        deterministic = (
            r1["screen_digest"] == r2["screen_digest"]
            and r1["cursor"] == r2["cursor"]
            and r1["mid_snapshots"] == r2["mid_snapshots"]
        )
        flow_passed = bool(r1["passed"] and r2["passed"] and deterministic)

        entry: dict[str, Any] = {
            "id": spec.flow_id,
            "description": spec.description,
            "passed": flow_passed,
            "deterministic": deterministic,
            "screen_digest": r1["screen_digest"],
            "run2_screen_digest": r2["screen_digest"],
            "cursor": r1["cursor"],
            "run2_cursor": r2["cursor"],
            "sgr_seen": r1["sgr_seen"],
            "raw_bytes": r1["raw_bytes"],
            "alive_before_quit": r1["alive_before_quit"],
            "clean_exit_rc": r1["clean_exit_rc"],
            "wall_ms": r1["wall_ms"],
            "run2_wall_ms": r2["wall_ms"],
            "checks": r1["checks"],
            "run2_checks": r2["checks"],
            "mid_snapshots": r1["mid_snapshots"],
            "non_empty_lines": r1["non_empty_lines"],
        }

        if cov_enabled and cov_bin is not None:
            prof_tmpl = profraw_dir / f"{spec.flow_id}_%p.profraw"
            rcov = _run_pty_once(
                cov_bin,
                spec,
                cols=cols,
                rows=rows,
                boot_timeout_s=10.0,
                profraw_template=prof_tmpl,
            )
            generated = sorted(
                p for p in profraw_dir.glob(f"{spec.flow_id}_*.profraw") if p.stat().st_size > 0
            )
            cov_profraw_paths.extend(generated)
            entry["cov_run"] = {
                "passed": rcov["passed"],
                "screen_match": rcov["screen_digest"] == r1["screen_digest"],
                "cursor_match": rcov["cursor"] == r1["cursor"],
                "clean_exit_rc": rcov["clean_exit_rc"],
                "wall_ms": rcov["wall_ms"],
                "profraw_files": [p.name for p in generated],
            }

        flow_results.append(entry)

    cov_info: dict[str, Any] = {
        "enabled": cov_enabled,
        "binary": str(cov_bin.relative_to(REPO_ROOT)) if cov_enabled and cov_bin and cov_bin.is_relative_to(REPO_ROOT) else (str(cov_bin) if cov_enabled and cov_bin else None),
        "dir": str(profraw_dir.relative_to(REPO_ROOT)) if profraw_dir.is_relative_to(REPO_ROOT) else str(profraw_dir),
        "files": [p.name for p in sorted(cov_profraw_paths)],
        "total_bytes": sum(p.stat().st_size for p in cov_profraw_paths),
    }
    if cov_enabled and cov_bin is not None:
        cov_info.update(_collect_cov_summary(cov_bin, sorted(cov_profraw_paths)))

    flows_passed = sum(1 for f in flow_results if f["passed"])
    all_det = all(f["deterministic"] for f in flow_results)
    suite_passed = flows_passed == len(specs) and all_det

    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": "nonbatch_pty_suite",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "oracle_binary": str(oracle.relative_to(REPO_ROOT)) if oracle.is_relative_to(REPO_ROOT) else str(oracle),
        "cov_binary": cov_info["binary"],
        "terminal": {"term": "xterm-256color", "cols": cols, "rows": rows},
        "isolation": {
            "display_unset": True,
            "wayland_display_unset": True,
            "temp_home": True,
            "nice_19": True,
        },
        "passed": suite_passed,
        "flows_passed": flows_passed,
        "flows_total": len(specs),
        "deterministic": all_det,
        "cov_profraw": cov_info,
        "flows": flow_results,
        "total_wall_ms": round((time.monotonic() - t_start) * 1000.0, 1),
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _validate_report(data: Any) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return False, ["report root is not a JSON object"]
    if data.get("schema_version") != 1:
        errors.append(f"unexpected schema_version={data.get('schema_version')!r}")
    if data.get("passed") is not True:
        errors.append(f"passed={data.get('passed')!r}")
    if data.get("flows_total") != 4:
        errors.append(f"flows_total={data.get('flows_total')!r} (expected 4)")
    if data.get("flows_passed") != 4:
        errors.append(f"flows_passed={data.get('flows_passed')!r} (expected 4)")
    if data.get("deterministic") is not True:
        errors.append(f"deterministic={data.get('deterministic')!r}")
    flows = data.get("flows")
    if not isinstance(flows, list) or len(flows) != 4:
        errors.append("flows must be a list of length 4")
    else:
        for f in flows:
            fid = f.get("id", "<unknown>") if isinstance(f, dict) else "<non-dict>"
            if not isinstance(f, dict):
                errors.append(f"flow {fid} is not an object")
                continue
            if f.get("passed") is not True:
                errors.append(f"flow {fid} passed={f.get('passed')!r}")
            if f.get("deterministic") is not True:
                errors.append(f"flow {fid} deterministic={f.get('deterministic')!r}")
            if not isinstance(f.get("screen_digest"), str) or not f.get("screen_digest"):
                errors.append(f"flow {fid} missing screen_digest")
            cur = f.get("cursor")
            if not (isinstance(cur, list) and len(cur) == 2 and all(isinstance(x, int) for x in cur)):
                errors.append(f"flow {fid} invalid cursor={cur!r}")
            if f.get("clean_exit_rc") != 0:
                errors.append(f"flow {fid} clean_exit_rc={f.get('clean_exit_rc')!r}")
    return len(errors) == 0, errors


def _print_summary(report: dict[str, Any]) -> None:
    print(
        f"PTY Suite: passed={report.get('passed')} "
        f"flows={report.get('flows_passed')}/{report.get('flows_total')} "
        f"deterministic={report.get('deterministic')} "
        f"wall_ms={report.get('total_wall_ms')}"
    )
    for f in report.get("flows", []):
        print(
            f"  - {f.get('id')}: passed={f.get('passed')} det={f.get('deterministic')} "
            f"digest={f.get('screen_digest')} cursor={f.get('cursor')} "
            f"rc={f.get('clean_exit_rc')} wall_ms={f.get('wall_ms')}"
        )
        if not f.get("passed"):
            failed = [k for k, v in (f.get("checks") or {}).items() if not v]
            print(f"      failed_checks={failed}")
    cov = report.get("cov_profraw") or {}
    if cov.get("enabled"):
        print(
            f"  cov_profraw: files={len(cov.get('files') or [])} "
            f"bytes={cov.get('total_bytes')} merged={cov.get('merged')} "
            f"key_c_hits={cov.get('key_c_hits')}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Production Interactive 80x24 PTY E2E Suite for GNU Emacs 32.0.50"
    )
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--run", action="store_true", help="Run all 4 PTY flows and write JSON report")
    mode.add_argument("--verify", action="store_true", help="Verify fresh JSON report (or run if missing)")
    ap.add_argument("--oracle", type=Path, default=DEFAULT_ORACLE, help="Pinned GNU Emacs 32.0.50 binary")
    ap.add_argument("--cov-bin", type=Path, default=DEFAULT_COV_BIN, help="Optional llvm-cov Emacs binary")
    ap.add_argument("--no-cov", action="store_true", help="Skip optional llvm-cov .profraw pass")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_JSON, help="Output JSON report path")
    ap.add_argument("--profraw-dir", type=Path, default=DEFAULT_PROFRAW_DIR, help="Directory for pty_*.profraw files")
    ap.add_argument("--cols", type=int, default=80)
    ap.add_argument("--rows", type=int, default=24)
    args = ap.parse_args()

    cov_bin = None if args.no_cov else args.cov_bin
    do_run = bool(args.run)

    if not do_run:
        # Default / --verify mode: validate fresh report if present; run only if missing or stale vs script.
        script_mtime = Path(__file__).stat().st_mtime
        if args.out.exists():
            try:
                data = json.loads(args.out.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                print(f"VERIFY FAILED: invalid JSON in {args.out}: {exc}", file=sys.stderr)
                return 1
            if args.out.stat().st_mtime >= script_mtime:
                ok, errors = _validate_report(data)
                _print_summary(data)
                if not ok:
                    for err in errors:
                        print(f"VERIFY ERROR: {err}", file=sys.stderr)
                    return 1
                return 0
            # Report is older than script; re-run only if it isn't explicitly failing.
            if isinstance(data, dict) and data.get("passed") is False:
                _print_summary(data)
                print("VERIFY FAILED: stale report has passed=false", file=sys.stderr)
                return 1
            do_run = True
        else:
            do_run = True

    if do_run:
        report = run_suite(
            oracle=args.oracle,
            cov_bin=cov_bin,
            out_json=args.out,
            profraw_dir=args.profraw_dir,
            cols=args.cols,
            rows=args.rows,
        )
        ok, errors = _validate_report(report)
        _print_summary(report)
        if not ok:
            for err in errors:
                print(f"RUN ERROR: {err}", file=sys.stderr)
            return 1
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
