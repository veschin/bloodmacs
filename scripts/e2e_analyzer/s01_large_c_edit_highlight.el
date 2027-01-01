;;; s01_large_c_edit_highlight.el --- Real S01: Large C editing & syntax highlighting -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_analyzer/probe.el") nil t)
(require 'cl-lib)

(defvar isotope-profile-p (equal (getenv "ISOTOPE_PROFILE") "1"))
(defvar isotope-out-dir (or (getenv "ISOTOPE_TMPDIR") "/tmp/isotope_s01"))
(make-directory isotope-out-dir t)

(let ((work-buf (generate-new-buffer "*isotope-xdisp*"))
      (src-file (expand-file-name "emacs/src/xdisp.c"))
      (saved-file (expand-file-name "xdisp_modified.c" isotope-out-dir))
      (vp-beg nil)
      (vp-end nil)
      (defun-count 0)
      (replaced-count 0)
      (markers nil))
  (with-current-buffer work-buf
    ;; Step 1: Open real 1.3 MiB C source in c-mode
    (isotope-run-step
     "step_1_open_c_mode" isotope-profile-p
     (insert-file-contents src-file)
     (c-mode)
     (let ((snap (isotope-probe--buffer-snapshot)))
       (append snap
               (list (cons 'invariants
                           (list (cons 'raw_bytes_present :json-false)
                                 (cons 'narrowing_active :json-false)
                                 (cons 'syntax_table_used t)
                                 (cons 'overlays_active :json-false)))))))

    ;; Step 2: Jump to line 15,000 and run real font-lock-ensure on 300-line viewport
    (isotope-run-step
     "step_2_fontlock_viewport" isotope-profile-p
     (goto-char (point-min))
     (forward-line 14999)
     (setq vp-beg (point))
     (save-excursion
       (forward-line 300)
       (setq vp-end (point)))
     (font-lock-ensure vp-beg vp-end)
     (let ((snap (isotope-probe--buffer-snapshot vp-beg vp-end)))
       (append snap
               (list (cons 'invariants
                           (list (cons 'raw_bytes_present :json-false)
                                 (cons 'narrowing_active :json-false)
                                 (cons 'syntax_table_used t)
                                 (cons 'text_properties_active t)))))))

    ;; Step 3: Burst of 200 realistic edits with markers and after-change-functions
    (isotope-run-step
     "step_3_burst_200_edits" isotope-profile-p
     (add-hook 'after-change-functions #'isotope-probe--after-change-hook nil t)
     (goto-char vp-beg)
     (dotimes (k 10)
       (save-excursion
         (forward-line (* k 20))
         (push (point-marker) markers)))
     (setq markers (nreverse markers))
     (set-marker-insertion-type (car markers) t)
     (dotimes (i 200)
       (goto-char (+ vp-beg (* i 17)))
       (insert (format "/* edit-%03d */ " i))
       (when (= (mod i 4) 0)
         (delete-char -5)))
     (remove-hook 'after-change-functions #'isotope-probe--after-change-hook t)
     (let* ((snap (isotope-probe--buffer-snapshot vp-beg (+ vp-beg 4000)))
            (mpos (mapcar #'marker-position markers)))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'marker_positions mpos))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'raw_bytes_present :json-false)
                                 (cons 'narrowing_active :json-false)
                                 (cons 'markers_with_insertion_type t)
                                 (cons 'text_properties_active t)))))))

    ;; Step 4: Whole-file regex scan + narrow-to-region + scoped 50 replacements + widen
    (isotope-run-step
     "step_4_narrow_regex_replace" isotope-profile-p
     (save-excursion
       (goto-char (point-min))
       (while (re-search-forward "^DEFUN[ \t]*(\"\\([^\"]+\\)\"" nil t)
         (setq defun-count (1+ defun-count))))
     (let ((nbeg vp-beg)
           (nend (min (point-max) (+ vp-beg 80000))))
       (save-restriction
         (narrow-to-region nbeg nend)
         (goto-char (point-min))
         (while (and (< replaced-count 50)
                     (re-search-forward "\\bstruct\\b" nil t))
           (replace-match "STRUCT_TAG" t t)
           (setq replaced-count (1+ replaced-count)))))
     (let ((snap (isotope-probe--buffer-snapshot)))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'defun_matches_found defun-count)
                             (cons 'narrow_replacements replaced-count))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'raw_bytes_present :json-false)
                                 (cons 'narrowing_active t)
                                 (cons 'regex_engine_used t)))))))

    ;; Step 5: Save modified 1.3 MiB buffer to disk & verify
    (isotope-run-step
     "step_5_save_modified_file" isotope-profile-p
     (write-region (point-min) (point-max) saved-file nil 'silent)
     (let* ((attrs (file-attributes saved-file))
            (disk-bytes (if attrs (file-attribute-size attrs) -1))
            (sha (secure-hash 'sha256 (current-buffer)))
            (snap (isotope-probe--buffer-snapshot)))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'saved_disk_bytes disk-bytes)
                             (cons 'content_sha256 sha))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'raw_bytes_present :json-false)
                                 (cons 'narrowing_active :json-false)
                                 (cons 'disk_io_write t))))))))
  (kill-buffer work-buf))
;;; s01_large_c_edit_highlight.el ends here
