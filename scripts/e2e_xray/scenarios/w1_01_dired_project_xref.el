;;; w1_01_dired_project_xref.el --- Real 5-step Dired, Project, and Xref workflow over repo & seq.el -*- lexical-binding: t; -*-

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

(defvar xray-w1-01--dired-buf nil)

(defun xray-w1-01--dired-entries ()
  "Return ordered list of non-dot basenames currently visible in Dired buffer."
  (let ((entries nil))
    (save-excursion
      (goto-char (point-min))
      (while (not (eobp))
        (let ((fn (dired-get-filename 'no-dir t)))
          (when (and fn (not (member fn '("." ".."))))
            (push fn entries)))
        (forward-line 1)))
    (nreverse entries)))

(defun xray-w1-01--clean-str (s)
  "Return plain normalized string from S without text properties."
  (replace-regexp-in-string "[ \t\r\n]+" " " (string-trim (substring-no-properties (or s "")))))

;; Step 1: Load Dired, Project, and Xref stack and record dependency edges
(xray-run-step
 "step_1_load_dired_project_xref"
 (let ((before-feats (length features)))
   (require 'dired)
   (require 'dired-aux)
   (require 'dired-x)
   (require 'project)
   (require 'xref)
   (require 'elisp-mode)
   (require 'seq)
   (require 'grep)
   (require 'find-func)
   (require 'apropos)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'dired_loaded (if (featurep 'dired) t :json-false))
             (cons 'dired_aux_loaded (if (featurep 'dired-aux) t :json-false))
             (cons 'dired_x_loaded (if (featurep 'dired-x) t :json-false))
             (cons 'project_loaded (if (featurep 'project) t :json-false))
             (cons 'xref_loaded (if (featurep 'xref) t :json-false))
             (cons 'elisp_mode_loaded (if (featurep 'elisp-mode) t :json-false))
             (cons 'seq_loaded (if (featurep 'seq) t :json-false))
             (cons 'grep_loaded (if (featurep 'grep) t :json-false))
             (cons 'find_func_loaded (if (featurep 'find-func) t :json-false))
             (cons 'apropos_loaded (if (featurep 'apropos) t :json-false))
             (cons 'features_added delta)))
      (cons 'data_shape
            (list
             (cons 'features_added_count delta)
             (cons 'sample_features_added
                   (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)
             (cons 'keymaps_initialized t)))))))

;; Step 2: Open real emacs/src in Dired, mark .c/.h, toggle & filter lines, sort by size, inspect xdisp.c
(xray-run-step
 "step_2_dired_open_mark_filter_sort"
 (let ((dired-free-space nil)
       (src-dir (expand-file-name "emacs/src")))
   (setq xray-w1-01--dired-buf (dired-noselect src-dir "-al"))
   (with-current-buffer xray-w1-01--dired-buf
     (let* ((initial-lines (count-lines (point-min) (point-max)))
            (initial-entries (xray-w1-01--dired-entries))
            (initial-entry-count (length initial-entries))
            (marked-c nil)
            (marked-ch-count 0)
            (toggled-non-ch-count 0)
            (killed-count 0)
            (filtered-entries-count 0)
            (sorted-top10 nil)
            (marked-x-c nil)
            (face-beg nil))
       (dired-mark-extension "c")
       (setq marked-c (dired-get-marked-files 'no-dir 'marked))
       (dired-mark-extension "h")
       (setq marked-ch-count (length (dired-get-marked-files 'no-dir 'marked)))
       (dired-toggle-marks)
       (setq toggled-non-ch-count (length (dired-get-marked-files 'no-dir 'marked)))
       (setq killed-count (dired-do-kill-lines nil ""))
       (setq filtered-entries-count (length (xray-w1-01--dired-entries)))
       ;; Re-sort full directory listing by file size descending (reverts listing)
       (dired-sort-other "-alS")
       (let ((all-by-size (xray-w1-01--dired-entries)))
         (setq sorted-top10 (cl-subseq all-by-size 0 (min 10 (length all-by-size)))))
       (dired-mark-files-regexp "\\`x.*\\.c\\'")
       (setq marked-x-c (dired-get-marked-files 'no-dir 'marked))
       (dired-goto-file (expand-file-name "emacs/src/xdisp.c"))
       (save-excursion
         (goto-char (point-min))
         (forward-line 2)
         (setq face-beg (point)))
       (let ((snap (xray--buffer-snapshot face-beg (min (point-max) (+ face-beg 4000)))))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list
                          (cons 'major_mode (symbol-name major-mode))
                          (cons 'mode_name mode-name)
                          (cons 'switches_after_sort dired-actual-switches)
                          (cons 'initial_lines initial-lines)
                          (cons 'initial_entry_count initial-entry-count)
                          (cons 'marked_c_count (length marked-c))
                          (cons 'marked_c_sample (cl-subseq marked-c 0 (min 8 (length marked-c))))
                          (cons 'marked_ch_count marked-ch-count)
                          (cons 'toggled_non_ch_count toggled-non-ch-count)
                          (cons 'killed_non_ch_lines killed-count)
                          (cons 'filtered_ch_entries_count filtered-entries-count)
                          (cons 'top10_largest_entries sorted-top10)
                          (cons 'marked_x_c_by_size marked-x-c))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'ls_subprocess_spawn t)
                                   (cons 'text_properties_active t)
                                   (cons 'regex_engine_used t)
                                   (cons 'dired_sorting_and_filtering t))))))))))

;; Step 3: Continue in Dired buffer: hide-details toggle, sort by name, content regex mark (DEFUN), omit mode
(xray-run-step
 "step_3_dired_content_mark_and_omit"
 (unwind-protect
     (with-current-buffer xray-w1-01--dired-buf
       (let ((dired-free-space nil)
             (dired-omit-files "\\`[.]?#\\|\\`[.][.]?\\'\\|\\`a.*\\.c\\'")
             (dired-omit-verbose nil)
             (hide-details-active nil)
             (subset-before-content-scan 0)
             (marked-defun-files nil)
             (visited-marked nil)
             (lines-before-omit 0)
             (lines-after-omit 0)
             (face-beg nil))
         (dired-hide-details-mode 1)
         (setq hide-details-active
               (if (memq 'dired-hide-details-information buffer-invisibility-spec)
                   t
                 :json-false))
         (dired-hide-details-mode -1)
         (dired-sort-other "-al")
         ;; Filter listing to [acx]*.c so content scanning stays focused and fast
         (dired-unmark-all-marks)
         (dired-mark-files-regexp "\\`[acx].*\\.c\\'")
         (dired-toggle-marks)
         (dired-do-kill-lines nil "")
         (setq subset-before-content-scan (length (xray-w1-01--dired-entries)))
         ;; Real file-content search across remaining C files in emacs/src
         (let ((inhibit-message t))
           (dired-mark-files-containing-regexp "^DEFUN[ \t]*("))
         (setq marked-defun-files (dired-get-marked-files 'no-dir 'marked))
         (goto-char (point-min))
         (dotimes (_ (min 5 (length marked-defun-files)))
           (dired-next-marked-file 1)
           (let ((cur (dired-get-filename 'no-dir t)))
             (when cur (push cur visited-marked))))
         (setq visited-marked (nreverse visited-marked))
         ;; Exercise dired-omit-mode (keeps marked files, omits dot entries and unmarked a*.c)
         (setq lines-before-omit (count-lines (point-min) (point-max)))
         (dired-omit-mode 1)
         (setq lines-after-omit (count-lines (point-min) (point-max)))
         (goto-char (point-min))
         (when (> (length marked-defun-files) 0)
           (dired-next-marked-file 1))
         (save-excursion
           (goto-char (point-min))
           (forward-line 1)
           (setq face-beg (point)))
         (let ((snap (xray--buffer-snapshot face-beg (min (point-max) (+ face-beg 4000)))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'hide_details_tested hide-details-active)
                            (cons 'switches_restored dired-actual-switches)
                            (cons 'subset_c_files_scanned subset-before-content-scan)
                            (cons 'marked_defun_c_count (length marked-defun-files))
                            (cons 'marked_defun_c_sample
                                  (cl-subseq marked-defun-files 0 (min 10 (length marked-defun-files))))
                            (cons 'visited_marked_sample visited-marked)
                            (cons 'lines_before_omit lines-before-omit)
                            (cons 'lines_after_omit lines-after-omit)
                            (cons 'omitted_lines_count (- lines-before-omit lines-after-omit))
                            (cons 'dired_omit_mode_active (if dired-omit-mode t :json-false)))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'ls_subprocess_spawn t)
                                     (cons 'disk_io_read t)
                                     (cons 'regex_engine_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'dired_omit_active (if dired-omit-mode t :json-false)))))))))
   (when (buffer-live-p xray-w1-01--dired-buf)
     (kill-buffer xray-w1-01--dired-buf))
   (setq xray-w1-01--dired-buf nil)))

;; Step 4: Run project-current + project-files over bloodmacs & emacs repos, plus project-find-regexp
(xray-run-step
 "step_4_project_files_and_regexp_search"
 (let ((old-untracked (default-value 'project-vc-include-untracked))
       (repo-root (expand-file-name "."))
       (emacs-root (expand-file-name "emacs"))
       (xref-buf nil))
   (unwind-protect
       (progn
         ;; Tracked files only for 100% deterministic project-files across runs
         (set-default 'project-vc-include-untracked nil)
         (let* ((pr-repo (project-current nil repo-root))
                (pr-repo-name (and pr-repo (project-name pr-repo)))
                (repo-files (let ((project-files-relative-names t))
                              (project-files pr-repo)))
                (repo-ignores (project-ignores pr-repo (project-root pr-repo)))
                (blood-files (seq-filter (lambda (f) (string-suffix-p ".blood" f)) repo-files))
                (py-files (seq-filter (lambda (f) (string-suffix-p ".py" f)) repo-files))
                (el-files (seq-filter (lambda (f) (string-suffix-p ".el" f)) repo-files))
                (pr-emacs (project-current nil emacs-root))
                (pr-emacs-name (and pr-emacs (project-name pr-emacs)))
                (emacs-all-files (let ((project-files-relative-names t))
                                   (project-files pr-emacs)))
                (emacs-scoped-files (let ((project-files-relative-names t))
                                      (project-files
                                       pr-emacs
                                       (list (expand-file-name "emacs/src")
                                             (expand-file-name "emacs/lisp/emacs-lisp")))))
                (combined-dirs (project-combine-directories
                                (list (expand-file-name "core/") (expand-file-name "scripts/"))
                                (list (expand-file-name "core/runtime/"))))
                (subtracted-count (length (project-subtract-directories
                                           (list (expand-file-name "core/a.blood")
                                                 (expand-file-name "scripts/b.py"))
                                           (list (expand-file-name "core/"))))))
           ;; Run full project-find-regexp over immutable emacs/ project
           (let ((default-directory emacs-root))
             (save-window-excursion
               (project-find-regexp "seq-group-by")))
           (setq xref-buf (get-buffer xref-buffer-name))
           (with-current-buffer xref-buf
             (let ((excerpts nil)
                   (matches-found xref-num-matches-found)
                   (snap (xray--buffer-snapshot)))
               (save-excursion
                 (goto-char (point-min))
                 (dotimes (_ 6)
                   (when (xref-next-line-no-show)
                     (let ((item (xref--item-at-point)))
                       (when item
                         (push (list
                                (cons 'line (xref-location-line (xref-item-location item)))
                                (cons 'summary (xray-w1-01--clean-str (xref-item-summary item))))
                               excerpts))))))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list
                                (cons 'repo_project_type (symbol-name (car pr-repo)))
                                (cons 'repo_vc_backend (symbol-name (cadr pr-repo)))
                                (cons 'repo_project_name pr-repo-name)
                                (cons 'repo_tracked_files (length repo-files))
                                (cons 'repo_blood_files (length blood-files))
                                (cons 'repo_py_files (length py-files))
                                (cons 'repo_el_files (length el-files))
                                (cons 'repo_ignores_count (length repo-ignores))
                                (cons 'repo_sample_blood_files
                                      (cl-subseq blood-files 0 (min 6 (length blood-files))))
                                (cons 'combined_dirs_count (length combined-dirs))
                                (cons 'subtracted_files_count subtracted-count)
                                (cons 'emacs_project_name pr-emacs-name)
                                (cons 'emacs_tracked_files (length emacs-all-files))
                                (cons 'emacs_scoped_src_and_elisp_files (length emacs-scoped-files))
                                (cons 'project_grep_query "seq-group-by")
                                (cons 'project_grep_matches matches-found)
                                (cons 'project_grep_excerpts (nreverse excerpts)))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'git_subprocess_spawn t)
                                         (cons 'grep_subprocess_spawn t)
                                         (cons 'cl_generic_dispatch t)
                                         (cons 'text_properties_active t)
                                         (cons 'regex_engine_used t)))))))))
     (set-default 'project-vc-include-untracked old-untracked)
     (when (buffer-live-p xref-buf)
       (kill-buffer xref-buf)))))

;; Step 5: Run xref definitions, kind queries, apropos, and matches over emacs/lisp/emacs-lisp/seq.el
(xray-run-step
 "step_5_xref_seq_definitions_and_matches"
 (let* ((seq-file (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
        (emacs-root (expand-file-name "emacs"))
        (report-file (expand-file-name "w1_01_xref_seq_report.txt" xray-out-dir))
        (seq-already-open (get-file-buffer seq-file))
        (seq-buf (find-file-noselect seq-file))
        (seq-25-file (expand-file-name "emacs/lisp/emacs-lisp/seq-25.el"))
        (seq-25-already-open (get-file-buffer seq-25-file))
        (xref-buf nil)
        (backend-sym nil)
        (ident-at-pt nil)
        (ident-has-pos nil)
        (target-syms '("seq-elt" "seq-length" "seq-map" "seq-filter" "seq-reduce"
                       "seq-group-by" "seq-partition" "seq-uniq" "seq-sort-by"
                       "seq-doseq" "seq-let" "seq-keep"))
        (def-records nil)
        (total-defs 0)
        (generic-cnt 0)
        (method-cnt 0)
        (apropos-cnt 0)
        (apropos-sample nil)
        (def-matches nil)
        (usage-matches nil)
        (def-excerpts nil)
        (usage-excerpts nil)
        (nav-samples nil)
        (report-bytes 0)
        (report-sha nil))
   (unwind-protect
       (progn
         (with-current-buffer seq-buf
           (setq backend-sym (xref-find-backend))
           (save-excursion
             (goto-char (point-min))
             (when (re-search-forward "(cl-defgeneric \\(seq-map\\)" nil t)
               (goto-char (match-beginning 1))
               (setq ident-at-pt (xref-backend-identifier-at-point backend-sym))
               (setq ident-has-pos (if (and ident-at-pt (get-text-property 0 'pos ident-at-pt))
                                       t
                                     :json-false))))
           ;; Resolve definitions and source line numbers for 12 seq.el symbols
           (dolist (sym-name target-syms)
             (let ((defs (xref-backend-definitions backend-sym sym-name)))
               (setq total-defs (+ total-defs (length defs)))
               (dolist (item defs)
                 (let* ((loc (xref-item-location item))
                        (grp (file-name-nondirectory (or (xref-location-group loc) "")))
                        (m (condition-case nil (xref-location-marker loc) (error nil)))
                        (line (when (and m (marker-buffer m))
                                (prog1
                                    (with-current-buffer (marker-buffer m)
                                      (save-excursion
                                        (goto-char m)
                                        (line-number-at-pos)))
                                  (set-marker m nil)))))
                   (push (list
                          (cons 'symbol sym-name)
                          (cons 'summary (xray-w1-01--clean-str (xref-item-summary item)))
                          (cons 'file grp)
                          (cons 'line (or line 0)))
                         def-records)))))
           (setq def-records (nreverse def-records))
           (setq generic-cnt (length (xref-backend-xrefs-by-kind backend-sym "seq-map" 'cl-defgeneric)))
           (setq method-cnt (length (xref-backend-xrefs-by-kind backend-sym "seq-map" 'cl-defmethod)))
           (let* ((ap-items (xref-backend-apropos backend-sym "\\`seq-[a-z-]+\\'"))
                  (ap-sums (sort (mapcar (lambda (it)
                                           (xray-w1-01--clean-str (xref-item-summary it)))
                                         ap-items)
                                 #'string<)))
             (setq apropos-cnt (length ap-items))
             (setq apropos-sample (cl-subseq ap-sums 0 (min 10 (length ap-sums))))))
         ;; Run xref-matches-in-files directly on seq.el
         (setq def-matches
               (xref-matches-in-files
                "^(\\(defun\\|cl-defgeneric\\|cl-defmethod\\|defmacro\\) seq-"
                (list seq-file)))
         (setq usage-matches
               (xref-matches-in-files
                "seq-\\(elt\\|length\\|subseq\\|into\\)"
                (list seq-file)))
         (dolist (m (cl-subseq def-matches 0 (min 8 (length def-matches))))
           (push (list
                  (cons 'line (xref-location-line (xref-item-location m)))
                  (cons 'match_len (xref-match-length m))
                  (cons 'summary (xray-w1-01--clean-str (xref-item-summary m))))
                 def-excerpts))
         (setq def-excerpts (nreverse def-excerpts))
         (dolist (m (cl-subseq usage-matches 0 (min 6 (length usage-matches))))
           (push (list
                  (cons 'line (xref-location-line (xref-item-location m)))
                  (cons 'match_len (xref-match-length m))
                  (cons 'summary (xray-w1-01--clean-str (xref-item-summary m))))
                 usage-excerpts))
         (setq usage-excerpts (nreverse usage-excerpts))
         ;; Render matches into *xref* buffer and navigate items
         (let ((default-directory emacs-root))
           (save-window-excursion
             (setq xref-buf (xref--show-xref-buffer (lambda () def-matches) nil))))
         ;; Write deterministic summary report inside xray-out-dir
         (with-temp-buffer
           (insert (format "xref-backend=%s\ntotal-defs=%d\napropos=%d\ndef-matches=%d\nusage-matches=%d\n"
                           backend-sym total-defs apropos-cnt
                           (length def-matches) (length usage-matches)))
           (dolist (rec def-records)
             (insert (format "%s|%s|%s|%d\n"
                             (cdr (assq 'symbol rec))
                             (cdr (assq 'file rec))
                             (cdr (assq 'summary rec))
                             (cdr (assq 'line rec)))))
           (write-region (point-min) (point-max) report-file nil 'silent)
           (setq report-bytes (buffer-size))
           (setq report-sha (secure-hash 'sha256 (current-buffer))))
         (with-current-buffer xref-buf
           (goto-char (point-min))
           (dotimes (_ 5)
             (when (xref-next-line-no-show)
               (let ((it (xref--item-at-point)))
                 (when it
                   (push (list
                          (cons 'line (xref-location-line (xref-item-location it)))
                          (cons 'summary (xray-w1-01--clean-str (xref-item-summary it))))
                         nav-samples)))))
           (setq nav-samples (nreverse nav-samples))
           (let ((snap (xray--buffer-snapshot)))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'xref_backend (symbol-name backend-sym))
                              (cons 'identifier_at_point (substring-no-properties (or ident-at-pt "")))
                              (cons 'identifier_has_pos_prop ident-has-pos)
                              (cons 'queried_symbols_count (length target-syms))
                              (cons 'total_definitions_found total-defs)
                              (cons 'seq_map_generic_count generic-cnt)
                              (cons 'seq_map_method_count method-cnt)
                              (cons 'apropos_seq_count apropos-cnt)
                              (cons 'apropos_seq_sample apropos-sample)
                              (cons 'definition_records_sample
                                    (cl-subseq def-records 0 (min 10 (length def-records))))
                              (cons 'seq_def_matches_count (length def-matches))
                              (cons 'seq_usage_matches_count (length usage-matches))
                              (cons 'seq_def_excerpts def-excerpts)
                              (cons 'seq_usage_excerpts usage-excerpts)
                              (cons 'xref_nav_samples nav-samples)
                              (cons 'report_bytes report-bytes)
                              (cons 'report_sha256 report-sha))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'cl_generic_dispatch t)
                                       (cons 'grep_subprocess_spawn t)
                                       (cons 'regex_engine_used t)
                                       (cons 'syntax_table_used t)
                                       (cons 'text_properties_active t)
                                       (cons 'disk_io_write t))))))))
     (when (buffer-live-p xref-buf)
       (kill-buffer xref-buf))
     (when (and (not seq-already-open) (buffer-live-p seq-buf))
       (kill-buffer seq-buf))
     (when (and (not seq-25-already-open) (get-file-buffer seq-25-file))
       (kill-buffer (get-file-buffer seq-25-file))))))
;;; w1_01_dired_project_xref.el ends here
