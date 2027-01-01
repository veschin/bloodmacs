;;; p01_org_ql_modern_workflow.el --- Real 5-step Org knowledge base workflow (org + org-ql + org-modern + ox-ascii) -*- lexical-binding: t; -*-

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

;; Scenario-local state shared cleanly across steps 2..5
(defvar xray-org--file (expand-file-name "knowledge_base_xray.org" xray-out-dir))
(defvar xray-org--export-file (expand-file-name "knowledge_base_export.txt" xray-out-dir))
(defvar xray-org--buf nil)

(defun xray-org--generate-document ()
  "Return a deterministic, realistic multi-level Org document string (246 headings)."
  (let* ((domains '((:name "Core Runtime"   :tag "runtime"  :owner "team-runtime")
                    (:name "Compiler Pass"  :tag "compiler" :owner "team-compiler")
                    (:name "Storage Engine" :tag "storage"  :owner "team-storage")
                    (:name "Network Layer"  :tag "network"  :owner "team-net")
                    (:name "Display Engine" :tag "ui"       :owner "team-ui")
                    (:name "Documentation"  :tag "docs"     :owner "team-docs")))
         (epics '("Architecture Pipeline" "Cache Invalidation" "Scheduler Integration"
                  "Telemetry Hooks" "Regression Audit"))
         (states ["TODO" "IN-PROGRESS" "WAITING" "DONE" "CANCELLED" "TODO" "DONE"])
         (prios  ["A" "B" "C" "B" "C" "A" "B"])
         (subtags '("perf" "parity" "safety" "design" "cleanup" "bench" "review"))
         (efforts '("0:30" "1:00" "1:30" "2:00" "3:00"))
         (chunks nil)
         (d-idx 0))
    (push (concat
           "#+TITLE: Isotope Architecture Knowledge Base\n"
           "#+OPTIONS: author:nil date:nil creator:nil email:nil toc:2 tags:t todo:t pri:t H:3 ^:nil\n"
           "#+STARTUP: showall\n"
           "#+TODO: TODO IN-PROGRESS WAITING | DONE CANCELLED\n\n"
           "Overview of engineering epics, task tracking, resource budgets, and verification notes.\n"
           "See [[https://example.org/isotope/overview][Overview Spec]] for architecture boundaries.\n\n")
          chunks)
    (dolist (dom domains)
      (setq d-idx (1+ d-idx))
      (let ((dname (plist-get dom :name))
            (dtag (plist-get dom :tag))
            (owner (plist-get dom :owner)))
        (push (format "* %s :%s:\n" dname dtag) chunks)
        (push (format ":PROPERTIES:\n:ID: KB-D%d\n:OWNER: %s\n:DOMAIN_INDEX: %d\n:END:\n\n"
                      d-idx owner d-idx)
              chunks)
        ;; Summary table with stale 0 subtotals/totals for org-table-recalculate
        (push (format "Domain %d capacity summary (formulas evaluated by `org-table-recalculate`):\n\n" d-idx)
              chunks)
        (push "| Component | Units | UnitCost | Subtotal |\n" chunks)
        (push "|-----------+-------+----------+----------|\n" chunks)
        (dotimes (r 5)
          (let* ((units (+ (* d-idx 2) (* (1+ r) 3)))
                 (cost (+ 10 (* d-idx 5) (* (1+ r) 4))))
            (push (format "| Mod-%d-%d   | %5d | %8d |        0 |\n" d-idx (1+ r) units cost)
                  chunks)))
        (push "|-----------+-------+----------+----------|\n" chunks)
        (push "| Total     |     0 |          |        0 |\n" chunks)
        (push "#+TBLFM: $4=$2*$3::@>$2=vsum(@I..@II)::@>$4=vsum(@I..@II)\n\n" chunks)
        (let ((e-idx 0))
          (dolist (ename epics)
            (setq e-idx (1+ e-idx))
            (push (format "** Epic %d.%d: %s\n" d-idx e-idx ename) chunks)
            (push (format ":PROPERTIES:\n:ID: KB-D%d-E%d\n:OWNER: %s\n:MILESTONE: M%d\n:END:\n\n"
                          d-idx e-idx owner (1+ (mod (+ d-idx e-idx) 4)))
                  chunks)
            (push (format "Tracking deliverables for %s in %s. Reference [[https://example.org/spec/d%d/e%d][Spec D%d-E%d]].\n\n"
                          ename dname d-idx e-idx d-idx e-idx)
                  chunks)
            (push (format "#+begin_src emacs-lisp\n(defun kb-check-d%d-e%d (x)\n  \"Validate metric X for %s.\"\n  (and (numberp x) (>= x %d)))\n#+end_src\n\n"
                          d-idx e-idx ename (+ (* d-idx 10) e-idx))
                  chunks)
            (dotimes (t-idx 7)
              (let* ((seq (+ (* (1- d-idx) 35) (* (1- e-idx) 7) t-idx))
                     (st (aref states (mod seq (length states))))
                     (pr (aref prios (mod (+ seq d-idx) (length prios))))
                     (stag (nth (mod (+ seq e-idx) (length subtags)) subtags))
                     (eff (nth (mod (+ seq d-idx e-idx) (length efforts)) efforts))
                     (month (1+ (mod seq 6)))
                     (day (1+ (mod (* seq 3) 27)))
                     (plan-kw (cond
                               ((string= st "DONE") "CLOSED")
                               ((= (mod t-idx 3) 0) "DEADLINE")
                               (t "SCHEDULED"))))
                (push (format "*** %s [#%s] Task %03d: %s step %d :%s:\n"
                              st pr (1+ seq) ename (1+ t-idx) stag)
                      chunks)
                (push (format "%s: <%04d-%02d-%02d Mon>\n" plan-kw 2026 month day) chunks)
                (push (format ":PROPERTIES:\n:ID: KB-T%03d\n:OWNER: %s\n:EFFORT: %s\n:SCORE: %d\n:END:\n"
                              (1+ seq) owner eff (* (1+ (mod seq 9)) 5))
                      chunks)
                (push (format "Verify invariant for %s task %03d with zero regressions.\n" dtag (1+ seq))
                      chunks)
                (push "- [X] Capture baseline metric\n- [-] Validate edge-case behavior\n- [ ] Record final signoff\n\n"
                      chunks)))))))
    (apply #'concat (nreverse chunks))))

(defun xray-org--count-prop-runs (prop limit)
  "Count contiguous non-nil runs of text property PROP up to LIMIT."
  (let ((pos (point-min))
        (end (min (point-max) limit))
        (cnt 0))
    (while (< pos end)
      (let ((val (get-text-property pos prop))
            (nxt (or (next-single-property-change pos prop nil end) end)))
        (when val (setq cnt (1+ cnt)))
        (setq pos nxt)))
    cnt))

(defun xray-org--count-folded-headings ()
  "Count headings whose immediately following body newline or char is invisible."
  (let ((folded 0)
        (total 0))
    (save-excursion
      (goto-char (point-min))
      (while (re-search-forward "^\\*+ " nil t)
        (setq total (1+ total))
        (let ((eol (line-end-position)))
          (when (and (< eol (point-max))
                     (org-invisible-p eol))
            (setq folded (1+ folded))))))
    (cons folded total)))

;; Step 1: Load real Org + org-ql + org-modern + ox-ascii stack
(xray-run-step
 "step_1_load_org_stack"
 (let ((before-feats (length features)))
   (require 'org)
   (require 'org-table)
   (require 'org-modern)
   (require 'org-ql)
   (require 'ox-ascii)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 (max 0 (- after-feats before-feats))))))
     (list
      (cons 'contract
            (list
             (cons 'org_loaded (if (featurep 'org) t :json-false))
             (cons 'org_version (if (fboundp 'org-version) (org-version) "unknown"))
             (cons 'org_ql_loaded (if (featurep 'org-ql) t :json-false))
             (cons 'org_modern_loaded (if (featurep 'org-modern) t :json-false))
             (cons 'ox_ascii_loaded (if (featurep 'ox-ascii) t :json-false))
             (cons 'features_added (- after-feats before-feats))))
      (cons 'data_shape
            (list
             (cons 'features_added_count (- after-feats before-feats))
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Generate a 246-heading realistic .org file, open in org-mode + org-modern-mode + font-lock-ensure
(xray-run-step
 "step_2_build_open_large_org"
 (let ((content (xray-org--generate-document))
       (enable-local-variables nil))
   (with-temp-file xray-org--file
     (insert content))
   (when (buffer-live-p xray-org--buf)
     (kill-buffer xray-org--buf))
   (setq xray-org--buf (generate-new-buffer "*xray-org-kb*"))
   (with-current-buffer xray-org--buf
     (insert-file-contents xray-org--file)
     (org-mode)
     (org-modern-mode 1)
     (font-lock-ensure)
     (goto-char (point-min))
     (let* ((sha (secure-hash 'sha256 (current-buffer)))
            (display-runs (xray-org--count-prop-runs 'display 15000))
            (invis-runs (xray-org--count-prop-runs 'invisible 15000))
            (heading-cnt (length (org-map-entries (lambda () t))))
            (table-cnt (let ((c 0)) (org-table-map-tables (lambda () (setq c (1+ c))) t 'org) c))
            (src-cnt (save-excursion
                       (goto-char (point-min))
                       (let ((c 0))
                         (while (re-search-forward "^#\\+begin_src " nil t) (setq c (1+ c)))
                         c)))
            (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list
                        (cons 'org_modern_active (if (bound-and-true-p org-modern-mode) t :json-false))
                        (cons 'headings_count heading-cnt)
                        (cons 'tables_count table-cnt)
                        (cons 'src_blocks_count src-cnt)
                        (cons 'display_prop_runs_15k display-runs)
                        (cons 'invisible_prop_runs_15k invis-runs)
                        (cons 'org_file_bytes (string-bytes content))
                        (cons 'org_file_sha256 sha))))
       (setcdr (assq 'data_shape snap)
               (append (cdr (assq 'data_shape snap))
                       (list
                        (cons 'headings_count heading-cnt)
                        (cons 'tables_count table-cnt)
                        (cons 'src_blocks_count src-cnt))))
       (append snap
               (list (cons 'invariants
                           (list
                            (cons 'text_properties_active t)
                            (cons 'font_lock_active t)
                            (cons 'org_modern_styling t)
                            (cons 'disk_io_write t)
                            (cons 'disk_io_read t)))))))))

;; Step 3: Outline folding/visibility transitions + real Org table alignment & formula recalculation
(xray-run-step
 "step_3_outline_fold_and_table_recalc"
 (with-current-buffer xray-org--buf
   (org-fold-show-all)
   (let ((folded-before (xray-org--count-folded-headings)))
     (org-cycle-overview)
     (let ((folded-overview (xray-org--count-folded-headings)))
       (goto-char (point-min))
       (re-search-forward "^\\* Core Runtime" nil t)
       (beginning-of-line)
       (org-cycle)
       (let ((folded-after-cycle (xray-org--count-folded-headings)))
         (org-fold-show-all)
         (org-table-recalculate-buffer-tables)
         (let ((table-totals nil)
               (recalc-count 0))
           (org-table-map-tables
            (lambda ()
              (setq recalc-count (1+ recalc-count))
              (let* ((rows (cl-remove 'hline (org-table-to-lisp)))
                     (last-row (car (last rows))))
                (push (list (cons 'table_index recalc-count)
                            (cons 'label (nth 0 last-row))
                            (cons 'units_sum (nth 1 last-row))
                            (cons 'subtotal_sum (nth 3 last-row)))
                      table-totals)))
            t 'org)
           (setq table-totals (nreverse table-totals))
           (let ((level-counts
                  (let ((l1 0) (l2 0) (l3 0))
                    (org-map-entries
                     (lambda ()
                       (pcase (org-current-level)
                         (1 (setq l1 (1+ l1)))
                         (2 (setq l2 (1+ l2)))
                         (3 (setq l3 (1+ l3))))))
                    (list (cons 'level_1 l1) (cons 'level_2 l2) (cons 'level_3 l3))))
                 (snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'heading_levels level-counts)
                              (cons 'folded_before_overview (car folded-before))
                              (cons 'folded_after_overview (car folded-overview))
                              (cons 'folded_after_cycle (car folded-after-cycle))
                              (cons 'headings_scanned (cdr folded-overview))
                              (cons 'tables_recalculated recalc-count)
                              (cons 'table_totals table-totals))))
             (append snap
                     (list (cons 'invariants
                                 (list
                                  (cons 'outline_folding_active t)
                                  (cons 'org_table_calc_recalc t)
                                  (cons 'text_properties_active t)
                                  (cons 'regex_engine_used t))))))))))))

;; Step 4: Real org-ql-select queries (TODO, tags, heading regexp, priority, level, children, sorting)
(xray-run-step
 "step_4_org_ql_queries"
 (with-current-buffer xray-org--buf
   (let* ((buf xray-org--buf)
          (heading-fn (lambda () (substring-no-properties (org-get-heading t t t t))))
          (q1-todo-a
           (org-ql-select buf
             '(and (todo "TODO" "IN-PROGRESS") (priority "A"))
             :action 'element
             :sort '(todo priority)))
          (q1-titles (mapcar (lambda (el) (substring-no-properties (org-element-property :raw-value el)))
                             q1-todo-a))
          (q2-runtime-compiler
           (sort (org-ql-select buf
                   '(and (or (tags "runtime") (tags "compiler")) (level 3))
                   :action heading-fn)
                 #'string<))
          (q3-regexp
           (sort (org-ql-select buf
                   '(heading-regexp "Pipeline\\|Cache\\|Scheduler")
                   :action heading-fn)
                 #'string<))
          (q4-done-effort
           (sort (org-ql-select buf
                   '(and (done) (property "EFFORT" "2:00"))
                   :action heading-fn)
                 #'string<))
          (q5-prio-ge-b
           (org-ql-select buf
             '(and (todo "TODO" "WAITING") (priority >= "B"))
             :action 'element
             :sort '(todo priority)))
          (q5-titles (mapcar (lambda (el) (substring-no-properties (org-element-property :raw-value el)))
                             q5-prio-ge-b))
          (q6-epics-with-todo-a
           (sort (org-ql-select buf
                   '(and (level 2) (children (and (todo "TODO") (priority "A"))))
                   :action heading-fn)
                 #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'q1_todo_prio_a_count (length q1-titles))
             (cons 'q1_todo_prio_a_sample (cl-subseq q1-titles 0 (min 5 (length q1-titles))))
             (cons 'q2_runtime_or_compiler_l3_count (length q2-runtime-compiler))
             (cons 'q2_runtime_or_compiler_l3_sample (cl-subseq q2-runtime-compiler 0 (min 5 (length q2-runtime-compiler))))
             (cons 'q3_heading_regexp_count (length q3-regexp))
             (cons 'q3_heading_regexp_sample (cl-subseq q3-regexp 0 (min 5 (length q3-regexp))))
             (cons 'q4_done_effort_2h_count (length q4-done-effort))
             (cons 'q4_done_effort_2h_sample (cl-subseq q4-done-effort 0 (min 5 (length q4-done-effort))))
             (cons 'q5_todo_waiting_prio_ge_b_count (length q5-titles))
             (cons 'q5_todo_waiting_prio_ge_b_sample (cl-subseq q5-titles 0 (min 5 (length q5-titles))))
             (cons 'q6_epics_with_todo_a_count (length q6-epics-with-todo-a))
             (cons 'q6_epics_with_todo_a_sample (cl-subseq q6-epics-with-todo-a 0 (min 5 (length q6-epics-with-todo-a))))))
      (cons 'data_shape
            (list
             (cons 'queries_executed 6)
             (cons 'total_matches (+ (length q1-titles)
                                     (length q2-runtime-compiler)
                                     (length q3-regexp)
                                     (length q4-done-effort)
                                     (length q5-titles)
                                     (length q6-epics-with-todo-a)))))
      (cons 'invariants
            (list
             (cons 'org_ql_queries_active t)
             (cons 'org_element_parsing t)
             (cons 'regex_engine_used t)
             (cons 'byte_compile_action_used t)))))))

;; Step 5: Deterministic Org ASCII export via ox-ascii, save to xray-out-dir, hash & cleanup
(xray-run-step
 "step_5_org_export_and_save"
 (unwind-protect
     (with-current-buffer xray-org--buf
       (let* ((org-export-with-author nil)
              (org-export-with-date nil)
              (org-export-with-creator nil)
              (org-export-with-email nil)
              (org-export-with-timestamps t)
              (org-export-time-stamp-file nil)
              (org-export-use-babel nil)
              (org-ascii-charset 'ascii)
              (org-ascii-text-width 78)
              (exported
               (org-export-as
                'ascii nil nil nil
                '(:with-author nil
                  :with-date nil
                  :with-creator nil
                  :with-email nil
                  :time-stamp-file nil
                  :with-toc 2
                  :with-tags t
                  :with-todo-keywords t
                  :with-priority t
                  :with-sub-superscripts nil))))
         (with-temp-file xray-org--export-file
           (insert exported))
         (let* ((byte-len (string-bytes exported))
                (line-cnt (with-temp-buffer
                            (insert exported)
                            (count-lines (point-min) (point-max))))
                (sha (secure-hash 'sha256 exported))
                (excerpt (replace-regexp-in-string
                          "[\n\r\t]+" " "
                          (substring exported 0 (min 220 (length exported)))))
                (has-total (if (string-match-p "^[| ]*Total " exported) t :json-false)))
           (list
            (cons 'contract
                  (list
                   (cons 'export_backend "ascii")
                   (cons 'export_bytes byte-len)
                   (cons 'export_lines line-cnt)
                   (cons 'export_contains_table_total has-total)
                   (cons 'export_excerpt excerpt)
                   (cons 'export_sha256 sha)))
            (cons 'data_shape
                  (list
                   (cons 'export_bytes byte-len)
                   (cons 'export_lines line-cnt)))
            (cons 'invariants
                  (list
                   (cons 'org_export_transcoder_used t)
                   (cons 'org_element_parsing t)
                   (cons 'disk_io_write t)
                   (cons 'deterministic_no_timestamps t)))))))
   (when (buffer-live-p xray-org--buf)
     (kill-buffer xray-org--buf))))
;;; p01_org_ql_modern_workflow.el ends here
