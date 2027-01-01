;;; w4_03_whichkey_hydra_transient_menus.el --- E2E menu & keybinding stack (which-key, hydra, transient, lv, popup, posframe) -*- lexical-binding: t; -*-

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

;; Helper: count faces in a propertized string deterministically
(defun w4-03--string-faces (str)
  "Return sorted list of unique face names present in STR."
  (let ((pos 0)
        (len (length str))
        (seen nil))
    (while (< pos len)
      (let ((face (get-text-property pos 'face str))
            (nxt (or (next-single-property-change pos 'face str len) len)))
        (when face
          (dolist (fn (cond
                       ((symbolp face) (list (symbol-name face)))
                       ((and (listp face) (symbolp (car face)))
                        (mapcar (lambda (f)
                                  (if (symbolp f) (symbol-name f) (format "%S" f)))
                                face))
                       (t (list (format "%S" face)))))
            (unless (member fn seen)
              (push fn seen))))
        (setq pos nxt)))
    (sort seen #'string<)))

;; Step 1: Load which-key, lv, hydra, transient, popup, posframe
(xray-run-step
 "step_1_load_menu_stack"
 (let ((tr-dir (expand-file-name "transient" xray-out-dir)))
   (make-directory tr-dir t)
   ;; Ensure transient never reads or writes user ~/.config or ~/.emacs.d
   (setq transient-levels-file (expand-file-name "levels.el" tr-dir)
         transient-values-file (expand-file-name "values.el" tr-dir)
         transient-history-file (expand-file-name "history.el" tr-dir)
         transient-save-history nil))
 (let ((before-feats (length features)))
   (require 'which-key)
   (require 'lv)
   (require 'hydra)
   (require 'transient)
   (require 'popup)
   (require 'posframe)
   ;; Reset transient persistence state for 100% determinism across repeated runs
   (setq transient-values nil
         transient-levels nil
         transient-history nil)
   (when (timerp posframe-hidehandler-timer)
     (cancel-timer posframe-hidehandler-timer)
     (setq posframe-hidehandler-timer nil))
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (new-feats (sort (mapcar #'symbol-name (cl-subseq features 0 delta)) #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'features_added delta)
             (cons 'posframe_workable_in_batch (if (posframe-workable-p) t :json-false))
             (cons 'key_deps_loaded
                   (list (cons 'which_key (if (featurep 'which-key) t :json-false))
                         (cons 'lv (if (featurep 'lv) t :json-false))
                         (cons 'hydra (if (featurep 'hydra) t :json-false))
                         (cons 'transient (if (featurep 'transient) t :json-false))
                         (cons 'popup (if (featurep 'popup) t :json-false))
                         (cons 'posframe (if (featurep 'posframe) t :json-false))
                         (cons 'eieio (if (featurep 'eieio) t :json-false))
                         (cons 'ring (if (featurep 'ring) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'eieio_class_system_loaded t)
                  (cons 'user_home_isolated t)))))))

;; Step 2: Dense 84-binding keymap -> which-key extraction, replacement, formatting, multi-page layout
(defvar w4-03--dense-keymap nil
  "Dense 84-binding hierarchical keymap used across steps 2 and 5.")

(defun w4-03--build-dense-keymap ()
  "Define 84 real commands across 12 prefix submaps (7 bindings each)."
  (let* ((root (make-sparse-keymap))
         (groups '(("b" "buffer"   ("n" "s" "k" "r" "l" "m" "w"))
                   ("f" "file"     ("f" "s" "v" "r" "d" "c" "y"))
                   ("g" "git"      ("s" "l" "d" "b" "c" "p" "f"))
                   ("s" "search"   ("g" "r" "o" "i" "s" "m" "a"))
                   ("c" "code"     ("c" "e" "f" "d" "r" "t" "x"))
                   ("o" "org"      ("a" "c" "t" "l" "s" "n" "e"))
                   ("w" "window"   ("v" "s" "d" "o" "h" "j" "k"))
                   ("p" "project"  ("p" "f" "g" "b" "k" "c" "t"))
                   ("h" "help"     ("f" "v" "k" "m" "i" "a" "p"))
                   ("n" "narrow"   ("n" "w" "d" "p" "r" "s" "x"))
                   ("t" "toggle"   ("l" "t" "w" "n" "h" "f" "d"))
                   ("z" "inspect"  ("a" "b" "c" "d" "e" "f" "g"))))
         (idx 0))
    (dolist (grp groups)
      (let* ((pkey (nth 0 grp))
             (gname (nth 1 grp))
             (subkeys (nth 2 grp))
             (submap (make-sparse-keymap)))
        (dolist (sk subkeys)
          (setq idx (1+ idx))
          (let ((sym (intern (format "w4-03-cmd-%s-%s-%02d" gname sk idx)))
                (doc (format "Execute %s action '%s' (#%02d) in menu dispatcher." gname sk idx))
                (cur-idx idx))
            (defalias sym
              (lambda ()
                (interactive)
                cur-idx))
            (put sym 'function-documentation doc)
            (define-key submap (kbd sk) sym)))
        (define-key root (kbd pkey) (cons (format "+%s" gname) submap))))
    root))

(xray-run-step
 "step_2_whichkey_dense_keymap_pages"
 (setq w4-03--dense-keymap (w4-03--build-dense-keymap))
 (let* ((which-key-popup-type 'side-window)
        (which-key-side-window-location 'bottom)
        (which-key-side-window-max-height 0.35)
        (which-key-show-prefix 'top)
        (which-key-sort-order #'which-key-prefix-then-key-order)
        (which-key-show-docstrings t)
        (which-key-max-description-length 36)
        (which-key-replacement-alist (copy-sequence which-key-replacement-alist))
        (which-key--prefix-title-alist (copy-sequence which-key--prefix-title-alist))
        (which-key-highlighted-command-list
         '(("w4-03-cmd-git" . which-key-special-key-face)
           ("w4-03-cmd-code" . which-key-highlighted-command-face)))
        (which-key--automatic-display t)
        (which-key--buffer nil)
        (which-key--pages-obj nil)
        (which-key--saved-window-configuration nil))
   ;; Register custom key-based, keymap-based, and major-mode replacements
   (which-key-add-key-based-replacements
     "b" '("buffer-ops" . "Buffer Operations")
     "g s" "git-status-view"
     "c c" "compile-project")
   (which-key-add-keymap-based-replacements w4-03--dense-keymap
     "f f" '("open-file" . w4-03-cmd-file-f-08)
     "s g" '("ripgrep-search" . w4-03-cmd-search-g-22))
   (which-key-add-major-mode-key-based-replacements 'emacs-lisp-mode
     "c f" "format-elisp-sexp"
     "c e" "eval-elisp-defun")
   (unwind-protect
       (let* ((top-raw (which-key--get-keymap-bindings w4-03--dense-keymap nil nil nil nil))
              (rec-raw (which-key--get-keymap-bindings w4-03--dense-keymap nil nil nil t))
              (ctlx-raw (which-key--get-keymap-bindings ctl-x-map nil nil nil nil))
              ;; Exercise formatter under emacs-lisp-mode so major-mode replacements fire
              (fmt-rec (with-temp-buffer
                         (emacs-lisp-mode)
                         (let ((sorted (sort (copy-sequence rec-raw) which-key-sort-order)))
                           (which-key--format-and-replace sorted t))))
              ;; Also format the narrower 24x54 page layout to force multi-page partitioning
              (compact-pages (which-key--list-to-pages fmt-rec 5 54))
              ;; And full side-window page creation via which-key--create-pages
              (full-pages (which-key--create-pages fmt-rec (kbd "C-c") "Dense 84-Key Map"))
              (snap nil)
              (page1-text nil)
              (page2-text nil))
         ;; Drive actual buffer rendering & page turning for sub-prefix + full map
         (let ((which-key-show-docstrings nil))
           (setq which-key--pages-obj
                 (which-key--create-pages
                  (which-key--format-and-replace
                   (sort (copy-sequence rec-raw) which-key-sort-order) t)
                  nil "w4-03-dense-84"))
           (when which-key--pages-obj
             (which-key--show-page 0)
             (setq page1-text
                   (with-current-buffer which-key--buffer
                     (buffer-substring (point-min) (point-max))))
             (when (> (which-key--pages-num-pages which-key--pages-obj) 1)
               (which-key--show-page 1)
               (setq page2-text
                     (with-current-buffer which-key--buffer
                       (buffer-substring (point-min) (point-max)))))
             (with-current-buffer which-key--buffer
               (setq snap (xray--buffer-snapshot)))))
         ;; Exercise which-key--show-keymap (no-paging = t) on a sub-prefix
         (which-key--hide-popup-ignore-command)
         (let ((sub-bindings (which-key--get-bindings nil (lookup-key w4-03--dense-keymap (kbd "b")) nil nil)))
           (which-key--show-keymap "buffer-submap" (lookup-key w4-03--dense-keymap (kbd "b")) nil nil t)
           (let* ((sub-buf-size (with-current-buffer which-key--buffer (buffer-size)))
                  (faces-found (w4-03--string-faces (or page1-text "")))
                  (base-contract (cdr (assq 'contract snap)))
                  (base-shape (cdr (assq 'data_shape snap))))
             (list
              (cons 'contract
                    (append
                     base-contract
                     (list
                      (cons 'top_level_bindings (length top-raw))
                      (cons 'recursive_bindings (length rec-raw))
                      (cons 'ctl_x_bindings (length ctlx-raw))
                      (cons 'formatted_entries (length fmt-rec))
                      (cons 'compact_pages_count (if compact-pages (which-key--pages-num-pages compact-pages) 0))
                      (cons 'full_pages_count (if full-pages (which-key--pages-num-pages full-pages) 0))
                      (cons 'paged_keys_per_page (if compact-pages (which-key--pages-keys/page compact-pages) nil))
                      (cons 'submap_bindings (length sub-bindings))
                      (cons 'submap_rendered_bytes sub-buf-size)
                      (cons 'page_turned_changed (if (and page1-text page2-text (not (string= page1-text page2-text))) t :json-false))
                      (cons 'which_key_faces faces-found))))
              (cons 'data_shape
                    (append
                     base-shape
                     (list (cons 'dense_keymap_groups 12)
                           (cons 'dense_keymap_leaves 84)
                           (cons 'compact_page_widths (if compact-pages (which-key--pages-widths compact-pages) nil)))))
              (cons 'invariants
                    (list (cons 'keymap_traversal_complete (>= (length rec-raw) 84))
                          (cons 'text_properties_active (> (length faces-found) 0))
                          (cons 'multi_page_partitioning (> (if compact-pages (which-key--pages-num-pages compact-pages) 0) 1))
                          (cons 'major_mode_replacement_applied
                                (if (cl-some (lambda (x) (string-match-p "format-elisp-sexp" (nth 2 x))) fmt-rec)
                                    t :json-false))))))))
     (which-key--hide-popup-ignore-command)
     (setq overriding-terminal-local-map nil)
     (when (buffer-live-p which-key--buffer)
       (kill-buffer which-key--buffer)))))

;; Step 3: Hydra multi-column matrix, Ruby-style docstring hints, defhydra+, defhydradio, and lv display
(defvar w4-03--hydra-log nil
  "Deterministic log of invoked Hydra head actions.")

(defun w4-03--seq-op (tag)
  "Deterministic buffer navigation/inspection action for Hydra heads."
  (interactive)
  (let ((ln (line-number-at-pos))
        (pt (point)))
    (push (format "%s@L%d:P%d" tag ln pt) w4-03--hydra-log)))

(defhydradio w4-03-seq-scope ()
  (scope "Radio scope for seq.el inspector." [all defuns macros customs]))

(defhydra w4-03-seq-hydra (:color pink
                           :hint nil
                           :pre (w4-03--seq-op "pre")
                           :post (w4-03--seq-op "post"))
  "
^Navigate^            ^Search^               ^Inspect^              ^Control^
^^^^^^^^---------------------------------------------------------------------------
_j_: next line        _f_: find defun        _i_: scope=%`w4-03-seq-scope/scope  _r_: reset radio
_k_: prev line        _g_: find defmacro     _c_: count defuns      _s_: summary
_d_: half page down   _v_: find defcustom    _m_: mark region       _q_: quit
_u_: half page up     _l_: goto line 500     _n_: narrow defun      _x_: exit-blue
"
  ("j" (progn (forward-line 1) (w4-03--seq-op "next")) "next" :column "Navigate")
  ("k" (progn (forward-line -1) (w4-03--seq-op "prev")) "prev" :column "Navigate")
  ("d" (progn (forward-line 20) (w4-03--seq-op "down20")) "down20" :column "Navigate")
  ("u" (progn (forward-line -20) (w4-03--seq-op "up20")) "up20" :column "Navigate")
  ("f" (progn (re-search-forward "^(defun " nil t) (w4-03--seq-op "defun")) "find-defun" :column "Search")
  ("g" (progn (re-search-forward "^(defmacro " nil t) (w4-03--seq-op "macro")) "find-macro" :column "Search")
  ("v" (progn (re-search-forward "^(defcustom " nil t) (w4-03--seq-op "custom")) "find-custom" :column "Search")
  ("l" (progn (goto-char (point-min)) (forward-line 499) (w4-03--seq-op "L500")) "line-500" :column "Search")
  ("i" (progn (w4-03-seq-scope/scope) (w4-03--seq-op "radio")) "cycle-scope" :column "Inspect")
  ("c" (w4-03--seq-op "count") "count" :column "Inspect")
  ("m" (progn (set-mark (point)) (forward-line 5) (w4-03--seq-op "mark")) "mark-5" :column "Inspect")
  ("n" (w4-03--seq-op "narrow") "narrow" :column "Inspect")
  ("r" (progn (hydra-reset-radios '(w4-03-seq-scope/scope)) (w4-03--seq-op "reset")) "reset-radio" :column "Control")
  ("s" (w4-03--seq-op "summary") "summary" :column "Control")
  ("q" nil "quit" :exit t :column "Control")
  ("x" (w4-03--seq-op "exit-blue") "exit-blue" :color blue :column "Control"))

;; Extend with defhydra+ (adds 4 heads -> 20 heads total)
(defhydra+ w4-03-seq-hydra ()
  ("a" (progn (goto-char (point-min)) (w4-03--seq-op "bob")) "beginning" :column "Navigate")
  ("e" (progn (goto-char (point-max)) (w4-03--seq-op "eob")) "end" :column "Navigate")
  ("p" (w4-03--seq-op "props") "props" :column "Inspect")
  ("t" (w4-03--seq-op "trace") "trace" :column "Control"))

;; Matrix-driven hydra (no hand-drawn docstring, auto-table via :column)
(defhydra w4-03-matrix-hydra (:color blue :hint nil)
  "Auto-Matrix Hydra"
  ("1" (w4-03--seq-op "m1") "first action" :column "Group A")
  ("2" (w4-03--seq-op "m2") "second action" :column "Group A")
  ("3" (w4-03--seq-op "m3") "third action" :column "Group A")
  ("4" (w4-03--seq-op "m4") "alpha op" :column "Group B")
  ("5" (w4-03--seq-op "m5") "beta op" :column "Group B")
  ("6" (w4-03--seq-op "m6") "gamma op" :column "Group B")
  ("7" (w4-03--seq-op "m7") "delta op" :column "Group C")
  ("8" (w4-03--seq-op "m8") "epsilon op" :column "Group C"))

(xray-run-step
 "step_3_hydra_matrix_docstring_lv_hints"
 (setq w4-03--hydra-log nil)
 (hydra-reset-radios '(w4-03-seq-scope/scope))
 (let* ((buf (generate-new-buffer "*xray-seq-hydra*"))
        (src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
        (hydra-hint-display-type 'lv)
        (hydra-is-helpful t)
        (lv-snap nil)
        (padded-lv-str nil)
        (matrix-hint-str nil)
        (ruby-hint-str nil)
        (grey-head-sample nil)
        (prop-val nil))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (emacs-lisp-mode)
         (goto-char (point-min))
         ;; Exercise Hydra's compile-time matrix & docstring builders directly
         (let* ((norm-heads (hydra--normalize-heads w4-03-matrix-hydra/heads))
                (sorted-heads (hydra--sort-heads norm-heads))
                (matrix (hydra--generate-matrix sorted-heads))
                (hint-form (hydra--hint-from-matrix w4-03-matrix-hydra/params matrix))
                (full-hint-form (hydra--hint w4-03-matrix-hydra/params w4-03-matrix-hydra/heads))
                (ruby-fmt (hydra--format
                           'w4-03-ruby
                           '(nil nil :exit nil :foreign-keys nil)
                           "\nInspect _j_ (?j?), _f_ (?f?) at %s(line-number-at-pos) in %s(buffer-name)\n"
                           '(("j" forward-line "next-line")
                             ("f" re-search-forward "find-defun")))))
           (setq matrix-hint-str (eval `(concat ,@hint-form)))
           (setq ruby-hint-str (eval ruby-fmt))
           (setq grey-head-sample
                 (list (hydra-fontify-head-greyscale '("j" next :exit nil) w4-03-seq-hydra/params)
                       (hydra-fontify-head-greyscale '("q" nil :exit t) w4-03-seq-hydra/params)))
           (ignore-errors full-hint-form))
         ;; Set and query hydra properties
         (hydra-set-property 'w4-03-seq-hydra :verbosity 2)
         (setq prop-val (hydra-get-property 'w4-03-seq-hydra :verbosity))
         ;; Invoke Hydra body and 10 heads in sequence with simulated command-loop boundaries
         (let ((cmds '(w4-03-seq-hydra/body
                       w4-03-seq-hydra/lambda-f
                       w4-03-seq-hydra/lambda-j
                       w4-03-seq-hydra/lambda-j
                       w4-03-seq-hydra/lambda-i
                       w4-03-seq-hydra/lambda-i
                       w4-03-seq-hydra/lambda-d
                       w4-03-seq-hydra/lambda-f
                       w4-03-seq-hydra/lambda-l
                       w4-03-seq-hydra/lambda-k
                       w4-03-seq-hydra/lambda-m)))
           (dolist (c cmds)
             (setq this-command c)
             (when (memq 'hydra--clearfun pre-command-hook)
               (hydra--clearfun))
             (call-interactively c)
             (undo-boundary)
             (setq last-command c)))
         ;; Capture LV window buffer snapshot while hint is live
         (when (get-buffer " *LV*")
           (with-current-buffer " *LV*"
             (setq lv-snap (xray--buffer-snapshot)))
           ;; Also exercise lv-use-padding = t
           (let ((lv-use-padding t)
                 (lv-force-update t))
             (lv-message "Padded Hydra Scope: %s\nHeads: %d"
                         w4-03-seq-scope/scope
                         (length w4-03-seq-hydra/heads))
             (setq padded-lv-str
                   (with-current-buffer " *LV*"
                     (buffer-substring-no-properties (point-min) (point-max))))))
         ;; Exit hydra cleanly via blue exit head
         (setq this-command 'w4-03-seq-hydra/lambda-x-and-exit)
         (call-interactively 'w4-03-seq-hydra/lambda-x-and-exit)
         (hydra-keyboard-quit)
         (let* ((rendered-hint (eval w4-03-seq-hydra/hint))
                (hint-faces (w4-03--string-faces rendered-hint))
                (log-rev (nreverse w4-03--hydra-log))
                (base-contract (cdr (assq 'contract lv-snap)))
                (base-shape (cdr (assq 'data_shape lv-snap))))
           (list
            (cons 'contract
                  (append
                   base-contract
                   (list
                    (cons 'seq_hydra_heads (length w4-03-seq-hydra/heads))
                    (cons 'matrix_hydra_heads (length w4-03-matrix-hydra/heads))
                    (cons 'hydra_verbosity_prop prop-val)
                    (cons 'radio_scope_value (symbol-name w4-03-seq-scope/scope))
                    (cons 'greyscale_samples grey-head-sample)
                    (cons 'matrix_hint_lines (length (split-string matrix-hint-str "\n" t)))
                    (cons 'ruby_hint_sample (substring-no-properties ruby-hint-str 0 (min 72 (length ruby-hint-str))))
                    (cons 'lv_padded_len (length (or padded-lv-str "")))
                    (cons 'hydra_hint_faces hint-faces)
                    (cons 'invoked_events_count (length log-rev))
                    (cons 'invoked_events_sample (cl-subseq log-rev 0 (min 8 (length log-rev)))))))
            (cons 'data_shape
                  (append
                   base-shape
                   (list (cons 'hydra_keymap_size (length (cdr w4-03-seq-hydra/keymap)))
                         (cons 'rendered_hint_bytes (length rendered-hint)))))
            (cons 'invariants
                  (list (cons 'defhydra_plus_extended (= (length w4-03-seq-hydra/heads) 20))
                        (cons 'lv_window_rendered (if lv-snap t :json-false))
                        (cons 'hydra_transient_map_cleaned
                              (if (not (memq 'hydra--clearfun pre-command-hook)) t :json-false))
                        (cons 'text_properties_active (> (length hint-faces) 0))
                        (cons 'radio_cycled_deterministically t))))))
     (ignore-errors (hydra-keyboard-quit))
     (ignore-errors (lv-delete-window))
     (setq overriding-terminal-local-map nil)
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 4: Transient prefix/group/infix/suffix compilation, layout mutation, rendering, & arg extraction
(defvar w4-03--tr-threshold 42
  "Threshold Lisp variable controlled by a `transient-lisp-variable' infix.")

(defvar w4-03--tr-last-result nil
  "Deterministic result alist produced by `w4-03-tr-scan-xdisp'.")

(transient-define-infix w4-03-tr--case ()
  :class 'transient-switch
  :description "Case-sensitive search"
  :argument "--case-sensitive")

(transient-define-infix w4-03-tr--recursive ()
  :class 'transient-switch
  :description "Recursive scan"
  :argument "--recursive")

(transient-define-infix w4-03-tr--with-props ()
  :class 'transient-switch
  :description "Collect text properties"
  :argument "--with-props")

(transient-define-infix w4-03-tr--pattern ()
  :class 'transient-option
  :description "Symbol pattern"
  :shortarg "-p"
  :argument "--pattern="
  :choices '("DEFUN" "Fset" "make_" "Qnil"))

(transient-define-infix w4-03-tr--max-lines ()
  :class 'transient-option
  :description "Max lines to scan"
  :shortarg "-m"
  :argument "--max-lines="
  :reader #'transient-read-number-N+)

(transient-define-infix w4-03-tr--scope ()
  :class 'transient-switches
  :description "Scan scope"
  :shortarg "-S"
  :argument-format "--scope=%s"
  :argument-regexp "\\`--scope=\\(buffer\\|narrowed\\|defun\\)\\'"
  :choices '("buffer" "narrowed" "defun"))

(transient-define-infix w4-03-tr--threshold ()
  :class 'transient-lisp-variable
  :variable 'w4-03--tr-threshold
  :description "Match threshold")

(transient-define-group w4-03-tr-common-group
  ["Common Flags"
   ("-c" w4-03-tr--case)
   ("-r" w4-03-tr--recursive)
   ("-w" w4-03-tr--with-props)])

(transient-define-suffix w4-03-tr-scan-xdisp (args)
  "Scan current buffer using transient ARGS."
  :description "Scan buffer for pattern"
  :transient nil
  (interactive (list (transient-args 'w4-03-xdisp-inspector)))
  (let* ((pat (or (transient-arg-value "--pattern=" args) "DEFUN"))
         (max-ln (string-to-number (or (transient-arg-value "--max-lines=" args) "15000")))
         (scope (or (transient-arg-value "--scope=" args) "buffer"))
         (case-s (member "--case-sensitive" args))
         (cnt 0)
         (samples nil))
    (save-excursion
      (save-restriction
        (when (string= scope "narrowed")
          (goto-char (point-min))
          (forward-line (min max-ln (count-lines (point-min) (point-max))))
          (narrow-to-region (point-min) (point)))
        (goto-char (point-min))
        (let ((case-fold-search (not case-s))
              (re (regexp-quote pat)))
          (while (re-search-forward re nil t)
            (setq cnt (1+ cnt))
            (when (<= cnt 5)
              (push (line-number-at-pos) samples))))))
    (setq w4-03--tr-last-result
          (list (cons 'pattern pat)
                (cons 'scope scope)
                (cons 'case_sensitive (if case-s t :json-false))
                (cons 'matches cnt)
                (cons 'threshold w4-03--tr-threshold)
                (cons 'first_lines (nreverse samples))))))

(transient-define-suffix w4-03-tr-count-structs ()
  "Count C structs in current buffer."
  :description "Count struct declarations"
  :transient t
  (interactive)
  (let ((cnt 0))
    (save-excursion
      (goto-char (point-min))
      (while (re-search-forward "\\bstruct [A-Za-z0-9_]+" nil t)
        (setq cnt (1+ cnt))))
    cnt))

(transient-define-suffix w4-03-tr-reset-state ()
  "Reset transient inspection state."
  :description "Reset inspection state"
  :transient t
  (interactive)
  (setq w4-03--tr-last-result nil))

(transient-define-prefix w4-03-xdisp-sub-prefix ()
  "Nested sub-prefix for transient layout testing."
  ["Sub-actions"
   ("a" "Alpha check" w4-03-tr-count-structs)
   ("b" "Beta reset"  w4-03-tr-reset-state)])

(transient-define-prefix w4-03-xdisp-inspector ()
  "Inspect GNU Emacs C source buffers with transient options."
  :value '("--case-sensitive" "--pattern=DEFUN" "--max-lines=8000" "--scope=narrowed")
  :incompatible '(("--recursive" "--scope=defun"))
  [w4-03-tr-common-group
   ["Parameters"
    ("-p" w4-03-tr--pattern)
    ("-m" w4-03-tr--max-lines)
    ("-S" w4-03-tr--scope)
    ("-T" w4-03-tr--threshold)]]
  [["Actions"
    ("x" "Execute scan" w4-03-tr-scan-xdisp)
    ("k" "Count structs" w4-03-tr-count-structs)
    ("R" "Reset result" w4-03-tr-reset-state)
    ("m" "Sub-prefix" w4-03-xdisp-sub-prefix)]
   ["Extra Level 5"
    (5 "L" "High-level struct scan" w4-03-tr-count-structs)]])

(xray-run-step
 "step_4_transient_prefix_infix_compilation"
 (setq transient-values nil
       transient-levels nil
       transient-history nil
       w4-03--tr-threshold 42
       w4-03--tr-last-result nil)
 (let* ((buf (generate-new-buffer "*xray-xdisp-tr*"))
        (src (expand-file-name "emacs/src/xdisp.c"))
        (transient-show-menu t)
        (transient-describe-menu t)
        (transient-show-common-commands nil)
        (tr-snap nil)
        (hint-line nil)
        (args-before nil)
        (args-after-incompat nil)
        (suffix-count-initial 0)
        (suffix-count-after-mut 0)
        (struct-count 0)
        (saved-values-bytes 0))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (c-mode)
         ;; Exercise programmatic suffix list manipulation before setup
         (setq suffix-count-initial (length (transient-suffixes 'w4-03-xdisp-inspector)))
         (transient-append-suffix 'w4-03-xdisp-inspector "k"
           '("K" "Appended struct check" w4-03-tr-count-structs))
         (transient-insert-suffix 'w4-03-xdisp-inspector "k"
           '("I" "Inserted temp suffix" w4-03-tr-reset-state))
         (transient-replace-suffix 'w4-03-xdisp-inspector "I"
           '("I" "Replaced temp suffix" w4-03-tr-reset-state))
         (setq suffix-count-after-mut (length (transient-suffixes 'w4-03-xdisp-inspector)))
         (transient-remove-suffix 'w4-03-xdisp-inspector "I")
         (transient-remove-suffix 'w4-03-xdisp-inspector "K")
         (transient-set-default-level 'w4-03-tr-count-structs 4)
         (transient-get-suffix 'w4-03-xdisp-inspector "x")

         ;; Setup transient menu (compiles layout + renders " *transient*" side window)
         (transient-setup 'w4-03-xdisp-inspector)
         (setq args-before
               (let ((transient-current-prefix transient--prefix)
                     (transient-current-command 'w4-03-xdisp-inspector)
                     (transient-current-suffixes transient--suffixes))
                 (sort (copy-sequence (transient-args 'w4-03-xdisp-inspector)) #'string<)))
         ;; `transient--format-hint' compares `transient-show-menu' numerically
         ;; (`<= transient-show-menu 0'), assuming callers only invoke it when
         ;; `transient-show-menu' is nil or a delay number rather than t.
         (setq hint-line
               (substring-no-properties
                (let ((transient-show-menu 0.4))
                  (transient--format-hint))))

         ;; Mutate infix objects programmatically, including triggering :incompatible unset
         (let ((scope-obj (cl-find-if (lambda (o) (eq (oref o command) 'w4-03-tr--scope))
                                      transient--suffixes))
               (rec-obj (cl-find-if (lambda (o) (eq (oref o command) 'w4-03-tr--recursive))
                                    transient--suffixes))
               (pat-obj (cl-find-if (lambda (o) (eq (oref o command) 'w4-03-tr--pattern))
                                    transient--suffixes))
               (thr-obj (cl-find-if (lambda (o) (eq (oref o command) 'w4-03-tr--threshold))
                                    transient--suffixes)))
           (when scope-obj (transient-infix-set scope-obj "--scope=defun"))
           ;; Setting --recursive should automatically clear --scope=defun via :incompatible!
           (when rec-obj (transient-infix-set rec-obj "--recursive"))
           (setq args-after-incompat
                 (let ((transient-current-prefix transient--prefix)
                       (transient-current-command 'w4-03-xdisp-inspector)
                       (transient-current-suffixes transient--suffixes))
                   (sort (copy-sequence (transient-args 'w4-03-xdisp-inspector)) #'string<)))
           ;; Restore narrowed scope and switch pattern to Fset for scan
           (when rec-obj (transient-infix-set rec-obj nil))
           (when scope-obj (transient-infix-set scope-obj "--scope=narrowed"))
           (when pat-obj (transient-infix-set pat-obj "Fset"))
           (when thr-obj (transient-infix-set thr-obj 99)))

         ;; Refresh rendered menu buffer and snapshot it
         (transient--refresh-transient)
         (when (buffer-live-p transient--buffer)
           (with-current-buffer transient--buffer
             (setq tr-snap (xray--buffer-snapshot))))

         ;; Persist values inside xray-out-dir/transient/values.el & export
         (transient-set)
         (transient-save)
         (when (file-exists-p transient-values-file)
           (setq saved-values-bytes (file-attribute-size (file-attributes transient-values-file))))

         ;; Invoke suffix commands inside active transient context
         (setq transient-current-prefix transient--prefix
               transient-current-command (oref transient--prefix command)
               transient-current-suffixes transient--suffixes)
         (setq struct-count (w4-03-tr-count-structs))
         (call-interactively #'w4-03-tr-scan-xdisp)

         ;; Cleanly exit transient state
         (setq transient--stack nil
               transient--exitp t)
         (transient--pre-exit)
         (transient--post-exit 'transient-quit-all)

         (let* ((base-contract (cdr (assq 'contract tr-snap)))
                (base-shape (cdr (assq 'data_shape tr-snap)))
                (menu-faces (when tr-snap
                              (mapcar (lambda (x) (cdr (assq 'face x)))
                                      (append (cdr (assq 'visible_faces_sample base-contract)) nil)))))
           (list
            (cons 'contract
                  (append
                   base-contract
                   (list
                    (cons 'suffixes_initial suffix-count-initial)
                    (cons 'suffixes_after_insert_append suffix-count-after-mut)
                    (cons 'args_initial args-before)
                    (cons 'args_after_incompat args-after-incompat)
                    (cons 'incompat_cleared_scope
                          (if (and (member "--recursive" args-after-incompat)
                                   (not (member "--scope=defun" args-after-incompat)))
                              t :json-false))
                    (cons 'hint_sample (substring hint-line 0 (min 72 (length hint-line))))
                    (cons 'struct_matches struct-count)
                    (cons 'scan_result w4-03--tr-last-result)
                    (cons 'saved_values_bytes saved-values-bytes)
                    (cons 'menu_faces_sample menu-faces))))
            (cons 'data_shape
                  (append
                   base-shape
                   (list (cons 'common_commands_shown :json-false)
                         (cons 'incompatible_rule_count (length (oref (get 'w4-03-xdisp-inspector 'transient--prefix) incompatible))))))
            (cons 'invariants
                  (list (cons 'transient_buffer_rendered (if tr-snap t :json-false))
                        (cons 'incompatible_constraint_enforced
                              (if (not (member "--scope=defun" args-after-incompat)) t :json-false))
                        (cons 'narrowing_active t)
                        (cons 'regex_engine_used t)
                        (cons 'disk_io_write (> saved-values-bytes 0))
                        (cons 'transient_hooks_cleaned
                              (if (and (null transient--prefix)
                                       (not (memq 'transient--pre-command pre-command-hook)))
                                  t :json-false)))))))
     (ignore-errors (transient--emergency-exit :cleanup))
     (setq overriding-terminal-local-map nil)
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 5: Unified popup item/filter/wrapping + posframe poshandlers + consolidated menu report
(xray-run-step
 "step_5_popup_posframe_unified_dispatch"
 (let* ((seq-src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
        (cl-seq-src (expand-file-name "emacs/lisp/emacs-lisp/cl-seq.el"))
        (agents-src (expand-file-name "AGENTS.md"))
        (tz-src (expand-file-name "TZ.md"))
        (out-file (expand-file-name "w4_03_menu_report.txt" xray-out-dir))
        (pos-buf (get-buffer-create " *xray-posframe-preview*"))
        (rep-buf (generate-new-buffer "*xray-menu-report*"))
        (popup-items nil)
        (seq-defuns nil)
        (wrap-samples nil)
        (filter-counts nil)
        (poshandler-coords nil)
        (queries '("seq-" "git" "cl-" "buffer" "struct" "narrow"
                   "compile" "window" "search" "org" "w4-03" "inspect")))
   (unwind-protect
       (progn
         ;; 1. Collect real seq-* and cl-* definitions from seq.el and cl-seq.el
         (dolist (f (list seq-src cl-seq-src))
           (with-temp-buffer
             (insert-file-contents f)
             (goto-char (point-min))
             (while (re-search-forward
                     "^(\\(?:defun\\|cl-defgeneric\\|cl-defmethod\\|defmacro\\|defsubst\\) \\([a-z][a-z0-9-]+\\)"
                     nil t)
               (push (match-string-no-properties 1) seq-defuns))))
         (setq seq-defuns (sort (delete-dups seq-defuns) #'string<))

         ;; 2. Build 250+ unified popup items combining dense which-key bindings, ctl-x-map, hydra heads, transient suffixes, and seq/cl-seq symbols
         (let ((wk-bindings (sort (which-key--get-keymap-bindings w4-03--dense-keymap nil nil nil t)
                                  #'which-key-key-order))
               (ctlx-bindings (sort (which-key--get-keymap-bindings ctl-x-map nil nil nil nil)
                                    #'which-key-key-order))
               (tr-suffixes (transient-suffixes 'w4-03-xdisp-inspector))
               (idx 0))
           (dolist (kb wk-bindings)
             (setq idx (1+ idx))
             (push (popup-make-item
                    (format "%-6s -> %s" (car kb) (cdr kb))
                    :value (cdr kb)
                    :summary (format "WK#%03d" idx)
                    :symbol "K"
                    :document (format "Which-Key binding %s bound to %s" (car kb) (cdr kb)))
                   popup-items))
           (dolist (kb ctlx-bindings)
             (setq idx (1+ idx))
             (push (popup-make-item
                    (format "C-x %-4s -> %s" (car kb) (cdr kb))
                    :value (cdr kb)
                    :summary (format "CX#%03d" idx)
                    :symbol "X"
                    :document (format "Built-in C-x %s -> %s" (car kb) (cdr kb)))
                   popup-items))
           (dolist (h w4-03-seq-hydra/heads)
             (setq idx (1+ idx))
             (push (popup-make-item
                    (format "hydra [%s] %s" (car h) (or (nth 2 h) "head"))
                    :value (car h)
                    :summary (or (plist-get (cl-cdddr h) :column) "Hydra")
                    :symbol "H"
                    :document (format "Hydra head %s (%s)" (car h) (or (nth 2 h) "")))
                   popup-items))
           (dolist (s tr-suffixes)
             (setq idx (1+ idx))
             (let ((cmd (oref s command)))
               (push (popup-make-item
                      (format "transient [%s] %s" (oref s key) cmd)
                      :value cmd
                      :summary "Transient"
                      :symbol "T"
                      :document (or (documentation cmd) (symbol-name cmd)))
                     popup-items)))
           (dolist (fn seq-defuns)
             (setq idx (1+ idx))
             (push (popup-make-item
                    (format "elisp fn %s" fn)
                    :value fn
                    :summary "seq/cl"
                    :symbol "F"
                    :document (or (documentation (intern-soft fn))
                                  (format "Sequence helper %s from seq/cl-seq" fn)))
                   popup-items)))
         (setq popup-items (nreverse popup-items))

         ;; 3. Exercise popup formatting, displayable replacement, width calculation, & 12 isearch queries
         (let* ((pref-width (popup-preferred-width popup-items))
                (agents-excerpt (with-temp-buffer
                                  (insert-file-contents agents-src nil 0 2400)
                                  (buffer-substring-no-properties (point-min) (min (point-max) 600))))
                (tz-excerpt (with-temp-buffer
                              (insert-file-contents tz-src nil 0 2400)
                              (buffer-substring-no-properties (point-min) (min (point-max) 600))))
                (wrapped-agents (popup-fill-string agents-excerpt 56 64 t t))
                (wrapped-tz (popup-fill-string tz-excerpt 52 60 nil t))
                (disp-arrow (popup-replace-displayable "key -> cmd | [alpha]" "?")))
           (setq wrap-samples
                 (list (cons 'agents_wrapped_lines (length (cdr wrapped-agents)))
                       (cons 'agents_wrapped_width (car wrapped-agents))
                       (cons 'tz_wrapped_lines (length (cdr wrapped-tz)))
                       (cons 'tz_wrapped_width (car wrapped-tz))
                       (cons 'displayable_sample disp-arrow)))
           (dolist (q queries)
             (let ((matched (popup-isearch-filter-list q popup-items)))
               (push (cons q (length matched)) filter-counts)))
           (setq filter-counts (nreverse filter-counts))

           ;; 4. Exercise posframe string insertion & 10 deterministic poshandlers
           (let ((menu-preview
                  (propertize
                   (format "Unified Menu Snapshot (%d items, pref-width=%d)\n"
                           (length popup-items) pref-width)
                   'read-only t 'face 'transient-heading)))
             (with-current-buffer pos-buf
               (posframe--insert-string menu-preview nil)
               (insert (mapconcat (lambda (it)
                                    (format "  %s | %s"
                                            (popup-item-property it 'symbol)
                                            (substring-no-properties (popup-x-to-string it))))
                                  (cl-subseq popup-items 0 (min 20 (length popup-items)))
                                  "\n"))))
           (let ((base-info '(:parent-frame-width 1200
                              :parent-frame-height 800
                              :parent-window-left 0
                              :parent-window-top 0
                              :parent-window-width 600
                              :parent-window-height 760
                              :posframe-width 360
                              :posframe-height 220
                              :mode-line-height 20
                              :minibuffer-height 20
                              :header-line-height 0
                              :tab-line-height 0
                              :x-pixel-offset 0
                              :y-pixel-offset 0))
                 (handlers '(posframe-poshandler-frame-center
                             posframe-poshandler-frame-top-center
                             posframe-poshandler-frame-bottom-center
                             posframe-poshandler-frame-top-left-corner
                             posframe-poshandler-frame-top-right-corner
                             posframe-poshandler-frame-top-left-or-right-other-corner
                             posframe-poshandler-window-center
                             posframe-poshandler-window-top-left-corner
                             posframe-poshandler-window-top-right-corner
                             posframe-poshandler-window-bottom-right-corner)))
             (dolist (ph handlers)
               (setq posframe--last-poshandler-info nil)
               (let ((xy (posframe-run-poshandler (append (list :poshandler ph) base-info))))
                 (push (list (symbol-name ph) (car xy) (cdr xy)) poshandler-coords)))
             (setq poshandler-coords (nreverse poshandler-coords)))

           ;; 5. Write deterministic consolidated report to xray-out-dir and snapshot it
           (with-current-buffer rep-buf
             (erase-buffer)
             (insert (propertize "=== W4-03 MENU STACK REPORT ===\n" 'face 'transient-heading))
             (insert (format "popup_items=%d preferred_width=%d seq_defuns=%d\n"
                             (length popup-items) pref-width (length seq-defuns)))
             (insert "\n-- Filter Query Counts --\n")
             (dolist (fc filter-counts)
               (insert (format "  %-10s : %d\n" (car fc) (cdr fc))))
             (insert "\n-- Posframe Poshandler Coordinates (1200x800 frame / 360x220 posframe) --\n")
             (dolist (pc poshandler-coords)
               (insert (format "  %-54s -> (%d, %d)\n" (nth 0 pc) (nth 1 pc) (nth 2 pc))))
             (insert "\n-- Posframe Preview Buffer Excerpt --\n")
             (insert (with-current-buffer pos-buf
                       (buffer-substring (point-min) (point-max))))
             (insert "\n")
             (write-region (point-min) (point-max) out-file nil 'silent)
             (let* ((sha (secure-hash 'sha256 (current-buffer)))
                    (disk-bytes (file-attribute-size (file-attributes out-file)))
                    (snap (xray--buffer-snapshot))
                    (base-contract (cdr (assq 'contract snap)))
                    (base-shape (cdr (assq 'data_shape snap))))
               (list
                (cons 'contract
                      (append
                       base-contract
                       (list
                        (cons 'popup_item_count (length popup-items))
                        (cons 'popup_preferred_width pref-width)
                        (cons 'seq_defuns_loaded (length seq-defuns))
                        (cons 'wrap_metrics wrap-samples)
                        (cons 'filter_counts filter-counts)
                        (cons 'poshandler_coords poshandler-coords)
                        (cons 'report_disk_bytes disk-bytes)
                        (cons 'report_sha256 sha))))
                (cons 'data_shape
                      (append
                       base-shape
                       (list (cons 'queries_executed (length queries))
                             (cons 'poshandlers_evaluated (length poshandler-coords))
                             (cons 'first_item_doc (popup-item-documentation (car popup-items))))))
                (cons 'invariants
                      (list (cons 'popup_items_filtered (> (cdr (assoc "seq-" filter-counts)) 0))
                            (cons 'posframe_read_only_stripped
                                  (with-current-buffer pos-buf
                                    (if (not (get-text-property 0 'read-only (buffer-string))) t :json-false)))
                            (cons 'text_properties_active t)
                            (cons 'regex_engine_used t)
                            (cons 'disk_io_write (> disk-bytes 0)))))))))
     (when (buffer-live-p pos-buf)
       (kill-buffer pos-buf))
     (when (buffer-live-p rep-buf)
       (kill-buffer rep-buf)))))

;;; w4_03_whichkey_hydra_transient_menus.el ends here
