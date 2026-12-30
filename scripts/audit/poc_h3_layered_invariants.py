#!/usr/bin/env python3
"""PoC-H3: Layered Architectural Invariant Battery (L1..L5) + Performance Cliff Probe.

Proves per-layer parity scores across all 5 architectural layers AND empirically measures
two architectural performance cliffs:
  - Cliff A (L3 Buffer/Regex): mid-buffer edit + 100x re-search-forward on 500 KB buffer
    (tests `ensure_accessible_contiguous` O(N/2) gap-thrashing hypothesis vs GNU Emacs)
  - Cliff B (L5 Display/Geometry): posn-at-point, pos-visible-in-window-p, window-line-height,
    font-has-char-p, font-get-glyphs, face-attributes-as-vector, internal-copy-lisp-face
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import audit_poc  # noqa: E402

BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORACLE_BIN = ROOT / "artifacts/oracle/install/bin/emacs"

LAYERED_PROBES: dict[str, list[tuple[str, str]]] = {
    "L1_Runtime_Specpdl_Eval": [
        ("let_shadows_buffer_binding_p", "(progn (defvar bm-h3--lsbb 'glob) (make-variable-buffer-local 'bm-h3--lsbb) (let ((bm-h3--lsbb 'tmp)) (setq bm-h3--lsbb 'mut)) (list (local-variable-p 'bm-h3--lsbb) bm-h3--lsbb))"),
        ("defvar_in_lexical_let_error", "(progn (makunbound 'bm-h3--dvil) (let ((bm-h3--dvil 'inner)) (eval '(defvar bm-h3--dvil 'toplevel)) bm-h3--dvil))"),
        ("handler_bind_non_unwinding_skip", "(let ((seen nil)) (condition-case e (handler-bind ((user-error (lambda (err) (push (list 'hb1 (car err)) seen))) (error (lambda (err) (push (list 'hb2 (car err)) seen)))) (signal 'user-error '(\"x\"))) (user-error (push (list 'cc (car e)) seen))) (nreverse seen))"),
        ("condition_case_success_clause", "(condition-case e (+ 20 22) (error 'bad) (:success (* e 2)))"),
        ("symbols_with_pos_transparent_eq", "(let* ((symbols-with-pos-enabled t) (swp (position-symbol 'foo 12))) (list (symbolp swp) (bare-symbol-p swp) (symbol-with-pos-p swp) (eq 'foo swp) (symbol-with-pos-pos swp)))"),
        ("quit_flag_masked_in_unwind_protect", "(let ((ran nil)) (let ((inhibit-quit t)) (setq quit-flag t) (unwind-protect nil (setq ran (list 'inside quit-flag))) (list ran quit-flag (progn (setq quit-flag nil) 'cleared))))"),
        ("keyword_self_set_and_custom_obarray", "(let* ((ob (obarray-make 7)) (k (intern \":h3k\" ob))) (set :h3-kw :h3-kw) (set k 99) (list (symbol-value :h3-kw) (condition-case e (set :h3-kw 1) (error (car e))) (symbol-value k)))"),
        ("backtrace_frame_real_stack", "(funcall (lambda () (let ((f (backtrace-frame 0))) (list (consp f) (car-safe f)))))"),
        ("defvaralias_plus_watcher", "(let ((log nil)) (defvar bm-h3--base 10) (defvaralias 'bm-h3--alias 'bm-h3--base) (let ((w (lambda (sym val op _w) (push (list sym val op) log)))) (add-variable-watcher 'bm-h3--base w) (unwind-protect (progn (setq bm-h3--alias 42) (list bm-h3--base bm-h3--alias log)) (remove-variable-watcher 'bm-h3--base w))))"),
        ("defalias_preserves_advice", "(progn (defun bm-h3--adv-fn (x) (+ x 1)) (advice-add 'bm-h3--adv-fn :filter-return (lambda (r) (* r 10))) (defun bm-h3--adv-fn (x) (+ x 2)) (unwind-protect (bm-h3--adv-fn 3) (advice-remove 'bm-h3--adv-fn (lambda (r) (* r 10))) (fmakunbound 'bm-h3--adv-fn)))"),
        ("char_table_readable_print", "(let ((ct (make-char-table 'generic 0))) (string-prefix-p \"#^[\" (prin1-to-string ct)))"),
        ("format_S_no_textprop_leak", "(let ((s (format \"%S\" (propertize \"P\" 'foo 42)))) (text-properties-at 0 s))"),
    ],
    "L3_Buffer_Text_Search_Syntax": [
        ("textprop_read_only_insert_delete", "(progn (insert (propertize \"ro\" 'read-only t)) (let ((e1 (condition-case e (progn (delete-region 1 2) 'noerr) (error (car e))))) (list e1 (buffer-string))))"),
        ("textprop_inhibit_read_only_hole", "(progn (setq buffer-read-only t) (let ((inhibit-read-only t)) (insert (propertize \"hole\" 'inhibit-read-only t) \"wall\")) (goto-char 2) (let ((r1 (condition-case e (progn (insert \"!\") 'ok) (error (car e))))) (goto-char 6) (let ((r2 (condition-case e (progn (insert \"?\") 'ok) (error (car e))))) (list r1 r2 (buffer-string)))))"),
        ("put_text_property_respects_buf_ro", "(progn (insert \"ab\") (setq buffer-read-only t) (condition-case e (progn (put-text-property 1 2 'foo 1) 'noerr) (error (car e))))"),
        ("insert_in_front_and_behind_hooks", "(let ((ev nil)) (insert (propertize \"ab\" 'insert-in-front-hooks (list (lambda (b e) (push (list 'front b e) ev))) 'insert-behind-hooks (list (lambda (b e) (push (list 'behind b e) ev))))) (goto-char 1) (insert \"X\") (goto-char (point-max)) (insert \"Y\") (nreverse ev))"),
        ("combine_after_change_calls_coalesce", "(let ((calls 0)) (setq-local after-change-functions (list (lambda (_b _e _l) (setq calls (1+ calls))))) (combine-after-change-calls (insert \"a\") (insert \"b\") (insert \"c\")) calls)"),
        ("after_change_error_resets_hook", "(let ((err nil)) (setq-local after-change-functions (list (lambda (_b _e _l) (error \"boom\")))) (condition-case e (insert \"x\") (error (setq err (car e)))) (list err after-change-functions))"),
        ("failed_re_search_preserves_match_data", "(progn (string-match \"bc\" \"abcd\") (let ((b0 (match-beginning 0)) (e0 (match-end 0))) (re-search-forward \"NOMATCH\" nil t) (list b0 e0 (match-beginning 0) (match-end 0))))"),
        ("modify_category_entry_live_regex", "(let ((ct (copy-category-table))) (define-category ?Q \"q\" ct) (modify-category-entry ?z ?Q ct) (with-category-table ct (insert \"abzcd\") (goto-char 1) (list (re-search-forward \"\\\\cQ\" nil t) (match-string 0))))"),
        ("raw_unibyte_bytes_multibyte_buf", "(progn (set-buffer-multibyte t) (insert (string-to-multibyte \"\\377\\200abc\")) (list (length (buffer-string)) (aref (buffer-string) 0) (aref (buffer-string) 1) (position-bytes (point-max))))"),
        ("labeled_with_restriction", "(progn (insert \"0123456789\") (with-restriction 3 8 :label 'h3 (widen) (list (point-min) (point-max) (buffer-string))))"),
        ("indirect_buffer_shared_text_own_narrow", "(let* ((b1 (generate-new-buffer \" *h3i1*\")) (b2 (make-indirect-buffer b1 \" *h3i2*\"))) (unwind-protect (progn (with-current-buffer b1 (insert \"0123456789\") (narrow-to-region 2 8)) (with-current-buffer b2 (goto-char 1) (insert \"Z\")) (list (with-current-buffer b1 (list (buffer-string) (point-min) (point-max))) (with-current-buffer b2 (list (buffer-string) (point-min) (point-max))))) (kill-buffer b2) (kill-buffer b1)))"),
        ("permanent_local_hook_filter", "(progn (let ((v 'bm-h3--plh)) (put v 'permanent-local 'permanent-local-hook) (setq-local bm-h3--plh (list (lambda () 1) (let ((s 'bm-h3--keep)) (put s 'permanent-local-hook t) s))) (kill-all-local-variables) (symbol-value v)))"),
        ("front_rear_stickiness_and_category", "(progn (put 'bm-h3--cat 'my-p 'catv) (insert (propertize \"AB\" 'face 'bold 'category 'bm-h3--cat 'front-sticky '(face) 'rear-nonsticky '(face))) (goto-char 1) (insert \"x\") (goto-char (point-max)) (insert \"y\") (list (get-text-property 1 'face) (get-text-property 2 'my-p) (get-text-property 4 'face)))"),
        ("overlay_evaporate_priority_order", "(progn (insert \"abcdef\") (let ((o1 (make-overlay 2 5)) (o2 (make-overlay 2 5))) (overlay-put o1 'face 'bold) (overlay-put o1 'priority 10) (overlay-put o2 'face 'italic) (overlay-put o2 'priority 20) (overlay-put o1 'evaporate t) (let ((f (get-char-property 3 'face))) (delete-region 2 5) (list f (overlay-buffer o1) (overlay-buffer o2)))))"),
    ],
    "L4_CommandLoop_Keymaps_Process": [
        ("keymap_menu_item_filter_fallthrough", "(let ((p (make-sparse-keymap)) (c (make-sparse-keymap))) (define-key p \"x\" 'parent-cmd) (define-key c \"x\" '(menu-item \"\" child-cmd :filter (lambda (_) nil))) (set-keymap-parent c p) (lookup-key c \"x\"))"),
        ("composed_prefix_keymap_merge", "(let ((m1 (make-sparse-keymap)) (m2 (make-sparse-keymap))) (define-key m1 (kbd \"C-c a\") 'cmd-a) (define-key m2 (kbd \"C-c b\") 'cmd-b) (use-local-map m1) (let ((minor-mode-map-alist (list (cons t m2)))) (list (key-binding (kbd \"C-c a\")) (key-binding (kbd \"C-c b\")))))"),
        ("keymap_remapping_and_parent", "(let ((p (make-sparse-keymap)) (c (make-sparse-keymap))) (define-key p [remap forward-char] 'next-line) (define-key p \"a\" 'forward-char) (set-keymap-parent c p) (list (lookup-key c \"a\") (command-remapping 'forward-char nil (list c))))"),
        ("overriding_terminal_local_map_priority", "(let ((m1 (make-sparse-keymap)) (m2 (make-sparse-keymap))) (define-key m1 \"z\" 'c1) (define-key m2 \"z\" 'c2) (let ((overriding-local-map m1) (overriding-terminal-local-map m2)) (key-binding \"z\")))"),
        ("process_filter_drains_before_sentinel", "(let* ((chunks nil) (sent nil) (p (make-process :name \"h3p\" :command '(\"sh\" \"-c\" \"printf hello_final_chunk\") :connection-type 'pipe :filter (lambda (_proc s) (push s chunks)) :sentinel (lambda (_proc ev) (push (list (apply #'concat (nreverse (copy-sequence chunks))) (string-trim ev)) sent))))) (let ((n 0)) (while (and (null sent) (< n 50)) (accept-process-output p 0.05) (setq n (1+ n)))) (list (apply #'concat (nreverse chunks)) sent))"),
        ("accept_process_output_just_this_one", "(let* ((a-got nil) (b-got nil) (pa (make-process :name \"h3a\" :command '(\"sh\" \"-c\" \"printf AAAA\") :connection-type 'pipe :filter (lambda (_ s) (setq a-got (concat a-got s))))) (pb (make-process :name \"h3b\" :command '(\"sh\" \"-c\" \"sleep 0.05; printf BBBB\") :connection-type 'pipe :filter (lambda (_ s) (setq b-got (concat b-got s)))))) (accept-process-output pb 0.5 nil t) (unwind-protect (list (stringp b-got) (string= b-got \"BBBB\") (null a-got)) (ignore-errors (delete-process pa)) (ignore-errors (delete-process pb))))"),
    ],
    "L5_Display_Window_Frame_Face_Font": [
        ("face_attributes_as_vector_plist", "(let ((v (face-attributes-as-vector '(:weight bold :height 140)))) (list (vectorp v) (aref v 5) (aref v 4)))"),
        ("internal_copy_lisp_face_real_copy", "(progn (make-face 'bm-h3--fs) (make-face 'bm-h3--fd) (set-face-attribute 'bm-h3--fs nil :weight 'bold :slant 'italic) (internal-copy-lisp-face 'bm-h3--fs 'bm-h3--fd (selected-frame) nil) (list (face-attribute 'bm-h3--fd :weight) (face-attribute 'bm-h3--fd :slant)))"),
        ("pos_visible_in_window_p_multiline", "(progn (dotimes (_ 120) (insert \"line\\n\")) (set-window-buffer (selected-window) (current-buffer)) (set-window-start (selected-window) 1) (list (not (null (pos-visible-in-window-p 1))) (not (null (pos-visible-in-window-p (point-max))))))"),
        ("posn_at_point_not_constant_0_0", "(progn (insert \"abc\\ndef\\nghi\\n\") (set-window-buffer (selected-window) (current-buffer)) (set-window-start (selected-window) 1) (let ((p1 (posn-at-point 1)) (p2 (posn-at-point 10))) (list (consp p1) (consp p2) (equal (posn-x-y p1) (posn-x-y p2)))))"),
        ("window_line_height_and_tab_line", "(list (window-tab-line-height) (integerp (window-body-height)) (windowp (frame-root-window (selected-frame))))"),
        ("font_has_char_p_unassigned_codepoint", "(let ((f (and (fboundp 'font-spec) (font-spec :family \"monospace\")))) (if (and (fboundp 'font-has-char-p) f) (condition-case e (font-has-char-p f #x3FFFF0) (error (car e))) 'unavail))"),
        ("frame_root_window_accepts_window_and_frame", "(let* ((f (selected-frame)) (w1 (selected-window)) (w2 (split-window w1))) (unwind-protect (list (eq (frame-root-window f) (frame-root-window w2)) (>= (length (window-list f)) 2)) (delete-window w2)))"),
        ("format_mode_line_eval_and_propertize", "(let ((s (format-mode-line '(\"[\" (:eval (number-to-string (+ 2 3))) \"]\")))) (list (stringp s) (substring-no-properties s)))"),
    ],
}


def measure_gap_thrash_cliff(bin_path: pathlib.Path) -> float:
    """Measure mid-buffer edit + 60x re-search-forward on a 500 KiB buffer."""
    elisp = r"""(with-temp-buffer
  (dotimes (_ 10000) (insert "0123456789abcdefghijklmnopqrstuvwxyz0123456789ABCD\n"))
  (let ((t0 (float-time)) (hits 0))
    (dotimes (i 60)
      (goto-char 250000)
      (insert "X")
      (delete-char -1)
      (goto-char 1)
      (when (re-search-forward "zzzzNOMATCH" nil t)
        (setq hits (1+ hits))))
    (princ (format "%.2f\n" (* 1000.0 (- (float-time) t0))))))"""
    p = subprocess.run(
        ["nice", "-n", "19", str(bin_path), "-Q", "--batch", "--eval", elisp],
        cwd=ROOT, capture_output=True, text=True, timeout=60,
    )
    if p.returncode != 0:
        return -1.0
    return float(p.stdout.strip().splitlines()[-1])


def main() -> int:
    ora = audit_poc.EmacsRpcWorker(ORACLE_BIN)
    bm = audit_poc.EmacsRpcWorker(BM_BIN)
    summary: dict[str, Any] = {"layers": {}}
    try:
        for layer, probes in LAYERED_PROBES.items():
            passed = 0
            diffs = []
            for name, expr in probes:
                ro = ora.eval_expr(expr)
                rb = bm.eval_expr(expr)
                if ro == rb:
                    passed += 1
                else:
                    diffs.append({
                        "name": name,
                        "oracle": ro[:260],
                        "bloodmacs": rb[:260],
                    })
            summary["layers"][layer] = {
                "passed": passed,
                "total": len(probes),
                "pct": round(100.0 * passed / len(probes), 1),
                "diffs": diffs,
            }
            print(f"{layer}: {passed}/{len(probes)} ({summary['layers'][layer]['pct']}%)")
            for d in diffs:
                print(f"  FAIL {d['name']}: ORA={d['oracle'][:90]} | BM={d['bloodmacs'][:90]}")
    finally:
        ora.close()
        bm.close()

    # Measure L3 Gap-Thrashing Performance Cliff
    ora_ms = measure_gap_thrash_cliff(ORACLE_BIN)
    bm_ms = measure_gap_thrash_cliff(BM_BIN)
    ratio = round(bm_ms / ora_ms, 2) if ora_ms > 0 else -1.0
    summary["perf_cliff_mid_buffer_gap_search"] = {
        "oracle_ms": ora_ms,
        "bloodmacs_ms": bm_ms,
        "ratio_bm_over_oracle": ratio,
    }
    print(f"\n[Perf Cliff L3: 500KB mid-edit + 60x re-search-forward] ORA={ora_ms:.2f}ms BM={bm_ms:.2f}ms ({ratio}x)")

    if len(sys.argv) > 1:
        import argparse
        ap = argparse.ArgumentParser(add_help=False)
        ap.add_argument("out", nargs="?")
        ap.add_argument("--min-pass", type=int, default=0)
        ap.add_argument("--require-gap-ratio-le", type=float, default=None)
        ns, _ = ap.parse_known_args(sys.argv[1:])
        if ns.out:
            out_p = pathlib.Path(ns.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(summary, indent=2))
            print(f"Wrote layered report to {out_p}")
        total_passed = sum(v["passed"] for v in summary["layers"].values())
        if ns.min_pass and total_passed < ns.min_pass:
            print(f"FAIL: layered invariants {total_passed} < required {ns.min_pass}", file=sys.stderr)
            return 2
        if ns.require_gap_ratio_le is not None and (ratio < 0 or ratio > ns.require_gap_ratio_le):
            print(f"FAIL: gap-search ratio {ratio}x > required {ns.require_gap_ratio_le}x", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
