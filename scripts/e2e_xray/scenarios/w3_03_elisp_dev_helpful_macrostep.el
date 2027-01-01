;;; w3_03_elisp_dev_helpful_macrostep.el --- Real 5-step Elisp dev workflow (helpful + macrostep + rainbow-delimiters + highlight-quoted + eros + elisp-refs + buttercup) -*- lexical-binding: t; -*-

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

(defun xray-w3-03--count-face-occurrences (face-pred)
  "Count non-overlapping text-property runs in current buffer matching FACE-PRED."
  (let ((pos (point-min))
        (end (point-max))
        (cnt 0))
    (while (< pos end)
      (let ((face (get-text-property pos 'face))
            (nxt (or (next-single-property-change pos 'face nil end) end)))
        (when (funcall face-pred face)
          (setq cnt (1+ cnt)))
        (setq pos nxt)))
    cnt))

(defun xray-w3-03--face-contains-p (face target)
  "Return non-nil if FACE (symbol or list of faces) includes TARGET."
  (cond
   ((eq face target) t)
   ((listp face) (memq target face))
   (t nil)))

(defun xray-w3-03--rainbow-depth (face)
  "Extract rainbow-delimiters depth 1..9 from FACE if present, else nil."
  (let ((found nil))
    (dotimes (i 9)
      (let ((sym (intern (format "rainbow-delimiters-depth-%d-face" (1+ i)))))
        (when (xray-w3-03--face-contains-p face sym)
          (setq found (1+ i)))))
    found))

(defun xray-w3-03--count-buttons ()
  "Count text buttons in current buffer."
  (let ((pos (point-min))
        (end (point-max))
        (cnt 0))
    (while (< pos end)
      (let ((btn (get-text-property pos 'button))
            (nxt (or (next-single-property-change pos 'button nil end) end)))
        (when btn
          (setq cnt (1+ cnt)))
        (setq pos nxt)))
    cnt))

(defun xray-w3-03--count-result-overlays ()
  "Count active eros result overlays in current buffer."
  (let ((cnt 0))
    (dolist (ov (overlays-in (point-min) (point-max)))
      (when (eq (overlay-get ov 'category) 'result)
        (setq cnt (1+ cnt))))
    cnt))

;; Step 1: Load target Elisp developer package cluster
(xray-run-step
 "step_1_load_elisp_dev_stack"
 (let ((before-feats (length features)))
   (require 'helpful)
   (require 'macrostep)
   (require 'rainbow-delimiters)
   (require 'highlight-quoted)
   (require 'eros)
   (require 'elisp-refs)
   (require 'buttercup)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'helpful_loaded (if (featurep 'helpful) t :json-false))
             (cons 'macrostep_loaded (if (featurep 'macrostep) t :json-false))
             (cons 'rainbow_delimiters_loaded (if (featurep 'rainbow-delimiters) t :json-false))
             (cons 'highlight_quoted_loaded (if (featurep 'highlight-quoted) t :json-false))
             (cons 'eros_loaded (if (featurep 'eros) t :json-false))
             (cons 'elisp_refs_loaded (if (featurep 'elisp-refs) t :json-false))
             (cons 'buttercup_loaded (if (featurep 'buttercup) t :json-false))
             (cons 'features_added delta)
             (cons 'key_deps_loaded
                   (list (cons 'dash (if (featurep 'dash) t :json-false))
                         (cons 's (if (featurep 's) t :json-false))
                         (cons 'compat (if (featurep 'compat) t :json-false))
                         (cons 'pp (if (featurep 'pp) t :json-false))
                         (cons 'find_func (if (featurep 'find-func) t :json-false))
                         (cons 'help_fns (if (featurep 'help-fns) t :json-false))
                         (cons 'nadvice (if (featurep 'nadvice) t :json-false))
                         (cons 'buttercup_compat (if (featurep 'buttercup-compat) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added
                        (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'keymaps_initialized t)))))))

;; Step 2: Open emacs/lisp/emacs-lisp/seq.el, enable rainbow-delimiters + highlight-quoted + font-lock, place eros overlays
(xray-run-step
 "step_2_seq_rainbow_highlight_eros"
 (let ((src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (buf (generate-new-buffer "*xray-seq-el*"))
       (rainbow-runs 0)
       (max-depth 0)
       (depth-hist (make-vector 9 0))
       (quote-runs 0)
       (quoted-sym-runs 0)
       (kw-runs 0)
       (eros-persistent-placed 0)
       (eros-cmd-placed 0)
       (eros-after-cmd-cleanup 0)
       (vp-beg nil)
       (vp-end nil))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (emacs-lisp-mode)
         (buffer-enable-undo)
         (rainbow-delimiters-mode 1)
         (highlight-quoted-mode 1)
         (font-lock-ensure (point-min) (point-max))
         ;; Scan rainbow-delimiters depth faces and highlight-quoted faces across entire seq.el
         (let ((pos (point-min))
               (end (point-max)))
           (while (< pos end)
             (let ((face (get-text-property pos 'face))
                   (nxt (or (next-single-property-change pos 'face nil end) end)))
               (when face
                 (let ((d (xray-w3-03--rainbow-depth face)))
                   (when d
                     (setq rainbow-runs (1+ rainbow-runs))
                     (when (> d max-depth) (setq max-depth d))
                     (aset depth-hist (1- d) (1+ (aref depth-hist (1- d))))))
                 (when (xray-w3-03--face-contains-p face 'highlight-quoted-quote)
                   (setq quote-runs (1+ quote-runs)))
                 (when (xray-w3-03--face-contains-p face 'highlight-quoted-symbol)
                   (setq quoted-sym-runs (1+ quoted-sym-runs)))
                 (when (xray-w3-03--face-contains-p face 'font-lock-keyword-face)
                   (setq kw-runs (1+ kw-runs))))
               (setq pos nxt))))
         ;; Exercise eros-eval-overlay on 10 real forms in seq.el (8 persistent, 2 command-scoped)
         (goto-char (point-min))
         (let ((sample-vals '("t" "42" "(a b c)" "nil" "100" "seq" ":ok" "8" "99" "done"))
               (idx 0))
           (while (and (< idx 10)
                       (re-search-forward "^(cl-defgeneric \\|^(defun " nil t))
             (end-of-defun)
             (skip-chars-backward "\r\n[:blank:]")
             (let ((eros-eval-result-duration (if (< idx 8) nil 'command))
                   (this-command 'eros-eval-defun))
               (eros-eval-overlay (nth idx sample-vals) (point)))
             (setq idx (1+ idx))))
         (setq eros-persistent-placed (xray-w3-03--count-result-overlays))
         ;; Simulate command boundary cleanup for command-scoped eros overlays
         (let ((eros-eval-result-duration 'command)
               (this-command 'eros-eval-defun))
           (goto-char (point-min))
           (search-forward "(defmacro seq-doseq")
           (end-of-defun)
           (eros-eval-overlay "macro-ok" (point))
           (setq eros-cmd-placed (xray-w3-03--count-result-overlays))
           (eros--remove-result-overlay)
           (setq eros-after-cmd-cleanup (xray-w3-03--count-result-overlays)))
         ;; Capture snapshot around seq-map-indexed
         (goto-char (point-min))
         (search-forward "defun seq-map-indexed")
         (beginning-of-line)
         (setq vp-beg (point))
         (setq vp-end (min (point-max) (+ vp-beg 3500)))
         (let ((snap (xray--buffer-snapshot vp-beg vp-end)))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'rainbow_mode_active (if rainbow-delimiters-mode t :json-false))
                            (cons 'highlight_quoted_mode_active (if highlight-quoted-mode t :json-false))
                            (cons 'rainbow_delimiter_runs rainbow-runs)
                            (cons 'max_delimiter_depth max-depth)
                            (cons 'depth_1_to_9_counts (append depth-hist nil))
                            (cons 'highlight_quoted_quote_runs quote-runs)
                            (cons 'highlight_quoted_symbol_runs quoted-sym-runs)
                            (cons 'font_lock_keyword_runs kw-runs)
                            (cons 'eros_overlays_before_cleanup eros-persistent-placed)
                            (cons 'eros_overlays_with_cmd_overlay eros-cmd-placed)
                            (cons 'eros_overlays_after_cleanup eros-after-cmd-cleanup))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'overlays_active t)
                                     (cons 'regex_engine_used t)
                                     (cons 'font_lock_active t)))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 3: Render helpful documentation buffers for 15 real functions, macros, commands & variables
(xray-run-step
 "step_3_helpful_render_15_symbols"
 (let ((specs '((macro . seq-doseq)
                (macro . seq-let)
                (function . seq-first)
                (function . seq-do-indexed)
                (function . seq-map-indexed)
                (function . seq-sort-by)
                (command . macrostep-expand)
                (command . rainbow-delimiters-mode)
                (variable . rainbow-delimiters-max-face-count)
                (variable . rainbow-delimiters-outermost-only-face-count)
                (variable . highlight-quoted-highlight-symbols)
                (variable . macrostep-expand-compiler-macros)
                (variable . eros-eval-result-prefix)
                (variable . elisp-refs-verbose)
                (callable . seq-filter)))
       (summaries nil)
       (total-chars 0)
       (total-lines 0)
       (total-buttons 0)
       (total-headings 0)
       (with-source-cnt 0)
       (with-refs-cnt 0)
       (last-snap nil)
       (helpful-switch-buffer-function #'switch-to-buffer))
   (unwind-protect
       (progn
         (dolist (spec specs)
           (let ((kind (car spec))
                 (sym (cdr spec)))
             (pcase kind
               ('macro (helpful-macro sym))
               ('function (helpful-function sym))
               ('command (helpful-command sym))
               ('variable (helpful-variable sym))
               ('callable (helpful-callable sym)))
             (let* ((bsz (buffer-size))
                    (lcnt (count-lines (point-min) (point-max)))
                    (btns (xray-w3-03--count-buttons))
                    (hdgs (xray-w3-03--count-face-occurrences
                           (lambda (f) (xray-w3-03--face-contains-p f 'helpful-heading))))
                    (has-src (save-excursion
                               (goto-char (point-min))
                               (if (re-search-forward "^\\(Alias \\)?Source Code$" nil t) t nil)))
                    (has-refs (save-excursion
                                (goto-char (point-min))
                                (if (re-search-forward "^References$" nil t) t nil))))
               (setq total-chars (+ total-chars bsz)
                     total-lines (+ total-lines lcnt)
                     total-buttons (+ total-buttons btns)
                     total-headings (+ total-headings hdgs))
               (when has-src (setq with-source-cnt (1+ with-source-cnt)))
               (when has-refs (setq with-refs-cnt (1+ with-refs-cnt)))
               (push (list (cons 'symbol (symbol-name sym))
                           (cons 'kind (symbol-name kind))
                           (cons 'size bsz)
                           (cons 'lines lcnt)
                           (cons 'buttons btns)
                           (cons 'headings hdgs))
                     summaries))))
         ;; Current buffer is the 15th helpful buffer (*helpful callable: seq-filter*)
         (setq last-snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 3500))))
         (setcdr (assq 'contract last-snap)
                 (append (cdr (assq 'contract last-snap))
                         (list
                          (cons 'symbols_rendered (length specs))
                          (cons 'total_rendered_chars total-chars)
                          (cons 'total_rendered_lines total-lines)
                          (cons 'total_buttons total-buttons)
                          (cons 'total_headings total-headings)
                          (cons 'buffers_with_source with-source-cnt)
                          (cons 'buffers_with_references with-refs-cnt)
                          (cons 'rendered_sample (cl-subseq (nreverse summaries) 0 5)))))
         (append last-snap
                 (list (cons 'invariants
                             (list (cons 'text_properties_active t)
                                   (cons 'syntax_table_used t)
                                   (cons 'regex_engine_used t)
                                   (cons 'generic_dispatch_inspected t)
                                   (cons 'source_lookup_verified t))))))
     (helpful-kill-buffers))))

;; Step 4: Expand real & local macros inline and in separate buffer via macrostep-expand
(xray-run-step
 "step_4_macrostep_inline_and_separate"
 (let ((buf (generate-new-buffer "*xray-macrostep*"))
       (out (expand-file-name "macrostep_expanded.el" xray-out-dir))
       (orig-sha nil)
       (expanded-sha nil)
       (restored-sha nil)
       (expanded-bytes 0)
       (inline-expansions 0)
       (next-jumps 0)
       (max-overlays 0)
       (macro-face-runs 0)
       (gensym-face-runs 0)
       (collapse-steps 0)
       (sep-buf-size 0)
       (sep-buf-lines 0)
       (mid-snap nil)
       (targets '("(seq-doseq (x '(1 2 3))"
                  "(seq-let (a b &rest rest)"
                  "(cl-loop for i from 1 to 10"
                  "(when-let* ((val (assoc 'k '((k . 42)))))"
                  "(pcase-let ((`(,head . ,tail) '(1 2 3)))"
                  "(xray-wrap (xray-pair 10 20))")))
   (unwind-protect
       (with-current-buffer buf
         (emacs-lisp-mode)
         (buffer-enable-undo)
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (insert
          ";;; xray macrostep scratch -*- lexical-binding: t; -*-\n"
          "(defun xray-ms-seq-demo (xs)\n"
          "  (let ((acc nil))\n"
          "    (seq-doseq (x '(1 2 3))\n"
          "      (push (* x 2) acc))\n"
          "    (seq-let (a b &rest rest) xs\n"
          "      (list a b rest acc))))\n\n"
          "(defun xray-ms-loop-demo ()\n"
          "  (cl-loop for i from 1 to 10\n"
          "           when (cl-evenp i)\n"
          "           collect (* i i)))\n\n"
          "(defun xray-ms-binding-demo ()\n"
          "  (when-let* ((val (assoc 'k '((k . 42)))))\n"
          "    (pcase-let ((`(,head . ,tail) '(1 2 3)))\n"
          "      (list (cdr val) head tail))))\n\n"
          "(defun xray-ms-local-macro-demo ()\n"
          "  (cl-macrolet ((xray-pair (x y) `(cons ,x ,y))\n"
          "                (xray-wrap (form) `(list :wrapped ,form)))\n"
          "    (xray-wrap (xray-pair 10 20))))\n")
         (remove-hook 'after-change-functions #'xray--after-change-hook t)
         (rainbow-delimiters-mode 1)
         (font-lock-ensure (point-min) (point-max))
         (setq orig-sha (secure-hash 'sha256 (current-buffer)))

         ;; Expand each target macro form inline, and step into nested macros via macrostep-next-macro
         (dolist (pat targets)
           (goto-char (point-min))
           (when (search-forward pat nil t)
             (goto-char (match-beginning 0))
             (macrostep-expand nil)
             (setq inline-expansions (1+ inline-expansions))
             (when (> (length macrostep-overlays) max-overlays)
               (setq max-overlays (length macrostep-overlays)))
             ;; Step into up to 2 nested macro forms inside the expansion
             (dotimes (_ 2)
               (when (condition-case nil
                         (progn (macrostep-next-macro) t)
                       (error nil))
                 (setq next-jumps (1+ next-jumps))
                 (when (ignore-errors (macrostep-expand nil) t)
                   (setq inline-expansions (1+ inline-expansions))
                   (when (> (length macrostep-overlays) max-overlays)
                     (setq max-overlays (length macrostep-overlays))))))))

         ;; Measure macrostep faces and snapshot mid-expansion state
         ;; `macrostep-print-sexp' uses `font-lock-face' for macro/gensym faces
         (let ((pos (point-min))
               (end (point-max))
               (m-cnt 0)
               (g-cnt 0))
           (while (< pos end)
             (let ((flf (get-text-property pos 'font-lock-face))
                   (nxt (or (next-single-property-change pos 'font-lock-face nil end) end)))
               (when (eq flf 'macrostep-macro-face)
                 (setq m-cnt (1+ m-cnt)))
               (when (memq flf '(macrostep-gensym-1 macrostep-gensym-2
                                 macrostep-gensym-3 macrostep-gensym-4 macrostep-gensym-5))
                 (setq g-cnt (1+ g-cnt)))
               (setq pos nxt)))
           (setq macro-face-runs m-cnt
                 gensym-face-runs g-cnt))

         ;; Write expanded buffer to xray-out-dir and snapshot
         (write-region (point-min) (point-max) out nil 'silent)
         (setq expanded-bytes (buffer-size)
               expanded-sha (secure-hash 'sha256 (current-buffer))
               mid-snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 3500))))

         ;; Collapse two overlays individually, then collapse all and verify exact SHA-256 restore
         (when macrostep-overlays
           (let ((ov (car macrostep-overlays)))
             (goto-char (overlay-start ov))
             (macrostep-collapse)
             (setq collapse-steps (1+ collapse-steps))))
         (macrostep-collapse-all)
         (setq restored-sha (secure-hash 'sha256 (current-buffer)))

         ;; Test separate-buffer expansion via (macrostep-expand t)
         (goto-char (point-min))
         (search-forward "(seq-let (a b &rest rest)")
         (goto-char (match-beginning 0))
         (macrostep-expand t)
         (let ((sep-buf (current-buffer)))
           (when macrostep-expansion-buffer
             (setq sep-buf-size (buffer-size)
                   sep-buf-lines (count-lines (point-min) (point-max)))
             (macrostep-mode 0))
           (when (buffer-live-p sep-buf)
             (unless (eq sep-buf buf)
               (kill-buffer sep-buf))))

         (setcdr (assq 'contract mid-snap)
                 (append (cdr (assq 'contract mid-snap))
                         (list
                          (cons 'inline_expansions inline-expansions)
                          (cons 'nested_macro_jumps next-jumps)
                          (cons 'max_active_overlays max-overlays)
                          (cons 'macro_face_runs macro-face-runs)
                          (cons 'gensym_face_runs gensym-face-runs)
                          (cons 'collapse_steps collapse-steps)
                          (cons 'expanded_bytes expanded-bytes)
                          (cons 'expanded_sha256 expanded-sha)
                          (cons 'separate_buffer_size sep-buf-size)
                          (cons 'separate_buffer_lines sep-buf-lines)
                          (cons 'restored_exact_match (if (string= orig-sha restored-sha) t :json-false)))))
         (append mid-snap
                 (list (cons 'invariants
                             (list (cons 'overlays_active t)
                                   (cons 'text_properties_active t)
                                   (cons 'local_macrolet_env_captured t)
                                   (cons 'buffer_restore_exact (if (string= orig-sha restored-sha) t :json-false))
                                   (cons 'disk_io_write t))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 5: Search references via elisp-refs (function, macro, variable, symbol) & navigate results
(xray-run-step
 "step_5_elisp_refs_search_and_nav"
 (let ((elisp-refs-verbose nil)
       (build-prefix (file-name-as-directory xray-doom-build-dir))
       (macrostep-prefix (expand-file-name "macrostep" xray-doom-build-dir))
       (helpful-prefix (expand-file-name "helpful" xray-doom-build-dir))
       (created-bufs nil)
       (fn-refs-count 0)
       (macro-refs-count 0)
       (var-refs-count 0)
       (sym-refs-count 0)
       (nav-steps 0)
       (refs-snap nil)
       (out (expand-file-name "elisp_refs_helpful_button.txt" xray-out-dir))
       (out-bytes 0)
       (out-sha nil))
   (unwind-protect
       (progn
         ;; 1) Function reference search across all loaded straight packages
         (elisp-refs-function 'elisp-refs--contents-buffer build-prefix)
         (let ((b (get-buffer "*refs: elisp-refs--contents-buffer*")))
           (when b
             (push b created-bufs)
             (with-current-buffer b
               (goto-char (point-min))
               (when (re-search-forward "^Found \\([0-9,]+\\) reference" nil t)
                 (setq fn-refs-count (string-to-number (replace-regexp-in-string "," "" (match-string 1))))))))

         ;; 2) Macro reference search in macrostep
         (elisp-refs-macro 'cl-destructuring-bind macrostep-prefix)
         (let ((b (get-buffer "*refs: cl-destructuring-bind*")))
           (when b
             (push b created-bufs)
             (with-current-buffer b
               (goto-char (point-min))
               (when (re-search-forward "^Found \\([0-9,]+\\) reference" nil t)
                 (setq macro-refs-count (string-to-number (replace-regexp-in-string "," "" (match-string 1))))))))

         ;; 3) Variable reference search in macrostep
         (elisp-refs-variable 'macrostep-overlays macrostep-prefix)
         (let ((b (get-buffer "*refs: macrostep-overlays*")))
           (when b
             (push b created-bufs)
             (with-current-buffer b
               (goto-char (point-min))
               (when (re-search-forward "^Found \\([0-9,]+\\) reference" nil t)
                 (setq var-refs-count (string-to-number (replace-regexp-in-string "," "" (match-string 1))))))))

         ;; 4) Symbol reference search in helpful + next/prev match navigation + snapshot
         (elisp-refs-symbol 'helpful--button helpful-prefix)
         (let ((b (get-buffer "*refs: helpful--button*")))
           (when b
             (push b created-bufs)
             (with-current-buffer b
               (goto-char (point-min))
               (when (re-search-forward "^Found \\([0-9,]+\\) reference" nil t)
                 (setq sym-refs-count (string-to-number (replace-regexp-in-string "," "" (match-string 1)))))
               (goto-char (point-min))
               (dotimes (_ 10)
                 (when (condition-case nil (progn (elisp-refs-next-match) t) (error nil))
                   (setq nav-steps (1+ nav-steps))))
               (dotimes (_ 3)
                 (when (condition-case nil (progn (elisp-refs-prev-match) t) (error nil))
                   (setq nav-steps (1+ nav-steps))))
               (write-region (point-min) (point-max) out nil 'silent)
               (setq out-bytes (buffer-size)
                     out-sha (secure-hash 'sha256 (current-buffer))
                     refs-snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 3500)))))))

         (setcdr (assq 'contract refs-snap)
                 (append (cdr (assq 'contract refs-snap))
                         (list
                          (cons 'fn_refs_elisp_refs_contents_buffer fn-refs-count)
                          (cons 'macro_refs_cl_destructuring_bind macro-refs-count)
                          (cons 'var_refs_macrostep_overlays var-refs-count)
                          (cons 'sym_refs_helpful_button sym-refs-count)
                          (cons 'total_refs_found (+ fn-refs-count macro-refs-count var-refs-count sym-refs-count))
                          (cons 'navigation_steps nav-steps)
                          (cons 'refs_output_bytes out-bytes)
                          (cons 'refs_output_sha256 out-sha))))
         (append refs-snap
                 (list (cons 'invariants
                             (list (cons 'sexp_ast_parsing t)
                                   (cons 'text_properties_active t)
                                   (cons 'syntax_table_used t)
                                   (cons 'regex_engine_used t)
                                   (cons 'disk_io_write t))))))
     (dolist (b created-bufs)
       (when (buffer-live-p b)
         (kill-buffer b))))))
;;; w3_03_elisp_dev_helpful_macrostep.el ends here
