;;; w4_05_dirvish_diredfl_xterm_htmlize.el --- Real 5-step Dirvish, Diredfl, Dired-Git-Info, Xterm-Color & Htmlize workflow -*- lexical-binding: t; -*-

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

(defvar xray-w4-05--tree-dir (expand-file-name "w4_05_tree" xray-out-dir))
(defvar xray-w4-05--xterm-buf nil)

(defun xray-w4-05--collect-faces (&optional beg end)
  "Collect face run count and sorted unique face names between BEG and END."
  (let ((pos (or beg (point-min)))
        (lim (or end (point-max)))
        (runs 0)
        (seen (make-hash-table :test 'equal))
        (names nil))
    (while (< pos lim)
      (let* ((face (get-text-property pos 'face))
             (nxt (or (next-single-property-change pos 'face nil lim) lim)))
        (when face
          (setq runs (1+ runs))
          (let ((fname (cond
                        ((symbolp face) (symbol-name face))
                        ((and (listp face) (symbolp (car face))) (symbol-name (car face)))
                        (t (format "%S" face)))))
            (puthash fname t seen)))
        (setq pos nxt)))
    (maphash (lambda (k _v) (push k names)) seen)
    (list runs (sort names #'string-lessp))))

(defun xray-w4-05--count-matches (regexp &optional beg end)
  "Count occurrences of REGEXP between BEG and END without moving point."
  (let ((cnt 0))
    (save-excursion
      (goto-char (or beg (point-min)))
      (while (re-search-forward regexp end t)
        (setq cnt (1+ cnt))))
    cnt))

(defun xray-w4-05--wait-dirvish-procs ()
  "Wait deterministically for any live dirvish async helper processes."
  (let ((iters 0))
    (while (and (< iters 100)
                (cl-some (lambda (p)
                           (and (process-live-p p)
                                (string= (process-name p) "dirvish")))
                         (process-list)))
      (accept-process-output nil 0.05)
      (setq iters (1+ iters)))))

(defun xray-w4-05--write-file (path content &optional mode)
  "Write deterministic CONTENT to PATH and optionally set file MODE."
  (with-temp-file path
    (insert content))
  (when mode
    (set-file-modes path mode)))

(defun xray-w4-05--build-40file-tree (root)
  "Create a deterministic 40-file directory tree under ROOT."
  (when (file-exists-p root)
    (delete-directory root t))
  (let ((src-dir (expand-file-name "src" root))
        (docs-dir (expand-file-name "docs" root))
        (nested-a (expand-file-name "nested" root))
        (nested-b (expand-file-name "nested/alpha" root))
        (nested-c (expand-file-name "nested/alpha/beta" root))
        (empty-dir (expand-file-name "empty_dir" root))
        (fixed-time '(25740 0))
        (created-files nil))
    (dolist (d (list root src-dir docs-dir nested-a nested-b nested-c empty-dir))
      (make-directory d t))
    ;; 8 Elisp files in root
    (dotimes (i 8)
      (let ((p (expand-file-name (format "mod_%02d.el" (1+ i)) root)))
        (xray-w4-05--write-file
         p (format ";;; mod_%02d.el --- deterministic module\n(defun mod-%02d (x) (+ x %d))\n(provide 'mod-%02d)\n"
                   (1+ i) (1+ i) (1+ i) (1+ i)))
        (push p created-files)))
    ;; 3 C/H files, 2 Python, 2 JSON in root
    (dolist (spec '(("core_01.c" "int core_01(int n) { return n + 1; }\n")
                    ("core_02.c" "int core_02(int n) { return n * 2; }\n")
                    ("core_03.h" "#ifndef CORE_03_H\n#define CORE_03_H\nint core_01(int n);\n#endif\n")
                    ("script_01.py" "def run_one(x):\n    return x + 10\n")
                    ("script_02.py" "def run_two(x):\n    return x * 20\n")
                    ("config_01.json" "{\"name\": \"xray-one\", \"count\": 10}\n")
                    ("config_02.json" "{\"name\": \"xray-two\", \"count\": 20}\n")))
      (let ((p (expand-file-name (car spec) root)))
        (xray-w4-05--write-file p (cadr spec))
        (push p created-files)))
    ;; 2 executable shell scripts (0755 -> diredfl-exec-priv)
    (dolist (name '("run_01.sh" "run_02.sh"))
      (let ((p (expand-file-name name root)))
        (xray-w4-05--write-file p (format "#!/bin/sh\necho \"%s\"\n" name) #o755)
        (push p created-files)))
    ;; 3 compressed archives (diredfl-compressed-file-suffix / diredfl-ignored-file-name)
    (dolist (name '("archive_01.tar.gz" "bundle_02.zip" "patch_03.xz"))
      (let ((p (expand-file-name name root)))
        (xray-w4-05--write-file p (format "COMPRESSED:%s\n" name))
        (push p created-files)))
    ;; 2 ignored / backup files (diredfl-ignored-file-name + deletion flag target)
    (dolist (name '("cached_01.elc" "notes_01.txt~"))
      (let ((p (expand-file-name name root)))
        (xray-w4-05--write-file p (format "IGNORED:%s\n" name))
        (push p created-files)))
    ;; 10 files in src/
    (dotimes (i 5)
      (let ((pc (expand-file-name (format "unit_%02d.c" (1+ i)) src-dir))
            (ph (expand-file-name (format "unit_%02d.h" (1+ i)) src-dir)))
        (xray-w4-05--write-file pc (format "int unit_%02d(void) { return %d; }\n" (1+ i) (1+ i)))
        (xray-w4-05--write-file ph (format "extern int unit_%02d(void);\n" (1+ i)))
        (push pc created-files)
        (push ph created-files)))
    ;; 5 files in docs/
    (dotimes (i 5)
      (let ((pm (expand-file-name (format "guide_%02d.md" (1+ i)) docs-dir)))
        (xray-w4-05--write-file pm (format "# Guide %02d\n\nDeterministic section %d.\n" (1+ i) (1+ i)))
        (push pm created-files)))
    ;; 2 files in nested/alpha/beta/ (unique nested chain for dirvish-collapse)
    (dotimes (i 2)
      (let ((pt (expand-file-name (format "deep_%02d.txt" (1+ i)) nested-c)))
        (xray-w4-05--write-file pt (format "deep payload %02d\n" (1+ i)))
        (push pt created-files)))
    ;; 1 symlink in root -> total 40 files (22 root + 1 symlink + 10 src + 5 docs + 2 nested)
    (let ((sym (expand-file-name "latest.el" root)))
      (make-symbolic-link "mod_01.el" sym t)
      (set-file-times sym fixed-time 'nofollow))
    ;; Freeze modification times deterministically on all files and dirs bottom-up
    (dolist (p created-files)
      (set-file-times p fixed-time))
    (dolist (d (list empty-dir nested-c nested-b nested-a docs-dir src-dir root))
      (set-file-times d fixed-time))
    (length (directory-files-recursively root "" nil))))

;; Step 1: Load target package cluster and record dependency graph
(xray-run-step
 "step_1_load_dirvish_diredfl_xterm_htmlize"
 (let ((before-feats (length features)))
   (require 'dired)
   (require 'dired-x)
   (require 'dired-aux)
   (require 'diredfl)
   (require 'dired-git-info)
   (require 'dirvish)
   (require 'dirvish-widgets)
   (require 'dirvish-collapse)
   (require 'dirvish-subtree)
   (require 'dirvish-ls)
   (require 'dirvish-extras)
   (require 'xterm-color)
   (require 'htmlize)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'dirvish_loaded (if (featurep 'dirvish) t :json-false))
             (cons 'dirvish_widgets_loaded (if (featurep 'dirvish-widgets) t :json-false))
             (cons 'dirvish_collapse_loaded (if (featurep 'dirvish-collapse) t :json-false))
             (cons 'dirvish_subtree_loaded (if (featurep 'dirvish-subtree) t :json-false))
             (cons 'dirvish_ls_loaded (if (featurep 'dirvish-ls) t :json-false))
             (cons 'dirvish_extras_loaded (if (featurep 'dirvish-extras) t :json-false))
             (cons 'diredfl_loaded (if (featurep 'diredfl) t :json-false))
             (cons 'dired_git_info_loaded (if (featurep 'dired-git-info) t :json-false))
             (cons 'xterm_color_loaded (if (featurep 'xterm-color) t :json-false))
             (cons 'htmlize_loaded (if (featurep 'htmlize) t :json-false))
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

;; Step 2: Open Dired on deterministic 40-file tree in xray-out-dir with diredfl-mode font-lock
(xray-run-step
 "step_2_diredfl_40file_tree_highlight_marks"
 (let* ((dired-free-space nil)
        (font-lock-maximum-decoration t)
        (total-tree-files (xray-w4-05--build-40file-tree xray-w4-05--tree-dir))
        (dbuf (dired-noselect xray-w4-05--tree-dir "-al")))
   (unwind-protect
       (with-current-buffer dbuf
         (diredfl-mode 1)
         (font-lock-ensure)
         (let ((diredfl-before nil)
               (marked-el nil)
               (flagged-tilde nil)
               (diredfl-after nil)
               (face-beg nil))
           (setq diredfl-before
                 (cl-remove-if-not (lambda (fn) (string-prefix-p "diredfl-" fn))
                                   (cadr (xray-w4-05--collect-faces))))
           ;; Exercise mark & deletion flag faces in diredfl-mode
           (dired-mark-extension "el")
           (setq marked-el (dired-get-marked-files 'no-dir 'marked))
           (dired-flag-files-regexp "~\\'")
           (setq flagged-tilde
                 (save-excursion
                   (goto-char (point-min))
                   (let ((res nil))
                     (while (re-search-forward "^D " nil t)
                       (let ((fn (dired-get-filename 'no-dir t)))
                         (when fn (push fn res))))
                     (nreverse res))))
           (font-lock-ensure)
           (let ((face-info (xray-w4-05--collect-faces)))
             (setq diredfl-after
                   (cl-remove-if-not (lambda (fn) (string-prefix-p "diredfl-" fn))
                                     (cadr face-info)))
             ;; Skip line 1 (dir header) and line 2 (total) so snapshot avoids xray-out-dir path
             (save-excursion
               (goto-char (point-min))
               (forward-line 2)
               (setq face-beg (point)))
             (dired-goto-file (expand-file-name "mod_01.el" xray-w4-05--tree-dir))
             (let ((snap (xray--buffer-snapshot face-beg (min (point-max) (+ face-beg 4000)))))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list
                                (cons 'tree_recursive_files total-tree-files)
                                (cons 'diredfl_active (if diredfl-mode t :json-false))
                                (cons 'face_runs_total (car face-info))
                                (cons 'diredfl_faces_before_marks (length diredfl-before))
                                (cons 'diredfl_faces_after_marks (length diredfl-after))
                                (cons 'diredfl_faces_list diredfl-after)
                                (cons 'marked_el_count (length marked-el))
                                (cons 'flagged_tilde_files flagged-tilde))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'ls_subprocess_spawn t)
                                         (cons 'text_properties_active t)
                                         (cons 'regex_engine_used t)
                                         (cons 'diredfl_font_lock_active t)))))))))
     (when (buffer-live-p dbuf)
       (kill-buffer dbuf)))))

;; Step 3: Exercise Dirvish (session, attributes, collapse, subtree, ls quicksort, preview) + Dired-Git-Info on repo files
(xray-run-step
 "step_3_dirvish_subtree_collapse_and_dired_git_info"
 (let ((dired-free-space nil)
       (dirvish-default-layout nil)
       (dirvish-use-header-line nil)
       (dirvish-use-mode-line nil)
       (dirvish-subtree-state-style 'plus)
       (dirvish-attributes '(subtree-state collapse file-size file-modes))
       (dirvish-hide-details t)
       (dirvish-hide-cursor t)
       (dirvish-reuse-session nil)
       (dv-buf nil)
       (dgi-buf nil)
       (dv-lines-root 0)
       (dv-lines-expanded 0)
       (dv-subtree-ovs 0)
       (dv-attr-ovs 0)
       (dv-collapse-count 0)
       (dv-total-size-msg "")
       (dv-sorted-switches "")
       (dv-preview-lines 0)
       (dgi-overlay-count 0)
       (dgi-samples nil))
   (unwind-protect
       (progn
         ;; Part A: Dirvish over the 40-file tree
         (dirvish-override-dired-mode 1)
         (setq dv-buf (dired-noselect xray-w4-05--tree-dir "-al"))
         (xray-w4-05--wait-dirvish-procs)
         (with-current-buffer dv-buf
           (switch-to-buffer dv-buf)
           (diredfl-mode 1)
           (font-lock-ensure)
           (dirvish--build-layout (dirvish-curr))
           (dirvish--render-attrs (selected-window))
           (setq dv-lines-root (count-lines (point-min) (point-max)))
           ;; Expand two subtrees: src/ and nested/
           (dired-goto-file (expand-file-name "src" xray-w4-05--tree-dir))
           (dirvish-subtree-toggle)
           (xray-w4-05--wait-dirvish-procs)
           (dired-goto-file (expand-file-name "nested" xray-w4-05--tree-dir))
           (dirvish-subtree-toggle)
           (xray-w4-05--wait-dirvish-procs)
           (dirvish--render-attrs (selected-window))
           (font-lock-ensure)
           (setq dv-lines-expanded (count-lines (point-min) (point-max))
                 dv-subtree-ovs (length dirvish-subtree--overlays))
           (dolist (ov (overlays-in (point-min) (point-max)))
             (when (or (overlay-get ov 'dirvish-a-ov)
                       (overlay-get ov 'dirvish-l-ov)
                       (overlay-get ov 'dirvish-r-ov))
               (setq dv-attr-ovs (1+ dv-attr-ovs)))
             (when (overlay-get ov 'dirvish-l-ov)
               (let ((as (overlay-get ov 'after-string)))
                 (when (and (stringp as) (> (length as) 0))
                   (setq dv-collapse-count (1+ dv-collapse-count))))))
           ;; Dirvish extras: total file size of marked .el files + ls quicksort
           (dired-mark-extension "el")
           (let ((inhibit-message t))
             (setq dv-total-size-msg
                   (substring-no-properties (dirvish-total-file-size))))
           (dired-unmark-all-marks)
           (dirvish-ls--quicksort-do-sort "--sort=size")
           (xray-w4-05--wait-dirvish-procs)
           (setq dv-sorted-switches dired-actual-switches)
           (dirvish-subtree-clear)
           ;; Dirvish truncated preview helper
           (let ((pv (dirvish--preview-file-maybe-truncate
                      (dirvish-curr)
                      (expand-file-name "mod_01.el" xray-w4-05--tree-dir)
                      128)))
             (when (and (consp pv) (eq (car pv) 'buffer) (buffer-live-p (cdr pv)))
               (with-current-buffer (cdr pv)
                 (setq dv-preview-lines (count-lines (point-min) (point-max))))
               (kill-buffer (cdr pv))))
           (dirvish-quit))
         (when (buffer-live-p dv-buf)
           (kill-buffer dv-buf))
         (dirvish-override-dired-mode -1)

         ;; Part B: Dired-Git-Info on tracked repo files in scripts/audit/
         (let ((audit-dir (expand-file-name "scripts/audit"))
               (dgi-commit-message-format "%h\t%s")
               (dgi-auto-hide-details-p t))
           (setq dgi-buf (dired-noselect audit-dir "-al"))
           (with-current-buffer dgi-buf
             (switch-to-buffer dgi-buf)
             ;; Keep only tracked .py files so untracked __pycache__ is excluded
             (dired-mark-files-regexp "\\.py\\'")
             (dired-toggle-marks)
             (dired-do-kill-lines nil "")
             (diredfl-mode 1)
             (font-lock-ensure)
             (dired-git-info-mode 1)
             (setq dgi-overlay-count (length dgi--commit-ovs))
             (dolist (ov (cl-subseq (reverse dgi--commit-ovs)
                                    0 (min 3 (length dgi--commit-ovs))))
               (let ((disp (overlay-get ov 'display)))
                 (when (stringp disp)
                   (push (string-trim (substring-no-properties disp)) dgi-samples))))
             (setq dgi-samples (nreverse dgi-samples))
             (let ((face-beg nil))
               (save-excursion
                 (goto-char (point-min))
                 (forward-line 2)
                 (setq face-beg (point)))
               (goto-char (point-min))
               (forward-line 4)
               (dired-move-to-filename)
               (let ((snap (xray--buffer-snapshot face-beg (min (point-max) (+ face-beg 4000)))))
                 (setcdr (assq 'contract snap)
                         (append (cdr (assq 'contract snap))
                                 (list
                                  (cons 'dirvish_lines_root dv-lines-root)
                                  (cons 'dirvish_lines_expanded dv-lines-expanded)
                                  (cons 'dirvish_subtree_overlays dv-subtree-ovs)
                                  (cons 'dirvish_attr_overlays dv-attr-ovs)
                                  (cons 'dirvish_collapse_hits dv-collapse-count)
                                  (cons 'dirvish_total_size_msg dv-total-size-msg)
                                  (cons 'dirvish_sorted_switches dv-sorted-switches)
                                  (cons 'dirvish_preview_lines dv-preview-lines)
                                  (cons 'dgi_active (if dired-git-info-mode t :json-false))
                                  (cons 'dgi_overlay_count dgi-overlay-count)
                                  (cons 'dgi_commit_samples dgi-samples))))
                 (append snap
                         (list (cons 'invariants
                                     (list (cons 'dirvish_session_and_attrs t)
                                           (cons 'overlays_active t)
                                           (cons 'text_properties_active t)
                                           (cons 'git_subprocess_spawn t))))))))))
     (dirvish-override-dired-mode -1)
     (when (buffer-live-p dv-buf)
       (kill-buffer dv-buf))
     (when (buffer-live-p dgi-buf)
       (kill-buffer dgi-buf)))))

;; Step 4: Convert 500-line ANSI-colored terminal log via xterm-color-filter into propertized text
(xray-run-step
 "step_4_xterm_color_500_lines"
 (when (buffer-live-p xray-w4-05--xterm-buf)
   (kill-buffer xray-w4-05--xterm-buf))
 (setq xray-w4-05--xterm-buf (get-buffer-create "*xray-xterm-log*"))
 (let ((ov-buf (get-buffer-create "*xray-xterm-ov*"))
       (ov-count 0)
       (basic-colors [31 32 33 34 35 36])
       (badges ["PASS" "INFO" "WARN" "SYNC" "LINK" "DONE"]))
   (unwind-protect
       (progn
         ;; 4A: Stream 500 ANSI lines (standard, bold/underline/italic, AIXTERM, 256-color, truecolor, split CSI)
         (with-current-buffer xray-w4-05--xterm-buf
           (erase-buffer)
           (setq xterm-color-preserve-properties nil
                 xterm-color-render t)
           (dotimes (idx 500)
             (let* ((n (1+ idx))
                    (c1 (aref basic-colors (mod idx 6)))
                    (badge (aref badges (mod idx 6)))
                    (c256 (+ 16 (mod (* idx 7) 216)))
                    (bg256 (+ 232 (mod idx 24)))
                    (r (mod (* idx 37) 256))
                    (g (mod (* idx 73) 256))
                    (b (mod (* idx 113) 256)))
               (cond
                ((= (mod n 50) 0)
                 ;; Split CSI sequence across two xterm-color-filter invocations
                 (insert (xterm-color-filter (format "[%03d] \x1b[38;5;" n)))
                 (insert (xterm-color-filter
                          (format "%dm%s\x1b[0m \x1b[1;4;38;2;%d;%d;%dmSPLIT_CSI\x1b[0m unit=m%03d\n"
                                  c256 badge r g b n))))
                ((= (mod n 4) 0)
                 (insert (xterm-color-filter
                          (format "[%03d] \x1b[38;2;%d;%d;%dmTRUECOLOR\x1b[0m \x1b[48;5;%d;97mBG256\x1b[0m mod_%03d\n"
                                  n r g b bg256 n))))
                ((= (mod n 3) 0)
                 (insert (xterm-color-filter
                          (format "[%03d] \x1b[1;3;%dm%s\x1b[0m \x1b[38;5;%dmC256_%03d\x1b[0m \x1b[9;31mOLD\x1b[0m\n"
                                  n c1 badge c256 c256))))
                (t
                 (insert (xterm-color-filter
                          (format "[%03d] \x1b[1;%dm[%s]\x1b[0m \x1b[4;%dmtarget_%03d\x1b[0m \x1b[94mOK\x1b[0m\n"
                                  n c1 badge (+ 90 (mod idx 7)) n)))))))
           (let* ((esc-left (xray-w4-05--count-matches "\x1b"))
                  (face-info (xray-w4-05--collect-faces))
                  (plain-sha (secure-hash 'sha256
                                          (buffer-substring-no-properties (point-min) (point-max))))
                  (hex-196 (xterm-color-256 196))
                  (hex-244 (xterm-color-256 244)))
             ;; 4B: Also test overlay mode via xterm-color-colorize-buffer on a 60-line slice
             (with-current-buffer ov-buf
               (erase-buffer)
               (dotimes (j 60)
                 (insert (format "\x1b[38;5;%dmOV_%02d\x1b[0m \x1b[1;32mOK\x1b[0m\n"
                                 (+ 20 (* j 3)) j)))
               (xterm-color-colorize-buffer t)
               (setq ov-count (length (overlays-in (point-min) (point-max)))))
             (goto-char (point-min))
             (forward-line 49)
             (let ((snap (xray--buffer-snapshot (point) (min (point-max) (+ (point) 3000)))))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list
                                (cons 'ansi_lines_processed (count-lines (point-min) (point-max)))
                                (cons 'esc_chars_remaining esc-left)
                                (cons 'face_runs_count (car face-info))
                                (cons 'distinct_face_specs_count (length (cadr face-info)))
                                (cons 'overlay_mode_count ov-count)
                                (cons 'xterm_256_sample_196 hex-196)
                                (cons 'xterm_256_sample_244 hex-244)
                                (cons 'plain_text_sha256 plain-sha))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'ansi_state_machine_active t)
                                         (cons 'text_properties_active t)
                                         (cons 'overlays_active t)
                                         (cons 'truecolor_24bit_supported
                                               (if xterm-color--support-truecolor t :json-false))))))))))
     (when (buffer-live-p ov-buf)
       (kill-buffer ov-buf)))))

;; Step 5: Export syntax-highlighted seq.el (CSS) and 500-line ANSI buffer (inline-css) via htmlize-buffer
(xray-run-step
 "step_5_htmlize_code_and_ansi_buffers"
 (let ((code-buf (get-buffer-create "seq.el"))
       (code-html-buf nil)
       (ansi-html-buf nil)
       (code-out (expand-file-name "seq_el.html" xray-out-dir))
       (ansi-out (expand-file-name "xterm_log.html" xray-out-dir))
       (code-face-runs 0)
       (code-distinct-faces 0)
       (code-css-classes 0)
       (code-span-count 0)
       (code-html-bytes 0)
       (code-html-sha "")
       (paste-len 0)
       (paste-sha "")
       (ansi-span-count 0)
       (ansi-html-bytes 0)
       (ansi-html-sha ""))
   (unwind-protect
       (progn
         ;; 5A: Syntax-highlighted real Emacs Lisp file (emacs/lisp/emacs-lisp/seq.el)
         (with-current-buffer code-buf
           (erase-buffer)
           (insert-file-contents (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
           (emacs-lisp-mode)
           (font-lock-ensure)
           (let ((fi (xray-w4-05--collect-faces)))
             (setq code-face-runs (car fi)
                   code-distinct-faces (length (cadr fi))))
           (let ((paste-str (let ((inhibit-message t))
                              (htmlize-region-for-paste
                               (point-min)
                               (save-excursion (goto-char (point-min)) (forward-line 40) (point))))))
             (setq paste-len (length paste-str)
                   paste-sha (secure-hash 'sha256 paste-str)))
           (let ((htmlize-output-type 'css)
                 (inhibit-message t))
             (setq code-html-buf (htmlize-buffer code-buf))))
         (with-current-buffer code-html-buf
           ;; Strip htmlize version comment noise
           (goto-char (point-min))
           (while (re-search-forward "^<!-- Created by htmlize-[^>\n]*-->\n?" nil t)
             (replace-match ""))
           (setq code-css-classes (xray-w4-05--count-matches "^      \\.[a-zA-Z0-9_-]+ {")
                 code-span-count (xray-w4-05--count-matches "<span class=\"")
                 code-html-bytes (buffer-size)
                 code-html-sha (secure-hash 'sha256 (current-buffer)))
           (write-region (point-min) (point-max) code-out nil 'silent))

         ;; 5B: Export the 500-line xterm-color propertized buffer in inline-css mode
         (with-current-buffer xray-w4-05--xterm-buf
           (let ((htmlize-output-type 'inline-css)
                 (inhibit-message t))
             (setq ansi-html-buf (htmlize-buffer xray-w4-05--xterm-buf))))
         (with-current-buffer ansi-html-buf
           (goto-char (point-min))
           (while (re-search-forward "^<!-- Created by htmlize-[^>\n]*-->\n?" nil t)
             (replace-match ""))
           (setq ansi-span-count (xray-w4-05--count-matches "<span style=\"")
                 ansi-html-bytes (buffer-size)
                 ansi-html-sha (secure-hash 'sha256 (current-buffer)))
           (write-region (point-min) (point-max) ansi-out nil 'silent))

         ;; Snapshot the HTMLized code buffer
         (with-current-buffer code-html-buf
           (goto-char (point-min))
           (when (search-forward "<pre>" nil t)
             (forward-line 2))
           (let ((snap (xray--buffer-snapshot)))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'code_face_runs code-face-runs)
                              (cons 'code_distinct_faces code-distinct-faces)
                              (cons 'code_css_classes code-css-classes)
                              (cons 'code_span_count code-span-count)
                              (cons 'code_html_bytes code-html-bytes)
                              (cons 'code_html_sha256 code-html-sha)
                              (cons 'paste_fragment_len paste-len)
                              (cons 'paste_fragment_sha256 paste-sha)
                              (cons 'ansi_inline_span_count ansi-span-count)
                              (cons 'ansi_html_bytes ansi-html-bytes)
                              (cons 'ansi_html_sha256 ansi-html-sha))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'syntax_table_used t)
                                       (cons 'text_properties_active t)
                                       (cons 'html_css_generation t)
                                       (cons 'html_inline_css_generation t)
                                       (cons 'disk_io_write t))))))))
     (when (buffer-live-p code-buf) (kill-buffer code-buf))
     (when (buffer-live-p code-html-buf) (kill-buffer code-html-buf))
     (when (buffer-live-p ansi-html-buf) (kill-buffer ansi-html-buf))
     (when (buffer-live-p xray-w4-05--xterm-buf)
       (kill-buffer xray-w4-05--xterm-buf)
       (setq xray-w4-05--xterm-buf nil)))))

;;; w4_05_dirvish_diredfl_xterm_htmlize.el ends here
