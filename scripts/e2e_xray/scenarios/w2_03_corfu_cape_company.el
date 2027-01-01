;;; w2_03_corfu_cape_company.el --- In-buffer completion stack (corfu, cape, company, company-math) -*- lexical-binding: t; -*-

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

(defconst w2-03--25-queries
  '("disp" "display_" "glyph_" "window_" "bidi_"
    "frame_" "it_" "row_" "st" "re"
    "clear_" "next_" "init_" "buffer_" "cursor_"
    "org-agenda" "org-table" "org-babel" "org-export" "org-link"
    "org-fold" "org-src" "org-capture" "org-clock" "org-todo")
  "25 deterministic real identifier and keyword prefixes from xdisp.c and org.el.")

(defconst w2-03--c-keywords
  '("auto" "break" "case" "char" "const" "continue" "default" "do"
    "double" "else" "enum" "extern" "float" "for" "goto" "if"
    "inline" "int" "long" "register" "restrict" "return" "short" "signed"
    "sizeof" "static" "struct" "switch" "typedef" "union" "unsigned" "void"
    "volatile" "while")
  "Deterministic subset of C keywords matching `cape-keyword-list' for `c-mode'.")

(defvar w2-03--xdisp-cands nil
  "Deterministic sorted C identifiers extracted from emacs/src/xdisp.c.")

(defvar w2-03--org-cands nil
  "Deterministic sorted Elisp identifiers extracted from emacs/lisp/org/org.el.")

(defvar w2-03--combined-cands nil
  "Deterministic merged completion pool from xdisp.c, org.el, and C keywords.")

(defun w2-03--string-faces (str)
  "Return sorted list of unique face name strings present in STR."
  (let ((pos 0)
        (len (length str))
        (seen nil))
    (while (< pos len)
      (let ((face (get-text-property pos 'face str))
            (nxt (or (next-single-property-change pos 'face str len) len)))
        (when face
          (let ((fl (cond
                     ((symbolp face) (list (symbol-name face)))
                     ((and (listp face) (symbolp (car face)))
                      (mapcar (lambda (f)
                                (if (symbolp f) (symbol-name f) (format "%S" f)))
                              face))
                     (t (list (format "%S" face))))))
            (dolist (fn fl)
              (unless (member fn seen)
                (push fn seen)))))
        (setq pos nxt)))
    (sort seen #'string<)))

(defun w2-03--extract-identifiers (path re source-tag)
  "Extract sorted unique group-1 identifiers from PATH matching RE tagged with SOURCE-TAG."
  (let ((ht (make-hash-table :test #'equal))
        (buf (generate-new-buffer " *w2-03-extract*"))
        (case-fold-search nil)
        (out nil))
    (unwind-protect
        (with-current-buffer buf
          (insert-file-contents path)
          (goto-char (point-min))
          (while (re-search-forward re nil t)
            (puthash (match-string-no-properties 1) t ht)))
      (kill-buffer buf))
    (maphash (lambda (k _v)
               (push (propertize k 'w2-03-source source-tag) out))
             ht)
    (sort out #'string<)))

(defun w2-03--ensure-candidate-pools ()
  "Populate deterministic candidate pools from xdisp.c, org.el, and C keywords."
  (unless w2-03--combined-cands
    (setq w2-03--xdisp-cands
          (w2-03--extract-identifiers
           (expand-file-name "emacs/src/xdisp.c")
           "\\b\\([a-z][a-z0-9]*_[a-z0-9_]*[a-z0-9]\\)\\b"
           "xdisp.c"))
    (setq w2-03--org-cands
          (w2-03--extract-identifiers
           (expand-file-name "emacs/lisp/org/org.el")
           "\\b\\([a-z][a-z0-9]*-[a-z0-9-]*[a-z0-9]\\)\\b"
           "org.el"))
    (let ((ht (make-hash-table :test #'equal))
          (merged nil))
      (dolist (s w2-03--xdisp-cands)
        (unless (gethash s ht)
          (puthash s s ht)))
      (dolist (s w2-03--org-cands)
        (unless (gethash s ht)
          (puthash s s ht)))
      (dolist (kw w2-03--c-keywords)
        (puthash kw (propertize kw 'w2-03-source "c-kw") ht))
      (maphash (lambda (_k v) (push v merged)) ht)
      (setq w2-03--combined-cands (sort merged #'string<))))
  (length w2-03--combined-cands))

(defun w2-03--cand-annotation (cand)
  "Return deterministic annotation string for CAND."
  (let ((src (get-text-property 0 'w2-03-source cand)))
    (cond
     ((equal src "c-kw") " [kw]")
     ((equal src "xdisp.c") " [C]")
     ((equal src "org.el") " [Org]")
     (t " [sym]"))))

(defun w2-03--cand-kind (cand)
  "Return completion kind symbol for CAND."
  (let ((src (get-text-property 0 'w2-03-source cand)))
    (cond
     ((equal src "c-kw") 'keyword)
     ((equal src "xdisp.c") 'function)
     ((equal src "org.el") 'variable)
     (t 'text))))

(defun w2-03--make-combined-capf (cands)
  "Build a real CAPF completing symbol at point against CANDS."
  (lambda ()
    (when-let* ((bounds (bounds-of-thing-at-point 'symbol)))
      (list (car bounds)
            (cdr bounds)
            cands
            :exclusive 'no
            :category 'w2-03-symbol
            :annotation-function #'w2-03--cand-annotation
            :company-kind #'w2-03--cand-kind
            :company-docsig (lambda (c) (format "%s :: %s" c (or (get-text-property 0 'w2-03-source c) "pool")))))))

(defun w2-03--make-company-backend (cands)
  "Build a Company backend completing against CANDS."
  (lambda (command &optional arg &rest _ignored)
    (cl-case command
      (prefix (or (company-grab-symbol) 'stop))
      (candidates (let ((completion-ignore-case nil))
                    (all-completions arg cands)))
      (annotation (w2-03--cand-annotation arg))
      (kind (w2-03--cand-kind arg))
      (meta (format "source=%s" (or (get-text-property 0 'w2-03-source arg) "pool")))
      (sorted t)
      (duplicates nil)
      (ignore-case nil))))

;; Step 1: Load corfu, cape, company, and company-math stacks
(xray-run-step
 "step_1_load_corfu_cape_company_stack"
 (let ((before-feats (length features)))
   (require 'corfu)
   (require 'cape)
   (require 'cape-keyword)
   (require 'company)
   (require 'company-capf)
   (require 'company-dabbrev)
   (require 'company-keywords)
   (require 'company-math)
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (new-feats (sort (mapcar #'symbol-name (cl-subseq features 0 delta)) #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'features_added delta)
             (cons 'key_features_loaded
                   (list (cons 'corfu (if (featurep 'corfu) t :json-false))
                         (cons 'cape (if (featurep 'cape) t :json-false))
                         (cons 'cape_keyword (if (featurep 'cape-keyword) t :json-false))
                         (cons 'company (if (featurep 'company) t :json-false))
                         (cons 'company_capf (if (featurep 'company-capf) t :json-false))
                         (cons 'company_dabbrev (if (featurep 'company-dabbrev) t :json-false))
                         (cons 'company_keywords (if (featurep 'company-keywords) t :json-false))
                         (cons 'company_math (if (featurep 'company-math) t :json-false))
                         (cons 'math_symbol_lists (if (featurep 'math-symbol-lists) t :json-false))
                         (cons 'compat (if (featurep 'compat) t :json-false))))
             (cons 'corfu_capf_advice_active
                   (if (advice-member-p #'corfu--capf-wrapper-advice 'completion--capf-wrapper)
                       t :json-false))
             (cons 'cape_keyword_modes_count (length cape-keyword-list))
             (cons 'company_keywords_modes_count (length company-keywords-alist))
             (cons 'math_latex_commands_count (length company-math--latex-commands))
             (cons 'math_symbols_count (length company-math--symbols))
             (cons 'math_unicode_count (length company-math--unicode))
             (cons 'sample_features_added
                   (or (cl-subseq new-feats 0 (min 20 (length new-feats))) (vector)))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'total_features_after after-feats)))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'corfu_advice_installed
                        (if (advice-member-p #'corfu--capf-wrapper-advice 'completion--capf-wrapper)
                            t :json-false))))))))

;; Step 2: Build deterministic tables from xdisp.c & org.el and exercise cape-dabbrev, cape-keyword, cape-wrap-super
(xray-run-step
 "step_2_build_tables_and_cape_capfs"
 (w2-03--ensure-candidate-pools)
 (let ((xdisp-buf (generate-new-buffer "w2-03-xdisp.c"))
       (work-buf (generate-new-buffer "w2-03-cape-work.c"))
       (dabbrev-results nil)
       (keyword-results nil)
       (super-results nil)
       (combined-capf (w2-03--make-combined-capf w2-03--combined-cands))
       (wrap-casefold-count 0))
   (unwind-protect
       (dlet ((dabbrev-case-fold-search nil)
              (dabbrev-case-replace nil)
              (dabbrev-check-other-buffers nil)
              (dabbrev-check-all-buffers nil)
              (dabbrev-limit nil)
              (cape-dabbrev-buffer-function #'cape-same-mode-buffers))
         (with-current-buffer xdisp-buf
           (insert-file-contents (expand-file-name "emacs/src/xdisp.c"))
           (c-mode))
         (with-current-buffer work-buf
           (c-mode)
           (insert "/* deterministic cape test buffer */\nstatic void probe_fn(void) {\n  ")
           ;; 2a. Exercise cape-dabbrev across C prefixes scanning real xdisp.c
           (dolist (pfx '("disp" "bidi_" "glyph_" "st" "re"))
             (let ((start-pt (point)))
               (insert pfx)
               (pcase-let ((`(,beg ,end ,table . ,plist) (cape-dabbrev)))
                 (let* ((cands (sort (copy-sequence (all-completions pfx table)) #'string<))
                        (ann (when-let* ((af (plist-get plist :annotation-function))
                                         (first (car cands)))
                               (funcall af first)))
                        (kind (when-let* ((kf (plist-get plist :company-kind))
                                          (first (car cands)))
                                (funcall kf first))))
                   (push (list (cons 'prefix pfx)
                               (cons 'bounds (list beg end))
                               (cons 'count (length cands))
                               (cons 'top5 (or (mapcar #'substring-no-properties
                                                       (cl-subseq cands 0 (min 5 (length cands))))
                                               (vector)))
                               (cons 'annotation (or ann ""))
                               (cons 'kind (if kind (symbol-name kind) "")))
                         dabbrev-results)))
               (delete-region start-pt (point))))
           ;; 2b. Exercise cape-keyword in c-mode
           (dolist (pfx '("st" "re" "vo" "co" "un"))
             (let ((start-pt (point)))
               (insert pfx)
               (pcase-let ((`(,beg ,end ,table . ,plist) (cape-keyword)))
                 (let* ((cands (sort (copy-sequence (all-completions pfx table)) #'string<))
                        (ann (when-let* ((af (plist-get plist :annotation-function))
                                         (first (car cands)))
                               (funcall af first)))
                        (kind (when-let* ((kf (plist-get plist :company-kind))
                                          (first (car cands)))
                                (funcall kf first))))
                   (push (list (cons 'prefix pfx)
                               (cons 'bounds (list beg end))
                               (cons 'count (length cands))
                               (cons 'candidates (or (mapcar #'substring-no-properties cands) (vector)))
                               (cons 'annotation (or ann ""))
                               (cons 'kind (if kind (symbol-name kind) "")))
                         keyword-results)))
               (delete-region start-pt (point))))
           ;; 2c. Exercise cape-wrap-super combining cape-dabbrev + cape-keyword + xdisp/org CAPF
           (let ((super-capf (cape-capf-super #'cape-dabbrev #'cape-keyword combined-capf)))
             (dolist (pfx '("st" "re" "disp" "bidi_" "window_"))
               (let ((start-pt (point)))
                 (insert pfx)
                 (pcase-let ((`(,beg ,end ,table . ,plist) (funcall super-capf)))
                   (let* ((cands (all-completions pfx table))
                          (ann-fn (plist-get plist :annotation-function))
                          (kind-fn (plist-get plist :company-kind))
                          (disambig-cnt (cl-count-if (lambda (c) (get-text-property 0 'cape--super c))
                                                     cands))
                          (sample-meta
                           (mapcar (lambda (c)
                                     (list (cons 'candidate (substring-no-properties c))
                                           (cons 'ann (or (and ann-fn (funcall ann-fn c)) ""))
                                           (cons 'kind (let ((k (and kind-fn (funcall kind-fn c))))
                                                         (if k (symbol-name k) "")))))
                                   (cl-subseq cands 0 (min 5 (length cands))))))
                     (push (list (cons 'prefix pfx)
                                 (cons 'bounds (list beg end))
                                 (cons 'category (symbol-name (plist-get plist :category)))
                                 (cons 'count (length cands))
                                 (cons 'disambiguated_duplicates disambig-cnt)
                                 (cons 'top5_meta (or sample-meta (vector))))
                           super-results)))
                 (delete-region start-pt (point)))))
           ;; 2d. Exercise cape-capf-case-fold + cape-capf-properties + cape-wrap-nonexclusive
           (let ((start-pt (point)))
             (insert "DISP")
             (pcase-let ((`(,_b ,_e ,tbl . ,_p)
                          (cape-wrap-nonexclusive
                           (cape-capf-properties
                            (cape-capf-case-fold combined-capf)
                            :company-prefix-length t))))
               (setq wrap-casefold-count (length (all-completions "DISP" tbl))))
             (delete-region start-pt (point)))))
     (kill-buffer work-buf)
     (kill-buffer xdisp-buf))
   (list
    (cons 'contract
          (list
           (cons 'xdisp_pool_size (length w2-03--xdisp-cands))
           (cons 'org_pool_size (length w2-03--org-cands))
           (cons 'combined_pool_size (length w2-03--combined-cands))
           (cons 'cape_dabbrev_queries (nreverse dabbrev-results))
           (cons 'cape_keyword_queries (nreverse keyword-results))
           (cons 'cape_super_queries (nreverse super-results))
           (cons 'cape_case_fold_disp_count wrap-casefold-count)))
    (cons 'data_shape
          (list (cons 'xdisp_pool_size (length w2-03--xdisp-cands))
                (cons 'org_pool_size (length w2-03--org-cands))
                (cons 'combined_pool_size (length w2-03--combined-cands))))
    (cons 'invariants
          (list (cons 'cape_dabbrev_active t)
                (cons 'cape_keyword_active t)
                (cons 'cape_super_capf_active t)
                (cons 'text_properties_active t)
                (cons 'regex_engine_used t))))))

;; Step 3: Corfu candidate computation, sorting, affixation & formatting across 25 queries
(xray-run-step
 "step_3_corfu_compute_and_formatting_25_queries"
 (w2-03--ensure-candidate-pools)
 (let ((xdisp-buf (generate-new-buffer "w2-03-xdisp-corfu.c"))
       (corfu-buf (generate-new-buffer "w2-03-corfu-work.c"))
       (combined-capf (w2-03--make-combined-capf w2-03--combined-cands))
       (query-results nil)
       (super-wrapper-results nil)
       (total-matches 0)
       (all-nonempty t)
       (nav-trace nil)
       (faces-ht (make-hash-table :test #'equal)))
   (unwind-protect
       (dlet ((dabbrev-case-fold-search nil)
              (dabbrev-case-replace nil)
              (dabbrev-check-other-buffers nil)
              (dabbrev-check-all-buffers nil)
              (dabbrev-limit nil)
              (cape-dabbrev-buffer-function #'cape-same-mode-buffers)
              (completion-styles '(basic partial-completion))
              (completion-ignore-case nil)
              (corfu-count 10)
              (corfu-scroll-margin 2)
              (corfu-min-width 15)
              (corfu-max-width 80)
              (corfu-sort-function #'corfu-sort-length-alpha)
              (corfu-sort-override-function nil)
              (corfu-move-to-front 'prefix)
              (corfu-preselect 'valid))
         (with-current-buffer xdisp-buf
           (insert-file-contents (expand-file-name "emacs/src/xdisp.c"))
           (c-mode))
         (with-current-buffer corfu-buf
           (c-mode)
           (corfu-mode 1)
           (insert "void corfu_probe(void) {\n  ")
           (cl-letf (((symbol-function #'frame-width) (lambda (&optional _f) 100)))
             ;; 3a. 25 deterministic queries through corfu--compute + corfu--affixate + corfu--format-candidates
             (dolist (q w2-03--25-queries)
               (let ((start-pt (point)))
                 (insert q)
                 (pcase-let ((`(,beg ,end ,table . ,plist) (funcall combined-capf)))
                   (dlet ((completion-in-region--data (list beg end table nil plist))
                          (corfu--index -1)
                          (corfu--scroll 0)
                          (corfu--width 0)
                          (corfu--candidates nil)
                          (corfu--total 0)
                          (corfu--base "")
                          (corfu--preselect -1)
                          (corfu--metadata nil)
                          (corfu--hilit #'identity))
                     (let ((state (corfu--compute (cons q (length q)) table nil)))
                       (dolist (s state)
                         (set (car s) (cdr s)))
                       (when (= corfu--total 0)
                         (setq all-nonempty nil))
                       (setq total-matches (+ total-matches corfu--total))
                       (pcase-let* ((slice (cl-subseq corfu--candidates 0 (min corfu-count corfu--total)))
                                    (`(,_mf . ,acands) (corfu--affixate slice))
                                    (`(,pw ,width ,fcands) (corfu--format-candidates acands))
                                    (top5 (mapcar #'substring-no-properties
                                                  (cl-subseq corfu--candidates 0 (min 5 corfu--total))))
                                    (fmt-top3 (mapcar (lambda (s)
                                                        (string-trim-right (substring-no-properties s)))
                                                      (cl-subseq fcands 0 (min 3 (length fcands))))))
                         (dolist (fline fcands)
                           (dolist (fc (w2-03--string-faces fline))
                             (puthash fc t faces-ht)))
                         (push (list (cons 'query q)
                                     (cons 'count corfu--total)
                                     (cons 'preselect corfu--preselect)
                                     (cons 'prefix_width pw)
                                     (cons 'popup_width width)
                                     (cons 'top5 (or top5 (vector)))
                                     (cons 'formatted_top3 (or fmt-top3 (vector))))
                               query-results)))))
                 (delete-region start-pt (point))))
             ;; 3b. Exercise corfu--capf-wrapper with cape-capf-super + corfu navigation & scroll
             (let ((super-capf (cape-capf-super #'cape-dabbrev #'cape-keyword combined-capf)))
               (dolist (pfx '("st" "disp" "re"))
                 (let ((start-pt (point)))
                   (insert pfx)
                   (let* ((wrapped (corfu--capf-wrapper super-capf))
                          (state (plist-get (nthcdr 4 wrapped) :corfu--state))
                          (cands (alist-get 'corfu--candidates state))
                          (total (alist-get 'corfu--total state)))
                     (push (list (cons 'prefix pfx)
                                 (cons 'total total)
                                 (cons 'top5 (or (mapcar #'substring-no-properties
                                                         (cl-subseq cands 0 (min 5 total)))
                                                 (vector))))
                           super-wrapper-results)
                     (when (string= pfx "disp")
                       (dlet ((corfu--index -1)
                              (corfu--scroll 0)
                              (corfu--total total)
                              (corfu--preselect (alist-get 'corfu--preselect state))
                              (corfu--candidates cands))
                         (corfu-next 1)
                         (corfu--compute-scroll)
                         (push (list (cons 'op "corfu-next-1")
                                     (cons 'index corfu--index)
                                     (cons 'scroll corfu--scroll)
                                     (cons 'selected (substring-no-properties (nth corfu--index corfu--candidates))))
                               nav-trace)
                         (corfu-next 12)
                         (corfu--compute-scroll)
                         (push (list (cons 'op "corfu-next-12")
                                     (cons 'index corfu--index)
                                     (cons 'scroll corfu--scroll)
                                     (cons 'selected (substring-no-properties (nth corfu--index corfu--candidates))))
                               nav-trace)
                         (corfu-previous 4)
                         (corfu--compute-scroll)
                         (push (list (cons 'op "corfu-prev-4")
                                     (cons 'index corfu--index)
                                     (cons 'scroll corfu--scroll)
                                     (cons 'selected (substring-no-properties (nth corfu--index corfu--candidates))))
                               nav-trace)
                         (corfu-last)
                         (corfu--compute-scroll)
                         (push (list (cons 'op "corfu-last")
                                     (cons 'index corfu--index)
                                     (cons 'scroll corfu--scroll)
                                     (cons 'selected (substring-no-properties (nth corfu--index corfu--candidates))))
                               nav-trace)
                         (corfu-first)
                         (corfu--compute-scroll)
                         (push (list (cons 'op "corfu-first")
                                     (cons 'index corfu--index)
                                     (cons 'scroll corfu--scroll)
                                     (cons 'selected (substring-no-properties (nth corfu--index corfu--candidates))))
                               nav-trace))))
                   (delete-region start-pt (point))))))))
     (kill-buffer corfu-buf)
     (kill-buffer xdisp-buf))
   (let ((faces-seen nil))
     (maphash (lambda (k _v) (push k faces-seen)) faces-ht)
     (setq faces-seen (sort faces-seen #'string<))
     (list
      (cons 'contract
            (list
             (cons 'pool_size (length w2-03--combined-cands))
             (cons 'query_count (length w2-03--25-queries))
             (cons 'all_queries_nonempty (if all-nonempty t :json-false))
             (cons 'total_matches_sum total-matches)
             (cons 'faces_seen (or faces-seen (vector)))
             (cons 'corfu_25_queries (nreverse query-results))
             (cons 'corfu_super_wrapper (nreverse super-wrapper-results))
             (cons 'corfu_navigation_trace (nreverse nav-trace))))
      (cons 'data_shape
            (list (cons 'query_count (length w2-03--25-queries))
                  (cons 'pool_size (length w2-03--combined-cands))
                  (cons 'total_matches_sum total-matches)))
      (cons 'invariants
            (list (cons 'corfu_compute_active t)
                  (cons 'corfu_affixate_format_active t)
                  (cons 'corfu_scroll_navigation_active t)
                  (cons 'text_properties_active (if faces-seen t :json-false))))))))

;; Step 4: Company candidate calculation, caching, transformers & multi-backend across 25 queries
(xray-run-step
 "step_4_company_calculate_candidates_25_queries"
 (w2-03--ensure-candidate-pools)
 (let ((xdisp-buf (generate-new-buffer "w2-03-xdisp-company.c"))
       (comp-buf (generate-new-buffer "w2-03-company-work.c"))
       (pool-backend (w2-03--make-company-backend w2-03--combined-cands))
       (query-results nil)
       (multi-results nil)
       (cache-check nil)
       (total-matches 0)
       (all-nonempty t)
       (update-summary nil))
   (unwind-protect
       (dlet ((company-frontends nil)
              (company-backends nil)
              (company-candidates nil)
              (company-candidates-cache nil)
              (company-candidates-predicate nil)
              (company-transformers '(company-sort-prefer-same-case-prefix
                                      company-sort-by-backend-importance))
              (company-minimum-prefix-length 1)
              (company-dabbrev-time-limit nil)
              (company-dabbrev-other-buffers t)
              (company-dabbrev-ignore-case nil)
              (company-dabbrev-downcase nil)
              (company-keywords-ignore-case nil)
              (dabbrev-case-fold-search nil)
              (dabbrev-case-replace nil)
              (cape-dabbrev-buffer-function #'cape-same-mode-buffers))
         (clrhash company--cache)
         (with-current-buffer xdisp-buf
           (insert-file-contents (expand-file-name "emacs/src/xdisp.c"))
           (c-mode))
         (with-current-buffer comp-buf
           (c-mode)
           (setq-local company-backend pool-backend)
           (setq-local company--manual-now t)
           (insert "void company_probe(void) {\n  ")
           ;; 4a. 25 deterministic queries through company-calculate-candidates
           (dolist (q w2-03--25-queries)
             (setq company-candidates-cache nil
                   company-prefix q
                   company-suffix "")
             (let* ((cands (company-calculate-candidates q nil ""))
                    (cnt (length cands)))
               (when (= cnt 0)
                 (setq all-nonempty nil))
               (setq total-matches (+ total-matches cnt))
               (when (string= q "disp")
                 ;; Verify incremental prefix narrowing via company-candidates-cache
                 (let ((cached-sub (company-calculate-candidates "display_" nil ""))
                       (cached-keys (mapcar #'car company-candidates-cache)))
                   (setq company-point (point)
                         company-selection-changed nil)
                   (company-update-candidates cands)
                   (setq cache-check
                         (list (cons 'parent_prefix "disp")
                               (cons 'parent_count cnt)
                               (cons 'child_prefix "display_")
                               (cons 'child_count (length cached-sub))
                               (cons 'cache_keys cached-keys)))
                   (setq update-summary
                         (list (cons 'company_candidates_length company-candidates-length)
                               (cons 'company_common company-common)
                               (cons 'company_selection company-selection)))
                   (company-cancel)
                   ;; Restore buffer-local backend for subsequent queries in the loop
                   (setq company-backend pool-backend)))
               (push (list (cons 'query q)
                           (cons 'count cnt)
                           (cons 'top5 (or (mapcar #'substring-no-properties
                                                   (cl-subseq cands 0 (min 5 cnt)))
                                           (vector))))
                     query-results)))
           ;; 4b. Exercise real company-capf + :with company-keywords company-dabbrev multi-backend
           (let ((super-capf (cape-capf-super #'cape-dabbrev #'cape-keyword)))
             (dlet ((completion-at-point-functions (list super-capf))
                    (company-backend '(company-capf :with company-keywords company-dabbrev)))
               (dolist (pfx '("st" "re" "disp" "bidi_"))
                 (let ((start-pt (point)))
                   (insert pfx)
                   (setq company-candidates-cache nil
                         company--capf-cache nil
                         company-prefix pfx
                         company-suffix "")
                   (let* ((cands (company-calculate-candidates pfx nil ""))
                          (cnt (length cands))
                          (top5-meta
                           (mapcar (lambda (c)
                                     (let ((bk (get-text-property 0 'company-backend c)))
                                       (list (cons 'candidate (substring-no-properties c))
                                             (cons 'backend (if bk (symbol-name bk) "primary")))))
                                   (cl-subseq cands 0 (min 5 cnt)))))
                     (push (list (cons 'prefix pfx)
                                 (cons 'count cnt)
                                 (cons 'top5_meta (or top5-meta (vector))))
                           multi-results))
                   (delete-region start-pt (point))))))))
     (clrhash company--cache)
     (kill-buffer comp-buf)
     (kill-buffer xdisp-buf))
   (list
    (cons 'contract
          (list
           (cons 'pool_size (length w2-03--combined-cands))
           (cons 'query_count (length w2-03--25-queries))
           (cons 'all_queries_nonempty (if all-nonempty t :json-false))
           (cons 'total_matches_sum total-matches)
           (cons 'cache_narrowing_check cache-check)
           (cons 'company_update_summary update-summary)
           (cons 'company_25_queries (nreverse query-results))
           (cons 'company_multi_backend_queries (nreverse multi-results))))
    (cons 'data_shape
          (list (cons 'query_count (length w2-03--25-queries))
                (cons 'pool_size (length w2-03--combined-cands))
                (cons 'total_matches_sum total-matches)))
    (cons 'invariants
          (list (cons 'company_calculate_candidates_active t)
                (cons 'company_cache_narrowing_active t)
                (cons 'company_multi_backend_with_active t)
                (cons 'company_dabbrev_active t)
                (cons 'company_keywords_active t)
                (cons 'company_capf_active t))))))

;; Step 5: company-math backends + cape-company-to-capf + Corfu buffer session, preview overlay & disk write
(xray-run-step
 "step_5_company_math_bridge_and_buffer_session"
 (w2-03--ensure-candidate-pools)
 (let ((buf (generate-new-buffer "w2-03-math-session.txt"))
       (out (expand-file-name "w2_03_completion_report.txt" xray-out-dir))
       (math-queries '("\\al" "\\be" "\\gam" "\\sum" "\\int" "\\inf" "\\fra" "\\app" "\\sub" "\\par"))
       (latex-cmd-queries '("\\be" "\\se" "\\fr" "\\ma" "\\la"))
       (unicode-targets '("\\alpha" "\\beta" "\\gamma" "\\sum" "\\infty" "\\forall" "\\exists" "\\rightarrow"))
       (math-results nil)
       (cmd-results nil)
       (bridge-results nil)
       (subst-results nil)
       (total-math-hits 0)
       (report-bytes 0)
       (report-sha nil))
   (unwind-protect
       (with-current-buffer buf
         (text-mode)
         (corfu-mode 1)
         (dlet ((company-frontends nil)
                (company-candidates nil)
                (company-candidates-cache nil)
                (company-transformers nil)
                (company-math-allow-latex-symbols-in-faces '(tex-math))
                (company-math-allow-unicode-symbols-in-faces t)
                (completion-styles '(basic partial-completion))
                (corfu-count 10)
                (corfu-preview-current 'insert)
                (corfu-preselect 'valid))
           ;; 5a. Native company-math-symbols-latex queries via company-calculate-candidates
           (insert "== company-math LaTeX symbol queries ==\n")
           (let ((math-start (point)))
             (dolist (mq math-queries)
               (let ((line-beg (point)))
                 (insert "$ " mq " $")
                 (put-text-property line-beg (point) 'face 'tex-math)
                 (backward-char 2)
                 (let ((company-backend 'company-math-symbols-latex)
                       (company--manual-now t))
                   (setq company-candidates-cache nil)
                   (let* ((pfx (company-call-backend 'prefix))
                          (cands (and (stringp pfx)
                                      (company-calculate-candidates pfx nil "")))
                          (cnt (length cands))
                          (top4 (mapcar (lambda (c)
                                          (list (cons 'cmd (substring-no-properties c))
                                                (cons 'ann (string-trim (or (company-call-backend 'annotation c) "")))))
                                        (cl-subseq cands 0 (min 4 cnt)))))
                     (setq total-math-hits (+ total-math-hits cnt))
                     (push (list (cons 'query mq)
                                 (cons 'detected_prefix pfx)
                                 (cons 'count cnt)
                                 (cons 'top4 (or top4 (vector))))
                           math-results)))
                 (goto-char (point-max))
                 (insert "\n")
                 (undo-boundary)))
             (ignore math-start))
           ;; 5b. Native company-latex-commands queries
           (dolist (lq latex-cmd-queries)
             (let ((company-backend 'company-latex-commands)
                   (company--manual-now t))
               (setq company-candidates-cache nil)
               (let* ((cands (company-calculate-candidates lq nil ""))
                      (cnt (length cands)))
                 (push (list (cons 'query lq)
                             (cons 'count cnt)
                             (cons 'top4 (or (mapcar #'substring-no-properties
                                                     (cl-subseq cands 0 (min 4 cnt)))
                                             (vector))))
                       cmd-results))))
           ;; 5c. Unicode substitution via company-math-symbols-unicode + undo boundaries
           (insert "\n== company-math Unicode substitutions ==\n")
           (dolist (ut unicode-targets)
             (let ((line-beg (point)))
               (insert ut)
               (let* ((cands (company-math-symbols-unicode 'candidates ut))
                      (cand (car cands)))
                 (when cand
                   (delete-region line-beg (point))
                   (insert cand)
                   (company-math-symbols-unicode 'post-completion cand)
                   (setq this-command 'company-complete-selection
                         last-command this-command)
                   (undo-boundary)
                   (let ((res-txt (buffer-substring-no-properties line-beg (point))))
                     (push (list (cons 'input ut)
                                 (cons 'substituted res-txt))
                           subst-results))))
               (insert "  ")))
           (insert "\n")
           ;; 5d. Bridge company-math-symbols-latex -> Corfu via cape-company-to-capf
           (insert "\n== cape-company-to-capf + Corfu bridge ==\n")
           (let ((bridged-capf (cape-company-to-capf #'company-math-symbols-latex))
                 (bridge-pt-start (point)))
             (insert "$ \\al $")
             (put-text-property bridge-pt-start (point) 'face 'tex-math)
             (backward-char 2)
             (cl-letf (((symbol-function #'frame-width) (lambda (&optional _f) 100)))
               (let* ((wrapped (corfu--capf-wrapper bridged-capf))
                      (beg (nth 1 wrapped))
                      (end (nth 2 wrapped))
                      (table (nth 3 wrapped))
                      (plist (nthcdr 4 wrapped))
                      (state (plist-get plist :corfu--state))
                      (cands (alist-get 'corfu--candidates state))
                      (total (alist-get 'corfu--total state)))
                 (dlet ((completion-in-region--data (list beg end table nil (cddr plist)))
                        (corfu--metadata (alist-get 'corfu--metadata state))
                        (corfu--candidates cands)
                        (corfu--total total)
                        (corfu--base (alist-get 'corfu--base state))
                        (corfu--preselect -1)
                        (corfu--index 0))
                   (pcase-let ((`(,_mf . ,acands)
                                (corfu--affixate (cl-subseq cands 0 (min 5 total)))))
                     (push (list (cons 'query "\\al")
                                 (cons 'total total)
                                 (cons 'affixated_top4
                                       (mapcar (lambda (row)
                                                 (list (cons 'cand (substring-no-properties (car row)))
                                                       (cons 'suffix (string-trim (substring-no-properties (caddr row))))))
                                               (cl-subseq acands 0 (min 4 (length acands))))))
                           bridge-results))
                   ;; Create a live Corfu preview overlay before buffer snapshot
                   (corfu--preview-current beg end))))
             ;; Write deterministic report inside xray-out-dir
             (let ((report-str
                    (concat
                     (buffer-substring-no-properties (point-min) (point-max))
                     (format "\n-- Summary: combined_pool=%d math_hits=%d --\n"
                             (length w2-03--combined-cands) total-math-hits))))
               (with-temp-buffer
                 (insert report-str)
                 (write-region (point-min) (point-max) out nil 'silent)
                 (setq report-bytes (buffer-size)
                       report-sha (secure-hash 'sha256 (current-buffer)))))
             (let ((snap (xray--buffer-snapshot (point-min) (point-max))))
               (corfu--preview-delete)
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list
                                (cons 'total_math_hits total-math-hits)
                                (cons 'math_latex_queries (nreverse math-results))
                                (cons 'latex_command_queries (nreverse cmd-results))
                                (cons 'unicode_substitutions (nreverse subst-results))
                                (cons 'cape_company_bridge_queries (nreverse bridge-results))
                                (cons 'report_bytes report-bytes)
                                (cons 'report_sha256 report-sha))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'company_math_active t)
                                         (cons 'cape_company_to_capf_active t)
                                         (cons 'corfu_preview_overlay_active t)
                                         (cons 'overlays_active t)
                                         (cons 'text_properties_active t)
                                         (cons 'syntax_table_used t)
                                         (cons 'regex_engine_used t)
                                         (cons 'undo_boundaries_active t)
                                         (cons 'disk_io_write t)))))))))
     (corfu--preview-delete)
     (kill-buffer buf))))

;;; w2_03_corfu_cape_company.el ends here
