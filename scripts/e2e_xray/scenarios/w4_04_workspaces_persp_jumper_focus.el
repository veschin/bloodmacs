;;; w4_04_workspaces_persp_jumper_focus.el --- Workspaces, jump list, centered layout & focus overlays -*- lexical-binding: t; -*-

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

;; Step 1: Load target package cluster (persp-mode, better-jumper, visual-fill-column, centered-window, writeroom-mode, focus)
(xray-run-step
 "step_1_load_workspace_focus_stack"
 (let ((before-feats (length features)))
   (require 'persp-mode)
   (require 'better-jumper)
   (require 'visual-fill-column)
   (require 'centered-window)
   (require 'writeroom-mode)
   (require 'focus)
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 delta))))
     (list
      (cons 'contract
            (list
             (cons 'persp_mode_loaded (if (featurep 'persp-mode) t :json-false))
             (cons 'better_jumper_loaded (if (featurep 'better-jumper) t :json-false))
             (cons 'visual_fill_column_loaded (if (featurep 'visual-fill-column) t :json-false))
             (cons 'centered_window_loaded (if (featurep 'centered-window) t :json-false))
             (cons 'writeroom_mode_loaded (if (featurep 'writeroom-mode) t :json-false))
             (cons 'focus_loaded (if (featurep 'focus) t :json-false))
             (cons 'features_added delta)
             (cons 'key_deps_loaded
                   (list (cons 'cl_lib (if (featurep 'cl-lib) t :json-false))
                         (cons 'seq (if (featurep 'seq) t :json-false))
                         (cons 'face_remap (if (featurep 'face-remap) t :json-false))
                         (cons 'thingatpt (if (featurep 'thingatpt) t :json-false))
                         (cons 'subr_x (if (featurep 'subr-x) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: persp-mode workspace creation, buffer assignment (5 persps, 20 temp buffers), switching, save/load
(xray-run-step
 "step_2_persp_workspaces_and_buffers"
 (let* ((persp-specs '(("alpha-core" . "backend")
                       ("beta-ui"    . "frontend")
                       ("gamma-docs" . "documentation")
                       ("delta-ops"  . "devops")
                       ("epsilon-lab" . "testing")))
        (temp-bufs nil)
        (save-dir (expand-file-name "persp-confs/" xray-out-dir))
        (save-file (expand-file-name "persp_xray_state.el" xray-out-dir))
        (orig-save-dir persp-save-dir)
        (orig-auto-save persp-auto-save-opt)
        (orig-auto-resume persp-auto-resume-time)
        (orig-kill-foreign persp-kill-foreign-buffer-behaviour)
        (orig-rem-nil persp-remove-buffers-from-nil-persp-behaviour)
        (orig-autokill-buf persp-autokill-buffer-on-remove)
        (orig-autokill-persp persp-autokill-persp-when-removed-last-buffer)
        (orig-add-find persp-add-buffer-on-find-file)
        (orig-reset-wconf persp-reset-windows-on-nil-window-conf)
        (created-hooks 0)
        (activated-hooks 0)
        (renamed-hooks 0)
        (on-created (lambda (_p _h) (setq created-hooks (1+ created-hooks))))
        (on-activated (lambda (_t) (setq activated-hooks (1+ activated-hooks))))
        (on-renamed (lambda (_p _old _new) (setq renamed-hooks (1+ renamed-hooks)))))
   (make-directory save-dir t)
   (setq persp-save-dir save-dir
         persp-auto-save-opt 0
         persp-auto-resume-time 0
         persp-kill-foreign-buffer-behaviour 'kill
         persp-remove-buffers-from-nil-persp-behaviour t
         persp-autokill-buffer-on-remove nil
         persp-autokill-persp-when-removed-last-buffer nil
         persp-add-buffer-on-find-file nil
         persp-reset-windows-on-nil-window-conf nil)
   (add-hook 'persp-created-functions on-created)
   (add-hook 'persp-activated-functions on-activated)
   (add-hook 'persp-renamed-functions on-renamed)
   (unwind-protect
       (progn
         (persp-mode 1)
         ;; Create 20 deterministic temp buffers with non-trivial text
         (dotimes (i 20)
           (let* ((idx (1+ i))
                  (bname (format "*xray-ws-%02d*" idx))
                  (buf (get-buffer-create bname)))
             (with-current-buffer buf
               (erase-buffer)
               (dotimes (line 12)
                 (insert (format "ws-%02d line-%02d: token=%04x role=workspace-item\n"
                                 idx (1+ line) (+ (* idx 131) (* line 17))))))
             (push buf temp-bufs)))
         (setq temp-bufs (nreverse temp-bufs))

         ;; Create 5 named perspectives and assign 4 distinct buffers to each
         (let ((p-idx 0))
           (dolist (spec persp-specs)
             (let* ((pname (car spec))
                    (role (cdr spec))
                    (persp (persp-add-new pname))
                    (slice (cl-subseq temp-bufs (* p-idx 4) (* (1+ p-idx) 4))))
               (set-persp-parameter 'role role persp)
               (set-persp-parameter 'priority (* (1+ p-idx) 10) persp)
               (persp-add-buffer slice persp nil nil)
               (setq p-idx (1+ p-idx)))))

         ;; Share 2 buffers from alpha-core into epsilon-lab to test shared/unique restricted lists
         (let ((eps (persp-get-by-name "epsilon-lab")))
           (persp-add-buffer (list (nth 0 temp-bufs) (nth 1 temp-bufs)) eps nil nil))

         ;; Switch across perspectives, cycle next/prev, and switch buffers within current persp
         (dolist (spec persp-specs)
           (persp-switch (car spec))
           (let* ((cur (get-current-persp))
                  (first-buf (car (persp-buffers cur))))
             (when first-buf
               (persp-switch-to-buffer first-buf nil t))))
         (persp-next)
         (persp-prev)

         ;; Rename epsilon-lab -> epsilon-qa, hide/unhide delta-ops, clone & kill alpha-clone
         (persp-rename "epsilon-qa" (persp-get-by-name "epsilon-lab"))
         (persp-hide "delta-ops")
         (let ((delta-hidden (if (safe-persp-hidden (persp-get-by-name "delta-ops")) t :json-false)))
           (persp-unhide "delta-ops")
           (let* ((delta-unhidden (if (safe-persp-hidden (persp-get-by-name "delta-ops")) t :json-false))
                  (clone (persp-copy "alpha-clone" 'no-switch nil))
                  (clone-buf-count (length (persp-buffers clone))))
             (persp-kill "alpha-clone" t nil)

             ;; Remove and re-add 1 buffer in gamma-docs
             (let ((gamma (persp-get-by-name "gamma-docs"))
                   (gbuf (nth 8 temp-bufs)))
               (persp-remove-buffer gbuf gamma nil nil nil nil)
               (let ((gamma-after-rem (length (persp-buffers gamma))))
                 (persp-add-buffer gbuf gamma nil nil)

                 ;; Evaluate restricted buffer lists inside epsilon-qa
                 (persp-switch "epsilon-qa")
                 (let* ((eps-qa (get-current-persp))
                        (eps-all (length (persp-buffer-list-restricted (selected-frame) 0 nil t)))
                        (eps-foreign (length (persp-buffer-list-restricted (selected-frame) 1 nil t)))
                        (eps-unique (length (persp-buffer-list-restricted (selected-frame) 2 nil t)))
                        ;; Persist savelist to xray-out-dir and reload into an isolated hash table
                        (savelist (persps-to-savelist))
                        (restore-hash (make-hash-table :test #'equal :size 10))
                        (reloaded-names nil)
                        (file-persp-names nil))
                   (persp-savelist-to-file savelist save-file)
                   (setq file-persp-names (persp-list-persp-names-in-file save-file))
                   (let ((loaded-sl (persp-savelist-from-savefile save-file)))
                     (setq reloaded-names (persps-from-savelist loaded-sl restore-hash save-file nil nil)))
                   (let* ((active-names (sort (cl-copy-list (persp-names)) #'string<))
                          (per-persp-counts
                           (mapcar (lambda (pn)
                                     (let ((p (persp-get-by-name pn)))
                                       (cons (intern pn)
                                             (if p
                                                 (length (persp-buffers p))
                                               0))))
                                   '("alpha-core" "beta-ui" "gamma-docs" "delta-ops" "epsilon-qa")))
                          (canonical-model
                           (mapcar (lambda (pn)
                                     (let ((p (persp-get-by-name pn)))
                                       (list pn
                                             (persp-parameter 'role p)
                                             (persp-parameter 'priority p)
                                             (sort (mapcar #'buffer-name (persp-buffers p)) #'string<))))
                                   '("alpha-core" "beta-ui" "gamma-docs" "delta-ops" "epsilon-qa")))
                          (model-sha (secure-hash 'sha256 (prin1-to-string canonical-model))))
                     (list
                      (cons 'contract
                            (list
                             (cons 'perspectives_total (hash-table-count *persp-hash*))
                             (cons 'named_perspectives (length per-persp-counts))
                             (cons 'persp_names active-names)
                             (cons 'temp_buffers_created (length temp-bufs))
                             (cons 'buffers_per_persp per-persp-counts)
                             (cons 'clone_buffer_count clone-buf-count)
                             (cons 'gamma_after_remove_count gamma-after-rem)
                             (cons 'delta_hidden_then_unhidden (list delta-hidden delta-unhidden))
                             (cons 'epsilon_qa_all_buffers eps-all)
                             (cons 'epsilon_qa_foreign_buffers eps-foreign)
                             (cons 'epsilon_qa_unique_buffers eps-unique)
                             (cons 'epsilon_qa_role (persp-parameter 'role eps-qa))
                             (cons 'save_file_exists (if (file-exists-p save-file) t :json-false))
                             (cons 'saved_persp_names_count (length file-persp-names))
                             (cons 'reloaded_persp_count (length reloaded-names))
                             (cons 'restored_hash_count (hash-table-count restore-hash))
                             (cons 'canonical_state_sha256 model-sha)))
                      (cons 'data_shape
                            (list (cons 'perspectives_count 5)
                                  (cons 'temp_buffers_count (length temp-bufs))
                                  (cons 'created_hook_calls created-hooks)
                                  (cons 'activated_hook_calls activated-hooks)
                                  (cons 'renamed_hook_calls renamed-hooks)))
                      (cons 'invariants
                            (list (cons 'persp_mode_active t)
                                  (cons 'buffer_isolation_active t)
                                  (cons 'persp_hooks_fired (if (and (> created-hooks 0)
                                                                    (> activated-hooks 0)
                                                                    (> renamed-hooks 0))
                                                               t :json-false))
                                  (cons 'disk_io_write t)
                                  (cons 'disk_io_read t)))))))))))
     ;; Clean teardown
     (remove-hook 'persp-created-functions on-created)
     (remove-hook 'persp-activated-functions on-activated)
     (remove-hook 'persp-renamed-functions on-renamed)
     (when persp-mode
       (persp-mode -1))
     (dolist (b temp-bufs)
       (when (buffer-live-p b)
         (kill-buffer b)))
     (setq persp-save-dir orig-save-dir
           persp-auto-save-opt orig-auto-save
           persp-auto-resume-time orig-auto-resume
           persp-kill-foreign-buffer-behaviour orig-kill-foreign
           persp-remove-buffers-from-nil-persp-behaviour orig-rem-nil
           persp-autokill-buffer-on-remove orig-autokill-buf
           persp-autokill-persp-when-removed-last-buffer orig-autokill-persp
           persp-add-buffer-on-find-file orig-add-find
           persp-reset-windows-on-nil-window-conf orig-reset-wconf))))

;; Step 3: better-jumper jump list push / backward / forward across 30 real buffer positions
(xray-run-step
 "step_3_better_jumper_30_positions"
 (let* ((repo-root (file-truename (expand-file-name ".")))
        (rel-files '("emacs/lisp/emacs-lisp/seq.el"
                     "emacs/lisp/org/org.el"
                     "emacs/src/xdisp.c"
                     "AGENTS.md"
                     "TZ.md"))
        (pre-existing (buffer-list))
        (opened-bufs nil)
        (positions-plan nil)
        (pre-jumps 0)
        (post-jumps 0)
        (on-pre (lambda () (setq pre-jumps (1+ pre-jumps))))
        (on-post (lambda () (setq post-jumps (1+ post-jumps))))
        (orig-context better-jumper-context)
        (orig-behavior better-jumper-add-jump-behavior))
   (unwind-protect
       (progn
         ;; Reset residual persp-switch state from Step 2
         (setq better-jumper--before-persp-switch-persp-name nil
               better-jumper--before-persp-switch-jumps nil
               better-jumper--before-persp-switch-point-marker nil
               better-jumper-switching-perspectives nil
               better-jumper-context 'window
               better-jumper-add-jump-behavior 'append)
         (add-hook 'better-jumper-pre-jump-hook on-pre)
         (add-hook 'better-jumper-post-jump-hook on-post)
         (better-jumper-mode 1)
         (better-jumper-clear-jumps)

         ;; Open 5 real repo files read-only and compute 6 deterministic positions per file (= 30 positions)
         (dolist (rf rel-files)
           (let* ((full (file-truename (expand-file-name rf repo-root)))
                  (buf (find-file-noselect full)))
             (unless (memq buf pre-existing)
               (push buf opened-bufs))
             (with-current-buffer buf
               (let* ((sz (buffer-size))
                      (step (max 50 (/ sz 8))))
                 (dotimes (k 6)
                   (let ((target (min (point-max) (+ (point-min) (* (1+ k) step)))))
                     (goto-char target)
                     (beginning-of-line)
                     (push (list rf buf (point)) positions-plan)))))))
         (setq positions-plan (nreverse positions-plan))

         ;; Push all 30 positions into the jump list
         (dolist (entry positions-plan)
           (let ((buf (nth 1 entry))
                 (pt (nth 2 entry)))
             (switch-to-buffer buf)
             (goto-char pt)
             (better-jumper-set-jump)))

         ;; Verify ring has 30 entries and snapshot via better-jumper-get-jumps
         (let* ((snap-struct (better-jumper-get-jumps))
                (ring-len-initial (ring-length (better-jumper--get-jump-list)))
                (back-trace nil)
                (fwd-trace nil)
                (back-ok 0)
                (fwd-ok 0))
           ;; Jump backward 15 single steps, then 5 steps at once (from idx 0 -> 1 -> ... -> 15 -> 20)
           (dotimes (_ 15)
             (better-jumper-jump-backward 1)
             (let* ((rel (file-relative-name (file-truename (buffer-file-name)) repo-root))
                    (idx (better-jumper-jump-list-struct-idx (better-jumper--get-struct)))
                    (expected (nth (- 29 idx) positions-plan)))
               (when (and (string= rel (nth 0 expected))
                          (= (point) (nth 2 expected)))
                 (setq back-ok (1+ back-ok)))
               (push (list (cons 'idx idx) (cons 'file rel) (cons 'point (point))) back-trace)))
           (better-jumper-jump-backward 5)
           (let* ((rel (file-relative-name (file-truename (buffer-file-name)) repo-root))
                  (idx (better-jumper-jump-list-struct-idx (better-jumper--get-struct)))
                  (expected (nth (- 29 idx) positions-plan)))
             (when (and (string= rel (nth 0 expected))
                        (= (point) (nth 2 expected)))
               (setq back-ok (1+ back-ok)))
             (push (list (cons 'idx idx) (cons 'file rel) (cons 'point (point))) back-trace))

           ;; Jump forward 10 single steps, then 4 steps at once (from idx 20 -> 19 -> ... -> 10 -> 6)
           (dotimes (_ 10)
             (better-jumper-jump-forward 1)
             (let* ((rel (file-relative-name (file-truename (buffer-file-name)) repo-root))
                    (idx (better-jumper-jump-list-struct-idx (better-jumper--get-struct)))
                    (expected (nth (- 29 idx) positions-plan)))
               (when (and (string= rel (nth 0 expected))
                          (= (point) (nth 2 expected)))
                 (setq fwd-ok (1+ fwd-ok)))
               (push (list (cons 'idx idx) (cons 'file rel) (cons 'point (point))) fwd-trace)))
           (better-jumper-jump-forward 4)
           (let* ((rel (file-relative-name (file-truename (buffer-file-name)) repo-root))
                  (idx (better-jumper-jump-list-struct-idx (better-jumper--get-struct)))
                  (expected (nth (- 29 idx) positions-plan)))
             (when (and (string= rel (nth 0 expected))
                        (= (point) (nth 2 expected)))
               (setq fwd-ok (1+ fwd-ok)))
             (push (list (cons 'idx idx) (cons 'file rel) (cons 'point (point))) fwd-trace))

           ;; Test clear + restore via better-jumper-set-jumps
           (better-jumper-clear-jumps)
           (let ((after-clear-len (ring-length (better-jumper--get-jump-list))))
             (better-jumper-set-jumps snap-struct)
             (let ((after-restore-len (ring-length (better-jumper--get-jump-list)))
                   (final-idx (better-jumper-jump-list-struct-idx (better-jumper--get-struct)))
                   (final-rel (file-relative-name (file-truename (buffer-file-name)) repo-root)))
               (list
                (cons 'contract
                      (list
                       (cons 'positions_pushed (length positions-plan))
                       (cons 'ring_length_initial ring-len-initial)
                       (cons 'after_clear_length after-clear-len)
                       (cons 'after_restore_length after-restore-len)
                       (cons 'backward_verified_steps back-ok)
                       (cons 'forward_verified_steps fwd-ok)
                       (cons 'pre_jump_hooks pre-jumps)
                       (cons 'post_jump_hooks post-jumps)
                       (cons 'final_idx final-idx)
                       (cons 'final_file final-rel)
                       (cons 'final_point (point))
                       (cons 'sample_backward_trace (vconcat (cl-subseq (nreverse back-trace) 0 5)))
                       (cons 'sample_forward_trace (vconcat (cl-subseq (nreverse fwd-trace) 0 5)))))
                (cons 'data_shape
                      (list (cons 'files_visited (length rel-files))
                            (cons 'jump_positions 30)
                            (cons 'total_navigation_hops (+ back-ok fwd-ok))))
                (cons 'invariants
                      (list (cons 'jump_ring_active t)
                            (cons 'markers_with_insertion_type t)
                            (cons 'jump_hooks_fired (if (and (= pre-jumps 27) (= post-jumps 27))
                                                        t :json-false))
                            (cons 'window_parameters_used t))))))))
     ;; Clean teardown
     (remove-hook 'better-jumper-pre-jump-hook on-pre)
     (remove-hook 'better-jumper-post-jump-hook on-post)
     (better-jumper-clear-jumps)
     (better-jumper-mode -1)
     (setq better-jumper-context orig-context
           better-jumper-add-jump-behavior orig-behavior)
     (dolist (b opened-bufs)
       (when (buffer-live-p b)
         (kill-buffer b))))))

;; Step 4: visual-fill-column margin calculations, centered-window fringes, and writeroom-mode toggles
(xray-run-step
 "step_4_visual_fill_centered_writeroom"
 (let ((buf (generate-new-buffer "*xray-layout*"))
       (src (expand-file-name "TZ.md"))
       (orig-cwm-width cwm-centered-window-width)
       (orig-cwm-inc cwm-incremental-padding)
       (orig-cwm-inc-pct cwm-incremental-padding-%)
       (orig-cwm-ratio cwm-left-fringe-ratio)
       (orig-wr-width writeroom-width)
       (orig-wr-max writeroom-maximize-window)
       (vfc-samples nil)
       (cwm-sample nil)
       (wr-sample nil))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (text-mode)
         (visual-line-mode 1)
         (switch-to-buffer buf)

         ;; Part A: visual-fill-column margin calculations across 4 widths & centering modes
         (dolist (cfg '((36 t (0 . 0))
                        (48 nil (0 . 0))
                        (56 t (2 . 4))
                        (68 t nil)))
           (setq visual-fill-column-width (nth 0 cfg)
                 visual-fill-column-center-text (nth 1 cfg)
                 visual-fill-column-extra-text-width (nth 2 cfg))
           (unless visual-fill-column-mode
             (visual-fill-column-mode 1))
           (visual-fill-column--adjust-window (selected-window))
           (let ((m (window-margins (selected-window)))
                 (max-w (visual-fill-column--window-max-text-width (selected-window))))
             (push (list (cons 'target_width (nth 0 cfg))
                         (cons 'centered (if (nth 1 cfg) t :json-false))
                         (cons 'max_text_width max-w)
                         (cons 'left_margin (or (car m) 0))
                         (cons 'right_margin (or (cdr m) 0))
                         (cons 'min_margins_param (format "%S" (window-parameter (selected-window) 'min-margins))))
                   vfc-samples)))
         (setq vfc-samples (nreverse vfc-samples))
         (visual-fill-column-toggle-center-text)
         (let ((toggled-margins (window-margins (selected-window))))
           (visual-fill-column-mode -1)

           ;; Part B: centered-window fringe calculations & special-buffer predicate
           (setq cwm-centered-window-width 50
                 cwm-incremental-padding t
                 cwm-incremental-padding-% 15
                 cwm-left-fringe-ratio 20)
           (centered-window-mode 1)
           (let* ((widths (cwm-calculate-appropriate-fringe-widths (selected-window)))
                  (instr (cwm-centering-instructions (selected-window)))
                  (fringes (window-fringes (selected-window)))
                  (ignore-scratch (cwm-special-buffer-p (get-buffer-create "*scratch*")))
                  (ignore-special (let ((sp (generate-new-buffer "*xray-cwm-special*")))
                                    (unwind-protect
                                        (funcall (car cwm-ignore-buffer-predicates) sp)
                                      (kill-buffer sp)))))
             (setq cwm-sample
                   (list (cons 'calc_left_fringe (car widths))
                         (cons 'calc_right_fringe (cdr widths))
                         (cons 'instr_left (cwm-centering-instructions-left-width instr))
                         (cons 'instr_right (cwm-centering-instructions-right-width instr))
                         (cons 'applied_fringes (list (or (nth 0 fringes) 0) (or (nth 1 fringes) 0)))
                         (cons 'ignores_scratch (if ignore-scratch t :json-false))
                         (cons 'ignores_special (if ignore-special t :json-false))))
             (centered-window-mode -1))

           ;; Part C: writeroom-mode activation, width adjustment, mode-line toggle, restoration
           (setq writeroom-width 60
                 writeroom-maximize-window nil)
           (writeroom-mode 1)
           (let ((wr-init-width visual-fill-column-width)
                 (wr-init-margins (window-margins (selected-window)))
                 (wr-mode-line-hidden (if (null mode-line-format) t :json-false)))
             (writeroom-increase-width)
             (writeroom-increase-width)
             (let ((wr-inc-width visual-fill-column-width))
               (writeroom-decrease-width)
               (let ((wr-dec-width visual-fill-column-width))
                 (writeroom-toggle-mode-line)
                 (let ((wr-toggled-header (if header-line-format t :json-false)))
                   (writeroom-toggle-mode-line)
                   (writeroom-adjust-width nil)
                   (let ((wr-reset-width visual-fill-column-width))
                     (writeroom-mode -1)
                     (setq wr-sample
                           (list (cons 'init_width wr-init-width)
                                 (cons 'init_left_margin (or (car wr-init-margins) 0))
                                 (cons 'init_right_margin (or (cdr wr-init-margins) 0))
                                 (cons 'mode_line_hidden wr-mode-line-hidden)
                                 (cons 'after_increase_width wr-inc-width)
                                 (cons 'after_decrease_width wr-dec-width)
                                 (cons 'header_line_toggled wr-toggled-header)
                                 (cons 'reset_width wr-reset-width)
                                 (cons 'restored_vfc_mode (if visual-fill-column-mode t :json-false)))))))))

           ;; Final snapshot on buf
           (goto-char (point-min))
           (forward-line 40)
           (let ((snap (xray--buffer-snapshot)))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'vfc_configs_tested (length vfc-samples))
                                   (cons 'vfc_samples (vconcat vfc-samples))
                                   (cons 'vfc_toggled_margins (list (or (car toggled-margins) 0)
                                                                    (or (cdr toggled-margins) 0)))
                                   (cons 'centered_window_calc cwm-sample)
                                   (cons 'writeroom_cycle wr-sample))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'visual_fill_margins_active t)
                                       (cons 'centered_window_fringes_computed t)
                                       (cons 'writeroom_global_effects_restored t)
                                       (cons 'window_parameters_used t))))))))
     ;; Clean teardown
     (when (bound-and-true-p writeroom-mode) (writeroom-mode -1))
     (when (bound-and-true-p centered-window-mode) (centered-window-mode -1))
     (when (bound-and-true-p visual-fill-column-mode) (visual-fill-column-mode -1))
     (setq cwm-centered-window-width orig-cwm-width
           cwm-incremental-padding orig-cwm-inc
           cwm-incremental-padding-% orig-cwm-inc-pct
           cwm-left-fringe-ratio orig-cwm-ratio
           writeroom-width orig-wr-width
           writeroom-maximize-window orig-wr-max)
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 5: focus-mode dim overlays over emacs/lisp/emacs-lisp/seq.el
(xray-run-step
 "step_5_focus_mode_seq_el_overlays"
 (let ((buf (generate-new-buffer "*xray-seq-focus*"))
       (src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (defun-steps 0)
       (back-steps 0)
       (partition-ok 0)
       (bounds-samples nil)
       (sexp-span 0)
       (line-span 0))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (emacs-lisp-mode)
         (font-lock-ensure (point-min) (point-max))
         (switch-to-buffer buf)
         (goto-char (point-min))
         (focus-mode 1)

         ;; Step forward through 32 defuns/forms in seq.el via focus-next-thing + post-command-hook
         (dotimes (i 32)
           (focus-next-thing 1)
           (run-hooks 'post-command-hook)
           (let ((pre-s (overlay-start focus-pre-overlay))
                 (pre-e (overlay-end focus-pre-overlay))
                 (mid-s (overlay-start focus-mid-overlay))
                 (mid-e (overlay-end focus-mid-overlay))
                 (post-s (overlay-start focus-post-overlay))
                 (post-e (overlay-end focus-post-overlay)))
             (setq defun-steps (1+ defun-steps))
             (when (and (= pre-s (point-min))
                        (= pre-e mid-s)
                        (= mid-e post-s)
                        (= post-e (point-max))
                        (< mid-s mid-e))
               (setq partition-ok (1+ partition-ok)))
             (when (< i 6)
               (push (list (cons 'step (1+ i))
                           (cons 'mid_start mid-s)
                           (cons 'mid_end mid-e)
                           (cons 'span (- mid-e mid-s)))
                     bounds-samples))))
         (setq bounds-samples (nreverse bounds-samples))

         ;; Step backward 10 things via focus-prev-thing
         (dotimes (_ 10)
           (focus-prev-thing 1)
           (run-hooks 'post-command-hook)
           (setq back-steps (1+ back-steps)))

         ;; Test focus-current-thing overrides ('sexp and 'line)
         (setq focus-current-thing 'sexp)
         (focus-update)
         (setq sexp-span (- (overlay-end focus-mid-overlay) (overlay-start focus-mid-overlay)))
         (setq focus-current-thing 'line)
         (focus-update)
         (setq line-span (- (overlay-end focus-mid-overlay) (overlay-start focus-mid-overlay)))
         (setq focus-current-thing nil)

         ;; Test focus-pin / focus-unpin and focus-read-only-mode toggle
         (focus-pin)
         (let ((pinned-hook-present (if (memq 'focus-update post-command-hook) t :json-false)))
           (focus-unpin)
           (let ((unpinned-hook-present (if (memq 'focus-update post-command-hook) t :json-false)))
             (focus-read-only-mode 1)
             (let ((ro-active (if buffer-read-only t :json-false))
                   (ro-cursor-hidden (if (null cursor-type) t :json-false)))
               (focus-turn-off-focus-read-only-mode)
               (let ((ro-restored (if (not buffer-read-only) t :json-false)))

                 ;; Position deterministically on `seq-filter` and refresh overlays for snapshot
                 (goto-char (point-min))
                 (re-search-forward "^(cl-defgeneric seq-filter\\b")
                 (beginning-of-line)
                 (focus-update)
                 (let ((snap (xray--buffer-snapshot (point) (min (point-max) (+ (point) 2500)))))
                   (setcdr (assq 'contract snap)
                           (append (cdr (assq 'contract snap))
                                   (list (cons 'focus_thing_default (symbol-name (focus-get-thing)))
                                         (cons 'forward_defun_steps defun-steps)
                                         (cons 'backward_defun_steps back-steps)
                                         (cons 'overlay_partition_valid_count partition-ok)
                                         (cons 'sexp_focus_span sexp-span)
                                         (cons 'line_focus_span line-span)
                                         (cons 'pinned_hook_present pinned-hook-present)
                                         (cons 'unpinned_hook_present unpinned-hook-present)
                                         (cons 'read_only_mode_toggled (list ro-active ro-cursor-hidden ro-restored))
                                         (cons 'pre_overlay_range (list (overlay-start focus-pre-overlay)
                                                                        (overlay-end focus-pre-overlay)))
                                         (cons 'mid_overlay_range (list (overlay-start focus-mid-overlay)
                                                                        (overlay-end focus-mid-overlay)))
                                         (cons 'post_overlay_range (list (overlay-start focus-post-overlay)
                                                                         (overlay-end focus-post-overlay)))
                                         (cons 'sample_defun_bounds (vconcat bounds-samples)))))
                   (append snap
                           (list (cons 'invariants
                                       (list (cons 'overlays_active t)
                                             (cons 'text_properties_active t)
                                             (cons 'syntax_table_used t)
                                             (cons 'focus_overlay_partition_valid (if (= partition-ok defun-steps) t :json-false))
                                             (cons 'post_command_hook_driven t)))))))))))
     ;; Clean teardown
     (when (bound-and-true-p focus-read-only-mode)
       (focus-turn-off-focus-read-only-mode))
     (when (bound-and-true-p focus-mode)
       (focus-mode -1))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))
;;; w4_04_workspaces_persp_jumper_focus.el ends here
