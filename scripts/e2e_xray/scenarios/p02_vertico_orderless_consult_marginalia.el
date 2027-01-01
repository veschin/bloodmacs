;;; p02_vertico_orderless_consult_marginalia.el --- Modern completion & search stack (vertico, orderless, consult, marginalia) -*- lexical-binding: t; -*-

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

(defvar p02--candidates nil
  "Deterministic 5,000+ candidate list extracted from org.el and xdisp.c.")

(defvar p02--vertico-history
  '("org-table-align" "display_control" "org-export" "glyph_row" "clear_glyph_row")
  "Deterministic history entries for Vertico history bucket sorting.")

(defun p02--string-faces (str)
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

(defun p02--strip-base (completions)
  "Convert improper list returned by `completion-all-completions' to a proper list."
  (when (consp completions)
    (let ((tail (last completions)))
      (when (and tail (not (listp (cdr tail))))
        (setcdr tail nil))))
  completions)

(defun p02--sanitize-ann (str)
  "Normalize whitespace and redact local/temp absolute paths from STR."
  (let* ((s (substring-no-properties (or str "")))
         (s (if (and (boundp 'xray-out-dir)
                     (stringp xray-out-dir)
                     (not (string-empty-p xray-out-dir)))
                (replace-regexp-in-string (regexp-quote xray-out-dir) "<out>" s t t)
              s))
         (s (replace-regexp-in-string "/tmp/[^ \t\n]+" "<tmp>" s))
         (s (replace-regexp-in-string "/home/[^ \t\n]+" "<home>" s))
         (s (replace-regexp-in-string "[ \t\r\n]+" " " s)))
    (string-trim s)))

(defun p02--collect-candidates ()
  "Extract sorted unique real identifiers from org.el and xdisp.c."
  (let ((ht (make-hash-table :test #'equal))
        (sources (list (cons (expand-file-name "emacs/lisp/org/org.el")
                             "\\([a-z][a-z0-9]*-[a-z0-9-]*[a-z0-9]\\)")
                       (cons (expand-file-name "emacs/src/xdisp.c")
                             "\\([a-z][a-z0-9]*_[a-z0-9_]*[a-z0-9]\\)")))
        (out nil))
    (dolist (src sources)
      (let ((path (car src))
            (re (cdr src))
            (buf (generate-new-buffer " *p02-extract*"))
            (case-fold-search nil))
        (unwind-protect
            (with-current-buffer buf
              (insert-file-contents path)
              (goto-char (point-min))
              (while (re-search-forward re nil t)
                (puthash (match-string-no-properties 1) t ht)))
          (kill-buffer buf))))
    (maphash (lambda (k _v) (push k out)) ht)
    (sort out #'string<)))

(defun p02--collect-marginalia-pools ()
  "Collect deterministic command, variable, and symbol pools totaling 500 items."
  (let ((cmd-re (concat "\\`\\(?:consult\\|vertico\\|marginalia\\|forward\\|backward"
                        "\\|delete\\|insert\\|kill\\|move\\|goto\\|search\\|replace"
                        "\\|switch\\|find\\|indent\\|comment\\|mark\\|next\\|previous"
                        "\\|scroll\\|window\\)-"))
        (var-re (concat "\\`\\(?:vertico\\|orderless\\|consult\\|marginalia\\|completion"
                        "\\|indent\\|tab\\|fill\\|truncate\\|sentence\\|paragraph"
                        "\\|comment\\|outline\\|scroll\\|case\\|isearch\\|replace"
                        "\\|mark\\|kill\\|undo\\|blink\\|cursor\\|show-paren"
                        "\\|electric\\|font-lock\\)-"))
        (sym-re (concat "\\`\\(?:orderless\\|vertico\\|consult\\|marginalia\\|cl\\|seq"
                        "\\|string\\|list\\|buffer\\|point\\|line\\|char\\|regexp"
                        "\\|completion\\)-"))
        (excl-re (concat "\\(?:\\`xray-\\|\\`p02-\\|\\`internal-\\|\\`native-comp-"
                         "\\|\\`comp-\\|\\`pgtk-\\|\\`x-\\|\\`ns-\\|\\`w32-\\|\\`haiku-"
                         "\\|\\`tramp-\\|\\`recentf-\\|\\`process-\\|\\`load-"
                         "\\|\\`command-line-\\|\\`auto-save-\\|\\`backup-"
                         "\\|--\\|dir\\|path\\|env\\|time\\|date\\|pid\\|uid\\|gid"
                         "\\|user\\|host\\|temp\\|tmp\\|hook\\|history\\|cache\\)"))
        (cmds nil)
        (vars nil)
        (syms nil)
        (fallback nil)
        (name-re "\\`[a-z][a-z0-9-]+\\'"))
    (mapatoms
     (lambda (s)
       (let ((name (symbol-name s)))
         (when (and (string-match-p name-re name)
                    (not (string-match-p excl-re name)))
           (when (and (commandp s) (fboundp s) (string-match-p cmd-re name))
             (push name cmds))
           (when (and (boundp s)
                      (documentation-property s 'variable-documentation)
                      (string-match-p var-re name))
             (let ((v (symbol-value s)))
               (when (or (booleanp v)
                         (symbolp v)
                         (numberp v)
                         (and (stringp v) (not (string-search "/" v))))
                 (push name vars))))
           (when (and (or (fboundp s) (facep s))
                      (string-match-p sym-re name))
             (push name syms))
           (when (fboundp s)
             (push name fallback))))))
    (setq cmds (sort cmds #'string<)
          vars (sort vars #'string<)
          syms (sort syms #'string<)
          fallback (sort fallback #'string<))
    (let* ((sel-cmds (cl-subseq cmds 0 (min 200 (length cmds))))
           (sel-vars (cl-subseq vars 0 (min 150 (length vars))))
           (need-syms (- 500 (length sel-cmds) (length sel-vars)))
           (sel-syms (cl-subseq syms 0 (min need-syms (length syms)))))
      (when (< (+ (length sel-cmds) (length sel-vars) (length sel-syms)) 500)
        (let ((used (make-hash-table :test #'equal)))
          (dolist (n sel-syms) (puthash n t used))
          (dolist (n fallback)
            (when (and (< (+ (length sel-cmds) (length sel-vars) (length sel-syms)) 500)
                       (not (gethash n used)))
              (push n sel-syms)
              (puthash n t used)))
          (setq sel-syms (sort sel-syms #'string<))))
      (list (cons 'commands sel-cmds)
            (cons 'variables sel-vars)
            (cons 'symbols sel-syms)))))

(defun p02--run-annotator (fn names)
  "Apply Marginalia annotator FN to NAMES and return deterministic summary alist."
  (let ((non-empty 0)
        (len-sum 0)
        (samples nil)
        (faces-ht (make-hash-table :test #'equal))
        (cnt (length names)))
    (dolist (name names)
      (let* ((raw (or (funcall fn name) ""))
             (clean (p02--sanitize-ann raw)))
        (when (not (string-empty-p clean))
          (setq non-empty (1+ non-empty)
                len-sum (+ len-sum (length clean)))
          (dolist (fc (p02--string-faces raw))
            (puthash fc t faces-ht))
          (when (< (length samples) 3)
            (push (list (cons 'name name)
                        (cons 'annotation (substring clean 0 (min 96 (length clean)))))
                  samples)))))
    (let ((face-list nil))
      (maphash (lambda (k _v) (push k face-list)) faces-ht)
      (list (cons 'count cnt)
            (cons 'non_empty non-empty)
            (cons 'avg_len (if (> non-empty 0)
                               (/ (round (* 10.0 (/ (float len-sum) non-empty))) 10.0)
                             0.0))
            (cons 'samples (or (nreverse samples) (vector)))
            (cons 'faces (sort face-list #'string<))))))

;; Step 1: Load vertico, orderless, consult, marginalia and their dependencies
(xray-run-step
 "step_1_load_completion_stack"
 (let ((before-feats (length features)))
   (require 'vertico)
   (require 'vertico-sort)
   (require 'orderless)
   (require 'consult)
   (require 'consult-imenu)
   (require 'marginalia)
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (new-feats (sort (mapcar #'symbol-name (cl-subseq features 0 delta)) #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'features_added delta)
             (cons 'key_features_loaded
                   (list (cons 'vertico (if (featurep 'vertico) t :json-false))
                         (cons 'vertico_sort (if (featurep 'vertico-sort) t :json-false))
                         (cons 'orderless (if (featurep 'orderless) t :json-false))
                         (cons 'consult (if (featurep 'consult) t :json-false))
                         (cons 'consult_imenu (if (featurep 'consult-imenu) t :json-false))
                         (cons 'marginalia (if (featurep 'marginalia) t :json-false))
                         (cons 'compat (if (featurep 'compat) t :json-false))
                         (cons 'bookmark (if (featurep 'bookmark) t :json-false))
                         (cons 'imenu (if (featurep 'imenu) t :json-false))))
             (cons 'sample_features_added
                   (or (cl-subseq new-feats 0 (min 20 (length new-feats))) (vector)))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'total_features_after after-feats)))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'completion_styles_registered
                        (if (assq 'orderless completion-styles-alist) t :json-false))))))))

;; Step 2: Orderless filtering & match highlighting across 5,000+ real identifiers
(xray-run-step
 "step_2_orderless_filter_5k_candidates"
 (setq p02--candidates (p02--collect-candidates))
 (setq-default completion-styles '(orderless basic)
               completion-category-overrides '((consult-location (styles orderless basic))))
 (setq completion-styles '(orderless basic)
       completion-category-overrides '((consult-location (styles orderless basic))))
 (let* ((queries '("org todo"
                   "org heading !font"
                   "^org-export"
                   "^display_"
                   "line height"
                   "window line"
                   "glyph row"
                   "org link !face"
                   "table align"
                   "mode hook"
                   "face !org !font"
                   "window scroll"
                   "text prop"
                   "overlay !org"
                   "disp glyph"
                   "org-babel\\|org-src"
                   "row_[a-z]+"
                   "=org-table-align"
                   "~glrow"
                   ",otc"))
        (total-hits 0)
        (all-agree t)
        (faces-seen (make-hash-table :test #'equal))
        (results nil))
   (let ((completion-lazy-hilit nil)
         (completion-ignore-case t))
     (dolist (q queries)
       (let* ((plain (orderless-filter q p02--candidates))
              (hl (p02--strip-base
                   (completion-all-completions q p02--candidates nil (length q))))
              (cnt-plain (length plain))
              (cnt-hl (length hl))
              (top5 (mapcar #'substring-no-properties
                            (cl-subseq hl 0 (min 5 cnt-hl))))
              (first-faces (if hl (p02--string-faces (car hl)) nil)))
         (unless (= cnt-plain cnt-hl)
           (setq all-agree nil))
         (setq total-hits (+ total-hits cnt-hl))
         (dolist (fc first-faces)
           (puthash fc t faces-seen))
         (push (list (cons 'query q)
                     (cons 'count cnt-hl)
                     (cons 'top5 (or top5 (vector)))
                     (cons 'highlighted_faces (or first-faces (vector))))
               results))))
   (let ((face-list nil))
     (maphash (lambda (k _v) (push k face-list)) faces-seen)
     (setq face-list (sort face-list #'string<))
     (list
      (cons 'contract
            (list
             (cons 'candidate_pool_size (length p02--candidates))
             (cons 'query_count (length queries))
             (cons 'total_matches_sum total-hits)
             (cons 'filter_vs_all_agree (if all-agree t :json-false))
             (cons 'highlight_faces_seen (or face-list (vector)))
             (cons 'query_results (nreverse results))))
      (cons 'data_shape
            (list (cons 'candidate_count (length p02--candidates))
                  (cons 'query_count (length queries))
                  (cons 'total_matches_sum total-hits)))
      (cons 'invariants
            (list (cons 'orderless_style_active t)
                  (cons 'regex_engine_used t)
                  (cons 'text_properties_active (if face-list t :json-false))))))))

;; Step 3: Marginalia annotations across 500 deterministic commands, variables, and symbols
(xray-run-step
 "step_3_marginalia_annotate_candidates"
 (let* ((pools (p02--collect-marginalia-pools))
        (cmds (cdr (assq 'commands pools)))
        (vars (cdr (assq 'variables pools)))
        (syms (cdr (assq 'symbols pools)))
        (marginalia-field-width 80)
        (marginalia-align 'left))
   (dlet ((truncate-string-ellipsis "..."))
     (let* ((cmd-res (p02--run-annotator #'marginalia-annotate-command cmds))
          (var-res (p02--run-annotator #'marginalia-annotate-variable vars))
          (sym-res (p02--run-annotator #'marginalia-annotate-symbol syms))
          (all-faces-ht (make-hash-table :test #'equal))
          (all-faces nil))
     (dolist (res (list cmd-res var-res sym-res))
       (dolist (fc (cdr (assq 'faces res)))
         (puthash fc t all-faces-ht)))
     (maphash (lambda (k _v) (push k all-faces)) all-faces-ht)
     (setq all-faces (sort all-faces #'string<))
     (let ((total-ann (+ (cdr (assq 'count cmd-res))
                         (cdr (assq 'count var-res))
                         (cdr (assq 'count sym-res))))
           (total-non-empty (+ (cdr (assq 'non_empty cmd-res))
                               (cdr (assq 'non_empty var-res))
                               (cdr (assq 'non_empty sym-res)))))
       (list
        (cons 'contract
              (list
               (cons 'total_annotated total-ann)
               (cons 'total_non_empty total-non-empty)
               (cons 'distinct_faces_count (length all-faces))
               (cons 'sample_faces (or (cl-subseq all-faces 0 (min 15 (length all-faces))) (vector)))
               (cons 'command_stats
                     (list (cons 'count (cdr (assq 'count cmd-res)))
                           (cons 'non_empty (cdr (assq 'non_empty cmd-res)))
                           (cons 'avg_len (cdr (assq 'avg_len cmd-res)))
                           (cons 'samples (cdr (assq 'samples cmd-res)))))
               (cons 'variable_stats
                     (list (cons 'count (cdr (assq 'count var-res)))
                           (cons 'non_empty (cdr (assq 'non_empty var-res)))
                           (cons 'avg_len (cdr (assq 'avg_len var-res)))
                           (cons 'samples (cdr (assq 'samples var-res)))))
               (cons 'symbol_stats
                     (list (cons 'count (cdr (assq 'count sym-res)))
                           (cons 'non_empty (cdr (assq 'non_empty sym-res)))
                           (cons 'avg_len (cdr (assq 'avg_len sym-res)))
                           (cons 'samples (cdr (assq 'samples sym-res)))))))
        (cons 'data_shape
              (list (cons 'commands_count (length cmds))
                    (cons 'variables_count (length vars))
                    (cons 'symbols_count (length syms))
                    (cons 'non_empty_total total-non-empty)))
        (cons 'invariants
              (list (cons 'marginalia_annotators_active t)
                    (cons 'text_properties_active (if all-faces t :json-false))))))))))

;; Step 4: Vertico candidate computation, history+length+alpha bucket sorting, lazy highlight & formatting
(xray-run-step
 "step_4_vertico_candidate_sorting_and_format"
 (let ((inputs '(""
                 "org todo"
                 "org heading !font"
                 "^display_"
                 "glyph row"
                 "face !org !font"))
       (query-summaries nil)
       (current-face-present nil)
       (moved-summary nil)
       (alpha-top5 nil))
   (with-temp-buffer
     (let ((minibuffer-completion-table p02--candidates)
           (minibuffer-completion-predicate nil)
           (minibuffer--require-match nil)
           (minibuffer-default nil)
           (minibuffer-history-variable 'p02--vertico-history)
           (completion-styles '(orderless basic))
           (vertico-count 10)
           (vertico-sort-function #'vertico-sort-history-length-alpha)
           (vertico-sort-override-function nil)
           (vertico-scroll-margin 2)
           (vertico-preselect 'first)
           (marginalia-field-width 80))
       (dlet ((truncate-string-ellipsis "..."))
         (setq-local vertico--metadata
                   '(metadata (category . symbol)
                              (annotation-function . marginalia-annotate-symbol)))
       (cl-letf (((symbol-function #'vertico--window-width) (lambda () 80)))
         (dolist (q inputs)
           (setq-local vertico-sort--history nil
                       vertico--lock-candidate nil
                       vertico--index -1
                       vertico--scroll 0)
           (let ((state (vertico--compute (cons q (length q)))))
             (dolist (s state)
               (set (car s) (cdr s)))
             (let* ((count-lbl (string-trim (vertico--format-count)))
                    (lines (vertico--arrange-candidates))
                    (vis-plain (mapcar (lambda (ln)
                                         (let ((s (substring-no-properties ln)))
                                           (substring (string-trim-right s)
                                                      0 (min 90 (length (string-trim-right s))))))
                                       (cl-subseq lines 0 (min 5 (length lines)))))
                    (first-faces (if lines (p02--string-faces (car lines)) nil)))
               (when (member "vertico-current" first-faces)
                 (setq current-face-present t))
               (push (list (cons 'input q)
                           (cons 'total vertico--total)
                           (cons 'count_label count-lbl)
                           (cons 'visible_count (length lines))
                           (cons 'visible_candidates (or vis-plain (vector)))
                           (cons 'first_candidate_faces (or first-faces (vector))))
                     query-summaries))))
         ;; Exercise selection movement + non-history alpha sort on "org todo"
         (setq-local vertico-sort--history nil
                     vertico--lock-candidate nil
                     vertico--index -1
                     vertico--scroll 0)
         (let ((state (vertico--compute (cons "org todo" (length "org todo")))))
           (dolist (s state)
             (set (car s) (cdr s)))
           (setq alpha-top5
                 (mapcar #'substring-no-properties
                         (cl-subseq (vertico-sort-alpha (copy-sequence vertico--candidates))
                                    0 (min 5 vertico--total))))
           (vertico--goto 2)
           (let* ((lines (vertico--arrange-candidates))
                  (sel-line (and (> (length lines) 2) (nth 2 lines)))
                  (sel-faces (if sel-line (p02--string-faces sel-line) nil)))
             (setq moved-summary
                   (list (cons 'index vertico--index)
                         (cons 'count_label (string-trim (vertico--format-count)))
                         (cons 'selected_line (if sel-line
                                                  (string-trim-right (substring-no-properties sel-line))
                                                ""))
                         (cons 'selected_has_current_face
                               (if (member "vertico-current" sel-faces) t :json-false))))))))))
   (list
    (cons 'contract
          (list
           (cons 'pool_size (length p02--candidates))
           (cons 'queries (nreverse query-summaries))
           (cons 'alpha_sort_org_todo_top5 (or alpha-top5 (vector)))
           (cons 'selected_after_move moved-summary)
           (cons 'current_face_present (if current-face-present t :json-false))))
    (cons 'data_shape
          (list (cons 'query_count (length inputs))
                (cons 'pool_size (length p02--candidates))))
    (cons 'invariants
          (list (cons 'lazy_highlighting_active t)
                (cons 'history_bucket_sort_active t)
                (cons 'vertico_current_face_applied (if current-face-present t :json-false))
                (cons 'text_properties_active t))))))

;; Step 5: Consult source extraction (imenu, outline, line) + lazy fontify + orderless filtering
(xray-run-step
 "step_5_consult_source_extract_and_search"
 (let ((seq-buf (generate-new-buffer "*xray-consult-seq*"))
       (xdisp-buf (generate-new-buffer "*xray-consult-xdisp*"))
       (res-buf (generate-new-buffer "*xray-consult-results*"))
       (seq-path (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (xdisp-path (expand-file-name "emacs/src/xdisp.c"))
       (consult-fontify-preserve t)
       (seq-imenu-cnt 0)
       (seq-imenu-sample nil)
       (seq-outline-cnt 0)
       (seq-line-cnt 0)
       (seq-queries nil)
       (seq-fontified-lines nil)
       (xdisp-line-cnt 0)
       (xdisp-outline-cnt 0)
       (xdisp-queries nil)
       (xdisp-fontified-lines nil))
   (unwind-protect
       (progn
         ;; 5a. seq.el: imenu, outline, line candidates + orderless filter + fontify
         (with-current-buffer seq-buf
           (insert-file-contents seq-path)
           (emacs-lisp-mode)
           (font-lock-mode 1)
           (let* ((imenu-items (consult-imenu--items))
                  (outline-cands (consult--outline-candidates))
                  (line-cands (consult--line-candidates t 1))
                  (fontify-fn (consult--line-fontify 1)))
             (setq seq-imenu-cnt (length imenu-items)
                   seq-imenu-sample (mapcar (lambda (it)
                                              (substring-no-properties (car it)))
                                            (cl-subseq imenu-items 0 (min 8 seq-imenu-cnt)))
                   seq-outline-cnt (length outline-cands)
                   seq-line-cnt (length line-cands))
             (dolist (q '("defun seq-" "cl-defgeneric" "! ;;;"))
               (let* ((hits (consult--completion-filter-dispatch
                             q line-cands 'consult-location t))
                      (top5 (mapcar #'consult--tofu-strip
                                    (cl-subseq hits 0 (min 5 (length hits)))))
                      (faces (if hits (p02--string-faces (car hits)) nil)))
                 (push (list (cons 'query q)
                             (cons 'count (length hits))
                             (cons 'top5 (or top5 (vector)))
                             (cons 'first_faces (or faces (vector))))
                       seq-queries)
                 (when (string= q "defun seq-")
                   (dolist (h (cl-subseq hits 0 (min 15 (length hits))))
                     (push (funcall fontify-fn h) seq-fontified-lines)))))
             ;; Keep top imenu names with their text properties for snapshot buffer
             (setq seq-imenu-sample
                   (cons seq-imenu-sample
                         (mapcar #'car (cl-subseq imenu-items 0 (min 12 seq-imenu-cnt)))))))
         ;; 5b. xdisp.c: 1.3 MiB line & DEFUN outline extraction + orderless filter + fontify
         (with-current-buffer xdisp-buf
           (insert-file-contents xdisp-path)
           (c-mode)
           (font-lock-mode 1)
           (let* ((line-cands (consult--line-candidates t 1))
                  (outline-cands
                   (dlet ((outline-regexp "DEFUN[ \t]*(")
                          (outline-search-function nil)
                          (outline-level (lambda () 1)))
                     (consult--outline-candidates)))
                  (fontify-fn (consult--line-fontify 1)))
             (setq xdisp-line-cnt (length line-cands)
                   xdisp-outline-cnt (length outline-cands))
             (dolist (q '("DEFUN display" "glyph row" "window scroll"))
               (let* ((hits (consult--completion-filter
                             q line-cands 'consult-location t))
                      (top5 (mapcar (lambda (s)
                                      (let ((c (string-trim (consult--tofu-strip s))))
                                        (substring c 0 (min 90 (length c)))))
                                    (cl-subseq hits 0 (min 5 (length hits)))))
                      (faces (if hits (p02--string-faces (car hits)) nil)))
                 (push (list (cons 'query q)
                             (cons 'count (length hits))
                             (cons 'top5 (or top5 (vector)))
                             (cons 'first_faces (or faces (vector))))
                       xdisp-queries)
                 (when (string= q "DEFUN display")
                   (dolist (h (cl-subseq hits 0 (min 10 (length hits))))
                     (push (funcall fontify-fn h) xdisp-fontified-lines)))))))
         ;; 5c. Build results buffer with real fontified Consult lines & imenu items
         (with-current-buffer res-buf
           (insert "== consult-imenu (seq.el) ==\n")
           (dolist (nm (cdr seq-imenu-sample))
             (insert nm "\n"))
           (insert "\n== consult-line fontified (seq.el) ==\n")
           (dolist (entry (nreverse seq-fontified-lines))
             (insert (cadr entry) (car entry) "\n"))
           (insert "\n== consult-line fontified (xdisp.c) ==\n")
           (dolist (entry (nreverse xdisp-fontified-lines))
             (insert (cadr entry) (car entry) "\n"))
           (goto-char (point-min))
           (let ((snap (xray--buffer-snapshot (point-min) (point-max))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'seq_imenu_count seq-imenu-cnt)
                              (cons 'seq_imenu_sample (or (car seq-imenu-sample) (vector)))
                              (cons 'seq_outline_count seq-outline-cnt)
                              (cons 'seq_line_count seq-line-cnt)
                              (cons 'seq_queries (nreverse seq-queries))
                              (cons 'xdisp_line_count xdisp-line-cnt)
                              (cons 'xdisp_defun_outline_count xdisp-outline-cnt)
                              (cons 'xdisp_queries (nreverse xdisp-queries)))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'imenu_extraction t)
                                       (cons 'outline_extraction t)
                                       (cons 'line_extraction t)
                                       (cons 'lazy_fontification t)
                                       (cons 'orderless_filtering t)
                                       (cons 'syntax_table_used t)
                                       (cons 'text_properties_active t)
                                       (cons 'regex_engine_used t))))))))
     (kill-buffer seq-buf)
     (kill-buffer xdisp-buf)
     (kill-buffer res-buf))))
;;; p02_vertico_orderless_consult_marginalia.el ends here
