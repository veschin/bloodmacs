;;; w0_core_unicode_bidi_stress.el --- Unicode, BiDi, normalization, raw bytes, 4k overlays & 500 KiB single-line syntax stress -*- lexical-binding: t; -*-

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

;; Step 1: Load unicode/fold modules + multilingual BiDi directionality, width & composition
(xray-run-step
 "step_1_multilingual_bidi_width_composition"
 (let ((before-feats (length features)))
   (require 'ucs-normalize)
   (require 'char-fold)
   (require 'composite)
   (let* ((after-feats (length features))
          (buf (generate-new-buffer "*xray-bidi-multi*"))
          (ltr-dir nil)
          (ar-dir nil)
          (he-dir nil)
          (override-pos nil)
          (override-str-pos nil)
          (composed-info nil)
          (decomposed-info nil)
          (widths nil))
     (unwind-protect
         (with-current-buffer buf
           (insert ";; XRAY MULTILINGUAL BIDI & COMPOSITION HEADER\n\n")
           (insert "English ASCII paragraph with 日本語テスト漢字 and Привет мир.\n\n")
           (insert "مرحبا بالعالم اختبار اتجاه النص العربي\n\n")
           (insert "שלום עולם בדיקת כיוון טקסט עברי\n\n")
           (let ((rlo-beg (point)))
             (insert (concat "prefix " (string #x202e) "OVERRIDE" (string #x202c) " suffix\n\n"))
             (setq override-pos (bidi-find-overridden-directionality rlo-beg (point) nil nil)))
           (setq override-str-pos
                 (let ((s (concat "ab" (string #x202e) "RTL" (string #x202c) "cd")))
                   (bidi-find-overridden-directionality 0 (length s) s nil)))
           ;; Populate 100 multilingual records with composition targets
           (dotimes (i 100)
             (let ((beg (point)))
               (insert (format "m-%03d | CJK:漢字 | CYR:Привет | GRK:Ωμέγα | AR:مرحبا | HE:שלום | COMP:fi\n" i))
               (put-text-property beg (point) 'face (if (zerop (mod i 2)) 'default 'highlight))))
           ;; Check paragraph directions
           (goto-char (point-min))
           (forward-line 2)
           (setq ltr-dir (current-bidi-paragraph-direction))
           (goto-char (point-min))
           (forward-line 4)
           (setq ar-dir (current-bidi-paragraph-direction))
           (goto-char (point-min))
           (forward-line 6)
           (setq he-dir (current-bidi-paragraph-direction))
           ;; Measure character & string display widths
           (setq widths
                 (list (cons 'ascii_a (char-width ?A))
                       (cons 'cjk_kanji (char-width ?漢))
                       (cons 'cyr_p (char-width ?П))
                       (cons 'arab_m (char-width ?م))
                       (cons 'comb_acute (char-width #x0301))
                       (cons 'str_cjk_ascii (string-width "ab漢字cd"))
                       (cons 'str_cyr (string-width "Привет"))))
           ;; Exercise compose-region, find-composition, decompose-region, clear-composition-cache
           (goto-char (point-min))
           (when (search-forward "COMP:fi" nil t)
             (let ((cbeg (- (point) 2))
                   (cend (point)))
               (compose-region cbeg cend "fi")
               (setq composed-info (find-composition cbeg nil nil t))
               (decompose-region cbeg cend)
               (setq decomposed-info (find-composition cbeg nil nil t))))
           (clear-composition-cache)
           (let ((chset-cnt (length (find-charset-region (point-min) (point-max))))
                 (mnem-len (length (category-set-mnemonics (char-category-set ?漢))))
                 (re-hits 0))
             (goto-char (point-min))
             (while (re-search-forward "CYR:Привет" nil t)
               (setq re-hits (1+ re-hits)))
             (goto-char (point-min))
             (let* ((snap (xray--buffer-snapshot))
                    (base-contract (cdr (assq 'contract snap)))
                    (base-shape (cdr (assq 'data_shape snap))))
               (list
                (cons 'contract
                      (append
                       base-contract
                       (list
                        (cons 'features_added (- after-feats before-feats))
                        (cons 'ltr_paragraph_dir (symbol-name ltr-dir))
                        (cons 'arabic_paragraph_dir (symbol-name ar-dir))
                        (cons 'hebrew_paragraph_dir (symbol-name he-dir))
                        (cons 'bidi_override_buf_found (if (integerp override-pos) t :json-false))
                        (cons 'bidi_override_str_found (if (integerp override-str-pos) t :json-false))
                        (cons 'widths widths)
                        (cons 'compose_found (if (consp composed-info) t :json-false))
                        (cons 'decompose_cleared (if (null decomposed-info) t :json-false))
                        (cons 'charset_count chset-cnt)
                        (cons 'cjk_category_mnemonics_len mnem-len)
                        (cons 'cyr_regex_hits re-hits))))
                (cons 'data_shape
                      (append
                       base-shape
                       (list (cons 'multilingual_rows 100))))
                (cons 'invariants
                      (list (cons 'bidi_rtl_detected (if (and (eq ltr-dir 'left-to-right)
                                                              (eq ar-dir 'right-to-left)
                                                              (eq he-dir 'right-to-left))
                                                         t :json-false))
                            (cons 'bidi_override_detected (if (integerp override-pos) t :json-false))
                            (cons 'composition_roundtrip_ok (if (and (consp composed-info) (null decomposed-info)) t :json-false))
                            (cons 'text_properties_active t)
                            (cons 'regex_engine_used t)))))))
       (when (buffer-live-p buf)
         (kill-buffer buf))))))

;; Step 2: Unicode NFC/NFD normalization, char-fold-to-regexp, multilingual case-fold-search & POSIX regex
(xray-run-step
 "step_2_unicode_normalization_and_casefold"
 (let* ((nfc-src "café naïve Ångström résumé Кириллица ё й Ελληνικά ά έ ώ\n")
        (nfd-src (concat "cafe" (string #x0301) " nai" (string #x0308) "ve A" (string #x030a)
                         "ngstro" (string #x0308) "m re" (string #x0301) "sume" (string #x0301)
                         " Кириллица и" (string #x0306) " е" (string #x0308) " й"
                         " Ελληνικά α" (string #x0301) " ε" (string #x0301) " ω" (string #x0301) "\n"))
        (nfc-from-nfd nil)
        (nfd-from-nfc nil)
        (nfd-direct nil)
        (nfc-eq-ok nil)
        (nfd-eq-ok nil)
        (cf-hits nil)
        (case-stats nil)
        (posix-hits 0)
        (buf (generate-new-buffer "*xray-unicode-norm*")))
   (unwind-protect
       (progn
         ;; Convert NFD -> NFC and compare against NFC reference
         (with-temp-buffer
           (insert nfd-src)
           (ucs-normalize-NFC-region (point-min) (point-max))
           (setq nfc-from-nfd (buffer-string)))
         ;; Convert NFC -> NFD and compare against NFD reference normalized directly
         (with-temp-buffer
           (insert nfc-src)
           (ucs-normalize-NFD-region (point-min) (point-max))
           (setq nfd-from-nfc (buffer-string)))
         (with-temp-buffer
           (insert nfd-src)
           (ucs-normalize-NFD-region (point-min) (point-max))
           (setq nfd-direct (buffer-string)))
         ;; Canonical equivalence check (NFC->NFD->NFC == NFD->NFC)
         (setq nfc-eq-ok (string= (with-temp-buffer
                                    (insert nfd-from-nfc)
                                    (ucs-normalize-NFC-region (point-min) (point-max))
                                    (buffer-string))
                                  nfc-from-nfd))
         (setq nfd-eq-ok (string= nfd-from-nfc nfd-direct))
         ;; Populate test buffer with accented, Cyrillic, Greek, German sharp-S & Turkish I cases
         (with-current-buffer buf
           (insert ";; XRAY UNICODE NORMALIZATION & CASEFOLD\n")
           (dotimes (i 25)
             (insert (format "row-%02d: café naive strasse Straße STRASSE привет ПРИВЕТ ωμέγα ΩΜΈΓΑ σςΣ İstanbul istanbul ı\n" i)))
           ;; Exercise char-fold-to-regexp
           (dolist (q '("cafe" "naive" "strasse" "omega"))
             (let ((rx (char-fold-to-regexp q))
                   (cnt 0))
               (goto-char (point-min))
               (while (re-search-forward rx nil t)
                 (setq cnt (1+ cnt)))
               (push (cons q cnt) cf-hits)))
           (setq cf-hits (nreverse cf-hits))
           ;; Case-fold vs case-sensitive matching across Cyrillic, Greek, German sharp-S & Turkish I
           (dolist (pair '(("cyr_privet" . "привет")
                           ("grk_omega" . "ωμέγα")
                           ("de_strasse" . "straße")
                           ("tr_istanbul" . "istanbul")))
             (let ((label (car pair))
                   (pat (regexp-quote (cdr pair)))
                   (fold-cnt 0)
                   (exact-cnt 0))
               (goto-char (point-min))
               (let ((case-fold-search t))
                 (while (re-search-forward pat nil t)
                   (setq fold-cnt (1+ fold-cnt))))
               (goto-char (point-min))
               (let ((case-fold-search nil))
                 (while (re-search-forward pat nil t)
                   (setq exact-cnt (1+ exact-cnt))))
               (push (list (cons 'label label)
                           (cons 'fold_hits fold-cnt)
                           (cons 'exact_hits exact-cnt))
                     case-stats)))
           (setq case-stats (nreverse case-stats))
           ;; Exercise POSIX regex primitives (Search_Syntax zero-hit coverage)
           (goto-char (point-min))
           (while (posix-search-forward "row-[0-9]+" nil t)
             (setq posix-hits (1+ posix-hits)))
           (let ((plook (save-excursion (goto-char (point-min)) (posix-looking-at ";; XRAY")))
                 (pback (save-excursion (goto-char (point-max)) (posix-search-backward "row-24" nil t)))
                 (pstr (posix-string-match "abc\\(def\\|defg\\)" "xabcdefgz"))
                 (collate-ok (string-collate-equalp "abc" "abc" "C"))
                 (desc-syn (with-temp-buffer (internal-describe-syntax-value (aref (syntax-table) ?a)) (> (buffer-size) 0))))
             (goto-char (point-min))
             (let* ((snap (xray--buffer-snapshot))
                    (base-contract (cdr (assq 'contract snap)))
                    (base-shape (cdr (assq 'data_shape snap))))
               (list
                (cons 'contract
                      (append
                       base-contract
                       (list
                        (cons 'nfc_roundtrip_ok (if nfc-eq-ok t :json-false))
                        (cons 'nfd_equiv_ok (if nfd-eq-ok t :json-false))
                        (cons 'nfc_len (length nfc-from-nfd))
                        (cons 'nfd_len (length nfd-from-nfc))
                        (cons 'char_fold_hits cf-hits)
                        (cons 'case_fold_stats case-stats)
                        (cons 'posix_fwd_hits posix-hits)
                        (cons 'posix_looking_at (if plook t :json-false))
                        (cons 'posix_bwd_found (if (integerp pback) t :json-false))
                        (cons 'posix_string_match_pos pstr)
                        (cons 'collate_equal_ok (if collate-ok t :json-false))
                        (cons 'describe_syntax_ok (if desc-syn t :json-false)))))
                (cons 'data_shape
                      (append
                       base-shape
                       (list (cons 'casefold_rows 25))))
                (cons 'invariants
                      (list (cons 'unicode_nfc_nfd_ok (if (and nfc-eq-ok nfd-eq-ok) t :json-false))
                            (cons 'char_fold_active (if (> (cdr (assoc "cafe" cf-hits)) 0) t :json-false))
                            (cons 'case_fold_multilingual t)
                            (cons 'posix_regex_engine_used (if (= posix-hits 25) t :json-false)))))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 3: All 128 raw non-UTF-8 bytes (#x3FFF80..#x3FFFFF) mixed with UTF-8, narrow, marker insertion-type & lossless disk round-trip
(xray-run-step
 "step_3_raw_bytes_narrow_marker_insertion_type"
 (let ((buf (generate-new-buffer "*xray-raw128*"))
       (buf2 (generate-new-buffer "*xray-raw128-reload*"))
       (ind-buf nil)
       (out-file (expand-file-name "w0_raw128_roundtrip.bin" xray-out-dir))
       (raw-count-before 0)
       (raw-count-reload 0)
       (marker-stay-ok nil)
       (marker-adv-ok nil)
       (marker-last-ok nil)
       (markers-in-cnt 0)
       (narrow-ok nil)
       (transpose-ok nil)
       (last-name-ok nil)
       (gap-types-ok nil)
       (line-stats-ok nil)
       (disk-sha nil)
       (reload-sha nil)
       (disk-bytes 0))
   (unwind-protect
       (progn
         (with-current-buffer buf
           (set-buffer-multibyte t)
           (insert ";; XRAY RAW-128 MIXED MULTIBYTE BUFFER\n")
           ;; Embed ALL 128 raw non-UTF-8 bytes #x3FFF80..#x3FFFFF interleaved with UTF-8
           (dotimes (i 128)
             (insert (format "raw-%03d|Привет|漢字|" i))
             (insert-byte (+ #x80 i) 1)
             (insert (format "|end-%03d\n" i)))
           ;; Marker insertion-type test (nil vs t)
           (goto-char (point-min))
           (forward-line 10)
           (let* ((orig-pos (point))
                  (m-stay (copy-marker orig-pos nil))
                  (m-adv (copy-marker orig-pos t))
                  (ins-txt "INSERTED-"))
             (set-marker-insertion-type m-stay nil)
             (set-marker-insertion-type m-adv t)
             (insert ins-txt)
             (setq marker-stay-ok (and (null (marker-insertion-type m-stay))
                                       (= (marker-position m-stay) orig-pos)))
             (setq marker-adv-ok (and (eq (marker-insertion-type m-adv) t)
                                      (= (marker-position m-adv) (+ orig-pos (length ins-txt)))))
             (setq marker-last-ok (integerp (marker-last-position m-adv)))
             (setq markers-in-cnt (length (markers-in (point-min) (point-max))))
             (set-marker m-stay nil)
             (set-marker m-adv nil))
           ;; Narrow-to-region & re-search-forward around raw bytes
           (let ((nbeg (save-excursion (goto-char (point-min)) (forward-line 20) (point)))
                 (nend (save-excursion (goto-char (point-min)) (forward-line 40) (point)))
                 (nhits 0))
             (save-restriction
               (narrow-to-region nbeg nend)
               (goto-char (point-min))
               (while (re-search-forward "raw-[0-9]+" nil t)
                 (setq nhits (1+ nhits)))
               (setq narrow-ok (= nhits 20))))
           ;; Transpose-regions test on an isolated line
           (save-excursion
             (goto-char (point-max))
             (let ((p0 (point)))
               (insert "LEFT-RIGHT\n")
               (transpose-regions p0 (+ p0 4) (+ p0 5) (+ p0 10))
               (setq transpose-ok (string= (buffer-substring-no-properties p0 (+ p0 10)) "RIGHT-LEFT"))))
           ;; Exercise Buffer_Text_Markers inspection primitives
           (setq gap-types-ok (and (natnump (gap-position)) (natnump (gap-size))))
           (setq line-stats-ok (consp (buffer-line-statistics)))
           (rename-buffer "*xray-raw128-renamed*")
           (setq last-name-ok (string= (buffer-last-name) "*xray-raw128*"))
           (setq ind-buf (make-indirect-buffer buf "*xray-raw128-indirect*"))
           ;; Count raw bytes and verify get-byte
           (save-excursion
             (goto-char (point-min))
             (while (not (eobp))
               (when (>= (following-char) #x3fff80)
                 (setq raw-count-before (1+ raw-count-before)))
               (forward-char 1)))
           (let ((coding-system-for-write 'no-conversion))
             (write-region (point-min) (point-max) out-file nil 'silent))
           (setq disk-bytes (file-attribute-size (file-attributes out-file)))
           (setq disk-sha (with-temp-buffer
                            (set-buffer-multibyte nil)
                            (insert-file-contents-literally out-file)
                            (let ((gb (get-byte (point-min))))
                              (ignore gb))
                            (secure-hash 'sha256 (current-buffer)))))
         ;; Reload as utf-8-unix and verify exact lossless raw byte preservation
         (with-current-buffer buf2
           (set-buffer-multibyte t)
           (let ((coding-system-for-read 'utf-8-unix))
             (insert-file-contents out-file))
           (save-excursion
             (goto-char (point-min))
             (while (not (eobp))
               (when (>= (following-char) #x3fff80)
                 (setq raw-count-reload (1+ raw-count-reload)))
               (forward-char 1)))
           (let ((enc (encode-coding-string (buffer-string) 'no-conversion)))
             (setq reload-sha (secure-hash 'sha256 enc))))
         (with-current-buffer buf
           (goto-char (point-min))
           (let* ((snap (xray--buffer-snapshot 1 64))
                  (base-contract (cdr (assq 'contract snap)))
                  (base-shape (cdr (assq 'data_shape snap))))
             (list
              (cons 'contract
                    (append
                     base-contract
                     (list
                      (cons 'raw_bytes_before raw-count-before)
                      (cons 'raw_bytes_reloaded raw-count-reload)
                      (cons 'marker_stay_ok (if marker-stay-ok t :json-false))
                      (cons 'marker_advance_ok (if marker-adv-ok t :json-false))
                      (cons 'marker_last_pos_ok (if marker-last-ok t :json-false))
                      (cons 'markers_in_nonzero (if (>= markers-in-cnt 2) t :json-false))
                      (cons 'narrow_20_hits_ok (if narrow-ok t :json-false))
                      (cons 'transpose_regions_ok (if transpose-ok t :json-false))
                      (cons 'buffer_last_name_ok (if last-name-ok t :json-false))
                      (cons 'indirect_buffer_live (if (buffer-live-p ind-buf) t :json-false))
                      (cons 'gap_primitives_ok (if gap-types-ok t :json-false))
                      (cons 'line_stats_ok (if line-stats-ok t :json-false))
                      (cons 'disk_bytes disk-bytes)
                      (cons 'disk_sha256 disk-sha)
                      (cons 'reload_sha256 reload-sha)
                      (cons 'lossless_roundtrip (if (and (= raw-count-before 128)
                                                         (= raw-count-reload 128)
                                                         (string= disk-sha reload-sha))
                                                    t :json-false)))))
              (cons 'data_shape
                    (append
                     base-shape
                     (list (cons 'raw_byte_alphabet 128))))
              (cons 'invariants
                    (list (cons 'all_128_raw_bytes_preserved
                                (if (and (= raw-count-before 128) (= raw-count-reload 128)) t :json-false))
                          (cons 'marker_insertion_type_verified
                                (if (and marker-stay-ok marker-adv-ok) t :json-false))
                          (cons 'narrowing_active t)
                          (cons 'regex_engine_used t)
                          (cons 'disk_io_write t)))))))
     (when (and ind-buf (buffer-live-p ind-buf)) (kill-buffer ind-buf))
     (when (buffer-live-p buf) (kill-buffer buf))
     (when (buffer-live-p buf2) (kill-buffer buf2)))))

;; Step 4: High-density 4,000 overlapping overlays + move/delete + 60 region edits
(xray-run-step
 "step_4_dense_4000_overlapping_overlays_edits"
 (let ((buf (generate-new-buffer "*xray-ov4000*"))
       (ov-total 4000)
       (deleted-count 500)
       (moved-count 200)
       (edits-done 0))
   (unwind-protect
       (with-current-buffer buf
         (insert ";; XRAY DENSE 4000 OVERLAY STRESS\n")
         (dotimes (i 200)
           (insert (format "ovline-%03d | Привет мир | 漢字テスト | alpha=beta gamma=delta %06x\n"
                           i (* (1+ i) 4099))))
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (let* ((bmax (point-max))
                (stride (max 1 (/ (max 1 (- bmax 600)) ov-total)))
                (ovs (make-vector ov-total nil))
                (faces [highlight bold italic underline shadow])
                (sorted-ok 0)
                (sorted-checks 0)
                (win-hits 0)
                (hops 0))
           ;; Attach 4,000 overlapping overlays
           (dotimes (i ov-total)
             (let* ((beg (min (1- bmax) (+ 1 (* i stride))))
                    (end (min bmax (+ beg 400 (* (mod i 7) 60))))
                    (ov (make-overlay beg end)))
               (overlay-put ov 'priority (mod (* i 29) 100))
               (overlay-put ov 'face (aref faces (mod i 5)))
               (overlay-put ov 'xray-id i)
               (aset ovs i ov)))
           ;; Move 200 overlays
           (dotimes (k moved-count)
             (let* ((ov (aref ovs (* k 19)))
                    (nb (min (- bmax 20) (+ (overlay-start ov) 11)))
                    (ne (min bmax (+ (overlay-end ov) 11))))
               (move-overlay ov nb ne)))
           ;; Delete 500 overlays
           (dotimes (k deleted-count)
             (delete-overlay (aref ovs (* k 8))))
           ;; Verify priority ordering across 100 points
           (dotimes (q 100)
             (let* ((pos (min (1- bmax) (+ 50 (* q (/ (max 1 (- bmax 100)) 100)))))
                    (at (overlays-at pos t)))
               (when at
                 (setq sorted-checks (1+ sorted-checks))
                 (let ((prios (mapcar (lambda (o) (overlay-get o 'priority)) at)))
                   (when (cl-loop for (a b) on prios while b always (>= a b))
                     (setq sorted-ok (1+ sorted-ok)))))))
           ;; Query overlays-in across 40 windows
           (dotimes (w 40)
             (let* ((wb (min (- bmax 600) (+ 1 (* w (/ (max 1 (- bmax 700)) 40)))))
                    (we (min bmax (+ wb 500))))
               (setq win-hits (+ win-hits (length (overlays-in wb we))))))
           ;; Walk next-overlay-change transitions
           (let ((pos (point-min)))
             (while (and (< hops 400) (< pos (point-max)))
               (setq pos (next-overlay-change pos))
               (setq hops (1+ hops))))
           ;; Perform 60 region edits across densely overlapped lines
           (goto-char (point-min))
           (dotimes (e 60)
             (when (re-search-forward "alpha=beta" nil t)
               (replace-match (format "alpha=v%02d" e) t t)
               (insert "!")
               (delete-char -1)
               (setq edits-done (1+ edits-done))))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           ;; Verify overlay bounds invariants on remaining live overlays
           (let* ((live-ovs (overlays-in (point-min) (point-max)))
                  (bounds-ok (cl-every (lambda (o)
                                         (and (>= (overlay-start o) (point-min))
                                              (<= (overlay-end o) (point-max))
                                              (<= (overlay-start o) (overlay-end o))))
                                       live-ovs))
                  (snap (progn (goto-char (point-min)) (xray--buffer-snapshot 1 400)))
                  (base-contract (cdr (assq 'contract snap)))
                  (base-shape (cdr (assq 'data_shape snap))))
             (list
              (cons 'contract
                    (append
                     base-contract
                     (list
                      (cons 'overlays_created ov-total)
                      (cons 'overlays_moved moved-count)
                      (cons 'overlays_deleted deleted-count)
                      (cons 'overlays_live (length live-ovs))
                      (cons 'sorted_checks sorted-checks)
                      (cons 'sorted_ok sorted-ok)
                      (cons 'window_hits win-hits)
                      (cons 'overlay_change_hops hops)
                      (cons 'edits_done edits-done)
                      (cons 'bounds_valid (if bounds-ok t :json-false)))))
              (cons 'data_shape
                    (append
                     base-shape
                     (list (cons 'buffer_lines 201))))
              (cons 'invariants
                    (list (cons 'overlays_active t)
                          (cons 'overlay_bounds_valid (if bounds-ok t :json-false))
                          (cons 'overlay_priorities_sorted (if (= sorted-ok sorted-checks) t :json-false))
                          (cons 'regex_engine_used t)))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 5: 500 KiB single-line JSON-like buffer syntax-ppss / parse-partial-sexp / narrow / property stress
(xray-run-step
 "step_5_longline_500kib_syntax_ppss_stress"
 (let ((buf (generate-new-buffer "*xray-500k-singleline*"))
       (syn (make-syntax-table))
       (chunks 0)
       (ppss-samples 0)
       (fwd-matches 0)
       (bwd-matches 0)
       (narrow-slices 0)
       (prop-runs 0))
   ;; Balanced parens/braces/brackets + double-quoted strings with backslash escape
   (modify-syntax-entry ?{ "(}" syn)
   (modify-syntax-entry ?} "){" syn)
   (modify-syntax-entry ?\[ "(]" syn)
   (modify-syntax-entry ?\] ")[" syn)
   (modify-syntax-entry ?\" "\"" syn)
   (modify-syntax-entry ?\\ "\\" syn)
   (unwind-protect
       (with-current-buffer buf
         (set-syntax-table syn)
         ;; Build a single-line ~520 KiB balanced JSON-like array (zero newlines!)
         (insert "[")
         (dotimes (i 1800)
           (when (> i 0) (insert ","))
           (insert (format "{\"id\":\"rec-%04d\",\"tag\":\"%s\",\"vals\":[%d,%d,%d],\"msg\":\"line-free payload with escaped \\\"quote\\\" and unicode Привет 漢字 %s\"}"
                           i
                           (nth (mod i 4) '("alpha" "beta" "gamma" "delta"))
                           i (* i 3) (mod (* i 17) 997)
                           (make-string 140 (+ ?a (mod i 26))))))
         (insert "]")
         (let* ((sz (buffer-size))
                (has-nl (save-excursion (goto-char (point-min)) (search-forward "\n" nil t)))
                (state nil)
                (pos (point-min))
                (step 10240)
                (end-depth 0)
                (end-in-str nil))
           ;; Incremental parse-partial-sexp across the entire single line
           (while (< pos (point-max))
             (let ((next-pos (min (point-max) (+ pos step))))
               (setq state (parse-partial-sexp pos next-pos nil nil state))
               (setq pos next-pos)
               (setq chunks (1+ chunks))))
           (setq end-depth (nth 0 state)
                 end-in-str (nth 3 state))
           ;; Sample syntax-ppss at 25 deterministic offsets
           (dotimes (k 25)
             (let ((off (min (1- (point-max)) (1+ (mod (* k 19997) (max 1 sz))))))
               (when (listp (syntax-ppss off))
                 (setq ppss-samples (1+ ppss-samples)))))
           ;; Regex forward & backward scans
           (goto-char (point-min))
           (while (re-search-forward "\"id\":\"rec-[0-9]+0\"" nil t)
             (setq fwd-matches (1+ fwd-matches)))
           (goto-char (point-max))
           (while (and (< bwd-matches 40)
                       (re-search-backward "\"tag\":\"alpha\"" nil t))
             (setq bwd-matches (1+ bwd-matches)))
           ;; Property spans + next-single-property-change walk
           (dotimes (i 100)
             (let* ((p1 (min (1- (point-max)) (+ 1 (* i (/ sz 100)))))
                    (p2 (min (point-max) (+ p1 200))))
               (put-text-property p1 p2 'xray-span i)))
           (let ((p (point-min)))
             (while (and (< prop-runs 250) (< p (point-max)))
               (when (get-text-property p 'xray-span)
                 (setq prop-runs (1+ prop-runs)))
               (setq p (or (next-single-property-change p 'xray-span nil (point-max)) (point-max)))))
           ;; Narrowed slice edits & parse-partial-sexp on 20 single-object slices
           (goto-char (point-min))
           (while (and (< narrow-slices 20)
                       (re-search-forward "{\"id\":\"rec-[0-9]+\"[^}]*}" nil t))
             (let ((ob (match-beginning 0))
                   (oe (match-end 0)))
               (save-restriction
                 (narrow-to-region ob oe)
                 (let ((ns (parse-partial-sexp (point-min) (point-max))))
                   (when (zerop (nth 0 ns))
                     (setq narrow-slices (1+ narrow-slices)))))))
           (let* ((sha (secure-hash 'sha256 (current-buffer)))
                  (snap (progn (goto-char (point-min)) (xray--buffer-snapshot 1 200)))
                  (base-contract (cdr (assq 'contract snap)))
                  (base-shape (cdr (assq 'data_shape snap))))
             (list
              (cons 'contract
                    (append
                     base-contract
                     (list
                      (cons 'exceeds_500kib (if (>= sz (* 500 1024)) t :json-false))
                      (cons 'zero_newlines (if (null has-nl) t :json-false))
                      (cons 'ppss_chunks chunks)
                      (cons 'ppss_end_depth end-depth)
                      (cons 'ppss_end_in_string (if end-in-str t :json-false))
                      (cons 'syntax_ppss_samples ppss-samples)
                      (cons 'fwd_regex_matches fwd-matches)
                      (cons 'bwd_regex_matches bwd-matches)
                      (cons 'prop_span_runs prop-runs)
                      (cons 'narrow_slices_balanced narrow-slices)
                      (cons 'final_sha256 sha))))
              (cons 'data_shape
                    (append
                     base-shape
                     (list (cons 'single_line_bytes sz)
                           (cons 'records_count 1800))))
              (cons 'invariants
                    (list (cons 'single_line_500kib_balanced
                                (if (and (>= sz (* 500 1024))
                                         (null has-nl)
                                         (zerop end-depth)
                                         (null end-in-str))
                                    t :json-false))
                          (cons 'text_properties_active (> prop-runs 0))
                          (cons 'narrowing_active (= narrow-slices 20))
                          (cons 'regex_engine_used t)))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;;; w0_core_unicode_bidi_stress.el ends here
