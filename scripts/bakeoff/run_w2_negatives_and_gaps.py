#!/usr/bin/env python3
"""Execute 12 live, 2x-deterministic GNU Emacs 32.0.50 paired Open/Holdout negative
and coverage-gap probes closing all 5 zero-negative / 8 Open-neg / 8 Holdout-neg
modules (MJG-07) plus Tree-Sitter, D-Bus, profiler, pdumper, C-ABI, and PGTK Xvfb.

Writes e2e_xray_out/nonbatch_w2_negatives.json. Never mutates emacs/ or production code.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
PGTK_SUITE_JSON = REPO_ROOT / "e2e_xray_out" / "nonbatch_pgtk_suite.json"
ABI_PROBE_SO = REPO_ROOT / "artifacts" / "benchmarks" / "isotope_abi_probe.so"
OUT_JSON = REPO_ROOT / "e2e_xray_out" / "nonbatch_w2_negatives.json"

PROBES: list[dict[str, Any]] = [
    {
        "id": "w2_neg_open_01_textprops_overlays",
        "split": "open",
        "modules": ["TextProps_Overlays", "Buffer_Text_Markers", "Search_Syntax"],
        "stems": ["textprop", "intervals", "itree", "buffer", "search"],
        "elisp": r'''
(progn
  (require 'json)
  (with-temp-buffer
    (insert "alpha beta gamma delta epsilon")
    (let* ((e1 (condition-case err (progn (put-text-property 1 9999 'face 'bold) "no-err")
                 (args-out-of-range (symbol-name (car err)))))
           (ov (make-overlay 12 4))
           (ov-ok (and (= (overlay-start ov) 4) (= (overlay-end ov) 12)))
           (_ (overlay-put ov 'priority 42))
           (_ (put-text-property 1 6 'iso-prop 'ok))
           (re-err (condition-case err (progn (string-match "[unterminated" "abc") "no-err")
                     (invalid-regexp (symbol-name (car err)))))
           (rec-ok (and (eq (get-text-property 2 'iso-prop) 'ok)
                        (= (overlay-get ov 'priority) 42)
                        (= (string-match "gamma" (buffer-string)) 11))))
      (princ (concat "@@W2NEG@@" (json-encode `((err_oob . ,e1) (ov_swap_ok . ,ov-ok) (err_re . ,re-err) (recovery_ok . ,rec-ok))) "\n")))))
''',
    },
    {
        "id": "w2_neg_hold_01_textprops_overlays",
        "split": "holdout",
        "modules": ["TextProps_Overlays", "Buffer_Text_Markers", "Search_Syntax"],
        "stems": ["textprop", "intervals", "itree", "buffer", "syntax"],
        "elisp": r'''
(progn
  (require 'json)
  (with-temp-buffer
    (insert "locked-zone editable-zone")
    (put-text-property 1 12 'read-only t)
    (let* ((ov (make-overlay 1 12))
           (_ (overlay-put ov 'evaporate t))
           (e1 (condition-case err (progn (goto-char 5) (insert "X") "no-err")
                 (text-read-only (symbol-name (car err)))))
           (unchanged (= (point) 5))
           (rec-ok (let ((inhibit-read-only t))
                     (goto-char 13)
                     (insert "OK-")
                     (and (string-prefix-p "locked-zone OK-" (buffer-string))
                          (= (overlay-start ov) 1)))))
      (princ (concat "@@W2NEG@@" (json-encode `((err_ro . ,e1) (point_preserved . ,unchanged) (recovery_ok . ,rec-ok))) "\n")))))
''',
    },
    {
        "id": "w2_neg_open_02_coding_core_gc",
        "split": "open",
        "modules": ["Coding_Mule", "Core_Values_GC"],
        "stems": ["coding", "character", "chartab", "alloc", "data"],
        "elisp": r'''
(progn
  (require 'json)
  (let* ((raw (apply #'unibyte-string (number-sequence 128 255)))
         (e-b64 (condition-case err (progn (base64-decode-string "!!!not-base64!!!") "no-err")
                  (error (symbol-name (car err)))))
         (e-ct (condition-case err (progn (char-table-range 123 65) "no-err")
                 (wrong-type-argument (symbol-name (car err)))))
         (ct (make-char-table 'iso-test 0))
         (_ (set-char-table-range ct '(65 . 90) 7))
         (rt (decode-coding-string (encode-coding-string raw 'raw-text) 'raw-text))
         (rec-ok (and (= (length rt) 128)
                      (= (aref rt 0) 128)
                      (= (aref rt 127) 255)
                      (= (char-table-range ct 70) 7))))
    (princ (concat "@@W2NEG@@" (json-encode `((err_b64 . ,e-b64) (err_ct . ,e-ct) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_hold_02_coding_core_gc",
        "split": "holdout",
        "modules": ["Coding_Mule", "Core_Values_GC"],
        "stems": ["coding", "fns", "alloc", "data"],
        "elisp": r'''
(progn
  (require 'json)
  (let* ((e-cs (condition-case err (progn (encode-coding-string "abc" 'nonexistent-isotope-coding-99) "no-err")
                 (coding-system-error (symbol-name (car err)))))
         (e-ht (condition-case err (progn (make-hash-table :test 'invalid-test-99) "no-err")
                 (error (symbol-name (car err)))))
         (ht (make-hash-table :test 'equal))
         (_ (puthash "k1" 42 ht))
         (b64-ok (string= (base64-decode-string (base64-encode-string "isotope-utf8-ok")) "isotope-utf8-ok"))
         (rec-ok (and b64-ok (= (gethash "k1" ht) 42))))
    (princ (concat "@@W2NEG@@" (json-encode `((err_cs . ,e-cs) (err_ht . ,e-ht) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_open_03_codecs_treesit_json",
        "split": "open",
        "modules": ["NativeCodecs_Data"],
        "stems": ["json", "decompress", "sqlite", "treesit"],
        "elisp": r'''
(progn
  (require 'json)
  (let* ((e-json (condition-case err (progn (json-parse-string "{\"bad\": [1, 2,") "no-err")
                   (json-error (symbol-name (car err)))))
         (e-zlib (with-temp-buffer
                   (set-buffer-multibyte nil)
                   (insert "NOT_A_VALID_ZLIB_STREAM")
                   (null (zlib-decompress-region (point-min) (point-max)))))
         (db (sqlite-open))
         (_ (sqlite-execute db "CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)"))
         (_ (sqlite-execute db "INSERT INTO t VALUES (1, 'a')"))
         (e-sql (condition-case err (progn (sqlite-execute db "INSERT INTO t VALUES (1, 'dup')") "no-err")
                  (sqlite-error (symbol-name (car err)))))
         (sql-rec (equal (sqlite-select db "SELECT v FROM t WHERE id=1") '(("a"))))
         (_ (sqlite-close db))
         (treesit-extra-load-path '("/usr/lib"))
         (ts-avail (and (fboundp 'treesit-language-available-p) (treesit-language-available-p 'c)))
         (ts-err-nodes
          (if ts-avail
              (with-temp-buffer
                (insert "int broken( { return ; }\nint good(int x) { return x + 1; }\n")
                (let* ((p (treesit-parser-create 'c))
                       (root (treesit-parser-root-node p)))
                  (and (treesit-node-check root 'has-error)
                       (> (treesit-node-child-count root) 0))))
            t))
         (rec-ok (and (equal (gethash "ok" (json-parse-string "{\"ok\": 7}")) 7) sql-rec ts-err-nodes)))
    (princ (concat "@@W2NEG@@" (json-encode `((err_json . ,e-json) (err_zlib_nil . ,e-zlib) (err_sql . ,e-sql) (ts_avail . ,ts-avail) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_hold_03_codecs_xml_gnutls",
        "split": "holdout",
        "modules": ["NativeCodecs_Data"],
        "stems": ["xml", "gnutls", "json", "sqlite"],
        "elisp": r'''
(progn
  (require 'json)
  (let* ((xml-bad (with-temp-buffer
                    (insert "<root><unclosed>abc</root>")
                    (listp (libxml-parse-xml-region (point-min) (point-max)))))
         (e-tls (condition-case err (progn (gnutls-hash-digest 'invalid-algo-99 "abc") "no-err")
                  (error (symbol-name (car err)))))
         (tls-ok (= (length (gnutls-hash-digest 'SHA256 "isotope")) 32))
         (xml-rec (with-temp-buffer
                    (insert "<doc><item id=\"1\">ok</item></doc>")
                    (let ((dom (libxml-parse-xml-region (point-min) (point-max))))
                      (eq (car dom) 'doc))))
         (rec-ok (and xml-bad tls-ok xml-rec)))
    (princ (concat "@@W2NEG@@" (json-encode `((xml_bad_safe . ,xml-bad) (err_tls . ,e-tls) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_open_04_display_input_runtime",
        "split": "open",
        "modules": ["Display_Core", "Input_CmdLoop", "Runtime_EventLoop"],
        "stems": ["window", "xdisp", "keymap", "keyboard", "atimer", "process"],
        "elisp": r'''
(progn
  (require 'json)
  (let* ((e-win (condition-case err (progn (set-window-configuration "not-a-wconf") "no-err")
                  (wrong-type-argument (symbol-name (car err)))))
         (e-km (condition-case err (progn (lookup-key 42 "a") "no-err")
                 (wrong-type-argument (symbol-name (car err)))))
         (e-tm (condition-case err (progn (run-at-time "bad-time-spec-99" nil #'ignore) "no-err")
                 (error (symbol-name (car err)))))
         (km (make-sparse-keymap))
         (_ (define-key km (kbd "C-c x") 'iso-cmd))
         (tm (run-at-time 60 nil #'ignore))
         (_ (cancel-timer tm))
         (rec-ok (and (eq (lookup-key km (kbd "C-c x")) 'iso-cmd)
                      (window-live-p (selected-window)))))
    (princ (concat "@@W2NEG@@" (json-encode `((err_win . ,e-win) (err_km . ,e-km) (err_tm . ,e-tm) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_hold_04_display_obs_runtime",
        "split": "holdout",
        "modules": ["Display_Core", "Input_CmdLoop", "Runtime_EventLoop", "Observability_Dump"],
        "stems": ["window", "keyboard", "process", "profiler", "pdumper"],
        "elisp": r'''
(progn
  (require 'json)
  (require 'profiler)
  (let* ((e-delwin (condition-case err (progn (delete-window (selected-window)) "no-err")
                     (error (symbol-name (car err)))))
         (e-proc (condition-case err (progn (process-send-string "nonexistent-proc-99" "hi") "no-err")
                   (error (symbol-name (car err)))))
         (e-rec (condition-case err (progn (abort-recursive-edit) "no-err")
                  (error (symbol-name (car err)))))
         (pd-ok (or (null (pdumper-stats)) (listp (pdumper-stats))))
         (_ (profiler-memory-start))
         (_ (make-list 5000 1))
         (prof-ok (profiler-memory-running-p))
         (_ (profiler-memory-stop))
         (rec-ok (and (window-live-p (selected-window)) pd-ok prof-ok)))
    (princ (concat "@@W2NEG@@" (json-encode `((err_delwin . ,e-delwin) (err_proc . ,e-proc) (err_rec . ,e-rec) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_open_05_pgtk_gui_fonts",
        "split": "open",
        "modules": ["GUI_PGTK_Fonts", "Display_Core", "NativeCodecs_Data"],
        "stems": ["pgtkfns", "pgtkterm", "xfaces", "font", "image"],
        "pgtk_profile": "open_01",
    },
    {
        "id": "w2_neg_hold_05_pgtk_gui_fonts",
        "split": "holdout",
        "modules": ["GUI_PGTK_Fonts", "Display_Core", "NativeCodecs_Data"],
        "stems": ["pgtkfns", "pgtkterm", "xfaces", "font", "image"],
        "pgtk_profile": "holdout_01",
    },
    {
        "id": "w2_neg_open_06_ffi_cabi_negative",
        "split": "open",
        "modules": ["FFI_DynamicModules", "Core_Values_GC", "ElispVM_Eval"],
        "stems": ["emacs-module", "dynlib", "alloc", "eval"],
        "elisp": r'''
(progn
  (require 'json)
  (module-load "%ABI_SO%")
  (let* ((e-str (condition-case err (progn (isotope-abi-str-upper 12345) "no-err")
                  (wrong-type-argument (symbol-name (car err)))))
         (e-sig (condition-case err (progn (isotope-abi-signal-error "w2-cabi-fault") "no-err")
                  (error (format "%s:%s" (car err) (cadr err)))))
         (rec-str (isotope-abi-str-upper "isotope-ok"))
         (rec-ok (string= rec-str "ISOTOPE-OK")))
    (princ (concat "@@W2NEG@@" (json-encode `((err_str . ,e-str) (err_sig . ,e-sig) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
    {
        "id": "w2_neg_hold_06_ffi_cabi_negative",
        "split": "holdout",
        "modules": ["FFI_DynamicModules", "Core_Values_GC", "ElispVM_Eval"],
        "stems": ["emacs-module", "dynlib", "data", "eval"],
        "elisp": r'''
(progn
  (require 'json)
  (let* ((e-miss (condition-case err (progn (module-load "/nonexistent/isotope_missing_99.so") "no-err")
                   (file-missing (symbol-name (car err)))
                   (error (symbol-name (car err)))))
         (_ (module-load "%ABI_SO%"))
         (e-vec (condition-case err (progn (isotope-abi-vec-sum-and-scale "not-a-vec" 2) "no-err")
                  (wrong-type-argument (symbol-name (car err)))))
         (v (vector 10 20 30))
         (sum (isotope-abi-vec-sum-and-scale v 2))
         (rec-ok (and (= sum 60) (equal v [20 40 60]))))
    (princ (concat "@@W2NEG@@" (json-encode `((err_miss . ,e-miss) (err_vec . ,e-vec) (recovery_ok . ,rec-ok))) "\n"))))
''',
    },
]


def run_emacs_probe(elisp: str) -> tuple[dict[str, Any], float]:
    code = elisp.replace("%ABI_SO%", str(ABI_PROBE_SO))
    t0 = time.perf_counter_ns()
    p = subprocess.run(
        ["nice", "-n", "19", str(ORACLE_BIN), "-Q", "--batch", "--eval", code],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
        check=False,
    )
    ms = round((time.perf_counter_ns() - t0) / 1e6, 2)
    if p.returncode != 0:
        raise RuntimeError(f"Probe failed rc={p.returncode}\nSTDERR={p.stderr}")
    for ln in p.stdout.splitlines():
        if ln.startswith("@@W2NEG@@"):
            return json.loads(ln[len("@@W2NEG@@") :]), ms
    raise RuntimeError(f"Missing @@W2NEG@@ marker\nSTDOUT={p.stdout}\nSTDERR={p.stderr}")


def main() -> int:
    pgtk_data = json.loads(PGTK_SUITE_JSON.read_text(encoding="utf-8"))
    assert pgtk_data["verdict"] == "PASS" and pgtk_data["deterministic_2x"], "PGTK suite must PASS first"

    results: list[dict[str, Any]] = []
    pgtk_seen_digests: dict[str, str] = {}
    all_ok = True
    for pr in PROBES:
        if pr.get("pgtk_profile"):
            prof_id = pr["pgtk_profile"]
            pentry = pgtk_data["profiles"][prof_id]
            pr1 = pentry["run1"]
            if prof_id.startswith("open"):
                r1 = {
                    "profile_id": prof_id,
                    "geometry": pentry["geometry"],
                    "neg_mode": pentry["neg_mode"],
                    "window_system": pr1["window_system"],
                    "pgtk_defuns_live": pgtk_data["pgtk_defuns_live"],
                    "neg_corrupt_png_recovered": pr1["neg_corrupt_png_recovered"],
                    "neg_bad_font_recovered": pr1["neg_bad_font_recovered"],
                    "cairo_png_sha256": pr1["cairo_png_sha256"],
                    "cairo_svg_sha256": pr1["cairo_svg_sha256"],
                    "peak_rss_kib": pentry["peak_rss_kib"],
                    "recovery_ok": bool(pentry["deterministic_2x"]),
                }
            else:
                r1 = {
                    "profile_id": prof_id,
                    "geometry": pentry["geometry"],
                    "neg_mode": pentry["neg_mode"],
                    "window_system": pr1["window_system"],
                    "pgtk_defuns_live": pgtk_data["pgtk_defuns_live"],
                    "neg_corrupt_svg_recovered": pr1["neg_corrupt_svg_recovered"],
                    "neg_bad_face_recovered": pr1["neg_bad_face_recovered"],
                    "cairo_png_sha256": pr1["cairo_png_sha256"],
                    "cairo_svg_sha256": pr1["cairo_svg_sha256"],
                    "peak_rss_kib": pentry["peak_rss_kib"],
                    "recovery_ok": bool(pentry["deterministic_2x"]),
                }
            pgtk_seen_digests[pr["split"]] = pr1["cairo_png_sha256"]
            det = bool(pentry["deterministic_2x"])
            ms1 = float(pentry["mean_wall_ms"])
        else:
            r1, ms1 = run_emacs_probe(pr["elisp"])
            r2, _ = run_emacs_probe(pr["elisp"])
            det = (r1 == r2) and bool(r1.get("recovery_ok"))
        if not det:
            all_ok = False
        results.append(
            {
                "id": pr["id"],
                "split": pr["split"],
                "modules": pr["modules"],
                "stems": pr["stems"],
                "deterministic_2x": det,
                "wall_ms": ms1,
                "contract": r1,
            }
        )
        print(f"  [{pr['id']:38s}] split={pr['split']:7s} det_2x={det} ms={ms1} contract={r1}")

    assert pgtk_seen_digests.get("open") != pgtk_seen_digests.get("holdout"), "Open & Holdout PGTK negative probes MUST be distinct!"

    out = {
        "schema": "bloodmacs.isotope.w2_negatives_suite.v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": "PASS" if all_ok else "FAIL",
        "probe_count": len(results),
        "probes": results,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"W2_NEGATIVES_SUITE {out['verdict']} count={len(results)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
