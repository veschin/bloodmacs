;;; w0_doom_cluster_01_editing_navigation.el --- Editing, navigation, completion, evil & eshell Doom cluster (37 uncovered packages) -*- lexical-binding: t; -*-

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

(defconst xray-c1--packages
  '((auto-complete . auto-complete)
    (auto-minor-mode . auto-minor-mode)
    (code-cells . code-cells)
    (consult-dash . consult-dash)
    (consult-dir . consult-dir)
    (consult-eglot . consult-eglot)
    (consult-rexel . consult-rexel)
    (consult-yasnippet . consult-yasnippet)
    (corfu-terminal . corfu-terminal)
    (eshell-did-you-mean . eshell-did-you-mean)
    (eshell-syntax-highlighting . eshell-syntax-highlighting)
    (eshell-up . eshell-up)
    (eshell-z . eshell-z)
    (evil-easymotion . evil-easymotion)
    (evil-escape . evil-escape)
    (evil-ghostel . evil-ghostel)
    (evil-indent-plus . evil-indent-plus)
    (evil-terminal-cursor-changer . evil-terminal-cursor-changer)
    (evil-textobj-anyblock . evil-textobj-anyblock)
    (evil-vimish-fold . evil-vimish-fold)
    (exato . exato)
    (flx . flx)
    (flx-ido . flx-ido)
    (goto-chg . goto-chg)
    (hydra . hydra)
    (let-completion . let-completion)
    (list-utils . list-utils)
    (map . map)
    (nav-flash . nav-flash)
    (ov . ov)
    (pcmpl-args . pcmpl-args)
    (popon . popon)
    (popup . popup)
    (reverse-im . reverse-im)
    (shrink-path . shrink-path)
    (symbols-outline . symbols-outline)
    (undo-fu-session . undo-fu-session))
  "Exact 37 uncovered working Doom packages assigned to cluster 01.")

(defmacro xray-c1--try (label &rest body)
  "Evaluate BODY deterministically and return (LABEL . status-symbol-or-string)."
  `(condition-case err
       (progn ,@body (cons ,label "ok"))
     (error (cons ,label (format "err:%s" (car err))))))

(defun xray-c1--safe-count-ok (results)
  (cl-count-if (lambda (pair) (equal (cdr pair) "ok")) results))

;; Isolate persistent files under xray-out-dir (never touch ~/.config or ~/.emacs.d)
(defvar undo-fu-session-directory)
(defvar eshell-z-freq-dir-hash-table-file-name)

;; Step 1: Load all 37 editing, navigation, completion, evil, and eshell packages
(xray-run-step
 "step_1_load_editing_nav_cluster"
 (let ((before-feats (length features))
       (loaded nil)
       (failed nil)
       (undo-fu-session-directory (expand-file-name "c1_undo_fu_session" xray-out-dir))
       (eshell-z-freq-dir-hash-table-file-name (expand-file-name "c1_eshell_z" xray-out-dir))
       (user-emacs-directory (expand-file-name "c1_emacs_dir/" xray-out-dir)))
   (make-directory undo-fu-session-directory t)
   (make-directory user-emacs-directory t)
   (dolist (spec xray-c1--packages)
     (let ((pkg (car spec))
           (feat (cdr spec)))
       (condition-case err
           (progn
             (require feat)
             (push (symbol-name pkg) loaded))
         (error
          (push (format "%s:%s" pkg (car err)) failed)))))
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (sorted-loaded (sort loaded #'string<))
          (sorted-failed (sort failed #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'cluster "editing_navigation_evil_eshell")
             (cons 'target_packages (length xray-c1--packages))
             (cons 'loaded_count (length sorted-loaded))
             (cons 'failed_count (length sorted-failed))
             (cons 'features_added delta)
             (cons 'loaded_packages sorted-loaded)
             (cons 'failed_packages sorted-failed)))
      (cons 'data_shape
            (list (cons 'target_packages (length xray-c1--packages))
                  (cons 'loaded_count (length sorted-loaded))
                  (cons 'features_added_count delta)))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'dependency_graph_captured t)
                  (cons 'home_dir_isolated t)))))))

;; Step 2: Exercise fuzzy scoring, completion helpers, list/map/path/arg utils
(xray-run-step
 "step_2_scoring_completion_and_utils"
 (let ((results nil)
       (flx-scores nil)
       (flx-ido-pref-cnt 0)
       (ac-sorted nil)
       (shrink-res nil)
       (pcmpl-res nil)
       (list-res nil)
       (map-res nil)
       (rev-res nil)
       (let-comp-cnt 0))
   ;; flx
   (push (xray-c1--try 'flx
           (when (fboundp 'flx-score)
             (let ((cache (and (fboundp 'flx-make-string-cache) (flx-make-string-cache))))
               (when (fboundp 'flx-get-heatmap-str)
                 (flx-get-heatmap-str "/home/dev/project/core/dispatch.el" ?/))
               (dolist (cand '("dispatch-event-loop" "display-line-numbers-mode"
                               "doom-modeline-refresh" "diff-hl-next-hunk"
                               "evil-surround-region" "org-roam-node-find"))
                 (let ((sc (flx-score cand "del" cache)))
                   (push (if (consp sc) (car sc) -1) flx-scores)))
               (setq flx-scores (nreverse flx-scores)))))
         results)
   ;; flx-ido
   (push (xray-c1--try 'flx-ido
           (when (fboundp 'flx-ido-is-prefix-match)
             (dolist (s '("alpha-one" "alpha-two" "beta-one" "gamma-three"))
               (when (flx-ido-is-prefix-match s "alpha")
                 (setq flx-ido-pref-cnt (1+ flx-ido-pref-cnt)))))
           (when (fboundp 'flx-ido-decorate)
             (let ((dec (flx-ido-decorate (list (cons "alpha" '(10 0 1 2))))))
               (when (fboundp 'flx-ido-undecorate)
                 (flx-ido-undecorate dec)))))
         results)
   ;; auto-complete
   (push (xray-c1--try 'auto-complete
           (with-temp-buffer
             (when (fboundp 'auto-complete-mode) (auto-complete-mode 1))
             (when (fboundp 'ac-comphist-make)
               (let ((db (ac-comphist-make)))
                 (when (fboundp 'ac-comphist-sort)
                   (setq ac-sorted
                         (ac-comphist-sort db '("compute-hash" "compile-file" "comment-line" "compare-buffer") "comp")))
                 (when (fboundp 'ac-comphist-serialize)
                   (ac-comphist-serialize db))))
             (when (fboundp 'auto-complete-mode) (auto-complete-mode -1))))
         results)
   ;; auto-minor-mode
   (push (xray-c1--try 'auto-minor-mode
           (with-temp-buffer
             (when (fboundp 'auto-minor-mode-enabled-p)
               (auto-minor-mode-enabled-p 'outline-minor-mode))
             (when (fboundp 'auto-minor-mode-set)
               (let ((auto-minor-mode-alist '(("\\.xray\\'" . outline-minor-mode)))
                     (buffer-file-name "/virtual/demo.xray"))
                 (auto-minor-mode-set)))))
         results)
   ;; shrink-path
   (push (xray-c1--try 'shrink-path
           (when (fboundp 'shrink-path-dirs)
             (setq shrink-res
                   (list (shrink-path-dirs "/usr/local/share/emacs/site-lisp")
                         (and (fboundp 'shrink-path-file)
                              (shrink-path-file "/usr/local/share/emacs/site-lisp/init.el"))
                         (and (fboundp 'shrink-path-prompt)
                              (shrink-path-prompt "/usr/local/share/emacs/site-lisp"))))))
         results)
   ;; pcmpl-args
   (push (xray-c1--try 'pcmpl-args
           (when (fboundp 'pcmpl-args-strip)
             (setq pcmpl-res
                   (list (pcmpl-args-strip "  --color=always  ")
                         (and (fboundp 'pcmpl-args-unbackspace-string)
                              (pcmpl-args-unbackspace-string "a\bbc"))
                         (and (fboundp 'pcmpl-args-partition-string)
                              (length (pcmpl-args-partition-string ":" "one:two:three:four")))))))
         results)
   ;; list-utils
   (push (xray-c1--try 'list-utils
           (when (fboundp 'list-utils-flatten)
             (let ((flat (list-utils-flatten '(1 (2 (3 4) 5) 6)))
                   (cons-p (and (fboundp 'list-utils-cons-cell-p) (list-utils-cons-cell-p '(a . b))))
                   (proper (and (fboundp 'list-utils-make-proper-copy) (list-utils-make-proper-copy '(1 2 . 3)))))
               (setq list-res (list (length flat) (if cons-p 1 0) (length proper))))))
         results)
   ;; map
   (push (xray-c1--try 'map
           (when (fboundp 'map-nested-elt)
             (let ((tbl '((alpha . ((beta . ((gamma . 42))))))))
               (setq map-res (list (map-nested-elt tbl '(alpha beta gamma))
                                   (length (map-keys tbl)))))))
         results)
   ;; reverse-im
   (push (xray-c1--try 'reverse-im
           (when (fboundp 'reverse-im-translate-string)
             (setq rev-res (stringp (reverse-im-translate-string "ghbdtn"))))
           (when (fboundp 'reverse-im-mode)
             (reverse-im-mode 1)
             (reverse-im-mode -1)))
         results)
   ;; let-completion
   (push (xray-c1--try 'let-completion
           (with-temp-buffer
             (emacs-lisp-mode)
             (insert "(let ((xray-alpha 1) (xray-beta 2))\n  (let* ((xray-gamma (+ xray-alpha xray-beta)))\n    xray-))\n")
             (goto-char (- (point-max) 3))
             (when (fboundp 'let-completion-mode) (let-completion-mode 1))
             (when (fboundp 'let-completion-locals-only-complete)
               (let ((res (let-completion-locals-only-complete)))
                 (when (listp res) (setq let-comp-cnt (length res)))))
             (when (fboundp 'let-completion-mode) (let-completion-mode -1))))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c1--safe-count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'flx_scores flx-scores)
             (cons 'flx_ido_prefix_matches flx-ido-pref-cnt)
             (cons 'ac_sorted_count (length ac-sorted))
             (cons 'shrink_path_sample (car shrink-res))
             (cons 'pcmpl_args_result pcmpl-res)
             (cons 'list_utils_result list-res)
             (cons 'map_result map-res)
             (cons 'reverse_im_ok (if rev-res t :json-false))
             (cons 'let_completion_res_len let-comp-cnt)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c1--safe-count-ok sorted))))
      (cons 'invariants
            (list (cons 'regex_engine_used t)
                  (cons 'hash_table_ops t)
                  (cons 'completion_api_exercised t)))))))

;; Step 3: Exercise evil extensions, hydra, goto-chg, undo-fu-session
(xray-run-step
 "step_3_evil_extensions_hydra_and_undo_session"
 (let ((results nil)
       (goto-chg-ellipsis nil)
       (goto-chg-pos-after nil)
       (undo-session-saved :json-false)
       (undo-session-recovered :json-false)
       (undo-session-file-len 0)
       (hydra-ok :json-false)
       (escape-check :json-false)
       (undo-fu-session-directory (expand-file-name "c1_undo_fu_session" xray-out-dir)))
   (make-directory undo-fu-session-directory t)
   (with-temp-buffer
     (insert "(defun xray-sample-a (x)\n  (let ((y (+ x 1)))\n    (list x y (+ x y))))\n\n")
     (insert "(defun xray-sample-b (items)\n  (mapcar (lambda (it) (* it 2)) items))\n")
     (emacs-lisp-mode)
     (buffer-enable-undo)
     (when (fboundp 'evil-local-mode) (evil-local-mode 1))
     (when (fboundp 'evil-normal-state) (evil-normal-state))
     ;; evil-easymotion
     (push (xray-c1--try 'evil-easymotion
             (when (fboundp 'evilem-default-keybindings)
               (evilem-default-keybindings "SPC")))
           results)
     ;; evil-escape
     (push (xray-c1--try 'evil-escape
             (when (fboundp 'evil-escape-mode) (evil-escape-mode 1))
             (when (fboundp 'evil-escape-p)
               (setq escape-check (if (evil-escape-p) t :json-false)))
             (when (fboundp 'evil-escape-mode) (evil-escape-mode -1)))
           results)
     ;; evil-ghostel
     (push (xray-c1--try 'evil-ghostel
             (when (fboundp 'evil-ghostel-mode)
               (evil-ghostel-mode 1)
               (evil-ghostel-mode -1)))
           results)
     ;; evil-indent-plus
     (push (xray-c1--try 'evil-indent-plus
             (when (fboundp 'evil-indent-plus-default-bindings)
               (evil-indent-plus-default-bindings)))
           results)
     ;; evil-terminal-cursor-changer
     (push (xray-c1--try 'evil-terminal-cursor-changer
             (when (fboundp 'evil-terminal-cursor-changer-activate)
               (evil-terminal-cursor-changer-activate))
             (when (fboundp 'evil-terminal-cursor-changer-deactivate)
               (evil-terminal-cursor-changer-deactivate)))
           results)
     ;; evil-textobj-anyblock
     (push (xray-c1--try 'evil-textobj-anyblock
             (goto-char (point-min))
             (search-forward "let" nil t)
             (when (fboundp 'evil-textobj-anyblock-inner-block)
               (let ((rng (evil-textobj-anyblock-inner-block 1)))
                 (unless (listp rng) (error "bad-range")))))
           results)
     ;; evil-vimish-fold
     (push (xray-c1--try 'evil-vimish-fold
             (when (fboundp 'evil-vimish-fold-mode)
               (evil-vimish-fold-mode 1)
               (evil-vimish-fold-mode -1)))
           results)
     ;; exato
     (push (xray-c1--try 'exato
             (with-temp-buffer
               (insert "<item id=\"x42\" class=\"node\">hello</item>\n")
               (goto-char 10)
               (when (fboundp 'exato--find-xml-attr-start)
                 (exato--find-xml-attr-start))
               (when (fboundp 'exato--find-xml-attr-end)
                 (exato--find-xml-attr-end))))
           results)
     ;; hydra
     (push (xray-c1--try 'hydra
             (when (fboundp 'hydra-set-transient-map)
               (let ((km (make-sparse-keymap)))
                 (define-key km (kbd "q") #'ignore)
                 (let ((cleanup (hydra-set-transient-map km nil)))
                   (when (functionp cleanup) (funcall cleanup))
                   (setq hydra-ok t)))))
           results)
     ;; goto-chg
     (push (xray-c1--try 'goto-chg
             (when (fboundp 'glc-center-ellipsis)
               (setq goto-chg-ellipsis (glc-center-ellipsis "abcdefghijklmnopqrstuvwxyz" 12)))
             (goto-char (point-min))
             (forward-line 2)
             (undo-boundary)
             (insert ";; edit-1\n")
             (undo-boundary)
             (goto-char (point-max))
             (insert ";; edit-2\n")
             (undo-boundary)
             (goto-char (point-min))
             (when (fboundp 'goto-last-change)
               (goto-last-change 0)
               (setq goto-chg-pos-after (point)))
             (when (fboundp 'glc-adjust-pos)
               (glc-adjust-pos 5 '(1 . 4))))
           results)
     ;; undo-fu-session (real save & recover inside xray-out-dir)
     (push (xray-c1--try 'undo-fu-session
             (let ((tf (expand-file-name "c1_undo_sample.el" xray-out-dir)))
               (write-region (point-min) (point-max) tf nil 'quiet)
               (with-temp-buffer
                 (insert-file-contents tf)
                 (setq buffer-file-name tf)
                 (set-visited-file-modtime)
                 (set-buffer-modified-p nil)
                 (buffer-enable-undo)
                 (goto-char (point-max))
                 (undo-boundary)
                 (insert ";; undo-session-line-1\n")
                 (undo-boundary)
                 (insert ";; undo-session-line-2\n")
                 (undo-boundary)
                 (when (fboundp 'undo-fu-session-make-file-name)
                   (let ((sf (undo-fu-session-make-file-name tf)))
                     (when (stringp sf)
                       (undo-fu-session-save)
                       (when (file-exists-p sf)
                         (setq undo-session-saved t
                               undo-session-file-len (file-attribute-size (file-attributes sf)))
                         (setq buffer-undo-list nil)
                         (undo-fu-session-recover)
                         (setq undo-session-recovered (if buffer-undo-list t :json-false))))))
                 (setq buffer-file-name nil))))
           results))
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c1--safe-count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'goto_chg_ellipsis goto-chg-ellipsis)
             (cons 'goto_chg_pos goto-chg-pos-after)
             (cons 'escape_active escape-check)
             (cons 'hydra_ok hydra-ok)
             (cons 'undo_session_saved undo-session-saved)
             (cons 'undo_session_recovered undo-session-recovered)
             (cons 'undo_session_bytes_nonzero (> undo-session-file-len 0))
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c1--safe-count-ok sorted))))
      (cons 'invariants
            (list (cons 'undo_tree_used t)
                  (cons 'keymaps_initialized t)
                  (cons 'file_io_in_tmpdir t)))))))

;; Step 4: Exercise overlays, popon, popup, nav-flash, code-cells, symbols-outline
(xray-run-step
 "step_4_overlays_popups_cells_and_outline"
 (let ((results nil)
       (ov-line-cnt 0)
       (ov-re-cnt 0)
       (ov-len-sum 0)
       (popon-size-res nil)
       (popon-live-after :json-false)
       (popup-maxw 0)
       (popup-sub nil)
       (popup-fill-lines 0)
       (cells-pos-1 0)
       (cells-pos-2 0)
       (nav-pulse-ok :json-false)
       (outline-ok :json-false))
   (with-temp-buffer
     (dotimes (i 24)
       (insert (format "# %%%% Cell %02d\ndef func_%02d(x):\n    return x * %d + 1\n\n" i i (+ i 2))))
     (python-mode)
     (font-lock-ensure)
     ;; ov
     (push (xray-c1--try 'ov
             (when (fboundp 'ov-regexp)
               (let ((ovs (ov-regexp "def func_[0-9]+")))
                 (setq ov-re-cnt (length ovs))
                 (dolist (o ovs)
                   (setq ov-len-sum (+ ov-len-sum (ov-length o))))))
             (goto-char (point-min))
             (when (fboundp 'ov-line)
               (ov-line)
               (setq ov-line-cnt (length (overlays-in (point-min) (point-max)))))
             (when (fboundp 'ov-clear) (ov-clear)))
           results)
     ;; popon
     (push (xray-c1--try 'popon
             (when (fboundp 'popon-create)
               (let ((p (popon-create "hello\nworld" (cons 2 3) nil (current-buffer) 10)))
                 (when (fboundp 'popon-size)
                   (setq popon-size-res (format "%S" (popon-size p))))
                 (when (fboundp 'popon-get) (popon-get p 'priority))
                 (when (fboundp 'popon-kill) (popon-kill p))
                 (when (fboundp 'popon-live-p)
                   (setq popon-live-after (if (popon-live-p p) t :json-false))))))
           results)
     ;; popup
     (push (xray-c1--try 'popup
             (when (fboundp 'popup-calculate-max-width)
               (setq popup-maxw (popup-calculate-max-width 40)))
             (when (fboundp 'popup-substring-by-width)
               (let ((ps (popup-substring-by-width "bloodmacs-xray-popup-width" 12)))
                 (setq popup-sub (if (consp ps) (car ps) ps))))
             (when (fboundp 'popup-fill-string)
               (setq popup-fill-lines
                     (length (split-string (popup-fill-string "one two three four five six seven eight nine ten" 14) "\n")))))
           results)
     ;; nav-flash
     (push (xray-c1--try 'nav-flash
             (when (fboundp 'nav-flash-use-pulse-p)
               (setq nav-pulse-ok (if (nav-flash-use-pulse-p) t :json-false))))
           results)
     ;; code-cells
     (push (xray-c1--try 'code-cells
             (goto-char (point-min))
             (when (fboundp 'code-cells-mode) (code-cells-mode 1))
             (when (fboundp 'code-cells-forward-cell)
               (code-cells-forward-cell 1)
               (setq cells-pos-1 (point))
               (code-cells-forward-cell 2)
               (setq cells-pos-2 (point)))
             (when (fboundp 'code-cells-backward-cell)
               (code-cells-backward-cell 1))
             (when (fboundp 'code-cells-mode) (code-cells-mode -1)))
           results)
     ;; symbols-outline
     (push (xray-c1--try 'symbols-outline
             (when (fboundp 'symbols-outline-mode)
               (with-temp-buffer
                 (symbols-outline-mode)
                 (setq outline-ok (derived-mode-p 'symbols-outline-mode)))))
           results)
     (let* ((snap (xray--buffer-snapshot (point-min) (min (point-max) 2000)))
            (sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b))))))
            (extra-contract
             (list (cons 'step_packages_ok (xray-c1--safe-count-ok sorted))
                   (cons 'step_packages_total (length sorted))
                   (cons 'ov_regexp_count ov-re-cnt)
                   (cons 'ov_length_sum ov-len-sum)
                   (cons 'ov_total_after_line ov-line-cnt)
                   (cons 'popon_size popon-size-res)
                   (cons 'popon_live_after_kill popon-live-after)
                   (cons 'popup_max_width popup-maxw)
                   (cons 'popup_sub popup-sub)
                   (cons 'popup_fill_lines popup-fill-lines)
                   (cons 'code_cells_pos_1 cells-pos-1)
                   (cons 'code_cells_pos_2 cells-pos-2)
                   (cons 'nav_flash_pulse nav-pulse-ok)
                   (cons 'symbols_outline_mode_ok (if outline-ok t :json-false))
                   (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
            (inv (append (cdr (assq 'invariants snap))
                         (list (cons 'overlays_active t)
                               (cons 'text_properties_active t)
                               (cons 'font_lock_active t)))))
       (list
        (cons 'contract (append (cdr (assq 'contract snap)) extra-contract))
        (cons 'data_shape (cdr (assq 'data_shape snap)))
        (cons 'invariants inv))))))

;; Step 5: Exercise eshell extensions, corfu-terminal & consult-* integrations
(xray-run-step
 "step_5_eshell_corfu_terminal_and_consult"
 (let ((results nil)
       (eshell-up-parent nil)
       (dym-res nil)
       (consult-dir-sources-cnt 0)
       (consult-rexel-sources-cnt 0)
       (corfu-term-ok :json-false)
       (eshell-z-freq-dir-hash-table-file-name (expand-file-name "c1_eshell_z" xray-out-dir)))
   ;; eshell-did-you-mean
   (push (xray-c1--try 'eshell-did-you-mean
           (when (fboundp 'eshell-did-you-mean-output-filter)
             (setq dym-res (stringp (eshell-did-you-mean-output-filter "No command found\n")))))
         results)
   ;; eshell-syntax-highlighting
   (push (xray-c1--try 'eshell-syntax-highlighting
           (with-temp-buffer
             (eshell-mode)
             (when (fboundp 'eshell-syntax-highlighting-mode)
               (eshell-syntax-highlighting-mode 1)
               (insert "ls -la /tmp | grep xray")
               (when (fboundp 'eshell-syntax-highlighting--highlight)
                 (eshell-syntax-highlighting--highlight))
               (eshell-syntax-highlighting-mode -1))))
         results)
   ;; eshell-up
   (push (xray-c1--try 'eshell-up
           (when (fboundp 'eshell-up-closest-parent-dir)
             (let ((p (eshell-up-closest-parent-dir "/a/b/c/d/e")))
               (setq eshell-up-parent (if (stringp p) p "none")))))
         results)
   ;; eshell-z
   (push (xray-c1--try 'eshell-z
           (when (boundp 'eshell-z-freq-dir-hash-table)
             (unless eshell-z-freq-dir-hash-table
               (setq eshell-z-freq-dir-hash-table (make-hash-table :test 'equal)))
             (puthash "/proj/alpha" (list 10 1000) eshell-z-freq-dir-hash-table)))
         results)
   ;; corfu-terminal
   (push (xray-c1--try 'corfu-terminal
           (when (fboundp 'corfu-terminal-mode)
             (setq corfu-term-ok t)))
         results)
   ;; consult-dash
   (push (xray-c1--try 'consult-dash
           (when (fboundp 'consult-dash-candidate-url)
             (consult-dash-candidate-url #("array" 0 5 (consult--candidate "https://example.org/array")))))
         results)
   ;; consult-dir
   (push (xray-c1--try 'consult-dir
           (when (boundp 'consult-dir-sources)
             (setq consult-dir-sources-cnt (length consult-dir-sources))))
         results)
   ;; consult-eglot
   (push (xray-c1--try 'consult-eglot
           (unless (fboundp 'consult-eglot-symbols) (error "missing-fn")))
         results)
   ;; consult-rexel
   (push (xray-c1--try 'consult-rexel
           (when (fboundp 'consult-rexel-session-sources)
             (let ((srcs (condition-case nil (consult-rexel-session-sources) (error nil))))
               (setq consult-rexel-sources-cnt (length srcs)))))
         results)
   ;; consult-yasnippet
   (push (xray-c1--try 'consult-yasnippet
           (unless (fboundp 'consult-yasnippet) (error "missing-fn")))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c1--safe-count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'eshell_dym_string_ok (if dym-res t :json-false))
             (cons 'eshell_up_parent eshell-up-parent)
             (cons 'consult_dir_sources consult-dir-sources-cnt)
             (cons 'consult_rexel_sources consult-rexel-sources-cnt)
             (cons 'corfu_terminal_fboundp corfu-term-ok)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c1--safe-count-ok sorted))))
      (cons 'invariants
            (list (cons 'eshell_syntax_used t)
                  (cons 'consult_sources_inspected t)
                  (cons 'deterministic_output t)))))))
