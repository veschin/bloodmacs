;;; xray_probe.el --- Full-spectrum 6-layer E2E telemetry, call-tree, op-mix & dep-graph probe -*- lexical-binding: t; -*-

(require 'json)
(require 'cl-lib)

(defvar xray--mode (or (getenv "XRAY_MODE") "clean")) ; "clean" | "profile" | "ops"
(defvar xray--after-change-count 0)

;; Elementary operation counters (populated only in XRAY_MODE=ops)
(defvar xray--ops (make-hash-table :test 'equal))
(defvar xray--insert-bytes 0)
(defvar xray--last-edit-pos nil)
(defvar xray--local-edits 0)
(defvar xray--total-edits 0)
(defvar xray--ppss-span-sum 0)
(defvar xray--regex-set (make-hash-table :test 'equal))
(defvar xray--subprocesses nil)
(defvar xray--dep-edges nil)
(defvar xray--req-stack nil)
(defvar xray--in-probe nil)

(defun xray--inc (k &optional n)
  (unless xray--in-probe
    (puthash k (+ (gethash k xray--ops 0) (or n 1)) xray--ops)))

(defun xray--reset-ops ()
  (clrhash xray--ops)
  (setq xray--insert-bytes 0
        xray--last-edit-pos nil
        xray--local-edits 0
        xray--total-edits 0
        xray--ppss-span-sum 0
        xray--subprocesses nil
        xray--dep-edges nil
        xray--after-change-count 0)
  (clrhash xray--regex-set))

(defun xray--after-change-hook (_beg _end _len)
  (setq xray--after-change-count (1+ xray--after-change-count)))

(defun xray--track-edit (pos)
  (unless xray--in-probe
    (setq xray--total-edits (1+ xray--total-edits))
    (when (and xray--last-edit-pos (<= (abs (- pos xray--last-edit-pos)) 256))
      (setq xray--local-edits (1+ xray--local-edits)))
    (setq xray--last-edit-pos pos)))

(defun xray--summarize-git-args (prog args)
  "Format program + meaningful subcommand/flags (skipping boilerplate git -c flags)."
  (let ((kept nil)
        (tail args)
        (skip-next nil))
    (while tail
      (let ((a (format "%s" (car tail))))
        (cond
         (skip-next (setq skip-next nil))
         ((member a '("-c" "-C" "--git-dir" "--work-tree")) (setq skip-next t))
         ((member a '("--no-pager" "--literal-pathspecs" "--no-optional-locks")) nil)
         (t (push a kept))))
      (setq tail (cdr tail)))
    (let ((clean (nreverse kept)))
      (mapconcat #'identity (cons (file-name-nondirectory (format "%s" prog))
                                  (cl-subseq clean 0 (min 4 (length clean))))
                 " "))))

(defun xray--install-op-probes ()
  "Attach lightweight boundary counters to elementary primitives (ops pass only)."
  ;; Package dependency graph
  (advice-add 'require :around
              (lambda (orig feat &rest args)
                (if xray--in-probe
                    (apply orig feat args)
                  (let* ((parent (or (car xray--req-stack) "ROOT"))
                         (fname (if (symbolp feat) (symbol-name feat) (format "%S" feat)))
                         (already (featurep feat)))
                    (xray--inc "require")
                    (unless already
                      (push (list (cons 'from parent) (cons 'to fname)) xray--dep-edges))
                    (let ((xray--req-stack (cons fname xray--req-stack)))
                      (apply orig feat args))))))
  (advice-add 'load :before (lambda (&rest _) (xray--inc "load")))

  ;; Subprocess tracing (capture exact program + meaningful subcommand)
  (advice-add 'call-process :before
              (lambda (prog &optional _infile _buf _disp &rest args)
                (unless xray--in-probe
                  (xray--inc "call_process")
                  (push (xray--summarize-git-args prog args) xray--subprocesses))))
  (advice-add 'start-process :before
              (lambda (_name _buf prog &rest args)
                (unless xray--in-probe
                  (xray--inc "start_process")
                  (push (xray--summarize-git-args prog args) xray--subprocesses))))

  ;; VFS / File I/O
  (advice-add 'insert-file-contents :before (lambda (&rest _) (xray--inc "insert_file_contents")))
  (advice-add 'write-region :before (lambda (&rest _) (xray--inc "write_region")))
  (advice-add 'expand-file-name :before (lambda (&rest _) (xray--inc "expand_file_name")))
  (advice-add 'file-exists-p :before (lambda (&rest _) (xray--inc "file_exists_p")))
  (advice-add 'file-attributes :before (lambda (&rest _) (xray--inc "file_attributes")))

  ;; Document mutations + edit locality
  (advice-add 'insert :before
              (lambda (&rest args)
                (unless xray--in-probe
                  (xray--inc "insert")
                  (xray--track-edit (point))
                  (dolist (a args)
                    (cond
                     ((stringp a) (setq xray--insert-bytes (+ xray--insert-bytes (string-bytes a))))
                     ((characterp a) (setq xray--insert-bytes (1+ xray--insert-bytes))))))))
  (advice-add 'delete-region :before
              (lambda (beg _end)
                (unless xray--in-probe
                  (xray--inc "delete_region")
                  (xray--track-edit beg))))
  (advice-add 'replace-match :before
              (lambda (&rest _)
                (unless xray--in-probe
                  (xray--inc "replace_match")
                  (xray--track-edit (point)))))

  ;; Regex & Syntax scanning
  (advice-add 're-search-forward :before
              (lambda (re &rest _)
                (unless xray--in-probe
                  (xray--inc "re_search_forward")
                  (when (stringp re) (puthash re t xray--regex-set)))))
  (advice-add 're-search-backward :before
              (lambda (re &rest _)
                (unless xray--in-probe
                  (xray--inc "re_search_backward")
                  (when (stringp re) (puthash re t xray--regex-set)))))
  (advice-add 'looking-at :before
              (lambda (re &rest _)
                (unless xray--in-probe
                  (xray--inc "looking_at")
                  (when (stringp re) (puthash re t xray--regex-set)))))
  (advice-add 'string-match :before
              (lambda (re &rest _)
                (unless xray--in-probe
                  (xray--inc "string_match")
                  (when (stringp re) (puthash re t xray--regex-set)))))
  (advice-add 'parse-partial-sexp :before
              (lambda (from to &rest _)
                (unless xray--in-probe
                  (xray--inc "parse_partial_sexp")
                  (when (and (numberp from) (numberp to))
                    (setq xray--ppss-span-sum (+ xray--ppss-span-sum (abs (- to from))))))))

  ;; Text properties, Overlays, Markers, Narrowing
  (advice-add 'put-text-property :before (lambda (&rest _) (xray--inc "put_text_property")))
  (advice-add 'add-text-properties :before (lambda (&rest _) (xray--inc "add_text_properties")))
  (advice-add 'get-text-property :before (lambda (&rest _) (xray--inc "get_text_property")))
  (advice-add 'next-single-property-change :before (lambda (&rest _) (xray--inc "next_prop_change")))
  (advice-add 'make-overlay :before (lambda (&rest _) (xray--inc "make_overlay")))
  (advice-add 'overlay-put :before (lambda (&rest _) (xray--inc "overlay_put")))
  (advice-add 'overlays-in :before (lambda (&rest _) (xray--inc "overlays_in")))
  (advice-add 'set-marker :before (lambda (&rest _) (xray--inc "set_marker")))
  (advice-add 'narrow-to-region :before (lambda (&rest _) (xray--inc "narrow_to_region"))))

(when (string= xray--mode "ops")
  (xray--install-op-probes))

(defun xray--muc ()
  (if (fboundp 'memory-use-counts)
      (let ((m (memory-use-counts)))
        (if (and (listp m) (= (length m) 7)) m '(0 0 0 0 0 0 0)))
    '(0 0 0 0 0 0 0)))

(defun xray--muc-delta (a b)
  (cl-mapcar (lambda (x y) (max 0 (- y x))) a b))

(defun xray--gc-live-counts ()
  "Return alist of live object counts after GC if supported, else nil."
  (condition-case nil
      (let ((res (garbage-collect)))
        (when (and (listp res) (consp (car res)))
          (let ((get-live (lambda (sym)
                            (let ((c (assq sym res)))
                              (if (and c (numberp (nth 2 c))) (nth 2 c) 0)))))
            (list
             (cons 'live_conses (funcall get-live 'conses))
             (cons 'live_strings (funcall get-live 'strings))
             (cons 'live_string_bytes (funcall get-live 'string-bytes))
             (cons 'live_symbols (funcall get-live 'symbols))
             (cons 'live_vector_slots (funcall get-live 'vector-slots))
             (cons 'live_intervals (funcall get-live 'intervals))
             (cons 'live_buffers (funcall get-live 'buffers))))))
    (error nil)))

(defun xray--line-length-quantiles (&optional max-lines)
  "Compute p50, p95, max line length in current buffer."
  (let ((lens nil)
        (cnt 0)
        (lim (or max-lines 5000)))
    (save-excursion
      (goto-char (point-min))
      (while (and (not (eobp)) (< cnt lim))
        (let ((bol (point)))
          (end-of-line)
          (push (- (point) bol) lens)
          (setq cnt (1+ cnt))
          (forward-line 1))))
    (if (null lens)
        (list (cons 'lines_sampled 0) (cons 'p50 0) (cons 'p95 0) (cons 'max 0))
      (let* ((s (sort lens #'<))
             (n (length s)))
        (list
         (cons 'lines_sampled n)
         (cons 'p50 (nth (/ n 2) s))
         (cons 'p95 (nth (min (1- n) (/ (* n 95) 100)) s))
         (cons 'max (nth (1- n) s)))))))

(defun xray--scan-encoding (&optional max-chars)
  (let* ((limit (min (point-max) (+ (point-min) (or max-chars 150000))))
         (ascii 0) (utf8 0) (raw 0) (total 0))
    (save-excursion
      (goto-char (point-min))
      (while (< (point) limit)
        (let ((ch (char-after (point))))
          (setq total (1+ total))
          (cond
           ((< ch 128) (setq ascii (1+ ascii)))
           ((>= ch #x3fff80) (setq raw (1+ raw)))
           (t (setq utf8 (1+ utf8)))))
        (forward-char 1)))
    (list
     (cons 'sampled_chars total)
     (cons 'ascii_pct (if (> total 0) (/ (round (* 10000.0 (/ (float ascii) total))) 100.0) 100.0))
     (cons 'utf8_non_ascii_pct (if (> total 0) (/ (round (* 10000.0 (/ (float utf8) total))) 100.0) 0.0))
     (cons 'raw_non_utf8_count raw))))

(defun xray--prop-stats (&optional max-runs)
  (let ((pos (point-min)) (end (point-max)) (runs 0) (non-nil 0) (lim (or max-runs 10000)))
    (while (and (< pos end) (< runs lim))
      (let ((nxt (or (next-property-change pos nil end) end)))
        (when (text-properties-at pos) (setq non-nil (1+ non-nil)))
        (setq runs (1+ runs) pos nxt)))
    (let ((cov (- pos (point-min))))
      (list
       (cons 'prop_runs runs)
       (cons 'prop_non_nil_runs non-nil)
       (cons 'avg_prop_run_chars (if (> runs 0) (/ (round (* 10.0 (/ (float cov) runs))) 10.0) 0.0))))))

(defun xray--sample-faces (beg end max-n)
  (let ((pos (max (point-min) beg))
        (lim (min (point-max) end))
        (out nil) (n 0))
    (while (and (< pos lim) (< n max-n))
      (let* ((face (get-text-property pos 'face))
             (nxt (or (next-single-property-change pos 'face nil lim) lim)))
        (when face
          (let* ((raw-txt (buffer-substring-no-properties pos (min nxt (+ pos 28))))
                 (txt (replace-regexp-in-string "[\n\r\t]+" " " raw-txt))
                 (fname (cond
                         ((symbolp face) (symbol-name face))
                         ((and (listp face) (symbolp (car face))) (symbol-name (car face)))
                         (t (format "%S" face)))))
            (push (list (cons 'offset (- pos beg))
                        (cons 'text txt)
                        (cons 'face fname))
                  out)
            (setq n (1+ n))))
        (setq pos nxt)))
    (nreverse out)))

(defun xray--overlay-prop-keys ()
  (let ((keys (make-hash-table :test 'equal))
        (ovs (overlays-in (point-min) (point-max)))
        (out nil))
    (dolist (ov ovs)
      (let ((pl (overlay-properties ov)))
        (while pl
          (puthash (symbol-name (car pl)) (1+ (gethash (symbol-name (car pl)) keys 0)) keys)
          (setq pl (cddr pl)))))
    (maphash (lambda (k v) (push (cons k v) out)) keys)
    out))

(defun xray--buffer-snapshot (&optional face-beg face-end)
  (let ((xray--in-probe t))
    (let* ((pt (point))
           (pmin (point-min))
           (pmax (point-max))
           (ctx (replace-regexp-in-string
                 "[\n\r\t]+" " "
                 (buffer-substring-no-properties (max pmin (- pt 20)) (min pmax (+ pt 60)))))
           (ovs (overlays-in pmin pmax))
           (narrowed (not (and (= pmin 1) (= pmax (1+ (buffer-size))))))
           (faces (xray--sample-faces (or face-beg pmin) (or face-end (min pmax (+ pmin 4000))) 6))
           (enc (xray--scan-encoding 150000))
           (ll (xray--line-length-quantiles 5000))
           (ps (xray--prop-stats 10000))
           (ov-keys (xray--overlay-prop-keys)))
      (list
       (cons 'contract
             (list
              (cons 'buffer_name (buffer-name))
              (cons 'buffer_size (buffer-size))
              (cons 'line_count (count-lines pmin pmax))
              (cons 'point pt)
              (cons 'line_col (list (line-number-at-pos pt) (current-column)))
              (cons 'narrowed (if narrowed t :json-false))
              (cons 'context_sample ctx)
              (cons 'overlay_count (length ovs))
              (cons 'visible_faces_sample (or faces (vector)))))
       (cons 'data_shape
             (append
              (list
               (cons 'multibyte (if enable-multibyte-characters t :json-false))
               (cons 'overlay_count (length ovs))
               (cons 'overlay_prop_keys (or ov-keys (list)))
               (cons 'line_lengths ll))
              enc
              ps))))))

(defun xray--extract-call-stacks (log &optional max-stacks)
  "Extract full folded call-stacks (root -> ... -> leaf) from Emacs profiler log."
  (let ((stacks nil)
        (total 0)
        (edges (make-hash-table :test 'equal)))
    (when (hash-table-p log)
      (maphash
       (lambda (vec weight)
         (when (and (numberp weight) (> weight 0))
           (setq total (+ total weight))
           (let ((clean nil))
             ;; vec is leaf-first; reverse to root-first, skip probe wrappers
             (dolist (f (nreverse (append vec nil)))
               (let ((fn (cond
                          ((symbolp f) (symbol-name f))
                          ((stringp f) f)
                          (t nil))))
                 (when (and fn
                            (not (string= fn "nil"))
                            (not (string-prefix-p "xray--" fn))
                            (not (member fn '("command-line" "command-line-1" "normal-top-level" "eval" "load" "load-with-code-conversion" "eval-buffer"))))
                   (push fn clean))))
             (setq clean (nreverse clean))
             (when clean
               ;; Truncate very deep repetitive stacks to top 7 meaningful frames
               (let ((short (if (> (length clean) 7)
                                (append (cl-subseq clean 0 3) (list "...") (last clean 4))
                              clean)))
                 (push (cons weight short) stacks))
               ;; Build directed call edges caller -> callee
               (let ((tail clean))
                 (while (cdr tail)
                   (let ((ek (concat (car tail) " -> " (cadr tail))))
                     (puthash ek (+ (gethash ek edges 0) weight) edges))
                   (setq tail (cdr tail))))))))
       log))
    ;; Merge identical shortened stacks
    (let ((merged (make-hash-table :test 'equal)))
      (dolist (st stacks)
        (let ((path (mapconcat #'identity (cdr st) " -> ")))
          (puthash path (+ (gethash path merged 0) (car st)) merged)))
      (let ((m-list nil)
            (e-list nil))
        (maphash (lambda (p w) (push (cons w p) m-list)) merged)
        (maphash (lambda (e w) (push (cons w e) e-list)) edges)
        (setq m-list (sort m-list (lambda (a b) (> (car a) (car b)))))
        (setq e-list (sort e-list (lambda (a b) (> (car a) (car b)))))
        (let ((lim (or max-stacks 12)))
          (list
           (cons 'total_weight total)
           (cons 'top_call_chains
                 (or (mapcar (lambda (x)
                               (list (cons 'path (cdr x))
                                     (cons 'weight (car x))
                                     (cons 'pct (if (> total 0)
                                                    (/ (round (* 1000.0 (/ (float (car x)) total))) 10.0)
                                                  0.0))))
                             (cl-subseq m-list 0 (min lim (length m-list))))
                     (vector)))
           (cons 'top_call_edges
                 (or (mapcar (lambda (x)
                               (list (cons 'edge (cdr x))
                                     (cons 'weight (car x))
                                     (cons 'pct (if (> total 0)
                                                    (/ (round (* 1000.0 (/ (float (car x)) total))) 10.0)
                                                  0.0))))
                             (cl-subseq e-list 0 (min 15 (length e-list))))
                     (vector)))))))))

(defun xray--collect-op-summary ()
  (let ((xray--in-probe t))
    (let ((op-alist nil)
          (ppss-cnt (gethash "parse_partial_sexp" xray--ops 0))
          (ins-cnt (gethash "insert" xray--ops 0)))
      (maphash (lambda (k v) (push (cons k v) op-alist)) xray--ops)
      (setq op-alist (sort op-alist (lambda (a b) (> (cdr a) (cdr b)))))
      (list
       (cons 'counts (or op-alist (list)))
       (cons 'edit_access_pattern
             (list
              (cons 'total_edits xray--total-edits)
              (cons 'local_within_256B_pct
                    (if (> xray--total-edits 0)
                        (/ (round (* 1000.0 (/ (float xray--local-edits) xray--total-edits))) 10.0)
                      0.0))
              (cons 'total_inserted_bytes xray--insert-bytes)
              (cons 'avg_insert_bytes
                    (if (> ins-cnt 0)
                        (/ (round (* 10.0 (/ (float xray--insert-bytes) ins-cnt))) 10.0)
                      0.0))))
       (cons 'regex_unique_patterns (hash-table-count xray--regex-set))
       (cons 'ppss_avg_scan_chars
             (if (> ppss-cnt 0)
                 (/ (round (* 10.0 (/ (float xray--ppss-span-sum) ppss-cnt))) 10.0)
               0.0))
       (cons 'subprocesses_spawned (length xray--subprocesses))
       (cons 'subprocesses_by_cmd
             (let ((ht (make-hash-table :test 'equal))
                   (out nil))
               (dolist (sp xray--subprocesses)
                 (puthash sp (1+ (gethash sp ht 0)) ht))
               (maphash (lambda (k v) (push (cons v k) out)) ht)
               (setq out (sort out (lambda (a b) (> (car a) (car b)))))
               (or (mapcar (lambda (x) (list (cons 'cmd (cdr x)) (cons 'count (car x))))
                           (cl-subseq out 0 (min 12 (length out))))
                   (vector))))
       (cons 'package_dep_edges (or (nreverse xray--dep-edges) (vector)))))))

(defmacro xray-run-step (step-id &rest body)
  (let ((t0 (gensym "t0"))
        (t1 (gensym "t1"))
        (m0 (gensym "m0"))
        (m1 (gensym "m1"))
        (gc0 (gensym "gc0"))
        (gct0 (gensym "gct0"))
        (live0 (gensym "live0"))
        (live1 (gensym "live1"))
        (res (gensym "res"))
        (cpu-st (gensym "cpu"))
        (mem-st (gensym "mem")))
    `(let ((,cpu-st nil)
           (,mem-st nil)
           (,live0 nil)
           (,live1 nil))
       (when (string= xray--mode "ops")
         (xray--reset-ops)
         (let ((xray--in-probe t))
           (setq ,live0 (xray--gc-live-counts))))
       (when (and (string= xray--mode "profile") (fboundp 'profiler-start))
         (require 'profiler nil t)
         (condition-case nil (profiler-start 'cpu+mem) (error nil)))
       (let* ((,gc0 gcs-done)
              (,gct0 gc-elapsed)
              (,m0 (xray--muc))
              (,t0 (float-time))
              (,res (progn ,@body))
              (,t1 (float-time))
              (,m1 (xray--muc))
              (dt-ms (* 1000.0 (- ,t1 ,t0)))
              (dgc (- gcs-done ,gc0))
              (dgct-ms (* 1000.0 (- gc-elapsed ,gct0)))
              (dm (xray--muc-delta ,m0 ,m1))
              (conses (nth 0 dm))
              (floats (nth 1 dm))
              (vec-slots (nth 2 dm))
              (syms (nth 3 dm))
              (str-chars (nth 4 dm))
              (intervals (nth 5 dm))
              (strs (nth 6 dm))
              (avg-str (if (> strs 0)
                           (/ (round (* 10.0 (/ (float str-chars) strs))) 10.0)
                         0.0)))
         (when (and (string= xray--mode "profile") (fboundp 'profiler-stop))
           (condition-case nil
               (let ((xray--in-probe t))
                 ;; Grab memory log BEFORE cpu log so cpu-log allocation doesn't pollute memory log
                 (let ((mlog (profiler-memory-log))
                       (clog (profiler-cpu-log)))
                   (profiler-stop)
                   (setq ,mem-st (xray--extract-call-stacks mlog 10))
                   (setq ,cpu-st (xray--extract-call-stacks clog 10))))
             (error nil)))
         (when (string= xray--mode "ops")
           (let ((xray--in-probe t))
             (setq ,live1 (xray--gc-live-counts))))
         (let* ((xray--in-probe t)
                (ephemeral-pct
                 (if (and ,live0 ,live1 (> conses 0))
                     (let* ((survived (max 0 (- (cdr (assq 'live_conses ,live1))
                                                (cdr (assq 'live_conses ,live0)))))
                            (died (max 0 (- conses survived))))
                       (/ (round (* 1000.0 (/ (float died) conses))) 10.0))
                   nil))
                (ops-data (when (string= xray--mode "ops") (xray--collect-op-summary)))
                (payload
                 (list
                  (cons 'step_id ,step-id)
                  (cons 'mode xray--mode)
                  (cons 'cost
                        (list
                         (cons 'wall_ms (/ (round (* 100.0 dt-ms)) 100.0))
                         (cons 'gc_runs dgc)
                         (cons 'gc_time_ms (/ (round (* 100.0 dgct-ms)) 100.0))
                         (cons 'gc_share_pct (if (> dt-ms 0.01)
                                                 (/ (round (* 1000.0 (/ dgct-ms dt-ms))) 10.0)
                                               0.0))))
                  (cons 'allocations
                        (append
                         (list
                          (cons 'conses conses)
                          (cons 'strings strs)
                          (cons 'string_bytes str-chars)
                          (cons 'avg_string_bytes avg-str)
                          (cons 'vector_slots vec-slots)
                          (cons 'symbols syms)
                          (cons 'intervals intervals)
                          (cons 'floats floats))
                         (when ephemeral-pct (list (cons 'ephemeral_cons_death_pct ephemeral-pct)))
                         (when ,live1 (list (cons 'heap_live_after ,live1)))))
                  (cons 'call_trees
                        (append
                         (when ,cpu-st (list (cons 'cpu ,cpu-st)))
                         (when ,mem-st (list (cons 'memory_bytes ,mem-st)))))
                  (cons 'operations (or ops-data (list)))
                  (cons 'data_shape (or (cdr (assq 'data_shape ,res)) (list)))
                  (cons 'invariants
                        (append
                         (list (cons 'after_change_hooks_fired xray--after-change-count))
                         (cdr (assq 'invariants ,res))))
                  (cons 'contract (or (cdr (assq 'contract ,res)) (list))))))
           (princ (concat "\n@@XRAY@@" (json-encode payload) "\n")))))))

(provide 'xray-probe)
;;; xray_probe.el ends here
