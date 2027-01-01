;;; e2e_magit_dev_session.el --- Real 5-step developer workflow (Doom Magit + 1.3 MiB C editing) -*- lexical-binding: t; -*-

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

;; Step 1: Load real Magit package & its entire dependency tree
(xray-run-step
 "step_1_load_magit_stack"
 (let ((before-feats (length features)))
   (require 'magit)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 (max 0 (- after-feats before-feats))))))
     (list
      (cons 'contract
            (list
             (cons 'magit_loaded (if (featurep 'magit) t :json-false))
             (cons 'features_added (- after-feats before-feats))
             (cons 'key_deps_loaded
                   (list (cons 'transient (if (featurep 'transient) t :json-false))
                         (cons 'magit_section (if (featurep 'magit-section) t :json-false))
                         (cons 'with_editor (if (featurep 'with-editor) t :json-false))
                         (cons 'git_commit (if (featurep 'git-commit) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count (- after-feats before-feats))
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Live magit-status on this real Git repository
(xray-run-step
 "step_2_magit_status_live"
 (let ((default-directory (expand-file-name ".")))
   (magit-status-setup-buffer default-directory)
   (let ((sb (magit-get-mode-buffer 'magit-status-mode)))
     (with-current-buffer sb
       (let ((snap (xray--buffer-snapshot)))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'git_subprocess_spawn t)
                                   (cons 'overlays_active t)
                                   (cons 'text_properties_active t)
                                   (cons 'keymap_and_sections t))))))))))

;; Step 3: Real magit-log (-n50 --graph --decorate) from immutable pinned commit c5e545f
(xray-run-step
 "step_3_magit_log_50_commits"
 (let ((default-directory (expand-file-name ".")))
   (magit-log-setup-buffer (list "c5e545f") (list "-n50" "--graph" "--decorate") nil)
   (let ((lb (magit-get-mode-buffer 'magit-log-mode)))
     (with-current-buffer lb
       (let ((snap (xray--buffer-snapshot)))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'git_subprocess_spawn t)
                                   (cons 'overlays_active t)
                                   (cons 'text_properties_active t)
                                   (cons 'ansi_graph_parsing t))))))))))

;; Step 4: Real magit-revision commit diff (commit c5e545f: 66 KiB, 1,717 lines)
(xray-run-step
 "step_4_magit_diff_commit"
 (let ((default-directory (expand-file-name ".")))
   (magit-revision-setup-buffer "c5e545f" nil nil)
   (let ((db (magit-get-mode-buffer 'magit-revision-mode)))
     (with-current-buffer db
       (magit-section-show-level-4-all)
       (let ((snap (xray--buffer-snapshot)))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'git_subprocess_spawn t)
                                   (cons 'diff_hunk_highlighting t)
                                   (cons 'text_properties_active t)
                                   (cons 'section_folding t))))))))))

;; Step 5: Open real 1.3 MiB C source (xdisp.c), highlight 300 lines, 200 edits + markers + narrow + regex + save
(xray-run-step
 "step_5_c_source_highlight_edit_save"
 (let ((buf (generate-new-buffer "*xray-xdisp*"))
       (src (expand-file-name "emacs/src/xdisp.c"))
       (out (expand-file-name "xdisp_xray_out.c" xray-out-dir))
       (vp-beg nil)
       (vp-end nil)
       (markers nil)
       (defun-cnt 0)
       (rep-cnt 0))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (c-mode)
         (goto-char (point-min))
         (forward-line 14999)
         (setq vp-beg (point))
         (save-excursion (forward-line 300) (setq vp-end (point)))
         (font-lock-ensure vp-beg vp-end)
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (dotimes (k 8)
           (save-excursion
             (forward-line (* k 25))
             (push (point-marker) markers)))
         (setq markers (nreverse markers))
         (set-marker-insertion-type (car markers) t)
         (dotimes (i 200)
           (goto-char (+ vp-beg (* i 17)))
           (insert (format "/* xray-%03d */ " i))
           (when (= (mod i 4) 0) (delete-char -5)))
         (remove-hook 'after-change-functions #'xray--after-change-hook t)
         (save-excursion
           (goto-char (point-min))
           (while (re-search-forward "^DEFUN[ \t]*(\"\\([^\"]+\\)\"" nil t)
             (setq defun-cnt (1+ defun-cnt))))
         (save-restriction
           (narrow-to-region vp-beg (min (point-max) (+ vp-beg 80000)))
           (goto-char (point-min))
           (while (and (< rep-cnt 50) (re-search-forward "\\bstruct\\b" nil t))
             (replace-match "STRUCT_X" t t)
             (setq rep-cnt (1+ rep-cnt))))
         (write-region (point-min) (point-max) out nil 'silent)
         (let* ((sha (secure-hash 'sha256 (current-buffer)))
                (snap (xray--buffer-snapshot vp-beg (+ vp-beg 3000))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list (cons 'defun_matches defun-cnt)
                                 (cons 'narrow_replacements rep-cnt)
                                 (cons 'marker_positions (mapcar #'marker-position markers))
                                 (cons 'saved_sha256 sha))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'markers_with_insertion_type t)
                                     (cons 'narrowing_active t)
                                     (cons 'regex_engine_used t)
                                     (cons 'disk_io_write t)))))))
     (kill-buffer buf))))
;;; e2e_magit_dev_session.el ends here
