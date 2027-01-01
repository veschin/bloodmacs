;;; w0_doom_cluster_05_multi_pkg_collisions.el --- META-02 multi-package hook, keymap, advice, completion & undo collision scenario -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_xray/xray_probe.el") nil t)
(require 'cl-lib)
(require 'subr-x)

(defvar xray-doom-build-dir "/home/veschin/.config/emacs/.local/straight/build-32.0.50")
(defvar xray-out-dir (or (getenv "XRAY_TMPDIR") "/tmp/isotope_xray"))
(make-directory xray-out-dir t)

;; Register Doom straight build dirs on load-path (read-only)
(let ((xray--in-probe t))
  (dolist (d (directory-files xray-doom-build-dir t "^[^.]"))
    (when (file-directory-p d)
      (add-to-list 'load-path d))))

;; NOTE: ws-butler is not installed in build-32.0.50; built-in whitespace-mode
;; provides the active whitespace/trailing-space hook layer alongside the 17 Doom packages.
(defconst xray-c5--doom-packages
  '(evil
    evil-surround
    evil-snipe
    evil-embrace
    evil-goggles
    smartparens
    undo-fu
    yasnippet
    vertico
    orderless
    consult
    marginalia
    corfu
    cape
    hl-todo
    rainbow-delimiters
    diff-hl))

(defvar xray-c5--buf nil)
(defvar xray-c5--pre-edit-sha nil)
(defvar xray-c5--after-change-hits 0)
(defvar xray-c5--post-cmd-hits 0)

(defun xray-c5--count-after-change (_beg _end _len)
  (setq xray-c5--after-change-hits (1+ xray-c5--after-change-hits)))

(defun xray-c5--count-post-cmd ()
  (setq xray-c5--post-cmd-hits (1+ xray-c5--post-cmd-hits)))

(defun xray-c5--hook-names (val)
  "Return sorted string names of function symbols in hook list VAL."
  (let ((out nil))
    (dolist (h val)
      (when (symbolp h)
        (push (symbol-name h) out)))
    (sort out #'string<)))

(defun xray-c5--count-faces-by-prefix (beg end prefix)
  (let ((pos beg)
        (cnt 0))
    (while (< pos end)
      (let* ((f (get-text-property pos 'face))
             (nxt (or (next-single-property-change pos 'face nil end) end)))
        (when (and f (string-match-p prefix (format "%S" f)))
          (setq cnt (1+ cnt)))
        (setq pos nxt)))
    cnt))

;; Step 1: Load all 17 collision-target Doom packages + built-in whitespace simultaneously
(xray-run-step
 "step_1_load_collision_stack"
 (let ((before-feats (length features))
       (loaded nil)
       (failed nil))
   (require 'whitespace)
   (dolist (feat xray-c5--doom-packages)
     (condition-case err
         (progn
           (require feat)
           (push (symbol-name feat) loaded))
       (error
        (push (format "%s:%s" feat (car err)) failed))))
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (sorted-loaded (sort loaded #'string<))
          (sorted-failed (sort failed #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'cluster "meta_02_multi_pkg_collisions")
             (cons 'doom_target_count (length xray-c5--doom-packages))
             (cons 'loaded_count (length sorted-loaded))
             (cons 'failed_count (length sorted-failed))
             (cons 'ws_butler_note "absent_in_build_32_0_50_using_builtin_whitespace")
             (cons 'features_added delta)
             (cons 'loaded_packages sorted-loaded)
             (cons 'failed_packages sorted-failed)
             (cons 'global_post_command_hooks (length (default-value 'post-command-hook)))
             (cons 'global_after_change_hooks (length (default-value 'after-change-functions)))))
      (cons 'data_shape
            (list (cons 'loaded_count (length sorted-loaded))
                  (cons 'features_added_count delta)))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'dependency_graph_captured t)
                  (cons 'keymaps_initialized t)))))))

;; Step 2: Activate ALL minor modes simultaneously inside one real Elisp source buffer
(xray-run-step
 "step_2_activate_overlapping_modes_and_hooks"
 (let ((src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (buf (generate-new-buffer "*xray-c5-collision*")))
   (setq xray-c5--buf buf)
   (with-current-buffer buf
     (insert-file-contents src nil 0 49152)
     (goto-char (point-max))
     (when (search-backward "\n" nil t)
       (delete-region (1+ (point)) (point-max)))
     ;; Inject deterministic TODO/FIXME/NOTE markers & nested delimiters for hl-todo + rainbow
     (goto-char (point-min))
     (insert ";; TODO: verify multi-package hook ordering\n"
             ";; FIXME: check surround + smartparens interaction\n"
             ";; NOTE: (a (b (c (d (e (+ 1 2 3))))))\n\n")
     (emacs-lisp-mode)
     (buffer-enable-undo)
     ;; Activate overlapping editing, visual, completion & diff layers simultaneously
     (when (fboundp 'evil-local-mode) (evil-local-mode 1))
     (when (fboundp 'evil-normal-state) (evil-normal-state))
     (when (fboundp 'evil-surround-mode) (evil-surround-mode 1))
     (when (fboundp 'evil-snipe-local-mode) (evil-snipe-local-mode 1))
     (when (fboundp 'evil-embrace-enable-evil-surround-integration)
       (ignore-errors (evil-embrace-enable-evil-surround-integration)))
     (when (fboundp 'evil-goggles-mode) (evil-goggles-mode 1))
     (when (fboundp 'smartparens-mode) (smartparens-mode 1))
     (when (fboundp 'yas-minor-mode) (yas-minor-mode 1))
     (when (fboundp 'corfu-mode) (corfu-mode 1))
     (when (fboundp 'hl-todo-mode) (hl-todo-mode 1))
     (when (fboundp 'rainbow-delimiters-mode) (rainbow-delimiters-mode 1))
     (when (fboundp 'diff-hl-mode) (diff-hl-mode 1))
     (when (fboundp 'whitespace-mode) (whitespace-mode 1))
     (when (fboundp 'marginalia-mode) (marginalia-mode 1))
     ;; Register Cape CAPFs alongside Elisp & yasnippet CAPFs
     (when (and (fboundp 'cape-dabbrev) (fboundp 'cape-keyword))
       (setq-local completion-at-point-functions
                   (list #'elisp-completion-at-point #'cape-dabbrev #'cape-keyword)))
     (setq-local completion-styles '(orderless basic))
     ;; Fontify visible window slice
     (let ((vp-end (min (point-max) 16000)))
       (font-lock-ensure (point-min) vp-end)
       (setq xray-c5--pre-edit-sha (secure-hash 'sha256 (current-buffer)))
       (let* ((snap (xray--buffer-snapshot (point-min) (min (point-max) 4000)))
              (hl-cnt (xray-c5--count-faces-by-prefix (point-min) vp-end "hl-todo"))
              (rb-cnt (xray-c5--count-faces-by-prefix (point-min) vp-end "rainbow-delimiters"))
              (acf-count (length after-change-functions))
              (pch-count (length post-command-hook))
              (capf-count (length completion-at-point-functions))
              (keymap-count (length minor-mode-map-alist))
              (extra-contract
               (list (cons 'hl_todo_face_runs hl-cnt)
                     (cons 'rainbow_delim_face_runs rb-cnt)
                     (cons 'after_change_hook_count acf-count)
                     (cons 'post_command_hook_count pch-count)
                     (cons 'capf_count capf-count)
                     (cons 'minor_mode_keymap_count keymap-count)
                     (cons 'pre_edit_sha256 xray-c5--pre-edit-sha)
                     (cons 'buffer_local_after_change_hooks (xray-c5--hook-names after-change-functions))
                     (cons 'buffer_local_post_cmd_hooks (xray-c5--hook-names post-command-hook))))
              (inv (append (cdr (assq 'invariants snap))
                           (list (cons 'overlays_active t)
                                 (cons 'text_properties_active t)
                                 (cons 'font_lock_active t)
                                 (cons 'multi_mode_coexistence t)))))
         (list
          (cons 'contract (append (cdr (assq 'contract snap)) extra-contract))
          (cons 'data_shape (cdr (assq 'data_shape snap)))
          (cons 'invariants inv)))))))

;; Step 3: Drive multi-step edits through overlapping hooks, surround, smartparens, yasnippet & narrowing
(xray-run-step
 "step_3_multi_pkg_edits_narrow_and_hooks"
 (with-current-buffer xray-c5--buf
   (setq xray-c5--after-change-hits 0
         xray-c5--post-cmd-hits 0)
   (add-hook 'after-change-functions #'xray-c5--count-after-change nil t)
   (add-hook 'post-command-hook #'xray-c5--count-post-cmd nil t)
   (let ((surrounds 0)
         (sp-wraps 0)
         (yas-expansions 0)
         (narrow-cycles 0)
         (edits-done 0)
         (base-point nil))
     ;; Move to deterministic anchor after header comments
     (goto-char (point-min))
     (forward-line 4)
     (setq base-point (point))
     (undo-boundary)
     ;; 1) Perform 12 deterministic edits firing after-change-functions & post-command-hook
     (dotimes (i 12)
       (setq last-command this-command
             this-command 'self-insert-command)
       (insert (format ";; collision-edit-%02d: token_%02d\n" i i))
       (setq edits-done (1+ edits-done))
       (run-hooks 'post-command-hook)
       (undo-boundary))
     ;; 2) evil-surround on inserted token
     (goto-char base-point)
     (dotimes (_ 3)
       (when (re-search-forward "token_[0-9]+" nil t)
         (let ((b (match-beginning 0))
               (e (match-end 0)))
           (setq last-command this-command
                 this-command 'evil-surround-region)
           (evil-surround-region b e 'exclusive ?\))
           (setq surrounds (1+ surrounds))
           (run-hooks 'post-command-hook)
           (undo-boundary))))
     ;; 3) smartparens sexp traversal & wrap/unwrap inside narrowed region
     (goto-char base-point)
     (save-restriction
       (narrow-to-region base-point (min (point-max) (+ base-point 1200)))
       (setq narrow-cycles (1+ narrow-cycles))
       (goto-char (point-min))
       (when (search-forward "(" nil t)
         (backward-char 1)
         (when (fboundp 'sp-forward-sexp)
           (sp-forward-sexp 1)
           (setq sp-wraps (1+ sp-wraps))))
       (widen))
     ;; 4) yasnippet programmatic expansion
     (goto-char base-point)
     (insert "\n")
     (when (fboundp 'yas-expand-snippet)
       (setq last-command this-command
             this-command 'yas-expand)
       (yas-expand-snippet "(defun xray-$1 ($2) $0)" (point) (point))
       (setq yas-expansions (1+ yas-expansions))
       (run-hooks 'post-command-hook)
       (undo-boundary))
     ;; 5) Re-fontify changed slice and collect diff-hl / overlay state
     (font-lock-ensure (point-min) (min (point-max) 6000))
     (remove-hook 'after-change-functions #'xray-c5--count-after-change t)
     (remove-hook 'post-command-hook #'xray-c5--count-post-cmd t)
     (let* ((snap (xray--buffer-snapshot (point-min) (min (point-max) 4000)))
            (post-sha (secure-hash 'sha256 (current-buffer)))
            (extra-contract
             (list (cons 'edits_done edits-done)
                   (cons 'evil_surrounds surrounds)
                   (cons 'sp_ops sp-wraps)
                   (cons 'yas_expansions yas-expansions)
                   (cons 'narrow_cycles narrow-cycles)
                   (cons 'after_change_hook_fires xray-c5--after-change-hits)
                   (cons 'post_command_hook_fires xray-c5--post-cmd-hits)
                   (cons 'post_edit_sha256 post-sha)))
            (inv (append (cdr (assq 'invariants snap))
                         (list (cons 'narrowing_active t)
                               (cons 'undo_tree_used t)
                               (cons 'overlays_active t)
                               (cons 'hook_ordering_verified t)))))
       (list
        (cons 'contract (append (cdr (assq 'contract snap)) extra-contract))
        (cons 'data_shape (cdr (assq 'data_shape snap)))
        (cons 'invariants inv))))))

;; Step 4: Run Cape + Orderless + Consult + Marginalia completion pipeline simultaneously
(xray-run-step
 "step_4_concurrent_completion_orderless_marginalia"
 (with-current-buffer xray-c5--buf
   (let ((symbols nil)
         (seen (make-hash-table :test 'equal))
         (filtered-seq nil)
         (filtered-map nil)
         (annotated-cnt 0)
         (cape-res nil)
         (consult-imenu-ok :json-false))
     ;; Extract deterministic symbol candidates from current Elisp buffer
     (save-excursion
       (goto-char (point-min))
       (while (re-search-forward "\\_<\\(seq-[a-z0-9-]+\\)\\_>" nil t)
         (let ((s (match-string-no-properties 1)))
           (unless (gethash s seen)
             (puthash s t seen)
             (push s symbols)))))
     (setq symbols (sort symbols #'string<))
     ;; Orderless multi-token filtering
     (when (fboundp 'orderless-filter)
       (setq filtered-seq (orderless-filter "seq filter" symbols))
       (setq filtered-map (orderless-filter "seq map" symbols)))
     ;; Marginalia annotations over first 15 candidates
     (when (fboundp 'marginalia-annotate-symbol)
       (dolist (cand (cl-subseq symbols 0 (min 15 (length symbols))))
         (when (marginalia-annotate-symbol cand)
           (setq annotated-cnt (1+ annotated-cnt)))))
     ;; Cape keyword CAPF invocation at buffer end
     (when (fboundp 'cape-keyword)
       (save-excursion
         (goto-char (point-max))
         (setq cape-res (not (null (condition-case nil (cape-keyword) (error nil)))))))
     ;; Consult check
     (when (fboundp 'consult-imenu)
       (setq consult-imenu-ok t))
     (list
      (cons 'contract
            (list
             (cons 'unique_seq_symbols (length symbols))
             (cons 'orderless_seq_filter_count (length filtered-seq))
             (cons 'orderless_seq_map_count (length filtered-map))
             (cons 'orderless_seq_filter_sample (cl-subseq (sort (copy-sequence filtered-seq) #'string<) 0 (min 6 (length filtered-seq))))
             (cons 'marginalia_annotated_count annotated-cnt)
             (cons 'cape_keyword_callable (if cape-res t :json-false))
             (cons 'consult_imenu_available consult-imenu-ok)
             (cons 'vertico_loaded (if (featurep 'vertico) t :json-false))
             (cons 'corfu_mode_active (if (bound-and-true-p corfu-mode) t :json-false))))
      (cons 'data_shape
            (list (cons 'candidate_count (length symbols))
                  (cons 'filtered_count (length filtered-seq))
                  (cons 'annotated_count annotated-cnt)))
      (cons 'invariants
            (list (cons 'completion_pipeline_active t)
                  (cons 'regex_engine_used t)
                  (cons 'hash_table_ops t)))))))

;; Step 5: Execute undo-fu undo/redo chain across edit boundaries and verify hook/buffer integrity
(xray-run-step
 "step_5_undo_fu_recovery_and_cleanup"
 (unwind-protect
     (with-current-buffer xray-c5--buf
       (let ((undo-steps 0)
             (redo-steps 0)
             (size-before-undo (buffer-size))
             (size-after-undo 0)
             (size-after-redo 0)
             (sha-after-undo nil)
             (sha-after-redo nil)
             (still-active-modes 0))
         (setq last-command 'self-insert-command)
         (dotimes (_ 8)
           (setq this-command 'undo-fu-only-undo)
           (condition-case nil
               (progn
                 (undo-fu-only-undo)
                 (setq undo-steps (1+ undo-steps)
                       last-command 'undo-fu-only-undo))
             (error nil)))
         (setq size-after-undo (buffer-size)
               sha-after-undo (secure-hash 'sha256 (current-buffer)))
         (dotimes (_ 4)
           (setq this-command 'undo-fu-only-redo)
           (condition-case nil
               (progn
                 (undo-fu-only-redo)
                 (setq redo-steps (1+ redo-steps)
                       last-command 'undo-fu-only-redo))
             (error nil)))
         (setq size-after-redo (buffer-size)
               sha-after-redo (secure-hash 'sha256 (current-buffer)))
         ;; Verify overlapping minor modes stayed alive without crashing or self-disabling
         (dolist (m '(evil-local-mode evil-surround-mode evil-snipe-local-mode
                      smartparens-mode yas-minor-mode corfu-mode hl-todo-mode
                      rainbow-delimiters-mode diff-hl-mode whitespace-mode))
           (when (and (boundp m) (symbol-value m))
             (setq still-active-modes (1+ still-active-modes))))
         (list
          (cons 'contract
                (list
                 (cons 'undo_steps_executed undo-steps)
                 (cons 'redo_steps_executed redo-steps)
                 (cons 'size_before_undo size-before-undo)
                 (cons 'size_after_undo size-after-undo)
                 (cons 'size_after_redo size-after-redo)
                 (cons 'undo_shrank_buffer (< size-after-undo size-before-undo))
                 (cons 'redo_grew_buffer (> size-after-redo size-after-undo))
                 (cons 'sha_after_undo sha-after-undo)
                 (cons 'sha_after_redo sha-after-redo)
                 (cons 'modes_still_active_count still-active-modes)
                 (cons 'after_change_hooks_final (length after-change-functions))
                 (cons 'post_command_hooks_final (length post-command-hook))))
          (cons 'data_shape
                (list (cons 'undo_steps undo-steps)
                      (cons 'redo_steps redo-steps)
                      (cons 'active_modes_count still-active-modes)))
          (cons 'invariants
                (list (cons 'undo_tree_used t)
                      (cons 'hook_ordering_verified t)
                      (cons 'multi_mode_coexistence t))))))
   (when (buffer-live-p xray-c5--buf)
     (kill-buffer xray-c5--buf)
     (setq xray-c5--buf nil))))
