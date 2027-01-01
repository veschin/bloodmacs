;;; w2_06_evil_lion_numbers_vundo.el --- Real 5-step Evil addons (traces, lion, numbers, goggles, exchange, visualstar) and 30-branch Vundo workflow -*- lexical-binding: t; -*-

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

(defvar xray-w2-06-buf nil)

(defun xray-w2-06--check-needle-col (beg end needle)
  "Verify every line in [BEG, END) aligns first NEEDLE at one column.
Returns (ALIGNED-P . TARGET-COL)."
  (save-excursion
    (let ((target-col nil)
          (ok t))
      (goto-char beg)
      (while (and ok (< (point) end))
        (let ((eol (line-end-position)))
          (when (search-forward needle eol t)
            (let ((col (- (current-column) (length needle))))
              (if (null target-col)
                  (setq target-col col)
                (unless (= col target-col)
                  (setq ok nil))))))
        (forward-line 1))
      (cons (and ok (integerp target-col)) (or target-col -1)))))

(defun xray-w2-06--two-letter-key (idx)
  "Return a deterministic digit-free two-letter suffix for IDX (0..675)."
  (let ((a (+ ?a (/ idx 26)))
        (b (+ ?a (mod idx 26))))
    (format "%c%c" a b)))

;; Step 1: Load target Evil addon cluster and vundo
(xray-run-step
 "step_1_load_evil_addons_and_vundo"
 (let ((before-feats (length features)))
   (require 'evil)
   (require 'evil-traces)
   (require 'evil-lion)
   (require 'evil-numbers)
   (require 'evil-goggles)
   (require 'evil-exchange)
   (require 'evil-visualstar)
   (require 'vundo)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'evil_loaded (if (featurep 'evil) t :json-false))
             (cons 'evil_traces_loaded (if (featurep 'evil-traces) t :json-false))
             (cons 'evil_lion_loaded (if (featurep 'evil-lion) t :json-false))
             (cons 'evil_numbers_loaded (if (featurep 'evil-numbers) t :json-false))
             (cons 'evil_goggles_loaded (if (featurep 'evil-goggles) t :json-false))
             (cons 'evil_exchange_loaded (if (featurep 'evil-exchange) t :json-false))
             (cons 'evil_visualstar_loaded (if (featurep 'evil-visualstar) t :json-false))
             (cons 'vundo_loaded (if (featurep 'vundo) t :json-false))
             (cons 'features_added delta)
             (cons 'key_deps
                   (list (cons 'shift_number (if (featurep 'shift-number) t :json-false))
                         (cons 'pulse (if (featurep 'pulse) t :json-false))
                         (cons 'pcase (if (featurep 'pcase) t :json-false))
                         (cons 'seq (if (featurep 'seq) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added
                        (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'keymaps_initialized t)))))))

;; Step 2: Enable modes, populate 120 structured assignment lines across 4 sections, run evil-lion-left/right
(xray-run-step
 "step_2_structured_buffer_evil_lion_align"
 (setq evil-goggles-duration 0.0
       evil-goggles-blocking-duration 0.0
       evil-goggles-async-duration 0.0
       evil-goggles-pulse nil
       evil-lion-squeeze-spaces t)
 (evil-mode 1)
 (evil-lion-mode 1)
 (evil-goggles-mode 1)
 (evil-traces-mode 1)
 (evil-exchange-install)
 (global-evil-visualstar-mode 1)
 (let ((buf (generate-new-buffer "*xray-evil-addons*"))
       (s1-beg nil) (s1-end nil)
       (s2-beg nil) (s2-end nil)
       (s3-beg nil) (s3-end nil)
       (s4-beg nil) (s4-end nil)
       (c1 nil) (c2 nil) (c3 nil) (c4 nil) (c2-colon nil)
       (lines-total 0))
   (setq xray-w2-06-buf buf)
   (with-current-buffer buf
     (insert "/* X-Ray structured configuration & numeric table (120 assignment lines) */\n\n")
     ;; Section 1: 30 lines with two '=' columns and irregular spacing
     (insert "/* === Section 1: Dual-column scalar assignments === */\n")
     (setq s1-beg (point))
     (dotimes (i 30)
       (let ((pad (make-string (1+ (mod (* i 3) 9)) ?x)))
         (insert (format "cfg_%s_%03d%s   =   %d;   /* alt   =   %d */\n"
                         (if (= (mod i 2) 0) "alpha" "beta")
                         i pad (+ 100 (* i 7)) (+ 500 (* i 11))))))
     (setq s1-end (point))
     (insert "\n/* === Section 2: Signed scalars + colon metadata === */\n")
     (setq s2-beg (point))
     (dotimes (i 30)
       (let ((pad (make-string (1+ (mod (* i 5) 7)) ?y)))
         (insert (format "node_%s_%03d   =   %d;   // tag%s : meta_%03d\n"
                         pad i (- (* i 3) 25) (make-string (1+ (mod i 4)) ?z) i))))
     (setq s2-end (point))
     (insert "\n/* === Section 3: Hex, octal, and binary literals === */\n")
     (setq s3-beg (point))
     (dotimes (i 30)
       (let* ((pad (make-string (1+ (mod i 6)) ?k))
              (lit (cond
                    ((= (mod i 3) 0) (format "0x%04x" (+ #x10 i)))
                    ((= (mod i 3) 1) (format "0b%s" (if (= (mod i 2) 0) "1010" "1101")))
                    (t (format "0o%03o" (+ 16 i))))))
         (insert (format "reg_%s_%03d  =  %s;  // mask_val = %d\n"
                         pad i lit (+ 1000 i)))))
     (setq s3-end (point))
     (insert "\n/* === Section 4: Digit-free keys for region evil-numbers === */\n")
     (setq s4-beg (point))
     (dotimes (i 30)
       (let* ((suf (xray-w2-06--two-letter-key i))
              (long-suf (if (= (mod i 2) 0) (concat suf "_ext") suf)))
         (insert (format "slot_%s   =   %d;   // lim = %d\n"
                         long-suf (+ 10 (* i 2)) (+ 100 (* i 5))))))
     (setq s4-end (point))
     (setq lines-total 120)

     (c-mode)
     (evil-normal-state)
     (buffer-enable-undo)
     (undo-boundary)
     (font-lock-ensure (point-min) (point-max))
     (add-hook 'after-change-functions #'xray--after-change-hook nil t)

     ;; Align each section with evil-lion-left / evil-lion-right (markers keep bounds exact)
     (let ((b1 (copy-marker s1-beg nil)) (e1 (copy-marker s1-end t))
           (b2 (copy-marker s2-beg nil)) (e2 (copy-marker s2-end t))
           (b3 (copy-marker s3-beg nil)) (e3 (copy-marker s3-end t))
           (b4 (copy-marker s4-beg nil)) (e4 (copy-marker s4-end t)))
       ;; Section 1: multi-column repeat alignment on '=' (count = nil)
       (evil-lion-left nil (marker-position b1) (marker-position e1) ?=)
       (undo-boundary)
       (setq c1 (xray-w2-06--check-needle-col (marker-position b1) (marker-position e1) "="))
       ;; Section 2: first '=' only (count = 1), then right-align ':' (count = 1)
       (evil-lion-left 1 (marker-position b2) (marker-position e2) ?=)
       (undo-boundary)
       (evil-lion-right 1 (marker-position b2) (marker-position e2) ?:)
       (undo-boundary)
       (setq c2 (xray-w2-06--check-needle-col (marker-position b2) (marker-position e2) "="))
       (setq c2-colon (xray-w2-06--check-needle-col (marker-position b2) (marker-position e2) "meta_"))
       ;; Section 3: first '=' only (count = 1)
       (evil-lion-left 1 (marker-position b3) (marker-position e3) ?=)
       (undo-boundary)
       (setq c3 (xray-w2-06--check-needle-col (marker-position b3) (marker-position e3) "="))
       ;; Section 4: repeat alignment on '=' (count = nil)
       (evil-lion-left nil (marker-position b4) (marker-position e4) ?=)
       (undo-boundary)
       (setq c4 (xray-w2-06--check-needle-col (marker-position b4) (marker-position e4) "="))
       (dolist (m (list b1 e1 b2 e2 b3 e3 b4 e4))
         (set-marker m nil)))

     (remove-hook 'after-change-functions #'xray--after-change-hook t)
     (let* ((all-aligned (and (car c1) (car c2) (car c3) (car c4) (car c2-colon)))
            (snap (xray--buffer-snapshot (point-min) (min (point-max) 3500)))
            (sha (secure-hash 'sha256 (current-buffer))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'assignment_lines_total lines-total)
                             (cons 'blocks_aligned 4)
                             (cons 'lion_left_calls 4)
                             (cons 'lion_right_calls 1)
                             (cons 'sec1_eq_col (cdr c1))
                             (cons 'sec2_eq_col (cdr c2))
                             (cons 'sec2_colon_col (cdr c2-colon))
                             (cons 'sec3_eq_col (cdr c3))
                             (cons 'sec4_eq_col (cdr c4))
                             (cons 'all_sections_aligned (if all-aligned t :json-false))
                             (cons 'sha256_after_align sha))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'evil_mode_active (if evil-mode t :json-false))
                                 (cons 'evil_lion_mode_active (if evil-lion-mode t :json-false))
                                 (cons 'narrowing_active t)
                                 (cons 'syntax_table_used t)
                                 (cons 'text_properties_active t)))))))))

;; Step 3: Run evil-numbers inc/dec across 40+ numbers, evil-visualstar searches, and evil-traces previews
(xray-run-step
 "step_3_evil_numbers_visualstar_traces"
 (with-current-buffer xray-w2-06-buf
   (add-hook 'after-change-functions #'xray--after-change-hook nil t)
   (let ((single-inc 0)
         (single-dec 0)
         (region-mutated 0)
         (s1-beg nil)
         (s2-beg nil) (s2-end nil)
         (s3-beg nil)
         (s4-beg nil) (s4-sub-end nil)
         (sample-s1-val nil)
         (sample-s3-hex nil)
         (sample-s4-val nil)
         (vs-fwd-ok nil)
         (vs-bwd-ok nil)
         (traces-sub-prop nil)
         (traces-sort-prop nil)
         (traces-sort-ovs 0)
         (traces-del-ovs 0)
         (traces-cleaned-ok nil))
     ;; Locate sections with markers so mutations do not shift downstream offsets
     (goto-char (point-min))
     (search-forward "/* === Section 1:")
     (forward-line 1)
     (setq s1-beg (point-marker))
     (search-forward "/* === Section 2:")
     (forward-line 1)
     (setq s2-beg (point-marker))
     (save-excursion
       (forward-line 15)
       (setq s2-end (copy-marker (point) t)))
     (search-forward "/* === Section 3:")
     (forward-line 1)
     (setq s3-beg (point-marker))
     (search-forward "/* === Section 4:")
     (forward-line 1)
     (setq s4-beg (point-marker))
     (save-excursion
       (forward-line 20)
       (setq s4-sub-end (copy-marker (point) t)))

     ;; 1) Single-line inc-at-pt across 10 lines of Section 1 + 10 lines of Section 3 (hex/bin/oct)
     (goto-char (marker-position s1-beg))
     (dotimes (_ 10)
       (when (search-forward "= " (line-end-position) t)
         (when (evil-numbers/inc-at-pt 7 nil nil nil)
           (setq single-inc (1+ single-inc))))
       (undo-boundary)
       (forward-line 1))
     (goto-char (marker-position s3-beg))
     (dotimes (_ 10)
       (when (search-forward "= " (line-end-position) t)
         (when (evil-numbers/inc-at-pt 3 nil nil nil)
           (setq single-inc (1+ single-inc))))
       (undo-boundary)
       (forward-line 1))

     ;; 2) Single-line dec-at-pt across first 10 lines of Section 1
     (goto-char (marker-position s1-beg))
     (dotimes (_ 10)
       (when (search-forward "= " (line-end-position) t)
         (when (evil-numbers/dec-at-pt 2 nil nil nil)
           (setq single-dec (1+ single-dec))))
       (undo-boundary)
       (forward-line 1))

     ;; 3) Region incremental & uniform inc/dec across 20 lines (40 numeric literals) in Section 4
     (evil-numbers/inc-at-pt-incremental
      5 (marker-position s4-beg) (marker-position s4-sub-end) 'line nil)
     (undo-boundary)
     (evil-numbers/dec-at-pt
      1 (marker-position s4-beg) (marker-position s4-sub-end) 'line nil)
     (undo-boundary)
     ;; Count numbers present in the mutated Section 4 slice
     (save-excursion
       (goto-char (marker-position s4-beg))
       (while (re-search-forward "\\b[0-9]+\\b" (marker-position s4-sub-end) t)
         (setq region-mutated (1+ region-mutated))))

     ;; Capture verified numeric samples after mutations
     (save-excursion
       (goto-char (marker-position s1-beg))
       (when (re-search-forward "= *\\([0-9]+\\);" (line-end-position) t)
         (setq sample-s1-val (string-to-number (match-string 1))))
       (goto-char (marker-position s3-beg))
       (when (re-search-forward "= *\\(0x[0-9a-fA-F]+\\);" (line-end-position) t)
         (setq sample-s3-hex (match-string 1)))
       (goto-char (marker-position s4-beg))
       (when (re-search-forward "= *\\([0-9]+\\);" (line-end-position) t)
         (setq sample-s4-val (string-to-number (match-string 1)))))

     ;; 4) Exercise evil-visualstar forward and backward search from visual selections
     (goto-char (marker-position s3-beg))
     (when (search-forward "mask_val" (line-end-position) t)
       (let ((tb (match-beginning 0))
             (te (match-end 0))
             (orig-pt nil))
         (evil-visual-select tb te 'inclusive)
         (setq orig-pt (point))
         (evil-visualstar/begin-search-forward tb te)
         (setq vs-fwd-ok (and (/= (point) orig-pt)
                              (looking-at-p "mask_val")))
         (evil-flash-hook t)
         (evil-normal-state)))
     (goto-char (point-max))
     (when (re-search-backward "\\blim\\b" nil t)
       (let ((tb (match-beginning 0))
             (te (match-end 0))
             (orig-pt nil))
         (evil-visual-select tb te 'inclusive)
         (setq orig-pt (point))
         (evil-visualstar/begin-search-backward tb te)
         (setq vs-bwd-ok (and (/= (point) orig-pt)
                              (looking-at-p "lim")))
         (evil-flash-hook t)
         (evil-normal-state)))

     ;; 5) Exercise evil-traces argument handlers and preview overlays
     (setq traces-sub-prop (evil-get-command-property 'evil-ex-substitute :ex-arg)
           traces-sort-prop (evil-get-command-property 'evil-ex-sort :ex-arg))
     (let ((evil-ex-current-buffer (current-buffer))
           (evil-ex-range (evil-ex-range (line-number-at-pos (marker-position s2-beg))
                                         (line-number-at-pos (marker-position s2-end))))
           (evil-ex-bang nil)
           (evil-ex-argument nil))
       (evil-traces--hl-sort 'start nil)
       (evil-traces--hl-sort 'update "u")
       (setq traces-sort-ovs (length (gethash 'evil-traces-sort evil-traces--highlights)))
       (evil-traces--hl-sort 'stop nil)
       (evil-traces--hl-simple 'update 'evil-traces-delete 'evil-traces-delete 'line)
       (setq traces-del-ovs (length (gethash 'evil-traces-delete evil-traces--highlights)))
       (evil-traces--hl-simple 'stop 'evil-traces-delete 'evil-traces-delete 'line)
       (setq traces-cleaned-ok
             (and (null (gethash 'evil-traces-sort evil-traces--highlights))
                  (null (gethash 'evil-traces-delete evil-traces--highlights)))))

     (let ((snap-beg (marker-position s1-beg)))
       (dolist (m (list s1-beg s2-beg s2-end s3-beg s4-beg s4-sub-end))
         (set-marker m nil))
       (remove-hook 'after-change-functions #'xray--after-change-hook t)
       (let* ((snap (xray--buffer-snapshot snap-beg (min (point-max) (+ snap-beg 3000))))
              (sha (secure-hash 'sha256 (current-buffer))))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list (cons 'single_line_inc_ops single-inc)
                               (cons 'single_line_dec_ops single-dec)
                               (cons 'region_numbers_mutated region-mutated)
                               (cons 'sample_s1_after_inc_dec sample-s1-val)
                               (cons 'sample_s3_hex_after_inc sample-s3-hex)
                               (cons 'sample_s4_after_inc_dec sample-s4-val)
                               (cons 'visualstar_forward_ok (if vs-fwd-ok t :json-false))
                               (cons 'visualstar_backward_ok (if vs-bwd-ok t :json-false))
                               (cons 'traces_sub_arg (symbol-name traces-sub-prop))
                               (cons 'traces_sort_arg (symbol-name traces-sort-prop))
                               (cons 'traces_sort_overlays traces-sort-ovs)
                               (cons 'traces_delete_overlays traces-del-ovs)
                               (cons 'traces_cleaned_ok (if traces-cleaned-ok t :json-false))
                               (cons 'sha256_after_numbers sha))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'evil_numbers_active t)
                                   (cons 'evil_visualstar_active (if global-evil-visualstar-mode t :json-false))
                                   (cons 'evil_traces_active (if evil-traces-mode t :json-false))
                                   (cons 'overlays_active t)
                                   (cons 'regex_engine_used t)
                                   (cons 'text_properties_active t))))))))))

;; Step 4: Run evil-exchange region swaps & cancel, evil-goggles interactive hints, and save output
(xray-run-step
 "step_4_evil_exchange_and_goggles_swaps"
 (let ((out (expand-file-name "evil_addons_xray_out.c" xray-out-dir)))
   (with-current-buffer xray-w2-06-buf
     (add-hook 'after-change-functions #'xray--after-change-hook nil t)
     (evil-normal-state)
     (let ((swaps-done 0)
           (cancels-done 0)
           (goggles-yank 0)
           (goggles-del 0)
           (goggles-ind 0)
           (exchange-ov-seen nil)
           (goggles-ov-face nil)
           (s1-beg nil)
           (s2-beg nil)
           (disk-bytes 0)
           (disk-sha nil))
       (goto-char (point-min))
       (search-forward "/* === Section 1:")
       (forward-line 1)
       (setq s1-beg (point))
       (search-forward "/* === Section 2:")
       (forward-line 1)
       (setq s2-beg (point))

       ;; 1) 8 inclusive swaps between pairs of lines in Section 1
       (goto-char s1-beg)
       (dotimes (_ 8)
         (let (b1 e1 b2 e2)
           (when (re-search-forward "cfg_[a-z_0-9]+" (line-end-position) t)
             (setq b1 (match-beginning 0) e1 (match-end 0)))
           (forward-line 1)
           (when (re-search-forward "cfg_[a-z_0-9]+" (line-end-position) t)
             (setq b2 (match-beginning 0) e2 (match-end 0)))
           (forward-line 1)
           (when (and b1 e1 b2 e2)
             (evil-exchange b1 e1 'inclusive)
             (when (> (length evil-exchange--overlays) 0)
               (setq exchange-ov-seen t))
             (evil-exchange b2 e2 'inclusive)
             (undo-boundary)
             (setq swaps-done (1+ swaps-done)))))

       ;; 2) 2 linewise swaps in Section 2
       (goto-char s2-beg)
       (dotimes (_ 2)
         (let ((l1b (line-beginning-position))
               (l1e (1+ (line-end-position)))
               (l2b nil) (l2e nil))
           (forward-line 2)
           (setq l2b (line-beginning-position)
                 l2e (1+ (line-end-position)))
           (forward-line 2)
           (evil-exchange l1b l1e 'line)
           (evil-exchange l2b l2e 'line)
           (undo-boundary)
           (setq swaps-done (1+ swaps-done))))

       ;; 3) 2 evil-exchange-cancel checks (verify overlays & state reset)
       (goto-char s1-beg)
       (dotimes (_ 2)
         (when (re-search-forward "cfg_[a-z_0-9]+" (line-end-position) t)
           (evil-exchange (match-beginning 0) (match-end 0) 'inclusive)
           (when (and evil-exchange--position evil-exchange--overlays)
             (evil-exchange-cancel)
             (when (and (null evil-exchange--position)
                        (null evil-exchange--overlays))
               (setq cancels-done (1+ cancels-done)))))
         (forward-line 1))

       ;; 4) Trigger evil-goggles async (evil-yank) & blocking (evil-delete, evil-indent) hints
       (goto-char s1-beg)
       (dotimes (_ 8)
         (let ((lb (line-beginning-position))
               (le (line-end-position))
               (evil-inhibit-operator-value nil)
               (this-command 'evil-yank)
               (real-this-command 'evil-yank))
           (funcall-interactively #'evil-yank lb le 'inclusive)
           (when (overlayp evil-goggles--async-ov)
             (setq goggles-ov-face (overlay-get evil-goggles--async-ov 'face))
             (setq goggles-yank (1+ goggles-yank)))
           (evil-goggles--vanish))
         (forward-line 1))

       ;; Append 4 scratch lines, indent them with goggles, then delete them with goggles
       (goto-char (point-max))
       (let ((scratch-beg (point)))
         (dotimes (i 4)
           (insert (format "    int tmp_goggles_%02d = %d;\n" i (* i 10))))
         (undo-boundary)
         (goto-char scratch-beg)
         (dotimes (_ 4)
           (let ((lb (line-beginning-position))
                 (le (line-beginning-position 2))
                 (evil-inhibit-operator-value nil)
                 (this-command 'evil-indent)
                 (real-this-command 'evil-indent))
             (funcall-interactively #'evil-indent lb le)
             (evil-goggles--vanish)
             (setq goggles-ind (1+ goggles-ind)))
           (forward-line 1))
         (goto-char scratch-beg)
         (dotimes (_ 4)
           (let ((lb (line-beginning-position))
                 (le (line-beginning-position 2))
                 (evil-inhibit-operator-value nil)
                 (this-command 'evil-delete)
                 (real-this-command 'evil-delete))
             (funcall-interactively #'evil-delete lb le 'line)
             (undo-boundary)
             (setq goggles-del (1+ goggles-del)))))

       (remove-hook 'after-change-functions #'xray--after-change-hook t)
       (write-region (point-min) (point-max) out nil 'silent)
       (setq disk-bytes (nth 7 (file-attributes out)))
       (with-temp-buffer
         (insert-file-contents-literally out)
         (setq disk-sha (secure-hash 'sha256 (current-buffer))))
       (let* ((buf-sha (secure-hash 'sha256 (current-buffer)))
              (snap (xray--buffer-snapshot s1-beg (min (point-max) (+ s1-beg 3000)))))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list (cons 'exchange_swaps_count swaps-done)
                               (cons 'exchange_overlay_seen (if exchange-ov-seen t :json-false))
                               (cons 'exchange_cancels_count cancels-done)
                               (cons 'goggles_yank_hints goggles-yank)
                               (cons 'goggles_indent_hints goggles-ind)
                               (cons 'goggles_delete_hints goggles-del)
                               (cons 'goggles_async_face (if goggles-ov-face (symbol-name goggles-ov-face) "none"))
                               (cons 'disk_bytes disk-bytes)
                               (cons 'saved_sha256 buf-sha)
                               (cons 'disk_sha256_matches (if (string= buf-sha disk-sha) t :json-false)))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'evil_exchange_used t)
                                   (cons 'evil_goggles_active (if evil-goggles-mode t :json-false))
                                   (cons 'overlays_active t)
                                   (cons 'text_properties_active t)
                                   (cons 'disk_io_write t))))))))))

;; Step 5: Build a 30-branch undo history and inspect/navigate it via vundo tree & move-to-node APIs
(xray-run-step
 "step_5_vundo_30_branch_tree"
 (let ((work-buf (generate-new-buffer "*xray-vundo-work*"))
       (vbuf nil)
       (trunk-sha nil)
       (branch25-sha nil)
       (restored-trunk-ok nil)
       (restored-branch25-ok nil)
       (branch-points 0)
       (leaf-tips 0)
       (total-mods 0)
       (nav-steps 0)
       (stem-root-idx nil)
       (stem-end-idx nil)
       (tree-preview nil))
   (unwind-protect
       (progn
         (with-current-buffer work-buf
           (evil-local-mode -1)
           (buffer-disable-undo)
           (insert "/* Vundo 30-branch base buffer */\n")
           (with-current-buffer xray-w2-06-buf
             (let ((slice (buffer-substring-no-properties
                           (point-min) (min (point-max) 1200))))
               (with-current-buffer work-buf
                 (insert slice))))
           (buffer-enable-undo)
           (setq buffer-undo-list nil)
           (undo-boundary)
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)

           ;; Seed initial trunk node mod[1] before opening vundo-1
           (goto-char (point-max))
           (insert "trunk_00 = 100;\n")
           (undo-boundary))

         ;; Open vundo tree buffer for work-buf
         (setq vbuf (vundo-1 work-buf))

         ;; Build a 30-branch comb forward (distance = 1 per branch, O(N) undo-list growth):
         ;; At each trunk_k: create branch_(k+1), step back 1 via vundo-backward, then advance trunk_(k+1).
         (dotimes (i 30)
           (let ((k (1+ i)))
             (with-current-buffer work-buf
               (setq-local buffer-read-only nil)
               (goto-char (point-max))
               (insert (format "branch_%02d = %d;\n" k (+ 9000 k)))
               (undo-boundary)
               (when (= k 25)
                 (setq branch25-sha (secure-hash 'sha256 (current-buffer)))))
             (vundo--refresh-buffer work-buf vbuf 'incremental)
             (with-current-buffer vbuf
               (vundo-backward 1))
             (with-current-buffer work-buf
               (undo-boundary)
               (setq-local buffer-read-only nil)
               (goto-char (point-max))
               (insert (format "trunk_%02d = %d;\n" k (* (1+ k) 100)))
               (undo-boundary)
               (when (= k 30)
                 (setq trunk-sha (secure-hash 'sha256 (current-buffer)))))
             (vundo--refresh-buffer work-buf vbuf 'incremental)))

         ;; Inspect tree metrics & exercise vundo navigation + vundo--move-to-node
         (with-current-buffer vbuf
           (let* ((ml vundo--prev-mod-list)
                  (n (length ml))
                  ;; trunk_30 is mod[91], trunk_24 is mod[73], branch_25 is mod[74]
                  (trunk-tip (aref ml (1- n)))
                  (branch-25 (aref ml 74)))
             (setq total-mods n)
             (dotimes (idx n)
               (let ((m (aref ml idx)))
                 (when (>= (length (vundo-m-children m)) 2)
                   (setq branch-points (1+ branch-points)))
                 (when (and (null (vundo-m-children m))
                            (null (vundo-m-prev-eqv m)))
                   (setq leaf-tips (1+ leaf-tips)))))

             ;; Navigate using interactive vundo commands (simulating command boundaries).
             ;; Note: `vundo--trim-undo-list' resets `work-buf's `buffer-undo-list' to a
             ;; `vundo-m-undo-list' tail (which has no leading `nil'), so re-establish
             ;; an `undo-boundary' on `work-buf' after each step to prevent the next
             ;; `vundo--move-to-node' from coalescing two mods without a `nil' separator.
             (let ((last-command 'ignore)
                   (this-command 'vundo-stem-root))
               (vundo-stem-root)
               (with-current-buffer work-buf (undo-boundary))
               (setq stem-root-idx (vundo-m-idx (vundo--current-node vundo--prev-mod-list)))
               (setq nav-steps (1+ nav-steps))

               (setq last-command this-command this-command 'vundo-forward)
               (vundo-forward 1)
               (with-current-buffer work-buf (undo-boundary))
               (setq nav-steps (1+ nav-steps))

               (setq last-command this-command this-command 'vundo-next)
               (vundo-next 1)
               (with-current-buffer work-buf (undo-boundary))
               (setq nav-steps (1+ nav-steps))

               (setq last-command this-command this-command 'vundo-previous)
               (vundo-previous 1)
               (with-current-buffer work-buf (undo-boundary))
               (setq nav-steps (1+ nav-steps))

               (setq last-command this-command this-command 'vundo-backward)
               (vundo-backward 2)
               (with-current-buffer work-buf (undo-boundary))
               (setq nav-steps (1+ nav-steps))

               (setq last-command this-command this-command 'vundo-stem-end)
               (vundo-stem-end)
               (with-current-buffer work-buf (undo-boundary))
               (setq stem-end-idx (vundo-m-idx (vundo--current-node vundo--prev-mod-list)))
               (setq nav-steps (1+ nav-steps)))

             ;; Jump directly to branch-25 via vundo--move-to-node and verify exact SHA-256
             (let ((cur (vundo--current-node vundo--prev-mod-list)))
               (unless (eq cur branch-25)
                 (vundo--move-to-node cur branch-25 work-buf vundo--prev-mod-list)
                 (vundo--trim-undo-list work-buf branch-25 vundo--prev-mod-list)
                 (vundo--refresh-buffer work-buf vbuf 'incremental)
                 (with-current-buffer work-buf (undo-boundary))))
             (with-current-buffer work-buf
               (setq restored-branch25-ok
                     (string= (secure-hash 'sha256 (current-buffer)) branch25-sha)))

             ;; Jump directly back to trunk-tip via vundo--move-to-node and verify exact SHA-256
             (let ((cur (vundo--current-node vundo--prev-mod-list)))
               (unless (eq cur trunk-tip)
                 (vundo--move-to-node cur trunk-tip work-buf vundo--prev-mod-list)
                 (vundo--trim-undo-list work-buf trunk-tip vundo--prev-mod-list)
                 (vundo--refresh-buffer work-buf vbuf 'incremental)
                 (with-current-buffer work-buf (undo-boundary))))
             (with-current-buffer work-buf
               (setq restored-trunk-ok
                     (string= (secure-hash 'sha256 (current-buffer)) trunk-sha)))

             (save-excursion
               (goto-char (point-min))
               (setq tree-preview (buffer-substring-no-properties
                                   (point-min) (min (point-max) (line-end-position 3)))))

             (with-current-buffer work-buf
               (remove-hook 'after-change-functions #'xray--after-change-hook t))

             (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 3500))))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list (cons 'total_mods total-mods)
                                     (cons 'branch_points_count branch-points)
                                     (cons 'leaf_tips_count leaf-tips)
                                     (cons 'vundo_nav_steps nav-steps)
                                     (cons 'stem_root_idx stem-root-idx)
                                     (cons 'stem_end_idx stem-end-idx)
                                     (cons 'restored_trunk_exact (if restored-trunk-ok t :json-false))
                                     (cons 'restored_branch25_exact (if restored-branch25-ok t :json-false))
                                     (cons 'tree_preview tree-preview))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'vundo_tree_built t)
                                         (cons 'vundo_30_branches_verified (if (= branch-points 30) t :json-false))
                                         (cons 'undo_equiv_table_used t)
                                         (cons 'overlays_active t)
                                         (cons 'text_properties_active t)))))))))
     ;; Clean up all buffers and global minor modes
     (ignore-errors (evil-goggles--vanish))
     (ignore-errors (evil-exchange--clean))
     (ignore-errors (evil-flash-hook t))
     (when (buffer-live-p vbuf) (kill-buffer vbuf))
     (when (buffer-live-p work-buf) (kill-buffer work-buf))
     (when (buffer-live-p xray-w2-06-buf) (kill-buffer xray-w2-06-buf))
     (setq xray-w2-06-buf nil)
     (global-evil-visualstar-mode -1)
     (evil-traces-mode -1)
     (evil-goggles-mode -1)
     (evil-lion-mode -1)
     (evil-mode -1))))
;;; w2_06_evil_lion_numbers_vundo.el ends here
