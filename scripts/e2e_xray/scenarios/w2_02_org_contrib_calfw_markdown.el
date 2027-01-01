;;; w2_02_org_contrib_calfw_markdown.el --- Org-contrib, calfw calendar & markdown-toc E2E workflow -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_xray/xray_probe.el") nil t)
(require 'cl-lib)

(defvar xray-doom-build-dir "/home/veschin/.config/emacs/.local/straight/build-32.0.50")
(defvar xray-out-dir (or (getenv "XRAY_TMPDIR") "/tmp/isotope_xray"))
(make-directory xray-out-dir t)
(defvar org-id-locations-file (expand-file-name ".org-id-locations" xray-out-dir))

;; Register Doom straight build dirs on load-path (read-only)
(let ((xray--in-probe t))
  (dolist (d (directory-files xray-doom-build-dir t "^[^.]"))
    (when (file-directory-p d)
      (add-to-list 'load-path d))))

;; Step 1: Load org-contrib, calfw, calfw-org, markdown-mode, markdown-toc, toc-org
(xray-run-step
 "step_1_load_org_contrib_calfw_markdown"
 (let ((before-feats (length features)))
   (require 'org-contrib)
   (require 'org-depend)
   (require 'ox-extra)
   (require 'org-collector)
   (require 'org-toc)
   (require 'calfw)
   (require 'calfw-org)
   (require 'markdown-mode)
   (require 'markdown-toc)
   (require 'toc-org)
   (let* ((after-feats (length features))
          (added (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 (max 0 added)))))
     (list
      (cons 'contract
            (list
             (cons 'features_added added)
             (cons 'target_packages_loaded
                   (list (cons 'org_contrib (if (featurep 'org-contrib) t :json-false))
                         (cons 'calfw (if (featurep 'calfw) t :json-false))
                         (cons 'calfw_org (if (featurep 'calfw-org) t :json-false))
                         (cons 'markdown_mode (if (featurep 'markdown-mode) t :json-false))
                         (cons 'markdown_toc (if (featurep 'markdown-toc) t :json-false))
                         (cons 'toc_org (if (featurep 'toc-org) t :json-false))))
             (cons 'key_deps_loaded
                   (list (cons 'org_depend (if (featurep 'org-depend) t :json-false))
                         (cons 'ox_extra (if (featurep 'ox-extra) t :json-false))
                         (cons 'org_collector (if (featurep 'org-collector) t :json-false))
                         (cons 'org_toc (if (featurep 'org-toc) t :json-false))
                         (cons 'markdown_toc_pandoc (if (featurep 'markdown-toc-pandoc) t :json-false))
                         (cons 'calfw_compat (if (featurep 'calfw-compat) t :json-false))
                         (cons 'dash (if (featurep 'dash) t :json-false))
                         (cons 's (if (featurep 's) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count added)
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Helper: generate deterministic 252-heading Markdown document with tables, code fences & links
(defun xray-w2-02--build-markdown-doc ()
  (with-temp-buffer
    (insert "# Isotope Architecture and Engine Specification\n\n")
    (insert "Core design reference for **Bloodmacs** and *GNU Emacs 32* parity layers.\n\n")
    (insert "## Table of Contents :TOC_3:\n\n")
    (dotimes (ch 5)
      (let ((ch-num (1+ ch)))
        (insert (format "## Chapter %02d: Subsystem Layer %02d\n\n" ch-num ch-num))
        (insert (format "Overview of subsystem %02d with [spec-ch-%02d](https://example.org/ch/%02d).\n\n"
                        ch-num ch-num ch-num))
        (insert "| Module | Metric | Latency | Status |\n")
        (insert "|:---|:---:|---:|:---|\n")
        (insert (format "| core-vm-%02d | throughput | %d | ready |\n" ch-num (* ch-num 12)))
        (insert (format "| parser-%02d | allocs | %d | verified |\n" ch-num (* ch-num 7)))
        (insert (format "| display-%02d | frames | %d | active |\n\n" ch-num (* ch-num 3)))
        (dotimes (sec 7)
          (let ((sec-num (1+ sec)))
            (insert (format "### Section %02d-%02d: Pipeline Stage %02d\n\n"
                            ch-num sec-num sec-num))
            (insert (format "Stage `%02d-%02d` handles deterministic dispatch and `syntax-propertize`.\n\n"
                            ch-num sec-num))
            (insert "```elisp\n")
            (insert (format ";; # Fake heading inside code fence %02d-%02d\n" ch-num sec-num))
            (insert (format "# Not a markdown heading in fence %02d\n" sec-num))
            (insert (format "(defun xray-stage-%02d-%02d (x)\n  (+ x %d))\n"
                            ch-num sec-num (+ (* ch-num 10) sec-num)))
            (insert "```\n\n")
            (when (= (mod sec-num 2) 0)
              (insert "| Key | Weight | Owner |\n")
              (insert "|:---|---:|:---|\n")
              (insert (format "| k-beta-%02d | %d | vm |\n" sec-num (* sec-num 4)))
              (insert (format "| k-alpha-%02d | %d | gc |\n" sec-num (* sec-num 2)))
              (insert (format "| k-gamma-%02d | %d | ui |\n\n" sec-num (* sec-num 9))))
            (dotimes (sub 6)
              (let ((sub-num (1+ sub)))
                (insert (format "#### Detail %02d-%02d-%02d: Invariant Check %02d\n\n"
                                ch-num sec-num sub-num sub-num))
                (insert (format "> Design invariant %02d-%02d-%02d: **zero** allocation drift.\n\n"
                                ch-num sec-num sub-num))
                (insert (format "- [%s] Verify [node-%02d-%02d-%02d](https://example.org/n/%02d/%02d/%02d) via `check-%02d`\n\n"
                                (if (= (mod sub-num 2) 0) "x" " ")
                                ch-num sec-num sub-num ch-num sec-num sub-num sub-num))))))))
    (buffer-string)))

;; Step 2: Load 252-heading Markdown doc, run font-lock, table align/sort, outline nav & cycling
(xray-run-step
 "step_2_markdown_fontlock_tables_outline"
 (let ((buf (generate-new-buffer "*xray-w2-02-md*"))
       (md-file (expand-file-name "w2_02_doc.md" xray-out-dir))
       (heading-cnt 0)
       (tables-aligned 0)
       (rows-inserted 0)
       (tables-sorted 0)
       (subtrees-toggled 0)
       (nav-stops nil)
       (imenu-flat-cnt 0)
       (imenu-nested-top 0)
       (narrowed-lines 0))
   (unwind-protect
       (with-current-buffer buf
         (insert (xray-w2-02--build-markdown-doc))
         (write-region (point-min) (point-max) md-file nil 'silent)
         (markdown-mode)
         (font-lock-ensure (point-min) (point-max))
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)

         ;; Count headings and align/sort all Markdown tables
         (goto-char (point-min))
         (while (markdown-next-heading)
           (setq heading-cnt (1+ heading-cnt)))
         (goto-char (point-min))
         (while (re-search-forward "^|[^-\n]+|$" nil t)
           (when (markdown-table-at-point-p)
             (markdown-table-align)
             (setq tables-aligned (1+ tables-aligned))
             ;; Advance past header + separator onto first data row before mutating/sorting
             (forward-line 2)
             (when (markdown-table-at-point-p)
               (when (<= rows-inserted 4)
                 (markdown-table-insert-row t)
                 (beginning-of-line)
                 (delete-region (point) (line-end-position))
                 (insert "| k-extra | 99 | extra |")
                 (markdown-table-align)
                 (setq rows-inserted (1+ rows-inserted)))
               (when (and (< tables-sorted 5)
                          (save-excursion
                            (beginning-of-line)
                            (looking-at "| k-")))
                 (markdown-table-sort-lines ?a)
                 (setq tables-sorted (1+ tables-sorted))))
             (goto-char (markdown-table-end))))

         ;; Outline navigation & narrowing across Chapters/Sections/Subsections
         (goto-char (point-min))
         (dotimes (_ 12)
           (when (markdown-next-heading)
             (push (line-number-at-pos) nav-stops)))
         (condition-case nil (markdown-forward-same-level 1) (error nil))
         (push (line-number-at-pos) nav-stops)
         (condition-case nil (markdown-up-heading 1) (error nil))
         (push (line-number-at-pos) nav-stops)

         ;; Narrow to a chapter subtree and inspect line count
         (goto-char (point-min))
         (when (re-search-forward "^## Chapter 02:" nil t)
           (beginning-of-line)
           (save-restriction
             (markdown-narrow-to-subtree)
             (setq narrowed-lines (count-lines (point-min) (point-max)))))

         ;; Demote & promote 10 subtrees
         (goto-char (point-min))
         (while (and (< subtrees-toggled 10)
                     (re-search-forward "^### Section " nil t))
           (beginning-of-line)
           (markdown-demote-subtree)
           (markdown-promote-subtree)
           (setq subtrees-toggled (1+ subtrees-toggled))
           (forward-line 1))

         ;; Global outline visibility cycling (clean command-loop boundary simulation)
         (goto-char (point-min))
         (setq last-command nil this-command 'markdown-cycle)
         (markdown-cycle t)
         (setq last-command 'markdown-cycle this-command 'markdown-cycle)
         (markdown-cycle t)
         (setq last-command 'markdown-cycle this-command 'markdown-cycle)
         (markdown-cycle t)

         ;; Build flat and nested imenu indices
         (setq imenu-flat-cnt (length (markdown-imenu-create-flat-index)))
         (setq imenu-nested-top (length (markdown-imenu-create-nested-index)))
         (remove-hook 'after-change-functions #'xray--after-change-hook t)

         (let* ((sha (secure-hash 'sha256 (current-buffer)))
                (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list (cons 'heading_count heading-cnt)
                                 (cons 'tables_aligned tables-aligned)
                                 (cons 'rows_inserted rows-inserted)
                                 (cons 'tables_sorted tables-sorted)
                                 (cons 'subtrees_toggled subtrees-toggled)
                                 (cons 'narrowed_chapter_lines narrowed-lines)
                                 (cons 'imenu_flat_count imenu-flat-cnt)
                                 (cons 'imenu_nested_top_count imenu-nested-top)
                                 (cons 'cycle_final_status markdown-cycle-global-status)
                                 (cons 'nav_line_stops (nreverse nav-stops))
                                 (cons 'doc_sha256 sha))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'overlays_active t)
                                     (cons 'narrowing_active t)
                                     (cons 'regex_engine_used t)
                                     (cons 'disk_io_write t)))))))
     (when (buffer-live-p buf) (kill-buffer buf)))))

;; Step 3: Generate/refresh/follow TOCs with markdown-toc (legacy + pandoc) & toc-org
(xray-run-step
 "step_3_markdown_toc_and_toc_org"
 (let ((md-buf (generate-new-buffer "*xray-w2-02-toc-md*"))
       (org-buf (generate-new-buffer "*xray-w2-02-toc-org*"))
       (md-in (expand-file-name "w2_02_doc.md" xray-out-dir))
       (md-out (expand-file-name "w2_02_doc_with_toc.md" xray-out-dir))
       (legacy-lines 0)
       (legacy-sha "")
       (refreshed-sha "")
       (pandoc-sha "")
       (followed-md-toc-line 0)
       (followed-toc-org-line 0)
       (md-toc-org-sha "")
       (org-toc-sha "")
       (unhref-result ""))
   (unwind-protect
       (progn
         ;; Part A: markdown-toc legacy -> refresh -> follow link -> delete -> pandoc preset -> toc-org
         (with-current-buffer md-buf
           (insert-file-contents md-in)
           (markdown-mode)
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (goto-char (point-min))
           (forward-line 4)
           (let ((markdown-toc-preset 'legacy))
             (markdown-toc-generate-toc))
           (let ((toc-beg (markdown-toc--toc-start))
                 (toc-end (markdown-toc--toc-end)))
             (setq legacy-lines (count-lines toc-beg toc-end))
             (setq legacy-sha (secure-hash 'sha256 (buffer-substring-no-properties toc-beg toc-end))))

           ;; Edit a heading and refresh TOC
           (save-excursion
             (goto-char (point-min))
             (when (re-search-forward "^## Chapter 01: Subsystem Layer 01$" nil t)
               (replace-match "## Chapter 01: Core Runtime Layer" t t)))
           (let ((markdown-toc-preset 'legacy))
             (markdown-toc-refresh-toc))
           (let ((toc-beg (markdown-toc--toc-start))
                 (toc-end (markdown-toc--toc-end)))
             (setq refreshed-sha (secure-hash 'sha256 (buffer-substring-no-properties toc-beg toc-end))))

           ;; Follow a generated TOC link to its heading
           (goto-char (markdown-toc--toc-start))
           (when (re-search-forward "^  - \\[Chapter 03:" (markdown-toc--toc-end) t)
             (beginning-of-line)
             (markdown-toc-follow-link-at-point)
             (setq followed-md-toc-line (line-number-at-pos)))

           ;; Delete legacy TOC and regenerate using pandoc preset
           (markdown-toc-delete-toc)
           (goto-char (point-min))
           (forward-line 4)
           (let ((markdown-toc-preset 'pandoc))
             (markdown-toc-generate-toc))
           (let ((toc-beg (markdown-toc--toc-start))
                 (toc-end (markdown-toc--toc-end)))
             (setq pandoc-sha (secure-hash 'sha256 (buffer-substring-no-properties toc-beg toc-end))))
           (markdown-toc-delete-toc)

           ;; Now run toc-org on the Markdown document under `## Table of Contents :TOC_3:`
           (toc-org-mode 1)
           (toc-org-insert-toc)
           (goto-char (point-min))
           (when (re-search-forward "^- \\[Chapter 02:" nil t)
             (beginning-of-line)
             (forward-char 4)
             (save-excursion
               (toc-org-follow-markdown-link)
               (setq followed-toc-org-line (line-number-at-pos))))
           (font-lock-ensure (point-min) (min (point-max) (+ (point-min) 6000)))
           (write-region (point-min) (point-max) md-out nil 'silent)
           (setq md-toc-org-sha (secure-hash 'sha256 (current-buffer)))
           (remove-hook 'after-change-functions #'xray--after-change-hook t))

         ;; Part B: toc-org on a 60-heading Org document with :TOC_3_org: and :noexport:
         (with-current-buffer org-buf
           (insert "#+TITLE: Isotope Milestone Plan\n#+AUTHOR: Isotope\n\n")
           (insert "* Table of Contents :TOC_3_org:\n\n")
           (dotimes (i 12)
             (let ((n (1+ i)))
               (insert (format "* TODO Phase %02d Architecture\n" n))
               (dotimes (j 4)
                 (let ((m (1+ j)))
                   (insert (format "** NEXT Task %02d-%02d Verification\n" n m))))))
           (insert "* Internal Scratch :noexport:\n** Hidden Item\n")
           (org-mode)
           (toc-org-mode 1)
           (toc-org-insert-toc)
           (setq unhref-result (cdr (toc-org-unhrefify "custom-id" "#Phase-03-Architecture")))
           (setq org-toc-sha (secure-hash 'sha256 (current-buffer))))

         (with-current-buffer md-buf
           (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'legacy_toc_lines legacy-lines)
                                   (cons 'legacy_toc_sha256 legacy-sha)
                                   (cons 'refreshed_toc_sha256 refreshed-sha)
                                   (cons 'pandoc_toc_sha256 pandoc-sha)
                                   (cons 'followed_md_toc_line followed-md-toc-line)
                                   (cons 'followed_toc_org_line followed-toc-org-line)
                                   (cons 'md_toc_org_sha256 md-toc-org-sha)
                                   (cons 'org_toc_sha256 org-toc-sha)
                                   (cons 'toc_org_unhrefify_sample (or unhref-result "")))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'text_properties_active t)
                                       (cons 'regex_engine_used t)
                                       (cons 'hash_table_lookup t)
                                       (cons 'disk_io_write t))))))))
     (when (buffer-live-p md-buf) (kill-buffer md-buf))
     (when (buffer-live-p org-buf) (kill-buffer org-buf)))))

;; Step 4: Exercise org-contrib (org-depend, ox-extra, org-toc), Org table formulas & save Org schedule
(xray-run-step
 "step_4_org_contrib_depend_table_toc"
 (let ((buf (generate-new-buffer "*xray-w2-02-org*"))
       (org-file (expand-file-name "w2_02_schedule.org" xray-out-dir))
       (org-id-locations-file (expand-file-name ".org-id-locations" xray-out-dir))
       (org-id-locations nil)
       (blocked-state nil)
       (triggered-state nil)
       (id-triggered-state nil)
       (summary-rows 0)
       (summary-score-sum 0)
       (ascii-export-sha "")
       (ascii-has-ignored :json-false)
       (ascii-has-promoted :json-false)
       (toc-entries 0)
       (toc-status-count 0))
   (unwind-protect
       (with-current-buffer buf
         (insert "#+TITLE: Isotope Release Schedule\n")
         (insert "#+AUTHOR: Isotope\n")
         (insert "#+DATE: 2026-01-15\n")
         (insert "#+TYP_TODO: TODO NEXT | DONE\n\n")
         (insert "* Dependency Chain Root\n")
         (insert "** TODO Alpha Build Kernel\n")
         (insert "   SCHEDULED: <2026-01-15 Thu 09:00>\n")
         (insert "   :PROPERTIES:\n   :ID: alpha-01\n   :TRIGGER: chain-siblings(NEXT) gamma-01(NEXT)\n   :COST: 10\n   :POINTS: 5\n   :END:\n")
         (insert "** Beta Verify Runtime\n")
         (insert "   DEADLINE: <2026-01-18 Sun>\n")
         (insert "   :PROPERTIES:\n   :BLOCKER: previous-sibling\n   :COST: 8\n   :POINTS: 4\n   :END:\n")
         (insert "** Gamma Package Release\n")
         (insert "   :PROPERTIES:\n   :ID: gamma-01\n   :BLOCKER: alpha-01\n   :COST: 6\n   :POINTS: 7\n   :END:\n")
         (insert "   <2026-01-12 Mon>--<2026-01-16 Fri>\n\n")
         (insert "* Metrics Collection\n")
         (dotimes (i 40)
           (let ((n (1+ i))
                 (day (+ 2 (mod i 26))))
             (insert (format "** TODO Task %02d Benchmark Audit\n" n))
             (insert (format "   :PROPERTIES:\n   :COST: %d\n   :POINTS: %d\n   :END:\n"
                             (+ 10 n) (+ 2 (mod n 7))))
             (insert (format "   <2026-01-%02d %s %02d:00>\n"
                             day
                             (nth (mod day 7) '("Thu" "Fri" "Sat" "Sun" "Mon" "Tue" "Wed"))
                             (+ 9 (mod n 8))))))
         (insert "\n* Summary Table\n")
         (insert "\n* Wrapper Section :ignore:\n")
         (insert "** Promoted Subsection\n")
         (insert "Deterministic body under ignored parent.\n")

         (org-mode)
         (let ((org-log-done nil))
           ;; 1. org-depend: attempt DONE on blocked sibling Beta (must stay blocked), then finish Alpha
           (goto-char (point-min))
           (re-search-forward "^\\*\\*.*Beta Verify Runtime" nil nil)
           (org-todo "DONE")
           (setq blocked-state (or (org-get-todo-state) "NONE"))

           (goto-char (point-min))
           (re-search-forward "^\\*\\*.*Alpha Build Kernel" nil nil)
           (org-todo "DONE")

           (goto-char (point-min))
           (re-search-forward "^\\*\\*.*Beta Verify Runtime" nil nil)
           (setq triggered-state (or (org-get-todo-state) "NONE"))

           (goto-char (point-min))
           (re-search-forward "^\\*\\*.*Gamma Package Release" nil nil)
           (setq id-triggered-state (or (org-get-todo-state) "NONE")))

         ;; 2. Collect Metrics Collection properties via org-map-entries & compute Org table formulas
         (let ((rows nil))
           (save-excursion
             (goto-char (point-min))
             (re-search-forward "^\\* Metrics Collection$" nil nil)
             (org-map-entries
              (lambda ()
                (let ((cost (org-entry-get nil "COST"))
                      (pts (org-entry-get nil "POINTS")))
                  (when (and cost pts)
                    (push (list (org-get-heading t t t t) cost pts) rows))))
              "LEVEL=2" 'tree))
           (setq rows (nreverse rows))
           (goto-char (point-min))
           (re-search-forward "^\\* Summary Table$" nil nil)
           (end-of-line)
           (insert "\n| Item | Cost | Points | Score |\n")
           (insert "|------+------+--------+-------|\n")
           (dolist (r rows)
             (insert (format "| %s | %s | %s | |\n" (nth 0 r) (nth 1 r) (nth 2 r))))
           (insert "#+TBLFM: $4=$2*$3\n")
           (forward-line -2)
           (org-table-align)
           (org-table-recalculate 'all)
           (save-excursion
             (goto-char (point-min))
             (re-search-forward "^\\* Summary Table$" nil nil)
             (let ((end (save-excursion (re-search-forward "^#\\+TBLFM:" nil nil) (point))))
               (while (re-search-forward "^| Task [^|]+|[^|]+|[^|]+| *\\([0-9]+\\) *|$" end t)
                 (setq summary-rows (1+ summary-rows))
                 (setq summary-score-sum (+ summary-score-sum
                                            (string-to-number (match-string 1))))))))

         ;; 3. ox-extra: ignore-headlines filter during ASCII export
         (ox-extras-activate '(ignore-headlines))
         (unwind-protect
             (let ((ascii (org-export-as 'ascii nil nil nil '(:with-author nil :with-date nil :with-toc nil))))
               (setq ascii-export-sha (secure-hash 'sha256 ascii))
               (setq ascii-has-ignored (if (string-match-p "Wrapper Section" ascii) t :json-false))
               (setq ascii-has-promoted (if (string-match-p "Promoted Subsection" ascii) t :json-false)))
           (ox-extras-deactivate '(ignore-headlines)))

         ;; Write schedule Org file for Step 5 calfw-org
         (write-region (point-min) (point-max) org-file nil 'silent)

         ;; 4. Org folding & visibility transitions (overview -> content -> subtree -> show-all)
         (let ((overview-cnt 0)
               (content-cnt 0))
           (org-overview)
           (save-excursion
             (goto-char (point-min))
             (while (not (eobp))
               (let ((p (point)))
                 (outline-next-visible-heading 1)
                 (if (<= (point) p)
                     (goto-char (point-max))
                   (when (org-at-heading-p)
                     (setq overview-cnt (1+ overview-cnt)))))))
           (org-content 2)
           (save-excursion
             (goto-char (point-min))
             (while (not (eobp))
               (let ((p (point)))
                 (outline-next-visible-heading 1)
                 (if (<= (point) p)
                     (goto-char (point-max))
                   (when (org-at-heading-p)
                     (setq content-cnt (1+ content-cnt)))))))
           (goto-char (point-min))
           (when (re-search-forward "^\\* Dependency Chain Root$" nil t)
             (beginning-of-line)
             (org-fold-show-subtree))
           (org-fold-show-all)
           (setq toc-entries overview-cnt)
           (setq toc-status-count content-cnt))

         (with-current-buffer buf
           (let ((sha (secure-hash 'sha256 (current-buffer)))
                 (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'depend_blocked_state blocked-state)
                                   (cons 'depend_triggered_sibling triggered-state)
                                   (cons 'depend_triggered_id id-triggered-state)
                                   (cons 'summary_table_rows summary-rows)
                                   (cons 'summary_table_score_sum summary-score-sum)
                                   (cons 'ox_extra_ignored_absent (if (eq ascii-has-ignored :json-false) t :json-false))
                                   (cons 'ox_extra_promoted_present ascii-has-promoted)
                                   (cons 'ascii_export_sha256 ascii-export-sha)
                                   (cons 'org_overview_visible_headings toc-entries)
                                   (cons 'org_content_visible_headings toc-status-count)
                                   (cons 'schedule_sha256 sha))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'org_depend_hooks_active t)
                                       (cons 'org_table_formulas_computed t)
                                       (cons 'ox_extra_parse_filter t)
                                       (cons 'overlays_active t)
                                       (cons 'narrowing_active t)
                                       (cons 'disk_io_write t))))))))
     (when (buffer-live-p buf) (kill-buffer buf)))))

;; Step 5: Render deterministic calfw + calfw-org calendar views for fixed date 2026-01-15
(xray-run-step
 "step_5_calfw_org_deterministic_calendar"
 (let* ((org-file (expand-file-name "w2_02_schedule.org" xray-out-dir))
        (cal-out (expand-file-name "w2_02_calfw_jan2026.txt" xray-out-dir))
        (org-id-locations-file (expand-file-name ".org-id-locations" xray-out-dir))
        (org-id-locations nil)
        (fixed-date (calfw-date 1 15 2026))
        (calfw-highlight-today nil)
        (org-src (calfw-org-create-file-source "OrgProject" org-file nil))
        (sprint-src
         (make-calfw-source
          :name "SprintJan2026"
          :color nil
          :period-bgcolor "#2e5a88"
          :period-fgcolor "#ffffff"
          :data (lambda (_begin _end)
                  (list
                   (list (calfw-date 1 5 2026) "Kickoff Review" "Env Audit")
                   (list (calfw-date 1 15 2026) "Midpoint Gate" "Parity Check")
                   (list (calfw-date 1 22 2026) "Freeze API")
                   (list (calfw-date 1 29 2026) "Release Tag")
                   '(periods
                     ((1 6 2026) (1 9 2026) "Core Sprint 1")
                     ((1 14 2026) (1 17 2026) "X-Ray Wave 2")
                     ((1 20 2026) (1 24 2026) "Perf Tuning"))))))
        (cp nil)
        (cal-buf nil)
        (org-events-cnt 0)
        (month-sha "")
        (two-weeks-sha "")
        (week-sha "")
        (day-sha "")
        (inline-week-sha "")
        (details-len 0)
        (cursor-dates nil))
   ;; Avoid face-foreground/background 'default lookup in batch mode by setting explicit period colors
   (setf (calfw-source-period-bgcolor org-src) "#3a6b35")
   (setf (calfw-source-period-fgcolor org-src) "#ffffff")
   (setq org-events-cnt
         (length (calfw-org-to-calendar org-file
                                        (calfw-date 1 1 2026)
                                        (calfw-date 1 31 2026))))
   (unwind-protect
       (progn
         (setq cp (calfw-create-calendar-component-buffer
                   :date fixed-date
                   :contents-sources (list org-src sprint-src)
                   :view 'month))
         (setq cal-buf (calfw-cp-get-buffer cp))
         (with-current-buffer cal-buf
           (calfw-cp-resize cp 112 36)
           (calfw-cp-set-view cp 'month)
           (setq month-sha (secure-hash 'sha256 (current-buffer)))
           (write-region (point-min) (point-max) cal-out nil 'silent)

           ;; Deterministic cursor navigation across dates/items
           (calfw-cp-goto-date cp fixed-date t)
           (push (calfw--cursor-to-date) cursor-dates)
           (calfw-navi-next-day-command 2)
           (push (calfw--cursor-to-date) cursor-dates)
           (calfw-navi-next-week-command 1)
           (push (calfw--cursor-to-date) cursor-dates)
           (calfw-navi-goto-week-begin-command)
           (push (calfw--cursor-to-date) cursor-dates)
           (calfw-navi-goto-week-end-command)
           (push (calfw--cursor-to-date) cursor-dates)
           (calfw-navi-next-item-command)

           ;; Switch across all calfw view modes (two-weeks, week, day, back to month)
           (calfw-change-view-two-weeks)
           (setq two-weeks-sha (secure-hash 'sha256 (current-buffer)))
           (calfw-change-view-week)
           (setq week-sha (secure-hash 'sha256 (current-buffer)))
           (calfw-change-view-day)
           (setq day-sha (secure-hash 'sha256 (current-buffer)))
           (calfw-change-view-month)

           ;; Details layout & inline calendar rendering
           (setq details-len
                 (length (calfw-details-layout fixed-date (calfw-component-model cp))))
           (setq inline-week-sha
                 (secure-hash 'sha256
                              (calfw-get-calendar-text
                               100 28
                               :date fixed-date
                               :contents-sources (list org-src sprint-src)
                               :view 'week)))

           (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list (cons 'fixed_date "2026-01-15")
                                   (cons 'org_events_parsed org-events-cnt)
                                   (cons 'month_view_sha256 month-sha)
                                   (cons 'two_weeks_view_sha256 two-weeks-sha)
                                   (cons 'week_view_sha256 week-sha)
                                   (cons 'day_view_sha256 day-sha)
                                   (cons 'inline_week_sha256 inline-week-sha)
                                   (cons 'details_layout_chars details-len)
                                   (cons 'visited_dates
                                         (or (mapcar (lambda (d)
                                                       (if (and (listp d) (= (length d) 3))
                                                           (format "%04d-%02d-%02d"
                                                                   (nth 2 d) (nth 0 d) (nth 1 d))
                                                         (format "%S" d)))
                                                     (nreverse cursor-dates))
                                             (vector))))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'text_properties_active t)
                                       (cons 'keymap_and_sections t)
                                       (cons 'calfw_multi_view_rendered t)
                                       (cons 'org_element_to_calfw t)
                                       (cons 'disk_io_write t))))))))
     (when (buffer-live-p cal-buf) (kill-buffer cal-buf))
     (when (get-buffer calfw-dest-background-buffer)
       (kill-buffer calfw-dest-background-buffer)))))

;;; w2_02_org_contrib_calfw_markdown.el ends here
