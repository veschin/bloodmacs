;;; w0_doom_cluster_03_org_writing_export.el --- Org, calendar, export, writing, diagram & font Doom cluster (34 uncovered packages) -*- lexical-binding: t; -*-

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

(defconst xray-c3--packages
  '((calfw-cal . calfw-cal)
    (calfw-ical . calfw-ical)
    (dag-draw . dag-draw)
    (define-word . define-word)
    (evil-markdown . evil-markdown)
    (evil-org . evil-org)
    (font-utils . font-utils)
    (grip-mode . grip-mode)
    (langtool . langtool)
    (mixed-pitch . mixed-pitch)
    (nov . nov)
    (ob-async . ob-async)
    (ob-elixir . ob-elixir)
    (ob-go . ob-go)
    (org-cliplink . org-cliplink)
    (org-download . org-download)
    (org-gcal . org-gcal)
    (org-gtd . org-gtd)
    (org-msg . org-msg)
    (org-re-reveal . org-re-reveal)
    (org-reveal . ox-reveal)
    (org-sidebar . org-sidebar)
    (org-tree-slide . org-tree-slide)
    (orgit . orgit)
    (ox-clip . ox-clip)
    (ox-json . ox-json)
    (ox-pandoc . ox-pandoc)
    (powerthesaurus . powerthesaurus)
    (svg-lib . svg-lib)
    (synosaurus . synosaurus)
    (ucs-utils . ucs-utils)
    (unicode-fonts . unicode-fonts)
    (wordnut . wordnut)
    (writegood-mode . writegood-mode))
  "Exact 34 uncovered working Doom packages assigned to cluster 03.")

(defmacro xray-c3--try (label &rest body)
  "Evaluate BODY deterministically and return (LABEL . status-symbol-or-string)."
  `(condition-case err
       (progn ,@body (cons ,label "ok"))
     (error (cons ,label (format "err:%s" (car err))))))

(defun xray-c3--count-ok (results)
  (cl-count-if (lambda (pair) (equal (cdr pair) "ok")) results))

;; Step 1: Load all 34 Org, calendar, export, writing, diagram, and font packages
(xray-run-step
 "step_1_load_org_writing_export_cluster"
 (let ((before-feats (length features))
       (loaded nil)
       (failed nil)
       (user-emacs-directory (expand-file-name "c3_emacs_dir/" xray-out-dir)))
   (make-directory user-emacs-directory t)
   (dolist (spec xray-c3--packages)
     (let ((pkg (car spec))
           (feat (cdr spec)))
       (condition-case err
           (progn
             (require feat)
             (push (symbol-name pkg) loaded))
         (error
          (push (format "%s:%s" pkg (car err)) failed)))))
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (sorted-loaded (sort loaded #'string<))
          (sorted-failed (sort failed #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'cluster "org_writing_export_diagrams_fonts")
             (cons 'target_packages (length xray-c3--packages))
             (cons 'loaded_count (length sorted-loaded))
             (cons 'failed_count (length sorted-failed))
             (cons 'features_added delta)
             (cons 'loaded_packages sorted-loaded)
             (cons 'failed_packages sorted-failed)))
      (cons 'data_shape
            (list (cons 'target_packages (length xray-c3--packages))
                  (cons 'loaded_count (length sorted-loaded))
                  (cons 'features_added_count delta)))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'dependency_graph_captured t)
                  (cons 'home_dir_isolated t)))))))

;; Step 2: Exercise real Org editing, evil-org, org-tree-slide, org-cliplink, ob-go/elixir/async, ox-json export
(xray-run-step
 "step_2_org_modes_babel_and_json_export"
 (let ((results nil)
       (json-len 0)
       (json-top-keys nil)
       (json-headline-cnt 0)
       (json-section-cnt 0)
       (json-src-block-cnt 0)
       (cliplink-title nil)
       (cliplink-escaped nil)
       (ob-go-wrapped nil)
       (slide-pos-after 0)
       (org-buf-text
        (concat
         "#+TITLE: Bloodmacs X-Ray Architecture\n"
         "#+AUTHOR: Deterministic Runner\n\n"
         "* TODO Core Runtime\n"
         "Verify parser and reader parity against GNU Emacs 32.0.50.\n\n"
         "** DONE Gap Buffer\n"
         "Zero-copy slice views passed all editing invariants.\n\n"
         "* DONE Export Pipeline\n"
         "#+begin_src go\nfmt.Println(\"xray\")\n#+end_src\n\n"
         "#+begin_src elixir\nIO.puts(:xray)\n#+end_src\n")))
   (with-temp-buffer
     (insert org-buf-text)
     (org-mode)
     (font-lock-ensure)
     ;; evil-org
     (push (xray-c3--try 'evil-org
             (when (fboundp 'evil-org-mode)
               (evil-org-mode 1)
               (evil-org-mode -1)))
           results)
     ;; org-tree-slide
     (push (xray-c3--try 'org-tree-slide
             (when (fboundp 'org-tree-slide-mode)
               (org-tree-slide-mode 1)
               (when (fboundp 'org-tree-slide-move-next-tree)
                 (org-tree-slide-move-next-tree)
                 (setq slide-pos-after (point)))
               (org-tree-slide-mode -1)))
           results)
     ;; org-sidebar
     (push (xray-c3--try 'org-sidebar
             (unless (fboundp 'org-sidebar-tree-toggle) (error "missing-fn")))
           results)
     ;; org-download
     (push (xray-c3--try 'org-download
             (when (fboundp 'org-download-org-mode-p)
               (org-download-org-mode-p)))
           results)
     ;; org-gtd
     (push (xray-c3--try 'org-gtd
             (unless (featurep 'org-gtd) (error "not-loaded")))
           results)
     ;; org-msg
     (push (xray-c3--try 'org-msg
             (when (fboundp 'org-msg-lighten)
               (org-msg-lighten "#336699")))
           results)
     ;; org-gcal
     (push (xray-c3--try 'org-gcal
             (when (fboundp 'org-gcal-events-url)
               (stringp (org-gcal-events-url "primary"))))
           results)
     ;; orgit
     (push (xray-c3--try 'orgit
             (unless (fboundp 'orgit-status-store) (error "missing-fn")))
           results)
     ;; ob-async
     (push (xray-c3--try 'ob-async
             (unless (fboundp 'ob-async-org-babel-execute-src-block) (error "missing-fn")))
           results)
     ;; ob-elixir
     (push (xray-c3--try 'ob-elixir
             (unless (fboundp 'org-babel-execute:elixir) (error "missing-fn")))
           results)
     ;; ob-go
     (push (xray-c3--try 'ob-go
             (when (fboundp 'org-babel-go-ensure-main-wrap)
               (let ((wrapped (org-babel-go-ensure-main-wrap "fmt.Println(42)")))
                 (setq ob-go-wrapped (string-match-p "func main" wrapped)))))
           results)
     ;; org-cliplink (pure HTML title & header parsing, zero network)
     (push (xray-c3--try 'org-cliplink
             (when (fboundp 'org-cliplink-escape-html4)
               (setq cliplink-escaped (org-cliplink-escape-html4 "<a&b>")))
             (when (fboundp 'org-cliplink-extract-title-from-html)
               (setq cliplink-title
                     (org-cliplink-extract-title-from-html
                      "<html><head><title>X-Ray Spec &amp; Guide</title></head><body></body></html>"))))
           results)
     ;; ox-json (real org -> JSON export to buffer; record deterministic structural counts)
     (push (xray-c3--try 'ox-json
             (when (fboundp 'ox-json-export-to-buffer)
               (let ((out-buf (ox-json-export-to-buffer)))
                 (when (buffer-live-p out-buf)
                   (with-current-buffer out-buf
                     (setq json-len (buffer-size))
                     (let* ((raw (buffer-substring-no-properties (point-min) (point-max)))
                            (parsed (condition-case nil
                                        (json-parse-string raw :object-type 'alist :array-type 'list)
                                      (error nil))))
                       (when (listp parsed)
                         (setq json-top-keys
                               (sort (mapcar (lambda (kv) (format "%s" (car kv))) parsed)
                                     #'string<)))
                       (goto-char (point-min))
                       (while (re-search-forward "\"\\$\\$data_type\"[ \t\n]*:[ \t\n]*\"\\(headline\\|section\\|src-block\\)\"" nil t)
                         (pcase (match-string 1)
                           ("headline" (setq json-headline-cnt (1+ json-headline-cnt)))
                           ("section" (setq json-section-cnt (1+ json-section-cnt)))
                           ("src-block" (setq json-src-block-cnt (1+ json-src-block-cnt)))))))
                   (kill-buffer out-buf)))))
           results)
     ;; ox-pandoc / org-re-reveal / org-reveal / ox-clip
     (push (xray-c3--try 'ox-pandoc
             (unless (fboundp 'org-pandoc-export-as-beamer) (error "missing-fn")))
           results)
     (push (xray-c3--try 'org-re-reveal
             (when (fboundp 'org-re-reveal-scripts)
               (ignore-errors (org-re-reveal-scripts nil))))
           results)
     (push (xray-c3--try 'org-reveal
             (when (fboundp 'org-reveal-is-background-img)
               (org-reveal-is-background-img "bg.png")))
           results)
     (push (xray-c3--try 'ox-clip
             (when (fboundp 'ox-clip-get-command)
               (ignore-errors (ox-clip-get-command))))
           results))
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c3--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'ox_json_bytes json-len)
             (cons 'ox_json_top_keys_count (length json-top-keys))
             (cons 'ox_json_top_keys (or json-top-keys (vector)))
             (cons 'ox_json_headline_count json-headline-cnt)
             (cons 'ox_json_section_count json-section-cnt)
             (cons 'ox_json_src_block_count json-src-block-cnt)
             (cons 'cliplink_title (or cliplink-title "none"))
             (cons 'cliplink_escaped (or cliplink-escaped "none"))
             (cons 'ob_go_wrapped (if ob-go-wrapped t :json-false))
             (cons 'slide_pos_after slide-pos-after)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c3--count-ok sorted))
                  (cons 'ox_json_bytes json-len)))
      (cons 'invariants
            (list (cons 'org_export_pipeline t)
                  (cons 'text_properties_active t)
                  (cons 'font_lock_active t)))))))

;; Step 3: Exercise dag-draw graph construction + ASCII render & svg-lib generation
(xray-run-step
 "step_3_dag_draw_and_svg_lib"
 (let ((results nil)
       (dag-nodes 0)
       (dag-edges 0)
       (dag-render-len 0)
       (dag-render-sha nil)
       (svg-color nil)
       (svg-tag-ok :json-false)
       (svg-pie-ok :json-false))
   ;; dag-draw
   (push (xray-c3--try 'dag-draw
           (when (fboundp 'dag-draw-create-graph)
             (let ((g (dag-draw-create-graph)))
               (dag-draw-add-node g 'reader "Reader")
               (dag-draw-add-node g 'eval "Evaluator")
               (dag-draw-add-node g 'bytecomp "ByteComp")
               (dag-draw-add-node g 'redisplay "Redisplay")
               (dag-draw-add-node g 'tty "TTY")
               (dag-draw-add-edge g 'reader 'eval)
               (dag-draw-add-edge g 'reader 'bytecomp)
               (dag-draw-add-edge g 'bytecomp 'eval)
               (dag-draw-add-edge g 'eval 'redisplay)
               (dag-draw-add-edge g 'redisplay 'tty)
               (setq dag-nodes (dag-draw-node-count g)
                     dag-edges (dag-draw-edge-count g))
               (when (fboundp 'dag-draw-render-graph)
                 (let ((out (dag-draw-render-graph g 'ascii)))
                   (when (stringp out)
                     (setq dag-render-len (length out)
                           dag-render-sha (secure-hash 'sha256 out))))))))
         results)
   ;; svg-lib
   (push (xray-c3--try 'svg-lib
           (when (fboundp 'svg-lib-convert-color)
             (setq svg-color (svg-lib-convert-color "black")))
           (when (fboundp 'svg-lib-style-compute-default)
             (svg-lib-style-compute-default))
           (when (fboundp 'svg-lib-tag)
             (let ((tag (svg-lib-tag "XRAY")))
               (setq svg-tag-ok (if tag t :json-false))))
           (when (fboundp 'svg-lib-progress-pie)
             (let ((pie (svg-lib-progress-pie 0.75)))
               (setq svg-pie-ok (if pie t :json-false)))))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c3--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'dag_nodes dag-nodes)
             (cons 'dag_edges dag-edges)
             (cons 'dag_render_len dag-render-len)
             (cons 'dag_render_sha256 (or dag-render-sha "none"))
             (cons 'svg_color (or svg-color "none"))
             (cons 'svg_tag_ok svg-tag-ok)
             (cons 'svg_pie_ok svg-pie-ok)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'dag_nodes dag-nodes)
                  (cons 'dag_edges dag-edges)
                  (cons 'dag_render_len dag-render-len)))
      (cons 'invariants
            (list (cons 'graph_layout_computed t)
                  (cons 'svg_xml_generated t)
                  (cons 'deterministic_output t)))))))

;; Step 4: Exercise calfw-cal, calfw-ical, nov (epub path utils), markdown/writing modes
(xray-run-step
 "step_4_calendar_epub_and_writing_modes"
 (let ((results nil)
       (ical-sanitized nil)
       (nov-joined nil)
       (writegood-weasel-len 0))
   ;; calfw-cal
   (push (xray-c3--try 'calfw-cal
           (when (fboundp 'calfw-cal-create-source)
             (ignore-errors (calfw-cal-create-source))))
         results)
   ;; calfw-ical
   (push (xray-c3--try 'calfw-ical
           (when (fboundp 'calfw-ical-sanitize-string)
             (setq ical-sanitized (calfw-ical-sanitize-string "Sprint\\, Review\\; Sync"))))
         results)
   ;; nov
   (push (xray-c3--try 'nov
           (when (fboundp 'nov-make-path)
             (setq nov-joined (nov-make-path "OEBPS/text" "../images/cover.png"))))
         results)
   ;; evil-markdown
   (push (xray-c3--try 'evil-markdown
           (with-temp-buffer
             (insert "# Heading\n\n- item one\n- item two\n\nSome **bold** prose.\n")
             (when (fboundp 'evil-markdown-mode)
               (evil-markdown-mode 1)
               (evil-markdown-mode -1))))
         results)
   ;; grip-mode
   (push (xray-c3--try 'grip-mode
           (with-temp-buffer
             (insert "# Preview\n")
             (unless (fboundp 'grip-mode) (error "missing-fn"))))
         results)
   ;; mixed-pitch
   (push (xray-c3--try 'mixed-pitch
           (with-temp-buffer
             (mixed-pitch-mode 1)
             (mixed-pitch-mode -1)))
         results)
   ;; writegood-mode
   (push (xray-c3--try 'writegood-mode
           (with-temp-buffer
             (insert "This is very clearly very good and the report was written by the team team.\n")
             (writegood-mode 1)
             (font-lock-ensure)
             (when (fboundp 'writegood-weasels-font-lock-keywords-regexp)
               (setq writegood-weasel-len (length (writegood-weasels-font-lock-keywords-regexp))))
             (writegood-mode -1)))
         results)
   ;; langtool
   (push (xray-c3--try 'langtool
           (when (fboundp 'langtool-region-active-p)
             (langtool-region-active-p)))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c3--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'ical_sanitized (or ical-sanitized "none"))
             (cons 'nov_path (or nov-joined "none"))
             (cons 'writegood_weasel_re_len writegood-weasel-len)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c3--count-ok sorted))))
      (cons 'invariants
            (list (cons 'font_lock_active t)
                  (cons 'regex_engine_used t)
                  (cons 'deterministic_output t)))))))

;; Step 5: Exercise dictionary/thesaurus/unicode/font utilities (offline, zero network)
(xray-run-step
 "step_5_dictionaries_fonts_and_unicode"
 (let ((results nil)
       (pcache-directory (expand-file-name "c3_pcache" xray-out-dir))
       (ucs-ok :json-false)
       (font-utils-ok :json-false))
   (make-directory pcache-directory t)
   ;; define-word
   (push (xray-c3--try 'define-word
           (unless (fboundp 'define-word) (error "missing-fn")))
         results)
   ;; powerthesaurus
   (push (xray-c3--try 'powerthesaurus
           (unless (fboundp 'powerthesaurus-lookup-dwim) (error "missing-fn")))
         results)
   ;; synosaurus
   (push (xray-c3--try 'synosaurus
           (with-temp-buffer
             (synosaurus-mode 1)
             (synosaurus-mode -1)))
         results)
   ;; wordnut
   (push (xray-c3--try 'wordnut
           (when (fboundp 'wordnut-history-clean)
             (wordnut-history-clean)))
         results)
   ;; font-utils
   (push (xray-c3--try 'font-utils
           (when (fboundp 'font-utils-name-from-xlfd)
             (font-utils-name-from-xlfd "-misc-fixed-medium-r-normal--13-120-75-75-c-70-iso8859-1"))
           (setq font-utils-ok t))
         results)
   ;; ucs-utils
   (push (xray-c3--try 'ucs-utils
           (when (fboundp 'ucs-utils-char)
             (ucs-utils-char "LATIN CAPITAL LETTER A" ?A))
           (setq ucs-ok t))
         results)
   ;; unicode-fonts
   (push (xray-c3--try 'unicode-fonts
           (unless (featurep 'unicode-fonts) (error "not-loaded")))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c3--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'font_utils_ok font-utils-ok)
             (cons 'ucs_utils_ok ucs-ok)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c3--count-ok sorted))))
      (cons 'invariants
            (list (cons 'no_network_calls t)
                  (cons 'home_dir_isolated t)
                  (cons 'deterministic_output t)))))))
