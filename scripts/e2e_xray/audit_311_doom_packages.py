#!/usr/bin/env python3
"""Contour A: Hang-proof load & dependency graph audit across all 311 installed Doom Emacs 32 packages."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
BUILD_DIR = Path("/home/veschin/.config/emacs/.local/straight/build-32.0.50")
OUT_PATH = REPO_ROOT / "e2e_xray_out" / "doom_311_audit.yaml"

BATCH_EL = r"""
(require 'json)
(require 'cl-lib)

(defvar audit-build-dir "/home/veschin/.config/emacs/.local/straight/build-32.0.50")
(defvar audit-dep-edges (make-hash-table :test 'equal))
(defvar audit-req-stack nil)

(dolist (d (directory-files audit-build-dir t "^[^.]"))
  (when (file-directory-p d)
    (add-to-list 'load-path d)))

;; Prevent interactive prompts or auto-compiling native modules on load
(setq noninteractive t
      vterm-always-compile-module nil
      exec-path-from-shell-check-startup-files nil)
(fset 'y-or-n-p (lambda (&rest _) nil))
(fset 'yes-or-no-p (lambda (&rest _) nil))

(advice-add 'require :around
            (lambda (orig feat &rest args)
              (let* ((parent (or (car audit-req-stack) "ROOT"))
                     (fname (if (symbolp feat) (symbol-name feat) (format "%S" feat)))
                     (already (featurep feat)))
                (unless already
                  (let ((cur (gethash parent audit-dep-edges)))
                    (unless (member fname cur)
                      (puthash parent (cons fname cur) audit-dep-edges))))
                (let ((audit-req-stack (cons fname audit-req-stack)))
                  (apply orig feat args)))))

(let* ((pkg-list (json-parse-string (getenv "AUDIT_PKGS_JSON") :array-type 'list))
       (results nil))
  (dolist (pkg pkg-list)
    (let* ((d (expand-file-name pkg audit-build-dir))
           (el-files (sort (cl-remove-if
                            (lambda (f) (or (string-match-p "-autoloads\\.el$" f)
                                            (string-match-p "-pkg\\.el$" f)
                                            (string-match-p "-tests?\\.el$" f)))
                            (directory-files d nil "\\.el$"))
                           #'string<))
           (cand-feat (cond
                       ((member (concat pkg ".el") el-files) pkg)
                       ((member (concat pkg "-mode.el") el-files) (concat pkg "-mode"))
                       (el-files (file-name-sans-extension (car el-files)))
                       (t nil)))
           (t0 (float-time))
           (status "NO_EL")
           (err-msg ""))
      (when cand-feat
        (let ((sym (intern cand-feat))
              (inhibit-message t))
          (condition-case err
              (with-timeout (3 (setq status "TIMEOUT" err-msg "load exceeded 3s"))
                (require sym)
                (setq status "OK"))
            (error
             (setq status "ERR"
                   err-msg (truncate-string-to-width (error-message-string err) 140))))))
      (let ((dt-ms (/ (round (* 100000.0 (- (float-time) t0))) 100.0)))
        (push (list (cons 'pkg pkg)
                    (cons 'entry (or cand-feat ""))
                    (cons 'el_count (length el-files))
                    (cons 'status status)
                    (cons 'load_ms dt-ms)
                    (cons 'error err-msg))
              results))))
  (let ((edges-alist nil))
    (maphash (lambda (k v) (push (cons k (nreverse v)) edges-alist)) audit-dep-edges)
    (princ (concat "@@BATCH@@"
                   (json-encode
                    (list (cons 'packages (nreverse results))
                          (cons 'dep_graph edges-alist)))
                   "\n"))))
"""


def run_batch(el_path: str, pkgs: list[str], timeout_s: float = 25.0) -> tuple[list[dict], dict]:
    env = os.environ.copy()
    env["LC_ALL"] = "C.UTF-8"
    env["AUDIT_PKGS_JSON"] = json.dumps(pkgs)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    try:
        proc = subprocess.run(
            [str(ORACLE_BIN), "-Q", "--batch", "-l", el_path],
            cwd=str(REPO_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        for line in proc.stdout.splitlines():
            if line.startswith("@@BATCH@@"):
                d = json.loads(line[len("@@BATCH@@"):])
                return d["packages"], d["dep_graph"]
    except subprocess.TimeoutExpired:
        pass
    # Fallback: isolate per-package with 4s hard timeout
    if len(pkgs) == 1:
        return [{
            "pkg": pkgs[0], "entry": pkgs[0], "el_count": 0,
            "status": "HANG_TIMEOUT", "load_ms": timeout_s * 1000.0, "error": "process hung > 4s"
        }], {}
    out_pkgs, out_dep = [], {}
    for p in pkgs:
        rp, rd = run_batch(el_path, [p], timeout_s=4.0)
        out_pkgs.extend(rp)
        for k, v in rd.items():
            out_dep.setdefault(k, [])
            for x in v:
                if x not in out_dep[k]:
                    out_dep[k].append(x)
    return out_pkgs, out_dep


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    all_pkgs = sorted(p.name for p in BUILD_DIR.iterdir() if p.is_dir())
    with tempfile.NamedTemporaryFile("w", suffix=".el", delete=False) as tf:
        tf.write(BATCH_EL)
        el_path = tf.name

    t0 = time.monotonic()
    all_results = []
    merged_dep: dict[str, list[str]] = {}
    try:
        chunk_size = 20
        for i in range(0, len(all_pkgs), chunk_size):
            chunk = all_pkgs[i:i + chunk_size]
            rp, rd = run_batch(el_path, chunk, timeout_s=25.0)
            all_results.extend(rp)
            for k, v in rd.items():
                merged_dep.setdefault(k, [])
                for x in v:
                    if x not in merged_dep[k]:
                        merged_dep[k].append(x)
            print(f"[audit_311] {min(i + chunk_size, len(all_pkgs))}/{len(all_pkgs)} done", flush=True)
    finally:
        Path(el_path).unlink(missing_ok=True)

    wall_ms = round((time.monotonic() - t0) * 1000.0, 2)
    ok = [p for p in all_results if p["status"] == "OK"]
    err = [p for p in all_results if p["status"] == "ERR"]
    to = [p for p in all_results if "TIMEOUT" in p["status"]]
    no_el = [p for p in all_results if p["status"] == "NO_EL"]
    slowest = sorted(ok, key=lambda x: -x["load_ms"])[:15]

    summary = {
        "audit_wall_ms": wall_ms,
        "total_packages": len(all_results),
        "loaded_ok": len(ok),
        "load_errors_in_batch": len(err),
        "timeouts": len(to),
        "no_el_assets_only": len(no_el),
        "dep_graph_nodes": len(merged_dep),
        "dep_graph_edges": sum(len(v) for v in merged_dep.values()),
        "top_15_slowest_loads": slowest,
        "timeouts_list": to,
        "batch_load_errors_sample": err[:25],
        "packages": all_results,
        "dep_graph": merged_dep,
    }
    OUT_PATH.write_text(yaml.safe_dump(summary, sort_keys=False, allow_unicode=True))
    print(
        f"[audit_311] DONE total={len(all_results)} ok={len(ok)} err={len(err)} timeout={len(to)} "
        f"no_el={len(no_el)} dep_edges={summary['dep_graph_edges']} wall={wall_ms}ms"
    )


if __name__ == "__main__":
    main()
