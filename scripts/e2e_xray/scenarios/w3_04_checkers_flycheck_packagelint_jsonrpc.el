;;; w3_04_checkers_flycheck_packagelint_jsonrpc.el --- Real 5-step checker, linter, jump-rule & offline LSP/JSON-RPC workflow -*- lexical-binding: t; -*-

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

;; Step 1: Load flycheck, apheleia, dape, jsonrpc, eglot, dumb-jump, and package-lint
(xray-run-step
 "step_1_load_checkers_lsp_stack"
 (let ((before-feats (length features)))
   (require 'flycheck)
   (require 'apheleia)
   (require 'dape)
   (require 'jsonrpc)
   (require 'eglot)
   (require 'dumb-jump)
   (require 'package-lint)
   (let* ((after-feats (length features))
          (added-cnt (max 0 (- after-feats before-feats)))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 added-cnt))))
     (list
      (cons 'contract
            (list
             (cons 'flycheck_loaded (if (featurep 'flycheck) t :json-false))
             (cons 'apheleia_loaded (if (featurep 'apheleia) t :json-false))
             (cons 'dape_loaded (if (featurep 'dape) t :json-false))
             (cons 'jsonrpc_loaded (if (featurep 'jsonrpc) t :json-false))
             (cons 'eglot_loaded (if (featurep 'eglot) t :json-false))
             (cons 'dumb_jump_loaded (if (featurep 'dumb-jump) t :json-false))
             (cons 'package_lint_loaded (if (featurep 'package-lint) t :json-false))
             (cons 'features_added added-cnt)
             (cons 'key_deps_loaded
                   (list
                    (cons 'eieio (if (featurep 'eieio) t :json-false))
                    (cons 'flymake (if (featurep 'flymake) t :json-false))
                    (cons 'refactor (if (featurep 'refactor) t :json-false))
                    (cons 'dash (if (featurep 'dash) t :json-false))
                    (cons 's (if (featurep 's) t :json-false))
                    (cons 'apheleia_rcs (if (featurep 'apheleia-rcs) t :json-false))
                    (cons 'apheleia_dp (if (featurep 'apheleia-dp) t :json-false))))
             (cons 'defined_checkers_count (length (flycheck-defined-checkers)))
             (cons 'registered_checkers_count (length flycheck-checkers))
             (cons 'apheleia_formatters_count (length apheleia-formatters))
             (cons 'dape_configs_count (length dape-configs))
             (cons 'dumb_jump_rules_count (length dumb-jump-find-rules))))
      (cons 'data_shape
            (list
             (cons 'features_added_count added-cnt)
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)
             (cons 'eieio_classes_loaded t)))))))

;; Step 2: Flycheck checker selection + simulated 150-error parsing & overlay rendering on real seq.el
(xray-run-step
 "step_2_flycheck_select_parse_150_overlays"
 (let ((buf (generate-new-buffer "*xray-flycheck-seq*"))
       (src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (virtual-file (expand-file-name "xray-seq.el" xray-out-dir)))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (emacs-lisp-mode)
         (font-lock-ensure (point-min) (min (point-max) (+ (point-min) 8000)))
         (setq default-directory xray-out-dir)
         (setq buffer-file-name virtual-file)
         (set-buffer-modified-p nil)
         (let ((trusted-content :all)
               (flycheck-check-syntax-automatically nil)
               (flycheck-highlighting-mode 'sexps)
               (flycheck-checker-error-threshold 500))
           (let* ((auto-checker (flycheck-get-checker-for-buffer))
                  (_ (flycheck-select-checker 'emacs-lisp))
                  (_ (flycheck-mode 1))
                  (selected-checker (flycheck-get-checker-for-buffer))
                  (next-checker (flycheck-get-next-checker-for-buffer 'emacs-lisp))
                  (diag-lines nil))
             ;; Build 150 deterministic Emacs Lisp byte-compiler diagnostics across seq.el (729 lines)
             (dotimes (i 150)
               (let* ((line (+ 15 (* i 4)))
                      (col (1+ (mod (* i 3) 12)))
                      (kind (if (= (mod i 3) 0) "Error" "Warning")))
                 (push (format "xray-seq.el:%d:%d: %s: deterministic diagnostic #%03d on seq form"
                               line col kind (1+ i))
                       diag-lines)))
             (let* ((sim-output (mapconcat #'identity (nreverse diag-lines) "\n"))
                    (parsed (flycheck-parse-with-patterns sim-output 'emacs-lisp buf))
                    (filtered (flycheck-filter-errors parsed 'emacs-lisp))
                    (expanded (flycheck-fill-and-expand-error-file-names filtered xray-out-dir))
                    (relevant (flycheck-relevant-errors expanded)))
               (flycheck-report-current-errors relevant)
               (flycheck-report-status 'finished)
               (let* ((counts (flycheck-count-errors flycheck-current-errors))
                      (status-text (substring-no-properties (flycheck-mode-line-status-text)))
                      (first-pos (flycheck-next-error-pos 1 t))
                      (mid-pos (flycheck-next-error-pos 75 t))
                      (last-pos (progn (goto-char (point-max)) (flycheck-next-error-pos -1 nil)))
                      (mid-errs (and mid-pos (flycheck-overlay-errors-at mid-pos)))
                      (snap (xray--buffer-snapshot (or first-pos (point-min))
                                                   (min (point-max) (+ (or first-pos (point-min)) 4000)))))
                 (setcdr (assq 'contract snap)
                         (append (cdr (assq 'contract snap))
                                 (list
                                  (cons 'auto_checker (if auto-checker (symbol-name auto-checker) "none"))
                                  (cons 'selected_checker (if selected-checker (symbol-name selected-checker) "none"))
                                  (cons 'next_checker (if next-checker (symbol-name next-checker) "none"))
                                  (cons 'parsed_count (length parsed))
                                  (cons 'relevant_count (length relevant))
                                  (cons 'error_level_count (or (alist-get 'error counts) 0))
                                  (cons 'warning_level_count (or (alist-get 'warning counts) 0))
                                  (cons 'has_errors (if (flycheck-has-current-errors-p 'error) t :json-false))
                                  (cons 'mode_line_status status-text)
                                  (cons 'first_err_pos first-pos)
                                  (cons 'mid_err_pos mid-pos)
                                  (cons 'last_err_pos last-pos)
                                  (cons 'mid_err_message (and (car mid-errs)
                                                              (flycheck-error-message (car mid-errs)))))))
                 (append snap
                         (list
                          (cons 'invariants
                                (list
                                 (cons 'syntax_table_used t)
                                 (cons 'overlays_active t)
                                 (cons 'text_properties_active t)
                                 (cons 'regex_engine_used t))))))))))
     (when (buffer-live-p buf)
       (with-current-buffer buf
         (ignore-errors
           (when flycheck-mode (flycheck-mode -1))
           (flycheck-delete-all-overlays))
         (setq buffer-file-name nil)
         (set-buffer-modified-p nil))
       (kill-buffer buf)))))

;; Step 3: Run package-lint-buffer on a substantial deterministic test package buffer
(xray-run-step
 "step_3_package_lint_deterministic_buffer"
 (let ((buf (generate-new-buffer "*xray-pkg-lint*"))
       (virtual-file (expand-file-name "xraydemo.el" xray-out-dir)))
   (unwind-protect
       (with-current-buffer buf
         (insert ";;; xraydemo.el --- Deterministic lint fixture for package checking. -*- lexical-binding: t; -*-\n\n")
         (insert ";; Author: Determinism Tester <tester@example.org>\n")
         (insert ";; Version: 0.1.0\n")
         (insert ";; Package-Requires: ((emacs \"27.1\"))\n")
         (insert ";; Keywords: convenience\n\n")
         (insert ";;; Commentary:\n\n")
         (insert ";; Synthetic package fixture exercising package-lint checks deterministically.\n\n")
         (insert ";;; Code:\n\n")
         (insert "(require 'cl-lib)\n")
         (insert "(require 'seq)\n\n")
         (insert "(defgroup xraydemo-bad nil\n  \"Missing parent group triggers package-lint error.\")\n\n")
         (insert "(defgroup xraydemo nil\n  \"Valid group with parent.\"\n  :group 'convenience)\n\n")
         (insert "(define-minor-mode xraydemo-global-mode\n  \"Global mode without autoload triggers package-lint error.\"\n  :global t\n  :group 'xraydemo)\n\n")
         (insert "(eval-after-load 'seq '(message \"legacy hook\"))\n\n")
         (insert "(defun helper-unprefixed (x)\n  \"Unprefixed public function triggers prefix error.\"  x)\n\n")
         (insert ";;;###autoload\n(defun xraydemo--private-autoload (x)\n  \"Autoloaded internal helper triggers warning.\"\n  (1+ x))\n\n")
         (insert "(defun xraydemo/bad-sep (x)\n  \"Slash separator triggers convention error.\"\n  x)\n\n")
         (insert "(defun xraydemo-future-fn (s)\n  \"Uses Emacs 28.1 function while Package-Requires declares 27.1.\"\n  (string-search \"xray\" s))\n\n")
         ;; Add 60 clean prefixed functions to exercise symbol scanning, format checks, and paren checks
         (dotimes (i 60)
           (insert (format "(defun xraydemo-op-%03d (xs)\n  \"Compute deterministic transform #%03d over XS.\"\n  (let ((acc (seq-map (lambda (v) (+ v %d)) xs)))\n    (format \"op-%03d: %%s\" (length acc))))\n\n"
                           (1+ i) (1+ i) (1+ i) (1+ i))))
         (insert "(provide 'xraydemo)\n;;; xraydemo.el ends here\n")
         (emacs-lisp-mode)
         (font-lock-ensure (point-min) (point-max))
         (setq default-directory xray-out-dir)
         (setq buffer-file-name virtual-file)
         (set-buffer-modified-p nil)
         (let* ((looks-like-pkg (package-lint-looks-like-a-package-p))
                (lint-results (package-lint-buffer buf))
                (err-cnt 0)
                (warn-cnt 0)
                (sample-msgs nil)
                (sym-info (package-lint-symbol-info 'string-search))
                (snap (xray--buffer-snapshot)))
           (dolist (item lint-results)
             (let ((kind (nth 2 item)))
               (cond
                ((eq kind 'error) (setq err-cnt (1+ err-cnt)))
                ((eq kind 'warning) (setq warn-cnt (1+ warn-cnt)))))
             (when (< (length sample-msgs) 8)
               (push (list (cons 'line (nth 0 item))
                           (cons 'col (nth 1 item))
                           (cons 'type (symbol-name (nth 2 item)))
                           (cons 'message (nth 3 item)))
                     sample-msgs)))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'looks_like_package (if looks-like-pkg t :json-false))
                            (cons 'total_issues (length lint-results))
                            (cons 'error_count err-cnt)
                            (cons 'warning_count warn-cnt)
                            (cons 'string_search_info_count (length sym-info))
                            (cons 'sample_issues (nreverse sample-msgs)))))
           (append snap
                   (list
                    (cons 'invariants
                          (list
                           (cons 'syntax_table_used t)
                           (cons 'regex_engine_used t)
                           (cons 'text_properties_active t)
                           (cons 'sexp_parsing_used t)))))))
     (when (buffer-live-p buf)
       (with-current-buffer buf
         (setq buffer-file-name nil)
         (set-buffer-modified-p nil))
       (kill-buffer buf)))))

;; Step 4: Dumb-jump multi-language regex rule generation, Emacs regex scanning & response parsing
(xray-run-step
 "step_4_dumb_jump_regex_rules_and_parse"
 (let ((seq-buf (generate-new-buffer "*xray-dj-seq*"))
       (c-buf (generate-new-buffer "*xray-dj-c*"))
       (seq-src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (c-src (expand-file-name "emacs/src/xdisp.c"))
       (languages '("elisp" "c" "python" "rust" "javascript" "go"))
       (searchers '(rg ag ug git-grep grep))
       (rule-matrix nil)
       (total-rules 0)
       (total-populated 0)
       (emacs-matches nil)
       (rg-raw-lines nil))
   (unwind-protect
       (progn
         ;; 1. Rule & contextual regex generation matrix across 6 languages x 5 searchers
         (dolist (lang languages)
           (let ((lang-rules 0))
             (dolist (srch searchers)
               (let* ((rules (dumb-jump-get-rules-by-language lang srch))
                      (ctx-re (dumb-jump-get-contextual-regexes lang "function" srch))
                      (pop-re (dumb-jump-populate-regexes "target_symbol" ctx-re srch)))
                 (setq lang-rules (+ lang-rules (length rules)))
                 (setq total-rules (+ total-rules (length rules)))
                 (setq total-populated (+ total-populated (length pop-re)))))
             (push (cons (intern lang) lang-rules) rule-matrix)))
         ;; 2. Build deterministic CLI commands (virtual /repo root, no subprocess executed)
         (let* ((elisp-ctx (dumb-jump-get-contextual-regexes "elisp" "function" 'rg))
                (c-ctx (dumb-jump-get-contextual-regexes "c" "function" 'rg))
                (rg-elisp-cmd (dumb-jump-generate-rg-command
                               "seq-map" "/repo/lisp/seq.el" "/repo" elisp-ctx "elisp" '("/repo/.git")))
                (ug-elisp-cmd (dumb-jump-generate-ug-command
                               "seq-map" "/repo/lisp/seq.el" "/repo" elisp-ctx "elisp" '("/repo/.git")))
                (rg-c-cmd (dumb-jump-generate-rg-command
                           "display_line" "/repo/src/xdisp.c" "/repo" c-ctx "c" '("/repo/.git" "/repo/artifacts")))
                (git-grep-c-cmd (dumb-jump-generate-git-grep-command
                                 "display_line" "/repo/src/xdisp.c" "/repo" c-ctx "c" nil)))
           ;; 3. Convert PCRE rules to Emacs regexes and scan real seq.el & xdisp.c buffers
           (with-current-buffer seq-buf
             (insert-file-contents seq-src)
             (emacs-lisp-mode)
             (let ((detected-elisp-lang (dumb-jump-get-language-from-mode)))
               (dolist (sym '("seq-map" "seq-filter" "seq-reduce" "seq-partition" "seq-group-by"))
                 (let ((em-re-list (mapcar (lambda (re) (dumb-jump-populate-regex-for-emacs re sym))
                                           elisp-ctx)))
                   (dolist (em-re em-re-list)
                     (goto-char (point-min))
                     (while (re-search-forward em-re nil t)
                       (let* ((ln (line-number-at-pos (match-beginning 0)))
                              (line-txt (string-trim
                                         (buffer-substring-no-properties
                                          (line-beginning-position) (line-end-position)))))
                         (push (list :sym sym :line ln :lang detected-elisp-lang) emacs-matches)
                         (push (format "/repo/lisp/seq.el:%d:%s" ln line-txt) rg-raw-lines))))))))
           (with-current-buffer c-buf
             (insert-file-contents c-src)
             (c-mode)
             (let ((detected-c-lang (dumb-jump-get-language-from-mode)))
               (dolist (sym '("display_line" "init_xdisp"))
                 (let ((em-re-list (mapcar (lambda (re) (dumb-jump-populate-regex-for-emacs re sym))
                                           c-ctx)))
                   (dolist (em-re em-re-list)
                     (goto-char (point-min))
                     (while (re-search-forward em-re nil t)
                       (let* ((ln (line-number-at-pos (match-beginning 0)))
                              (line-txt (string-trim
                                         (buffer-substring-no-properties
                                          (line-beginning-position) (line-end-position)))))
                         (push (list :sym sym :line ln :lang detected-c-lang) emacs-matches)
                         (push (format "/repo/src/xdisp.c:%d:%s" ln line-txt) rg-raw-lines))))))))
           ;; 4. Parse synthetic rg output back through dumb-jump-parse-rg-response & process-results
           (let* ((raw-rg (mapconcat #'identity (nreverse rg-raw-lines) "\n"))
                  (parsed-rg (dumb-jump-parse-rg-response raw-rg "/repo/lisp/seq.el" 1))
                  (filtered-defs (dumb-jump-filter-definition-results
                                  parsed-rg "elisp" "seq-map" 'rg))
                  (processed (dumb-jump-process-results
                              parsed-rg "/repo/lisp/seq.el" "/repo" "function" "seq-map" nil nil "elisp"))
                  (ctx-type (dumb-jump-get-ctx-type-by-language
                             "elisp" '(:left "(" :right " fn xs)"))))
             (list
              (cons 'contract
                    (list
                     (cons 'total_rules_scanned total-rules)
                     (cons 'total_populated_regexes total-populated)
                     (cons 'rules_by_language (nreverse rule-matrix))
                     (cons 'ctx_type_detected (or ctx-type "none"))
                     (cons 'lang_by_ext_rs (or (dumb-jump-get-language-by-filename "lib.rs") "none"))
                     (cons 'lang_by_ext_py (or (dumb-jump-get-language-by-filename "mod.py") "none"))
                     (cons 'rg_elisp_cmd_sha256 (secure-hash 'sha256 rg-elisp-cmd))
                     (cons 'ug_elisp_cmd_sha256 (secure-hash 'sha256 ug-elisp-cmd))
                     (cons 'rg_c_cmd_sha256 (secure-hash 'sha256 rg-c-cmd))
                     (cons 'git_grep_c_cmd_len (length git-grep-c-cmd))
                     (cons 'emacs_regex_matches_count (length emacs-matches))
                     (cons 'parsed_rg_results_count (length parsed-rg))
                     (cons 'filtered_non_def_count (length filtered-defs))
                     (cons 'processed_front_count (length (plist-get processed :match-cur-file-front)))))
              (cons 'data_shape
                    (list
                     (cons 'languages_tested (length languages))
                     (cons 'searchers_tested (length searchers))
                     (cons 'rg_raw_bytes (string-bytes raw-rg))))
              (cons 'invariants
                    (list
                     (cons 'pcre_to_emacs_conversion t)
                     (cons 'regex_engine_used t)
                     (cons 'multi_language_rules_active t)))))))
     (when (buffer-live-p seq-buf) (kill-buffer seq-buf))
     (when (buffer-live-p c-buf) (kill-buffer c-buf)))))

;; Offline JSON-RPC connection class (records wire frames without spawning a process)
(defclass xray-w3-04-offline-lsp (jsonrpc-connection)
  ((sent-frames
    :initform nil
    :accessor xray-w3-04-sent-frames))
  :documentation "Offline JSON-RPC connection capturing LSP wire frames deterministically.")

(cl-defmethod jsonrpc-connection-send ((conn xray-w3-04-offline-lsp)
                                       &rest args
                                       &key id method _params (_result nil result-supplied-p) error _partial)
  "Serialize JSON-RPC message into Content-Length wire frame without I/O."
  (when method
    (setq args
          (plist-put args :method
                     (cond ((keywordp method) (substring (symbol-name method) 1))
                           ((symbolp method) (symbol-name method))
                           ((stringp method) method)
                           (t (error "Invalid method: %S" method))))))
  (let* ((kind (cond ((or result-supplied-p error) 'reply)
                     (id 'request)
                     (method 'notification)))
         (converted (jsonrpc-convert-to-endpoint conn args kind))
         (json (jsonrpc--json-encode converted))
         (wire (format "Content-Length: %d\r\n\r\n%s" (string-bytes json) json)))
    (setf (xray-w3-04-sent-frames conn)
          (append (xray-w3-04-sent-frames conn)
                  (list (list :kind kind :json json :wire wire))))))

;; Step 5: Offline Eglot/JSON-RPC wire serialization & round-trip + Apheleia RCS DP patch + Dape config eval
(xray-run-step
 "step_5_eglot_jsonrpc_offline_apheleia_dape"
 (let ((buf (generate-new-buffer "*xray-eglot-seq*"))
       (patch-buf (generate-new-buffer "*xray-apheleia-patch*"))
       (src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (wire-out (expand-file-name "lsp_wire_transcript.txt" xray-out-dir))
       (conn nil)
       (recv-requests 0)
       (recv-notifs 0)
       (resolved-replies nil))
   (unwind-protect
       (with-current-buffer buf
         (insert-file-contents src)
         (emacs-lisp-mode)
         (goto-char (point-min))
         (forward-line 45)
         ;; Insert a deterministic UTF-8 supplementary-plane line for UTF-8/16/32 LSP pos checks
         (insert ";; xray-utf16-probe: alpha-\U0001F680-omega\n")
         (setq conn (make-instance
                     'xray-w3-04-offline-lsp
                     :name "xray-offline-lsp"
                     :request-dispatcher
                     (lambda (_c method _params)
                       (setq recv-requests (1+ recv-requests))
                       (list :applied t :method (symbol-name method)))
                     :notification-dispatcher
                     (lambda (_c _method _params)
                       (setq recv-notifs (1+ recv-notifs)))))
         (let* ((probe-pt (- (point) 8))
                (eglot--TextDocumentIdentifier-cache '("/repo/src/seq.el" :uri "file:///repo/src/seq.el"))
                (eglot--docver 7)
                (caps (cl-letf (((symbol-function 'eglot--trampish-p) (lambda (_) nil)))
                        (eglot-client-capabilities conn)))
                (utf8-col (progn (goto-char probe-pt) (eglot-utf-8-linepos)))
                (utf16-col (eglot-utf-16-linepos))
                (utf32-col (eglot-utf-32-linepos))
                (lsp-pos (eglot--pos-to-lsp-position probe-pt))
                (roundtrip-pt (eglot--lsp-position-to-point lsp-pos))
                (lsp-range (eglot-region-range (- probe-pt 10) probe-pt))
                (roundtrip-reg (eglot-range-region lsp-range))
                (uri-from-path (eglot-path-to-uri "/repo/src/seq.el" :truenamep t))
                (path-from-uri (eglot-uri-to-path uri-from-path)))
           ;; 1. Serialize 25 LSP messages offline (requests + notifications)
           (jsonrpc-async-request
            conn 'initialize
            (list :processId nil :rootUri "file:///repo" :capabilities caps)
            :timeout nil
            :success-fn (lambda (res) (push (cons 'initialize (plist-get res :serverInfo)) resolved-replies)))
           (jsonrpc-notify conn 'initialized nil)
           (jsonrpc-notify
            conn 'textDocument/didOpen
            (list :textDocument (append (eglot--VersionedTextDocumentIdentifier)
                                        (list :languageId "elisp"
                                              :text (buffer-substring-no-properties
                                                     (point-min) (min (point-max) (+ (point-min) 2048)))))))
           (dotimes (i 10)
             (goto-char (point-min))
             (forward-line (+ 30 (* i 25)))
             (let ((pos-params (eglot--TextDocumentPositionParams))
                   (idx i))
               (jsonrpc-async-request
                conn 'textDocument/hover pos-params
                :timeout nil
                :success-fn (lambda (res)
                              (push (cons (intern (format "hover_%02d" idx))
                                          (length (eglot--hover-info (plist-get res :contents))))
                                    resolved-replies))))
             (jsonrpc-notify
              conn 'textDocument/didChange
              (list :textDocument (eglot--VersionedTextDocumentIdentifier)
                    :contentChanges (vector (list :range lsp-range :text "rocket")))))
           (jsonrpc-async-request
            conn 'shutdown :jsonrpc-omit
            :timeout nil
            :success-fn (lambda (_res) (push (cons 'shutdown t) resolved-replies)))
           ;; 2. Round-trip simulated server replies & server-initiated requests through jsonrpc--json-read
           (let ((frames (xray-w3-04-sent-frames conn))
                 (parsed-wire-count 0))
             (dolist (fr frames)
               (let ((wire (plist-get fr :wire)))
                 (with-temp-buffer
                   (set-buffer-multibyte nil)
                   (insert (encode-coding-string wire 'utf-8-unix))
                   (goto-char (point-min))
                   (when (re-search-forward "\r\n\r\n" nil t)
                     (let ((decoded (jsonrpc--json-read)))
                       (when (equal (plist-get decoded :jsonrpc) "2.0")
                         (setq parsed-wire-count (1+ parsed-wire-count))))))))
             ;; Feed synthetic replies for all 12 outstanding requests (id 1..12)
             (jsonrpc-connection-receive
              conn (list :jsonrpc "2.0" :id 1
                         :result (list :serverInfo (list :name "xray-mock-ls" :version "1.0"))))
             (dotimes (i 10)
               (let ((rid (+ 2 i)))
                 (jsonrpc-connection-receive
                  conn (list :jsonrpc "2.0" :id rid
                             :result (list :contents (list :kind "plaintext"
                                                           :value (format "Doc for symbol #%02d" i)))))))
             (jsonrpc-connection-receive conn (list :jsonrpc "2.0" :id 12 :result nil))
             ;; Also feed a server->client request and notification
             (jsonrpc-connection-receive
              conn (list :jsonrpc "2.0" :id 9001 :method "workspace/applyEdit"
                         :params (list :label "xray-edit")))
             (jsonrpc-connection-receive
              conn (list :jsonrpc "2.0" :method "textDocument/publishDiagnostics"
                         :params (list :uri uri-from-path :diagnostics [])))
             ;; Exercise Eglot DocumentSymbol -> imenu tree & markdown/plaintext markup
             (let* ((doc-syms (vector
                               (list :name "seq-map" :kind 12 :range lsp-range :children [])
                               (list :name "seq-filter" :kind 12 :range lsp-range :children [])))
                    (imenu-tree (eglot--imenu-DocumentSymbol doc-syms))
                    (markup-txt (eglot--format-markup
                                 (list :kind "plaintext" :value "Function `seq-map` transforms sequences.")
                                 'text-mode))
                    (wire-transcript (mapconcat (lambda (f) (plist-get f :wire))
                                                (xray-w3-04-sent-frames conn) "")))
               (write-region wire-transcript nil wire-out nil 'silent)
               ;; 3. Exercise Apheleia RCS patch with DP cursor alignment + after-change tracking
               (goto-char (point-min))
               (forward-line 40)
               (forward-char 12)
               (let ((pre-hash (apheleia--buffer-hash))
                     (pre-pt (point)))
                 (with-current-buffer patch-buf
                   (insert "d40 2\na41 2\n;; xray formatted line A\n;; xray formatted line B\n"))
                 (add-hook 'after-change-functions #'xray--after-change-hook nil t)
                 (apheleia--apply-rcs-patch buf patch-buf)
                 (remove-hook 'after-change-functions #'xray--after-change-hook t)
                 (let* ((post-hash (apheleia--buffer-hash))
                        (post-pt (point))
                        ;; 4. Exercise Dape configuration string parsing, eval, diff, and round-trip
                        (dape-parsed (dape--config-from-string "attach port 5555 host \"127.0.0.1\""))
                        (dape-evaled (dape--config-eval
                                      (car dape-parsed) (cadr dape-parsed) 'skip-functions))
                        (dape-diff (dape--config-diff (car dape-parsed) dape-evaled))
                        (dape-str (dape--config-to-string (car dape-parsed) dape-evaled))
                        (wire-sha (secure-hash 'sha256 wire-transcript))
                        (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
                   (setcdr (assq 'contract snap)
                           (append (cdr (assq 'contract snap))
                                   (list
                                    (cons 'sent_frames_count (length (xray-w3-04-sent-frames conn)))
                                    (cons 'parsed_wire_count parsed-wire-count)
                                    (cons 'pending_continuations (jsonrpc-continuation-count conn))
                                    (cons 'resolved_replies_count (length resolved-replies))
                                    (cons 'server_requests_handled recv-requests)
                                    (cons 'server_notifs_handled recv-notifs)
                                    (cons 'utf8_col utf8-col)
                                    (cons 'utf16_col utf16-col)
                                    (cons 'utf32_col utf32-col)
                                    (cons 'pos_roundtrip_eq (if (= probe-pt roundtrip-pt) t :json-false))
                                    (cons 'range_roundtrip (list (car roundtrip-reg) (cdr roundtrip-reg)))
                                    (cons 'uri_roundtrip_eq (if (string= path-from-uri "/repo/src/seq.el") t :json-false))
                                    (cons 'imenu_sym_count (length imenu-tree))
                                    (cons 'markup_sample markup-txt)
                                    (cons 'wire_bytes (string-bytes wire-transcript))
                                    (cons 'wire_sha256 wire-sha)
                                    (cons 'apheleia_hash_changed (if (not (equal pre-hash post-hash)) t :json-false))
                                    (cons 'apheleia_pt_delta (- post-pt pre-pt))
                                    (cons 'dape_config_key (symbol-name (car dape-parsed)))
                                    (cons 'dape_diff_count (length dape-diff))
                                    (cons 'dape_config_str dape-str))))
                   (append snap
                           (list
                            (cons 'invariants
                                  (list
                                   (cons 'jsonrpc_roundtrip_active t)
                                   (cons 'eieio_dispatch_active t)
                                   (cons 'utf16_position_encoding t)
                                   (cons 'apheleia_rcs_dp_alignment t)
                                   (cons 'dape_config_eval t)
                                   (cons 'disk_io_write t)))))))))))
     (when (and conn (buffer-live-p (jsonrpc--events-buffer conn)))
       (kill-buffer (jsonrpc--events-buffer conn)))
     (when (buffer-live-p buf) (kill-buffer buf))
     (when (buffer-live-p patch-buf) (kill-buffer patch-buf)))))

;;; w3_04_checkers_flycheck_packagelint_jsonrpc.el ends here
