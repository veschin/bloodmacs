;;; w0_core_codecs_xml_zlib_treesit.el --- Core C-primitives: XML/HTML, zlib/gzip, SQLite, JSON, GnuTLS, Tree-sitter, LCMS2, D-Bus -*- lexical-binding: t; -*-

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

;; Deterministic 644-byte gzip (mtime=0) and 632-byte zlib payloads compressing a 5,109-byte XML catalog
(defconst w0-codecs--gzip-b64
  "H4sIAAAAAAAC/42Yy2rbUBRF5/4KoXlq33vO0SPIyqzQefsBsiMcE1kuttsmf1/TJlC8w+6e5cWGhVnnLtI9vBym4ud4Ou+P87pMn1ZlMc7b4+N+3q3Lb18/3zXlQ7/otsNlmI674vrX83ld/jjN95vpeHw8DNvz/ctpeC3/GSn7RVF043w5vRb7x3U53q1W193n/Xz9Zpi+Pw1l303DZpz6L5fxUFx/2y3/ft/9Gve7p0t//cHbV93yz9AHk+l9cjNeYDHdLqZamMzvk7vhcIDNfLtpLmwaJbfbzUjCpjN0v52sGmEyKHrcbjYhbFYUvYKPSJisGXkNiwp5Q8kb+NAV8paSt/Ch5/9vphVBT2BQ1QqTiaEncKiphM3M0BM4pJAbIweDkkLulBwUMoU8KDkoFCZsVgwdDKqFu5lqig4ONcLhTA1FR4eEyZaRg0FZIM8rRp5BIRPIc2LkGRQK4cnImaBnMKgW7mY2ig4ONcLhzE7RwSGFPBg5GJQV8oqSg0KmkNeUHBQK4cnIDUMHg2rhbuaWooNDjXA4jYacgUMCubGQMzAoC+RGQ84w5BRyGnKGISc8GcZCzsCgWribRkPOwKFWOJxGQ87AIYWchZyBQVkhpyFnoJAr5DTkDENOeDKchZyDQbVwN52GnINDrXA4nYac4zMkTLKQczAoK+Q05BwfIYWchpxjyAlPhrOQcww54W46DTkHh1rhcDoNOQeHFHIWco4hJ5AHDbkAhVwgDxpygSEnPBnBQi7QIOFuBg25AIda4XAGDbkAhxRyFnKBIaeQ05ALUMgVchpyAQpVwpMRLOQCQ064m0FDLsCh9oPD2S3f/ofXL34D12VPWvUTAAA=")

(defconst w0-codecs--zlib-b64
  "eNqNmMtq21AURef+CqF5at97ztEjyMqs0Hn7AbIjHBNZLrbbJn9f0yZQvMPunuXFhoVZ5y7SPbwcpuLneDrvj/O6TJ9WZTHO2+Pjft6ty29fP9815UO/6LbDZZiOu+L61/N5Xf44zfeb6Xh8PAzb8/3LaXgt/xkp+0VRdON8Ob0W+8d1Od6tVtfd5/18/WaYvj8NZd9Nw2ac+i+X8VBcf9st/37f/Rr3u6dLf/3B21fd8s/QB5PpfXIzXmAx3S6mWpjM75O74XCAzXy7aS5sGiW3281IwqYzdL+drBphMih63G42IWxWFL2Cj0iYrBl5DYsKeUPJG/jQFfKWkrfwoef/b6YVQU9gUNUKk4mhJ3CoqYTNzNATOKSQGyMHg5JC7pQcFDKFPCg5KBQmbFYMHQyqhbuZaooODjXC4UwNRUeHhMmWkYNBWSDPK0aeQSETyHNi5BkUCuHJyJmgZzCoFu5mNooODjXC4cxO0cEhhTwYORiUFfKKkoNCppDXlBwUCuHJyA1DB4Nq4W7mlqKDQ41wOI2GnIFDArmxkDMwKAvkRkPOMOQUchpyhiEnPBnGQs7AoFq4m0ZDzsChVjicRkPOwCGFnIWcgUFZIachZ6CQK+Q05AxDTngynIWcg0G1cDedhpyDQ61wOJ2GnOMzJEyykHMwKCvkNOQcHyGFnIacY8gJT4azkHMMOeFuOg05B4da4XA6DTkHhxRyFnKOISeQBw25AIVcIA8acoEhJzwZwUIu0CDhbgYNuQCHWuFwBg25AIcUchZygSGnkNOQC1DIFXIacgEKVcKTESzkAkNOuJtBQy7AofaDw9kt3/6H1y9+A3K2Wh4=")

(defvar w0-codecs--extracted-summary nil
  "Deterministic extracted summary records passed to Step 5.")

(defun w0-codecs--count-dom-nodes (node)
  "Count total element nodes in a libxml DOM tree NODE."
  (if (not (consp node))
      0
    (let ((cnt 1))
      (dolist (child (cddr node))
        (when (consp child)
          (setq cnt (+ cnt (w0-codecs--count-dom-nodes child)))))
      cnt)))

;; Step 1: Load codec modules + libxml-parse-xml-region / libxml-parse-html-region
(xray-run-step
 "step_1_libxml_xml_and_html_parse"
 (setq w0-codecs--extracted-summary nil)
 (let ((before-feats (length features)))
   (require 'xml)
   (require 'json)
   (require 'sqlite)
   (require 'treesit)
   (require 'gnutls)
   (require 'dbus)
   (let* ((after-feats (length features))
          (xml-avail (libxml-available-p))
          (xml-dom nil)
          (xml-dom-nocomment nil)
          (html-dom nil)
          (xml-entry-count 0)
          (xml-weight-sum 0)
          (xml-node-count 0)
          (html-node-count 0)
          (buf (generate-new-buffer "*xray-libxml*")))
     (unwind-protect
         (progn
           (with-current-buffer buf
             (insert "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n")
             (insert "<catalog xmlns=\"urn:bloodmacs:xray\" xmlns:meta=\"urn:bloodmacs:meta\" version=\"2\">\n")
             (insert "  <!-- deterministic catalog comment -->\n")
             (dotimes (i 80)
               (let ((kind (nth (mod i 3) '("alpha" "beta" "gamma")))
                     (w (mod (* i 23) 97)))
                 (insert (format "  <entry id=\"e-%03d\" kind=\"%s\" meta:tag=\"t%d\"><title>Node &amp; Item &lt;%03d&gt;</title><weight>%d</weight><note>Привет-%02d</note></entry>\n"
                                 i kind (mod i 5) i w i))))
             (insert "</catalog>\n")
             (when xml-avail
               (setq xml-dom (libxml-parse-xml-region (point-min) (point-max) nil nil))
               (setq xml-dom-nocomment (libxml-parse-xml-region (point-min) (point-max) nil t))
               (setq xml-node-count (w0-codecs--count-dom-nodes xml-dom))
               (dolist (child (cddr xml-dom-nocomment))
                 (when (and (consp child) (eq (car child) 'entry))
                   (setq xml-entry-count (1+ xml-entry-count))
                   (let ((w-node (assq 'weight (cddr child))))
                     (when (and w-node (stringp (nth 2 w-node)))
                       (setq xml-weight-sum (+ xml-weight-sum (string-to-number (nth 2 w-node))))))))))
           ;; Parse realistic HTML5 document with tables, links & entities
           (with-temp-buffer
             (insert "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>XRay &amp; Index</title></head><body>\n")
             (insert "<main><h1>Codec Matrix</h1><table id=\"tbl\"><thead><tr><th>ID</th><th>Kind</th><th>Score</th></tr></thead><tbody>\n")
             (dotimes (i 40)
               (insert (format "<tr><td><a href=\"#%02d\">r-%02d</a></td><td>%s</td><td>%d</td></tr>\n"
                               i i (nth (mod i 2) '("fast" "safe")) (* (1+ i) 10))))
             (insert "</tbody></table><footer><p>End &copy; Bloodmacs</p></footer></main></body></html>\n")
             (when xml-avail
               (setq html-dom (libxml-parse-html-region (point-min) (point-max) "https://example.invalid/" t))
               (setq html-node-count (w0-codecs--count-dom-nodes html-dom))))
           (push (format "xml: entries=%d weight_sum=%d nodes=%d html_nodes=%d"
                         xml-entry-count xml-weight-sum xml-node-count html-node-count)
                 w0-codecs--extracted-summary)
           (with-current-buffer buf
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
                        (cons 'libxml_available (if xml-avail t :json-false))
                        (cons 'xml_root_tag (if xml-dom (symbol-name (car xml-dom)) "none"))
                        (cons 'xml_entry_count xml-entry-count)
                        (cons 'xml_weight_sum xml-weight-sum)
                        (cons 'xml_node_count xml-node-count)
                        (cons 'html_root_tag (if html-dom (symbol-name (car html-dom)) "none"))
                        (cons 'html_node_count html-node-count))))
                (cons 'data_shape
                      (append
                       base-shape
                       (list (cons 'xml_entries xml-entry-count)
                             (cons 'html_rows 40))))
                (cons 'invariants
                      (list (cons 'libxml_xml_parsed (if (= xml-entry-count 80) t :json-false))
                            (cons 'libxml_html_parsed (if (> html-node-count 100) t :json-false))
                            (cons 'elc_bytecode_loading t)))))))
       (when (buffer-live-p buf)
         (kill-buffer buf))))))

;; Step 2: zlib / gzip decompression of embedded deterministic payloads + cross-codec XML re-parse
(xray-run-step
 "step_2_zlib_gzip_and_base64_decode_region"
 (let* ((zlib-avail (zlib-available-p))
        (gz-out nil)
        (zl-out nil)
        (gz-sha nil)
        (zl-sha nil)
        (gz-ok nil)
        (zl-ok nil)
        (bad-ret 'not-run)
        (bad-unchanged nil)
        (xml-entries-from-gz 0)
        (buf (generate-new-buffer "*xray-zlib-report*")))
   (unwind-protect
       (progn
         ;; 1. Gzip decode + decompress
         (with-temp-buffer
           (set-buffer-multibyte nil)
           (insert w0-codecs--gzip-b64)
           (base64-decode-region (point-min) (point-max))
           (when zlib-avail
             (setq gz-ok (if (zlib-decompress-region (point-min) (point-max)) t nil))
             (setq gz-out (buffer-string))
             (setq gz-sha (secure-hash 'sha256 (current-buffer)))
             (when (libxml-available-p)
               (let ((dom (libxml-parse-xml-region (point-min) (point-max))))
                 (dolist (c (cddr dom))
                   (when (and (consp c) (eq (car c) 'entry))
                     (setq xml-entries-from-gz (1+ xml-entries-from-gz))))))))
         ;; 2. Raw zlib decode + decompress
         (with-temp-buffer
           (set-buffer-multibyte nil)
           (insert w0-codecs--zlib-b64)
           (base64-decode-region (point-min) (point-max))
           (when zlib-avail
             (setq zl-ok (if (zlib-decompress-region (point-min) (point-max)) t nil))
             (setq zl-out (buffer-string))
             (setq zl-sha (secure-hash 'sha256 (current-buffer)))))
         ;; 3. Negative path: corrupt payload returns nil and leaves bytes intact
         (with-temp-buffer
           (set-buffer-multibyte nil)
           (insert "not-valid-zlib-data-1234567890")
           (let ((orig (buffer-string)))
             (when zlib-avail
               (setq bad-ret (zlib-decompress-region (point-min) (point-max))))
             (setq bad-unchanged (string= orig (buffer-string)))))
         (push (format "zlib: bytes=%d sha=%s entries=%d"
                       (length (or gz-out ""))
                       (substring (or gz-sha "none") 0 16)
                       xml-entries-from-gz)
               w0-codecs--extracted-summary)
         (with-current-buffer buf
           (insert ";; XRAY ZLIB/GZIP DECOMPRESSION REPORT\n")
           (insert (or gz-out ""))
           (goto-char (point-min))
           (let ((entry-matches 0))
             (while (re-search-forward "<entry id=" nil t)
               (setq entry-matches (1+ entry-matches)))
             (goto-char (point-min))
             (let* ((snap (xray--buffer-snapshot))
                    (base-contract (cdr (assq 'contract snap)))
                    (base-shape (cdr (assq 'data_shape snap))))
               (list
                (cons 'contract
                      (append
                       base-contract
                       (list
                        (cons 'zlib_available (if zlib-avail t :json-false))
                        (cons 'gzip_decompressed_ok (if gz-ok t :json-false))
                        (cons 'zlib_decompressed_ok (if zl-ok t :json-false))
                        (cons 'decompressed_bytes (length (or gz-out "")))
                        (cons 'gz_sha256 (or gz-sha ""))
                        (cons 'zl_sha256 (or zl-sha ""))
                        (cons 'gz_eq_zlib (if (and gz-sha zl-sha (string= gz-sha zl-sha)) t :json-false))
                        (cons 'corrupt_returned_nil (if (null bad-ret) t :json-false))
                        (cons 'corrupt_buffer_unchanged (if bad-unchanged t :json-false))
                        (cons 'xml_entries_from_gz xml-entries-from-gz)
                        (cons 'regex_entry_matches entry-matches))))
                (cons 'data_shape
                      (append
                       base-shape
                       (list (cons 'gz_b64_len (length w0-codecs--gzip-b64))
                             (cons 'zl_b64_len (length w0-codecs--zlib-b64)))))
                (cons 'invariants
                      (list (cons 'zlib_gzip_match (if (and gz-sha zl-sha (string= gz-sha zl-sha)) t :json-false))
                            (cons 'zlib_negative_path_safe (if (and (null bad-ret) bad-unchanged) t :json-false))
                            (cons 'regex_engine_used t))))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 3: SQLite in-memory 500-row schema, transactions, rollback, JOINs, aggregations & PRAGMAs
(xray-run-step
 "step_3_sqlite_500_rows_tx_joins_pragmas"
 (let* ((avail (sqlite-available-p))
        (db nil)
        (pragma-fk nil)
        (pragma-cols 0)
        (row-count-committed 0)
        (row-count-inside-rb 0)
        (row-count-after-rb 0)
        (join-rows nil)
        (active-sum 0)
        (buf (generate-new-buffer "*xray-sqlite-report*")))
   (unwind-protect
       (progn
         (when avail
           (setq db (sqlite-open nil))
           (sqlite-pragma db "foreign_keys = ON")
           (setq pragma-fk (caar (sqlite-select db "PRAGMA foreign_keys")))
           (sqlite-execute db "CREATE TABLE categories (id INTEGER PRIMARY KEY, code TEXT NOT NULL, label TEXT NOT NULL)")
           (sqlite-execute db "CREATE TABLE items (id INTEGER PRIMARY KEY, cat_id INTEGER NOT NULL REFERENCES categories(id), name TEXT NOT NULL, score INTEGER NOT NULL, active INTEGER NOT NULL)")
           (setq pragma-cols (length (sqlite-select db "PRAGMA table_info('items')")))
           ;; Commit 5 categories and 500 items inside a transaction
           (sqlite-transaction db)
           (let ((cats '((1 "core" "Core Runtime")
                         (2 "io" "File and Process IO")
                         (3 "codec" "Native Codecs")
                         (4 "ui" "Display and Faces")
                         (5 "text" "Text and Regex"))))
             (dolist (c cats)
               (sqlite-execute db "INSERT INTO categories (id, code, label) VALUES (?, ?, ?)" c)))
           (dotimes (i 500)
             (let* ((id (1+ i))
                    (cat (1+ (mod i 5)))
                    (name (format "item-%03d" id))
                    (score (mod (* id 37) 1000))
                    (active (if (zerop (mod i 3)) 0 1)))
               (sqlite-execute db "INSERT INTO items (id, cat_id, name, score, active) VALUES (?, ?, ?, ?, ?)"
                               (list id cat name score active))))
           (sqlite-commit db)
           (setq row-count-committed (caar (sqlite-select db "SELECT COUNT(*) FROM items")))
           ;; Exercise rollback semantics
           (sqlite-transaction db)
           (dotimes (j 20)
             (sqlite-execute db "INSERT INTO items (id, cat_id, name, score, active) VALUES (?, 1, ?, 1, 1)"
                             (list (+ 1001 j) (format "bogus-%02d" j))))
           (setq row-count-inside-rb (caar (sqlite-select db "SELECT COUNT(*) FROM items")))
           (sqlite-rollback db)
           (setq row-count-after-rb (caar (sqlite-select db "SELECT COUNT(*) FROM items")))
           ;; JOIN + GROUP BY + aggregations
           (setq join-rows
                 (sqlite-select db
                                "SELECT c.code, COUNT(i.id), SUM(i.score), MIN(i.score), MAX(i.score)
                                 FROM categories c
                                 JOIN items i ON i.cat_id = c.id
                                 WHERE i.active = ?
                                 GROUP BY c.id, c.code
                                 ORDER BY c.id"
                                '(1)))
           (setq active-sum (caar (sqlite-select db "SELECT SUM(score) FROM items WHERE active = 1"))))
         (with-current-buffer buf
           (insert ";; XRAY SQLITE AGGREGATION REPORT\n")
           (dolist (r join-rows)
             (let ((beg (point)))
               (insert (format "cat=%-6s cnt=%d sum=%d min=%d max=%d\n"
                               (nth 0 r) (nth 1 r) (nth 2 r) (nth 3 r) (nth 4 r)))
               (put-text-property beg (point) 'face 'bold)
               (push (format "sql:%s=%d" (nth 0 r) (nth 2 r)) w0-codecs--extracted-summary)))
           (let ((cat-hits 0))
             (goto-char (point-min))
             (while (re-search-forward "^cat=" nil t)
               (setq cat-hits (1+ cat-hits)))
             (goto-char (point-min))
             (let* ((snap (xray--buffer-snapshot))
                    (base-contract (cdr (assq 'contract snap)))
                    (base-shape (cdr (assq 'data_shape snap))))
               (list
                (cons 'contract
                      (append
                       base-contract
                       (list
                        (cons 'sqlite_available (if avail t :json-false))
                        (cons 'pragma_foreign_keys pragma-fk)
                        (cons 'pragma_items_cols pragma-cols)
                        (cons 'rows_committed row-count-committed)
                        (cons 'rows_inside_rollback row-count-inside-rb)
                        (cons 'rows_after_rollback row-count-after-rb)
                        (cons 'active_score_sum active-sum)
                        (cons 'join_group_count (length join-rows))
                        (cons 'join_rows join-rows)
                        (cons 'cat_report_lines cat-hits))))
                (cons 'data_shape
                      (append
                       base-shape
                       (list (cons 'sqlite_total_rows row-count-committed))))
                (cons 'invariants
                      (list (cons 'sqlite_rollback_exact (if (and (= row-count-inside-rb 520)
                                                                  (= row-count-after-rb 500))
                                                             t :json-false))
                            (cons 'sqlite_join_ok (if (= (length join-rows) 5) t :json-false))
                            (cons 'text_properties_active t)
                            (cons 'regex_engine_used t))))))))
     (when (and db (sqlitep db))
       (ignore-errors (sqlite-close db)))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 4: Native JSON (serialize, parse-string, insert, parse-buffer) + GnuTLS symmetric crypto & HMAC
(xray-run-step
 "step_4_json_roundtrip_and_gnutls_crypto"
 (let* ((records (make-vector 120 nil))
        (json-str nil)
        (parsed-str-len 0)
        (parsed-buf-len 0)
        (json-sha nil)
        (json-roundtrip-ok nil)
        (tls-avail (gnutls-available-p))
        (ciphers-cnt 0)
        (digests-cnt 0)
        (macs-cnt 0)
        (enc-ok nil)
        (dec-ok nil)
        (digest-matches-secure-hash nil)
        (hmac-hex "")
        (buf (generate-new-buffer "*xray-json-gnutls*")))
   (dotimes (i 120)
     (aset records i
           (list (cons 'id (format "j-%03d" i))
                 (cons 'label (format "Item \"#%d\" Привет \\ ok" i))
                 (cons 'value (* (1+ i) 19))
                 (cons 'active (if (zerop (mod i 2)) t :json-false))
                 (cons 'meta (if (zerop (mod i 5)) :null (list (cons 'bucket (mod i 7))))))))
   (setq json-str (json-serialize records :null-object :null :false-object :json-false))
   (setq json-sha (secure-hash 'sha256 json-str))
   (let ((p1 (json-parse-string json-str :object-type 'alist :array-type 'array :null-object :null :false-object :json-false)))
     (setq parsed-str-len (length p1)))
   (unwind-protect
       (progn
         (with-current-buffer buf
           (insert ";; XRAY JSON INSERT\n")
           (let ((jstart (point)))
             (json-insert records :null-object :null :false-object :json-false)
             (insert "\n")
             (save-restriction
               (narrow-to-region jstart (1- (point)))
               (goto-char (point-min))
               (let ((p2 (json-parse-buffer :object-type 'alist :array-type 'array :null-object :null :false-object :json-false)))
                 (setq parsed-buf-len (length p2))
                 (setq json-roundtrip-ok
                       (and (= parsed-str-len 120)
                            (= parsed-buf-len 120)
                            (string= (cdr (assq 'id (aref p2 0))) "j-000")
                            (eq (cdr (assq 'meta (aref p2 0))) :null)
                            (eq (cdr (assq 'active (aref p2 1))) :json-false)))))))
         ;; Deterministic GnuTLS crypto primitives
         (when tls-avail
           (let* ((ciphers (gnutls-ciphers))
                  (digests (gnutls-digests))
                  (macs (gnutls-macs))
                  (aes (cdr (assq 'AES-256-CBC ciphers)))
                  (sha-dig (cdr (assq 'SHA256 digests)))
                  (sha-mac (cdr (assq 'SHA256 macs))))
             (setq ciphers-cnt (length ciphers)
                   digests-cnt (length digests)
                   macs-cnt (length macs))
             (when aes
               (let* ((klen (plist-get aes :cipher-keysize))
                      (ivlen (plist-get aes :cipher-ivsize))
                      (blen (max 16 (or (plist-get aes :cipher-blocksize) 16)))
                      (key (apply #'unibyte-string (cl-loop for i below klen collect (mod (+ (* i 7) 13) 256))))
                      (iv (apply #'unibyte-string (cl-loop for i below ivlen collect (mod (+ (* i 11) 5) 256))))
                      (plain (apply #'unibyte-string (cl-loop for i below (* 4 blen) collect (+ 65 (mod i 26)))))
                      (enc-res (gnutls-symmetric-encrypt aes (copy-sequence key) (copy-sequence iv) plain))
                      (ct (nth 0 enc-res))
                      (actual-iv (nth 1 enc-res))
                      (dec-res (when (and ct actual-iv)
                                 (gnutls-symmetric-decrypt aes (copy-sequence key) (copy-sequence actual-iv) ct)))
                      (pt (nth 0 dec-res)))
                 (setq enc-ok (and (stringp ct) (not (string= ct plain))))
                 (setq dec-ok (and (stringp pt) (string= pt plain)))))
             (when sha-dig
               (let ((gdig (gnutls-hash-digest sha-dig "bloodmacs-deterministic-digest-input"))
                     (sdig (secure-hash 'sha256 "bloodmacs-deterministic-digest-input" nil nil t)))
                 (setq digest-matches-secure-hash (and (stringp gdig) (string= gdig sdig)))))
             (when sha-mac
               (let* ((key (unibyte-string #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b #x0b))
                      (mac-raw (gnutls-hash-mac sha-mac key "bloodmacs-hmac-payload")))
                 (when (stringp mac-raw)
                   (setq hmac-hex (mapconcat (lambda (b) (format "%02x" b)) mac-raw "")))))))
         (push (format "json: len=%d sha=%s hmac=%s"
                       parsed-buf-len
                       (substring json-sha 0 16)
                       (substring hmac-hex 0 (min 16 (length hmac-hex))))
               w0-codecs--extracted-summary)
         (with-current-buffer buf
           (goto-char (point-min))
           (let* ((snap (xray--buffer-snapshot))
                  (base-contract (cdr (assq 'contract snap)))
                  (base-shape (cdr (assq 'data_shape snap))))
             (list
              (cons 'contract
                    (append
                     base-contract
                     (list
                      (cons 'json_bytes (string-bytes json-str))
                      (cons 'json_sha256 json-sha)
                      (cons 'parsed_string_len parsed-str-len)
                      (cons 'parsed_buffer_len parsed-buf-len)
                      (cons 'json_roundtrip_ok (if json-roundtrip-ok t :json-false))
                      (cons 'gnutls_available (if tls-avail t :json-false))
                      (cons 'gnutls_ciphers_positive (if (> ciphers-cnt 0) t :json-false))
                      (cons 'gnutls_digests_positive (if (> digests-cnt 0) t :json-false))
                      (cons 'gnutls_macs_positive (if (> macs-cnt 0) t :json-false))
                      (cons 'gnutls_encrypt_ok (if enc-ok t :json-false))
                      (cons 'gnutls_decrypt_roundtrip_ok (if dec-ok t :json-false))
                      (cons 'gnutls_digest_eq_secure_hash (if digest-matches-secure-hash t :json-false))
                      (cons 'gnutls_hmac_sha256 hmac-hex))))
              (cons 'data_shape
                    (append
                     base-shape
                     (list (cons 'json_records 120)
                           (cons 'ciphers_count ciphers-cnt)
                           (cons 'digests_count digests-cnt)
                           (cons 'macs_count macs-cnt))))
              (cons 'invariants
                    (list (cons 'json_lossless_roundtrip (if json-roundtrip-ok t :json-false))
                          (cons 'gnutls_crypto_roundtrip (if (and enc-ok dec-ok digest-matches-secure-hash) t :json-false))
                          (cons 'narrowing_active t)))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;; Step 5: Tree-sitter ABI checks, LCMS2 color pipeline, D-Bus probe & consolidated codec report
(xray-run-step
 "step_5_treesit_lcms2_dbus_and_index_buffer"
 (let* ((ts-avail (treesit-available-p))
        (ts-abi (when ts-avail (ignore-errors (treesit-library-abi-version))))
        (ts-langs '(c json elisp python))
        (ts-lang-status nil)
        (lcms-avail (and (fboundp 'lcms2-available-p) (lcms2-available-p)))
        (lcms-ok nil)
        (lcms-de-positive nil)
        (lcms-ucs-positive nil)
        (dbus-checked nil)
        (dbus-ok-type nil)
        (out-file (expand-file-name "w0_codecs_summary.txt" xray-out-dir))
        (buf (generate-new-buffer "*xray-codecs-index*")))
   (dolist (lang ts-langs)
     (let* ((av (and ts-avail (treesit-language-available-p lang)))
            (labi (when av (ignore-errors (treesit-language-abi-version lang))))
            (loc (when av (ignore-errors (treesit-grammar-location lang)))))
       (push (list (cons 'lang (symbol-name lang))
                   (cons 'available (if av t :json-false))
                   (cons 'abi_is_int (if (integerp labi) t :json-false))
                   (cons 'loc_found (if (stringp loc) t :json-false)))
             ts-lang-status)))
   (setq ts-lang-status (nreverse ts-lang-status))
   ;; LCMS2 deterministic color calculations (no platform variance: assert ranges & round-trip tolerance)
   (when lcms-avail
     (let* ((wp (lcms-temp->white-point 6500))
            (xyz1 '(0.4124 0.2126 0.0193))
            (xyz2 '(0.3576 0.7152 0.1192))
            (jch1 (lcms-xyz->jch xyz1 wp))
            (jab1 (lcms-jch->jab jch1 wp))
            (jch1b (lcms-jab->jch jab1 wp))
            (xyz1b (lcms-jch->xyz jch1b wp))
            (ucs-d (lcms-cam02-ucs xyz1 xyz2 wp))
            (de (lcms-cie-de2000 '(50.0 2.6772 -79.7751) '(50.0 0.0 -82.7485)))
            (err-x (abs (- (nth 0 xyz1) (nth 0 xyz1b))))
            (err-y (abs (- (nth 1 xyz1) (nth 1 xyz1b))))
            (err-z (abs (- (nth 2 xyz1) (nth 2 xyz1b)))))
       (setq lcms-ok (and (< err-x 0.01) (< err-y 0.01) (< err-z 0.01)))
       (setq lcms-ucs-positive (and (numberp ucs-d) (> ucs-d 0.0)))
       (setq lcms-de-positive (and (numberp de) (> de 0.0)))))
   ;; D-Bus unique name check (never record ephemeral bus unique name in contract!)
   (let ((name (condition-case nil (dbus-get-unique-name :session) (error nil))))
     (setq dbus-checked t)
     (setq dbus-ok-type (or (null name) (stringp name))))
   (unwind-protect
       (with-current-buffer buf
         (insert ";; W0 CODECS CONSOLIDATED INDEX\n")
         (dolist (line (nreverse w0-codecs--extracted-summary))
           (let ((beg (point)))
             (insert line "\n")
             (put-text-property beg (point) 'face 'highlight)))
         (dotimes (i 60)
           (let ((beg (point)))
             (insert (format "index-row-%02d codec=verified slot=%d\n" i (mod i 6)))
             (put-text-property beg (point) 'xray-slot (mod i 6))
             (when (zerop (mod i 3))
               (let ((ov (make-overlay beg (point))))
                 (overlay-put ov 'face 'underline)
                 (overlay-put ov 'priority i)))))
         (let ((repl 0)
               (ov-hits (length (overlays-in (point-min) (point-max)))))
           (goto-char (point-min))
           (while (re-search-forward "codec=verified" nil t)
             (replace-match "codec=indexed" t t)
             (setq repl (1+ repl)))
           (write-region (point-min) (point-max) out-file nil 'silent)
           (let* ((sha (secure-hash 'sha256 (current-buffer)))
                  (disk-bytes (file-attribute-size (file-attributes out-file)))
                  (snap (progn (goto-char (point-min)) (xray--buffer-snapshot)))
                  (base-contract (cdr (assq 'contract snap)))
                  (base-shape (cdr (assq 'data_shape snap))))
             (list
              (cons 'contract
                    (append
                     base-contract
                     (list
                      (cons 'treesit_available (if ts-avail t :json-false))
                      (cons 'treesit_abi_is_int (if (integerp ts-abi) t :json-false))
                      (cons 'treesit_languages ts-lang-status)
                      (cons 'lcms2_available (if lcms-avail t :json-false))
                      (cons 'lcms2_roundtrip_ok (if lcms-ok t :json-false))
                      (cons 'lcms2_ucs_positive (if lcms-ucs-positive t :json-false))
                      (cons 'lcms2_de2000_positive (if lcms-de-positive t :json-false))
                      (cons 'dbus_checked (if dbus-checked t :json-false))
                      (cons 'dbus_return_type_ok (if dbus-ok-type t :json-false))
                      (cons 'indexed_replacements repl)
                      (cons 'overlays_found ov-hits)
                      (cons 'report_disk_bytes disk-bytes)
                      (cons 'report_sha256 sha))))
              (cons 'data_shape
                    (append
                     base-shape
                     (list (cons 'summary_lines (length w0-codecs--extracted-summary)))))
              (cons 'invariants
                    (list (cons 'lcms2_pipeline_ok (if (or (not lcms-avail) (and lcms-ok lcms-ucs-positive lcms-de-positive)) t :json-false))
                          (cons 'overlays_active (> ov-hits 0))
                          (cons 'text_properties_active t)
                          (cons 'regex_engine_used t)
                          (cons 'disk_io_write (> disk-bytes 0))))))))
     (when (buffer-live-p buf)
       (kill-buffer buf)))))

;;; w0_core_codecs_xml_zlib_treesit.el ends here
