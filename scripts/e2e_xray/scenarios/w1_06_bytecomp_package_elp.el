;;; w1_06_bytecomp_package_elp.el --- Byte-compilation, package archive/install, ELP profiling, and seq/subr-x pipelines -*- lexical-binding: t; -*-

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

;; Deterministic scenario state inside xray-out-dir
(defvar w1-06--seq-copy (expand-file-name "seq.el" xray-out-dir))
(defvar w1-06--cc-copy (expand-file-name "cc-mode.el" xray-out-dir))
(defvar w1-06--elpa-dir (expand-file-name "elpa-xray" xray-out-dir))
(defvar w1-06--pkg-src-dir (expand-file-name "pkg-src" xray-out-dir))
(defvar w1-06--report-file (expand-file-name "bytecomp_elp_report.txt" xray-out-dir))
(defvar w1-06--records nil)

(defun w1-06--file-bytes-and-sha (path)
  "Return (BYTES . SHA256) for file at PATH without altering line endings."
  (with-temp-buffer
    (set-buffer-multibyte nil)
    (insert-file-contents-literally path)
    (cons (buffer-size) (secure-hash 'sha256 (current-buffer)))))

(defun w1-06--extract-xdisp-defuns (limit)
  "Extract up to LIMIT deterministic DEFUN records from emacs/src/xdisp.c."
  (let ((src (expand-file-name "emacs/src/xdisp.c"))
        (records nil)
        (idx 0))
    (with-temp-buffer
      (insert-file-contents src)
      (goto-char (point-min))
      (while (and (< idx limit)
                  (re-search-forward
                   "^DEFUN[ \t]*(\"\\([^\"]+\\)\",[ \t\n]*\\([A-Za-z0-9_]+\\),[ \t\n]*\\([A-Za-z0-9_]+\\),[ \t\n]*\\([0-9]+\\),[ \t\n]*\\([0-9]+\\|MANY\\|UNEVALLED\\)"
                   nil t))
        (setq idx (1+ idx))
        (let* ((elisp-name (match-string-no-properties 1))
               (c-fn (match-string-no-properties 2))
               (min-args (string-to-number (match-string-no-properties 4)))
               (raw-max (match-string-no-properties 5))
               (max-args (if (string-match-p "\\`[0-9]+\\'" raw-max)
                             (string-to-number raw-max)
                           8))
               (prefix (car (split-string elisp-name "-")))
               (weight (+ (* (length elisp-name) 3) (* min-args 7) max-args)))
          (push (list :id idx
                      :name elisp-name
                      :c_fn c-fn
                      :prefix prefix
                      :min_args min-args
                      :max_args max-args
                      :weight weight)
                records))))
    (nreverse records)))

(defun w1-06--sorted-elp-counts (prefix)
  "Return alist of (FUNC-NAME . CALL-COUNT) for instrumented PREFIX functions."
  (let ((entries nil))
    (mapatoms
     (lambda (sym)
       (when (and (string-prefix-p prefix (symbol-name sym))
                  (elp--instrumented-p sym))
         (let ((info (get sym elp-timer-info-property)))
           (when (vectorp info)
             (push (cons (symbol-name sym) (aref info 0)) entries))))))
    (sort entries (lambda (a b)
                    (if (/= (cdr a) (cdr b))
                        (> (cdr a) (cdr b))
                      (string< (car a) (car b)))))))

;; Step 1: Load target compiler, package manager, profiler, and sequence utilities
(xray-run-step
 "step_1_load_bytecomp_package_elp_seq"
 (let ((before-feats (length features)))
   (require 'bytecomp)
   (require 'package)
   (require 'elp)
   (require 'subr-x)
   (require 'seq)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats)))))
          (seq-syms (cl-sort (all-completions "seq-" obarray #'fboundp) #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'bytecomp_loaded (if (featurep 'bytecomp) t :json-false))
             (cons 'package_loaded (if (featurep 'package) t :json-false))
             (cons 'elp_loaded (if (featurep 'elp) t :json-false))
             (cons 'subr_x_loaded (if (featurep 'subr-x) t :json-false))
             (cons 'seq_loaded (if (featurep 'seq) t :json-false))
             (cons 'features_added (- after-feats before-feats))
             (cons 'seq_fbound_count (length seq-syms))
             (cons 'seq_fbound_sample (cl-subseq seq-syms 0 (min 10 (length seq-syms))))))
      (cons 'data_shape
            (list
             (cons 'features_added_count (- after-feats before-feats))
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Copy seq.el & cc-mode.el to xray-out-dir, byte-compile both, load .elc, verify c-mode on xdisp.c
(xray-run-step
 "step_2_bytecomp_compile_and_load_elc"
 (let ((seq-src-orig (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (cc-src-orig (expand-file-name "emacs/lisp/progmodes/cc-mode.el"))
       (seq-elc (byte-compile-dest-file w1-06--seq-copy))
       (cc-elc (byte-compile-dest-file w1-06--cc-copy))
       (c-buf (generate-new-buffer "*xray-xdisp-cc*")))
   (unwind-protect
       (progn
         (copy-file seq-src-orig w1-06--seq-copy t)
         (copy-file cc-src-orig w1-06--cc-copy t)
         (when (file-exists-p seq-elc) (delete-file seq-elc))
         (when (file-exists-p cc-elc) (delete-file cc-elc))
         (let ((byte-compile-verbose nil)
               (byte-native-compiling nil)
               (byte+native-compile nil)
               (seq-ok (byte-compile-file w1-06--seq-copy))
               (cc-ok (byte-compile-file w1-06--cc-copy)))
           (unless (and seq-ok (file-exists-p seq-elc))
             (error "Failed to byte-compile seq.el"))
           (unless (and cc-ok (file-exists-p cc-elc))
             (error "Failed to byte-compile cc-mode.el"))
           (let ((load-ok-seq (load seq-elc nil t))
                 (load-ok-cc (load cc-elc nil t))
                 (seq-elc-info (w1-06--file-bytes-and-sha seq-elc))
                 (cc-elc-info (w1-06--file-bytes-and-sha cc-elc))
                 (compile-log-lines (if (get-buffer "*Compile-Log*")
                                        (with-current-buffer "*Compile-Log*"
                                          (count-lines (point-min) (point-max)))
                                      0)))
             (with-current-buffer c-buf
               (insert-file-contents (expand-file-name "emacs/src/xdisp.c"))
               (c-mode)
               (goto-char (point-min))
               (forward-line 14999)
               (let* ((vp-beg (point))
                      (vp-end (save-excursion (forward-line 250) (point))))
                 (font-lock-ensure vp-beg vp-end)
                 (let ((snap (xray--buffer-snapshot vp-beg (min (point-max) (+ vp-beg 3500)))))
                   (setcdr (assq 'contract snap)
                           (append (cdr (assq 'contract snap))
                                   (list
                                    (cons 'seq_compile_ok (if seq-ok t :json-false))
                                    (cons 'cc_compile_ok (if cc-ok t :json-false))
                                    (cons 'seq_elc_loaded (if load-ok-seq t :json-false))
                                    (cons 'cc_elc_loaded (if load-ok-cc t :json-false))
                                    (cons 'seq_elc_bytes (car seq-elc-info))
                                    (cons 'seq_elc_sha256 (cdr seq-elc-info))
                                    (cons 'cc_elc_bytes (car cc-elc-info))
                                    (cons 'cc_elc_sha256 (cdr cc-elc-info))
                                    (cons 'seq_split_compiled
                                          (if (byte-code-function-p (symbol-function 'seq-split)) t :json-false))
                                    (cons 'seq_keep_compiled
                                          (if (byte-code-function-p (symbol-function 'seq-keep)) t :json-false))
                                    (cons 'c_mode_compiled
                                          (if (byte-code-function-p (symbol-function 'c-mode)) t :json-false))
                                    (cons 'compile_log_lines compile-log-lines))))
                   (append snap
                           (list (cons 'invariants
                                       (list
                                        (cons 'byte_compile_file_used t)
                                        (cons 'elc_bytecode_loading t)
                                        (cons 'syntax_table_used t)
                                        (cons 'font_lock_active t)
                                        (cons 'disk_io_write t)))))))))))
     (when (buffer-live-p c-buf)
       (kill-buffer c-buf))
     (when (get-buffer "*Compile-Log*")
       (kill-buffer "*Compile-Log*")))))

;; Step 3: Isolated package.el workflow (archive DAG transaction + package-buffer-info + package-install-file)
(xray-run-step
 "step_3_package_archive_dag_and_install"
 (when (file-directory-p w1-06--elpa-dir)
   (delete-directory w1-06--elpa-dir t))
 (when (file-directory-p w1-06--pkg-src-dir)
   (delete-directory w1-06--pkg-src-dir t))
 (make-directory (expand-file-name "archives/xray-local" w1-06--elpa-dir) t)
 (make-directory w1-06--pkg-src-dir t)
 (let* ((archive-file (expand-file-name "archives/xray-local/archive-contents" w1-06--elpa-dir))
        (kit-el (expand-file-name "xray-seq-kit.el" w1-06--pkg-src-dir))
        (archive-data
         '(1
           (xray-app . [(1 3 0) ((xray-ui (1 1 0)) (xray-core (2 0 0)))
                        "Application shell" single ((:keywords "tools"))])
           (xray-ui . [(1 1 0) ((xray-theme (1 0 0)) (xray-icons (0 9 0)))
                       "UI layer" single ((:keywords "faces"))])
           (xray-core . [(2 0 0) ((xray-seq-ext (1 2 0)) (xray-cache (1 0 0)))
                         "Core runtime" single ((:keywords "lisp"))])
           (xray-seq-ext . [(1 2 0) ((seq (2 24)))
                            "Sequence helpers" single ((:keywords "extensions"))])
           (xray-cache . [(1 0 0) ((xray-hash (0 5 0)))
                          "Cache manager" single ((:keywords "data"))])
           (xray-hash . [(0 5 0) nil "Hash helpers" single nil])
           (xray-theme . [(1 0 0) nil "Theme pack" single nil])
           (xray-icons . [(0 9 0) nil "Icon pack" single nil])))
        (kit-source
         (concat
          ";;; xray-seq-kit.el --- Deterministic sequence toolkit -*- lexical-binding: t; -*-\n\n"
          ";; Version: 1.4.2\n"
          ";; Package-Requires: ((emacs \"29.1\") (seq \"2.24\"))\n"
          ";; Keywords: lisp tools\n\n"
          ";;; Commentary:\n"
          ";; Minimal real package installed and byte-compiled by package.el.\n\n"
          ";;; Code:\n\n"
          "(require 'seq)\n"
          "(require 'subr-x)\n\n"
          ";;;###autoload\n"
          "(defun xray-seq-kit-summarize (items)\n"
          "  \"Group numeric ITEMS by parity and return summary alist.\"\n"
          "  (let* ((uniq (seq-uniq items))\n"
          "         (grouped (seq-group-by (lambda (n) (if (zerop (mod n 2)) 'even 'odd)) uniq))\n"
          "         (total (seq-reduce #'+ uniq 0)))\n"
          "    (list (cons 'count (length uniq))\n"
          "          (cons 'total total)\n"
          "          (cons 'even (length (alist-get 'even grouped)))\n"
          "          (cons 'odd (length (alist-get 'odd grouped))))))\n\n"
          "(provide 'xray-seq-kit)\n"
          ";;; xray-seq-kit.el ends here\n")))
   (with-temp-file archive-file
     (let ((print-length nil)
           (print-level nil))
       (prin1 archive-data (current-buffer))
       (insert "\n")))
   (with-temp-file kit-el
     (insert kit-source))
   (let ((package-user-dir w1-06--elpa-dir)
         (package-directory-list nil)
         (package-alist nil)
         (package-archive-contents nil)
         (package-archives '(("xray-local" . "https://example.invalid/xray-local/")))
         (package-load-list '(all))
         (package-selected-packages '(xray-seq-kit))
         (package-activated-list (copy-sequence package-activated-list))
         (package-quickstart nil)
         (package-native-compile nil)
         (package-check-signature nil)
         (byte-compile-verbose nil)
         (autoload-timestamps nil)
         (after-init-time nil)
         (custom-file (expand-file-name "custom-xray.el" xray-out-dir))
         (load-path (copy-sequence load-path)))
     (package-read-archive-contents "xray-local")
     (let* ((tx (package-compute-transaction nil '((xray-app (1 3 0)))))
            (ordered (package--sort-by-dependence tx))
            (ordered-names (mapcar (lambda (d)
                                     (format "%s-%s"
                                             (package-desc-name d)
                                             (package-version-join (package-desc-version d))))
                                   ordered))
            (parsed-desc (with-temp-buffer
                           (insert-file-contents kit-el)
                           (package-buffer-info)))
            (returned-desc (package-install-file kit-el))
            (installed-desc (cadr (assq (package-desc-name returned-desc) package-alist)))
            (pkg-dir (let ((dir (and installed-desc (package-desc-dir installed-desc))))
                       (if (and (stringp dir) (file-directory-p dir))
                           dir
                         (expand-file-name
                          (package-desc-full-name returned-desc)
                          w1-06--elpa-dir))))
            (pkg-el-file (expand-file-name "xray-seq-kit-pkg.el" pkg-dir))
            (pkg-autoloads (expand-file-name "xray-seq-kit-autoloads.el" pkg-dir))
            (pkg-elc (expand-file-name "xray-seq-kit.elc" pkg-dir))
            (kit-summary (xray-seq-kit-summarize '(1 2 3 4 5 6 7 8 9 10 2 4 6))))
       (unwind-protect
           (let ((elc-info (w1-06--file-bytes-and-sha pkg-elc))
                 (pkg-file-info (w1-06--file-bytes-and-sha pkg-el-file))
                 (autoloads-info (w1-06--file-bytes-and-sha pkg-autoloads)))
             (list
              (cons 'contract
                    (list
                     (cons 'archive_packages_loaded (length package-archive-contents))
                     (cons 'transaction_count (length ordered))
                     (cons 'transaction_topo_order ordered-names)
                     (cons 'parsed_pkg_name (symbol-name (package-desc-name parsed-desc)))
                     (cons 'parsed_pkg_version (package-version-join (package-desc-version parsed-desc)))
                     (cons 'installed_ok (if (package-installed-p 'xray-seq-kit '(1 4 0)) t :json-false))
                     (cons 'pkg_el_sha256 (cdr pkg-file-info))
                     (cons 'autoloads_sha256 (cdr autoloads-info))
                     (cons 'installed_elc_bytes (car elc-info))
                     (cons 'installed_elc_sha256 (cdr elc-info))
                     (cons 'kit_summary kit-summary)))
              (cons 'data_shape
                    (list
                     (cons 'archive_entries (length package-archive-contents))
                     (cons 'dag_nodes_resolved (length ordered))
                     (cons 'generated_files_verified 3)))
              (cons 'invariants
                    (list
                     (cons 'package_archive_parse t)
                     (cons 'package_dag_resolution t)
                     (cons 'package_install_and_compile t)
                     (cons 'loaddefs_autoloads_generated t)
                     (cons 'disk_io_write t)))))
         (when (get-buffer "*Compile-Log*")
           (kill-buffer "*Compile-Log*")))))))

;; Step 4: Instrument seq functions with elp-instrument-package, run 2,000+ workload calls, verify elp-results
(xray-run-step
 "step_4_elp_instrument_seq_and_workload"
 (elp-restore-all)
 (setq w1-06--records (w1-06--extract-xdisp-defuns 240))
 (elp-instrument-package "seq-")
 (let* ((recs w1-06--records)
        (weights (mapcar (lambda (r) (plist-get r :weight)) recs))
        (names (mapcar (lambda (r) (plist-get r :name)) recs))
        (instr-count (length (cl-remove-if-not
                              #'elp--instrumented-p
                              (mapcar #'intern (all-completions "seq-" obarray #'elp-profilable-p)))))
        (direct-calls 0)
        (acc-checksum 0)
        (last-groups nil)
        (last-partitions nil))
   (dotimes (iter 130)
     (let* ((offset (mod (* iter 7) 40))
            (slice (seq-drop recs offset))
            (win (seq-take slice 36))
            (heavy (seq-filter (lambda (r) (>= (plist-get r :weight) 40)) win))
            (light (seq-remove (lambda (r) (>= (plist-get r :weight) 40)) win))
            (mapped (seq-map (lambda (r) (+ (plist-get r :weight) (mod iter 5))) heavy))
            (summed (seq-reduce #'+ mapped 0))
            (grouped (seq-group-by (lambda (r) (plist-get r :prefix)) win))
            (sorted (seq-sort-by (lambda (r) (plist-get r :weight)) #'> win))
            (uniq-pfx (seq-uniq (seq-map (lambda (r) (plist-get r :prefix)) win)))
            (parts (seq-partition uniq-pfx 3))
            (chunks (seq-split mapped 4))
            (kept (seq-keep (lambda (r) (when (> (plist-get r :min_args) 1) (plist-get r :name))) win))
            (all-pos (seq-every-p (lambda (w) (> w 0)) mapped))
            (has-wide (seq-some (lambda (r) (>= (plist-get r :max_args) 4)) win))
            (found (seq-find (lambda (r) (> (plist-get r :weight) 65)) win))
            (cnt (seq-count (lambda (r) (= (plist-get r :min_args) 1)) win))
            (has-pfx (seq-contains-p uniq-pfx "F" #'string-prefix-p))
            (idx-first (seq-position uniq-pfx (car uniq-pfx)))
            (w-min (if mapped (seq-min mapped) 0))
            (w-max (if mapped (seq-max mapped) 0)))
       (setq direct-calls (+ direct-calls 19))
       (setq acc-checksum (+ acc-checksum
                             summed
                             (length heavy)
                             (length light)
                             (length sorted)
                             (length chunks)
                             (length kept)
                             cnt
                             (if all-pos 1 0)
                             (if has-wide 2 0)
                             (if found 3 0)
                             (if has-pfx 4 0)
                             (or idx-first 0)
                             w-min
                             w-max))
       (when (= iter 129)
         (setq last-groups grouped
               last-partitions parts))))
   ;; Extra subr-x + seq cross-dataset pass
   (let* ((all-uniq-pfx (seq-uniq (seq-map (lambda (r) (plist-get r :prefix)) recs)))
          (top-names (seq-map (lambda (r) (plist-get r :name))
                              (seq-take
                               (thread-last recs
                                 (seq-filter (lambda (r) (>= (plist-get r :weight) 55)))
                                 (seq-sort-by (lambda (r) (plist-get r :weight)) #'>))
                               8)))
          (joined-top (string-join top-names ", "))
          (vec-weights (seq-into weights 'vector))
          (w-pos (seq-positions weights (seq-max weights)))
          (elp-counts (w1-06--sorted-elp-counts "seq-"))
          (total-elp-calls (seq-reduce (lambda (acc pair) (+ acc (cdr pair))) elp-counts 0))
          (elp-reset-after-results nil)
          (elp-report-limit 1)
          (elp-sort-by-function #'elp-sort-by-call-count)
          (discard-buf (generate-new-buffer " *xray-elp-discard*")))
     (setq direct-calls (+ direct-calls 8))
     (unwind-protect
         (progn
           (let ((standard-output discard-buf))
             (elp-results))
           (let* ((res-buf (get-buffer elp-results-buffer))
                  (res-lines (when res-buf
                               (with-current-buffer res-buf
                                 (count-lines (point-min) (point-max)))))
                  (res-props (when res-buf
                               (with-current-buffer res-buf
                                 (goto-char (point-min))
                                 (forward-line 2)
                                 (list
                                  (cons 'face (format "%S" (get-text-property (point) 'face)))
                                  (cons 'has_symname
                                        (if (symbolp (get-text-property (point) 'elp-symname)) t :json-false))))))
                  (digest-str (format "%d|%d|%d|%s|%S"
                                      (length recs)
                                      acc-checksum
                                      (length vec-weights)
                                      joined-top
                                      w-pos)))
             (list
              (cons 'contract
                    (list
                     (cons 'records_extracted (length recs))
                     (cons 'instrumented_seq_count instr-count)
                     (cons 'direct_workload_calls direct-calls)
                     (cons 'called_seq_functions (length elp-counts))
                     (cons 'total_elp_calls total-elp-calls)
                     (cons 'top_10_call_counts (cl-subseq elp-counts 0 (min 10 (length elp-counts))))
                     (cons 'elp_results_buffer_live (if (buffer-live-p res-buf) t :json-false))
                     (cons 'elp_results_lines (or res-lines 0))
                     (cons 'elp_results_props res-props)
                     (cons 'unique_prefixes_count (length all-uniq-pfx))
                     (cons 'last_group_buckets (length last-groups))
                     (cons 'last_partition_count (length last-partitions))
                     (cons 'acc_checksum acc-checksum)
                     (cons 'top_names_sample (cl-subseq top-names 0 (min 5 (length top-names))))
                     (cons 'digest_sha256 (secure-hash 'sha256 digest-str))))
              (cons 'data_shape
                    (list
                     (cons 'xdisp_defuns_sampled (length recs))
                     (cons 'direct_calls direct-calls)
                     (cons 'total_instrumented_calls total-elp-calls)))
              (cons 'invariants
                    (list
                     (cons 'elp_instrumentation_active t)
                     (cons 'elp_advice_wrappers_used t)
                     (cons 'elp_results_rendered t)
                     (cons 'seq_and_subrx_pipeline t)
                     (cons 'regex_engine_used t))))))
       (when (buffer-live-p discard-buf)
         (kill-buffer discard-buf))))))

;; Step 5: Verify ELP master scoping + restore, inspect xdisp.c with compiled c-mode, write report artifact
(xray-run-step
 "step_5_elp_master_restore_and_c_mode_verify"
 (let ((c-buf (generate-new-buffer "*xray-xdisp-verify*")))
   (unwind-protect
       (progn
         (elp-reset-all)
         (elp-set-master 'seq-group-by)
         ;; Calls outside master must NOT increment counters
         (let ((outside-cnt 0))
           (dotimes (_i 80)
             (setq outside-cnt (+ outside-cnt
                                  (length (seq-filter (lambda (r) (> (plist-get r :min_args) 1))
                                                      (seq-take w1-06--records 20))))))
           ;; Calls through master MUST record master + internal seq-reduce/seq-reverse
           (dotimes (_i 40)
             (seq-group-by (lambda (r) (plist-get r :prefix))
                           (seq-take w1-06--records 30)))
           (let* ((master-calls (aref (get 'seq-group-by elp-timer-info-property) 0))
                  (inner-reduce-calls (aref (get 'seq-reduce elp-timer-info-property) 0))
                  (inner-reverse-calls (aref (get 'seq-reverse elp-timer-info-property) 0))
                  (outside-filter-calls (aref (get 'seq-filter elp-timer-info-property) 0)))
             (elp-unset-master)
             (elp-restore-package 'seq-)
             (elp-restore-all)
             (with-current-buffer c-buf
               (insert-file-contents (expand-file-name "emacs/src/xdisp.c"))
               (c-mode)
               (goto-char (point-min))
               (forward-line 14999)
               (let* ((vp-beg (point))
                      (vp-end (save-excursion (forward-line 400) (point)))
                      (c-sigs nil))
                 (narrow-to-region vp-beg vp-end)
                 (font-lock-ensure (point-min) (point-max))
                 (goto-char (point-min))
                 (while (re-search-forward
                         "^[A-Za-z_][A-Za-z0-9_ \t*]*\\b\\([a-z][a-z0-9_]+\\)[ \t]*("
                         nil t)
                   (push (match-string-no-properties 1) c-sigs))
                 (let* ((uniq-sigs (thread-last (nreverse c-sigs)
                                     (seq-uniq)
                                     (seq-filter (lambda (s) (> (length s) 4)))
                                     (seq-sort #'string<)))
                        (grouped-sigs (seq-group-by (lambda (s) (substring s 0 1)) uniq-sigs))
                        (report-text
                         (concat
                          (format "master=seq-group-by calls=%d reduce=%d reverse=%d outside_filter=%d\n"
                                  master-calls inner-reduce-calls inner-reverse-calls outside-filter-calls)
                          (format "unique_c_sigs=%d buckets=%d\n"
                                  (length uniq-sigs) (length grouped-sigs))
                          "sigs: " (string-join (seq-take uniq-sigs 25) ", ") "\n")))
                   (write-region report-text nil w1-06--report-file nil 'silent)
                   (let* ((rep-info (w1-06--file-bytes-and-sha w1-06--report-file))
                          (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 3500)))))
                     (setcdr (assq 'contract snap)
                             (append (cdr (assq 'contract snap))
                                     (list
                                      (cons 'elp_master_calls master-calls)
                                      (cons 'elp_inner_reduce_calls inner-reduce-calls)
                                      (cons 'elp_inner_reverse_calls inner-reverse-calls)
                                      (cons 'elp_outside_filter_calls outside-filter-calls)
                                      (cons 'elp_restored_clean
                                            (if (and (null elp-master)
                                                     (not (elp--instrumented-p 'seq-group-by))
                                                     (not (elp--instrumented-p 'seq-filter)))
                                                t :json-false))
                                      (cons 'outside_filter_items_sum outside-cnt)
                                      (cons 'c_sigs_unique_count (length uniq-sigs))
                                      (cons 'c_sigs_sample (seq-take uniq-sigs 8))
                                      (cons 'report_bytes (car rep-info))
                                      (cons 'report_sha256 (cdr rep-info)))))
                     (append snap
                             (list (cons 'invariants
                                         (list
                                          (cons 'elp_master_scoping t)
                                          (cons 'elp_restore_clean t)
                                          (cons 'narrowing_active t)
                                          (cons 'syntax_table_used t)
                                          (cons 'font_lock_active t)
                                          (cons 'regex_engine_used t)
                                          (cons 'disk_io_write t))))))))))))
     (when (buffer-live-p c-buf)
       (kill-buffer c-buf))
     (when (get-buffer elp-results-buffer)
       (kill-buffer elp-results-buffer)))))
;;; w1_06_bytecomp_package_elp.el ends here
