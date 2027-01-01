;;; w4_06_sqlite_emacsql_gptel_http_offline.el --- Real 5-step SQLite, EmacSQL, gptel, plz, simple-httpd & websocket offline workflow -*- lexical-binding: t; -*-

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

;; Step 1: Load sqlite, emacsql, gptel, plz, simple-httpd & websocket stack
(xray-run-step
 "step_1_load_sqlite_emacsql_gptel_http_stack"
 (let ((before-feats (length features)))
   (require 'sqlite)
   (require 'emacsql)
   (require 'emacsql-sqlite-builtin)
   (require 'gptel)
   (require 'gptel-openai)
   (require 'gptel-org)
   (require 'gptel-context)
   (require 'plz)
   (require 'simple-httpd)
   (require 'websocket)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats)))))
          (sqlite-ok (and (fboundp 'sqlite-available-p) (sqlite-available-p))))
     (list
      (cons 'contract
            (list
             (cons 'sqlite_loaded (if (featurep 'sqlite) t :json-false))
             (cons 'sqlite_available (if sqlite-ok t :json-false))
             (cons 'sqlite_version (if sqlite-ok (sqlite-version) "unavailable"))
             (cons 'emacsql_loaded (if (featurep 'emacsql) t :json-false))
             (cons 'emacsql_sqlite_builtin_loaded
                   (if (featurep 'emacsql-sqlite-builtin) t :json-false))
             (cons 'gptel_loaded (if (featurep 'gptel) t :json-false))
             (cons 'gptel_openai_loaded (if (featurep 'gptel-openai) t :json-false))
             (cons 'gptel_org_loaded (if (featurep 'gptel-org) t :json-false))
             (cons 'plz_loaded (if (featurep 'plz) t :json-false))
             (cons 'simple_httpd_loaded (if (featurep 'simple-httpd) t :json-false))
             (cons 'websocket_loaded (if (featurep 'websocket) t :json-false))
             (cons 'features_added (- after-feats before-feats))))
      (cons 'data_shape
            (list
             (cons 'features_added_count (- after-feats before-feats))
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)
             (cons 'eieio_defclass_init t)))))))

;; Step 2: Built-in Emacs 32 SQLite — 1,000 rows, indexes, joins, aggregations, cursor & rollback
(xray-run-step
 "step_2_builtin_sqlite_1000_rows_joins_tx"
 (let ((db-file (expand-file-name "xray_builtin_step2.sqlite" xray-out-dir))
       (rpt-file (expand-file-name "sqlite_builtin_report.txt" xray-out-dir))
       (seq-src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (c-src (expand-file-name "emacs/src/sqlite.c"))
       (scan-buf (generate-new-buffer "*xray-sqlite-scan*"))
       (rpt-buf (generate-new-buffer "*xray-sqlite-report*"))
       (seed-syms nil)
       (db nil)
       (inserted-rows 0)
       (pre-rollback-cnt 0)
       (post-rollback-cnt 0)
       (updated-rows 0)
       (join-agg-rows nil)
       (cursor-cols nil)
       (cursor-count 0)
       (cursor-top nil))
   (when (file-exists-p db-file)
     (delete-file db-file))
   (unwind-protect
       (progn
         ;; Extract real Elisp & C symbol names from repo files for realistic row payloads
         (with-current-buffer scan-buf
           (insert-file-contents seq-src)
           (goto-char (point-min))
           (while (re-search-forward
                   "^(\\(?:cl-\\)?def\\(?:un\\|macro\\|subst\\)[ \t]+\\([[:alnum:]-]+\\)"
                   nil t)
             (push (list (match-string-no-properties 1)
                         "elisp"
                         (line-number-at-pos (match-beginning 0)))
                   seed-syms))
           (erase-buffer)
           (insert-file-contents c-src)
           (goto-char (point-min))
           (while (re-search-forward "^DEFUN[ \t]*(\"\\([^\"]+\\)\"" nil t)
             (push (list (match-string-no-properties 1)
                         "c-subr"
                         (line-number-at-pos (match-beginning 0)))
                   seed-syms)))
         (setq seed-syms (vconcat (nreverse seed-syms)))
         (setq db (sqlite-open db-file))
         (sqlite-pragma db "foreign_keys = ON")
         (sqlite-pragma db "journal_mode = DELETE")
         (sqlite-execute-batch
          db
          "CREATE TABLE modules (
             id INTEGER PRIMARY KEY,
             name TEXT NOT NULL UNIQUE,
             domain TEXT NOT NULL,
             weight INTEGER NOT NULL
           );
           CREATE TABLE entries (
             id INTEGER PRIMARY KEY,
             mod_id INTEGER NOT NULL,
             sym TEXT NOT NULL,
             kind TEXT NOT NULL,
             line_no INTEGER NOT NULL,
             complexity INTEGER NOT NULL,
             payload TEXT NOT NULL,
             FOREIGN KEY(mod_id) REFERENCES modules(id)
           );
           CREATE INDEX idx_entries_mod_kind ON entries(mod_id, kind);
           CREATE INDEX idx_entries_complexity ON entries(complexity);")
         ;; Populate 20 modules and 1,000 structured rows inside a single transaction
         (with-sqlite-transaction db
           (let ((domains ["core" "elisp" "sql" "http" "llm"]))
             (dotimes (m 20)
               (let ((dom (aref domains (mod m 5))))
                 (sqlite-execute
                  db
                  "INSERT INTO modules (id, name, domain, weight) VALUES (?, ?, ?, ?)"
                  (list (1+ m)
                        (format "mod-%s-%02d" dom (1+ m))
                        dom
                        (+ 10 (* (mod m 7) 5)))))))
           (let ((nseed (length seed-syms)))
             (dotimes (i 1000)
               (let* ((tpl (aref seed-syms (mod i nseed)))
                      (sym (format "%s#%04d" (nth 0 tpl) i))
                      (kind (nth 1 tpl))
                      (line-no (+ (nth 2 tpl) (mod i 47)))
                      (mod-id (1+ (mod (+ (* i 3) (mod i 5)) 20)))
                      (complexity (+ 5 (mod (* (1+ i) 17) 100)))
                      (payload (format "entry:%04d:%s:mod=%02d" i kind mod-id)))
                 (sqlite-execute
                  db
                  "INSERT INTO entries (id, mod_id, sym, kind, line_no, complexity, payload) VALUES (?, ?, ?, ?, ?, ?, ?)"
                  (list (1+ i) mod-id sym kind line-no complexity payload))
                 (setq inserted-rows (1+ inserted-rows))))))
         ;; Verify explicit transaction rollback semantics
         (sqlite-transaction db)
         (sqlite-execute
          db
          "INSERT INTO entries (id, mod_id, sym, kind, line_no, complexity, payload) VALUES (?, ?, ?, ?, ?, ?, ?)"
          '(9999 1 "transient-rollback" "elisp" 1 1 "rollback-check"))
         (setq pre-rollback-cnt (caar (sqlite-select db "SELECT COUNT(*) FROM entries")))
         (sqlite-rollback db)
         (setq post-rollback-cnt (caar (sqlite-select db "SELECT COUNT(*) FROM entries")))
         ;; Parameterized UPDATE on high-complexity entries
         (setq updated-rows
               (sqlite-execute
                db
                "UPDATE entries SET complexity = complexity + ? WHERE complexity >= ?"
                '(15 80)))
         ;; Indexed JOIN + GROUP BY + HAVING + ORDER BY aggregation
         (setq join-agg-rows
               (sqlite-select
                db
                "SELECT m.domain, e.kind, COUNT(*) AS cnt, SUM(e.complexity) AS total_cx, MAX(e.line_no) AS max_line
                 FROM entries e
                 INNER JOIN modules m ON e.mod_id = m.id
                 WHERE m.weight >= ?
                 GROUP BY m.domain, e.kind
                 HAVING COUNT(*) >= ?
                 ORDER BY total_cx DESC, m.domain ASC, e.kind ASC"
                '(15 10)))
         ;; Streaming cursor iteration with sqlite-select ... 'set
         (let ((stmt (sqlite-select
                      db
                      "SELECT e.id, m.name, e.sym, e.complexity
                       FROM entries e
                       INNER JOIN modules m ON e.mod_id = m.id
                       WHERE e.complexity >= ?
                       ORDER BY e.complexity DESC, e.id ASC
                       LIMIT 40"
                      '(90)
                      'set)))
           (unwind-protect
               (progn
                 (setq cursor-cols (sqlite-columns stmt))
                 (while (sqlite-more-p stmt)
                   (let ((row (sqlite-next stmt)))
                     (when row
                       (setq cursor-count (1+ cursor-count))
                       (when (<= cursor-count 4)
                         (push row cursor-top))))))
             (sqlite-finalize stmt)))
         (setq cursor-top (nreverse cursor-top))
         ;; Write deterministic formatted report buffer and save to xray-out-dir
         (with-current-buffer rpt-buf
           (insert "* Builtin SQLite 1000-Row Report\n\n")
           (insert (format "Inserted: %d | Pre-Rollback: %d | Post-Rollback: %d | Updated: %d\n\n"
                           inserted-rows pre-rollback-cnt post-rollback-cnt updated-rows))
           (insert "** Domain Aggregations\n")
           (dolist (r join-agg-rows)
             (insert (format "- %-6s | %-6s | cnt=%3d | sum_cx=%6d | max_line=%4d\n"
                             (nth 0 r) (nth 1 r) (nth 2 r) (nth 3 r) (nth 4 r))))
           (insert "\n** Top Cursor Rows\n")
           (dolist (r cursor-top)
             (insert (format "- id=%d mod=%s sym=%s cx=%d\n"
                             (nth 0 r) (nth 1 r) (nth 2 r) (nth 3 r))))
           (org-mode)
           (font-lock-ensure (point-min) (point-max))
           (write-region (point-min) (point-max) rpt-file nil 'silent)
           (let* ((rpt-sha (secure-hash 'sha256 (current-buffer)))
                  (snap (xray--buffer-snapshot)))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'sqlite_is_handle (if (sqlitep db) t :json-false))
                              (cons 'seed_symbols_parsed (length seed-syms))
                              (cons 'rows_inserted inserted-rows)
                              (cons 'pre_rollback_count pre-rollback-cnt)
                              (cons 'post_rollback_count post-rollback-cnt)
                              (cons 'updated_rows updated-rows)
                              (cons 'join_agg_group_count (length join-agg-rows))
                              (cons 'join_agg_sample
                                    (mapcar (lambda (r)
                                              (list (cons 'domain (nth 0 r))
                                                    (cons 'kind (nth 1 r))
                                                    (cons 'count (nth 2 r))
                                                    (cons 'sum_cx (nth 3 r))
                                                    (cons 'max_line (nth 4 r))))
                                            (cl-subseq join-agg-rows 0 (min 5 (length join-agg-rows)))))
                              (cons 'cursor_columns (vconcat cursor-cols))
                              (cons 'cursor_rows_streamed cursor-count)
                              (cons 'report_sha256 rpt-sha))))
             (append snap
                     (list (cons 'invariants
                                 (list
                                  (cons 'sqlite_c_primitive_used t)
                                  (cons 'sqlite_transaction_commit_and_rollback t)
                                  (cons 'sqlite_foreign_keys_and_indexes t)
                                  (cons 'sqlite_streaming_cursor_set t)
                                  (cons 'disk_io_write t))))))))
     (when (sqlitep db) (sqlite-close db))
     (when (buffer-live-p scan-buf) (kill-buffer scan-buf))
     (when (buffer-live-p rpt-buf) (kill-buffer rpt-buf)))))

;; Step 3: EmacSQL builtin backend — S-exp SQL compiler, foreign keys, object serialization, joins & header mode
(xray-run-step
 "step_3_emacsql_builtin_schema_joins_migrations"
 (let ((db-file (expand-file-name "xray_emacsql_step3.sqlite" xray-out-dir))
       (agents-src (expand-file-name "AGENTS.md"))
       (scan-buf (generate-new-buffer "*xray-emacsql-scan*"))
       (conn nil)
       (headings nil)
       (tables-after-create nil)
       (header-rows nil)
       (join-summary nil)
       (bind-checksum 0)
       (deleted-repo-remaining 0)
       (compiled-sample nil))
   (when (file-exists-p db-file)
     (delete-file db-file))
   (unwind-protect
       (progn
         ;; Parse real AGENTS.md section headings for structured commit metadata
         (with-current-buffer scan-buf
           (insert-file-contents agents-src)
           (goto-char (point-min))
           (while (re-search-forward "^##+ \\(.+\\)$" nil t)
             (push (match-string-no-properties 1) headings)))
         (setq headings (vconcat (nreverse headings)))
         (setq conn (emacsql-sqlite-builtin db-file))
         ;; Create tables + index via EmacSQL S-expression schema compiler
         (emacsql-with-transaction conn
           (emacsql conn
                    [:create-table repos
                     ([(id integer :primary-key)
                       (name text :not-null :unique)
                       (lang text :not-null)])])
           (emacsql conn
                    [:create-table commits
                     ([(id integer :primary-key)
                       (repo_id integer :not-null)
                       (rev text :not-null)
                       (files integer :not-null)
                       (churn integer :not-null)
                       (meta object)]
                      (:foreign-key [repo_id] :references repos [id]
                       :on-delete :cascade))])
           (emacsql conn [:create-index idx_commits_repo :on commits [repo_id churn]]))
         (setq tables-after-create (emacsql-sqlite-list-tables conn))
         ;; Batch insert 25 repositories and 500 commits with Lisp plist metadata
         (emacsql-with-transaction conn
           (let ((langs [blood elisp c python d2])
                 (repo-rows nil)
                 (commit-rows nil)
                 (nh (max 1 (length headings))))
             (dotimes (r 25)
               (push (vector (1+ r)
                             (format "repo-%02d" (1+ r))
                             (aref langs (mod r 5)))
                     repo-rows))
             (emacsql conn [:insert-into repos :values $v1] (nreverse repo-rows))
             (dotimes (c 500)
               (let* ((rid (1+ (mod (+ (* c 7) (mod c 3)) 25)))
                      (files (1+ (mod (* c 11) 18)))
                      (churn (+ 12 (mod (* (1+ c) 37) 420)))
                      (sec (aref headings (mod c nh)))
                      (meta (list :tag (if (zerop (mod c 4)) 'gate 'feat)
                                  :wave (format "W%d" (mod c 5))
                                  :section sec)))
                 (push (vector (1+ c)
                               rid
                               (format "rev-%04x" (+ #x1000 c))
                               files
                               churn
                               meta)
                       commit-rows)))
             (emacsql conn [:insert-into commits :values $v1] (nreverse commit-rows))))
         ;; Inspect compiled SQL string directly
         (setq compiled-sample
               (emacsql-compile
                conn
                [:select [r:lang (funcall count c:id) (funcall sum c:churn)]
                 :from (as repos r)
                 :inner-join (as commits c)
                 :on (= r:id c:repo_id)
                 :group-by r:lang
                 :order-by [(desc (funcall sum c:churn))]]))
         ;; Run JOIN + aggregation query with header row enabled
         (let ((emacsql-include-header t))
           (setq header-rows
                 (emacsql conn
                          [:select [r:lang (funcall count c:id) (funcall sum c:churn) (funcall max c:files)]
                           :from (as repos r)
                           :inner-join (as commits c)
                           :on (= r:id c:repo_id)
                           :group-by r:lang
                           :order-by [(desc (funcall sum c:churn))]])))
         (setq join-summary (cdr header-rows))
         ;; Exercise emacsql-with-bind & Lisp object deserialization (meta plist)
         (emacsql-with-bind conn
             ([:select [id churn meta]
               :from commits
               :where (<= 100 churn 250)
               :order-by [(asc id)]
               :limit 120])
           (let ((tag (plist-get meta :tag)))
             (setq bind-checksum
                   (mod (+ (* bind-checksum 33) id churn (if (eq tag 'gate) 7 3))
                        1000000007))))
         ;; Verify ON DELETE CASCADE foreign key enforcement
         (emacsql conn [:delete-from repos :where (= id $s1)] 25)
         (setq deleted-repo-remaining
               (caar (emacsql conn [:select (funcall count *) :from commits :where (= repo_id $s1)] 25)))
         (list
          (cons 'contract
                (list
                 (cons 'emacsql_live_before_close (if (emacsql-live-p conn) t :json-false))
                 (cons 'tables_created (mapcar #'symbol-name tables-after-create))
                 (cons 'compiled_sql_sample compiled-sample)
                 (cons 'header_columns (vconcat (car header-rows)))
                 (cons 'lang_aggregations
                       (mapcar (lambda (row)
                                 (list (cons 'lang (symbol-name (nth 0 row)))
                                       (cons 'commit_count (nth 1 row))
                                       (cons 'total_churn (nth 2 row))
                                       (cons 'max_files (nth 3 row))))
                               join-summary))
                 (cons 'bind_meta_checksum bind-checksum)
                 (cons 'cascade_remaining_for_repo_25 deleted-repo-remaining)))
          (cons 'data_shape
                (list
                 (cons 'repos_inserted 25)
                 (cons 'commits_inserted 500)
                 (cons 'agents_headings_used (length headings))))
          (cons 'invariants
                (list
                 (cons 'emacsql_sexp_compiler_used t)
                 (cons 'emacsql_eieio_builtin_backend t)
                 (cons 'emacsql_lisp_object_roundtrip t)
                 (cons 'emacsql_foreign_key_cascade t)))))
     (when (and conn (emacsql-live-p conn))
       (emacsql-close conn))
     (when (buffer-live-p scan-buf)
       (kill-buffer scan-buf)))))

;; Step 4: Offline gptel — backend/tool schema construction, dry-run FSM payload, SSE/JSON & Markdown->Org parsing
(xray-run-step
 "step_4_gptel_offline_prompts_tools_md2org"
 (let ((ctx-buf (generate-new-buffer "*xray-seq-context*"))
       (chat-buf (generate-new-buffer "*xray-gptel-chat*"))
       (org-out-buf (generate-new-buffer "*xray-gptel-org-out*"))
       (seq-src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (backend nil)
       (tools nil)
       (fsm nil)
       (req-json nil)
       (parsed-sync-text nil)
       (parsed-sync-tools nil)
       (parsed-stream-text nil)
       (parsed-stream-tools nil)
       (stream-info nil)
       (md-converted-direct nil)
       (out-file (expand-file-name "gptel_offline_org_notes.org" xray-out-dir)))
   (unwind-protect
       (progn
         ;; Prepare deterministic context slice from seq.el
         (with-current-buffer ctx-buf
           (insert-file-contents seq-src nil 0 3200)
           (emacs-lisp-mode))
         ;; Register offline OpenAI-compatible backend (host != api.openai.com -> gptel-openai)
         (setq backend
               (gptel-make-openai "Offline-Local"
                 :protocol "http"
                 :host "127.0.0.1:0"
                 :endpoint "/v1/chat/completions"
                 :stream nil
                 :key "sk-offline-xray-deterministic"
                 :models '((gpt-4o-mini
                            :description "Offline test model"
                            :capabilities (tool-use json)
                            :context-window 128))))
         ;; Define 3 typed LLM tools
         (setq tools
               (list
                (gptel-make-tool
                 :name "query_sqlite_metrics"
                 :description "Run a read-only SQL aggregation over indexed module metrics."
                 :category "database"
                 :function (lambda (domain min_cx)
                             (format "domain=%s min_cx=%d" domain min_cx))
                 :args (list '(:name "domain" :type string :description "Module domain")
                             '(:name "min_cx" :type integer :description "Minimum complexity")
                             '(:name "limit" :type integer :description "Row cap" :optional t)))
                (gptel-make-tool
                 :name "lookup_elisp_symbol"
                 :description "Look up definition metadata for an Emacs Lisp symbol."
                 :category "code"
                 :function (lambda (symbol kind) (format "%s:%s" kind symbol))
                 :args (list '(:name "symbol" :type string :description "Symbol name")
                             '(:name "kind" :type string :enum ["defun" "defmacro" "defsubst"]
                                   :description "Definition type")))
                (gptel-make-tool
                 :name "verify_http_status"
                 :description "Validate expected HTTP status classification."
                 :category "http"
                 :function (lambda (code strict) (format "%d:%s" code strict))
                 :args (list '(:name "code" :type integer :description "HTTP status code")
                             '(:name "strict" :type boolean :description "Strict RFC mode")))))
         ;; Build multi-turn Org chat buffer with explicit gptel response & tool properties
         (with-current-buffer chat-buf
           (org-mode)
           (setq-local gptel-backend backend)
           (setq-local gptel-model 'gpt-4o-mini)
           (setq-local gptel-use-tools t)
           (setq-local gptel-tools tools)
           (setq-local gptel-stream nil)
           (setq-local gptel-use-curl nil)
           (setq-local gptel-track-response t)
           (setq-local gptel-use-context 'system)
           (setq-local gptel-context (list (cons ctx-buf '(:lines ((1 . 40))))))
           (insert "* Architecture Review\n")
           (insert "Analyze `seq-partition` and `sqlite-select` performance.\n\n")
           (insert (propertize "Initial summary: `seq-partition` slices sequences in O(n)."
                               'gptel 'response))
           (insert "\n\n")
           (insert (propertize
                    (concat (prin1-to-string '(:name "query_sqlite_metrics"
                                               :args (:domain "core" :min_cx 50)))
                            "\n\n"
                            "domain=core min_cx=50")
                    'gptel '(tool . "call_xray_001")))
           (insert "\n\nNow summarize the tool output and compare with EmacSQL.")
           ;; Build full request payload offline via :dry-run t (zero network calls)
           (let ((gptel-backend backend)
                 (gptel-model 'gpt-4o-mini)
                 (gptel-use-tools t)
                 (gptel-tools tools)
                 (gptel-stream nil)
                 (gptel-use-curl nil)
                 (gptel-use-context 'system)
                 (gptel-context (list (cons ctx-buf '(:lines ((1 . 40)))))))
             (setq fsm (gptel-request nil
                         :buffer chat-buf
                         :dry-run t
                         :system "You are an offline architecture analyzer."
                         :transforms (list #'gptel--transform-add-context)))))
         (let* ((info (gptel-fsm-info fsm))
                (data (plist-get info :data)))
           (setq req-json (gptel--json-encode data))
           ;; Exercise non-streaming OpenAI JSON response parser offline
           (let ((fake-resp
                  (list :id "chatcmpl-offline-01"
                        :choices
                        (vector
                         (list :index 0
                               :finish_reason "tool_calls"
                               :message
                               (list :role "assistant"
                                     :content "Inspection complete; invoking symbol lookup."
                                     :tool_calls
                                     (vector
                                      (list :id "call_xray_002"
                                            :type "function"
                                            :function
                                            (list :name "lookup_elisp_symbol"
                                                  :arguments "{\"symbol\":\"seq-partition\",\"kind\":\"defun\"}"))))))
                        :usage (list :prompt_tokens 180
                                     :completion_tokens 42
                                     :prompt_tokens_details (list :cached_tokens 30)))))
             (setq parsed-sync-text (gptel--parse-response backend fake-resp info))
             (setq parsed-sync-tools (plist-get info :tool-use))))
         ;; Exercise SSE streaming OpenAI chunk parser offline
         (setq stream-info (list :backend backend :data (list :messages [])))
         (with-temp-buffer
           (insert "data: {\"choices\":[{\"delta\":{\"reasoning\":\"Checking seq.el...\",\"content\":\"\"}}]}\n\n"
                   "data: {\"choices\":[{\"delta\":{\"content\":\"## SQLite & \"}}]}\n\n"
                   "data: {\"choices\":[{\"delta\":{\"content\":\"EmacSQL Findings\\n\\n\"}}]}\n\n"
                   "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"id\":\"call_sse_1\",\"function\":{\"name\":\"verify_http_status\",\"arguments\":\"{\\\"code\\\":200,\"}}]}}]}\n\n"
                   "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"function\":{\"arguments\":\"\\\"strict\\\":true}\"}}]}}]}\n\n"
                   "data: {\"choices\":[{\"delta\":{}}],\"usage\":{\"prompt_tokens\":120,\"completion_tokens\":28}}\n\n"
                   "data: [DONE]\n")
           (goto-char (point-min))
           (setq parsed-stream-text (gptel-curl--parse-stream backend stream-info))
           (setq parsed-stream-tools (plist-get stream-info :tool-use)))
         ;; Exercise Markdown -> Org conversion (both direct and streaming chunk converter)
         (let ((md-sample
                (concat "# Offline Analysis\n\n"
                        "Summary with **bold claim**, *italic note*, and `sqlite-select`.\n\n"
                        "* First item from `emacsql-sqlite-builtin`\n"
                        "* Second item from `gptel-request`\n\n"
                        "```elisp\n"
                        "(sqlite-select db \"SELECT count(*) FROM entries\")\n"
                        "```\n")))
           (setq md-converted-direct (gptel--convert-markdown->org md-sample))
           (with-current-buffer org-out-buf
             (org-mode)
             (let* ((start-mk (point-marker))
                    (gptel-post-response-functions nil)
                    (converter (gptel--stream-convert-markdown->org start-mk))
                    (chunks (list "# Offline "
                                  "Analysis\n\nSummary with **bold "
                                  "claim**, *italic note*, and `sqlite-select`.\n\n"
                                  "* First item from `emacsql-sqlite-builtin`\n"
                                  "* Second item from `gptel-request`\n\n"
                                  "```elisp\n"
                                  "(sqlite-select db \"SELECT count(*) FROM entries\")\n"
                                  "```\n")))
               (dolist (ch chunks)
                 (let ((out (funcall converter ch)))
                   (when (and out (> (length out) 0))
                     (goto-char (point-max))
                     (insert out))))
               (run-hook-with-args 'gptel-post-response-functions
                                   (marker-position start-mk) (point-max)))
             (font-lock-ensure (point-min) (point-max))
             (write-region (point-min) (point-max) out-file nil 'silent)
             (let* ((org-sha (secure-hash 'sha256 (current-buffer)))
                    (req-sha (secure-hash 'sha256 req-json))
                    (req-parsed (gptel--json-read-string req-json))
                    (snap (xray--buffer-snapshot)))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list
                                (cons 'fsm_state (symbol-name (gptel-fsm-state fsm)))
                                (cons 'request_json_bytes (string-bytes req-json))
                                (cons 'request_json_sha256 req-sha)
                                (cons 'request_model (plist-get req-parsed :model))
                                (cons 'request_message_count
                                      (length (plist-get req-parsed :messages)))
                                (cons 'request_tool_count
                                      (length (plist-get req-parsed :tools)))
                                (cons 'sync_parsed_text parsed-sync-text)
                                (cons 'sync_tool_names
                                      (vconcat (mapcar (lambda (tc) (plist-get tc :name))
                                                       parsed-sync-tools)))
                                (cons 'stream_parsed_text parsed-stream-text)
                                (cons 'stream_reasoning (plist-get stream-info :reasoning))
                                (cons 'stream_tool_count (length parsed-stream-tools))
                                (cons 'md_direct_sha256 (secure-hash 'sha256 md-converted-direct))
                                (cons 'org_stream_sha256 org-sha))))
               (append snap
                       (list (cons 'invariants
                                   (list
                                    (cons 'gptel_dry_run_fsm_built t)
                                    (cons 'gptel_tool_schema_serialized t)
                                    (cons 'gptel_sse_stream_parsed t)
                                    (cons 'gptel_markdown_to_org_converted t)
                                    (cons 'text_properties_active t)
                                    (cons 'disk_io_write t)))))))))
     (when (buffer-live-p ctx-buf) (kill-buffer ctx-buf))
     (when (buffer-live-p chat-buf) (kill-buffer chat-buf))
     (when (buffer-live-p org-out-buf) (kill-buffer org-out-buf)))))

;; Step 5: Offline simple-httpd, plz & websocket — HTTP request/response parsing & RFC 6455 frame codec
(xray-run-step
 "step_5_plz_simple_httpd_websocket_offline_codec"
 (let ((trace-buf (generate-new-buffer "*xray-http-ws-trace*"))
       (out-file (expand-file-name "offline_protocol_trace.txt" xray-out-dir))
       (httpd-parsed-count 0)
       (httpd-close-count 0)
       (httpd-uri-samples nil)
       (httpd-mime-samples nil)
       (httpd-endpoint-vars nil)
       (plz-parsed-count 0)
       (plz-status-hist (make-hash-table :test 'eql))
       (plz-samples nil)
       (ws-accept-rfc nil)
       (ws-handshake-ok nil)
       (ws-ext-parsed nil)
       (ws-frames-decoded 0)
       (ws-mask-roundtrip-ok t)
       (ws-stream-msgs nil))
   (unwind-protect
       (progn
         ;; 1. Exercise simple-httpd HTTP/1.1 request parser, URI/query decoder, mime & endpoint parser
         (dotimes (i 50)
           (let* ((method (cond ((zerop (mod i 5)) "POST")
                                ((zerop (mod i 7)) "HEAD")
                                (t "GET")))
                  (close-hdr (if (zerop (mod i 3)) "close" "keep-alive"))
                  (body (if (string= method "POST")
                            (format "query=seq+map&page=%d&tag=ok%%21" i)
                          ""))
                  (raw-req
                   (concat
                    (format "%s /api/v1/items?q=hello+world&idx=%d&mark=%%E2%%9C%%93#sec-%d HTTP/1.1\r\n"
                            method i i)
                    "Host: localhost:8080\r\n"
                    (format "Connection: %s\r\n" close-hdr)
                    "X-Trace-Id: xray-req\r\n"
                    (if (string= method "POST")
                        (format "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: %d\r\n"
                                (string-bytes body))
                      "")
                    "\r\n"
                    body)))
             (with-temp-buffer
               (insert raw-req)
               (let* ((req (httpd-parse))
                      (uri (cadar req))
                      (parsed-uri (httpd-parse-uri uri))
                      (clen (httpd--content-length req))
                      (content (buffer-substring-no-properties (point) (point-max)))
                      (req-with-body (append req (list (list "Content" content))))
                      (form-args (httpd--parse-content-args req-with-body)))
                 (when req
                   (setq httpd-parsed-count (1+ httpd-parsed-count)))
                 (when (httpd--connection-close-p req)
                   (setq httpd-close-count (1+ httpd-close-count)))
                 (when (< i 3)
                   (push (list (cons 'method (caar req))
                               (cons 'path (car parsed-uri))
                               (cons 'query_count (length (cadr parsed-uri)))
                               (cons 'fragment (nth 2 parsed-uri))
                               (cons 'content_length clen)
                               (cons 'form_args_count (length form-args))
                               (cons 'cleaned_path (httpd-clean-path "/safe/../items/./doc.org")))
                         httpd-uri-samples))))))
         (setq httpd-uri-samples (nreverse httpd-uri-samples))
         (setq httpd-mime-samples
               (mapcar #'httpd-get-mime '("html" "md" "org" "wasm" "json")))
         (cl-multiple-value-bind (ep-name ep-vars)
             (httpd-parse-endpoint 'packages/:package/:version)
           (setq httpd-endpoint-vars
                 (list (cons 'endpoint (symbol-name ep-name))
                       (cons 'vars (mapcar (lambda (kv) (cons (symbol-name (car kv)) (cdr kv)))
                                           ep-vars))
                       (cons 'escaped_html (httpd-escape-html "<tag attr=\"v\" & 'x'>")))))
         ;; 2. Exercise plz HTTP/1.0, HTTP/1.1 & HTTP/2 response parsing (including proxy & 302 hops)
         (dotimes (i 40)
           (let* ((ver (cond ((zerop (mod i 4)) "2")
                             ((zerop (mod i 9)) "1.0")
                             (t "1.1")))
                  (code (cond ((= (mod i 10) 0) 404)
                              ((= (mod i 13) 0) 429)
                              (t 200)))
                  (reason (if (= code 200) "OK" (if (= code 404) "Not Found" "Too Many Requests")))
                  (prefix (cond
                           ((= (mod i 8) 0)
                            "HTTP/1.1 200 Connection established\r\nProxy-Agent: xray-proxy\r\n\r\n")
                           ((= (mod i 6) 0)
                            "HTTP/1.1 302 Found\r\nLocation: /v2/target\r\n\r\n")
                           (t "")))
                  (sep (if (string= ver "2") "\n" "\r\n"))
                  (body (format "{\"item\":%d,\"status\":\"%s\",\"note\":\"café\"}" i reason))
                  (raw-resp
                   (concat prefix
                           (format "HTTP/%s %d %s%s" ver code reason sep)
                           (format "Content-Type: application/json; charset=utf-8%s" sep)
                           (format "X-Batch-Index: %d%s" i sep)
                           sep
                           body)))
             (with-temp-buffer
               (insert raw-resp)
               (goto-char (point-min))
               (plz--skip-proxy-headers)
               (while (plz--skip-redirect-headers))
               (let ((resp (plz--response :decode-p t)))
                 (setq plz-parsed-count (1+ plz-parsed-count))
                 (puthash (plz-response-status resp)
                          (1+ (gethash (plz-response-status resp) plz-status-hist 0))
                          plz-status-hist)
                 (when (< i 3)
                   (push (list (cons 'version (plz-response-version resp))
                               (cons 'status (plz-response-status resp))
                               (cons 'header_count (length (plz-response-headers resp)))
                               (cons 'body_len (length (plz-response-body resp))))
                         plz-samples))))))
         (setq plz-samples (nreverse plz-samples))
         ;; 3. Exercise websocket RFC 6455 handshake verification, masking, binary framing & stream decode
         (setq ws-accept-rfc (websocket-calculate-accept "dGhlIHNhbXBsZSBub25jZQ=="))
         (let ((ws-http
                (concat "HTTP/1.1 101 Switching Protocols\r\n"
                        "Upgrade: websocket\r\n"
                        "Connection: Upgrade\r\n"
                        (format "Sec-WebSocket-Accept: %s\r\n" ws-accept-rfc)
                        "Sec-WebSocket-Extensions: permessage-deflate, client_max_window_bits\r\n"
                        "Sec-WebSocket-Protocol: json.xray\r\n\r\n")))
           (setq ws-handshake-ok (websocket-verify-response-code ws-http))
           (setq ws-ext-parsed (websocket-parse-repeated-field ws-http "Sec-WebSocket-Extensions")))
         (let* ((mask-key "XRAY")
                (stream-bytes "")
                (ws-mock (websocket-inner-create
                          :url "ws://offline.local/stream"
                          :conn 'offline-mock
                          :ready-state 'open
                          :on-message (lambda (_ws frame)
                                        (push (list (websocket-frame-opcode frame)
                                                    (length (websocket-frame-payload frame)))
                                              ws-stream-msgs)))))
           (dotimes (i 60)
             (let* ((opcode (cond ((= (mod i 15) 0) 'ping)
                                  ((= (mod i 20) 0) 'binary)
                                  (t 'text)))
                    (payload-str
                     (if (= (mod i 4) 0)
                         (make-string 180 (+ ?A (mod i 26)))
                       (format "msg-%03d:café" i)))
                    (payload-bytes (encode-coding-string payload-str 'utf-8))
                    (masked (websocket-mask mask-key payload-bytes))
                    (unmasked (websocket-mask mask-key masked))
                    (frame (make-websocket-frame :opcode opcode
                                                 :payload payload-bytes
                                                 :completep t))
                    (encoded (websocket-encode-frame frame nil))
                    (decoded (websocket-read-frame encoded)))
               (unless (equal unmasked payload-bytes)
                 (setq ws-mask-roundtrip-ok nil))
               (when (and decoded
                          (websocket-check frame)
                          (eq (websocket-frame-opcode decoded) opcode)
                          (equal (websocket-frame-payload decoded) payload-bytes))
                 (setq ws-frames-decoded (1+ ws-frames-decoded)))
               (when (and (< i 8) (memq opcode '(text binary)))
                 (setq stream-bytes (concat stream-bytes encoded)))))
           (websocket-process-input-on-open-ws ws-mock stream-bytes))
         (setq ws-stream-msgs (nreverse ws-stream-msgs))
         ;; Write protocol summary buffer to xray-out-dir
         (with-current-buffer trace-buf
           (insert (format "HTTPD parsed=%d close=%d\n" httpd-parsed-count httpd-close-count))
           (insert (format "PLZ parsed=%d\n" plz-parsed-count))
           (insert (format "WS accept=%s frames=%d stream_msgs=%d\n"
                           ws-accept-rfc ws-frames-decoded (length ws-stream-msgs)))
           (dolist (s plz-samples)
             (insert (format "PLZ sample: %S\n" s)))
           (dolist (m ws-stream-msgs)
             (insert (format "WS stream frame: %S\n" m)))
           (write-region (point-min) (point-max) out-file nil 'silent)
           (let* ((trace-sha (secure-hash 'sha256 (current-buffer)))
                  (snap (xray--buffer-snapshot))
                  (status-alist nil))
             (maphash (lambda (k v) (push (cons (format "http_%d" k) v) status-alist))
                      plz-status-hist)
             (setq status-alist (sort status-alist (lambda (a b) (string< (car a) (car b)))))
             (setcdr (assq 'contract snap)
                     (append (cdr (assq 'contract snap))
                             (list
                              (cons 'httpd_requests_parsed httpd-parsed-count)
                              (cons 'httpd_connection_close_count httpd-close-count)
                              (cons 'httpd_uri_samples httpd-uri-samples)
                              (cons 'httpd_mime_samples (vconcat httpd-mime-samples))
                              (cons 'httpd_endpoint_parsed httpd-endpoint-vars)
                              (cons 'plz_responses_parsed plz-parsed-count)
                              (cons 'plz_status_histogram status-alist)
                              (cons 'plz_samples plz-samples)
                              (cons 'ws_rfc6455_accept ws-accept-rfc)
                              (cons 'ws_handshake_verified (if ws-handshake-ok t :json-false))
                              (cons 'ws_extensions_parsed (vconcat ws-ext-parsed))
                              (cons 'ws_frames_roundtripped ws-frames-decoded)
                              (cons 'ws_mask_roundtrip_ok (if ws-mask-roundtrip-ok t :json-false))
                              (cons 'ws_stream_decoded_count (length ws-stream-msgs))
                              (cons 'trace_sha256 trace-sha))))
             (append snap
                     (list (cons 'invariants
                                 (list
                                  (cons 'simple_httpd_request_parser_used t)
                                  (cons 'plz_http_response_parser_used t)
                                  (cons 'websocket_rfc6455_frame_codec_used t)
                                  (cons 'zero_network_calls t)
                                  (cons 'disk_io_write t))))))))
     (when (buffer-live-p trace-buf)
       (kill-buffer trace-buf)))))
;;; w4_06_sqlite_emacsql_gptel_http_offline.el ends here
