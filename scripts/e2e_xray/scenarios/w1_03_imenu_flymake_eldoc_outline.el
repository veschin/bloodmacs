;;; w1_03_imenu_flymake_eldoc_outline.el --- Real 5-step code intelligence workflow (imenu + flymake + eldoc + outline + prog-mode) -*- lexical-binding: t; -*-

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

;; Scenario-local state shared across Steps 2, 4, and 5 (cleaned up in Step 5)
(defvar xray-w1-03--c-buf nil)
(defvar xray-w1-03--c-imenu-sorted nil)
(defvar xray-w1-03--c-vp-beg nil)
(defvar xray-w1-03--c-vp-end nil)
(defvar xray-w1-03--last-recent-changes 0)

(defun xray-w1-03--count-outline-overlays ()
  "Count active outline invisibility overlays in current buffer."
  (let ((cnt 0))
    (dolist (ov (overlays-in (point-min) (point-max)))
      (when (eq (overlay-get ov 'invisible) 'outline)
        (setq cnt (1+ cnt))))
    cnt))

(defun xray-w1-03--count-outline-hidden-chars ()
  "Sum character spans covered by outline invisibility overlays."
  (let ((chars 0))
    (dolist (ov (overlays-in (point-min) (point-max)))
      (when (eq (overlay-get ov 'invisible) 'outline)
        (setq chars (+ chars (- (overlay-end ov) (overlay-start ov))))))
    chars))

(defun xray-w1-03--flymake-backend (report-fn &rest args)
  "Deterministic Flymake backend generating 200 diagnostics on C buffer."
  (let ((recent (plist-get args :recent-changes)))
    (setq xray-w1-03--last-recent-changes (length recent)))
  (let ((matches nil)
        (diags nil)
        (idx 0))
    (save-excursion
      (save-restriction
        (widen)
        (goto-char (point-min))
        (let ((scan-iters 0)
              (prev-pt -1))
          (while (and (< scan-iters 500)
                      (not (eobp))
                      (> (point) prev-pt)
                      (re-search-forward
                       "^[ \t]*\\(?:static \\|DEFUN\\|struct \\|if (\\|return \\|[a-zA-Z_][a-zA-Z0-9_]* (\\)"
                       nil t))
            (setq scan-iters (1+ scan-iters)
                  prev-pt (point))
            (let* ((mstart (match-beginning 0))
                   (bol (save-excursion (back-to-indentation) (point)))
                   (eol (line-end-position))
                   (len (- eol bol)))
              (when (>= len 10)
                (push (list mstart bol (min eol (+ bol 12))) matches)))
            (forward-line 4)))))
    (setq matches (nreverse matches))
    (let* ((total-avail (length matches))
           (stride (max 1 (/ total-avail 200)))
           (pos-idx 0))
      (while (and (< idx 200) (< pos-idx total-avail))
        (let* ((entry (nth pos-idx matches))
               (mstart (nth 0 entry))
               (beg (nth 1 entry))
               (end (nth 2 entry))
               (lno (line-number-at-pos mstart))
               (mod5 (mod idx 5))
               (dtype (cond
                       ((= mod5 0) :error)
                       ((or (= mod5 1) (= mod5 2)) :warning)
                       (t :note)))
               (info (list "xray-c-lint"
                           (format "XC%03d" (1+ idx))
                           (format "Deterministic C check #%03d on line %d"
                                   (1+ idx) lno)))
               ;; Exercise both (line . col) conversion and explicit buffer offsets
               (diag (if (< idx 100)
                         (flymake-make-diagnostic
                          (current-buffer)
                          (cons lno nil)
                          nil
                          dtype
                          info
                          (list :check-id (1+ idx)))
                       (flymake-make-diagnostic
                        (current-buffer)
                        beg
                        end
                        dtype
                        info
                        (list :check-id (1+ idx))))))
          (push diag diags)
          (setq idx (1+ idx)
                pos-idx (+ pos-idx stride)))))
    (funcall report-fn (nreverse diags))))

(put 'xray-w1-03--flymake-backend 'flymake-always-safe t)

(defun xray-w1-03--c-enclosing-fn (pos)
  "Return the nearest preceding C symbol name from sorted imenu positions."
  (let ((found "top-level"))
    (dolist (entry xray-w1-03--c-imenu-sorted)
      (when (<= (car entry) pos)
        (setq found (cdr entry))))
    found))

(defun xray-w1-03--c-eldoc-fn (callback &rest _ignored)
  "Deterministic Eldoc provider for C symbols in xdisp.c slice."
  (let ((sym (or (thing-at-point 'symbol t)
                 (save-excursion
                   (back-to-indentation)
                   (thing-at-point 'symbol t)))))
    (when (and sym (> (length sym) 0))
      (let* ((encl (xray-w1-03--c-enclosing-fn (point)))
             (line-txt (string-trim
                        (buffer-substring-no-properties
                         (line-beginning-position)
                         (min (line-end-position)
                              (+ (line-beginning-position) 64))))))
        (funcall callback
                 (format "in %s | %s" encl line-txt)
                 :thing sym
                 :face 'font-lock-function-name-face)))))

;; Step 1: Load target package cluster (prog-mode, outline, imenu, flymake, eldoc)
(xray-run-step
 "step_1_load_code_intel_stack"
 (let ((before-feats (length features)))
   (require 'prog-mode)
   (require 'outline)
   (require 'imenu)
   (require 'flymake)
   (require 'eldoc)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'prog_mode_loaded (if (featurep 'prog-mode) t :json-false))
             (cons 'outline_loaded (if (featurep 'outline) t :json-false))
             (cons 'imenu_loaded (if (featurep 'imenu) t :json-false))
             (cons 'flymake_loaded (if (featurep 'flymake) t :json-false))
             (cons 'eldoc_loaded (if (featurep 'eldoc) t :json-false))
             (cons 'features_added delta)
             (cons 'key_deps_loaded
                   (list (cons 'cl_lib (if (featurep 'cl-lib) t :json-false))
                         (cons 'warnings (if (featurep 'warnings) t :json-false))
                         (cons 'thingatpt (if (featurep 'thingatpt) t :json-false))
                         (cons 'tabulated_list (if (featurep 'tabulated-list) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added
                        (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'keymaps_initialized t)))))))

;; Step 2: Open 256 KiB slice of emacs/src/xdisp.c in c-mode, build Imenu index, jump across 25 symbols
(xray-run-step
 "step_2_xdisp_imenu_index_and_jump"
 (let ((src (expand-file-name "emacs/src/xdisp.c"))
       (buf (generate-new-buffer "*xray-xdisp-c*"))
       (jump-hook-cnt 0)
       (jumps-done 0)
       (jumps-verified 0)
       (vp-beg nil)
       (vp-end nil)
       (menubar-ok nil)
       (menubar-items 0)
       (in-alist-ok nil))
   (setq xray-w1-03--c-buf buf)
   (with-current-buffer buf
     (insert-file-contents src nil 0 262144)
     (goto-char (point-max))
     (when (search-backward "\n" nil t)
       (delete-region (1+ (point)) (point-max)))
     (c-mode)
     (goto-char (point-min))
     (forward-line 499)
     (setq vp-beg (point))
     (save-excursion (forward-line 350) (setq vp-end (point)))
     (setq xray-w1-03--c-vp-beg vp-beg
           xray-w1-03--c-vp-end vp-end)
     (font-lock-ensure vp-beg vp-end)
     (setq-local imenu-auto-rescan nil)
     (let* ((raw-idx (imenu--make-index-alist t))
            (clean-raw (if (and raw-idx
                                (equal (car (car raw-idx))
                                       (car imenu--rescan-item)))
                           (cdr raw-idx)
                         raw-idx))
            (flat-idx (imenu--flatten-index-alist clean-raw t))
            (flat-count (length flat-idx))
            (stride (max 1 (/ flat-count 25)))
            (jump-fn (lambda () (setq jump-hook-cnt (1+ jump-hook-cnt))))
            (sorted-pos nil))
       (when (car flat-idx)
         (setq in-alist-ok
               (if (imenu--in-alist (car (car flat-idx)) clean-raw) t :json-false)))
       ;; Record sorted (pos . name) pairs for Step 5 context lookups
       (dolist (item flat-idx)
         (let ((pos (if (markerp (cdr item))
                        (marker-position (cdr item))
                      (cdr item))))
           (when (integerp pos)
             (push (cons pos (car item)) sorted-pos))))
       (setq xray-w1-03--c-imenu-sorted
             (sort sorted-pos (lambda (a b) (< (car a) (car b)))))
       ;; Jump to 25 real C definitions via `imenu`
       (add-hook 'imenu-after-jump-hook jump-fn nil t)
       (let ((k 0))
         (while (and (< jumps-done 25) (< k flat-count))
           (let* ((item (nth k flat-idx))
                  (target (if (markerp (cdr item))
                              (marker-position (cdr item))
                            (cdr item))))
             (imenu item)
             (setq jumps-done (1+ jumps-done))
             (when (and (integerp target) (= (point) target))
               (setq jumps-verified (1+ jumps-verified))))
           (setq k (+ k stride))))
       (remove-hook 'imenu-after-jump-hook jump-fn t)
       ;; Exercise menubar index creation & update, then clean up global hook
       (imenu-add-to-menubar "Index")
       (imenu-update-menubar)
       (setq menubar-ok (if (keymapp imenu--menubar-keymap) t :json-false)
             menubar-items (if (keymapp imenu--menubar-keymap)
                               (length (cdr imenu--menubar-keymap))
                             0))
       (remove-hook 'menu-bar-update-hook 'imenu-update-menubar)
       (let* ((fmt-entry (lambda (it)
                           (let ((p (if (markerp (cdr it))
                                        (marker-position (cdr it))
                                      (cdr it))))
                             (format "%s@L%d"
                                     (car it)
                                     (if (integerp p) (line-number-at-pos p) 0)))))
              (head-sample (mapcar fmt-entry
                                   (cl-subseq flat-idx 0 (min 8 flat-count))))
              (tail-sample (mapcar fmt-entry
                                   (last flat-idx (min 4 flat-count))))
              (snap (xray--buffer-snapshot vp-beg vp-end)))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list (cons 'derived_from_prog_mode
                                     (if (derived-mode-p 'prog-mode) t :json-false))
                               (cons 'imenu_raw_count (length clean-raw))
                               (cons 'imenu_flat_count flat-count)
                               (cons 'imenu_in_alist_found in-alist-ok)
                               (cons 'imenu_jumps_done jumps-done)
                               (cons 'imenu_jumps_verified jumps-verified)
                               (cons 'imenu_after_jump_hooks_fired jump-hook-cnt)
                               (cons 'menubar_keymap_ready menubar-ok)
                               (cons 'menubar_top_entries menubar-items)
                               (cons 'imenu_head_sample head-sample)
                               (cons 'imenu_tail_sample tail-sample))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'prog_mode_derived t)
                                   (cons 'syntax_table_used t)
                                   (cons 'regex_engine_used t)
                                   (cons 'markers_with_insertion_type t)
                                   (cons 'imenu_index_built t)
                                   (cons 'text_properties_active t))))))))))

;; Step 3: Build structured 380+ heading Outline document from emacs/lisp/org/org.el,
;; exercise Outline folding, navigation, Imenu jump, and visibility transitions
(xray-run-step
 "step_3_org_el_outline_fold_and_nav"
 (let ((src (expand-file-name "emacs/lisp/org/org.el"))
       (buf (generate-new-buffer "*xray-org-el-outline*"))
       (total-headings 0)
       (lvl1-cnt 0)
       (lvl2-cnt 0)
       (lvl3-cnt 0)
       (ov-after-sublevels2 0)
       (hidden-after-sublevels2 0)
       (ov-after-hide-other 0)
       (ov-after-show-all 0)
       (ov-after-hide-body 0)
       (vis-nav-headings nil)
       (same-level-headings nil)
       (up-heading-text nil)
       (org-mode-was-hidden nil)
       (org-mode-revealed nil)
       (org-imenu nil)
       (vp-beg nil)
       (vp-end nil))
   (unwind-protect
       (progn
         ;; Extract real section and definition hierarchy from org.el into an Outline buffer
         (with-temp-buffer
           (insert-file-contents src nil 0 218093)
           (goto-char (point-min))
           (let ((out-chunks nil)
                 (extract-iters 0)
                 (prev-pt -1))
             (while (and (< extract-iters 500)
                         (not (eobp))
                         (> (point) prev-pt)
                         (re-search-forward
                          "^\\(?:\\(;;;\\) \\([^\n]+\\)\\|\\(;;;;+\\) \\([^\n]+\\)\\|(\\(?:defun\\|defmacro\\|defcustom\\|defconst\\|defvar\\|defgroup\\|define-derived-mode\\)[ \t]+\\([^ \t\n()]+\\)\\)"
                          nil t))
               (setq extract-iters (1+ extract-iters)
                     prev-pt (point))
               (cond
                ((match-beginning 1)
                 (push (concat "* " (match-string-no-properties 2) "\n") out-chunks))
                ((match-beginning 3)
                 (push (concat "** " (match-string-no-properties 4) "\n") out-chunks))
                ((match-beginning 5)
                 (push (concat "*** " (match-string-no-properties 5) "\n") out-chunks)))
               (forward-line 1)
               (let ((body-cnt 0))
                 (while (and (< body-cnt 3)
                             (not (eobp))
                             (not (looking-at "^\\(?:;;;\\|(\\)")))
                   (let ((ln (buffer-substring-no-properties
                              (line-beginning-position) (line-end-position))))
                     (when (> (length ln) 0)
                       (push (concat "  " ln "\n") out-chunks)))
                   (forward-line 1)
                   (setq body-cnt (1+ body-cnt)))))
             (with-current-buffer buf
               (insert (mapconcat #'identity (nreverse out-chunks) "")))))
         (with-current-buffer buf
           (outline-mode)
           (setq-local imenu-auto-rescan nil)
           (goto-char (point-min))
           (when (search-forward "* Syntax Constants" nil t)
             (forward-line 0)
             (setq vp-beg (point)))
           (setq vp-beg (or vp-beg (point-min))
                 vp-end (min (point-max) (+ vp-beg 4000)))
           (font-lock-ensure vp-beg vp-end)
           ;; Enumerate all outline headings via `outline-map-region`
           (outline-map-region
            (lambda ()
              (let ((lvl (funcall outline-level)))
                (setq total-headings (1+ total-headings))
                (cond
                 ((= lvl 1) (setq lvl1-cnt (1+ lvl1-cnt)))
                 ((= lvl 2) (setq lvl2-cnt (1+ lvl2-cnt)))
                 ((>= lvl 3) (setq lvl3-cnt (1+ lvl3-cnt))))))
            (point-min) (point-max))
           ;; Build Imenu index while headings are visible
           (setq org-imenu (imenu--make-index-alist t))
           ;; Collapse to top 2 levels
           (outline-hide-sublevels 2)
           (setq ov-after-sublevels2 (xray-w1-03--count-outline-overlays)
                 hidden-after-sublevels2 (xray-w1-03--count-outline-hidden-chars))
           ;; Navigate across visible headings (bounded & forward-progress guarded)
           (goto-char (point-min))
           (let ((steps-left 10)
                 (prev-pt -1))
             (while (and (> steps-left 0) (not (eobp)) (> (point) prev-pt))
               (setq prev-pt (point))
               (outline-next-visible-heading 1)
               (when (outline-on-heading-p)
                 (push (string-trim
                        (buffer-substring-no-properties
                         (line-beginning-position) (line-end-position)))
                       vis-nav-headings))
               (setq steps-left (1- steps-left))))
           (setq vis-nav-headings (nreverse vis-nav-headings))
           ;; Same-level sibling navigation + up-heading under `* Syntax Constants`
           (goto-char (point-min))
           (when (search-forward "* Syntax Constants" nil t)
             (forward-line 0)
             (outline-next-visible-heading 1)
             (dotimes (_ 4)
               (unless (eobp)
                 (push (string-trim
                        (buffer-substring-no-properties
                         (line-beginning-position) (line-end-position)))
                       same-level-headings)
                 (ignore-errors (outline-forward-same-level 1))))
             (setq same-level-headings (nreverse same-level-headings))
             (ignore-errors (outline-backward-same-level 2))
             (ignore-errors (outline-up-heading 1))
             (setq up-heading-text
                   (string-trim
                    (buffer-substring-no-properties
                     (line-beginning-position) (line-end-position))))
             ;; Toggle children expand -> collapse -> show children
             (outline-toggle-children)
             (outline-toggle-children)
             (outline-show-children 1)
             (outline-show-entry))
           ;; Re-fold to sublevels 2, jump into hidden `*** org-mode` via Imenu, and reveal parents
           (outline-hide-sublevels 2)
           (let ((target (imenu--in-alist "*** org-mode" org-imenu)))
             (when target
               (imenu target)
               (setq org-mode-was-hidden
                     (if (outline-invisible-p (point)) t :json-false))
               (outline-show-entry-and-parents)
               (setq org-mode-revealed
                     (if (not (outline-invisible-p (point))) t :json-false))))
           ;; Exercise hide-other, show-all, hide-body, then restore sublevels 2 for snapshot
           (outline-hide-other)
           (setq ov-after-hide-other (xray-w1-03--count-outline-overlays))
           (outline-show-all)
           (setq ov-after-show-all (xray-w1-03--count-outline-overlays))
           (outline-hide-body)
           (setq ov-after-hide-body (xray-w1-03--count-outline-overlays))
           (outline-hide-sublevels 2)
           (let ((snap (xray--buffer-snapshot vp-beg vp-end)))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'total_outline_headings total-headings)
                                   (cons 'level_1_headings lvl1-cnt)
                                   (cons 'level_2_headings lvl2-cnt)
                                   (cons 'defun_level_headings lvl3-cnt)
                                   (cons 'overlays_after_hide_sublevels_2 ov-after-sublevels2)
                                   (cons 'hidden_chars_after_hide_sublevels_2 hidden-after-sublevels2)
                                   (cons 'overlays_after_hide_other ov-after-hide-other)
                                   (cons 'overlays_after_show_all ov-after-show-all)
                                   (cons 'overlays_after_hide_body ov-after-hide-body)
                                   (cons 'visible_nav_sample (cl-subseq vis-nav-headings 0 (min 6 (length vis-nav-headings))))
                                   (cons 'same_level_siblings same-level-headings)
                                   (cons 'up_heading_target up-heading-text)
                                   (cons 'imenu_target_was_hidden org-mode-was-hidden)
                                   (cons 'imenu_target_revealed org-mode-revealed))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'overlays_active t)
                                       (cons 'invisibility_spec_active t)
                                       (cons 'text_properties_active t)
                                       (cons 'regex_engine_used t)
                                       (cons 'outline_folding_verified t))))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 4: Run Flymake backend producing 200 diagnostics in xdisp.c, query/filter/navigate/list & incremental edit
(xray-run-step
 "step_4_flymake_200_diagnostics_and_navigation"
 (with-current-buffer xray-w1-03--c-buf
   (setq-local flymake-diagnostic-functions (list #'xray-w1-03--flymake-backend))
   (setq-local flymake-start-on-flymake-mode nil)
   (setq-local flymake-no-changes-timeout nil)
   (flymake-mode 1)
   (flymake-start nil t)
   (let* ((all-diags (flymake-diagnostics))
          (total-cnt (length all-diags))
          (err-cnt 0)
          (warn-cnt 0)
          (note-cnt 0)
          (slice-cnt (length (flymake-diagnostics
                              (point-min)
                              (min (point-max) (+ (point-min) 65536)))))
          (reporting (mapcar #'symbol-name (flymake-reporting-backends)))
          (disabled (flymake-disabled-backends))
          (nav-lines nil)
          (err-nav-lines nil)
          (diag-buf-entries 0)
          (diag-buf-sample nil)
          (ml-err-txt nil)
          (ml-warn-txt nil)
          (ml-note-txt nil)
          (post-edit-cnt 0))
     (dolist (d all-diags)
       (pcase (flymake-diagnostic-type d)
         (:error (setq err-cnt (1+ err-cnt)))
         (:warning (setq warn-cnt (1+ warn-cnt)))
         (:note (setq note-cnt (1+ note-cnt)))))
     (setq ml-err-txt (cadr (cadr (flymake--mode-line-counter :error)))
           ml-warn-txt (cadr (cadr (flymake--mode-line-counter :warning)))
           ml-note-txt (cadr (cadr (flymake--mode-line-counter :note))))
     ;; Navigate all diagnostics and :error-filtered diagnostics
     (goto-char (point-min))
     (dotimes (_ 10)
       (flymake-goto-next-error 1 nil nil)
       (push (line-number-at-pos) nav-lines))
     (setq nav-lines (nreverse nav-lines))
     (goto-char (point-min))
     (dotimes (_ 5)
       (flymake-goto-next-error 1 '(:error) nil)
       (push (line-number-at-pos) err-nav-lines))
     (flymake-goto-prev-error 1 '(:warning :error) nil)
     (push (line-number-at-pos) err-nav-lines)
     (setq err-nav-lines (nreverse err-nav-lines))
     ;; Open diagnostics listing buffer and inspect tabulated entries
     (save-window-excursion
       (flymake-show-buffer-diagnostics nil))
     (let ((dbuf (get-buffer (flymake--diagnostics-buffer-name))))
       (when (buffer-live-p dbuf)
         (with-current-buffer dbuf
           (setq diag-buf-entries
                 (if (listp tabulated-list-entries)
                     (length tabulated-list-entries)
                   0))
           (goto-char (point-min))
           (dotimes (_ 4)
             (unless (eobp)
               (push (string-trim
                      (buffer-substring-no-properties
                       (line-beginning-position) (line-end-position)))
                     diag-buf-sample)
               (forward-line 1)))
           (setq diag-buf-sample (nreverse diag-buf-sample)))
         (kill-buffer dbuf)))
     ;; Perform 5 small deterministic edits to trigger `flymake-after-change-function` & re-check
     (add-hook 'after-change-functions #'xray--after-change-hook nil t)
     (dotimes (i 5)
       (goto-char (+ xray-w1-03--c-vp-beg (* i 80)))
       (end-of-line)
       (insert (format " /* fm-%d */" i)))
     (remove-hook 'after-change-functions #'xray--after-change-hook t)
     (flymake-start nil t)
     (setq post-edit-cnt (length (flymake-diagnostics)))
     (let* ((oneliners (mapcar (lambda (d) (flymake-diagnostic-oneliner d t))
                               (cl-subseq (flymake-diagnostics) 0 (min 4 post-edit-cnt))))
            (snap (xray--buffer-snapshot xray-w1-03--c-vp-beg xray-w1-03--c-vp-end)))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'diagnostics_total total-cnt)
                             (cons 'diagnostics_after_edit post-edit-cnt)
                             (cons 'diagnostics_first_64k slice-cnt)
                             (cons 'error_count err-cnt)
                             (cons 'warning_count warn-cnt)
                             (cons 'note_count note-cnt)
                             (cons 'mode_line_counters (list ml-err-txt ml-warn-txt ml-note-txt))
                             (cons 'reporting_backends reporting)
                             (cons 'disabled_backends_count (length disabled))
                             (cons 'recent_changes_passed xray-w1-03--last-recent-changes)
                             (cons 'goto_next_lines nav-lines)
                             (cons 'goto_error_filter_lines err-nav-lines)
                             (cons 'diagnostics_buffer_entries diag-buf-entries)
                             (cons 'diagnostics_buffer_sample diag-buf-sample)
                             (cons 'diagnostic_oneliners_sample oneliners))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'overlays_active t)
                                 (cons 'flymake_backend_reported t)
                                 (cons 'tabulated_list_rendered t)
                                 (cons 'after_change_tracking t)))))))))

;; Step 5: Compose Eldoc + Flymake in xdisp.c, query Eldoc across seq.el, write report, and clean up
(xray-run-step
 "step_5_eldoc_compose_with_flymake_and_elisp"
 (require 'seq)
 (let ((seq-src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (seq-buf (generate-new-buffer "*xray-seq-el*"))
       (out-file (expand-file-name "w1_03_code_intel_report.txt" xray-out-dir))
       (c-eldoc-msgs nil)
       (c-doc-buf-lens nil)
       (elisp-eldoc-msgs nil)
       (elisp-doc-buf-lens nil)
       (cmd-add-ok nil)
       (cmd-rem-ok nil)
       (report-bytes 0)
       (report-sha nil))
   (unwind-protect
       (progn
         ;; Part A: Eldoc composed with Flymake diagnostics in *xray-xdisp-c*
         (with-current-buffer xray-w1-03--c-buf
           (add-hook 'eldoc-documentation-functions #'xray-w1-03--c-eldoc-fn nil t)
           (setq-local eldoc-documentation-strategy #'eldoc-documentation-compose)
           (eldoc-mode 1)
           (goto-char (point-min))
           (dotimes (_ 20)
             (flymake-goto-next-error 1 nil nil)
             (setq eldoc-last-message nil)
             (let ((inhibit-message t))
               (save-window-excursion
                 (eldoc-print-current-symbol-info t)))
             (when (stringp eldoc-last-message)
               (push eldoc-last-message c-eldoc-msgs))
             (when (buffer-live-p eldoc--doc-buffer)
               (push (buffer-size eldoc--doc-buffer) c-doc-buf-lens)))
           (setq c-eldoc-msgs (nreverse c-eldoc-msgs)
                 c-doc-buf-lens (nreverse c-doc-buf-lens)))

         ;; Part B: Eldoc in emacs-lisp-mode across real call sites in seq.el
         (with-current-buffer seq-buf
           (insert-file-contents seq-src)
           (emacs-lisp-mode)
           (setq-local eldoc-documentation-strategy #'eldoc-documentation-compose-eagerly)
           (eldoc-mode 1)
           (eldoc-add-command 'xray-w1-03-dummy-cmd)
           (setq cmd-add-ok (if (eldoc--message-command-p 'xray-w1-03-dummy-cmd) t :json-false))
           (eldoc-remove-command 'xray-w1-03-dummy-cmd)
           (setq cmd-rem-ok (if (not (eldoc--message-command-p 'xray-w1-03-dummy-cmd)) t :json-false))
           (font-lock-ensure (point-min) (point-max))
           (goto-char (point-min))
           (let ((sites 0))
             (while (and (< sites 30)
                         (re-search-forward
                          "(\\(seq-[a-z-]+\\|cl-defgeneric\\|defun\\|mapc\\|length\\|elt\\|let\\)[ \t]+"
                          nil t))
               (setq eldoc-last-message nil)
               (let ((inhibit-message t))
                 (save-window-excursion
                   (eldoc-print-current-symbol-info t)))
               (when (stringp eldoc-last-message)
                 (push eldoc-last-message elisp-eldoc-msgs))
               (when (buffer-live-p eldoc--doc-buffer)
                 (push (buffer-size eldoc--doc-buffer) elisp-doc-buf-lens))
               (setq sites (1+ sites))))
           (setq elisp-eldoc-msgs (nreverse elisp-eldoc-msgs)
                 elisp-doc-buf-lens (nreverse elisp-doc-buf-lens))

           ;; Write deterministic combined report to xray-out-dir
           (with-temp-buffer
             (insert "=== C+Flymake Eldoc Samples ===\n")
             (dolist (m (cl-subseq c-eldoc-msgs 0 (min 5 (length c-eldoc-msgs))))
               (insert m "\n"))
             (insert "\n=== Elisp Eldoc Samples ===\n")
             (dolist (m (cl-subseq elisp-eldoc-msgs 0 (min 8 (length elisp-eldoc-msgs))))
               (insert m "\n"))
             (write-region (point-min) (point-max) out-file nil 'silent)
             (setq report-bytes (buffer-size)
                   report-sha (secure-hash 'sha256 (current-buffer))))

           (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 3500))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'c_flymake_eldoc_count (length c-eldoc-msgs))
                                   (cons 'c_eldoc_sample
                                         (cl-subseq c-eldoc-msgs 0 (min 4 (length c-eldoc-msgs))))
                                   (cons 'c_doc_buffer_sizes
                                         (cl-subseq c-doc-buf-lens 0 (min 5 (length c-doc-buf-lens))))
                                   (cons 'elisp_eldoc_count (length elisp-eldoc-msgs))
                                   (cons 'elisp_eldoc_sample
                                         (cl-subseq elisp-eldoc-msgs 0 (min 6 (length elisp-eldoc-msgs))))
                                   (cons 'elisp_doc_buffer_sizes
                                         (cl-subseq elisp-doc-buf-lens 0 (min 5 (length elisp-doc-buf-lens))))
                                   (cons 'eldoc_command_add_ok cmd-add-ok)
                                   (cons 'eldoc_command_remove_ok cmd-rem-ok)
                                   (cons 'report_bytes report-bytes)
                                   (cons 'report_sha256 report-sha))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'eldoc_compose_active t)
                                       (cons 'flymake_eldoc_bridge t)
                                       (cons 'syntax_table_used t)
                                       (cons 'text_properties_active t)
                                       (cons 'disk_io_write t))))))))
     ;; Clean up scenario buffers
     (when (buffer-live-p xray-w1-03--c-buf)
       (with-current-buffer xray-w1-03--c-buf
         (flymake-mode -1)
         (eldoc-mode -1))
       (kill-buffer xray-w1-03--c-buf))
     (when (buffer-live-p seq-buf)
       (kill-buffer seq-buf))
     (when (buffer-live-p eldoc--doc-buffer)
       (kill-buffer eldoc--doc-buffer)))))
;;; w1_03_imenu_flymake_eldoc_outline.el ends here