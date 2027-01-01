;;; w4_02_doom_ui_themes_modeline_hltodo.el --- Real 5-step Doom UI, themes, modeline, hl-todo, rainbow & solaire workflow -*- lexical-binding: t; -*-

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

;; Ensure dynamic variables read by doom-nano-modeline--render are bound in batch
(defvar evil-state 'normal)
(defvar evil-visual-selection nil)

;; Shared deterministic buffers across Steps 3..5 (cleaned up in Step 5 unwind-protect)
(defvar xray-doom-ui--src-buf nil)
(defvar xray-doom-ui--side-buf nil)

(defun xray-doom-ui--extract-faces (str)
  "Return sorted unique face names present in propertized STR."
  (let ((ht (make-hash-table :test 'equal))
        (pos 0)
        (len (length str))
        (out nil))
    (while (< pos len)
      (let* ((face (get-text-property pos 'face str))
             (nxt (or (next-single-property-change pos 'face str len) len)))
        (when face
          (let ((fname (cond
                        ((symbolp face) (symbol-name face))
                        ((and (listp face) (symbolp (car face))) (symbol-name (car face)))
                        (t (format "%S" face)))))
            (puthash fname t ht)))
        (setq pos nxt)))
    (maphash (lambda (k _v) (push k out)) ht)
    (sort out #'string<)))

(defun xray-doom-ui--count-buffer-faces (beg end)
  "Count face runs in BEG..END grouped into hl-todo, rainbow, and syntax buckets."
  (let ((hltodo-cnt 0)
        (rainbow-cnt 0)
        (comment-cnt 0)
        (string-cnt 0)
        (other-cnt 0)
        (pos beg))
    (while (< pos end)
      (let* ((face (get-text-property pos 'face))
             (nxt (or (next-single-property-change pos 'face nil end) end)))
        (when face
          (let ((fstr (format "%S" face)))
            (cond
             ((string-match-p "hl-todo" fstr) (setq hltodo-cnt (1+ hltodo-cnt)))
             ((string-match-p ":background \"#" fstr) (setq rainbow-cnt (1+ rainbow-cnt)))
             ((string-match-p "font-lock-comment" fstr) (setq comment-cnt (1+ comment-cnt)))
             ((string-match-p "font-lock-string" fstr) (setq string-cnt (1+ string-cnt)))
             (t (setq other-cnt (1+ other-cnt))))))
        (setq pos nxt)))
    (list (cons 'hl_todo_runs hltodo-cnt)
          (cons 'rainbow_color_runs rainbow-cnt)
          (cons 'comment_runs comment-cnt)
          (cons 'string_runs string-cnt)
          (cons 'other_face_runs other-cnt))))

(defun xray-doom-ui--theme-face-257 (face)
  "Extract the 257-color spec plist for FACE from `doom-one' `theme-face' property."
  (let ((specs (cadr (assq 'doom-one (get face 'theme-face)))))
    (cl-loop for entry in specs
             for cond-form = (car entry)
             when (and (listp cond-form)
                       (equal cond-form '((class color) (min-colors 257))))
             return (cadr entry))))

;; Step 1: Load target Doom UI package cluster inside xray-run-step
(xray-run-step
 "step_1_load_doom_ui_stack"
 (let ((before-feats (length features)))
   (require 'doom-themes)
   (require 'doom-nano-modeline)
   (require 'hl-todo)
   (require 'solaire-mode)
   (require 'rainbow-mode)
   (require 'vi-tilde-fringe)
   (require 'hide-mode-line)
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 delta))))
     (list
      (cons 'contract
            (list
             (cons 'features_added delta)
             (cons 'theme_load_path_registered
                   (if (cl-some (lambda (p) (string-match-p "doom-themes" p))
                                custom-theme-load-path)
                       t :json-false))
             (cons 'packages_loaded
                   (list (cons 'doom_themes (if (featurep 'doom-themes) t :json-false))
                         (cons 'doom_themes_base (if (featurep 'doom-themes-base) t :json-false))
                         (cons 'doom_nano_modeline (if (featurep 'doom-nano-modeline) t :json-false))
                         (cons 'doom_nano_modeline_core (if (featurep 'doom-nano-modeline-core) t :json-false))
                         (cons 'doom_nano_modeline_misc (if (featurep 'doom-nano-modeline-misc) t :json-false))
                         (cons 'doom_nano_modeline_modes (if (featurep 'doom-nano-modeline-modes) t :json-false))
                         (cons 'hl_todo (if (featurep 'hl-todo) t :json-false))
                         (cons 'solaire_mode (if (featurep 'solaire-mode) t :json-false))
                         (cons 'rainbow_mode (if (featurep 'rainbow-mode) t :json-false))
                         (cons 'vi_tilde_fringe (if (featurep 'vi-tilde-fringe) t :json-false))
                         (cons 'hide_mode_line (if (featurep 'hide-mode-line) t :json-false))
                         (cons 'compat (if (featurep 'compat) t :json-false))
                         (cons 'cond_let (if (featurep 'cond-let) t :json-false))
                         (cons 'face_remap (if (featurep 'face-remap) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Safely load doom-themes in batch, verify color math & theme specs, and test solaire-mode
(xray-run-step
 "step_2_doom_themes_and_solaire_setup"
 (tty-register-default-colors)
 (setq doom-themes-enable-bold t
       doom-themes-enable-italic t)
 (load-theme 'doom-dracula t)
 (let ((dracula-bg (doom-color 'bg))
       (dracula-fg (doom-color 'fg)))
   (disable-theme 'doom-dracula)
   (load-theme 'doom-one t)
   (solaire-global-mode 1)
   (let* ((bg (doom-color 'bg))
          (fg (doom-color 'fg))
          (bg-alt (doom-color 'bg-alt))
          (red (doom-color 'red))
          (blue (doom-color 'blue))
          (green (doom-color 'green))
          (yellow (doom-color 'yellow))
          (darkened (doom-darken bg 0.15))
          (lightened (doom-lighten blue 0.20))
          (blended (doom-blend red blue 0.50))
          (rgb-red (mapcar (lambda (x) (/ (round (* 1000.0 x)) 1000.0))
                           (doom-name-to-rgb red)))
          (hl-spec (xray-doom-ui--theme-face-257 'hl-todo))
          (sol-spec (xray-doom-ui--theme-face-257 'solaire-default-face))
          (ml-spec (xray-doom-ui--theme-face-257 'mode-line))
          (kw-spec (xray-doom-ui--theme-face-257 'font-lock-keyword-face))
          (real-buf nil)
          (real-solaire nil)
          (popup-solaire nil)
          (popup-remaps 0))
     (unwind-protect
         (progn
           ;; Real file-visiting buffer should NOT activate solaire-mode
           (let ((vc-handled-backends nil))
             (setq real-buf (find-file-noselect (expand-file-name "AGENTS.md")))
             (with-current-buffer real-buf
               (setq real-solaire (if (bound-and-true-p solaire-mode) t :json-false))))
           ;; Non-file popup/sidebar buffer SHOULD activate solaire-mode face remaps
           (when (get-buffer "*xray-sidebar*")
             (kill-buffer "*xray-sidebar*"))
           (setq xray-doom-ui--side-buf (get-buffer-create "*xray-sidebar*"))
           (with-current-buffer xray-doom-ui--side-buf
             (insert "Sidebar Navigation\n#51afef primary\n")
             (special-mode)
             (turn-on-solaire-mode)
             (setq popup-solaire (if (bound-and-true-p solaire-mode) t :json-false))
             (setq popup-remaps (length solaire-mode--remaps))))
       (when (buffer-live-p real-buf)
         (kill-buffer real-buf)))
     (list
      (cons 'contract
            (list
             (cons 'enabled_themes (mapcar #'symbol-name custom-enabled-themes))
             (cons 'dracula_bg dracula-bg)
             (cons 'dracula_fg dracula-fg)
             (cons 'one_palette
                   (list (cons 'bg bg)
                         (cons 'fg fg)
                         (cons 'bg_alt bg-alt)
                         (cons 'red red)
                         (cons 'blue blue)
                         (cons 'green green)
                         (cons 'yellow yellow)))
             (cons 'color_math
                   (list (cons 'darken_bg_15 darkened)
                         (cons 'lighten_blue_20 lightened)
                         (cons 'blend_red_blue_50 blended)
                         (cons 'red_rgb rgb-red)))
             (cons 'theme_face_257_specs
                   (list (cons 'hl_todo_fg (plist-get hl-spec :foreground))
                         (cons 'hl_todo_weight (format "%s" (plist-get hl-spec :weight)))
                         (cons 'solaire_default_bg (plist-get sol-spec :background))
                         (cons 'mode_line_bg (plist-get ml-spec :background))
                         (cons 'keyword_fg (plist-get kw-spec :foreground))))
             (cons 'solaire_supported_p (if solaire-mode--supported-p t :json-false))
             (cons 'solaire_theme (if solaire-mode--theme (symbol-name solaire-mode--theme) "none"))
             (cons 'solaire_real_file_active real-solaire)
             (cons 'solaire_sidebar_active popup-solaire)
             (cons 'solaire_sidebar_remap_count popup-remaps)))
      (cons 'data_shape
            (list (cons 'doom_colors_count (length doom-themes--colors))
                  (cons 'doom_faces_count (length doom-themes--faces))
                  (cons 'solaire_remap_alist_len (length solaire-mode-remap-alist))
                  (cons 'tty_registered_colors (length (defined-colors)))))
      (cons 'invariants
            (list (cons 'theme_loaded_without_prompt t)
                  (cons 'tty_default_colors_registered t)
                  (cons 'solaire_face_remapping_active t)))))))

;; Step 3: Open xdisp.c slice + 220 generated TODO/FIXME/HACK/hex-color annotations; run hl-todo + rainbow + vi-tilde-fringe + font-lock-ensure
(xray-run-step
 "step_3_xdisp_hltodo_rainbow_fontlock"
 (require 'flymake)
 (when (get-buffer "*xray-xdisp-doom-ui*")
   (kill-buffer "*xray-xdisp-doom-ui*"))
 (setq xray-doom-ui--src-buf (get-buffer-create "*xray-xdisp-doom-ui*"))
 (let* ((src (expand-file-name "emacs/src/xdisp.c"))
        (keywords ["TODO" "FIXME" "HACK" "NOTE" "KLUDGE" "WIP" "DONE" "DEBUG" "HOLD" "NEXT" "FAIL" "OKAY"])
        (hex-colors ["#282c34" "#bbc2cf" "#ff6c6b" "#98be65" "#51afef" "#c678dd"
                     "#ECBE7B" "#46D9FF" "#a9a1e1" "#da8548" "#f0a" "#3c9"])
        (html-colors ["Crimson" "DodgerBlue" "ForestGreen" "GoldenRod" "MediumOrchid" "Tomato"])
        (slice-end nil)
        (ann-start nil)
        (next-positions nil)
        (prev-positions nil)
        (flymake-diags nil)
        (face-counts nil)
        (snap nil))
   (with-current-buffer xray-doom-ui--src-buf
     ;; Load real 600-line slice of emacs/src/xdisp.c (lines 900..1500)
     (insert-file-contents src)
     (goto-char (point-min))
     (forward-line 899)
     (delete-region (point-min) (point))
     (forward-line 600)
     (delete-region (point) (point-max))
     (setq slice-end (point-max))
     (goto-char (point-max))
     (insert "\n/* === Xray Generated UI Diagnostics & Palette Annotations (220 entries) === */\n")
     (setq ann-start (point))
     ;; Generate 220 deterministic C comments & string literals with hl-todo + hex/rgb/hsl/HTML colors
     (dotimes (i 220)
       (let ((kw (aref keywords (mod i (length keywords))))
             (hx (aref hex-colors (mod i (length hex-colors))))
             (hc (aref html-colors (mod i (length html-colors))))
             (r (mod (+ 40 (* i 19)) 256))
             (g (mod (+ 80 (* i 23)) 256))
             (b (mod (+ 120 (* i 29)) 256)))
         (if (zerop (mod i 3))
             (insert (format "static const char *xray_note_%03d = \"%s #%02x%02x%02x %s token\";\n"
                             i kw r g b hx))
           (insert (format "/* %s: %s swatch %s rgb(%d, %d, %d) hsl(%d, 70%%, 55%%) %s */\n"
                           kw hx hc r g b (mod (* i 17) 360)
                           (if (zerop (mod i 5)) "reflow" "glyph"))))))
     ;; Add trailing empty lines so vi-tilde-fringe empty-line indicator is exercised
     (insert "\n\n\n")
     (c-mode)
     (setq-local rainbow-html-colors t)
     (hl-todo-mode 1)
     (rainbow-mode 1)
     (vi-tilde-fringe-mode 1)
     (font-lock-ensure (point-min) (point-max))

     ;; Exercise hl-todo navigation across generated & real comments
     (goto-char ann-start)
     (dotimes (_ 20)
       (hl-todo-next 1)
       (push (point) next-positions))
     (dotimes (_ 10)
       (hl-todo-previous 1)
       (push (point) prev-positions))
     (setq next-positions (nreverse next-positions))
     (setq prev-positions (nreverse prev-positions))

     ;; Exercise hl-todo-flymake diagnostic collector
     (hl-todo-flymake (lambda (diags) (setq flymake-diags diags)))

     (setq face-counts (xray-doom-ui--count-buffer-faces (point-min) (point-max)))
     (setq snap (xray--buffer-snapshot ann-start (min (point-max) (+ ann-start 3500))))
     (setcdr (assq 'contract snap)
             (append (cdr (assq 'contract snap))
                     (list
                      (cons 'xdisp_slice_bytes (1- slice-end))
                      (cons 'annotations_generated 220)
                      (cons 'face_distribution face-counts)
                      (cons 'hl_todo_next_20_positions next-positions)
                      (cons 'hl_todo_prev_10_positions prev-positions)
                      (cons 'hl_todo_flymake_diag_count (length flymake-diags))
                      (cons 'vi_tilde_indicate_empty_lines
                            (if indicate-empty-lines t :json-false))
                      (cons 'vi_tilde_fringe_entry
                            (format "%S" (assq 'empty-line fringe-indicator-alist)))
                      (cons 'hl_todo_mode_active (if hl-todo-mode t :json-false))
                      (cons 'rainbow_mode_active (if rainbow-mode t :json-false)))))
     (append snap
             (list (cons 'invariants
                         (list (cons 'text_properties_active t)
                               (cons 'syntax_table_used t)
                               (cons 'hl_todo_fontlock_active t)
                               (cons 'rainbow_colorize_active t)
                               (cons 'vi_tilde_fringe_configured t)
                               (cons 'regex_engine_used t))))))))

;; Step 4: Activate doom-nano-modeline & hide-mode-line, format modeline across states, verify faces
(xray-run-step
 "step_4_doom_nano_modeline_and_hide_modeline"
 (set-frame-parameter nil 'last-focus-update t)
 (let ((ml-normal nil)
       (ml-insert nil)
       (ml-visual nil)
       (ml-custom nil)
       (hl-top nil)
       (ml-special nil)
       (ml-messages nil)
       (hidden-ml-str nil)
       (restored-ml-len 0)
       (saved-pos doom-nano-modeline-position))
   (unwind-protect
       (progn
         ;; 1. Test bottom modeline in c-mode buffer across evil states + active visual selection
         (setq doom-nano-modeline-position 'bottom)
         (doom-nano-modeline-mode 1)
         (set-window-buffer (selected-window) xray-doom-ui--src-buf)
         (doom-nano-modeline--update-selected-window)
         (with-current-buffer xray-doom-ui--src-buf
           (goto-char (point-min))
           (forward-line 42)
           (let ((evil-state 'normal))
             (setq ml-normal (format-mode-line mode-line-format)))
           (let ((evil-state 'insert))
             (setq ml-insert (format-mode-line mode-line-format)))
           ;; Active region triggers doom-nano-modeline-visual-selection-information
           (save-excursion
             (let ((beg (point)))
               (forward-line 4)
               (push-mark beg t t)
               (let ((evil-state 'visual)
                     (evil-visual-selection nil))
                 (setq ml-visual (format-mode-line mode-line-format)))
               (deactivate-mark)))
           ;; Custom append-information callback
           (let ((doom-nano-modeline-append-information
                  (lambda ()
                    '((" [UTF-8]" . doom-nano-modeline-cursor-position-face))))
                 (evil-state 'normal))
             (setq ml-custom (format-mode-line mode-line-format))))

         ;; 2. Test hide-mode-line-mode save / mask / restore on sidebar buffer
         (with-current-buffer xray-doom-ui--side-buf
           (let ((evil-state 'normal))
             (hide-mode-line-mode 1)
             (setq hidden-ml-str (format-mode-line mode-line-format))
             (hide-mode-line-mode -1)
             (setq restored-ml-len (length (format-mode-line mode-line-format))))
           ;; Also test special-mode nano modeline format directly
           (let ((evil-state 'normal))
             (setq ml-special (format-mode-line mode-line-format))))

         ;; 3. Test messages-buffer-mode nano modeline format
         (with-current-buffer "*Messages*"
           (let ((evil-state 'normal))
             (setq ml-messages (format-mode-line mode-line-format))))

         ;; 4. Switch doom-nano-modeline-position to 'top and format header-line-format
         (doom-nano-modeline-mode -1)
         (setq doom-nano-modeline-position 'top)
         (doom-nano-modeline-mode 1)
         (with-current-buffer xray-doom-ui--src-buf
           (let ((evil-state 'normal))
             (setq hl-top (format-mode-line header-line-format)))))
     (setq doom-nano-modeline-position saved-pos))

   (list
    (cons 'contract
          (list
           (cons 'normal_modeline_text (substring-no-properties ml-normal))
           (cons 'normal_modeline_len (length ml-normal))
           (cons 'normal_modeline_faces (xray-doom-ui--extract-faces ml-normal))
           (cons 'insert_modeline_text (substring-no-properties ml-insert))
           (cons 'insert_modeline_faces (xray-doom-ui--extract-faces ml-insert))
           (cons 'visual_modeline_text (substring-no-properties ml-visual))
           (cons 'visual_modeline_faces (xray-doom-ui--extract-faces ml-visual))
           (cons 'custom_append_text (substring-no-properties ml-custom))
           (cons 'top_headerline_text (substring-no-properties hl-top))
           (cons 'top_headerline_faces (xray-doom-ui--extract-faces hl-top))
           (cons 'special_mode_text (substring-no-properties ml-special))
           (cons 'messages_mode_text (substring-no-properties ml-messages))
           (cons 'hide_mode_line_masked_str hidden-ml-str)
           (cons 'hide_mode_line_restored_len restored-ml-len)))
    (cons 'data_shape
          (list (cons 'normal_face_count (length (xray-doom-ui--extract-faces ml-normal)))
                (cons 'visual_face_count (length (xray-doom-ui--extract-faces ml-visual)))
                (cons 'mode_formats_count (length doom-nano-modeline-mode-formats))))
    (cons 'invariants
          (list (cons 'format_mode_line_evaluated t)
                (cons 'text_properties_active t)
                (cons 'doom_nano_top_and_bottom_tested t)
                (cons 'hide_mode_line_toggled_cleanly t))))))

;; Step 5: Live edits with undo-boundary, narrow/regex replace, re-fontify, re-format modeline & export
(xray-run-step
 "step_5_live_edits_refontify_and_export"
 (let ((out (expand-file-name "doom_ui_xdisp_out.c" xray-out-dir))
       (rep-cnt 0)
       (ins-cnt 0)
       (undo-cnt 0)
       (post-ml nil)
       (post-faces nil)
       (sha nil)
       (snap nil))
   (unwind-protect
       (with-current-buffer xray-doom-ui--src-buf
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (setq buffer-undo-list nil)
         (undo-boundary)

         ;; 30 deterministic insertions with explicit undo boundaries
         (goto-char (point-min))
         (forward-line 610)
         (let ((edit-base (point)))
           (dotimes (i 30)
             (goto-char (min (point-max) (+ edit-base (* i 45))))
             (end-of-line)
             (insert (format " /* TODO #51afef xray-step5-%02d */" i))
             (setq ins-cnt (1+ ins-cnt))
             (undo-boundary)))

         ;; 30 deterministic narrow-to-region regex replacements
         (save-restriction
           (goto-char (point-min))
           (forward-line 600)
           (narrow-to-region (point) (point-max))
           (goto-char (point-min))
           (while (and (< rep-cnt 15) (re-search-forward "\\bWIP\\b" nil t))
             (replace-match "DONE" t t)
             (setq rep-cnt (1+ rep-cnt))
             (undo-boundary))
           (goto-char (point-min))
           (while (and (< rep-cnt 30) (re-search-forward "#282c34" nil t))
             (replace-match "#21242b" t t)
             (setq rep-cnt (1+ rep-cnt))
             (undo-boundary)))

         ;; Undo 5 boundaries via command-loop boundary simulation
         (dotimes (k 5)
           (let ((last-command (if (zerop k) 'ignore 'undo))
                 (this-command 'undo))
             (undo 1)
             (setq undo-cnt (1+ undo-cnt))))

         (remove-hook 'after-change-functions #'xray--after-change-hook t)
         (font-lock-ensure (point-min) (point-max))

         ;; Re-format doom-nano-modeline after live edits
         (let ((evil-state 'normal))
           (setq post-ml (format-mode-line header-line-format)))

         (write-region (point-min) (point-max) out nil 'silent)
         (setq sha (secure-hash 'sha256 (current-buffer)))
         (setq post-faces (xray-doom-ui--count-buffer-faces (point-min) (point-max)))
         (setq snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000))))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list (cons 'insertions_performed ins-cnt)
                               (cons 'narrow_replacements_performed rep-cnt)
                               (cons 'undos_performed undo-cnt)
                               (cons 'post_edit_faces post-faces)
                               (cons 'post_edit_headerline_text (substring-no-properties post-ml))
                               (cons 'saved_sha256 sha))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'narrowing_active t)
                                   (cons 'regex_engine_used t)
                                   (cons 'undo_boundaries_used t)
                                   (cons 'text_properties_active t)
                                   (cons 'disk_io_write t))))))
     ;; Clean up modes, themes, and temporary buffers
     (when (bound-and-true-p doom-nano-modeline-mode)
       (doom-nano-modeline-mode -1))
     (when (bound-and-true-p solaire-global-mode)
       (solaire-global-mode -1))
     (when (memq 'doom-one custom-enabled-themes)
       (disable-theme 'doom-one))
     (when (buffer-live-p xray-doom-ui--src-buf)
       (kill-buffer xray-doom-ui--src-buf))
     (when (buffer-live-p xray-doom-ui--side-buf)
       (kill-buffer xray-doom-ui--side-buf)))))
;;; w4_02_doom_ui_themes_modeline_hltodo.el ends here
