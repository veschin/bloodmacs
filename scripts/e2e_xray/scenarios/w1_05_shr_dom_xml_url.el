;;; w1_05_shr_dom_xml_url.el --- Real 5-step HTML/DOM/XML/URL parsing and shr rendering workflow -*- lexical-binding: t; -*-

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

(defvar w1-05--dom nil
  "Parsed HTML DOM shared between Step 2 and Step 3.")

(defvar w1-05--shr-buf nil
  "Rendered shr buffer shared between Step 3 and Step 5.")

(defvar w1-05--html-file (expand-file-name "w1_05_corpus_300.html" xray-out-dir))
(defvar w1-05--shr-file (expand-file-name "w1_05_shr_rendered.txt" xray-out-dir))
(defvar w1-05--xml-file (expand-file-name "w1_05_catalog_filtered.xml" xray-out-dir))
(defvar w1-05--audit-file (expand-file-name "w1_05_url_audit.xml" xray-out-dir))

(defun w1-05--generate-html-300 ()
  "Generate a deterministic 300-section HTML document with tables, links, lists, and nested tags."
  (let ((topics ["Runtime Dispatch" "Bytecode Compiler" "Gap Buffer" "Redisplay Engine"
                 "Garbage Collector" "Unicode Table" "Regex Engine" "Font Backend"
                 "Process Scheduler" "Network Socket"])
        (tiers ["core" "engine" "surface" "tooling"])
        (chunks nil))
    (push (concat
           "<!DOCTYPE html>\n"
           "<html lang=\"en\" dir=\"ltr\">\n"
           "<head>\n"
           "<title>Isotope 300-Section Subsystem Reference</title>\n"
           "<base href=\"https://docs.isotope.example/manual/v4/index.html\" />\n"
           "</head>\n"
           "<body>\n"
           "<h1 id=\"top\">Isotope 300-Section Subsystem Reference</h1>\n"
           "<p>Deterministic architecture specification with <b>nested markup</b>, "
           "<i>tables</i>, <code>primitives</code>, and <a href=\"overview.html#intro\" "
           "title=\"Architecture Overview\">overview links</a>.</p>\n")
          chunks)
    (dotimes (idx 300)
      (let* ((n (1+ idx))
             (topic (aref topics (mod idx (length topics))))
             (tier (aref tiers (mod idx (length tiers))))
             (rev (1+ (mod (* n 7) 19)))
             (next-sec (if (< n 300) (1+ n) 1)))
        (push (format "<section id=\"sec-%03d\" class=\"subsystem-section\" data-tier=\"%s\">\n" n tier)
              chunks)
        (push (format "<!-- section-%03d metadata -->\n" n) chunks)
        (push (format "<h2>Section %03d: <span class=\"topic\">%s</span></h2>\n" n topic) chunks)
        (push (format
               (concat "<p>Module <b>%s-%03d</b> handles <i>deterministic</i> state &amp; "
                       "<code>fn_%03d(arg &lt; %d)</code> under <mark>tier-%s</mark> "
                       "(<abbr title=\"Subsystem %03d specification\">SPEC-%03d</abbr>, "
                       "<s>legacy-%03d</s>, ver<sup>%d</sup><sub>%d</sub>). "
                       "Read <a href=\"topics/sec-%03d.html?mode=full&amp;rev=%d#details\" "
                       "title=\"Open section %03d\">Section %03d spec</a> and "
                       "<a href=\"https://api.isotope.example:8443/v1/nodes/n%03d?fmt=json#schema\" "
                       "title=\"API node %03d\">API endpoint %03d</a>.</p>\n")
               tier n n (+ 10 rev) tier n n n rev (mod n 5)
               n rev n n n n n)
              chunks)
        (push (concat
               "<ul>\n"
               (format "<li>Invariant A-%03d: check &quot;zero-leak&quot; boundary for <code>%s</code></li>\n" n tier)
               (format "<li>Invariant B-%03d: verify <a href=\"#sec-%03d\" title=\"Jump next\">next section %03d</a>\n"
                       n next-sec next-sec)
               "<ol type=\"a\" start=\"1\">\n"
               (format "<li>Sub-check <b>alpha-%03d</b> passes</li>\n" n)
               (format "<li>Sub-check <i>beta-%03d</i> passes</li>\n" n)
               "</ol>\n</li>\n</ul>\n")
              chunks)
        (when (= (mod n 5) 0)
          (push (concat
                 "<table>\n"
                 (format "<caption>Table %03d: %s Budget</caption>\n" (/ n 5) topic)
                 "<thead><tr><th>Metric</th><th>Budget</th><th>Reference</th></tr></thead>\n"
                 "<tbody>\n"
                 (format "<tr><td>Latency</td><td><b>%d us</b></td><td><a href=\"#sec-%03d\">Sec %03d</a></td></tr>\n"
                         (* 15 (1+ (mod n 7))) n n)
                 (format "<tr><td>Memory</td><td colspan=\"2\"><i>%d KiB</i> capped across tier %s</td></tr>\n"
                         (* 64 (1+ (mod n 11))) tier)
                 "</tbody>\n"
                 (format "<tfoot><tr><td colspan=\"3\">Verified table %03d</td></tr></tfoot>\n" (/ n 5))
                 "</table>\n")
                chunks))
        (push "</section>\n" chunks)))
    (push "</body>\n</html>\n" chunks)
    (apply #'concat (nreverse chunks))))

(defun w1-05--generate-xml-250 ()
  "Generate a deterministic 250-entry XML service catalog with comments and entities."
  (let ((tiers ["core" "edge"])
        (protos ["https" "http"])
        (chunks nil))
    (push "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<catalog version=\"4.0\">\n" chunks)
    (dotimes (idx 250)
      (let* ((n (1+ idx))
             (tier (aref tiers (mod idx 2)))
             (proto (aref protos (mod idx 2)))
             (port (+ 8000 (mod (* n 13) 900)))
             (latency (* 5 (1+ (mod n 17)))))
        (push (format "<!-- service-%03d record -->\n" n) chunks)
        (push (format "<service id=\"svc-%03d\" tier=\"%s\" active=\"true\">\n" n tier) chunks)
        (push (format "  <title>Service %03d &amp; Worker &lt;%s&gt; &#65;</title>\n" n tier) chunks)
        (push (format "  <endpoint url=\"%s://svc%03d.isotope.example:%d/rpc?v=2#ready\" />\n"
                      proto n port)
              chunks)
        (push (format "  <metrics p95=\"%d\" retries=\"%d\" />\n" latency (1+ (mod n 4))) chunks)
        (push "  <tags><tag>deterministic</tag><tag>" chunks)
        (push (format "%s-tier</tag></tags>\n" tier) chunks)
        (push "</service>\n" chunks)))
    (push "</catalog>\n" chunks)
    (apply #'concat (nreverse chunks))))

(defun w1-05--collect-prop-runs (prop)
  "Return alist of (VALUE . COUNT) for non-nil runs of text property PROP."
  (let ((pos (point-min))
        (end (point-max))
        (counts (make-hash-table :test #'equal))
        (total 0)
        (out nil))
    (while (< pos end)
      (let ((val (get-text-property pos prop))
            (nxt (or (next-single-property-change pos prop nil end) end)))
        (when val
          (setq total (1+ total))
          (let ((key (cond
                      ((symbolp val) (symbol-name val))
                      ((and (listp val) (symbolp (car val))) (symbol-name (car val)))
                      (t (format "%S" val)))))
            (puthash key (1+ (gethash key counts 0)) counts)))
        (setq pos nxt)))
    (maphash (lambda (k v) (push (cons k v) out)) counts)
    (setq out (sort out (lambda (a b) (string< (car a) (car b)))))
    (cons total out)))

;; Step 1: Load shr, dom, xml, url-parse package cluster
(xray-run-step
 "step_1_load_shr_dom_xml_url"
 (let ((before-feats (length features)))
   (require 'dom)
   (require 'xml)
   (require 'url-parse)
   (require 'shr)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'dom_loaded (if (featurep 'dom) t :json-false))
             (cons 'xml_loaded (if (featurep 'xml) t :json-false))
             (cons 'url_parse_loaded (if (featurep 'url-parse) t :json-false))
             (cons 'shr_loaded (if (featurep 'shr) t :json-false))
             (cons 'libxml_html_available (if (fboundp 'libxml-parse-html-region) t :json-false))
             (cons 'features_added delta)
             (cons 'key_apis_bound
                   (list
                    (cons 'shr_insert_document (if (fboundp 'shr-insert-document) t :json-false))
                    (cons 'dom_by_tag (if (fboundp 'dom-by-tag) t :json-false))
                    (cons 'xml_parse_region (if (fboundp 'xml-parse-region) t :json-false))
                    (cons 'url_generic_parse_url (if (fboundp 'url-generic-parse-url) t :json-false))))))
      (cons 'data_shape
            (list
             (cons 'features_added_count delta)
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Generate 300-section HTML document, parse with libxml-parse-html-region, query & mutate DOM
(xray-run-step
 "step_2_generate_parse_300_section_html"
 (let ((html (w1-05--generate-html-300))
       (buf (generate-new-buffer " *w1-05-html-src*")))
   (unwind-protect
       (with-current-buffer buf
         (insert html)
         (write-region (point-min) (point-max) w1-05--html-file nil 'silent)
         (let* ((html-sha (secure-hash 'sha256 (current-buffer)))
                (html-bytes (buffer-size))
                (dom (if (fboundp 'libxml-parse-html-region)
                         (libxml-parse-html-region (point-min) (point-max))
                       (car (xml-parse-region (point-min) (point-max)))))
                (sections (dom-by-tag dom 'section))
                (tables (dom-by-tag dom 'table))
                (links (dom-by-tag dom 'a))
                (list-items (dom-by-tag dom 'li))
                (topics (dom-by-class dom "topic"))
                (decile-ids (dom-by-id dom "^sec-0[1-9]0$"))
                (code-1xx (dom-search dom
                                      (lambda (n)
                                        (and (eq (dom-tag n) 'code)
                                             (string-match-p "\\`fn_1[0-9][0-9]("
                                                             (dom-inner-text n))))))
                (h2s (dom-by-tag dom 'h2))
                (first-h2 (dom-inner-text (car h2s)))
                (last-h2 (dom-inner-text (car (last h2s))))
                (body-node (car (dom-by-tag dom 'body)))
                (summary-sec (dom-node 'section
                                       '((id . "sec-301") (class . "subsystem-summary"))
                                       (dom-node 'h2 nil "Section 301: DOM Mutation Summary")
                                       (dom-node 'p nil
                                                 (format "Total parsed sections: %d; tables: %d; links: %d."
                                                         (length sections) (length tables) (length links)))))
                (summary-xml nil))
           (dom-set-attribute summary-sec 'data-verified "true")
           (dom-append-child body-node summary-sec)
           (let ((parent-ok (eq (dom-parent dom summary-sec) body-node))
                 (prev-sib (dom-previous-sibling dom summary-sec)))
             (setq summary-xml
                   (with-temp-buffer
                     (dom-print summary-sec nil nil)
                     (buffer-string)))
             (setq w1-05--dom dom)
             (list
              (cons 'contract
                    (list
                     (cons 'html_bytes html-bytes)
                     (cons 'html_sha256 html-sha)
                     (cons 'sections_parsed (length sections))
                     (cons 'sections_after_append (length (dom-by-tag dom 'section)))
                     (cons 'tables_parsed (length tables))
                     (cons 'links_parsed (length links))
                     (cons 'list_items_parsed (length list-items))
                     (cons 'topic_spans_parsed (length topics))
                     (cons 'decile_id_matches (length decile-ids))
                     (cons 'code_1xx_matches (length code-1xx))
                     (cons 'first_heading first-h2)
                     (cons 'last_heading last-h2)
                     (cons 'dom_parent_verified (if parent-ok t :json-false))
                     (cons 'prev_sibling_id (or (dom-attr prev-sib 'id) ""))
                     (cons 'summary_html_bytes (string-bytes summary-xml))))
              (cons 'data_shape
                    (list
                     (cons 'html_bytes html-bytes)
                     (cons 'sections_count (length sections))
                     (cons 'tables_count (length tables))
                     (cons 'links_count (length links))
                     (cons 'list_items_count (length list-items))
                     (cons 'h2_count (length h2s))))
              (cons 'invariants
                    (list
                     (cons 'libxml_html_parsed (if (fboundp 'libxml-parse-html-region) t :json-false))
                     (cons 'dom_queries_active t)
                     (cons 'dom_mutation_active t)
                     (cons 'disk_io_write t)))))))
     (kill-buffer buf))))

;; Step 3: Render DOM via shr-insert-document and inspect faces, links, overlays, text-properties
(xray-run-step
 "step_3_shr_render_inspect_faces_links_overlays"
 (when (buffer-live-p w1-05--shr-buf)
   (kill-buffer w1-05--shr-buf))
 (setq w1-05--shr-buf (generate-new-buffer "*w1-05-shr-rendered*"))
 (with-current-buffer w1-05--shr-buf
   (add-hook 'after-change-functions #'xray--after-change-hook nil t)
   (let ((shr-width 80)
         (shr-use-fonts nil)
         (shr-inhibit-images t)
         (inhibit-message t))
     (shr-insert-document w1-05--dom))
   (remove-hook 'after-change-functions #'xray--after-change-hook t)
   (goto-char (point-min))
   (let ((nav-samples nil)
         (nav-visited 0)
         (back-url nil)
         (link-ov-cnt 0)
         (total-links 0)
         (pos (point-min))
         (end (point-max)))
     (dotimes (_ 150)
       (shr-next-link 1)
       (let ((u (shr-url-at-point nil)))
         (when u
           (setq nav-visited (1+ nav-visited))
           (when (< (length nav-samples) 8)
             (push (list (cons 'url u)
                         (cons 'help_echo (or (get-text-property (point) 'help-echo) "")))
                   nav-samples)))))
     (shr-previous-link 25)
     (setq back-url (or (shr-url-at-point nil) ""))
     ;; Inspect all shr-url runs and attach deterministic overlays to every 12th link
     (while (< pos end)
       (let ((u (get-text-property pos 'shr-url))
             (nxt (or (next-single-property-change pos 'shr-url nil end) end)))
         (when u
           (setq total-links (1+ total-links))
           (when (= (mod total-links 12) 0)
             (let ((ov (make-overlay pos nxt)))
               (overlay-put ov 'face 'shr-selected-link)
               (overlay-put ov 'w1-05-bookmark t)
               (overlay-put ov 'shr-url u)
               (setq link-ov-cnt (1+ link-ov-cnt)))))
         (setq pos nxt)))
     (write-region (point-min) (point-max) w1-05--shr-file nil 'silent)
     (let* ((rendered-sha (secure-hash 'sha256 (current-buffer)))
            (face-stats (w1-05--collect-prop-runs 'face))
            (target-stats (w1-05--collect-prop-runs 'shr-target-id))
            (table-stats (w1-05--collect-prop-runs 'shr-table-id))
            (display-stats (w1-05--collect-prop-runs 'display))
            (keymap-stats (w1-05--collect-prop-runs 'keymap))
            (outline-stats (w1-05--collect-prop-runs 'outline-level))
            (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list
                        (cons 'rendered_sha256 rendered-sha)
                        (cons 'total_shr_url_links total-links)
                        (cons 'nav_visited_count nav-visited)
                        (cons 'nav_back_25_url back-url)
                        (cons 'link_overlays_created link-ov-cnt)
                        (cons 'face_runs_total (car face-stats))
                        (cons 'face_breakdown (cdr face-stats))
                        (cons 'target_id_runs (car target-stats))
                        (cons 'table_id_runs (car table-stats))
                        (cons 'display_prop_runs (car display-stats))
                        (cons 'keymap_prop_runs (car keymap-stats))
                        (cons 'outline_level_runs (car outline-stats))
                        (cons 'nav_samples (nreverse nav-samples)))))
       (setcdr (assq 'data_shape snap)
               (append (cdr (assq 'data_shape snap))
                       (list
                        (cons 'total_shr_links total-links)
                        (cons 'face_runs_total (car face-stats))
                        (cons 'target_id_runs (car target-stats))
                        (cons 'table_id_runs (car table-stats))
                        (cons 'display_prop_runs (car display-stats)))))
       (append snap
               (list
                (cons 'invariants
                      (list
                       (cons 'shr_document_rendered t)
                       (cons 'text_properties_active t)
                       (cons 'overlays_active (> link-ov-cnt 0))
                       (cons 'faces_applied (> (car face-stats) 0))
                       (cons 'links_navigable (> nav-visited 0))
                       (cons 'tables_laid_out (> (car table-stats) 0))
                       (cons 'disk_io_write t)))))))))

;; Step 4: XML catalog parsing, entity roundtrip, tree transformation, and serialization roundtrip
(xray-run-step
 "step_4_xml_parse_query_transform_roundtrip"
 (let ((xml-src (w1-05--generate-xml-250))
       (src-buf (generate-new-buffer " *w1-05-xml-src*"))
       (out-buf (generate-new-buffer "*w1-05-xml-out*"))
       (escape-ok 0)
       (core-nodes nil)
       (all-count 0)
       (sample-ids nil))
   (unwind-protect
       (progn
         (with-current-buffer src-buf
           (insert xml-src)
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (xml-remove-comments (point-min) (point-max))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (let* ((tree (xml-parse-region (point-min) (point-max)))
                  (root (car tree))
                  (services (xml-get-children root 'service)))
             (setq all-count (length services))
             (dolist (svc services)
               (let* ((id (xml-get-attribute svc 'id))
                      (tier (xml-get-attribute-or-nil svc 'tier))
                      (title-node (car (xml-get-children svc 'title)))
                      (title-txt (mapconcat (lambda (c) (if (stringp c) c ""))
                                            (xml-node-children title-node) ""))
                      (ep-node (car (xml-get-children svc 'endpoint)))
                      (ep-url (xml-get-attribute ep-node 'url))
                      (esc (xml-escape-string title-txt))
                      (unesc (xml-substitute-special esc)))
                 (when (string= unesc title-txt)
                   (setq escape-ok (1+ escape-ok)))
                 (when (string= tier "core")
                   (push svc core-nodes)
                   (when (< (length sample-ids) 8)
                     (push (list (cons 'id id) (cons 'endpoint ep-url)) sample-ids)))))))
         (setq core-nodes (nreverse core-nodes))
         (with-current-buffer out-buf
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (let ((filtered-root
                  (apply #'list 'catalog
                         (list (cons 'tier "core")
                               (cons 'count (number-to-string (length core-nodes))))
                         core-nodes)))
             (xml-debug-print (list filtered-root)))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (write-region (point-min) (point-max) w1-05--xml-file nil 'silent)
           (let* ((xml-sha (secure-hash 'sha256 (current-buffer)))
                  (reparsed (xml-parse-region (point-min) (point-max)))
                  (reparsed-root (car reparsed))
                  (reparsed-count (length (xml-get-children reparsed-root 'service)))
                  (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'xml_root_tag (symbol-name (xml-node-name reparsed-root)))
                              (cons 'xml_services_parsed all-count)
                              (cons 'xml_core_filtered (length core-nodes))
                              (cons 'xml_roundtrip_count reparsed-count)
                              (cons 'xml_escape_roundtrip_ok escape-ok)
                              (cons 'xml_out_sha256 xml-sha)
                              (cons 'sample_core_services (nreverse sample-ids)))))
             (setcdr (assq 'data_shape snap)
                     (append (cdr (assq 'data_shape snap))
                             (list
                              (cons 'xml_services_parsed all-count)
                              (cons 'xml_core_filtered (length core-nodes))
                              (cons 'xml_roundtrip_count reparsed-count))))
             (append snap
                     (list
                      (cons 'invariants
                            (list
                             (cons 'xml_comments_removed t)
                             (cons 'xml_parsed t)
                             (cons 'xml_entity_roundtrip_verified (= escape-ok all-count))
                             (cons 'xml_roundtrip_parity (= reparsed-count (length core-nodes)))
                             (cons 'disk_io_write t))))))))
     (kill-buffer src-buf)
     (kill-buffer out-buf))))

;; Step 5: URL-parse audit over rendered shr links + real repo files + RFC 3986 edge cases + XML report
(xray-run-step
 "step_5_url_parse_audit_real_and_rendered"
 (unwind-protect
     (let ((url-set (make-hash-table :test #'equal))
           (repo-urls 0)
           (shr-urls 0)
           (edge-urls
            '("http://alice:secret@example.com:8080/a/b/c?x=1&y=2#frag"
              "https://[::1]:8443/v1/status?ok=1#v"
              "https://example.org:443/default-port/path"
              "http://example.org:80/default-http?q=test"
              "file:///opt/isotope/specs/core.html#sec-1"
              "data:text/plain;base64,SGVsbG8="
              "ftp://mirror.example.org/pub/emacs.tar.gz"
              "https://sub.example.net/dir/item%20one?a=1&b=2#top"
              "http://192.0.2.10:9090/metrics?fmt=prom"
              "https://docs.example.org/api/v2/items#anchor"))
           (all-urls nil)
           (scheme-counts (make-hash-table :test #'equal))
           (host-counts (make-hash-table :test #'equal))
           (with-query 0)
           (with-fragment 0)
           (non-default-ports 0)
           (recreate-ok 0)
           (recreate-tested 0)
           (audit-nodes nil))
       ;; 1. Collect all unique URLs from the rendered shr buffer
       (when (buffer-live-p w1-05--shr-buf)
         (with-current-buffer w1-05--shr-buf
           (let ((pos (point-min))
                 (end (point-max)))
             (while (< pos end)
               (let ((u (get-text-property pos 'shr-url))
                     (nxt (or (next-single-property-change pos 'shr-url nil end) end)))
                 (when u
                   (unless (gethash u url-set)
                     (setq shr-urls (1+ shr-urls)))
                   (puthash u t url-set))
                 (setq pos nxt))))))
       ;; 2. Extract real URLs from repository Elisp files (shr.el and url-parse.el)
       (dolist (rel '("emacs/lisp/net/shr.el" "emacs/lisp/url/url-parse.el"))
         (let ((src (expand-file-name rel))
               (tmp (generate-new-buffer " *w1-05-repo-scan*")))
           (unwind-protect
               (with-current-buffer tmp
                 (insert-file-contents src)
                 (goto-char (point-min))
                 (while (re-search-forward "https?://[^ \t\n\"'<>)]+" nil t)
                   (let ((u (match-string-no-properties 0)))
                     (unless (gethash u url-set)
                       (setq repo-urls (1+ repo-urls)))
                     (puthash u t url-set))))
             (kill-buffer tmp))))
       ;; 3. Add RFC 3986 edge-case URLs
       (dolist (u edge-urls)
         (puthash u t url-set))
       (maphash (lambda (k _v) (push k all-urls)) url-set)
       (setq all-urls (sort all-urls #'string<))
       ;; 4. Parse and audit every collected URL with url-parse
       (let ((idx 0))
         (dolist (u all-urls)
           (setq idx (1+ idx))
           (let* ((obj (url-generic-parse-url u))
                  (scheme (or (url-type obj) "none"))
                  (host (or (url-host obj) ""))
                  (pq (url-path-and-query obj))
                  (frag (url-target obj))
                  (nd-port (url-port-if-non-default obj))
                  (eff-port (url-port obj)))
             (puthash scheme (1+ (gethash scheme scheme-counts 0)) scheme-counts)
             (when (> (length host) 0)
               (puthash host (1+ (gethash host host-counts 0)) host-counts))
             (when (cdr pq)
               (setq with-query (1+ with-query)))
             (when frag
               (setq with-fragment (1+ with-fragment)))
             (when nd-port
               (setq non-default-ports (1+ non-default-ports)))
             ;; Mutate and round-trip first 100 hierarchical URLs via url-recreate-url
             (when (and (<= idx 100) (url-fullness obj))
               (setq recreate-tested (1+ recreate-tested))
               (setf (url-target obj) "audited")
               (let* ((recreated (url-recreate-url obj))
                      (reparsed (url-generic-parse-url recreated)))
                 (when (and (equal (url-type reparsed) (url-type obj))
                            (equal (url-host reparsed) (url-host obj))
                            (equal (url-target reparsed) "audited"))
                   (setq recreate-ok (1+ recreate-ok)))))
             (when (<= idx 10)
               (push (dom-node 'entry
                               (list (cons 'scheme scheme)
                                     (cons 'host host)
                                     (cons 'port (if eff-port (number-to-string eff-port) "0"))
                                     (cons 'has_query (if (cdr pq) "true" "false")))
                               u)
                     audit-nodes)))))
       ;; 5. Build XML audit report via dom-print, parse back with xml-parse-region, write to xray-out-dir
       (let ((scheme-alist nil)
             (report-dom (apply #'dom-node 'url-audit
                                (list (cons 'total (number-to-string (length all-urls))))
                                (nreverse audit-nodes)))
             (report-buf (generate-new-buffer "*w1-05-url-audit*")))
         (maphash (lambda (k v) (push (cons k v) scheme-alist)) scheme-counts)
         (setq scheme-alist (sort scheme-alist (lambda (a b) (string< (car a) (car b)))))
         (unwind-protect
             (with-current-buffer report-buf
               (add-hook 'after-change-functions #'xray--after-change-hook nil t)
               (dom-print report-dom t t)
               (remove-hook 'after-change-functions #'xray--after-change-hook t)
               (write-region (point-min) (point-max) w1-05--audit-file nil 'silent)
               (let* ((audit-sha (secure-hash 'sha256 (current-buffer)))
                      (parsed-back (xml-parse-region (point-min) (point-max)))
                      (entries-back (length (xml-get-children (car parsed-back) 'entry)))
                      (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
                 (setcdr (assq 'contract snap)
                         (append (cdr (assq 'contract snap))
                                 (list
                                  (cons 'total_unique_urls (length all-urls))
                                  (cons 'shr_unique_urls shr-urls)
                                  (cons 'repo_unique_urls repo-urls)
                                  (cons 'distinct_hosts (hash-table-count host-counts))
                                  (cons 'urls_with_query with-query)
                                  (cons 'urls_with_fragment with-fragment)
                                  (cons 'urls_with_non_default_port non-default-ports)
                                  (cons 'recreate_tested recreate-tested)
                                  (cons 'recreate_roundtrip_ok recreate-ok)
                                  (cons 'scheme_breakdown scheme-alist)
                                  (cons 'audit_xml_entries entries-back)
                                  (cons 'audit_xml_sha256 audit-sha))))
                 (setcdr (assq 'data_shape snap)
                         (append (cdr (assq 'data_shape snap))
                                 (list
                                  (cons 'total_urls_parsed (length all-urls))
                                  (cons 'distinct_hosts (hash-table-count host-counts))
                                  (cons 'recreate_tested recreate-tested))))
                 (append snap
                         (list
                          (cons 'invariants
                                (list
                                 (cons 'url_parse_executed t)
                                 (cons 'url_recreate_roundtrip_ok (= recreate-ok recreate-tested))
                                 (cons 'dom_xml_report_verified (= entries-back 10))
                                 (cons 'repo_files_scanned t)
                                 (cons 'disk_io_write t)))))))
           (kill-buffer report-buf))))
   (when (buffer-live-p w1-05--shr-buf)
     (kill-buffer w1-05--shr-buf))
   (setq w1-05--shr-buf nil
         w1-05--dom nil)))
;;; w1_05_shr_dom_xml_url.el ends here
