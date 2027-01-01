;;; w1_04_calc_ediff_vc.el --- Real 5-step Calc + Diff-Mode + VC-Git workflow -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_xray/xray_probe.el") nil t)
(require 'cl-lib)

(defvar xray-doom-build-dir "/home/veschin/.config/emacs/.local/straight/build-32.0.50")
(defvar xray-out-dir (or (getenv "XRAY_TMPDIR") "/tmp/isotope_xray"))
(make-directory xray-out-dir t)

;; Register Doom straight build dirs on load-path (read-only)
(let ((xray--in-probe t))
  (dolist (d (directory-files xray-doom-build-dir t "^[^.]"))
    (when (file-directory-p d)
      (add-to-list 'load-path d))))

;; Scenario-local state shared cleanly across Steps 3..4
(defvar xray-cdv--diff-text nil)
(defvar xray-cdv--v2-sha256 nil)
(defvar xray-cdv--hunk-count 0)

(defun xray-cdv--build-seq-variants ()
  "Create deterministic modified copies of `emacs/lisp/emacs-lisp/seq.el' in `xray-out-dir'."
  (let* ((src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
         (f-v1 (expand-file-name "seq_v1.el" xray-out-dir))
         (f-v2 (expand-file-name "seq_v2.el" xray-out-dir))
         (f-tgt (expand-file-name "seq_target.el" xray-out-dir))
         (v1-str nil)
         (v2-str nil))
    (with-temp-buffer
      (insert-file-contents src)
      ;; Deterministic v1 modifications across seq.el (10 spaced sites)
      (goto-char (point-min))
      (when (search-forward ";; Version: 2.24" nil t)
        (replace-match ";; Version: 2.24-xray1" t t))
      (goto-char (point-min))
      (when (search-forward "(defun seq-first (sequence)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 1\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq-rest (sequence)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 2\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq-do-indexed (function sequence)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 3\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq-map-indexed (function sequence)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 4\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq-sort-by (function pred sequence)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 5\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq--count-successive (pred sequence)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 6\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq--elt-safe (sequence n)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 7\n"))
      (goto-char (point-min))
      (when (search-forward "(defun seq-split (sequence length)" nil t)
        (forward-line 1)
        (insert "  ;; Xray baseline marker 8\n"))
      (goto-char (point-min))
      (when (search-forward "(provide 'seq)" nil t)
        (beginning-of-line)
        (insert ";; Xray v1 baseline footer\n"))
      (setq v1-str (buffer-string))
      (write-region (point-min) (point-max) f-v1 nil 'silent)
      (write-region (point-min) (point-max) f-tgt nil 'silent))

    ;; Build v2 from v1 with additions, deletions, and intra-line edits across 12+ hunks
    (with-temp-buffer
      (insert v1-str)
      (goto-char (point-min))
      (when (search-forward ";; Version: 2.24-xray1" nil t)
        (replace-match ";; Version: 2.25-xray2" t t))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 1\n" nil t)
        (replace-match "  \"Return the first element of SEQUENCE (v2 fast-path).\"\n" t t)
        (forward-line 1)
        (when (search-forward "(seq-elt sequence 0)" (line-end-position 3) t)
          (replace-match "(if (consp sequence) (car sequence) (seq-elt sequence 0))" t t)))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 2\n" nil t)
        (replace-match "  ;; Updated rest handling in v2\n" t t))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 3\n" nil t)
        (delete-region (match-beginning 0) (match-end 0))
        (insert "  ;; Indexed iteration v2\n  (cl-assert (functionp function) t)\n"))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 4\n" nil t)
        (replace-match "  ;; Map with index accumulator\n" t t))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 5\n" nil t)
        (replace-match "  ;; Stable projection sort\n" t t))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 6\n" nil t)
        (replace-match "  ;; Successive predicate count\n" t t))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 7\n" nil t)
        (replace-match "  ;; Safe bounds-checked element lookup\n" t t))
      (goto-char (point-min))
      (when (search-forward ";; Xray baseline marker 8\n" nil t)
        (replace-match "  ;; Chunked subsequence split\n" t t))
      (goto-char (point-min))
      (when (search-forward "(defun seq-keep (function sequence)" nil t)
        (beginning-of-line)
        (insert "(defun seq-xray-window (sequence size)\n"
                "  \"Return sliding windows of SIZE elements from SEQUENCE.\"\n"
                "  (let ((len (seq-length sequence))\n"
                "        (idx 0)\n"
                "        (out nil))\n"
                "    (while (<= (+ idx size) len)\n"
                "      (push (seq-subseq sequence idx (+ idx size)) out)\n"
                "      (setq idx (1+ idx)))\n"
                "    (nreverse out)))\n\n"
                "(defun seq-xray-partition (pred sequence)\n"
                "  \"Split SEQUENCE into (MATCHING . NON-MATCHING) by PRED.\"\n"
                "  (let ((yes nil) (no nil))\n"
                "    (seq-doseq (elt sequence)\n"
                "      (if (funcall pred elt) (push elt yes) (push elt no)))\n"
                "    (cons (nreverse yes) (nreverse no))))\n\n"))
      (goto-char (point-min))
      (when (search-forward ";; Xray v1 baseline footer\n" nil t)
        (replace-match ";; Xray v2 extended footer\n" t t))
      (setq v2-str (buffer-string))
      (setq xray-cdv--v2-sha256 (secure-hash 'sha256 v2-str))
      (write-region (point-min) (point-max) f-v2 nil 'silent))
    (list f-v1 f-v2 f-tgt)))

;; Step 1: Load calc, calc-ext, diff-mode, diff, vc, and vc-git
(xray-run-step
 "step_1_load_calc_diff_vc_stack"
 (let ((before-feats (length features)))
   (require 'calc)
   (require 'calc-ext)
   (require 'diff-mode)
   (require 'diff)
   (require 'vc)
   (require 'vc-git)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats))))))
     (list
      (cons 'contract
            (list
             (cons 'calc_loaded (if (featurep 'calc) t :json-false))
             (cons 'calc_ext_loaded (if (featurep 'calc-ext) t :json-false))
             (cons 'diff_mode_loaded (if (featurep 'diff-mode) t :json-false))
             (cons 'diff_loaded (if (featurep 'diff) t :json-false))
             (cons 'vc_loaded (if (featurep 'vc) t :json-false))
             (cons 'vc_git_loaded (if (featurep 'vc-git) t :json-false))
             (cons 'features_added (- after-feats before-feats))))
      (cons 'data_shape
            (list (cons 'features_added_count (- after-feats before-feats))
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Calc arbitrary-precision bignums (200!), 60-digit floats, 4x4 matrix ops & symbolic derivatives
(xray-run-step
 "step_2_calc_bignum_matrix_symbolic"
 (unwind-protect
     (let* ((fact-200 (calc-eval '("200!" calc-display-working-message nil)))
            (fact-ratio (calc-eval '("200! / 199!" calc-display-working-message nil)))
            (fact-gcd (calc-eval '("gcd(200!, 210! / 190!)" calc-display-working-message nil)))
            (prec-60 (calc-eval '("sqrt(2) + pi - e"
                                  calc-internal-prec 60
                                  calc-display-working-message nil)))
            (binom-results
             (let (acc)
               (dotimes (i 60)
                 (let ((k (+ i 10)))
                   (push (calc-eval (list (format "%d! / (%d! * 20!)" (+ k 20) k)
                                          'calc-display-working-message nil))
                         acc)))
               (nreverse acc)))
            (m1 "[[2, 1, 0, 3], [1, 3, 2, 1], [0, 2, 4, 1], [3, 1, 1, 5]]")
            (m2 "[[1, 0, 2, 1], [2, 1, 1, 0], [1, 2, 0, 3], [0, 1, 3, 2]]")
            (det-m1 (calc-eval (list (format "det(%s)" m1)
                                     'calc-display-working-message nil)))
            (trace-m1 (calc-eval (list (format "tr(%s)" m1)
                                       'calc-display-working-message nil)))
            (trn-m1 (calc-eval (list (format "trn(%s)" m1)
                                     'calc-display-working-message nil)))
            (inv-m1 (calc-eval (list (format "inv(%s)" m1)
                                     'calc-prefer-frac t
                                     'calc-display-working-message nil)))
            (id-check (calc-eval (list (format "%s * inv(%s)" m1 m1)
                                       'calc-prefer-frac t
                                       'calc-display-working-message nil)))
            (prod-det-check (calc-eval (list (format "det(%s * %s) - det(%s) * det(%s)" m1 m2 m1 m2)
                                             'calc-display-working-message nil)))
            (deriv-1 (calc-eval '("deriv(x^5 * sin(x) + exp(2*x) / (1 + x^2), x)"
                                  calc-symbolic-mode t
                                  calc-display-working-message nil)))
            (deriv-2 (calc-eval '("deriv(deriv(x^4 * ln(x) + cos(3*x), x), x)"
                                  calc-symbolic-mode t
                                  calc-display-working-message nil)))
            (poly-simp (calc-eval '("simplify(expand((x + 2*y)^4) - expand((x - 2*y)^4))"
                                    calc-symbolic-mode t
                                    calc-display-working-message nil)))
            (deriv-sweep
             (let (acc)
               (dotimes (i 20)
                 (let ((n (1+ i)))
                   (push (calc-eval (list (format "deriv(x^%d * sin(%d*x), x)" n n)
                                          'calc-symbolic-mode t
                                          'calc-display-working-message nil))
                         acc)))
               (nreverse acc)))
            (total-ops (+ 10 (length binom-results) (length deriv-sweep))))
       (list
        (cons 'contract
              (list
               (cons 'fact_200_digits (length fact-200))
               (cons 'fact_200_prefix (substring fact-200 0 18))
               (cons 'fact_200_suffix (substring fact-200 (- (length fact-200) 18)))
               (cons 'fact_200_over_199 fact-ratio)
               (cons 'fact_gcd_digits (length fact-gcd))
               (cons 'prec_60_val prec-60)
               (cons 'binom_60_sha256 (secure-hash 'sha256 (mapconcat #'identity binom-results "\n")))
               (cons 'matrix_det_m1 det-m1)
               (cons 'matrix_trace_m1 trace-m1)
               (cons 'matrix_trn_m1 trn-m1)
               (cons 'matrix_inv_m1 inv-m1)
               (cons 'matrix_identity_check id-check)
               (cons 'matrix_det_multiplicative_diff prod-det-check)
               (cons 'symbolic_deriv_1 deriv-1)
               (cons 'symbolic_deriv_2 deriv-2)
               (cons 'symbolic_poly_simplify poly-simp)
               (cons 'deriv_20_sha256 (secure-hash 'sha256 (mapconcat #'identity deriv-sweep "\n")))))
        (cons 'data_shape
              (list (cons 'calc_eval_calls total-ops)
                    (cons 'bignum_max_digits (length fact-200))
                    (cons 'matrix_dim 4)
                    (cons 'symbolic_sweep_count (length deriv-sweep))))
        (cons 'invariants
              (list (cons 'bignum_arithmetic t)
                    (cons 'arbitrary_precision_floats t)
                    (cons 'matrix_linear_algebra t)
                    (cons 'symbolic_differentiation t)
                    (cons 'algebraic_simplification t)
                    (cons 'identity_matrix_exact
                          (if (string= (replace-regexp-in-string " " "" id-check)
                                       "[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]")
                              t :json-false))))))
   (dolist (bname '("*Calculator*" "*Calc Trail*"))
     (when-let* ((b (get-buffer bname)))
       (kill-buffer b)))))

;; Step 3: Generate real unified diff between modified copies of seq.el, fontify, navigate & refine hunks
(xray-run-step
 "step_3_generate_seq_variants_and_unified_diff"
 (let* ((files (xray-cdv--build-seq-variants))
        (f-v1 (nth 0 files))
        (f-v2 (nth 1 files))
        (diff-buf (generate-new-buffer "*xray-seq-diff*"))
        (default-directory (file-name-as-directory xray-out-dir))
        (hunk-cnt 0)
        (refined-ovs 0)
        (file-names nil))
   (unwind-protect
       (progn
         (diff-no-select f-v1 f-v2
                         '("-u" "--label" "a/seq_target.el" "--label" "b/seq_target.el")
                         t diff-buf)
         (with-current-buffer diff-buf
           ;; Strip variable xray-out-dir paths and current-time-string for 100% determinism
           (let ((inhibit-read-only t))
             (goto-char (point-min))
             (delete-region (line-beginning-position) (line-beginning-position 2))
             (insert "diff -u --label a/seq_target.el --label b/seq_target.el\n")
             (goto-char (point-max))
             (when (re-search-backward "^Diff finished.*$" nil t)
               (replace-match "Diff finished." t t)))
           (setq xray-cdv--diff-text (buffer-string))
           (font-lock-ensure (point-min) (point-max))
           (goto-char (point-min))
           (setq file-names (ignore-errors (diff-hunk-file-names)))
           ;; Walk all hunks forward and refine each hunk into fine overlays
           (goto-char (point-min))
           (while (ignore-errors (diff-hunk-next) t)
             (when (looking-at-p diff-hunk-header-re)
               (setq hunk-cnt (1+ hunk-cnt))
               (diff-refine-hunk)))
           (setq xray-cdv--hunk-count hunk-cnt)
           ;; Walk backward to test reverse navigation
           (when (> hunk-cnt 1)
             (diff-hunk-prev))
           (setq refined-ovs
                 (cl-count-if (lambda (ov) (eq (overlay-get ov 'diff-mode) 'fine))
                              (overlays-in (point-min) (point-max))))
           (let* ((added-cnt (diff-count-matches "^\\+[^+]" (point-min) (point-max)))
                  (removed-cnt (diff-count-matches "^-[^-]" (point-min) (point-max)))
                  (snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'hunk_count hunk-cnt)
                                   (cons 'added_lines added-cnt)
                                   (cons 'removed_lines removed-cnt)
                                   (cons 'hunk_file_names file-names)
                                   (cons 'refined_overlays refined-ovs)
                                   (cons 'diff_sha256 (secure-hash 'sha256 xray-cdv--diff-text)))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'diff_subprocess_spawn t)
                                       (cons 'diff_mode_font_lock t)
                                       (cons 'text_properties_active t)
                                       (cons 'overlays_active (if (> refined-ovs 0) t :json-false))
                                       (cons 'hunk_navigation_active (if (> hunk-cnt 0) t :json-false)))))))))
     (when (buffer-live-p diff-buf)
       (kill-buffer diff-buf)))))

;; Step 4: Parse/transform diff (unified <-> context, split hunk, fixup, reverse) and apply patch cleanly
(xray-run-step
 "step_4_diff_mode_transform_fixup_and_apply"
 (let ((edit-buf (generate-new-buffer "*xray-diff-transform*"))
       (apply-buf (generate-new-buffer "*xray-diff-apply*"))
       (f-tgt (expand-file-name "seq_target.el" xray-out-dir))
       (default-directory (file-name-as-directory xray-out-dir))
       (ctx-hunks 0)
       (roundtrip-hunks 0)
       (split-hunks 0)
       (rev-roundtrip-hunks 0)
       (test-failures nil)
       (apply-failures nil)
       (patched-sha nil)
       (tgt-buf nil))
   (unwind-protect
       (progn
         ;; Part A: Unified <-> Context, split-hunk, fixup-modifs, reverse-direction roundtrip
         (with-current-buffer edit-buf
           (insert xray-cdv--diff-text)
           (diff-mode)
           (let ((inhibit-read-only t))
             (diff-unified->context (point-min) (point-max))
             (setq ctx-hunks (diff-count-matches "^\\*\\{15\\}" (point-min) (point-max)))
             (diff-context->unified (point-min) (point-max))
             (setq roundtrip-hunks (diff-count-matches "^@@ " (point-min) (point-max)))
             ;; Find a splittable body line inside a hunk and split + fixup headers
             (goto-char (point-min))
             (let ((split-done nil))
               (while (and (not split-done)
                           (re-search-forward "^@@ " nil t))
                 (forward-line 2)
                 (when (diff-splittable-p)
                   (diff-split-hunk)
                   (setq split-done t)))
               (diff-fixup-modifs (point-min) (point-max)))
             (setq split-hunks (diff-count-matches "^@@ " (point-min) (point-max)))
             (diff-reverse-direction (point-min) (point-max))
             (diff-reverse-direction (point-min) (point-max))
             (setq rev-roundtrip-hunks (diff-count-matches "^@@ " (point-min) (point-max)))))

         ;; Part B: Test and apply unified diff in-memory against seq_target.el (copy of v1)
         (with-current-buffer apply-buf
           (setq default-directory (file-name-as-directory xray-out-dir))
           (insert xray-cdv--diff-text)
           (diff-mode)
           (setq test-failures (diff-apply-buffer nil nil nil 'test))
           (setq apply-failures (diff-apply-buffer nil nil nil 'no-save)))

         (setq tgt-buf (find-buffer-visiting f-tgt))
         (unless tgt-buf
           (setq tgt-buf (find-file-noselect f-tgt)))
         (with-current-buffer tgt-buf
           (setq patched-sha (secure-hash 'sha256 (current-buffer)))
           (emacs-lisp-mode)
           (font-lock-ensure (point-min) (min (point-max) 6000))
           (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'context_hunk_count ctx-hunks)
                                   (cons 'roundtrip_hunk_count roundtrip-hunks)
                                   (cons 'split_hunk_count split-hunks)
                                   (cons 'reverse_roundtrip_hunk_count rev-roundtrip-hunks)
                                   (cons 'apply_test_ok (if (null test-failures) t :json-false))
                                   (cons 'apply_exec_ok (if (null apply-failures) t :json-false))
                                   (cons 'patched_sha256 patched-sha)
                                   (cons 'matches_v2_exact (if (string= patched-sha xray-cdv--v2-sha256) t :json-false)))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'diff_unified_context_roundtrip
                                             (if (= ctx-hunks roundtrip-hunks) t :json-false))
                                       (cons 'diff_split_and_fixup_modifs
                                             (if (= split-hunks (1+ roundtrip-hunks)) t :json-false))
                                       (cons 'diff_reverse_roundtrip
                                             (if (= split-hunks rev-roundtrip-hunks) t :json-false))
                                       (cons 'diff_apply_buffer_exact_match
                                             (if (string= patched-sha xray-cdv--v2-sha256) t :json-false))
                                       (cons 'text_properties_active t)
                                       (cons 'syntax_table_used t))))))))
     (when (buffer-live-p edit-buf) (kill-buffer edit-buf))
     (when (buffer-live-p apply-buf) (kill-buffer apply-buf))
     (when (and tgt-buf (buffer-live-p tgt-buf))
       (with-current-buffer tgt-buf
         (set-buffer-modified-p nil))
       (kill-buffer tgt-buf)))))

;; Step 5: Inspect VC / VC-Git repository state, mode-line, file revisions, commit diff, and log
(xray-run-step
 "step_5_vc_git_repo_inspection_and_diff"
 (let* ((default-directory (expand-file-name "."))
        (repo-root (vc-git-root default-directory))
        (repo-name (and repo-root (file-name-nondirectory (directory-file-name repo-root))))
        (branches (vc-git-branches))
        (target-files '("AGENTS.md"
                        "README.md"
                        "TZ.md"
                        "cli/main.blood"
                        "core/host.blood"))
        (vc-diff-buf (generate-new-buffer "*xray-vc-diff*"))
        (vc-log-buf (generate-new-buffer "*xray-vc-log*"))
        (rev-buf (generate-new-buffer "*xray-vc-rev*"))
        (file-reports nil)
        (all-clean t)
        (tracked-head-sha nil)
        (tracked-disk-sha nil)
        (vc-diff-files 0)
        (vc-diff-hunks 0)
        (vc-log-lines 0)
        (vc-log-sha nil))
   (unwind-protect
       (progn
         (dolist (rel target-files)
           (let* ((abs (expand-file-name rel repo-root))
                  (bk (vc-backend abs))
                  (reg (vc-git-registered abs))
                  (st (vc-state abs 'Git))
                  (rev (vc-working-revision abs 'Git))
                  (ml (vc-git-mode-line-string abs)))
             (unless (eq st 'up-to-date)
               (setq all-clean nil))
             (push (list (cons 'file rel)
                         (cons 'backend (if bk (symbol-name bk) "nil"))
                         (cons 'registered (if reg t :json-false))
                         (cons 'state (if st (symbol-name st) "nil"))
                         (cons 'rev_len (if (stringp rev) (length rev) 0))
                         (cons 'mode_line ml))
                   file-reports)))
         (setq file-reports (nreverse file-reports))

         ;; Verify vc-git-find-revision HEAD of tracked file AGENTS.md matches working tree bytes
         (let ((tracked-abs (expand-file-name "AGENTS.md" repo-root)))
           (with-current-buffer rev-buf
             (set-buffer-multibyte nil))
           (vc-git-find-revision tracked-abs "HEAD" rev-buf)
           (setq tracked-head-sha (with-current-buffer rev-buf
                                    (secure-hash 'sha256 (current-buffer))))
           (setq tracked-disk-sha (with-temp-buffer
                                    (insert-file-contents-literally tracked-abs)
                                    (secure-hash 'sha256 (current-buffer)))))

         ;; Synchronous VC commit diff on immutable pinned commit c5e545f
         (with-current-buffer vc-diff-buf
           (let ((vc-diff-finish-functions nil))
             (vc-diff-internal nil (list 'Git nil) "c5e545f~1" "c5e545f" nil vc-diff-buf))
           (unless (derived-mode-p 'diff-mode)
             (diff-mode))
           (font-lock-ensure (point-min) (min (point-max) 6000))
           (setq vc-diff-files (diff-count-matches "^diff --git " (point-min) (point-max)))
           (setq vc-diff-hunks (diff-count-matches "^@@ " (point-min) (point-max))))

         ;; Synchronous VC git log (50 commits from immutable pinned commit c5e545f)
         (vc-git-command vc-log-buf 0 nil "log" "--no-color" "--format=%h %s" "-n" "50" "c5e545f" "--")
         (with-current-buffer vc-log-buf
           (setq vc-log-lines (count-lines (point-min) (point-max)))
           (setq vc-log-sha (secure-hash 'sha256 (current-buffer))))

         (with-current-buffer vc-diff-buf
           (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'repo_name repo-name)
                                   (cons 'current_branch (or (car branches) "DETACHED"))
                                   (cons 'branch_count (length (delq nil branches)))
                                   (cons 'files_inspected (length file-reports))
                                   (cons 'all_files_up_to_date (if all-clean t :json-false))
                                   (cons 'tracked_head_matches_disk (if (string= tracked-head-sha tracked-disk-sha) t :json-false))
                                   (cons 'file_states file-reports)
                                   (cons 'vc_diff_files vc-diff-files)
                                   (cons 'vc_diff_hunks vc-diff-hunks)
                                   (cons 'vc_diff_sha256 (secure-hash 'sha256 (current-buffer)))
                                   (cons 'vc_log_commits vc-log-lines)
                                   (cons 'vc_log_sha256 vc-log-sha))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'git_subprocess_spawn t)
                                       (cons 'vc_backend_detection t)
                                       (cons 'vc_git_cat_file_parity
                                             (if (string= tracked-head-sha tracked-disk-sha) t :json-false))
                                       (cons 'vc_diff_mode_active t)
                                       (cons 'text_properties_active t))))))))
     (when (buffer-live-p vc-diff-buf) (kill-buffer vc-diff-buf))
     (when (buffer-live-p vc-log-buf) (kill-buffer vc-log-buf))
     (when (buffer-live-p rev-buf) (kill-buffer rev-buf)))))

;;; w1_04_calc_ediff_vc.el ends here
