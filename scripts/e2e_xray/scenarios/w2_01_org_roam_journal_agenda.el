;;; w2_01_org_roam_journal_agenda.el --- Real 5-step Org-roam, org-journal, org-super-agenda, org-edna, and org-appear workflow -*- lexical-binding: t; -*-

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

;; Isolate all directories and caches strictly inside xray-out-dir
(defvar xray-w2-roam-dir (expand-file-name "roam" xray-out-dir))
(defvar xray-w2-roam-db (expand-file-name "org-roam.db" xray-out-dir))
(defvar xray-w2-journal-dir (expand-file-name "journal" xray-out-dir))
(defvar xray-w2-id-loc-file (expand-file-name "org-id-locations" xray-out-dir))
(defvar xray-w2-journal-cache (expand-file-name "org-journal.cache" xray-out-dir))
(defvar xray-w2-persist-dir (expand-file-name "org-persist" xray-out-dir))
(defvar xray-w2-roam-files nil)

(setq user-emacs-directory (file-name-as-directory (expand-file-name "emacs-user" xray-out-dir))
      org-id-locations-file xray-w2-id-loc-file
      org-persist-directory xray-w2-persist-dir
      org-roam-directory xray-w2-roam-dir
      org-roam-db-location xray-w2-roam-db
      org-roam-node-default-sort nil
      org-roam-list-files-commands nil
      org-journal-dir xray-w2-journal-dir
      org-journal-enable-cache nil
      org-journal-find-file-fn #'find-file
      org-journal-find-file #'find-file
      org-journal-date-format "%Y-%m-%d %A"
      org-journal-search-result-date-format "%Y-%m-%d"
      org-super-agenda-date-format "%Y-%m-%d"
      org-edna-prompt-for-archive nil
      org-log-done nil
      org-agenda-tags-column -75
      org-todo-keywords '((sequence "TODO(t)" "NEXT(n)" "IN-PROGRESS(p)" "WAITING(w)" "|" "DONE(d)" "CANCELLED(c)")))

(defun xray-w2--reset-dir (dir)
  "Recreate DIR cleanly inside `xray-out-dir'."
  (when (file-directory-p dir)
    (delete-directory dir t))
  (make-directory dir t))

(defun xray-w2--note-id (n)
  "Return deterministic UUID string for note index N."
  (format "10000000-0000-4000-8000-%012d" n))

(defun xray-w2--heading-id (n)
  "Return deterministic UUID string for headline node index N."
  (format "20000000-0000-4000-8000-%012d" n))

(defun xray-w2--generate-roam-notes ()
  "Create 15 deterministic interconnected Org-roam notes in `xray-w2-roam-dir'."
  (let* ((specs
          '((1  "01_architecture_hub"    "Architecture Hub"        "arch hub core"         "hub-01"   "core"    "TODO"        "A" "0:30" "2026-06-12" "team-arch"    "https://example.org/spec/01")
            (2  "02_vm_dispatch_core"    "VM Dispatch Core"        "arch runtime vm"       "vm-core"  "core"    "NEXT"        "A" "1:30" "2026-06-13" "team-runtime" "https://example.org/spec/02")
            (3  "03_gc_write_barrier"    "GC Write Barrier"        "arch memory gc"        "gc-wb"    "core"    "IN-PROGRESS" "B" "2:00" "2026-06-14" "team-runtime" nil)
            (4  "04_redisplay_pipeline"  "Redisplay Pipeline"      "ui display perf"       "disp-04"  "display" "TODO"        "B" "0:45" "2026-06-15" "team-ui"      nil)
            (5  "05_edna_pipeline"       "Edna Workflow Pipeline"  "workflow edna gate"    "edna-05"  "tooling" "WAITING"     "B" "1:00" "2026-06-16" "team-tooling" nil)
            (6  "06_blocker_dep"         "Blocker Dependency Gate" "workflow gate dep"     "dep-06"   "tooling" "TODO"        "A" "0:20" "2026-06-12" "team-tooling" nil)
            (7  "07_cascade_target"      "Cascade Schedule Target" "workflow target"       "targ-07"  "tooling" "TODO"        "C" "1:15" "2026-06-18" "team-tooling" nil)
            (8  "08_sqlite_storage"      "SQLite Index Storage"    "storage db perf"       "db-08"    "core"    "DONE"        "B" "0:40" "2026-06-11" "team-storage" "https://example.org/spec/08")
            (9  "09_gap_buffer_model"    "Gap Buffer Invariants"   "core buffer text"      "gap-09"   "core"    "TODO"        "A" "2:30" "2026-06-14" "team-runtime" nil)
            (10 "10_syntax_table_scan"   "Syntax Table Scanner"    "parser text perf"      "ppss-10"  "core"    "NEXT"        "B" "0:50" "2026-06-17" "team-runtime" nil)
            (11 "11_overlay_intervals"   "Overlay Interval Tree"   "ui text memory"        "ov-11"    "display" "WAITING"     "C" "1:45" "2026-06-19" "team-ui"      nil)
            (12 "12_font_lock_regions"   "Font Lock Region Cache"  "ui fontlock"           "fl-12"    "display" "DONE"        "B" "0:35" "2026-06-10" "team-ui"      nil)
            (13 "13_super_agenda_views"  "Super Agenda Views"      "agenda workflow"       "sa-13"    "tooling" "TODO"        "B" "0:25" "2026-06-15" "team-tooling" nil)
            (14 "14_journal_carryover"   "Journal Daily Review"    "journal workflow"      "jr-14"    "tooling" "NEXT"        "C" "0:45" "2026-06-20" "team-docs"    nil)
            (15 "15_release_checklist"   "Release Parity Gate"     "arch release qa"       "rel-15"   "quality" "TODO"        "A" "3:00" "2026-06-21" "team-qa"      "https://example.org/spec/15")))
         (files nil))
    (dolist (sp specs)
      (cl-destructuring-bind (idx slug title ftags alias agroup state prio eff date owner ref) sp
        (let* ((fpath (expand-file-name (concat slug ".org") xray-w2-roam-dir))
               (fid (xray-w2--note-id idx))
               (hid (xray-w2--heading-id idx))
               (next1 (1+ (mod idx 15)))
               (next2 (1+ (mod (+ idx 2) 15)))
               (hub-link (if (= idx 1) (xray-w2--note-id 2) (xray-w2--note-id 1)))
               (hub-label (if (= idx 1) "VM Dispatch Core" "Architecture Hub"))
               (tag-str (mapconcat #'identity (split-string ftags " " t) ":"))
               (is-edna-pipe (= idx 5))
               (is-blocker (= idx 6))
               (is-cascade (= idx 7)))
          (with-temp-file fpath
            (insert ":PROPERTIES:\n")
            (insert (format ":ID: %s\n" fid))
            (insert (format ":ROAM_ALIASES: \"%s\" \"note-%02d\"\n" alias idx))
            (when ref
              (insert (format ":ROAM_REFS: %s\n" ref)))
            (insert (format ":AGENDA-GROUP: %s\n" agroup))
            (insert (format ":OWNER: %s\n" owner))
            (insert ":END:\n")
            (insert (format "#+title: %s\n" title))
            (insert (format "#+filetags: :%s:\n" tag-str))
            (insert "#+TODO: TODO NEXT IN-PROGRESS WAITING | DONE CANCELLED\n\n")
            (insert (format "Overview for *%s* covering /deterministic/ invariants and ~%s~ contracts with \\alpha and \\lambda symbols.\n"
                            title slug))
            (insert (format "Primary cross-links: [[id:%s][%s]], [[id:%s][Link Target %02d]], [[id:%s][Link Target %02d]].\n"
                            hub-link hub-label
                            (xray-w2--note-id next1) next1
                            (xray-w2--note-id next2) next2))
            (when (/= idx 1)
              (insert "Reference spec: [[https://example.org/spec/01][Architecture Spec 01]] and [[id:10000000-0000-4000-8000-000000000002][VM Dispatch Core]].\n"))
            (insert "\n")
            ;; Headline-level Org-roam node with Edna/Agenda metadata
            (cond
             (is-edna-pipe
              (insert (format "* TODO [#%s] Pipeline Gate Alpha :%s:\n" prio (car (split-string ftags " " t))))
              (insert (format "SCHEDULED: <%s Tue>\n" date))
              (insert ":PROPERTIES:\n")
              (insert (format ":ID: %s\n" hid))
              (insert (format ":OWNER: %s\n" owner))
              (insert (format ":EFFORT: %s\n" eff))
              (insert ":STAGE: 1\n")
              (insert (format ":BLOCKER: ids(\"%s\") !done?\n" (xray-w2--heading-id 6)))
              (insert (format ":TRIGGER: next-sibling todo!(NEXT) set-priority!(\"A\") tag!(\":active:ready:\") ids(\"%s\") scheduled!(\"+2d\") set-property!(\"STAGE\" inc) chain!(\"OWNER\")\n"
                              (xray-w2--heading-id 7)))
              (insert ":END:\n")
              (insert (format "Coordinated gate depending on [[id:%s][Blocker Dependency Gate]] and triggering [[id:%s][Cascade Schedule Target]].\n\n"
                              (xray-w2--heading-id 6) (xray-w2--heading-id 7)))
              (insert "* TODO [#C] Pipeline Follow-up Beta :tooling:\n")
              (insert (format "SCHEDULED: <%s Fri>\n" "2026-06-19"))
              (insert ":PROPERTIES:\n")
              (insert ":EFFORT: 0:45\n")
              (insert ":STAGE: 1\n")
              (insert ":END:\n")
              (insert "Follow-up task updated automatically by Edna trigger when Alpha completes.\n"))
             (is-blocker
              (insert (format "* TODO [#%s] Upstream Blocker Gate :gate:tooling:\n" prio))
              (insert (format "DEADLINE: <%s Fri>\n" date))
              (insert ":PROPERTIES:\n")
              (insert (format ":ID: %s\n" hid))
              (insert (format ":OWNER: %s\n" owner))
              (insert (format ":EFFORT: %s\n" eff))
              (insert ":END:\n")
              (insert (format "Must complete before [[id:%s][Pipeline Gate Alpha]] can close.\n"
                              (xray-w2--heading-id 5))))
             (is-cascade
              (insert (format "* TODO [#%s] Downstream Cascade Target :workflow:\n" prio))
              (insert "SCHEDULED: <2026-06-18 Thu>\n")
              (insert ":PROPERTIES:\n")
              (insert (format ":ID: %s\n" hid))
              (insert ":STAGE: 1\n")
              (insert (format ":EFFORT: %s\n" eff))
              (insert ":END:\n")
              (insert "Receives schedule shift, stage increment, and owner chaining from Edna.\n"))
             (t
              (insert (format "* %s [#%s] %s Deliverable :%s:\n"
                              state prio title (car (split-string ftags " " t))))
              (insert (format "%s: <%s Mon>\n"
                              (if (= (mod idx 2) 0) "DEADLINE" "SCHEDULED")
                              date))
              (insert ":PROPERTIES:\n")
              (insert (format ":ID: %s\n" hid))
              (insert (format ":OWNER: %s\n" owner))
              (insert (format ":EFFORT: %s\n" eff))
              (insert (format ":STAGE: %d\n" (1+ (mod idx 3))))
              (insert ":END:\n")
              (insert (format "Detailed implementation note for =%s= linking to [[id:%s][Architecture Hub]] and [[id:%s][Release Parity Gate]].\n"
                              slug (xray-w2--note-id 1) (xray-w2--note-id 15))))))
          (push fpath files))))
    (sort files #'string<)))

;; Step 1: Load org-roam, org-super-agenda, org-journal, org-appear, org-edna
(xray-run-step
 "step_1_load_org_roam_ecosystem"
 (let ((before-feats (length features)))
   (require 'org-roam)
   (require 'org-super-agenda)
   (require 'org-journal)
   (require 'org-appear)
   (require 'org-edna)
   ;; Re-assert isolated paths after package defconsts/defcustoms load
   (setq user-emacs-directory (file-name-as-directory (expand-file-name "emacs-user" xray-out-dir))
         org-id-locations-file xray-w2-id-loc-file
         org-persist-directory xray-w2-persist-dir
         org-roam-directory xray-w2-roam-dir
         org-roam-db-location xray-w2-roam-db
         org-roam-node-default-sort nil
         org-roam-list-files-commands nil
         org-journal-dir xray-w2-journal-dir
         org-journal--cache-file xray-w2-journal-cache
         org-journal-enable-cache nil
         org-journal-find-file-fn #'find-file
         org-journal-find-file #'find-file
         org-journal-date-format "%Y-%m-%d %A"
         org-journal-search-result-date-format "%Y-%m-%d"
         org-super-agenda-date-format "%Y-%m-%d"
         org-edna-prompt-for-archive nil
         org-log-done nil
         org-agenda-tags-column -75)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'org_roam_loaded (if (featurep 'org-roam) t :json-false))
             (cons 'org_super_agenda_loaded (if (featurep 'org-super-agenda) t :json-false))
             (cons 'org_journal_loaded (if (featurep 'org-journal) t :json-false))
             (cons 'org_appear_loaded (if (featurep 'org-appear) t :json-false))
             (cons 'org_edna_loaded (if (featurep 'org-edna) t :json-false))
             (cons 'emacsql_loaded (if (featurep 'emacsql) t :json-false))
             (cons 'magit_section_loaded (if (featurep 'magit-section) t :json-false))
             (cons 'org_version (if (fboundp 'org-version) (org-version) "unknown"))
             (cons 'features_added delta)))
      (cons 'data_shape
            (list
             (cons 'features_added_count delta)
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)
             (cons 'sqlite_builtin_available (if (and (fboundp 'sqlite-available-p) (sqlite-available-p)) t :json-false))))))))

;; Step 2: Create 15 interconnected Org-roam notes, sync SQLite DB, query nodes/backlinks/reflinks, render *org-roam*
(xray-run-step
 "step_2_roam_notes_db_sync_and_queries"
 (org-roam-db--close-all)
 (xray-w2--reset-dir xray-w2-roam-dir)
 (when (file-exists-p xray-w2-roam-db)
   (delete-file xray-w2-roam-db))
 (setq xray-w2-roam-files (xray-w2--generate-roam-notes))
 (org-roam-db-sync t)
 (org-roam-update-org-id-locations)
 (let* ((files-cnt (caar (org-roam-db-query [:select (funcall count) :from files])))
        (nodes-cnt (caar (org-roam-db-query [:select (funcall count) :from nodes])))
        (links-cnt (caar (org-roam-db-query [:select (funcall count) :from links])))
        (tags-cnt (caar (org-roam-db-query [:select (funcall count) :from tags])))
        (aliases-cnt (caar (org-roam-db-query [:select (funcall count) :from aliases])))
        (refs-cnt (caar (org-roam-db-query [:select (funcall count) :from refs])))
        (all-nodes (org-roam-node-list))
        (org-roam-node-display-template "${title:30} ${tags:18} ${todo:8}")
        (completions (org-roam-node-read--completions
                      nil
                      (lambda (a b) (string< (car a) (car b)))))
        (hub-node (org-roam-node-from-id (xray-w2--note-id 1)))
        (alias-node (org-roam-node-from-title-or-alias "vm-core"))
        (ref-node (org-roam-node-from-ref "https://example.org/spec/01"))
        (backlinks (org-roam-backlinks-get hub-node))
        (uniq-backlinks (org-roam-backlinks-get hub-node :unique t))
        (reflinks (org-roam-reflinks-get hub-node))
        (roam-buf (get-buffer-create org-roam-buffer))
        (sample-titles (mapcar (lambda (c) (substring-no-properties (car c)))
                               (cl-subseq completions 0 (min 6 (length completions)))))
        (backlink-sources (sort (mapcar (lambda (bl)
                                          (org-roam-node-title (org-roam-backlink-source-node bl)))
                                        uniq-backlinks)
                                #'string<)))
   (with-current-buffer roam-buf
     (setq-local org-roam-buffer-current-node hub-node)
     (setq-local org-roam-buffer-current-directory xray-w2-roam-dir)
     (org-roam-buffer-render-contents)
     (let* ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000))))
            (sha (secure-hash 'sha256 (current-buffer))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list
                        (cons 'db_files_count files-cnt)
                        (cons 'db_nodes_count nodes-cnt)
                        (cons 'db_links_count links-cnt)
                        (cons 'db_tags_count tags-cnt)
                        (cons 'db_aliases_count aliases-cnt)
                        (cons 'db_refs_count refs-cnt)
                        (cons 'node_list_entries (length all-nodes))
                        (cons 'completions_count (length completions))
                        (cons 'sample_completions sample-titles)
                        (cons 'alias_lookup_id (and alias-node (org-roam-node-id alias-node)))
                        (cons 'ref_lookup_id (and ref-node (org-roam-node-id ref-node)))
                        (cons 'hub_backlinks_count (length backlinks))
                        (cons 'hub_unique_backlinks_count (length uniq-backlinks))
                        (cons 'hub_reflinks_count (length reflinks))
                        (cons 'backlink_sources_sample (cl-subseq backlink-sources 0 (min 8 (length backlink-sources))))
                        (cons 'roam_buffer_sha256 sha))))
       (setcdr (assq 'data_shape snap)
               (append (cdr (assq 'data_shape snap))
                       (list
                        (cons 'db_nodes_count nodes-cnt)
                        (cons 'db_links_count links-cnt))))
       (append snap
               (list (cons 'invariants
                           (list
                            (cons 'sqlite_db_synced t)
                            (cons 'org_element_ast_parsed t)
                            (cons 'magit_section_rendered t)
                            (cons 'text_properties_active t)
                            (cons 'disk_io_write t)
                            (cons 'disk_io_read t)))))))))

;; Step 3: Create 7 deterministic org-journal entries, navigate, and run org-journal search
(xray-run-step
 "step_3_org_journal_entries_and_search"
 (xray-w2--reset-dir xray-w2-journal-dir)
 (org-journal-invalidate-cache)
 (let ((days '(10 11 12 13 14 15 16))
       (created-bufs nil)
       (nav-next-title nil)
       (nav-prev-title nil))
   (dolist (d days)
     (let ((tm (encode-time 0 0 12 d 6 2026))
           (note-idx (1+ (mod d 15))))
       ;; Pass fixed time and no-timestamp=t for 100% deterministic content
       (org-journal-new-entry nil tm t)
       (push (current-buffer) created-bufs)
       (insert (format "TODO Review [[id:%s][Note %02d]] invariant :sprint1:\n"
                       (xray-w2--note-id note-idx) note-idx))
       (insert (format "** DONE Verify checkpoint D%02d :qa:\n" d))
       (insert (format "Captured telemetry note for day 2026-06-%02d.\n" d))
       (insert (format "** TODO Follow-up audit task %02d :review:\n" d))
       (insert (format "Cross-check [[id:%s][Architecture Hub]] dependencies.\n"
                       (xray-w2--note-id 1)))
       (save-buffer)))
   (let* ((jfiles (sort (org-journal--list-files) #'string<))
          (jdates (org-journal--list-dates))
          (mid-file (nth 2 jfiles))
          (start-tm (time-convert (encode-time 0 0 0 1 6 2026) 'list))
          (end-tm (time-convert (encode-time 0 0 0 30 6 2026) 'list)))
     ;; Navigate next/previous in org-journal-mode
     (with-current-buffer (find-file-noselect mid-file)
       (org-journal-mode)
       (goto-char (point-min))
       (org-journal-next-entry)
       (save-excursion
         (goto-char (point-min))
         (setq nav-next-title (buffer-substring-no-properties (point-min) (line-end-position))))
       (org-journal-previous-entry)
       (save-excursion
         (goto-char (point-min))
         (setq nav-prev-title (buffer-substring-no-properties (point-min) (line-end-position)))))
     ;; Run org-journal search over fixed June 2026 window
     (let ((inhibit-message t))
       (org-journal--search-by-string "TODO" start-tm end-tm))
     (with-current-buffer (get-buffer org-journal--search-buffer)
       (let* ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000))))
              (sha (secure-hash 'sha256 (current-buffer)))
              (matches (save-excursion
                         (goto-char (point-min))
                         (let ((c 0))
                           (while (re-search-forward "^2026-06-" nil t)
                             (setq c (1+ c)))
                           c))))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list
                          (cons 'journal_files_count (length jfiles))
                          (cons 'journal_dates_count (length jdates))
                          (cons 'journal_dates_sorted (mapcar (lambda (dt) (format "%04d-%02d-%02d" (nth 2 dt) (nth 0 dt) (nth 1 dt))) jdates))
                          (cons 'nav_next_heading nav-next-title)
                          (cons 'nav_prev_heading nav-prev-title)
                          (cons 'search_matches_count matches)
                          (cons 'search_buffer_sha256 sha))))
         (dolist (b created-bufs)
           (when (buffer-live-p b) (kill-buffer b)))
         (append snap
                 (list (cons 'invariants
                             (list
                              (cons 'org_journal_mode_active t)
                              (cons 'text_properties_active t)
                              (cons 'buttons_active t)
                              (cons 'disk_io_write t)
                              (cons 'disk_io_read t))))))))))

;; Step 4: Run org-super-agenda grouping passes over the 15 Org-roam files
(xray-run-step
 "step_4_org_super_agenda_grouping"
 (let ((org-agenda-files xray-w2-roam-files)
       (org-agenda-sticky nil)
       (org-agenda-window-setup 'current-window)
       (org-super-agenda-groups
        '((:name "Critical Priority A"
                 :priority "A"
                 :order 1)
          (:order-multi (2 (:name "Architecture & Core"
                                  :and (:tag "arch" :todo ("TODO" "NEXT")))
                           (:name "Blocked / Waiting"
                                  :todo "WAITING")
                           (:name "Scheduled Before Mid-June"
                                  :scheduled (before "2026-06-16"))))
          (:name "Quick Tasks (<1h)"
                 :effort< "1:00"
                 :order 3)
          (:auto-group t :order 4)
          (:auto-tags t :order 5)
          (:discard (:todo "DONE"))))
       (pass1-sections nil)
       (pass2-sections nil))
   (org-super-agenda-mode 1)
   ;; Pass 1: custom groups + :order-multi + :auto-group + :auto-tags + :discard
   (org-tags-view nil "LEVEL>=1")
   (with-current-buffer "*Org Agenda*"
     (save-excursion
       (goto-char (point-min))
       (while (not (eobp))
         (when (get-text-property (point) 'org-super-agenda-header)
           (push (string-trim (buffer-substring-no-properties (line-beginning-position) (line-end-position)))
                 pass1-sections))
         (forward-line 1)))
     (setq pass1-sections (nreverse pass1-sections))
     (let* ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000))))
            (pass1-sha (secure-hash 'sha256 (current-buffer)))
            (pass1-items (save-excursion
                           (goto-char (point-min))
                           (let ((c 0))
                             (while (not (eobp))
                               (when (get-text-property (point) 'org-marker)
                                 (setq c (1+ c)))
                               (forward-line 1))
                             c))))
       ;; Pass 2: :auto-planning + :auto-priority
       (let ((org-super-agenda-groups
              '((:auto-planning t :order 1)
                (:auto-priority t :order 2)
                (:todo "DONE" :order 9))))
         (org-tags-view nil "LEVEL>=1")
         (with-current-buffer "*Org Agenda*"
           (save-excursion
             (goto-char (point-min))
             (while (not (eobp))
               (when (get-text-property (point) 'org-super-agenda-header)
                 (push (string-trim (buffer-substring-no-properties (line-beginning-position) (line-end-position)))
                       pass2-sections))
               (forward-line 1)))
           (setq pass2-sections (nreverse pass2-sections))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list
                        (cons 'super_agenda_active (if (bound-and-true-p org-super-agenda-mode) t :json-false))
                        (cons 'pass1_sections_count (length pass1-sections))
                        (cons 'pass1_sections pass1-sections)
                        (cons 'pass1_grouped_items pass1-items)
                        (cons 'pass1_agenda_sha256 pass1-sha)
                        (cons 'pass2_sections_count (length pass2-sections))
                        (cons 'pass2_sections_sample (cl-subseq pass2-sections 0 (min 8 (length pass2-sections)))))))
       (setcdr (assq 'data_shape snap)
               (append (cdr (assq 'data_shape snap))
                       (list
                        (cons 'pass1_sections_count (length pass1-sections))
                        (cons 'pass1_grouped_items pass1-items)
                        (cons 'pass2_sections_count (length pass2-sections)))))
       (append snap
               (list (cons 'invariants
                           (list
                            (cons 'org_super_agenda_mode_active t)
                            (cons 'text_properties_active t)
                            (cons 'markers_used t)
                            (cons 'agenda_grouping_active t)))))))))

;; Step 5: Org-edna parsing, blocking/trigger cascades, incremental roam sync, and org-appear cursor toggling
(xray-run-step
 "step_5_org_edna_and_org_appear_workflow"
 (org-edna-mode 1)
 (let* ((edna-forms
         '((action    "ids(\"10000000-0000-4000-8000-000000000107\") todo!(NEXT) scheduled!(\"+2d\") set-property!(\"STAGE\" inc)")
           (action    "next-sibling todo!(NEXT) set-priority!(\"A\") tag!(\":active:ready:\")")
           (condition "ids(\"10000000-0000-4000-8000-000000000106\") !done?")
           (condition "consider(all) children !done?")
           (action    "if children has-tags?(\"gate\") then children todo!(DONE) else self set-property!(\"STATE\" \"open\") endif")
           (action    "relatives(from-top todo-only priority-up) set-effort!(\"1:00\")")))
        (parsed-forms (mapcar (lambda (spec)
                                (let* ((sexp (org-edna-string-form-to-sexp-form (cadr spec) (car spec)))
                                       (lisp (org-edna--expand-sexp-form sexp)))
                                  (list (cons 'kind (symbol-name (car spec)))
                                        (cons 'sexp_len (length sexp))
                                        (cons 'lisp_head (symbol-name (car lisp))))))
                              edna-forms))
        (pipe-file (expand-file-name "05_edna_pipeline.org" xray-w2-roam-dir))
        (dep-file (expand-file-name "06_blocker_dep.org" xray-w2-roam-dir))
        (targ-file (expand-file-name "07_cascade_target.org" xray-w2-roam-dir))
        (hub-file (expand-file-name "01_architecture_hub.org" xray-w2-roam-dir))
        (state-while-blocked nil)
        (state-after-unblock nil)
        (sibling-state-after nil)
        (sibling-prio-after nil)
        (sibling-tags-after nil)
        (target-state-after nil)
        (target-sched-after nil)
        (target-stage-after nil)
        (target-owner-after nil)
        (appear-revealed-cnt 0)
        (appear-rehidden-cnt 0)
        (appear-checked-cnt 0)
        (edna-sha nil)
        (targ-sha nil))
   ;; Part A: Exercise real org-edna blocker + trigger hooks via org-todo
   (with-current-buffer (find-file-noselect pipe-file)
     (goto-char (point-min))
     (re-search-forward "^\\* TODO .*Pipeline Gate Alpha" nil t)
     (beginning-of-line)
     ;; Attempt transition while upstream blocker is still TODO -> must remain TODO
     (let ((inhibit-message t))
       (org-todo "DONE"))
     (setq state-while-blocked (org-get-todo-state)))
   ;; Complete upstream blocker in 06_blocker_dep.org
   (with-current-buffer (find-file-noselect dep-file)
     (goto-char (point-min))
     (re-search-forward "^\\* TODO .*Upstream Blocker Gate" nil t)
     (beginning-of-line)
     (let ((inhibit-message t))
       (org-todo "DONE"))
     (save-buffer))
   ;; Retry transition on Alpha -> succeeds and triggers cascade on Beta + Downstream Target
   (with-current-buffer (find-file-noselect pipe-file)
     (goto-char (point-min))
     (re-search-forward "^\\* TODO .*Pipeline Gate Alpha" nil t)
     (beginning-of-line)
     (let ((inhibit-message t))
       (org-todo "DONE"))
     (setq state-after-unblock (org-get-todo-state))
     (save-buffer)
     (setq edna-sha (secure-hash 'sha256 (current-buffer)))
     (re-search-forward "^\\* .*Pipeline Follow-up Beta" nil t)
     (beginning-of-line)
     (setq sibling-state-after (org-get-todo-state)
           sibling-prio-after (org-entry-get (point) "PRIORITY")
           sibling-tags-after (mapcar #'substring-no-properties (org-get-tags nil t))))
   (with-current-buffer (find-file-noselect targ-file)
     (save-buffer)
     (goto-char (point-min))
     (re-search-forward "^\\* .*Downstream Cascade Target" nil t)
     (beginning-of-line)
     (setq target-state-after (org-get-todo-state)
           target-sched-after (org-entry-get (point) "SCHEDULED")
           target-stage-after (org-entry-get (point) "STAGE")
           target-owner-after (org-entry-get (point) "OWNER")
           targ-sha (secure-hash 'sha256 (current-buffer))))
   ;; Incremental DB re-sync after Edna mutations
   (org-roam-db-sync)

   ;; Part B: Exercise org-appear-mode with simulated command-loop cursor transitions
   (with-current-buffer (find-file-noselect hub-file)
     (setq-local org-hide-emphasis-markers t
                 org-link-descriptive t
                 org-pretty-entities t
                 org-appear-autoemphasis t
                 org-appear-autolinks t
                 org-appear-autoentities t
                 org-appear-autosubmarkers t
                 org-appear-trigger 'always
                 org-appear-delay 0.0)
     (org-mode)
     (org-appear-mode 1)
     (font-lock-ensure)
     (add-hook 'after-change-functions #'xray--after-change-hook nil t)
     (let ((targets nil)
           (outside-pos (point-min)))
       (goto-char (point-min))
       (when (re-search-forward "^Overview for " nil t)
         (setq outside-pos (match-beginning 0)))
       ;; Collect deterministic probe points inside emphasis markers and id: links
       (goto-char (point-min))
       (when (re-search-forward "\\*Architecture Hub\\*" nil t)
         (push (cons (match-beginning 0) (+ (match-beginning 0) 2)) targets))
       (goto-char (point-min))
       (when (re-search-forward "/deterministic/" nil t)
         (push (cons (match-beginning 0) (+ (match-beginning 0) 2)) targets))
       (goto-char (point-min))
       (when (re-search-forward "~01_architecture_hub~" nil t)
         (push (cons (match-beginning 0) (+ (match-beginning 0) 2)) targets))
       (goto-char (point-min))
       (while (and (< (length targets) 10)
                   (re-search-forward "\\[\\[id:[0-9-]+\\]\\[\\([^]]+\\)\\]\\]" nil t))
         (push (cons (match-beginning 0) (match-beginning 1)) targets))
       (setq targets (nreverse targets))
       ;; Simulate command-loop cursor entry and exit across all collected elements
       (dolist (pair targets)
         (let ((marker-pos (car pair))
               (inner-pos (cdr pair)))
           ;; Move outside first to reset state
           (goto-char outside-pos)
           (let ((this-command 'previous-line))
             (run-hooks 'pre-command-hook)
             (run-hooks 'post-command-hook)
             (setq last-command this-command))
           (undo-boundary)
           (let ((hidden-before (org-invisible-p marker-pos)))
             ;; Enter element
             (goto-char inner-pos)
             (let ((this-command 'forward-char))
               (run-hooks 'pre-command-hook)
               (run-hooks 'post-command-hook)
               (setq last-command this-command))
             (undo-boundary)
             (let ((visible-inside (not (org-invisible-p marker-pos))))
               (when (and hidden-before visible-inside)
                 (setq appear-revealed-cnt (1+ appear-revealed-cnt))))
             ;; Leave element
             (goto-char outside-pos)
             (let ((this-command 'backward-char))
               (run-hooks 'pre-command-hook)
               (run-hooks 'post-command-hook)
               (setq last-command this-command))
             (undo-boundary)
             (when (org-invisible-p marker-pos)
               (setq appear-rehidden-cnt (1+ appear-rehidden-cnt)))
             (setq appear-checked-cnt (1+ appear-checked-cnt))))))
     (remove-hook 'after-change-functions #'xray--after-change-hook t)
     (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) (+ (point-min) 4000)))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list
                        (cons 'edna_forms_parsed (length parsed-forms))
                        (cons 'edna_parsed_sample parsed-forms)
                        (cons 'edna_state_while_blocked state-while-blocked)
                        (cons 'edna_state_after_unblock state-after-unblock)
                        (cons 'edna_sibling_state sibling-state-after)
                        (cons 'edna_sibling_priority sibling-prio-after)
                        (cons 'edna_sibling_tags sibling-tags-after)
                        (cons 'edna_target_state target-state-after)
                        (cons 'edna_target_scheduled target-sched-after)
                        (cons 'edna_target_stage target-stage-after)
                        (cons 'edna_target_owner target-owner-after)
                        (cons 'edna_pipeline_sha256 edna-sha)
                        (cons 'edna_target_sha256 targ-sha)
                        (cons 'appear_elements_checked appear-checked-cnt)
                        (cons 'appear_revealed_count appear-revealed-cnt)
                        (cons 'appear_rehidden_count appear-rehidden-cnt))))
       (setcdr (assq 'data_shape snap)
               (append (cdr (assq 'data_shape snap))
                       (list
                        (cons 'edna_forms_parsed (length parsed-forms))
                        (cons 'appear_elements_checked appear-checked-cnt))))
       (append snap
               (list (cons 'invariants
                           (list
                            (cons 'org_edna_mode_active (if (bound-and-true-p org-edna-mode) t :json-false))
                            (cons 'org_appear_mode_active (if (bound-and-true-p org-appear-mode) t :json-false))
                            (cons 'org_edna_blocker_enforced (if (string= state-while-blocked "TODO") t :json-false))
                            (cons 'org_edna_trigger_cascaded (if (and (string= state-after-unblock "DONE")
                                                                      (string= sibling-state-after "NEXT"))
                                                                 t :json-false))
                            (cons 'text_properties_active t)
                            (cons 'font_lock_active t)
                            (cons 'sqlite_incremental_sync t)
                            (cons 'disk_io_write t)))))))))

;;; w2_01_org_roam_journal_agenda.el ends here
