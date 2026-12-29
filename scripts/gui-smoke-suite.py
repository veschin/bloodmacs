#!/usr/bin/env python3
"""Automated differential GUI (PGTK/Wayland/X11) smoke suite for Bloodmacs.

Verifies:
  1. Real differential Oracle comparison (`--emacs` / `DEFAULT_EMACS`) across
     PGTK/font/face/tip/restack/OTF batch contracts (`canvas-refresh`,
     `clear-face-cache`, `clear-font-cache`, `frame-font-cache`,
     `menu-or-popup-active-p`, `x-menu-bar-open-internal`, `x-select-font`,
     `font-drive-otf` normal + short-`g_out` returning `nil` untouched,
     `x-show-tip`/`x-hide-tip`, `pgtk-frame-restack`, `draw-string`).
  2. Real PGTK GUI launch (without `-nw`) using native Wayland, headless
     Wayland (`weston --backend=headless-backend.so` when `weston` is installed
     and `$WAYLAND_DISPLAY` is unset), native X11, or `xvfb-run` fallback.
  3. Live GUI frame verification for BOTH `--mode vanilla` and `--mode doom`:
     `display-graphic-p`, `frame-live-p`, `frame-parameters`, face colors
     (`face-foreground`/`face-background`), `window-pixel-width`, live
     `frame-font-cache`, real key-event dispatch via `unread-command-events`,
     and clean exit (`kill-emacs`).

Modes:
  --mode vanilla : `-Q` GUI PGTK parity checks
  --mode doom    : Doom Emacs GUI PGTK parity checks
  --mode all     : runs both vanilla and doom suites

Flags:
  --strict       : exit 1 if any scenario fails
  --table        : print human-readable table
  --json         : print JSON report (default)
  --planted-bad  : run real scenario evaluators against planted defective
                   captures and exit 2 iff all defective cases are rejected

Exit codes:
  0 : completed (and all requested strict gates passed)
  1 : --strict failed or binary missing
  2 : --planted-bad negative calibration triggered
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Iterator

ROOT = Path("/home/veschin/work/bloodmacs")
DEFAULT_BM = ROOT / "artifacts/tools/bloodmacs"
DEFAULT_EMACS = ROOT / "artifacts/oracle/install/bin/emacs"
SENTINEL = "BM_GUI_SMOKE_OK"

# Keys compared directly against GNU Emacs Oracle whenever bound in Oracle.
ORACLE_DIFF_KEYS = (
    "CANVAS_REFRESH_RES",
    "CLEAR_FACE_CACHE",
    "CLEAR_FONT_CACHE",
    "FRAME_FONT_CACHE_BATCH",
    "MENU_OR_POPUP_ACTIVE",
    "X_MENU_BAR_OPEN_ERR",
    "X_SELECT_FONT_ERR",
    "OTF_WTA",
    "OTF_BAD_HDR_WTA",
    "OTF_NORMAL",
    "OTF_SHORT_NIL",
    "OTF_SHORT_UNTOUCHED",
    "X_HIDE_TIP_IDLE",
    "X_SHOW_TIP_WTA",
    "X_SHOW_TIP_TIMEOUT_WTA",
    "X_SHOW_TIP_DX_WTA",
    "X_SHOW_TIP_DY_WTA",
    "RESTACK_WTA",
    "DRAW_STRING_WTA",
)

DIFF_CONTRACT_EXPR = r"""
(progn
  (let* ((has-gui (fboundp 'x-create-frame))
         (canvas-res
          (if (fboundp 'canvas-refresh)
              (condition-case _ (canvas-refresh nil) (error 'ERR))
            'UNBOUND))
         (clear-fc
          (if (fboundp 'clear-face-cache)
              (clear-face-cache t)
            'UNBOUND))
         (face-ht-cleared
          (if (and (fboundp 'frame--face-hash-table) (fboundp 'clear-face-cache))
              (let ((ht (frame--face-hash-table)))
                (puthash 'bm-gui-smoke-key 1 ht)
                (clear-face-cache t)
                (= (hash-table-count (frame--face-hash-table)) 0))
            'UNBOUND))
         (clear-fnt
          (if (fboundp 'clear-font-cache)
              (clear-font-cache)
            'UNBOUND))
         (ffc-batch
          (if (fboundp 'frame-font-cache)
              (frame-font-cache)
            'UNBOUND))
         (ffc-wta
          (if (fboundp 'frame-font-cache)
              (condition-case _ (progn (frame-font-cache 123) nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (menu-act
          (if (fboundp 'menu-or-popup-active-p)
              (menu-or-popup-active-p)
            'UNBOUND))
         (xmb-err
          (if (fboundp 'x-menu-bar-open-internal)
              (condition-case _ (progn (x-menu-bar-open-internal) nil)
                (error t))
            'UNBOUND))
         (xsf-err
          (if (fboundp 'x-select-font)
              (condition-case _ (progn (x-select-font) nil)
                (error t))
            'UNBOUND))
         (fobj
          (if (and (fboundp 'font-spec) (fboundp 'open-font))
              (condition-case _ (open-font (font-spec :family "Monospace"))
                (error nil))
            nil))
         (otf-wta
          (if (fboundp 'font-drive-otf)
              (condition-case _ (progn (font-drive-otf 1 2 3 4 5 6) nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (otf-bad-hdr
          (if (fboundp 'font-drive-otf)
              (condition-case _
                  (progn
                    (font-drive-otf '(latn nil nil nil) [123 nil [0] [1]] 0 1 (make-vector 2 nil) 0)
                    nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (otf-g-in
          (and fobj
               (vector (vector fobj) nil
                       [0 0 65 8 0 8 12 4 nil]
                       [1 1 66 8 0 8 12 4 nil])))
         (otf-g-out (make-vector 4 nil))
         (otf-g-short (vector 'sentinel))
         (otf-norm
          (if (fboundp 'font-drive-otf)
              (if otf-g-in
                  (let ((n (font-drive-otf '(latn nil (liga) nil) otf-g-in 0 2 otf-g-out 0)))
                    (if (and (equal n 2) (aref otf-g-out 0) (aref otf-g-out 1)) n 'FAIL))
                'NO_FONT)
            'UNBOUND))
         (otf-short-nil
          (if (fboundp 'font-drive-otf)
              (if otf-g-in
                  (null (font-drive-otf '(latn nil (liga) nil) otf-g-in 0 2 otf-g-short 0))
                'NO_FONT)
            'UNBOUND))
         (otf-short-untouched
          (if (fboundp 'font-drive-otf)
              (if otf-g-in
                  (eq (aref otf-g-short 0) 'sentinel)
                'NO_FONT)
            'UNBOUND))
         (tip-hide-idle
          (if (fboundp 'x-hide-tip)
              (x-hide-tip)
            'UNBOUND))
         (tip-wta
          (if (fboundp 'x-show-tip)
              (condition-case _ (progn (x-show-tip 123) nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (tip-timeout-wta
          (if (fboundp 'x-show-tip)
              (condition-case _ (progn (x-show-tip "hi" nil nil -1) nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (tip-dx-wta
          (if (fboundp 'x-show-tip)
              (condition-case _ (progn (x-show-tip "hi" nil nil nil "bad") nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (tip-dy-wta
          (if (fboundp 'x-show-tip)
              (condition-case _ (progn (x-show-tip "hi" nil nil nil 0 "bad") nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (tip-show-hide
          (if (and (fboundp 'x-show-tip) (fboundp 'x-hide-tip))
              (condition-case _
                  (progn (x-show-tip "hello" nil nil 5 4 -8) (eq (x-hide-tip) t))
                (error nil))
            'UNBOUND))
         (tip-second-hide
          (if (fboundp 'x-hide-tip)
              (x-hide-tip)
            'UNBOUND))
         (restack-wta
          (if (fboundp 'pgtk-frame-restack)
              (condition-case _ (progn (pgtk-frame-restack 123 456) nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (restack-live
          (if (fboundp 'pgtk-frame-restack)
              (condition-case _
                  (let ((f (selected-frame)))
                    (eq (pgtk-frame-restack f f) t))
                (error nil))
            'UNBOUND))
         (draw-wta
          (if (fboundp 'draw-string)
              (condition-case _ (progn (draw-string "not-a-font" "hi") nil)
                (wrong-type-argument t)
                (error nil))
            'UNBOUND))
         (draw-count
          (if (fboundp 'draw-string)
              (if fobj
                  (draw-string fobj "abc")
                'NO_FONT)
            'UNBOUND))
         (fams (and (fboundp 'font-family-list) (font-family-list)))
         (fam-ok (and (listp fams) (stringp (car fams)))))
    (princ (format "HAS_GUI_SUBRS=%S\n" has-gui))
    (princ (format "CANVAS_REFRESH_RES=%S\n" canvas-res))
    (princ (format "CLEAR_FACE_CACHE=%S\n" clear-fc))
    (princ (format "FACE_CACHE_CLEARED=%S\n" face-ht-cleared))
    (princ (format "CLEAR_FONT_CACHE=%S\n" clear-fnt))
    (princ (format "FRAME_FONT_CACHE_BATCH=%S\n" ffc-batch))
    (princ (format "FRAME_FONT_CACHE_WTA=%S\n" ffc-wta))
    (princ (format "MENU_OR_POPUP_ACTIVE=%S\n" menu-act))
    (princ (format "X_MENU_BAR_OPEN_ERR=%S\n" xmb-err))
    (princ (format "X_SELECT_FONT_ERR=%S\n" xsf-err))
    (princ (format "OTF_WTA=%S\n" otf-wta))
    (princ (format "OTF_BAD_HDR_WTA=%S\n" otf-bad-hdr))
    (princ (format "OTF_NORMAL=%S\n" otf-norm))
    (princ (format "OTF_SHORT_NIL=%S\n" otf-short-nil))
    (princ (format "OTF_SHORT_UNTOUCHED=%S\n" otf-short-untouched))
    (princ (format "X_HIDE_TIP_IDLE=%S\n" tip-hide-idle))
    (princ (format "X_SHOW_TIP_WTA=%S\n" tip-wta))
    (princ (format "X_SHOW_TIP_TIMEOUT_WTA=%S\n" tip-timeout-wta))
    (princ (format "X_SHOW_TIP_DX_WTA=%S\n" tip-dx-wta))
    (princ (format "X_SHOW_TIP_DY_WTA=%S\n" tip-dy-wta))
    (princ (format "TIP_SHOW_HIDE=%S\n" tip-show-hide))
    (princ (format "TIP_SECOND_HIDE=%S\n" tip-second-hide))
    (princ (format "RESTACK_WTA=%S\n" restack-wta))
    (princ (format "RESTACK_LIVE=%S\n" restack-live))
    (princ (format "DRAW_STRING_WTA=%S\n" draw-wta))
    (princ (format "DRAW_STRING_COUNT=%S\n" draw-count))
    (princ (format "FONT_FAMILY_OK=%S\n" fam-ok))))
"""


def parse_kv_output(raw: str) -> dict[str, str]:
    kv: dict[str, str] = {}
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            k = k.strip()
            if k:
                kv[k] = v.strip()
    return kv


def detect_display_env() -> dict:
    """Detect available Wayland/X11 display or headless Weston/Xvfb fallback."""
    wayland = os.environ.get("WAYLAND_DISPLAY", "")
    xdisplay = os.environ.get("DISPLAY", "")
    weston = shutil.which("weston")
    xvfb = shutil.which("xvfb-run")
    if wayland:
        return {
            "kind": "wayland",
            "value": wayland,
            "available": True,
            "wrapper": [],
            "needs_weston": False,
        }
    if weston:
        return {
            "kind": "weston-headless",
            "value": weston,
            "available": True,
            "wrapper": [],
            "needs_weston": True,
        }
    if xdisplay:
        return {
            "kind": "x11",
            "value": xdisplay,
            "available": True,
            "wrapper": [],
            "needs_weston": False,
        }
    if xvfb:
        return {
            "kind": "xvfb",
            "value": xvfb,
            "available": True,
            "wrapper": [xvfb, "-a"],
            "needs_weston": False,
        }
    return {
        "kind": "none",
        "value": "",
        "available": False,
        "wrapper": [],
        "needs_weston": False,
    }


@contextlib.contextmanager
def headless_weston_session(weston_bin: str) -> Iterator[tuple[dict[str, str], str]]:
    """Launch a temporary headless Weston Wayland compositor and yield child env."""
    with tempfile.TemporaryDirectory(prefix="bm_weston_rt_") as rt_dir:
        os.chmod(rt_dir, 0o700)
        sock_name = f"wayland-bm-{os.getpid()}"
        sock_path = Path(rt_dir) / sock_name
        w_env = os.environ.copy()
        w_env["XDG_RUNTIME_DIR"] = rt_dir
        w_env.pop("WAYLAND_DISPLAY", None)
        w_env.pop("DISPLAY", None)
        cmd = [
            weston_bin,
            "--backend=headless-backend.so",
            f"--socket={sock_name}",
            "--no-config",
        ]
        proc = subprocess.Popen(
            cmd,
            env=w_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.monotonic() + 3.0
            err = ""
            while time.monotonic() < deadline:
                if sock_path.exists():
                    break
                if proc.poll() is not None:
                    _, stderr = proc.communicate(timeout=1.0)
                    err = f"weston_exited_early rc={proc.returncode}: {stderr.strip()[:160]}"
                    break
                time.sleep(0.05)
            if not sock_path.exists() and not err:
                err = "weston_socket_timeout"
            child_env = os.environ.copy()
            child_env["XDG_RUNTIME_DIR"] = rt_dir
            child_env["WAYLAND_DISPLAY"] = sock_name
            child_env["GDK_BACKEND"] = "wayland"
            child_env.pop("DISPLAY", None)
            yield child_env, err
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=1.0)


def eval_batch_elisp(binary: Path, expr: str, timeout: float = 10.0) -> tuple[int, str, str]:
    cmd = [str(binary), "--batch", "-Q", "--eval", expr]
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except OSError as exc:
        return 127, "", str(exc)


def eval_gui_launch(display: dict, ok: bool, detail: str) -> dict:
    return {"pass": bool(ok), "detail": detail, "display_kind": display.get("kind", "none")}


def eval_graphic_frame(kv: dict[str, str]) -> dict:
    ok = kv.get("GRAPHIC_P") == "t" and kv.get("FRAME_LIVE") == "t"
    return {
        "pass": ok,
        "detail": f"GRAPHIC_P={kv.get('GRAPHIC_P', '<missing>')}, FRAME_LIVE={kv.get('FRAME_LIVE', '<missing>')}",
    }


def eval_frame_parameters(kv: dict[str, str]) -> dict:
    ok = kv.get("FRAME_PARAMS_OK") == "t"
    return {"pass": ok, "detail": f"FRAME_PARAMS_OK={kv.get('FRAME_PARAMS_OK', '<missing>')}"}


def eval_face_colors(kv: dict[str, str]) -> dict:
    fg = kv.get("FACE_FG", "")
    bg = kv.get("FACE_BG", "")
    ok = fg == '"#d8dee9"' and bg == '"#1d1f27"'
    return {
        "pass": ok,
        "detail": f"init_fg={kv.get('INIT_FG', '?')}, init_bg={kv.get('INIT_BG', '?')}, fg={fg}, bg={bg}",
    }


def eval_window_pixel_width(kv: dict[str, str]) -> dict:
    raw = kv.get("WIN_PIXEL_W", "")
    try:
        w = int(raw)
    except ValueError:
        w = 0
    return {"pass": w > 0, "detail": f"WIN_PIXEL_W={raw or '<missing>'}"}


def eval_key_event_dispatch(kv: dict[str, str]) -> dict:
    buf = kv.get("KEY_BUF", "")
    ok = buf == '"AB"'
    return {"pass": ok, "detail": f"KEY_BUF={buf or '<missing>'}"}


def eval_gui_font_cache(kv: dict[str, str]) -> dict:
    ok = kv.get("FONT_CACHE_GUI") == "t"
    return {"pass": ok, "detail": f"FONT_CACHE_GUI={kv.get('FONT_CACHE_GUI', '<missing>')}"}


def eval_cache_invalidation(kv: dict[str, str]) -> dict:
    checks = {
        "CANVAS_REFRESH_RES": kv.get("CANVAS_REFRESH_RES") == "nil",
        "CLEAR_FACE_CACHE": kv.get("CLEAR_FACE_CACHE") == "nil",
        "FACE_CACHE_CLEARED": kv.get("FACE_CACHE_CLEARED") == "t",
        "CLEAR_FONT_CACHE": kv.get("CLEAR_FONT_CACHE") == "nil",
        "FRAME_FONT_CACHE_BATCH": kv.get("FRAME_FONT_CACHE_BATCH") == "nil",
        "FRAME_FONT_CACHE_WTA": kv.get("FRAME_FONT_CACHE_WTA") == "t",
    }
    failed = [k for k, v in checks.items() if not v]
    ok = len(failed) == 0
    return {"pass": ok, "detail": "all_ok" if ok else f"failed={failed}"}


def eval_menu_and_font_dialog(kv: dict[str, str]) -> dict:
    checks = {
        "MENU_OR_POPUP_ACTIVE": kv.get("MENU_OR_POPUP_ACTIVE") == "nil",
        "X_MENU_BAR_OPEN_ERR": kv.get("X_MENU_BAR_OPEN_ERR") == "t",
        "X_SELECT_FONT_ERR": kv.get("X_SELECT_FONT_ERR") == "t",
    }
    failed = [k for k, v in checks.items() if not v]
    ok = len(failed) == 0
    return {"pass": ok, "detail": "all_ok" if ok else f"failed={failed}"}


def eval_otf_contract(kv: dict[str, str]) -> dict:
    checks = {
        "OTF_WTA": kv.get("OTF_WTA") == "t",
        "OTF_BAD_HDR_WTA": kv.get("OTF_BAD_HDR_WTA") == "t",
        "OTF_NORMAL": kv.get("OTF_NORMAL") == "2",
        "OTF_SHORT_NIL": kv.get("OTF_SHORT_NIL") == "t",
        "OTF_SHORT_UNTOUCHED": kv.get("OTF_SHORT_UNTOUCHED") == "t",
    }
    failed = [k for k, v in checks.items() if not v]
    ok = len(failed) == 0
    return {"pass": ok, "detail": "all_ok" if ok else f"failed={failed}"}


def eval_restack_validation(kv: dict[str, str]) -> dict:
    ok = kv.get("RESTACK_WTA") == "t" and kv.get("RESTACK_LIVE") == "t"
    return {
        "pass": ok,
        "detail": f"RESTACK_WTA={kv.get('RESTACK_WTA', '?')}, RESTACK_LIVE={kv.get('RESTACK_LIVE', '?')}",
    }


def eval_tip_roundtrip(kv: dict[str, str]) -> dict:
    checks = {
        "X_HIDE_TIP_IDLE": kv.get("X_HIDE_TIP_IDLE") == "nil",
        "X_SHOW_TIP_WTA": kv.get("X_SHOW_TIP_WTA") == "t",
        "X_SHOW_TIP_TIMEOUT_WTA": kv.get("X_SHOW_TIP_TIMEOUT_WTA") == "t",
        "X_SHOW_TIP_DX_WTA": kv.get("X_SHOW_TIP_DX_WTA") == "t",
        "X_SHOW_TIP_DY_WTA": kv.get("X_SHOW_TIP_DY_WTA") == "t",
        "TIP_SHOW_HIDE": kv.get("TIP_SHOW_HIDE") == "t",
        "TIP_SECOND_HIDE": kv.get("TIP_SECOND_HIDE") == "nil",
    }
    failed = [k for k, v in checks.items() if not v]
    ok = len(failed) == 0
    return {"pass": ok, "detail": "all_ok" if ok else f"failed={failed}"}


def eval_draw_and_fonts(kv: dict[str, str]) -> dict:
    checks = {
        "FONT_FAMILY_OK": kv.get("FONT_FAMILY_OK") == "t",
        "DRAW_STRING_WTA": kv.get("DRAW_STRING_WTA") == "t",
        "DRAW_STRING_COUNT": kv.get("DRAW_STRING_COUNT") == "3",
    }
    failed = [k for k, v in checks.items() if not v]
    ok = len(failed) == 0
    return {"pass": ok, "detail": "all_ok" if ok else f"failed={failed}"}


def eval_oracle_differential(
    bm_kv: dict[str, str],
    oracle_kv: dict[str, str],
    oracle_rc: int,
    oracle_present: bool,
) -> dict:
    if not oracle_present:
        return {"pass": False, "detail": "oracle_binary_missing", "compared": 0, "mismatches": []}
    if oracle_rc != 0:
        return {"pass": False, "detail": f"oracle_exit_rc={oracle_rc}", "compared": 0, "mismatches": []}

    keys = list(ORACLE_DIFF_KEYS)
    if oracle_kv.get("HAS_GUI_SUBRS") == "t":
        keys.append("FRAME_FONT_CACHE_WTA")

    compared: list[str] = []
    mismatches: list[str] = []
    unbound: list[str] = []
    for k in keys:
        ov = oracle_kv.get(k)
        bv = bm_kv.get(k)
        if ov is None or ov == "UNBOUND":
            unbound.append(k)
            continue
        compared.append(k)
        if bv != ov:
            mismatches.append(f"{k}(bm={bv!r}!=oracle={ov!r})")

    ok = len(compared) >= 3 and len(mismatches) == 0
    detail = (
        f"compared={len(compared)}, matched={len(compared) - len(mismatches)}, "
        f"oracle_unbound={len(unbound)}"
        + (f", mismatches={mismatches}" if mismatches else "")
    )
    return {
        "pass": ok,
        "detail": detail,
        "compared": len(compared),
        "mismatches": mismatches,
        "oracle_unbound": unbound,
    }


def eval_clean_exit(rc: int, stderr: str) -> dict:
    low = stderr.lower()
    has_crash = ("segmentation fault" in low) or ("abort" in low) or ("panic" in low)
    return {"pass": (rc == 0) and (not has_crash), "detail": f"rc={rc}, crash={has_crash}"}


def build_live_gui_eval(out_file: Path) -> str:
    escaped_out = str(out_file).replace("\\", "\\\\").replace('"', '\\"')
    return (
        '(progn '
        '(switch-to-buffer (get-buffer-create "*bm-gui-smoke*")) '
        '(fundamental-mode) '
        '(when (bound-and-true-p evil-local-mode) (evil-local-mode -1)) '
        '(erase-buffer) '
        '(let ((init-fg (face-foreground (quote default) nil t)) '
        '      (init-bg (face-background (quote default) nil t))) '
        '  (set-face-attribute (quote default) nil :foreground "#d8dee9" :background "#1d1f27") '
        '  (let ((km (make-sparse-keymap))) '
        '    (define-key km (kbd "!") (lambda () (interactive) '
        '      (let ((buf-text (buffer-string)) '
        '            (gp (display-graphic-p)) '
        '            (fl (frame-live-p (selected-frame))) '
        '            (fp (frame-parameters (selected-frame))) '
        '            (wpw (window-pixel-width (selected-window))) '
        '            (fg (face-foreground (quote default) nil t)) '
        '            (bg (face-background (quote default) nil t)) '
        '            (fcg (consp (frame-font-cache)))) '
        f'        (with-temp-file "{escaped_out}" '
        '          (insert (format '
        '"GRAPHIC_P=%S\\nFRAME_LIVE=%S\\nFRAME_PARAMS_OK=%S\\nWIN_PIXEL_W=%S\\n'
        'INIT_FG=%S\\nINIT_BG=%S\\nFACE_FG=%S\\nFACE_BG=%S\\nKEY_BUF=%S\\n'
        f'FONT_CACHE_GUI=%S\\n{SENTINEL}\\n" '
        '            gp fl (and (listp fp) (not (null (assq (quote window-system) fp)))) '
        '            wpw init-fg init-bg fg bg buf-text fcg))) '
        '        (kill-emacs 0)))) '
        '    (use-local-map km)) '
        '  (setq unread-command-events (list ?A ?B ?!))))'
    )


def run_live_gui_probe(
    binary: Path,
    display: dict,
    mode: str,
    timeout: float,
) -> dict[str, dict]:
    """Launch real Bloodmacs GUI (without -nw) and verify frame/face/pixel/key-event checks."""
    out: dict[str, dict] = {}
    if not display["available"]:
        out["gui_launch"] = eval_gui_launch(
            display,
            False,
            f"no_display_detected (kind={display['kind']})",
        )
        return out

    with tempfile.TemporaryDirectory(prefix=f"bm_gui_smoke_{mode}_") as td:
        out_file = Path(td) / "gui_probe.txt"
        gui_args = [*display["wrapper"], str(binary)]
        if mode == "vanilla":
            gui_args.append("-Q")

        def _exec(env_map: dict[str, str], setup_err: str) -> None:
            if setup_err:
                out["gui_launch"] = eval_gui_launch(display, False, setup_err)
                out["graphic_frame"] = eval_graphic_frame({})
                out["frame_parameters"] = eval_frame_parameters({})
                out["face_colors"] = eval_face_colors({})
                out["window_pixel_width"] = eval_window_pixel_width({})
                out["key_event_dispatch"] = eval_key_event_dispatch({})
                out["gui_font_cache"] = eval_gui_font_cache({})
                out["gui_clean_exit"] = {"pass": False, "detail": setup_err}
                return

            run_env = env_map.copy()
            run_env["BLOODMACS_GUI_EVAL"] = build_live_gui_eval(out_file)
            run_env["BLOODMACS_GUI_AUTOCLOSE_MS"] = str(int(max(2000, min(timeout * 800, 8000))))
            t0 = time.monotonic()
            try:
                gr = subprocess.run(
                    gui_args,
                    env=run_env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=timeout,
                )
                elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
                probe_text = out_file.read_text("utf-8", errors="replace") if out_file.exists() else ""
                probe_kv = parse_kv_output(probe_text)
                out["gui_launch"] = eval_gui_launch(
                    display,
                    gr.returncode == 0 and SENTINEL in probe_text,
                    f"elapsed_ms={elapsed_ms}, rc={gr.returncode}, sentinel={SENTINEL in probe_text}",
                )
                out["graphic_frame"] = eval_graphic_frame(probe_kv)
                out["frame_parameters"] = eval_frame_parameters(probe_kv)
                out["face_colors"] = eval_face_colors(probe_kv)
                out["window_pixel_width"] = eval_window_pixel_width(probe_kv)
                out["key_event_dispatch"] = eval_key_event_dispatch(probe_kv)
                out["gui_font_cache"] = eval_gui_font_cache(probe_kv)
                out["gui_clean_exit"] = eval_clean_exit(gr.returncode, gr.stderr)
            except subprocess.TimeoutExpired:
                out["gui_launch"] = eval_gui_launch(display, False, f"timeout>{timeout}s")
                out["graphic_frame"] = eval_graphic_frame({})
                out["frame_parameters"] = eval_frame_parameters({})
                out["face_colors"] = eval_face_colors({})
                out["window_pixel_width"] = eval_window_pixel_width({})
                out["key_event_dispatch"] = eval_key_event_dispatch({})
                out["gui_font_cache"] = eval_gui_font_cache({})
                out["gui_clean_exit"] = {"pass": False, "detail": "timeout"}

        if display.get("needs_weston"):
            with headless_weston_session(display["value"]) as (w_env, w_err):
                _exec(w_env, w_err)
        else:
            _exec(os.environ.copy(), "")

    return out


def run_gui_probe_script(
    binary: Path,
    emacs_oracle: Path,
    display: dict,
    mode: str,
    timeout: float = 15.0,
) -> dict:
    """Run batch differential Oracle contracts + live PGTK GUI probe for a mode."""
    results: dict[str, dict] = {}
    if not (binary.exists() and os.access(binary, os.X_OK)):
        return {"ok": False, "error": "binary_missing", "passed": 0, "total": 0, "scenarios": {}}

    # 1. Batch Elisp validation + GNU Emacs Oracle differential parity
    bm_rc, bm_out, bm_err = eval_batch_elisp(binary, DIFF_CONTRACT_EXPR, timeout=timeout)
    bm_kv = parse_kv_output(bm_out)

    oracle_present = emacs_oracle.exists() and os.access(emacs_oracle, os.X_OK)
    if oracle_present:
        or_rc, or_out, _ = eval_batch_elisp(emacs_oracle, DIFF_CONTRACT_EXPR, timeout=timeout)
        or_kv = parse_kv_output(or_out)
    else:
        or_rc, or_kv = 127, {}

    results["cache_invalidation"] = eval_cache_invalidation(bm_kv)
    results["menu_and_font_dialog"] = eval_menu_and_font_dialog(bm_kv)
    results["otf_contract"] = eval_otf_contract(bm_kv)
    results["restack_validation"] = eval_restack_validation(bm_kv)
    results["tip_roundtrip"] = eval_tip_roundtrip(bm_kv)
    results["draw_and_fonts"] = eval_draw_and_fonts(bm_kv)
    results["oracle_differential"] = eval_oracle_differential(bm_kv, or_kv, or_rc, oracle_present)
    results["batch_contract_exit"] = eval_clean_exit(bm_rc, bm_err)

    # 2. Live PGTK GUI launch (no `-nw`)
    live_res = run_live_gui_probe(binary, display, mode, timeout=timeout)
    results.update(live_res)

    passed = sum(1 for v in results.values() if v["pass"])
    return {
        "ok": passed == len(results),
        "passed": passed,
        "total": len(results),
        "display": display,
        "scenarios": results,
    }


def make_planted_bad_result(mode_name: str) -> dict:
    """Exercise ALL real scenario evaluators against planted defective captures."""
    fake_disp = {"kind": "none", "available": False}
    bad_kv = {
        "GRAPHIC_P": "nil",
        "FRAME_LIVE": "nil",
        "FRAME_PARAMS_OK": "nil",
        "FACE_FG": '"unspecified"',
        "FACE_BG": '"unspecified"',
        "WIN_PIXEL_W": "0",
        "KEY_BUF": '""',
        "FONT_CACHE_GUI": "nil",
        "CANVAS_REFRESH_RES": "t",
        "CLEAR_FACE_CACHE": "t",
        "FACE_CACHE_CLEARED": "nil",
        "CLEAR_FONT_CACHE": "t",
        "FRAME_FONT_CACHE_BATCH": "t",
        "FRAME_FONT_CACHE_WTA": "nil",
        "MENU_OR_POPUP_ACTIVE": "t",
        "X_MENU_BAR_OPEN_ERR": "nil",
        "X_SELECT_FONT_ERR": "nil",
        "OTF_WTA": "nil",
        "OTF_BAD_HDR_WTA": "nil",
        "OTF_NORMAL": "0",
        "OTF_SHORT_NIL": "nil",
        "OTF_SHORT_UNTOUCHED": "nil",
        "X_HIDE_TIP_IDLE": "t",
        "X_SHOW_TIP_WTA": "nil",
        "X_SHOW_TIP_TIMEOUT_WTA": "nil",
        "X_SHOW_TIP_DX_WTA": "nil",
        "X_SHOW_TIP_DY_WTA": "nil",
        "TIP_SHOW_HIDE": "nil",
        "TIP_SECOND_HIDE": "t",
        "RESTACK_WTA": "nil",
        "RESTACK_LIVE": "nil",
        "DRAW_STRING_WTA": "nil",
        "DRAW_STRING_COUNT": "0",
        "FONT_FAMILY_OK": "nil",
    }
    good_oracle_kv = {
        "HAS_GUI_SUBRS": "nil",
        "CLEAR_FACE_CACHE": "nil",
        "CLEAR_FONT_CACHE": "nil",
        "FRAME_FONT_CACHE_BATCH": "nil",
    }
    scenarios = {
        "gui_launch": eval_gui_launch(fake_disp, False, "planted bad launch failure"),
        "graphic_frame": eval_graphic_frame(bad_kv),
        "frame_parameters": eval_frame_parameters(bad_kv),
        "face_colors": eval_face_colors(bad_kv),
        "window_pixel_width": eval_window_pixel_width(bad_kv),
        "key_event_dispatch": eval_key_event_dispatch(bad_kv),
        "gui_font_cache": eval_gui_font_cache(bad_kv),
        "cache_invalidation": eval_cache_invalidation(bad_kv),
        "menu_and_font_dialog": eval_menu_and_font_dialog(bad_kv),
        "otf_contract": eval_otf_contract(bad_kv),
        "restack_validation": eval_restack_validation(bad_kv),
        "tip_roundtrip": eval_tip_roundtrip(bad_kv),
        "draw_and_fonts": eval_draw_and_fonts(bad_kv),
        "oracle_differential": eval_oracle_differential(bad_kv, good_oracle_kv, 0, True),
        "clean_exit": eval_clean_exit(139, "Segmentation fault (core dumped)"),
    }
    passed = sum(1 for v in scenarios.values() if v["pass"])
    return {
        "ok": passed == len(scenarios),
        "passed": passed,
        "total": len(scenarios),
        "mode": mode_name,
        "scenarios": scenarios,
    }


def print_table(report: dict) -> None:
    disp = report.get("display", {})
    print(f"\n=== GUI SMOKE SUITE (display={disp.get('kind', 'unknown')}, available={disp.get('available', False)}) ===")
    for mode_name in ("vanilla", "doom"):
        if mode_name not in report:
            continue
        m = report[mode_name]
        print(f"\n--- Mode: {mode_name.upper()} ({m.get('passed', 0)}/{m.get('total', 0)}) ---")
        print(f"{'Scenario':<24} | {'Status':<6} | Detail")
        print("-" * 96)
        for k, v in (m.get("scenarios") or {}).items():
            st = "PASS" if v.get("pass") else "FAIL"
            print(f"{k:<24} | {st:<6} | {v.get('detail', '')}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Automated differential PGTK GUI smoke suite for Bloodmacs")
    ap.add_argument("--mode", choices=("vanilla", "doom", "all"), default="vanilla")
    ap.add_argument("--bloodmacs", type=Path, default=DEFAULT_BM)
    ap.add_argument("--emacs", type=Path, default=DEFAULT_EMACS)
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any scenario fails")
    ap.add_argument("--table", action="store_true", help="Print human-readable table")
    ap.add_argument("--json", action="store_true", help="Print JSON report (default)")
    ap.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run real scenario evaluators against planted defective captures and exit 2 iff all reject",
    )
    args = ap.parse_args()

    selected = ("vanilla", "doom") if args.mode == "all" else (args.mode,)

    if args.planted_bad:
        report: dict = {
            "ok": False,
            "mode": args.mode,
            "planted_bad": True,
            "display": {"kind": "planted", "available": False},
        }
        any_leaked = False
        for mode_name in selected:
            pb = make_planted_bad_result(mode_name)
            if pb["passed"] != 0 or pb["ok"]:
                any_leaked = True
            report[mode_name] = pb
        if args.table:
            print_table(report)
        else:
            print(json.dumps(report, indent=2))
        return 0 if any_leaked else 2

    display = detect_display_env()
    report = {
        "ok": True,
        "mode": args.mode,
        "display": display,
        "bloodmacs": str(args.bloodmacs),
        "emacs_oracle": str(args.emacs),
    }
    for mode_name in selected:
        report[mode_name] = run_gui_probe_script(
            args.bloodmacs,
            args.emacs,
            display,
            mode_name,
            timeout=args.timeout,
        )

    all_ok = all(report[m].get("ok", False) for m in selected)
    report["ok"] = all_ok

    if args.table:
        print_table(report)
    else:
        print(json.dumps(report, indent=2))

    if args.strict and not all_ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
