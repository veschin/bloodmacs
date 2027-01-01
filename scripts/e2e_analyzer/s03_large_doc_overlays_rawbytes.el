;;; s03_large_doc_overlays_rawbytes.el --- Real S03: Large doc, overlays, raw bytes & sort -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_analyzer/probe.el") nil t)
(require 'cl-lib)

(defvar isotope-profile-p (equal (getenv "ISOTOPE_PROFILE") "1"))
(defvar isotope-out-dir (or (getenv "ISOTOPE_TMPDIR") "/tmp/isotope_s03"))
(make-directory isotope-out-dir t)

(let ((org-src (expand-file-name "emacs/lisp/org/org.el"))
      (raw-in (expand-file-name "mixed_raw_in.bin" isotope-out-dir))
      (raw-out (expand-file-name "mixed_raw_out.bin" isotope-out-dir))
      (defun-names nil))

  ;; Prepare deterministic mixed ASCII + Cyrillic UTF-8 + raw non-UTF-8 bytes file
  (with-temp-buffer
    (set-buffer-multibyte nil)
    (insert "Header ASCII line 1\n")
    (insert (encode-coding-string "Кириллица и текст UTF-8 строка 2\n" 'utf-8))
    (insert "RAW:")
    (insert-byte #xff 1)
    (insert-byte #xfe 1)
    (insert-byte #x80 1)
    (insert ":END\n")
    (let ((coding-system-for-write 'no-conversion))
      (write-region (point-min) (point-max) raw-in nil 'silent)))

  (with-temp-buffer
    ;; Step 1: Open real 874 KiB org.el and extract all defun definitions
    (isotope-run-step
     "step_1_open_org_and_scan" isotope-profile-p
     (insert-file-contents org-src)
     (goto-char (point-min))
     (while (re-search-forward "^(defun \\([^ \t\n(]+\\)" nil t)
       (push (match-string-no-properties 1) defun-names))
     (setq defun-names (nreverse defun-names))
     (let ((snap (isotope-probe--buffer-snapshot)))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'defuns_found (length defun-names))
                             (cons 'first_3_defuns (cl-subseq defun-names 0 (min 3 (length defun-names))))
                             (cons 'last_3_defuns (cl-subseq defun-names (max 0 (- (length defun-names) 3)))))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'raw_bytes_present :json-false)
                                 (cons 'regex_engine_used t)
                                 (cons 'overlays_active :json-false)))))))

    ;; Step 2: Attach 2,000 overlays across 874 KiB buffer and run 50 viewport queries
    (isotope-run-step
     "step_2_attach_2000_overlays" isotope-profile-p
     (let* ((sz (buffer-size))
            (step (max 10 (/ sz 2000)))
            (vp-hits 0))
       (dotimes (i 2000)
         (let* ((p (min (point-max) (+ 1 (* i step))))
                (q (min (point-max) (+ p 35)))
                (ov (make-overlay p q)))
           (overlay-put ov 'face (if (= (mod i 2) 0) 'highlight 'bold))
           (overlay-put ov 'priority (mod i 10))))
       (dotimes (q 50)
         (let* ((vp (min (point-max) (+ 1 (* q (/ sz 50)))))
                (ovs (overlays-in vp (min (point-max) (+ vp 4000)))))
           (setq vp-hits (+ vp-hits (length ovs)))))
       (let ((snap (isotope-probe--buffer-snapshot)))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list (cons 'viewport_query_total_hits vp-hits))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'raw_bytes_present :json-false)
                                   (cons 'overlays_active t)
                                   (cons 'overlay_priority_used t))))))))

    ;; Step 4 (buffer reuse): Bulk sort-lines + keep-lines on 4,000 real lines
    (isotope-run-step
     "step_3_bulk_sort_and_filter" isotope-profile-p
     (let ((sort-buf (generate-new-buffer "*isotope-sort*")))
       (unwind-protect
           (with-current-buffer sort-buf
             (dotimes (r 4)
               (dolist (nm defun-names)
                 (insert (format "%02d:%s\n" r nm))))
             (sort-lines nil (point-min) (point-max))
             (goto-char (point-min))
             (keep-lines "table\\|link\\|clock")
             (let* ((lines (split-string (buffer-string) "\n" t))
                    (snap (isotope-probe--buffer-snapshot)))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list (cons 'filtered_line_count (length lines))
                                     (cons 'first_2_lines (cl-subseq lines 0 (min 2 (length lines))))
                                     (cons 'last_2_lines (cl-subseq lines (max 0 (- (length lines) 2)))))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'raw_bytes_present :json-false)
                                         (cons 'regex_engine_used t)
                                         (cons 'bulk_text_mutation t)))))))
         (kill-buffer sort-buf)))))

  ;; Step 4: Raw non-UTF-8 bytes + Cyrillic UTF-8 roundtrip edit
  (isotope-run-step
   "step_4_raw_bytes_roundtrip" isotope-profile-p
   (let ((raw-buf (generate-new-buffer "*isotope-raw*")))
     (unwind-protect
         (with-current-buffer raw-buf
           (let ((coding-system-for-read 'utf-8))
             (insert-file-contents raw-in))
           (goto-char (point-min))
           (search-forward "RAW:")
           (let* ((b1 (char-after (point)))
                  (b2 (char-after (1+ (point))))
                  (b3 (char-after (+ 2 (point)))))
             (goto-char (point-min))
             (insert "PREFIX ")
             (let ((coding-system-for-write 'raw-text))
               (write-region (point-min) (point-max) raw-out nil 'silent))
             (let* ((out-bytes (file-attribute-size (file-attributes raw-out)))
                    (out-sha (with-temp-buffer
                               (set-buffer-multibyte nil)
                               (insert-file-contents-literally raw-out)
                               (secure-hash 'sha256 (current-buffer))))
                    (snap (isotope-probe--buffer-snapshot)))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list (cons 'raw_char_codes (list b1 b2 b3))
                                     (cons 'saved_raw_bytes out-bytes)
                                     (cons 'saved_raw_sha256 out-sha))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'raw_bytes_present t)
                                         (cons 'utf8_multibyte_present t)
                                         (cons 'disk_io_write t))))))))
       (kill-buffer raw-buf)))))
;;; s03_large_doc_overlays_rawbytes.el ends here
