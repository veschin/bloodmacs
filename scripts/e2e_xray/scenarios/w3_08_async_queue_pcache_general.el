;;; w3_08_async_queue_pcache_general.el --- Real 5-step async, queue, pcache, persist, gcmh & general workflow -*- lexical-binding: t; -*-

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

;; Isolate persistent directories inside xray-out-dir before packages load
(defvar pcache-directory
  (file-name-as-directory (expand-file-name "pcache_store" xray-out-dir)))
(defvar persist--directory-location
  (expand-file-name "persist_store" xray-out-dir))
(make-directory pcache-directory t)
(make-directory persist--directory-location t)

;; Scenario-local state for keymap & persistence steps
(defvar xray-general-test-map (make-sparse-keymap))
(defvar xray-general--cond-active nil)
(defvar xray-async--seed 1024)
(defvar xray-async--tag "xray-worker")
(defvar xray--persisted-catalog nil)

;; Step 1: Load aio, async, deferred, queue, pcache, persist, gcmh, and general
(xray-run-step
 "step_1_load_async_queue_pcache_general_stack"
 (let ((before-feats (length features)))
   (require 'aio)
   (require 'async)
   (require 'deferred)
   (require 'queue)
   (require 'generator)
   (require 'pcache)
   (require 'persist)
   (require 'gcmh)
   (require 'general)
   (setq pcache-directory
         (file-name-as-directory (expand-file-name "pcache_store" xray-out-dir))
         persist--directory-location
         (expand-file-name "persist_store" xray-out-dir))
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats))))))
     (list
      (cons 'contract
            (list
             (cons 'aio_loaded (if (featurep 'aio) t :json-false))
             (cons 'async_loaded (if (featurep 'async) t :json-false))
             (cons 'deferred_loaded (if (featurep 'deferred) t :json-false))
             (cons 'queue_loaded (if (featurep 'queue) t :json-false))
             (cons 'pcache_loaded (if (featurep 'pcache) t :json-false))
             (cons 'persist_loaded (if (featurep 'persist) t :json-false))
             (cons 'gcmh_loaded (if (featurep 'gcmh) t :json-false))
             (cons 'general_loaded (if (featurep 'general) t :json-false))
             (cons 'features_added (- after-feats before-feats))))
      (cons 'data_shape
            (list
             (cons 'features_added_count (- after-feats before-feats))
             (cons 'sample_features_added (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list
             (cons 'elc_bytecode_loading t)
             (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Scan seq.el definitions and run 5,000-item multi-lane priority queue + FIFO queue ops
(xray-run-step
 "step_2_queue_and_priority_scheduler_5000"
 (let ((src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
       (src-buf (generate-new-buffer "*xray-seq-scan*"))
       (rpt-buf (generate-new-buffer "*xray-queue-report*"))
       (sym-names nil)
       (lanes (make-vector 8 nil))
       (staging (make-queue))
       (total-items 5000)
       (preempted-cnt 0)
       (drained-cnt 0)
       (last-prio -1)
       (monotonic-ok t)
       (checksum 0)
       (lane-lengths nil)
       (iter-sample nil)
       (iter-exhausted nil)
       (staging-mid-len 0))
   (unwind-protect
       (progn
         (dotimes (p 8)
           (aset lanes p (make-queue)))
         ;; Scan real Emacs seq.el definitions as task templates
         (with-current-buffer src-buf
           (insert-file-contents src)
           (goto-char (point-min))
           (while (re-search-forward
                   "^(\\(?:cl-\\)?def\\(?:un\\|macro\\|subst\\)[ \t]+\\([[:alnum:]-]+\\)"
                   nil t)
             (push (match-string-no-properties 1) sym-names)))
         (setq sym-names (or (nreverse sym-names) (list "seq-default")))
         (let ((sym-vec (vconcat sym-names))
               (sym-n 0))
           (setq sym-n (length sym-vec))
           ;; Enqueue 5,000 deterministic tasks into 8 priority lanes (prepend urgent mod 17)
           (dotimes (i total-items)
             (let* ((prio (mod (+ (* i 5) (mod i 3)) 8))
                    (sym (aref sym-vec (mod i sym-n)))
                    (item (list prio i sym))
                    (q (aref lanes prio)))
               (if (zerop (mod i 17))
                   (progn
                     (queue-prepend q item)
                     (setq preempted-cnt (1+ preempted-cnt)))
                 (queue-enqueue q item))))
           ;; Record lane lengths and inspect first/last/nth/copy/iter on lane 0
           (setq lane-lengths
                 (cl-loop for p from 0 below 8
                          collect (queue-length (aref lanes p))))
           (let* ((q0 (aref lanes 0))
                  (q0-copy (queue-copy q0))
                  (first0 (queue-first q0))
                  (last0 (queue-last q0))
                  (nth10 (queue-nth q0 10))
                  (it (queue-iter q0-copy)))
             (dotimes (_ 5)
               (let ((v (iter-next it)))
                 (push (vector (nth 0 v) (nth 1 v) (nth 2 v)) iter-sample)))
             (setq iter-sample (vconcat (nreverse iter-sample)))
             (queue-clear q0-copy)
             ;; Test iter-end-of-sequence on a tiny 3-item queue
             (let ((tiny (make-queue)))
               (queue-enqueue tiny 'a)
               (queue-enqueue tiny 'b)
               (queue-enqueue tiny 'c)
               (let ((tit (queue-iter tiny)))
                 (condition-case nil
                     (dotimes (_ 5) (iter-next tit))
                   (iter-end-of-sequence (setq iter-exhausted t)))))
             ;; Drain all 5,000 items in strict priority order 0..7
             (dotimes (p 8)
               (let ((q (aref lanes p)))
                 (while (not (queue-empty q))
                   (let* ((item (queue-dequeue q))
                          (ip (car item))
                          (id (cadr item)))
                     (when (< ip last-prio)
                       (setq monotonic-ok nil))
                     (setq last-prio ip
                           drained-cnt (1+ drained-cnt)
                           checksum (mod (+ (* checksum 131) (* (1+ ip) 31) id) 1000000007))))))
             ;; Also run 5,000-item FIFO staging queue (enqueue 5000, dequeue 2500, prepend 250, drain 2750)
             (dotimes (i total-items)
               (queue-enqueue staging i))
             (dotimes (_ 2500)
               (queue-dequeue staging))
             (dotimes (i 250)
               (queue-prepend staging (+ 10000 i)))
             (setq staging-mid-len (queue-length staging))
             (while (not (queue-empty staging))
               (queue-dequeue staging))
             ;; Render summary buffer with text properties + overlays for X-ray snapshot
             (with-current-buffer rpt-buf
               (insert (format "Priority Queue Scheduler Report (seq.el defs=%d, total=%d)\n"
                               sym-n total-items))
               (put-text-property (point-min) (line-end-position) 'face 'bold)
               (dotimes (p 8)
                 (let ((bol (point)))
                   (insert (format "Lane %d: len=%d\n" p (nth p lane-lengths)))
                   (put-text-property bol (1- (point)) 'face
                                      (if (< p 2) 'font-lock-warning-face 'font-lock-keyword-face))
                   (when (= p 0)
                     (let ((ov (make-overlay bol (1- (point)))))
                       (overlay-put ov 'face 'highlight)
                       (overlay-put ov 'xray-lane p)))))
               (insert (format "First@0=%S Last@0=%S Nth10@0=%S\n" first0 last0 nth10))
               (insert (format "Drained=%d Checksum=%d StagingMid=%d\n"
                               drained-cnt checksum staging-mid-len))
               (goto-char (point-min))
               (let ((snap (xray--buffer-snapshot)))
                 (setcdr (assq 'contract snap)
                         (append
                          (cdr (assq 'contract snap))
                          (list
                           (cons 'seq_el_defs_scanned sym-n)
                           (cons 'total_items_enqueued total-items)
                           (cons 'preempted_count preempted-cnt)
                           (cons 'lane_lengths lane-lengths)
                           (cons 'drained_count drained-cnt)
                           (cons 'priority_monotonic_ok (if monotonic-ok t :json-false))
                           (cons 'drain_checksum checksum)
                           (cons 'iter_sample iter-sample)
                           (cons 'iter_exhausted_ok (if iter-exhausted t :json-false))
                           (cons 'copy_cleared_empty (if (queue-empty q0-copy) t :json-false))
                           (cons 'staging_mid_length staging-mid-len)
                           (cons 'staging_empty_after_drain (if (queue-empty staging) t :json-false)))))
                 (append snap
                         (list (cons 'invariants
                                     (list (cons 'queue_fifo_and_prepend t)
                                           (cons 'generator_iterator_used t)
                                           (cons 'overlays_active t)
                                           (cons 'text_properties_active t))))))))))
     (when (buffer-live-p src-buf) (kill-buffer src-buf))
     (when (buffer-live-p rpt-buf) (kill-buffer rpt-buf)))))

;; Step 3: Persistent caching (pcache + persist) inside xray-out-dir & GCMH threshold lifecycle
(xray-run-step
 "step_3_pcache_persist_and_gcmh_lifecycle"
 (let ((agents-src (expand-file-name "AGENTS.md"))
       (audit-buf (generate-new-buffer "*xray-cache-audit*"))
       (headings nil)
       (pcache-count 200)
       (reloaded-count 0)
       (reloaded-match t)
       (expired-gone nil)
       (valid-ttl-kept nil)
       (invalidated-gone nil)
       (persist-restored-ok nil)
       (persist-reset-ok nil)
       (persist-bytes 0)
       (persist-sha "")
       (orig-gc-thresh gc-cons-threshold)
       (gcmh-high-ok nil)
       (gcmh-low-ok nil))
   (unwind-protect
       (progn
         ;; Extract deterministic headings from tracked AGENTS.md
         (with-temp-buffer
           (insert-file-contents agents-src)
           (goto-char (point-min))
           (while (re-search-forward "^#+[ \t]+\\(.+\\)$" nil t)
             (push (match-string-no-properties 1) headings)))
         (setq headings (or (nreverse headings) (list "Root")))
         ;; 1) pcache lifecycle: populate, TTL expire/purge, invalidate, save, evict, reload from disk
         (clrhash *pcache-repositories*)
         (pcache-destroy-repository "xray-repo")
         (let ((repo (pcache-repository "xray-repo"))
               (hvec (vconcat headings))
               (hlen (length headings)))
           (dotimes (i pcache-count)
             (let ((key (intern (format "k-%03d" i)))
                   (val (list :idx i
                              :score (* (1+ i) 17)
                              :heading (aref hvec (mod i hlen)))))
               (pcache-put repo key val)))
           ;; Add 10 valid TTL entries and 10 pre-expired TTL (-1) entries
           (dotimes (j 10)
             (pcache-put repo (intern (format "ttl-ok-%d" j)) (+ 1000 j) 3600)
             (pcache-put repo (intern (format "ttl-exp-%d" j)) (+ 2000 j) -1))
           ;; Invalidate 5 regular keys and purge expired TTL entries
           (dotimes (k 5)
             (pcache-invalidate repo (intern (format "k-%03d" k))))
           (pcache-purge-invalid repo)
           (pcache-save repo t))
         ;; Drop in-memory cache and reload strictly from disk file in pcache-directory
         (remhash "xray-repo" *pcache-repositories*)
         (let ((reloaded (pcache-repository "xray-repo"))
               (hvec (vconcat headings))
               (hlen (length headings)))
           (pcache-map reloaded (lambda (_k _v) (setq reloaded-count (1+ reloaded-count))))
           (setq expired-gone (not (pcache-has reloaded 'ttl-exp-0))
                 valid-ttl-kept (eql (pcache-get reloaded 'ttl-ok-4) 1004)
                 invalidated-gone (not (pcache-has reloaded 'k-002)))
           (cl-loop for i from 5 below pcache-count
                    for key = (intern (format "k-%03d" i))
                    for val = (pcache-get reloaded key)
                    for expected = (list :idx i
                                         :score (* (1+ i) 17)
                                         :heading (aref hvec (mod i hlen)))
                    unless (equal val expected)
                    do (setq reloaded-match nil)))
         ;; 2) persist lifecycle: define symbol, store 150 deterministic records, save, reset, reload, hash
         (persist-unpersist 'xray--persisted-catalog)
         (setq xray--persisted-catalog (list :schema 1 :items nil))
         (persist-location 'xray--persisted-catalog persist--directory-location)
         (let ((old-pfile (persist--file-location 'xray--persisted-catalog)))
           (when (file-exists-p old-pfile)
             (delete-file old-pfile)))
         (persist-symbol 'xray--persisted-catalog (list :schema 1 :items nil))
         (let* ((hvec (vconcat headings))
                (hlen (length headings))
                (items (cl-loop for i from 0 below 150
                                collect (list i (aref hvec (mod i hlen)) (* i 23)))))
           (setq xray--persisted-catalog (list :schema 1 :items items))
           (persist-save 'xray--persisted-catalog)
           (persist-reset 'xray--persisted-catalog)
           (setq persist-reset-ok
                 (if (persist-equal xray--persisted-catalog (list :schema 1 :items nil)) t nil))
           (persist-load 'xray--persisted-catalog)
           (setq persist-restored-ok
                 (if (persist-equal xray--persisted-catalog (list :schema 1 :items items)) t nil))
           (let ((pfile (persist--file-location 'xray--persisted-catalog)))
             (with-temp-buffer
               (insert-file-contents-literally pfile)
               (setq persist-bytes (buffer-size)
                     persist-sha (secure-hash 'sha256 (current-buffer))))))
         (persist-unpersist 'xray--persisted-catalog)
         ;; 3) gcmh lifecycle: activate mode, check high threshold, run idle GC, verify low threshold, disable
         (unwind-protect
             (progn
               (gcmh-mode 1)
               (gcmh-set-high-threshold)
               (setq gcmh-high-ok (= gc-cons-threshold gcmh-high-cons-threshold))
               (gcmh-idle-garbage-collect)
               (setq gcmh-low-ok (= gc-cons-threshold gcmh-low-cons-threshold)))
           (when (bound-and-true-p gcmh-mode)
             (gcmh-mode -1))
           (when (timerp gcmh-idle-timer)
             (cancel-timer gcmh-idle-timer)
             (setq gcmh-idle-timer nil))
           (setq gc-cons-threshold orig-gc-thresh))
         ;; Render deterministic audit buffer
         (with-current-buffer audit-buf
           (insert "Persistence & GCMH Audit\n")
           (put-text-property (point-min) (line-end-position) 'face 'bold)
           (insert (format "pcache_entries_reloaded: %d\n" reloaded-count))
           (insert (format "pcache_exact_match: %s\n" reloaded-match))
           (insert (format "persist_bytes: %d\n" persist-bytes))
           (insert (format "persist_sha256: %s\n" persist-sha))
           (insert (format "gcmh_high_ok: %s gcmh_low_ok: %s\n" gcmh-high-ok gcmh-low-ok))
           (goto-char (point-min))
           (let ((snap (xray--buffer-snapshot)))
             (setcdr (assq 'contract snap)
                     (append
                      (cdr (assq 'contract snap))
                      (list
                       (cons 'agents_headings_extracted (length headings))
                       (cons 'pcache_reloaded_entries reloaded-count)
                       (cons 'pcache_reloaded_exact_match (if reloaded-match t :json-false))
                       (cons 'pcache_expired_purged (if expired-gone t :json-false))
                       (cons 'pcache_valid_ttl_kept (if valid-ttl-kept t :json-false))
                       (cons 'pcache_invalidated_removed (if invalidated-gone t :json-false))
                       (cons 'persist_reset_ok (if persist-reset-ok t :json-false))
                       (cons 'persist_restored_ok (if persist-restored-ok t :json-false))
                       (cons 'persist_file_bytes persist-bytes)
                       (cons 'persist_file_sha256 persist-sha)
                       (cons 'gcmh_high_threshold_ok (if gcmh-high-ok t :json-false))
                       (cons 'gcmh_low_threshold_ok (if gcmh-low-ok t :json-false)))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'eieio_persistent_roundtrip t)
                                       (cons 'persist_serialization_roundtrip t)
                                       (cons 'gcmh_threshold_transitions t)
                                       (cons 'disk_io_write t))))))))
     (when (buffer-live-p audit-buf) (kill-buffer audit-buf)))))

;; Step 4: general.el keymap construction (100+ bindings), translation, unbind, predicate & lookup audit
(xray-run-step
 "step_4_general_keymap_100_bindings_and_lookup"
 (let ((buf (generate-new-buffer "*xray-general-keymap*"))
       (out-file (expand-file-name "general_keymap_report.txt" xray-out-dir))
       (prefixes '("a" "b" "f" "g"))
       (letters (cl-loop for ch from ?a to ?z collect (char-to-string ch)))
       (expected-pairs nil)
       (verified-cnt 0)
       (mismatch-cnt 0)
       (pred-true-binding nil)
       (pred-false-binding nil)
       (swap-ok nil)
       (unbind-ok nil)
       (recorded-count 0))
   (unwind-protect
       (progn
         ;; Reset isolated test keymap, prefix command/map, and general-keybindings entries
         (setq xray-general-test-map (make-sparse-keymap)
               general-keybindings (assq-delete-all 'xray-general-test-map general-keybindings))
         (when (boundp 'xray-ext-prefix-map) (makunbound 'xray-ext-prefix-map))
         (when (fboundp 'xray-ext-prefix-cmd) (fmakunbound 'xray-ext-prefix-cmd))
         ;; Create custom leader definer via general-create-definer (eval so macro is bound before expansion)
         (eval '(general-create-definer xray-leader-def
                  :keymaps 'xray-general-test-map
                  :prefix "C-c")
               t)
         ;; Bind 104 keys across 4 sub-prefixes (4 x 26) using xray-leader-def
         (dolist (pfx prefixes)
           (let ((pairs nil))
             (dolist (ltr letters)
               (let* ((kseq (format "%s %s" pfx ltr))
                      (full-kseq (format "C-c %s %s" pfx ltr))
                      (cmd (intern (format "xray-cmd-%s-%s" pfx ltr))))
                 (fset cmd (lambda () (interactive) cmd))
                 (push cmd pairs)
                 (push kseq pairs)
                 (push (cons full-kseq cmd) expected-pairs)))
             (apply #'general-define-key
                    :keymaps 'xray-general-test-map
                    :prefix "C-c"
                    pairs)))
         ;; Bind 12 additional top-level, prefix-command, and extended :predicate / :which-key keys
         (general-def xray-general-test-map
           :prefix "C-c"
           "1" '(xray-cmd-slot-1 :which-key "slot one")
           "2" '(xray-cmd-slot-2 :which-key "slot two")
           "3" '(xray-cmd-slot-3 :which-key "slot three")
           "4" '(xray-cmd-slot-4 :which-key "slot four")
           "x p" '(:prefix-command xray-ext-prefix-cmd :prefix-map xray-ext-prefix-map :prefix-name "Xray Ext")
           "x c" '(xray-cmd-cond :predicate xray-general--cond-active :which-key "conditional")
           "u 1" 'xray-cmd-unbind-1
           "u 2" 'xray-cmd-unbind-2
           "u 3" 'xray-cmd-unbind-3
           "u 4" 'xray-cmd-unbind-4)
         (eval '(xray-leader-def
                  "s 1" 'xray-cmd-swap-left
                  "s 2" 'xray-cmd-swap-right)
               t)
         ;; Swap two keys via general-swap-key and unbind 4 keys via general-unbind
         (general-swap-key '(nil) 'xray-general-test-map
           "C-c s 1" "C-c s 2")
         (general-unbind xray-general-test-map
           :prefix "C-c"
           "u 1" "u 2" "u 3" "u 4")
         ;; Verify all 104 prefix bindings + 4 slot bindings via lookup-key
         (dolist (slot '(("C-c 1" . xray-cmd-slot-1)
                         ("C-c 2" . xray-cmd-slot-2)
                         ("C-c 3" . xray-cmd-slot-3)
                         ("C-c 4" . xray-cmd-slot-4)))
           (push slot expected-pairs))
         (setq expected-pairs (nreverse expected-pairs))
         (dolist (pair expected-pairs)
           (let ((actual (lookup-key xray-general-test-map (kbd (car pair)))))
             (if (eq actual (cdr pair))
                 (setq verified-cnt (1+ verified-cnt))
               (setq mismatch-cnt (1+ mismatch-cnt)))))
         (setq swap-ok
               (and (eq (lookup-key xray-general-test-map (kbd "C-c s 1")) 'xray-cmd-swap-right)
                    (eq (lookup-key xray-general-test-map (kbd "C-c s 2")) 'xray-cmd-swap-left)))
         (setq unbind-ok
               (and (null (lookup-key xray-general-test-map (kbd "C-c u 1")))
                    (null (lookup-key xray-general-test-map (kbd "C-c u 2")))
                    (null (lookup-key xray-general-test-map (kbd "C-c u 3")))
                    (null (lookup-key xray-general-test-map (kbd "C-c u 4")))))
         ;; Verify :predicate menu-item filtering via active local keymap + key-binding
         (with-current-buffer buf
           (use-local-map xray-general-test-map)
           (setq xray-general--cond-active t)
           (setq pred-true-binding (key-binding (kbd "C-c x c")))
           (setq xray-general--cond-active nil)
           (setq pred-false-binding (key-binding (kbd "C-c x c")))
           ;; Inspect general-keybindings ledger for xray-general-test-map
           (let* ((kcons (assq 'xray-general-test-map general-keybindings))
                  (scons (assq nil (cdr kcons)))
                  (entries (general-sort-by-car (copy-sequence (cdr scons)))))
             (setq recorded-count (length entries))
             (insert (format "General Keybindings Report (recorded=%d, verified=%d)\n"
                             recorded-count verified-cnt))
             (put-text-property (point-min) (line-end-position) 'face 'bold)
             (dolist (entry entries)
               (let ((bol (point)))
                 (insert (format "%-16s -> %-24s (prev=%s)\n"
                                 (key-description (car entry))
                                 (nth 1 entry)
                                 (nth 2 entry)))
                 (put-text-property bol (+ bol 16) 'face 'font-lock-constant-face)))
             (write-region (point-min) (point-max) out-file nil 'silent)
             (let ((sha (secure-hash 'sha256 (current-buffer)))
                   (snap (xray--buffer-snapshot)))
               (setcdr (assq 'contract snap)
                       (append
                        (cdr (assq 'contract snap))
                        (list
                         (cons 'bindings_expected (length expected-pairs))
                         (cons 'bindings_verified verified-cnt)
                         (cons 'bindings_mismatched mismatch-cnt)
                         (cons 'general_recorded_entries recorded-count)
                         (cons 'swap_key_ok (if swap-ok t :json-false))
                         (cons 'unbind_keys_ok (if unbind-ok t :json-false))
                         (cons 'predicate_when_true (if (eq pred-true-binding 'xray-cmd-cond) t :json-false))
                         (cons 'predicate_when_false (if (null pred-false-binding) t :json-false))
                         (cons 'prefix_cmd_bound (if (eq (lookup-key xray-general-test-map (kbd "C-c x p"))
                                                         'xray-ext-prefix-cmd)
                                                     t :json-false))
                         (cons 'report_sha256 sha))))
               (append snap
                       (list (cons 'invariants
                                   (list (cons 'general_keymap_construction t)
                                         (cons 'predicate_menu_item_filter t)
                                         (cons 'text_properties_active t)
                                         (cons 'disk_io_write t)))))))))
     (when (buffer-live-p buf) (kill-buffer buf)))))

;; Step 5: aio coroutines/promises/select/sem + deferred DAG/flush + async subprocess futures
(xray-run-step
 "step_5_aio_deferred_async_resolution"
 (let ((buf (generate-new-buffer "*xray-async-results*"))
       (aio-res nil)
       (def-pipe-res nil)
       (def-par-res nil)
       (def-earlier-res nil)
       (def-loop-cnt 0)
       (def-try-log nil)
       (async-future-res nil)
       (async-stream-phases nil)
       (async-stream-final nil)
       (purecopy-ok nil))
   (unwind-protect
       (progn
         ;; Part A: aio promises, aio-select, aio-all, aio-sem, aio-catch/cancel, aio-make-callback + aio-chain
         (let* ((main-coro
                 (aio-lambda ()
                   ;; 1) aio-select over 20 timer-resolved promises
                   (let* ((promises (cl-loop for i from 1 to 20
                                             collect (let ((p (aio-promise))
                                                           (val (* i i)))
                                                       (run-at-time 0 nil #'aio-resolve p
                                                                    (let ((v val)) (lambda () v)))
                                                       p)))
                          (sel (aio-make-select promises))
                          (sel-sum 0)
                          (sel-cnt 0))
                     (while (< sel-cnt 20)
                       (let* ((ready-p (aio-await (aio-select sel)))
                              (val (funcall (aio-result ready-p))))
                         (setq sel-sum (+ sel-sum val)
                               sel-cnt (1+ sel-cnt))))
                     ;; 2) aio-all over 10 coroutine promises
                     (let* ((worker (aio-lambda (n)
                                      (aio-await (aio-sleep 0))
                                      (* n 10)))
                            (workers (cl-loop for k from 1 to 10 collect (funcall worker k)))
                            (all-vals nil))
                       (aio-await (aio-all workers))
                       (setq all-vals (mapcar (lambda (p) (funcall (aio-result p))) workers))
                       ;; 3) aio-sem serialization (sem=1 across 6 steps)
                       (let ((sem (aio-sem 1))
                             (sem-sum 0))
                         (dotimes (s 6)
                           (aio-await (aio-sem-wait sem))
                           (setq sem-sum (+ sem-sum (1+ s)))
                           (aio-sem-post sem))
                         ;; 4) aio-catch on aio-cancel and errored aio-with-promise
                         (let ((p-cancel (aio-promise))
                               (p-err (aio-promise))
                               (c-res nil)
                               (e-res nil))
                           (aio-cancel p-cancel 'user-abort)
                           (setq c-res (aio-await (aio-catch p-cancel)))
                           (aio-with-promise p-err (error "boom-%d" 42))
                           (setq e-res (aio-await (aio-catch p-err)))
                           ;; 5) aio-make-callback + aio-chain driven deterministically by local timers
                           (let* ((cb-pair (aio-make-callback :tag 'tick))
                                  (cb (car cb-pair))
                                  (pchain (cdr cb-pair))
                                  (chain-vals nil))
                             (dotimes (tidx 5)
                               (run-at-time 0 nil cb (* (1+ tidx) 100)))
                             (dotimes (_ 5)
                               (let ((ev (aio-chain pchain)))
                                 (push ev chain-vals)))
                             (list :select-cnt sel-cnt
                                   :select-sum sel-sum
                                   :all-vals all-vals
                                   :sem-sum sem-sum
                                   :cancel-kind (car c-res)
                                   :cancel-err (car (cdr c-res))
                                   :error-kind (car e-res)
                                   :error-msg (cadr (cdr e-res))
                                   :chain-events (nreverse chain-vals))))))))))
           (setq aio-res (aio-wait-for (funcall main-coro))))
         ;; Part B: deferred DAG (deferred:$, deferred:parallel, deferred:earlier, deferred:loop, deferred:try)
         (deferred:clear-queue)
         (let ((pipe-out nil)
               (par-out nil)
               (earlier-out nil))
           (deferred:$
             (deferred:next (lambda () 10))
             (deferred:nextc it (lambda (x) (+ x 32)))
             (deferred:nextc it (lambda (x) (setq pipe-out (* x 2)))))
           (deferred:$
             (deferred:parallel
               (list (deferred:next (lambda () 'p1))
                     (deferred:next (lambda () 'p2))
                     (deferred:next (lambda () 'p3))
                     (deferred:next (lambda () 'p4))
                     (deferred:next (lambda () 'p5))))
             (deferred:nextc it (lambda (xs) (setq par-out xs))))
           (deferred:$
             (deferred:earlier
               (deferred:next (lambda () 'first-winner))
               (deferred:next (lambda () 'second-loser)))
             (deferred:nextc it (lambda (w) (setq earlier-out w))))
           (deferred:$
             (deferred:loop 50 (lambda (_i) (setq def-loop-cnt (1+ def-loop-cnt)))))
           (deferred:try
             (deferred:$
               (deferred:next (lambda () (error "deferred-boom")))
               (deferred:nextc it (lambda (_) 'unreachable)))
             :catch (lambda (err) (push (list 'caught (cadr err)) def-try-log) 'recovered)
             :finally (lambda (v) (push (list 'finally v) def-try-log)))
           (deferred:flush-queue!)
           (setq def-pipe-res pipe-out
                 def-par-res par-out
                 def-earlier-res earlier-out
                 def-try-log (nreverse def-try-log)))
         ;; Part C: async.el purecopy, async-inject-variables, and batch-safe subprocess futures
         (let* ((propertized (propertize "xray-worker" 'face 'bold 'xray-meta 1))
                (stripped (async--purecopy (list propertized (cons propertized 99)))))
           (setq purecopy-ok
                 (and (null (text-properties-at 0 (car stripped)))
                      (null (text-properties-at 0 (caadr stripped)))
                      (string= (car stripped) "xray-worker"))))
         (let* ((async-process-noquery-on-exit t)
                (xray-async--tag (propertize "xray-worker" 'face 'italic))
                (inj (async-inject-variables "\\`xray-async--" nil nil t))
                (fut1 (async-start
                       `(lambda ()
                          ,inj
                          (let ((acc 0))
                            (dotimes (i xray-async--seed)
                              (setq acc (+ acc (mod (* i 7) 13))))
                            (list :tag xray-async--tag :seed xray-async--seed :acc acc)))))
                (fut2 (async-start
                       (lambda ()
                         (async-send :phase 'scan :progress 50)
                         (async-send :phase 'reduce :progress 100)
                         (list :status 'ok :sum (/ (* 99 100) 2)))
                       (lambda (res)
                         (if (async-message-p res)
                             (push (plist-get res :phase) async-stream-phases)
                           (setq async-stream-final res))))))
           (setq async-future-res (async-get fut1))
           (async-wait fut2)
           (setq async-stream-phases (nreverse async-stream-phases)))
         ;; Render deterministic verification buffer
         (with-current-buffer buf
           (insert "Async / AIO / Deferred Resolution Report\n")
           (put-text-property (point-min) (line-end-position) 'face 'bold)
           (insert (format "aio_select: cnt=%d sum=%d\n"
                           (plist-get aio-res :select-cnt)
                           (plist-get aio-res :select-sum)))
           (insert (format "aio_all: %S\n" (plist-get aio-res :all-vals)))
           (insert (format "aio_chain: %S\n" (plist-get aio-res :chain-events)))
           (insert (format "deferred: pipe=%S par=%S earlier=%S loop=%d\n"
                           def-pipe-res def-par-res def-earlier-res def-loop-cnt))
           (insert (format "async: future=%S phases=%S final=%S\n"
                           async-future-res async-stream-phases async-stream-final))
           (goto-char (point-min))
           (let ((snap (xray--buffer-snapshot)))
             (setcdr (assq 'contract snap)
                     (append
                      (cdr (assq 'contract snap))
                      (list
                       (cons 'aio_select_count (plist-get aio-res :select-cnt))
                       (cons 'aio_select_sum (plist-get aio-res :select-sum))
                       (cons 'aio_all_results (vconcat (plist-get aio-res :all-vals)))
                       (cons 'aio_sem_sum (plist-get aio-res :sem-sum))
                       (cons 'aio_cancel_kind (symbol-name (plist-get aio-res :cancel-kind)))
                       (cons 'aio_cancel_err (symbol-name (plist-get aio-res :cancel-err)))
                       (cons 'aio_error_kind (symbol-name (plist-get aio-res :error-kind)))
                       (cons 'aio_error_msg (plist-get aio-res :error-msg))
                       (cons 'aio_chain_events
                             (vconcat (mapcar (lambda (ev)
                                                (vector (symbol-name (car ev)) (cadr ev)))
                                              (plist-get aio-res :chain-events))))
                       (cons 'deferred_pipeline_result def-pipe-res)
                       (cons 'deferred_parallel_results (mapcar #'symbol-name def-par-res))
                       (cons 'deferred_earlier_result (symbol-name def-earlier-res))
                       (cons 'deferred_loop_count def-loop-cnt)
                       (cons 'deferred_try_log_count (length def-try-log))
                       (cons 'deferred_queue_empty (if (null deferred:queue) t :json-false))
                       (cons 'async_purecopy_stripped (if purecopy-ok t :json-false))
                       (cons 'async_future_tag (plist-get async-future-res :tag))
                       (cons 'async_future_seed (plist-get async-future-res :seed))
                       (cons 'async_future_acc (plist-get async-future-res :acc))
                       (cons 'async_stream_phases (mapcar #'symbol-name async-stream-phases))
                       (cons 'async_stream_status (symbol-name (plist-get async-stream-final :status)))
                       (cons 'async_stream_sum (plist-get async-stream-final :sum)))))
             (append snap
                     (list (cons 'invariants
                                 (list (cons 'aio_coroutine_generators t)
                                       (cons 'deferred_dag_flush t)
                                       (cons 'async_subprocess_futures t)
                                       (cons 'text_properties_active t))))))))
     (when (buffer-live-p buf) (kill-buffer buf)))))
;;; w3_08_async_queue_pcache_general.el ends here
