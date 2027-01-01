;;; w1_02_eshell_comint_compile.el --- Real 5-step Eshell, Comint & Compilation workflow -*- lexical-binding: t; -*-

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

;; Isolate all persistent state strictly inside xray-out-dir (never touch ~/.emacs.d or ~/.config)
(defvar xray-ecc--eshell-dir (expand-file-name "eshell_state" xray-out-dir))
(make-directory xray-ecc--eshell-dir t)
(defvar eshell-directory-name xray-ecc--eshell-dir)

(defvar xray-ecc--pipe-out (expand-file-name "eshell_pipeline_out.txt" xray-out-dir))
(defvar xray-ecc--loop-out (expand-file-name "eshell_for_loop_out.txt" xray-out-dir))
(defvar xray-ecc--comint-hist (expand-file-name "comint_history.txt" xray-out-dir))
(defvar xray-ecc--compile-log (expand-file-name "compile_120_diags.log" xray-out-dir))
(defvar xray-ecc--compile-buf nil)

(defun xray-ecc--clean-file (path)
  "Delete PATH if it exists so multi-run state is 100% deterministic."
  (when (file-exists-p path)
    (delete-file path)))

(defun xray-ecc--clean-eshell-state ()
  "Clear persisted files inside `xray-ecc--eshell-dir' before a fresh session."
  (when (file-directory-p xray-ecc--eshell-dir)
    (dolist (f (directory-files xray-ecc--eshell-dir t "^[^.]"))
      (when (file-regular-p f)
        (delete-file f)))))

(defun xray-ecc--file-metrics (path)
  "Return deterministic (bytes lines sha256) plist for file PATH."
  (with-temp-buffer
    (insert-file-contents path)
    (list :bytes (buffer-size)
          :lines (count-lines (point-min) (point-max))
          :sha256 (secure-hash 'sha256 (current-buffer)))))

(defun xray-ecc--count-prop-runs (prop &optional limit)
  "Count contiguous non-nil runs of text property PROP up to LIMIT."
  (let ((pos (point-min))
        (end (min (point-max) (or limit (point-max))))
        (cnt 0))
    (while (< pos end)
      (let ((val (get-text-property pos prop))
            (nxt (or (next-single-property-change pos prop nil end) end)))
        (when val
          (setq cnt (1+ cnt)))
        (setq pos nxt)))
    cnt))

(defun xray-ecc--sample-prop-faces (prop max-n)
  "Sample up to MAX-N runs of face property PROP in current buffer."
  (let ((pos (point-min))
        (end (point-max))
        (out nil)
        (n 0))
    (while (and (< pos end) (< n max-n))
      (let ((val (get-text-property pos prop))
            (nxt (or (next-single-property-change pos prop nil end) end)))
        (when val
          (let* ((raw (buffer-substring-no-properties pos (min nxt (+ pos 32))))
                 (txt (replace-regexp-in-string "[\n\r\t]+" " " raw))
                 (fname (cond
                         ((symbolp val) (symbol-name val))
                         ((and (listp val) (symbolp (car val))) (symbol-name (car val)))
                         (t (format "%S" val)))))
            (push (list (cons 'text txt) (cons 'face fname)) out)
            (setq n (1+ n))))
        (setq pos nxt)))
    (nreverse out)))

(defun xray-ecc--eshell-run (cmd)
  "Execute CMD string inside the current `eshell-mode' buffer and wait if async."
  (goto-char (point-max))
  (insert cmd)
  (eshell-send-input)
  (let ((ticks 0))
    (while (and eshell-foreground-command (< ticks 200))
      (accept-process-output nil 0.02)
      (setq ticks (1+ ticks)))))

(defun xray-ecc--generate-compile-diagnostics ()
  "Generate 120 deterministic compiler diagnostics across 5 real repo files."
  (let ((chunks nil)
        (specs
         '((:file "emacs/src/xdisp.c"
            :count 40
            :base-line 120
            :step 50)
           (:file "emacs/lisp/comint.el"
            :count 20
            :base-line 710
            :step 35)
           (:file "emacs/lisp/progmodes/compile.el"
            :count 20
            :base-line 1450
            :step 40)
           (:file "emacs/lisp/emacs-lisp/seq.el"
            :count 20
            :base-line 45
            :step 25)
           (:file "emacs/lisp/org/org.el"
            :count 20
            :base-line 320
            :step 60)))
        (idx 0))
    (push "make[1]: Entering directory '.'\n" chunks)
    (dolist (spec specs)
      (let ((file (plist-get spec :file))
            (cnt (plist-get spec :count))
            (base (plist-get spec :base-line))
            (step (plist-get spec :step)))
        (dotimes (k cnt)
          (let* ((line (+ base (* k step)))
                 (col (1+ (mod (* idx 3) 18)))
                 (bucket (mod idx 12))
                 (sev (cond
                       ((< bucket 5) 'warning)
                       ((< bucket 10) 'error)
                       (t 'note))))
            (push
             (pcase sev
               ('error
                (format "%s:%d:%d: error: invariant check #%03d failed in symbol pass\n"
                        file line col (1+ idx)))
               ('warning
                (format "%s:%d:%d-%d: warning: unused binding diag-%03d in scope\n"
                        file line col (+ col 4) (1+ idx)))
               ('note
                (format "%s:%d:%d: note: expanded from macro context #%03d\n"
                        file line col (1+ idx))))
             chunks)
            (setq idx (1+ idx))))))
    (push "make[1]: Leaving directory '.'\n" chunks)
    (apply #'concat (nreverse chunks))))

;; Step 1: Load target cluster (eshell + all eshell modules, comint, compile, ansi-color)
(xray-run-step
 "step_1_load_eshell_comint_compile"
 (let ((before-feats (length features)))
   (setq eshell-directory-name xray-ecc--eshell-dir)
   (require 'comint)
   (require 'compile)
   (require 'ansi-color)
   (require 'eshell)
   (require 'esh-mode)
   (setq eshell-history-file-name (expand-file-name "history" xray-ecc--eshell-dir)
         eshell-aliases-file (expand-file-name "alias" xray-ecc--eshell-dir)
         eshell-last-dir-ring-file-name (expand-file-name "lastdir" xray-ecc--eshell-dir)
         eshell-rc-script (expand-file-name "profile" xray-ecc--eshell-dir)
         eshell-login-script (expand-file-name "login" xray-ecc--eshell-dir)
         eshell-save-history-on-exit nil
         eshell-ask-to-save-last-dir nil
         eshell-module-loading-messages nil)
   (eshell-load-modules eshell-modules-list)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats))))))
     (list
      (cons 'contract
            (list
             (cons 'comint_loaded (if (featurep 'comint) t :json-false))
             (cons 'compile_loaded (if (featurep 'compile) t :json-false))
             (cons 'ansi_color_loaded (if (featurep 'ansi-color) t :json-false))
             (cons 'eshell_loaded (if (featurep 'eshell) t :json-false))
             (cons 'esh_mode_loaded (if (featurep 'esh-mode) t :json-false))
             (cons 'eshell_ls_loaded (if (featurep 'em-ls) t :json-false))
             (cons 'eshell_unix_loaded (if (featurep 'em-unix) t :json-false))
             (cons 'eshell_modules_count (length eshell-modules-list))
             (cons 'features_added (- after-feats before-feats))))
      (cons 'data_shape
            (list
             (cons 'features_added_count (- after-feats before-feats))
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Run deterministic Eshell pipelines (ls/echo/for/pipes/workers/redirection to xray-out-dir)
(xray-run-step
 "step_2_eshell_interactive_pipelines"
 (xray-ecc--clean-eshell-state)
 (xray-ecc--clean-file xray-ecc--pipe-out)
 (xray-ecc--clean-file xray-ecc--loop-out)
 (let ((buf (generate-new-buffer "*xray-eshell*"))
       (eshell-banner-message "Welcome to Eshell\n\n")
       (eshell-prompt-function (lambda () "eshell$ "))
       (eshell-dirtrack-verbose nil)
       (recalled-ls nil)
       (recalled-prev nil)
       (arg-pos-after-back nil)
       (arg-pos-after-fwd nil)
       (prompt-line-before nil)
       (eval-pipe-res nil))
   (unwind-protect
       (with-current-buffer buf
         (setq default-directory (expand-file-name "emacs/lisp/eshell"))
         (eshell-mode)
         (setq-local eshell-prompt-function (lambda () "eshell$ "))
         (setq-local eshell-dirtrack-verbose nil)
         ;; Pipeline 1: ls -1 globbed files piped to map-lines worker and redirected to xray-out-dir
         (xray-ecc--eshell-run
          (format "ls -1 em-*.el | map-lines (lambda (f) (format \"mod:%%s\\n\" f)) > \"%s\""
                  xray-ecc--pipe-out))
         ;; Pipeline 2: for loop over globbed filenames with Lisp expr + append redirection
         (xray-ecc--eshell-run
          (format "for f in em-basic.el em-dirs.el em-glob.el em-hist.el em-ls.el em-pred.el em-prompt.el em-unix.el { printnl (format \"len:%%s:%%d\" f (length f)) } >> \"%s\""
                  xray-ecc--pipe-out))
         ;; Pipeline 3: echo piped through accumulate worker + overwrite redirection
         (xray-ecc--eshell-run
          (format "echo \"alpha beta gamma delta\" | accumulate (lambda (s) (concat (upcase (replace-regexp-in-string \"[ \\t\\n\\r]+\\\\'\" \"\" s)) \"\\n\")) > \"%s\""
                  xray-ecc--loop-out))
         ;; Pipeline 4: for loop over number-sequence generating 50 rows + append redirection
         (xray-ecc--eshell-run
          (format "for n in (number-sequence 1 50) { printnl (format \"row-%%03d=%%d\" n (* n n)) } >> \"%s\""
                  xray-ecc--loop-out))
         ;; Pure-Elisp cat into interactive Eshell output buffer
         (xray-ecc--eshell-run (format "cat \"%s\"" xray-ecc--loop-out))
         ;; Directory stack navigation (pushd / popd)
         (xray-ecc--eshell-run "pushd ../progmodes")
         (xray-ecc--eshell-run "popd")
         ;; Final ls -1 command (keeps tail of buffer free of temp paths)
         (xray-ecc--eshell-run "ls -1 esh-*.el")
         ;; Exercise Eshell history recall & argument motion
         (goto-char (point-max))
         (eshell-previous-input 2)
         (setq recalled-prev (buffer-substring-no-properties eshell-last-output-end (point)))
         (eshell-previous-matching-input "ls -1 esh" 1)
         (setq recalled-ls (buffer-substring-no-properties eshell-last-output-end (point)))
         (eshell-backward-argument 2)
         (setq arg-pos-after-back (point))
         (eshell-forward-argument 1)
         (setq arg-pos-after-fwd (point))
         ;; Exercise prompt navigation
         (eshell-previous-prompt 2)
         (setq prompt-line-before (line-number-at-pos))
         (eshell-next-prompt 1)
         (goto-char (point-max))
         ;; Synchronous eshell-command-result pipeline check
         (setq eval-pipe-res
               (eshell-command-result "echo \"one two three\" | accumulate #'length"))
         (let ((pipe-meta (xray-ecc--file-metrics xray-ecc--pipe-out))
               (loop-meta (xray-ecc--file-metrics xray-ecc--loop-out))
               (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'pipe_out_bytes (plist-get pipe-meta :bytes))
                            (cons 'pipe_out_lines (plist-get pipe-meta :lines))
                            (cons 'pipe_out_sha256 (plist-get pipe-meta :sha256))
                            (cons 'loop_out_bytes (plist-get loop-meta :bytes))
                            (cons 'loop_out_lines (plist-get loop-meta :lines))
                            (cons 'loop_out_sha256 (plist-get loop-meta :sha256))
                            (cons 'history_ring_length (ring-length eshell-history-ring))
                            (cons 'recalled_prev_cmd recalled-prev)
                            (cons 'recalled_ls_cmd recalled-ls)
                            (cons 'arg_motion_delta (- arg-pos-after-fwd arg-pos-after-back))
                            (cons 'prompt_nav_line prompt-line-before)
                            (cons 'command_result_pipe_len eval-pipe-res))))
           (append snap
                   (list (cons 'invariants
                               (list
                                (cons 'eshell_pipelines_active t)
                                (cons 'eshell_for_loops_active t)
                                (cons 'eshell_redirection_active t)
                                (cons 'eshell_history_active t)
                                (cons 'text_properties_active t)
                                (cons 'disk_io_write t)))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 3: Exercise Comint mode (25 commands, carriage motion, ANSI colors, prompts, history ring file)
(xray-run-step
 "step_3_comint_session_and_filters"
 (xray-ecc--clean-file xray-ecc--comint-hist)
 (let ((buf (generate-new-buffer "*xray-comint*"))
       (proc nil)
       (recalled-p4 nil)
       (recalled-n2 nil)
       (recalled-match nil)
       (after-pmark-at-old nil)
       (bol-col nil)
       (restored-ring-len 0))
   (unwind-protect
       (with-current-buffer buf
         (comint-mode)
         (setq-local comint-prompt-regexp "^comint> ")
         (setq-local comint-prompt-read-only t)
         (setq-local comint-input-ignoredups t)
         (setq-local comint-input-ring-file-name xray-ecc--comint-hist)
         (setq-local comint-input-sender
                     (lambda (p string)
                       (comint-output-filter
                        p
                        (format "\rstep:50%%\rstep:100%% ok\nxy\bz\n\e[31mERR\e[0m \e[32mPASS\e[0m cmd=%s\ncomint> "
                                string))))
         (setq proc (make-pipe-process :name "xray-comint"
                                       :buffer buf
                                       :sentinel #'ignore
                                       :noquery t))
         (comint-output-filter proc "Comint session ready.\ncomint> ")
         (dotimes (i 25)
           (goto-char (point-max))
           (insert (format "check-%03d arg-%d" (1+ i) (* (1+ i) 3)))
           (comint-send-input))
         ;; Exercise Comint history recall and matching
         (goto-char (point-max))
         (comint-previous-input 4)
         (setq recalled-p4 (buffer-substring-no-properties
                            (comint-line-beginning-position) (line-end-position)))
         (comint-next-input 2)
         (setq recalled-n2 (buffer-substring-no-properties
                            (comint-line-beginning-position) (line-end-position)))
         (comint-previous-matching-input "check-010" 1)
         (setq recalled-match (buffer-substring-no-properties
                               (comint-line-beginning-position) (line-end-position)))
         (comint-restore-input)
         ;; Exercise prompt navigation & comint-bol
         (comint-previous-prompt 5)
         (setq after-pmark-at-old (comint-after-pmark-p))
         (comint-bol)
         (setq bol-col (current-column))
         (comint-next-prompt 2)
         (goto-char (point-max))
         ;; Persist and reload Comint input ring inside xray-out-dir
         (comint-write-input-ring)
         (setq comint-input-ring (make-ring comint-input-ring-size))
         (comint-read-input-ring t)
         (setq restored-ring-len (ring-length comint-input-ring))
         (let* ((hist-meta (xray-ecc--file-metrics xray-ecc--comint-hist))
                (raw-cr-bs (save-excursion
                             (goto-char (point-min))
                             (how-many "[\r\b]")))
                (raw-esc (save-excursion
                           (goto-char (point-min))
                           (how-many "\e\\[")))
                (fl-runs (xray-ecc--count-prop-runs 'font-lock-face))
                (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'commands_sent 25)
                            (cons 'recalled_prev_4 recalled-p4)
                            (cons 'recalled_next_2 recalled-n2)
                            (cons 'recalled_match_010 recalled-match)
                            (cons 'restored_history_count restored-ring-len)
                            (cons 'after_pmark_at_old_prompt (if after-pmark-at-old t :json-false))
                            (cons 'comint_bol_col bol-col)
                            (cons 'cr_bs_leaks raw-cr-bs)
                            (cons 'ansi_escape_leaks raw-esc)
                            (cons 'font_lock_face_runs fl-runs)
                            (cons 'history_file_bytes (plist-get hist-meta :bytes))
                            (cons 'history_file_sha256 (plist-get hist-meta :sha256)))))
           (append snap
                   (list (cons 'invariants
                               (list
                                (cons 'comint_fields_active t)
                                (cons 'ansi_color_processed t)
                                (cons 'carriage_motion_processed t)
                                (cons 'history_ring_active t)
                                (cons 'text_properties_active t)
                                (cons 'disk_io_write t)))))))
     (when (and proc (process-live-p proc))
       (delete-process proc))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 4: Populate compilation buffer with 120 diagnostics, run compilation-filter & font-lock
(xray-run-step
 "step_4_compilation_mode_100_diagnostics"
 (xray-ecc--clean-file xray-ecc--compile-log)
 (when (buffer-live-p xray-ecc--compile-buf)
   (kill-buffer xray-ecc--compile-buf))
 (let* ((buf (generate-new-buffer "*xray-compile*"))
        (diag-text (xray-ecc--generate-compile-diagnostics))
        (lines (split-string diag-text "\n" t))
        (chunk-size 12)
        (proc nil))
   (setq xray-ecc--compile-buf buf)
   (with-current-buffer buf
     (setq default-directory (expand-file-name "."))
     (compilation-mode)
     (setq-local compilation-search-path (list nil (expand-file-name ".")))
     (setq proc (make-pipe-process :name "xray-compile"
                                   :buffer buf
                                   :sentinel #'ignore
                                   :noquery t))
     (let ((tail lines))
       (while tail
         (let* ((take (min chunk-size (length tail)))
                (chunk (concat (mapconcat #'identity (cl-subseq tail 0 take) "\n") "\n")))
           (compilation-filter proc chunk)
           (setq tail (nthcdr take tail)))))
     (when (process-live-p proc)
       (delete-process proc))
     (font-lock-ensure (point-min) (point-max))
     (compilation--ensure-parse (point-max))
     (let ((inhibit-read-only t))
       (write-region (point-min) (point-max) xray-ecc--compile-log nil 'silent))
     (let* ((sha (secure-hash 'sha256 (current-buffer)))
            (msg-runs (xray-ecc--count-prop-runs 'compilation-message))
            (dir-runs (xray-ecc--count-prop-runs 'compilation-directory))
            (fl-runs (xray-ecc--count-prop-runs 'font-lock-face))
            (fl-sample (xray-ecc--sample-prop-faces 'font-lock-face 6))
            (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list
                        (cons 'errors_found compilation-num-errors-found)
                        (cons 'warnings_found compilation-num-warnings-found)
                        (cons 'infos_found compilation-num-infos-found)
                        (cons 'parsed_message_runs msg-runs)
                        (cons 'directory_runs dir-runs)
                        (cons 'font_lock_face_runs fl-runs)
                        (cons 'font_lock_faces_sample fl-sample)
                        (cons 'compile_log_sha256 sha))))
       (append snap
               (list (cons 'invariants
                           (list
                            (cons 'compilation_mode_active t)
                            (cons 'compilation_filter_used t)
                            (cons 'font_lock_active t)
                            (cons 'directory_tracking_active t)
                            (cons 'regex_engine_used t)
                            (cons 'text_properties_active t)
                            (cons 'disk_io_write t)))))))))

;; Step 5: Navigate error loci across real repo files via next-error / previous-error / compilation-next-file
(xray-run-step
 "step_5_next_error_locus_navigation"
 (let ((cbuf xray-ecc--compile-buf)
       (before-bufs (buffer-list))
       (visited nil)
       (files-table (make-hash-table :test 'equal))
       (first-locus nil)
       (last-locus nil)
       (after-prev-locus nil)
       (after-file-nav-line nil)
       (highlight-active nil)
       (locs-count 0))
   (cl-assert (buffer-live-p cbuf))
   (unwind-protect
       (let ((next-error-highlight t)
             (next-error-highlight-no-select t)
             (next-error-verbose nil)
             (enable-local-variables nil)
             (vc-handled-backends nil)
             (large-file-warning-threshold nil))
         (next-error-select-buffer cbuf)
         (first-error 1)
         (setq first-locus (list (buffer-name) (line-number-at-pos) (current-column)))
         (puthash (buffer-name) t files-table)
         (push first-locus visited)
         ;; Step sequentially across the first 35 error/warning loci into comint.el
         (dotimes (_ 35)
           (next-error 1)
           (puthash (buffer-name) t files-table)
           (push (list (buffer-name) (line-number-at-pos) (current-column)) visited))
         ;; Jump across compile.el, seq.el, and org.el
         (dolist (step '(18 18 18))
           (next-error step)
           (puthash (buffer-name) t files-table)
           (push (list (buffer-name) (line-number-at-pos) (current-column)) visited))
         (setq last-locus (car visited))
         ;; Step backward and use no-select navigation
         (previous-error 5)
         (setq after-prev-locus (list (buffer-name) (line-number-at-pos) (current-column)))
         (next-error-no-select 3)
         ;; Test file-level navigation inside the compilation buffer
         (with-current-buffer cbuf
           (when (markerp compilation-current-error)
             (goto-char compilation-current-error))
           (compilation-previous-file 1)
           (compilation-next-file 1)
           (compilation-previous-error 1)
           (setq after-file-nav-line (line-number-at-pos))
           (setq locs-count (if (hash-table-p compilation-locs)
                                (hash-table-count compilation-locs)
                              0))
           (setq highlight-active (and (boundp 'compilation-highlight-overlay)
                                       (overlayp compilation-highlight-overlay)
                                       (buffer-live-p (overlay-buffer compilation-highlight-overlay))))
           (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000))))
                 (distinct-files (let (fs)
                                   (maphash (lambda (k _v) (push k fs)) files-table)
                                   (sort fs #'string<))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'loci_visited_count (length visited))
                              (cons 'distinct_files_visited distinct-files)
                              (cons 'first_locus first-locus)
                              (cons 'last_locus last-locus)
                              (cons 'after_previous_error_locus after-prev-locus)
                              (cons 'compile_buf_line_after_file_nav after-file-nav-line)
                              (cons 'compilation_locs_count locs-count)
                              (cons 'highlight_overlay_active (if highlight-active t :json-false)))))
             (append snap
                     (list (cons 'invariants
                                 (list
                                  (cons 'next_error_locus_active t)
                                  (cons 'compilation_file_resolution t)
                                  (cons 'overlays_active t)
                                  (cons 'markers_used t)
                                  (cons 'text_properties_active t))))))))
     (when (and (boundp 'compilation-highlight-overlay)
                (overlayp compilation-highlight-overlay)
                (fboundp 'compilation-goto-locus-delete-o))
       (compilation-goto-locus-delete-o))
     (when (buffer-live-p cbuf)
       (kill-buffer cbuf))
     (setq xray-ecc--compile-buf nil)
     (dolist (b (buffer-list))
       (unless (memq b before-bufs)
         (when (buffer-live-p b)
           (kill-buffer b)))))))

;;; w1_02_eshell_comint_compile.el ends here
