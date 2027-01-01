#!/usr/bin/env python3
"""Full Parallel Differential Hotkey Audit (Bloodmacs vs GNU Emacs Oracle).

1. Extracts EVERY live non-mouse keybinding from a real warmed Doom Emacs session:
   - `doom-leader-map` (`SPC ...`)
   - `evil-normal-state-map`
   - `global-map` (including `C-x ...`, `C-h ...`, `M-...`)
2. Runs sharded batches in parallel across disposable sandbox git projects (zero mutation
   of user files or repo!) in `-nw` PTY (all hotkeys) and headless Xvfb GUI (all Doom
   leader + Evil hotkeys) side-by-side against GNU Emacs Oracle.
3. Automatically bisects any batch that hangs or exits prematurely to pinpoint the exact
   culprit hotkey without blaming downstream hotkeys.
4. Produces deduplicated root-cause clusters in `artifacts/audit/full_hotkey_audit.json`
   and `docs/audits/full-hotkey-audit.md`.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import fcntl
import json
import os
import pathlib
import pty
import re
import select
import shutil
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

# Commands that intentionally exit/suspend/delete-on-disk or spawn external OS apps/remotes.
# Binding parity vs Oracle is still checked; execution is skipped inside multi-key batches.
SKIP_EXEC_COMMANDS = {
    "kill-emacs",
    "save-buffers-kill-emacs",
    "save-buffers-kill-terminal",
    "evil-quit",
    "evil-quit-all",
    "evil-quit-all-with-error-code",
    "evil-save-and-quit",
    "evil-save-modified-and-close",
    "doom/restart",
    "doom/restart-and-restore",
    "doom/delete-this-file",
    "doom/delete-frame-with-prompt",
    "doom/kill-this-buffer-in-all-windows",
    "doom/open-in-external-app",
    "suspend-frame",
    "suspend-emacs",
    "iconify-or-deiconify-frame",
    "delete-frame",
    "delete-other-frames",
    "server-edit",
    "magit-push",
    "magit-pull",
    "magit-fetch",
    "browse-url",
    "+lookup/online",
    "+lookup/online-select",
    "erc",
    "gnus",
    "mu4e",
    "compose-mail",
    "mail",
    "report-emacs-bug",
    "doom/report-bug",
    "doom/upgrade",
    "doom/reload",
    "doom/reload-font",
    "doom/reload-theme",
    "package-install",
    "package-refresh-contents",
}

SAMPLE_EL_CONTENT = """;;; sample.el --- Disposable sandbox buffer for hotkey audit -*- lexical-binding: t; -*-

(defvar hk-sample-var 42
  "Sample variable for navigation, folding, search, and editing hotkeys.")

(defun hk-sample-add (a b)
  "Add A and B."
  (+ a b))

(defun hk-sample-list (n)
  "Build list of N items."
  (let ((acc nil))
    (dotimes (i n)
      (push (* i i) acc))
    (nreverse acc)))

;; Section 2: comments and sexps for motion & text-object tests
(let ((x (hk-sample-add 10 20))
      (y (hk-sample-list 5)))
  (list x y hk-sample-var))

(provide 'sample)
;;; sample.el ends here
"""


def make_sandbox_project() -> tuple[pathlib.Path, pathlib.Path]:
    td = pathlib.Path(tempfile.mkdtemp(prefix="bm_hk_sandbox_"))
    (td / "sample.el").write_text(SAMPLE_EL_CONTENT, encoding="utf-8")
    (td / "README.md").write_text("# Sandbox Project\n\nLine 1\nLine 2\n", encoding="utf-8")
    (td / "notes.org").write_text("* Heading 1\nBody line\n** Subheading\nDetails\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=td, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=td, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=td, check=True)
    subprocess.run(["git", "add", "."], cwd=td, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=td, check=True)
    return td, td / "sample.el"


def extract_manifest(exe: pathlib.Path, target: pathlib.Path) -> dict[str, list[dict[str, str]]]:
    """Extract all live non-mouse keybindings from Oracle Doom session."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_p = pathlib.Path(tf.name)
    out_p.unlink(missing_ok=True)
    ev = f"""(progn
  (require 'json)
  (run-at-time 1.8 nil (lambda ()
    (when (fboundp 'evil-normal-state) (evil-normal-state))
    (let* ((seen (make-hash-table :test 'eq))
           (collect
            (lambda (root-km root-prefix max-depth)
              (clrhash seen)
              (let ((res nil) (seen-k (make-hash-table :test 'equal)))
                (cl-labels
                    ((unwrap (d)
                       (cond
                         ((and (consp d) (stringp (car d))) (unwrap (cdr d)))
                         ((and (consp d) (eq (car d) 'menu-item))
                          (let ((real (nth 2 d)))
                            (if (and (consp (nthcdr 3 d)) (plist-get (nthcdr 3 d) :filter))
                                real
                              (unwrap real))))
                         ((and (symbolp d) (fboundp d) (keymapp (symbol-function d)))
                          (symbol-function d))
                         (t d)))
                     (skip-ev-p (ev)
                       (or (memq ev '(remap menu-bar tool-bar mouse-movement header-line mode-line
                                      vertical-line left-fringe right-fringe tab-bar tab-line
                                      bottom-divider right-divider switch-frame focus-in focus-out
                                      delete-frame iconify-frame make-frame-visible select-window
                                      language-change sigusr1 sigusr2 help-echo))
                           (and (symbolp ev)
                                (string-match-p "mouse\\\\|wheel\\\\|drag\\\\|double\\\\|triple\\\\|touchscreen\\\\|pinch\\\\|gesture\\\\|XF86\\\\|kp-" (symbol-name ev)))
                           (and (integerp ev) (or (< ev 0) (> ev 134217855)))))
                     (walk (km prefix depth)
                       (when (and km (<= depth max-depth))
                         (let ((r (unwrap km)))
                           (when (and (keymapp r) (not (gethash r seen)))
                             (puthash r t seen)
                             (map-keymap
                              (lambda (ev raw-def)
                                (unless (skip-ev-p ev)
                                  (let* ((seq (vconcat prefix (vector ev)))
                                         (d (unwrap raw-def)))
                                    (cond
                                      ((keymapp d) (walk d seq (1+ depth)))
                                      ((and d (or (commandp d) (and (symbolp d) (fboundp d))))
                                       (let ((ks (ignore-errors (key-description seq))))
                                         (when (and ks (not (gethash ks seen-k))
                                                    (not (string-match-p "<mouse\\|<wheel\\|<drag\\|<header-line\\|<mode-line\\|<fringe\\|<vertical-line\\|<tab-\\|<switch-frame\\|<focus-\\|<delete-frame" ks))
                                                    (equal (vconcat (ignore-errors (kbd ks))) seq))
                                           (puthash ks t seen-k)
                                           (push (list (cons 'key ks)
                                                       (cons 'cmd (if (symbolp d) (symbol-name d) "<lambda>")))
                                                 res))))))))
                              r))))))
                  (walk root-km root-prefix 0))
                (nreverse res)))))
      (let* ((spc-km (or (and (boundp 'doom-leader-map) doom-leader-map) (key-binding (kbd "SPC"))))
             (doom-keys (funcall collect spc-km [32] 4))
             (evil-keys (funcall collect (and (boundp 'evil-normal-state-map) evil-normal-state-map) [] 3))
             (glob-keys (funcall collect global-map [] 3)))
        (with-temp-file {json.dumps(str(out_p))}
          (insert (json-encode
                   (list (cons 'doom_leader (vconcat doom-keys))
                         (cons 'evil_normal (vconcat evil-keys))
                         (cons 'global (vconcat glob-keys))))))))
    (kill-emacs 0))))"""

    env = dict(os.environ)
    env["TERM"] = "xterm-256color"
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    m, s = pty.openpty()
    fcntl.ioctl(s, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    p = subprocess.Popen([str(exe), "-nw", str(target), "--eval", ev], stdin=s, stdout=s, stderr=s, env=env, close_fds=True)
    os.close(s)
    deadline = time.perf_counter() + 20.0
    while time.perf_counter() < deadline and p.poll() is None:
        r, _, _ = select.select([m], [], [], 0.05)
        if r:
            try:
                if not os.read(m, 16384):
                    break
            except OSError:
                break
    if p.poll() is None:
        p.kill()
        p.wait()
    os.close(m)
    data = json.loads(out_p.read_text(encoding="utf-8"))
    out_p.unlink(missing_ok=True)
    return data


def _make_batch_elisp(keys: list[str], out_json: pathlib.Path, settle_s: float = 0.28) -> str:
    keys_lisp = " ".join(json.dumps(k) for k in keys)
    out_s = json.dumps(str(out_json))
    skips_lisp = " ".join(json.dumps(x) for x in sorted(SKIP_EXEC_COMMANDS))
    orig_txt = json.dumps(SAMPLE_EL_CONTENT)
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
  (defvar hk--base-file nil)
  (defvar hk--orig-text {orig_txt})
  (defvar hk--out-file {out_s})
  (defvar hk--skips (list {skips_lisp}))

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

  (defun hk--record (status)
    (let* ((dt (* 1000.0 (- (float-time) hk--cur-t0)))
           (depth (minibuffer-depth))
           (mb-prompt (if (> depth 0)
                          (ignore-errors
                            (with-current-buffer (window-buffer (active-minibuffer-window))
                              (substring-no-properties (buffer-string) 0 (min 100 (buffer-size)))))
                        ""))
           (msg (hk--msg-tail hk--cur-msg-pos))
           (has-vertico-err (and (string-match-p "Vertico detected an error" msg) t))
           (has-err (and (string-match-p "\\\\(Wrong type argument\\\\|Symbol's function definition is void\\\\|Symbol's value as variable is void\\\\|Invalid function\\\\|Args out of range\\\\|Error in post-command-hook\\\\|Error running timer\\\\|Invalid face\\\\|unimplemented-primitive\\\\)" msg) t))
           (buf1 (buffer-name (current-buffer)))
           (wins1 (length (window-list)))
           (rec (list (cons 'key hk--cur-key)
                      (cons 'cmd (if (symbolp hk--cur-cmd) (symbol-name hk--cur-cmd) (format "%S" hk--cur-cmd)))
                      (cons 'status status)
                      (cons 'ms (round dt))
                      (cons 'minibuf_depth depth)
                      (cons 'minibuf_prompt mb-prompt)
                      (cons 'vertico_err (if has-vertico-err t :json-false))
                      (cons 'elisp_err (if has-err t :json-false))
                      (cons 'msg_excerpt (substring msg 0 (min 400 (length msg))))
                      (cons 'buf_after buf1)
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
        (hk--record st)
        (setq hk--cur-key nil)
        (run-at-time 0.06 nil #'hk--reset-and-next)
        (if (> depth 0)
            (ignore-errors (abort-recursive-edit))
          (setq unread-command-events (list 7))))))

  (defun hk--reset-and-next ()
    (if (> (minibuffer-depth) 0)
        (progn
          (run-at-time 0.05 nil #'hk--reset-and-next)
          (ignore-errors (abort-recursive-edit)))
      (ignore-errors
        (setq unread-command-events nil)
        ;; Kill transient auxiliary buffers created by previous hotkey
        (dolist (b (buffer-list))
          (let ((nm (buffer-name b)))
            (when (and (not (eq b hk--base-buf))
                       (not (member nm '("*Messages*" "*scratch*" "*Warnings*")))
                       (not (string-prefix-p " " nm)))
              (let ((kill-buffer-query-functions nil))
                (ignore-errors (kill-buffer b))))))
        (unless (buffer-live-p hk--base-buf)
          (when hk--base-file
            (setq hk--base-buf (find-file-noselect hk--base-file))))
        (when (buffer-live-p hk--base-buf)
          (delete-other-windows)
          (switch-to-buffer hk--base-buf)
          (setq buffer-read-only nil)
          (let ((inhibit-read-only t))
            (unless (equal (buffer-string) hk--orig-text)
              (erase-buffer)
              (insert hk--orig-text)))
          (set-buffer-modified-p nil)
          (goto-char (point-min))
          (forward-line 6)
          (when (fboundp 'evil-normal-state) (evil-normal-state))))
      (run-at-time 0.03 nil #'hk--dispatch-next)))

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
           (hk--record "unbound")
           (setq hk--cur-key nil)
           (run-at-time 0.01 nil #'hk--dispatch-next))
          ((and (symbolp binding) (member (symbol-name binding) hk--skips))
           (hk--record "skip_destructive")
           (setq hk--cur-key nil)
           (run-at-time 0.01 nil #'hk--dispatch-next))
          ((not (or (commandp binding) (and (symbolp binding) (fboundp binding))))
           (hk--record "non_cmd")
           (setq hk--cur-key nil)
           (run-at-time 0.01 nil #'hk--dispatch-next))
          (t
           (setq unread-command-events (append vec nil))
           (run-at-time {settle_s:.2f} nil #'hk--settle))))))

  (run-at-time 1.6 nil
    (lambda ()
      (setq hk--base-buf (current-buffer)
            hk--base-file (buffer-file-name))
      (goto-char (point-min))
      (forward-line 6)
      (when (fboundp 'evil-normal-state) (evil-normal-state))
      (hk--dispatch-next))))"""


def run_one_batch(
    exe: pathlib.Path,
    mode: str,
    target_file: pathlib.Path,
    keys: list[str],
    settle_s: float = 0.22,
    timeout: float = 45.0,
) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_p = pathlib.Path(tf.name)
    out_p.unlink(missing_ok=True)
    ev = _make_batch_elisp(keys, out_p, settle_s=settle_s)
    t0 = time.perf_counter()
    rc = -1
    hung = False
    stderr_tail = ""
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
                cwd=target_file.parent, stdin=s, stdout=s, stderr=s, env=env, close_fds=True,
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
            stderr_tail = buf.decode("utf-8", errors="replace")[-800:]
        else:
            env = dict(os.environ)
            env.pop("WAYLAND_DISPLAY", None)
            env["GDK_BACKEND"] = "x11"
            try:
                p = subprocess.run(
                    ["xvfb-run", "-a", str(exe), str(target_file), "--eval", ev],
                    cwd=target_file.parent, env=env, capture_output=True, text=True, timeout=timeout,
                )
                rc = p.returncode
                stderr_tail = (p.stderr or "")[-800:]
            except subprocess.TimeoutExpired as te:
                hung = True
                rc = 124
                stderr_tail = str(te.stderr or "")[-800:]
    finally:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        rows: list[dict[str, Any]] = []
        if out_p.exists():
            try:
                rows = json.loads(out_p.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                rows = []
            out_p.unlink(missing_ok=True)
    return {
        "rc": rc,
        "hung": hung,
        "elapsed_ms": round(elapsed_ms, 1),
        "completed": len(rows),
        "requested": len(keys),
        "rows": rows,
        "stderr_tail": stderr_tail,
    }


def run_batch_with_bisect(
    exe: pathlib.Path,
    mode: str,
    target_file: pathlib.Path,
    keys: list[str],
    settle_s: float = 0.22,
) -> dict[str, dict[str, Any]]:
    """Run a batch of keys; if a key hangs or crashes the session mid-batch, mark ONLY
    that culprit key as crashed/hung and resume from the next key!"""
    out: dict[str, dict[str, Any]] = {}
    idx = 0
    while idx < len(keys):
        rem = keys[idx:]
        to = max(14.0, 6.0 + len(rem) * (settle_s + 0.55))
        res = run_one_batch(exe, mode, target_file, rem, settle_s=settle_s, timeout=to)
        for r in res["rows"]:
            out[r["key"]] = r
        done = len(res["rows"])
        if done >= len(rem):
            break
        # The culprit is `rem[done]` (the hotkey running when the session hung or crashed!)
        culprit = rem[done]
        out[culprit] = {
            "key": culprit,
            "cmd": "<crashed-or-hung>",
            "status": "session_hung" if res["hung"] else "session_crashed",
            "ms": res["elapsed_ms"],
            "minibuf_depth": 0,
            "minibuf_prompt": "",
            "vertico_err": False,
            "elisp_err": True,
            "msg_excerpt": f"rc={res['rc']} hung={res['hung']} tail={res['stderr_tail'][-250:]}",
            "buf_after": "",
            "wins_delta": 0,
        }
        idx += done + 1
    return out


def audit_shard_worker(task: tuple[int, str, str, list[str]]) -> dict[str, Any]:
    shard_id, group_name, mode, keys = task
    oracle_bin = DOOM_ORACLE if DOOM_ORACLE.exists() else VANILLA_ORACLE
    sb_dir, sb_file = make_sandbox_project()
    try:
        t0 = time.perf_counter()
        ora_map = run_batch_with_bisect(oracle_bin, mode, sb_file, keys)
        bm_map = run_batch_with_bisect(BM_BIN, mode, sb_file, keys)
        elapsed_s = round(time.perf_counter() - t0, 2)
        verdicts: list[dict[str, Any]] = []
        for k in keys:
            o = ora_map.get(k)
            b = bm_map.get(k)
            v, cluster, detail = classify_pair(o, b)
            verdicts.append({
                "key": k,
                "group": group_name,
                "mode": mode,
                "verdict": v,
                "cluster": cluster,
                "detail": detail,
                "ora_cmd": o.get("cmd") if o else None,
                "bm_cmd": b.get("cmd") if b else None,
                "ora_status": o.get("status") if o else None,
                "bm_status": b.get("status") if b else None,
                "ora_ms": o.get("ms") if o else None,
                "bm_ms": b.get("ms") if b else None,
            })
        return {"shard_id": shard_id, "group": group_name, "mode": mode, "elapsed_s": elapsed_s, "verdicts": verdicts}
    finally:
        shutil.rmtree(sb_dir, ignore_errors=True)


def _extract_error_signature(msg: str) -> str:
    for pat in [
        r"Vertico detected an error:[^\n]*(?:\n[^\n]*){0,3}",
        r"unimplemented-primitive[^\n]*",
        r"Wrong type argument:[^\n]*",
        r"Symbol's function definition is void:[^\n]*",
        r"Symbol's value as variable is void:[^\n]*",
        r"Invalid face[^\n]*",
        r"Invalid function:[^\n]*",
        r"Args out of range:[^\n]*",
        r"Error running timer[^\n]*",
        r"Error in post-command-hook[^\n]*",
        r"blood trap:[^\n]*",
    ]:
        m = re.search(pat, msg)
        if m:
            sig = re.sub(r"0x[0-9a-fA-F]+", "0xADDR", m.group(0))
            sig = re.sub(r"\s+", " ", sig).strip()
            return sig[:140]
    return re.sub(r"\s+", " ", msg).strip()[:120]


def classify_pair(o: dict[str, Any] | None, b: dict[str, Any] | None) -> tuple[str, str, str]:
    if b is None:
        return ("FAIL_CRASH", "missing_bm_row", "Bloodmacs produced no result")
    bs = b.get("status", "")
    os_ = o.get("status", "") if o else ""
    if bs == "session_crashed" and os_ != "session_crashed":
        return ("FAIL_CRASH", _extract_error_signature(b.get("msg_excerpt", "")), b.get("msg_excerpt", "")[:220])
    if bs == "session_hung" and os_ != "session_hung":
        return ("FAIL_HANG", f"hang:{b.get('key')}", b.get("msg_excerpt", "")[:220])
    if bs == "skip_destructive" or os_ == "skip_destructive":
        if o and b.get("cmd") != o.get("cmd"):
            return ("FAIL_BINDING", f"binding_diff:{o.get('cmd')}!={b.get('cmd')}", f"Oracle={o.get('cmd')} BM={b.get('cmd')}")
        return ("PASS_SKIP_DESTRUCTIVE", "skip_destructive", f"binding matched ({b.get('cmd')})")
    if b.get("vertico_err") and not (o and o.get("vertico_err")):
        sig = _extract_error_signature(b.get("msg_excerpt", ""))
        return ("FAIL_ERROR", sig, b.get("msg_excerpt", "")[:240])
    if b.get("elisp_err") and not (o and o.get("elisp_err")):
        sig = _extract_error_signature(b.get("msg_excerpt", ""))
        return ("FAIL_ERROR", sig, b.get("msg_excerpt", "")[:240])
    if o and os_ != "unbound" and bs == "unbound":
        return ("FAIL_BINDING", f"bm_unbound:{o.get('cmd')}", f"Oracle bound to {o.get('cmd')}, BM unbound")
    if o and os_ == "minibuf_open" and bs != "minibuf_open":
        return ("FAIL_STATE", f"minibuf_not_opened:{o.get('cmd')}", f"Oracle opened minibuffer ({o.get('minibuf_prompt','')[:50]}), BM status={bs}")
    if o and o.get("elisp_err") and b.get("elisp_err"):
        return ("PASS_SAME_ERR", "same_err", "both signaled contextual error")
    return ("PASS_EXACT", "ok", f"status={bs} cmd={b.get('cmd')}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--batch-size", type=int, default=40)
    ap.add_argument("--groups", default="doom_leader,evil_normal,global")
    ap.add_argument("--gui-groups", default="doom_leader,evil_normal")
    ap.add_argument("--out-json", type=pathlib.Path, default=ROOT / "artifacts/audit/full_hotkey_audit.json")
    ap.add_argument("--out-md", type=pathlib.Path, default=ROOT / "docs/audits/full-hotkey-audit.md")
    args = ap.parse_args()

    t_start = time.perf_counter()
    oracle_bin = DOOM_ORACLE if DOOM_ORACLE.exists() else VANILLA_ORACLE
    sb_dir, sb_file = make_sandbox_project()
    try:
        print("[1/3] Extracting complete live keybinding manifest from Oracle Doom session...", flush=True)
        manifest = extract_manifest(oracle_bin, sb_file)
    finally:
        shutil.rmtree(sb_dir, ignore_errors=True)

    manifest_path = ROOT / "artifacts/audit/hotkey_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    for g, items in manifest.items():
        print(f"      -> {g:14s}: {len(items)} bindings", flush=True)

    nw_groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    gui_groups = [g.strip() for g in args.gui_groups.split(",") if g.strip()]

    # Build deduplicated disjoint shards
    tasks: list[tuple[int, str, str, list[str]]] = []
    sid = 0
    seen_nw: set[str] = set()
    for g in nw_groups:
        gkeys = [x["key"] for x in manifest.get(g, []) if x["key"] not in seen_nw]
        seen_nw.update(gkeys)
        for i in range(0, len(gkeys), args.batch_size):
            tasks.append((sid, g, "nw", gkeys[i:i + args.batch_size]))
            sid += 1

    seen_gui: set[str] = set()
    for g in gui_groups:
        gkeys = [x["key"] for x in manifest.get(g, []) if x["key"] not in seen_gui]
        seen_gui.update(gkeys)
        for i in range(0, len(gkeys), args.batch_size):
            tasks.append((sid, g, "gui", gkeys[i:i + args.batch_size]))
            sid += 1

    total_checks = sum(len(t[3]) for t in tasks)
    print(f"[2/3] Running {total_checks} live hotkey checks across {len(tasks)} shards ({args.workers} parallel workers)...", flush=True)

    all_verdicts: list[dict[str, Any]] = []
    done_shards = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(audit_shard_worker, t) for t in tasks]
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            done_shards += 1
            fails = [v for v in res["verdicts"] if v["verdict"].startswith("FAIL_")]
            all_verdicts.extend(res["verdicts"])
            print(
                f"      [{done_shards:2d}/{len(tasks)}] shard={res['shard_id']:2d} {res['group']:11s} {res['mode']:3s} "
                f"keys={len(res['verdicts']):2d} fails={len(fails):2d} ({res['elapsed_s']:.1f}s)",
                flush=True,
            )

    # Aggregate counts and root-cause clusters
    counts: dict[str, int] = {}
    by_mode_group: dict[str, dict[str, int]] = {}
    clusters: dict[str, dict[str, Any]] = {}
    for v in all_verdicts:
        vd = v["verdict"]
        counts[vd] = counts.get(vd, 0) + 1
        mg = f"{v['mode']}:{v['group']}"
        by_mode_group.setdefault(mg, {})
        by_mode_group[mg][vd] = by_mode_group[mg].get(vd, 0) + 1
        if vd.startswith("FAIL_"):
            ck = f"{vd}::{v['cluster']}"
            c = clusters.setdefault(ck, {"verdict": vd, "signature": v["cluster"], "count": 0, "samples": []})
            c["count"] += 1
            if len(c["samples"]) < 10:
                c["samples"].append({
                    "key": v["key"],
                    "mode": v["mode"],
                    "group": v["group"],
                    "ora_cmd": v["ora_cmd"],
                    "bm_cmd": v["bm_cmd"],
                    "detail": v["detail"][:180],
                })

    sorted_clusters = sorted(clusters.values(), key=lambda x: (-x["count"], x["verdict"], x["signature"]))
    total_elapsed = round(time.perf_counter() - t_start, 1)
    report = {
        "total_checks": len(all_verdicts),
        "elapsed_s": total_elapsed,
        "counts": counts,
        "by_mode_group": by_mode_group,
        "fail_total": sum(n for k, n in counts.items() if k.startswith("FAIL_")),
        "clusters": sorted_clusters,
        "verdicts": all_verdicts,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Write concise Markdown summary
    md_lines = [
        "# Full Differential Hotkey Audit Report",
        "",
        f"- **Total live hotkey checks:** `{len(all_verdicts)}` (`{total_elapsed}s` across `{args.workers}` workers)",
        f"- **Overall counts:** `{counts}`",
        f"- **Total failures:** `{report['fail_total']}` across `{len(sorted_clusters)}` root-cause clusters",
        "",
        "## Breakdown by Mode & Keymap",
        "",
        "| Mode & Group | Total | PASS_EXACT | PASS_SAME_ERR | PASS_SKIP | FAIL_CRASH | FAIL_HANG | FAIL_ERROR | FAIL_BINDING | FAIL_STATE |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for mg, cd in sorted(by_mode_group.items()):
        tot = sum(cd.values())
        md_lines.append(
            f"| `{mg}` | {tot} | {cd.get('PASS_EXACT',0)} | {cd.get('PASS_SAME_ERR',0)} | {cd.get('PASS_SKIP_DESTRUCTIVE',0)} "
            f"| {cd.get('FAIL_CRASH',0)} | {cd.get('FAIL_HANG',0)} | {cd.get('FAIL_ERROR',0)} "
            f"| {cd.get('FAIL_BINDING',0)} | {cd.get('FAIL_STATE',0)} |"
        )
    md_lines += ["", "## Top Root-Cause Failure Clusters", ""]
    for idx, c in enumerate(sorted_clusters[:40], 1):
        keys_s = ", ".join(f"`{s['key']}` ({s['mode']})" for s in c["samples"][:6])
        md_lines.append(f"{idx}. **[{c['verdict']}] ×{c['count']}** — `{c['signature']}`  \n   Samples: {keys_s}")
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"\n[3/3] DONE in {total_elapsed}s: total={len(all_verdicts)} fails={report['fail_total']} clusters={len(sorted_clusters)}", flush=True)
    print(f"      Counts: {counts}", flush=True)
    print(f"      Wrote {args.out_json} and {args.out_md}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
