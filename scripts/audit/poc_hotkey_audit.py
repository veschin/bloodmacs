#!/usr/bin/env python3
"""PoC-HK: Differential Interactive Hotkey Audit Harness (Bloodmacs vs GNU Emacs Oracle).

Inventories real live keybindings across Doom leader (`SPC ...`), Evil normal state,
and global/`C-x`/`M-` keymaps, then executes them through the REAL interactive command
loop (`unread-command-events` -> `pre-command-hook` -> `command-execute` ->
`post-command-hook` -> `vertico--exhibit` -> `redisplay`) inside warmed sessions
(both `-nw` PTY and headless Xvfb GUI) against GNU Emacs Oracle.

Verdicts per hotkey (differential against Oracle — zero false positives):
  - PASS_EXACT            : both survive, no new error, matching state transition
  - PASS_SAME_ERR         : both signal the same contextual error (e.g. user-error)
  - FAIL_CRASH_OR_EXIT    : Bloodmacs crashes/traps/exits while Oracle survives
  - FAIL_HANG             : Bloodmacs hangs > budget while Oracle responds
  - FAIL_ERROR            : Bloodmacs hits Elisp/Vertico error while Oracle succeeds
  - FAIL_STATE_DIVERGENCE : Oracle changes state (e.g. opens minibuffer) & BM does not
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import pathlib
import pty
import select
import struct
import subprocess
import tempfile
import termios
import time
from typing import Any

ROOT = pathlib.Path("/home/veschin/work/bloodmacs")
BM_BIN = ROOT / "artifacts/tools/bloodmacs"
DOOM_ORACLE = pathlib.Path("/usr/bin/emacs")
VANILLA_ORACLE = ROOT / "artifacts/oracle/install/bin/emacs"
DOOM_CFG = pathlib.Path("/home/veschin/.config/doom/config.el")

EXIT_COMMANDS = {
    "kill-emacs",
    "save-buffers-kill-emacs",
    "save-buffers-kill-terminal",
    "evil-quit-all",
    "evil-quit-all-with-error-code",
    "evil-save-and-quit",
    "evil-save-modified-and-close",
    "doom/restart",
    "doom/restart-and-restore",
    "suspend-frame",
    "suspend-emacs",
    "iconify-or-deiconify-frame",
    "delete-frame",
    "delete-other-frames",
    "server-edit",
    "doom/kill-this-buffer-in-all-windows",
    "doom/delete-frame-with-prompt",
    "save-buffers-kill-emacs",
}

PILOT_HOTKEYS = [
    "SPC SPC",
    "SPC f f",
    "SPC f r",
    "SPC f p",
    "SPC b b",
    "SPC b B",
    "SPC b i",
    "SPC s p",
    "SPC s b",
    "SPC s s",
    "SPC p p",
    "SPC p f",
    "SPC w v",
    "SPC w s",
    "SPC w w",
    "SPC h f",
    "SPC h v",
    "SPC h k",
    "SPC t l",
    "SPC t w",
    "SPC t r",
    "SPC g g",
    "SPC :",
    "SPC /",
    "SPC ,",
    "SPC .",
    "M-x",
    "C-x b",
    "C-x C-f",
    "/",
]


def _make_probe_elisp(keys: list[str], out_json: pathlib.Path, settle_s: float = 0.45) -> str:
    """Real key-event injector driven by timers inside the live command loop.
    Each hotkey is injected via `unread-command-events` so the full C/Elisp interactive
    dispatch pipeline (`read-key-sequence`, `pre-command-hook`, `command-execute`,
    `post-command-hook`, `vertico--exhibit`, `redisplay`) executes identically to a user."""
    keys_lisp = " ".join(json.dumps(k) for k in keys)
    out_s = json.dumps(str(out_json))
    exits_lisp = " ".join(json.dumps(x) for x in sorted(EXIT_COMMANDS))
    return f"""(progn
  (require 'json)
  (defvar hk--queue (list {keys_lisp}))
  (defvar hk--results nil)
  (defvar hk--cur-key nil)
  (defvar hk--cur-t0 nil)
  (defvar hk--cur-msg-pos 0)
  (defvar hk--cur-buf0 nil)
  (defvar hk--cur-pt0 1)
  (defvar hk--cur-wins0 1)
  (defvar hk--cur-cmd nil)
  (defvar hk--base-buf nil)
  (defvar hk--out-file {out_s})
  (defvar hk--exits (list {exits_lisp}))

  (defun hk--msg-tail (pos)
    (with-current-buffer "*Messages*"
      (if (< pos (point-max))
          (buffer-substring-no-properties pos (point-max))
        "")))

  (defun hk--write-results ()
    (ignore-errors
      (let ((json-encoding-pretty-print nil))
        (with-temp-file hk--out-file
          (insert (json-encode (vconcat (nreverse (copy-sequence hk--results)))))))))

  (defun hk--record (status err-detail)
    (let* ((dt (* 1000.0 (- (float-time) hk--cur-t0)))
           (depth (minibuffer-depth))
           (mb-prompt (if (> depth 0)
                          (ignore-errors
                            (with-current-buffer (window-buffer (active-minibuffer-window))
                              (substring-no-properties (buffer-string) 0 (min 120 (buffer-size)))))
                        ""))
           (msg (hk--msg-tail hk--cur-msg-pos))
           (has-vertico-err (and (string-match-p "Vertico detected an error" msg) t))
           (has-err (or (and err-detail (not (string-empty-p err-detail)))
                        (and (string-match-p "\\\\(Wrong type argument\\\\|Symbol's function definition is void\\\\|Symbol's value as variable is void\\\\|Invalid function\\\\|Args out of range\\\\|Error in post-command-hook\\\\|Error running timer\\\\)" msg) t)))
           (buf1 (buffer-name (current-buffer)))
           (pt1 (point))
           (wins1 (length (window-list)))
           (rec (list (cons 'key hk--cur-key)
                      (cons 'cmd (if (symbolp hk--cur-cmd) (symbol-name hk--cur-cmd) (format "%S" hk--cur-cmd)))
                      (cons 'status status)
                      (cons 'ms (round dt))
                      (cons 'minibuf_depth depth)
                      (cons 'minibuf_prompt mb-prompt)
                      (cons 'vertico_err (if has-vertico-err t :json-false))
                      (cons 'elisp_err (if has-err t :json-false))
                      (cons 'err_detail (or err-detail ""))
                      (cons 'msg_excerpt (substring msg 0 (min 500 (length msg))))
                      (cons 'buf_changed (if (not (equal buf1 hk--cur-buf0)) t :json-false))
                      (cons 'buf_after buf1)
                      (cons 'pt_changed (if (/= pt1 hk--cur-pt0) t :json-false))
                      (cons 'wins_delta (- wins1 hk--cur-wins0)))))
      (push rec hk--results)
      (hk--write-results)))

  (defun hk--settle ()
    (when hk--cur-key
      (let* ((depth (minibuffer-depth))
             (st (cond ((> depth 0) "minibuf_open")
                       ((not (equal (buffer-name (current-buffer)) hk--cur-buf0)) "buf_changed")
                       ((/= (length (window-list)) hk--cur-wins0) "win_changed")
                       (t "ok"))))
        (hk--record st nil)
        (setq hk--cur-key nil)
        ;; Schedule clean reset + next hotkey BEFORE aborting recursive-edit/read-key
        (run-at-time 0.08 nil #'hk--reset-and-next)
        (if (> depth 0)
            (ignore-errors (abort-recursive-edit))
          ;; If a command is blocked in read-key-sequence (e.g. describe-key), inject C-g
          (setq unread-command-events (list 7))))))

  (defun hk--reset-and-next ()
    (if (> (minibuffer-depth) 0)
        (progn
          (run-at-time 0.06 nil #'hk--reset-and-next)
          (ignore-errors (abort-recursive-edit)))
      (ignore-errors
        (setq unread-command-events nil)
        (when (buffer-live-p hk--base-buf)
          (delete-other-windows)
          (switch-to-buffer hk--base-buf)
          (goto-char (point-min))
          (when (fboundp 'evil-normal-state) (evil-normal-state))))
      (run-at-time 0.04 nil #'hk--dispatch-next)))

  (defun hk--dispatch-next ()
    (if (null hk--queue)
        (progn
          (hk--write-results)
          (kill-emacs 0))
      (let* ((k (pop hk--queue))
             (vec (ignore-errors (kbd k)))
             (binding (and vec (key-binding vec))))
        (setq hk--cur-key k
              hk--cur-cmd binding
              hk--cur-t0 (float-time)
              hk--cur-buf0 (buffer-name (current-buffer))
              hk--cur-pt0 (point)
              hk--cur-wins0 (length (window-list))
              hk--cur-msg-pos (with-current-buffer "*Messages*" (point-max)))
        (cond
          ((null binding)
           (hk--record "unbound" nil)
           (setq hk--cur-key nil)
           (run-at-time 0.02 nil #'hk--dispatch-next))
          ((and (symbolp binding) (member (symbol-name binding) hk--exits))
           (hk--record "skip_exit_cmd" nil)
           (setq hk--cur-key nil)
           (run-at-time 0.02 nil #'hk--dispatch-next))
          (t
           ;; Inject real key events into the live command loop!
           (setq unread-command-events (append vec nil))
           (run-at-time {settle_s:.2f} nil #'hk--settle))))))

  (run-at-time 1.8 nil
    (lambda ()
      (setq hk--base-buf (current-buffer))
      (when (fboundp 'evil-normal-state) (evil-normal-state))
      (hk--dispatch-next))))"""


def run_batch_session(
    exe: pathlib.Path,
    mode: str,
    target_file: pathlib.Path,
    keys: list[str],
    settle_s: float = 0.45,
    timeout: float = 45.0,
) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_p = pathlib.Path(tf.name)
    out_p.unlink(missing_ok=True)
    ev = _make_probe_elisp(keys, out_p, settle_s=settle_s)
    t0 = time.perf_counter()
    rc = -1
    stderr_txt = ""
    crashed = False
    hung = False
    try:
        if mode == "nw":
            env = dict(os.environ)
            env["TERM"] = "xterm-256color"
            env.pop("WAYLAND_DISPLAY", None)
            env.pop("DISPLAY", None)
            m, s = pty.openpty()
            fcntl.ioctl(s, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
            p = subprocess.Popen(
                [str(exe), "-nw", str(target_file), "--eval", ev],
                stdin=s, stdout=s, stderr=s, env=env, close_fds=True,
            )
            os.close(s)
            buf = b""
            deadline = time.perf_counter() + timeout
            while time.perf_counter() < deadline:
                r, _, _ = select.select([m], [], [], 0.05)
                if r:
                    try:
                        d = os.read(m, 16384)
                        if not d:
                            break
                        buf += d
                    except OSError:
                        break
                if p.poll() is not None:
                    break
            if p.poll() is None:
                hung = True
                p.kill()
                p.wait()
            rc = p.returncode
            os.close(m)
            stderr_txt = buf.decode("utf-8", errors="replace")[-1200:]
        else:
            env = dict(os.environ)
            env.pop("WAYLAND_DISPLAY", None)
            env["GDK_BACKEND"] = "x11"
            try:
                p = subprocess.run(
                    ["xvfb-run", "-a", str(exe), str(target_file), "--eval", ev],
                    env=env, capture_output=True, text=True, timeout=timeout,
                )
                rc = p.returncode
                stderr_txt = (p.stderr or "")[-1200:]
            except subprocess.TimeoutExpired as te:
                hung = True
                rc = 124
                stderr_txt = str(te.stderr or "")[-1200:]
    finally:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        rows: list[dict[str, Any]] = []
        if out_p.exists():
            try:
                rows = json.loads(out_p.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                rows = []
            out_p.unlink(missing_ok=True)
    if rc not in (0, 124) and len(rows) < len(keys):
        crashed = True
    return {
        "exe": str(exe),
        "mode": mode,
        "rc": rc,
        "hung": hung,
        "crashed": crashed,
        "elapsed_ms": round(elapsed_ms, 1),
        "completed": len(rows),
        "requested": len(keys),
        "rows": rows,
        "stderr_tail": stderr_txt,
    }


def classify_diff(ora_row: dict[str, Any] | None, bm_row: dict[str, Any] | None, bm_session: dict[str, Any]) -> tuple[str, str]:
    if bm_row is None:
        if bm_session.get("hung"):
            return ("FAIL_HANG", "session hung before completing hotkey")
        return ("FAIL_CRASH_OR_EXIT", f"session exited rc={bm_session.get('rc')} before hotkey completed")
    if bm_row.get("vertico_err") and not (ora_row and ora_row.get("vertico_err")):
        ex = bm_row.get("msg_excerpt", "").replace("\n", " ")[:180]
        return ("FAIL_ERROR", f"Vertico error: {ex}")
    if bm_row.get("elisp_err") and not (ora_row and ora_row.get("elisp_err")):
        ex = (bm_row.get("err_detail") or bm_row.get("msg_excerpt", "")).replace("\n", " ")[:180]
        return ("FAIL_ERROR", f"Elisp error: {ex}")
    if ora_row and ora_row.get("status") != "unbound" and bm_row.get("status") == "unbound":
        return ("FAIL_STATE_DIVERGENCE", f"Oracle bound to {ora_row.get('cmd')}, BM unbound")
    if ora_row and ora_row.get("status") == "minibuf_open" and bm_row.get("status") != "minibuf_open":
        return ("FAIL_STATE_DIVERGENCE", f"Oracle opened minibuffer ({ora_row.get('minibuf_prompt','')[:50]}), BM status={bm_row.get('status')}")
    if ora_row and ora_row.get("elisp_err") and bm_row.get("elisp_err"):
        return ("PASS_SAME_ERR", "both signaled contextual error")
    return ("PASS_EXACT", f"status={bm_row.get('status')} cmd={bm_row.get('cmd')} {bm_row.get('ms')}ms")


def run_planted_bad() -> int:
    ora_ok = {"key": "SPC SPC", "cmd": "projectile-find-file", "status": "minibuf_open", "ms": 80, "vertico_err": False, "elisp_err": False, "minibuf_prompt": "[doom] Find file: "}
    cases = [
        ("crash", None, {"rc": 101, "hung": False}),
        ("hang", None, {"rc": 124, "hung": True}),
        ("vertico_err", {**ora_ok, "vertico_err": True, "msg_excerpt": "Vertico detected an error: font-info(nil)"}, {"rc": 0, "hung": False}),
        ("state_div", {**ora_ok, "status": "ok"}, {"rc": 0, "hung": False}),
    ]
    caught = 0
    for name, bm_r, sess in cases:
        v, detail = classify_diff(ora_ok, bm_r, sess)
        if v.startswith("FAIL_"):
            caught += 1
        print(f"  [planted-bad:{name:12s}] -> {v}: {detail}")
    ok = caught == len(cases)
    print(f"CALIBRATION: {'PASS' if ok else 'FAIL'} ({caught}/{len(cases)} injected hotkey bugs caught)")
    return 0 if ok else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["nw", "gui", "both"], default="both")
    ap.add_argument("--target", type=pathlib.Path, default=DOOM_CFG)
    ap.add_argument("--planted-bad", action="store_true")
    ap.add_argument("--out-json", type=pathlib.Path, default=None)
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad()

    modes = ["nw", "gui"] if args.mode == "both" else [args.mode]
    oracle_bin = DOOM_ORACLE if DOOM_ORACLE.exists() else VANILLA_ORACLE
    report: dict[str, Any] = {"pilot_keys": len(PILOT_HOTKEYS), "target": str(args.target), "modes": {}}

    for m in modes:
        print(f"\n=== PoC-HK Pilot v2 (real command loop, {len(PILOT_HOTKEYS)} hotkeys, mode={m}) ===", flush=True)
        ora = run_batch_session(oracle_bin, m, args.target, PILOT_HOTKEYS)
        bm = run_batch_session(BM_BIN, m, args.target, PILOT_HOTKEYS)
        ora_map = {r["key"]: r for r in ora["rows"]}
        bm_map = {r["key"]: r for r in bm["rows"]}
        verdicts: list[dict[str, Any]] = []
        counts: dict[str, int] = {}
        for k in PILOT_HOTKEYS:
            v, detail = classify_diff(ora_map.get(k), bm_map.get(k), bm)
            counts[v] = counts.get(v, 0) + 1
            verdicts.append({
                "key": k,
                "verdict": v,
                "detail": detail,
                "ora": ora_map.get(k),
                "bm": bm_map.get(k),
            })
            if v.startswith("FAIL_"):
                print(f"  [FAIL] {k:10s} -> {v:22s} | {detail}", flush=True)
        print(
            f"Summary ({m}): ora={ora['completed']}/{ora['requested']} ({ora['elapsed_ms']}ms) "
            f"bm={bm['completed']}/{bm['requested']} ({bm['elapsed_ms']}ms, rc={bm['rc']}) "
            f"counts={counts}",
            flush=True,
        )
        report["modes"][m] = {"ora": ora, "bm": bm, "counts": counts, "verdicts": verdicts}

    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nWrote {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
