;;; m4_oracle_helper.el --- Minimal real-Emacs helper for PoC-W1B-HARD differential harness -*- lexical-binding: t; -*-

;; Strictly zero external library dependencies (runs unmodified under `-Q -nw`
;; on both GNU Emacs 32.0.50 Oracle and Bloodmacs).

(defvar m4--active-test nil)
(defvar m4--report-path nil)
(defvar m4--work-buf nil)

(defvar m4--depth-log nil)
(defvar m4--t2-probe-log nil)
(defvar m4--t3-chunks nil)
(defvar m4--t3-chunk-depths nil)
(defvar m4--t3-proc nil)
(defvar m4--t4-pre-count 0)
(defvar m4--t4-post-count 0)
(defvar m4--t4-commands nil)

;; ---------------------------------------------------------------------------
;; Pure-Elisp JSON serializer (zero dependency on json.el / json-serialize)
;; ---------------------------------------------------------------------------

(defun m4--json-escape-string (s)
  (let ((out "\"")
        (i 0)
        (n (length s)))
    (while (< i n)
      (let ((c (aref s i)))
        (setq out
              (concat
               out
               (cond
                ((= c ?\") "\\\"")
                ((= c ?\\) "\\\\")
                ((= c ?\n) "\\n")
                ((= c ?\r) "\\r")
                ((= c ?\t) "\\t")
                ((or (< c 32) (= c 127)) (format "\\u%04x" c))
                ((>= c #x3fff80) (format "\\u%04x" (- c #x3fff00)))
                (t (char-to-string c))))))
      (setq i (1+ i)))
    (concat out "\"")))

(defun m4--json-encode (v)
  (cond
   ((eq v t) "true")
   ((eq v :false) "false")
   ((null v) "null")
   ((integerp v) (number-to-string v))
   ((stringp v) (m4--json-escape-string v))
   ((vectorp v)
    (let ((parts nil)
          (i 0)
          (n (length v)))
      (while (< i n)
        (setq parts (cons (m4--json-encode (aref v i)) parts))
        (setq i (1+ i)))
      (concat "[" (mapconcat #'identity (nreverse parts) ", ") "]")))
   ((and (consp v) (eq (car v) :obj))
    (let ((parts nil)
          (tail (cdr v)))
      (while tail
        (let* ((pair (car tail))
               (k (car pair))
               (val (cdr pair))
               (ks (if (symbolp k) (symbol-name k) (format "%s" k))))
          (setq parts
                (cons (concat (m4--json-escape-string ks)
                              ": "
                              (m4--json-encode val))
                      parts)))
        (setq tail (cdr tail)))
      (concat "{" (mapconcat #'identity (nreverse parts) ", ") "}")))
   ((symbolp v) (m4--json-escape-string (symbol-name v)))
   (t (m4--json-escape-string (format "%S" v)))))

(defun m4--touch-file (path text)
  (let ((tmp (concat path ".tmp"))
        (coding-system-for-write 'utf-8-unix))
    (with-temp-file tmp
      (insert text "\n"))
    (rename-file tmp path t)))

(defun m4--write-report (obj)
  (when m4--report-path
    (let ((encoded (m4--json-encode obj)))
      (m4--touch-file m4--report-path encoded))))

(defun m4--buffer-tail (buf-name max-chars)
  (let ((b (get-buffer buf-name)))
    (if b
        (with-current-buffer b
          (let* ((mx (point-max))
                 (mn (max (point-min) (- mx max-chars))))
            (buffer-substring-no-properties mn mx)))
      "")))

(defun m4--messages-tail ()
  (m4--buffer-tail "*Messages*" 1600))

(defun m4--backtrace-tail ()
  (m4--buffer-tail "*Backtrace*" 1600))

;; ---------------------------------------------------------------------------
;; Hooks & interactive commands for T1..T5
;; ---------------------------------------------------------------------------

(defun m4--record-minibuf-depth ()
  (setq m4--depth-log (append m4--depth-log (list (minibuffer-depth)))))

(defun m4-cmd-inner ()
  (interactive)
  (let ((inner (read-from-minibuffer "Inner: ")))
    (insert "[" inner "]")))

(defun m4-cmd-outer ()
  (interactive)
  (setq m4--depth-log nil)
  (let ((res nil)
        (completed :false))
    (unwind-protect
        (progn
          (setq res (read-from-minibuffer "Outer: "))
          (setq completed t))
      (when (eq m4--active-test 't1)
        (m4--write-report
         (list :obj
               (cons 'test "T1_NESTED_MINIBUFFER_D2")
               (cons 'completed completed)
               (cons 'result res)
               (cons 'depth_log (vconcat m4--depth-log))
               (cons 'final_depth (minibuffer-depth))
               (cons 'messages_tail (m4--messages-tail))
               (cons 'backtrace_tail (m4--backtrace-tail)))))
      (when (eq m4--active-test 't5)
        (let ((outer-text (if (and m4--work-buf (buffer-live-p m4--work-buf))
                              (with-current-buffer m4--work-buf
                                (buffer-substring-no-properties (point-min) (point-max)))
                            "")))
          (m4--write-report
           (list :obj
                 (cons 'test "T5_TMUX_DCS_AND_MALFORMED_CSI_IN_MINIBUFFER")
                 (cons 'completed completed)
                 (cons 'minibuf_result res)
                 (cons 'depth_log (vconcat m4--depth-log))
                 (cons 'final_depth (minibuffer-depth))
                 (cons 'outer_buffer_text outer-text)
                 (cons 'messages_tail (m4--messages-tail))
                 (cons 'backtrace_tail (m4--backtrace-tail)))))))))

(defun m4-cmd-probe-depth ()
  (interactive)
  (setq m4--t2-probe-log (append m4--t2-probe-log (list (minibuffer-depth)))))

(defun m4-cmd-dump-t2 ()
  (interactive)
  (let* ((cur-name (buffer-name (current-buffer)))
         (cur-pt (point))
         (cur-depth (minibuffer-depth))
         (outer-name (if (and m4--work-buf (buffer-live-p m4--work-buf))
                         (buffer-name m4--work-buf)
                       ""))
         (outer-text (if (and m4--work-buf (buffer-live-p m4--work-buf))
                         (with-current-buffer m4--work-buf
                           (buffer-substring-no-properties (point-min) (point-max)))
                       ""))
         (outer-pt (if (and m4--work-buf (buffer-live-p m4--work-buf))
                       (with-current-buffer m4--work-buf (point))
                     -1)))
    (m4--write-report
     (list :obj
           (cons 'test "T2_CG_ABORT_DEPTH_2")
           (cons 'depth_log (vconcat m4--depth-log))
           (cons 'probe_depths (vconcat m4--t2-probe-log))
           (cons 'final_depth cur-depth)
           (cons 'outer_buffer_name outer-name)
           (cons 'outer_buffer_text outer-text)
           (cons 'outer_point outer-pt)
           (cons 'current_buffer_name cur-name)
           (cons 'current_point cur-pt)
           (cons 'messages_tail (m4--messages-tail))
           (cons 'backtrace_tail (m4--backtrace-tail))))))

(defun m4-cmd-async-proc-minibuf ()
  (interactive)
  (setq m4--t3-chunks nil
        m4--t3-chunk-depths nil)
  (setq m4--t3-proc
        (make-process
         :name "p1b"
         :command '("sh" "-c" "sleep 0.25; printf ASYNC_OK")
         :connection-type 'pipe
         :noquery t
         :filter (lambda (_proc chunk)
                   (setq m4--t3-chunks (append m4--t3-chunks (list chunk)))
                   (setq m4--t3-chunk-depths
                         (append m4--t3-chunk-depths (list (minibuffer-depth)))))))
  (let ((res nil)
        (completed :false))
    (unwind-protect
        (progn
          (setq res (read-from-minibuffer "Prompt: "))
          (setq completed t))
      (m4--write-report
       (list :obj
             (cons 'test "T3_ASYNC_PROC_MID_MINIBUFFER")
             (cons 'completed completed)
             (cons 'minibuf_result res)
             (cons 'proc_chunks (vconcat m4--t3-chunks))
             (cons 'proc_joined (if m4--t3-chunks (apply #'concat m4--t3-chunks) ""))
             (cons 'chunk_depths (vconcat m4--t3-chunk-depths))
             (cons 'final_depth (minibuffer-depth))
             (cons 'messages_tail (m4--messages-tail))
             (cons 'backtrace_tail (m4--backtrace-tail)))))))

(defun m4--t4-pre-hook ()
  (setq m4--t4-pre-count (1+ m4--t4-pre-count)))

(defun m4--t4-post-hook ()
  (setq m4--t4-post-count (1+ m4--t4-post-count))
  (when (symbolp this-command)
    (setq m4--t4-commands (append m4--t4-commands (list (symbol-name this-command))))))

(defun m4-cmd-dump-t4 ()
  (interactive)
  (let* ((cur-name (buffer-name (current-buffer)))
         (cur-depth (minibuffer-depth))
         (last-cmd (if (symbolp last-command)
                       (symbol-name last-command)
                     (format "%S" last-command)))
         (pre-cnt m4--t4-pre-count)
         (post-cnt m4--t4-post-count)
         (ran-fc (if (member "forward-char" m4--t4-commands) t :false))
         (buf-text (if (and m4--work-buf (buffer-live-p m4--work-buf))
                       (with-current-buffer m4--work-buf
                         (buffer-substring-no-properties (point-min) (point-max)))
                     ""))
         (buf-pt (if (and m4--work-buf (buffer-live-p m4--work-buf))
                     (with-current-buffer m4--work-buf (point))
                   -1)))
    (m4--write-report
     (list :obj
           (cons 'test "T4_MX_TAB_COMPLETION_AND_HOOKS")
           (cons 'pre_hooks pre-cnt)
           (cons 'post_hooks post-cnt)
           (cons 'last_command last-cmd)
           (cons 'ran_forward_char ran-fc)
           (cons 'point buf-pt)
           (cons 'buffer_text buf-text)
           (cons 'current_buffer_name cur-name)
           (cons 'final_depth cur-depth)
           (cons 'commands (vconcat m4--t4-commands))
           (cons 'messages_tail (m4--messages-tail))
           (cons 'backtrace_tail (m4--backtrace-tail))))))

(defun m4-cmd-fallback-dump ()
  (interactive)
  (let* ((cur-name (buffer-name (current-buffer)))
         (cur-depth (minibuffer-depth))
         (cur-text (buffer-substring-no-properties (point-min) (point-max))))
    (m4--write-report
     (list :obj
           (cons 'test (if (symbolp m4--active-test) (symbol-name m4--active-test) "unknown"))
           (cons 'fallback_dump t)
           (cons 'completed :false)
           (cons 'result nil)
           (cons 'minibuf_result nil)
           (cons 'depth_log (vconcat m4--depth-log))
           (cons 'probe_depths (vconcat m4--t2-probe-log))
           (cons 'proc_chunks (vconcat m4--t3-chunks))
           (cons 'proc_joined (if m4--t3-chunks (apply #'concat m4--t3-chunks) ""))
           (cons 'chunk_depths (vconcat m4--t3-chunk-depths))
           (cons 'final_depth cur-depth)
           (cons 'current_buffer_name cur-name)
           (cons 'current_buffer_text cur-text)
           (cons 'messages_tail (m4--messages-tail))
           (cons 'backtrace_tail (m4--backtrace-tail))))))

;; ---------------------------------------------------------------------------
;; Per-test initializer invoked via `--eval '(m4-init ...)'`
;; ---------------------------------------------------------------------------

(defun m4-init (test-sym report-path loaded-path ready-path)
  (setq m4--active-test test-sym
        m4--report-path report-path
        m4--depth-log nil
        m4--t2-probe-log nil
        m4--t3-chunks nil
        m4--t3-chunk-depths nil
        m4--t4-pre-count 0
        m4--t4-post-count 0
        m4--t4-commands nil
        enable-recursive-minibuffers t)

  (add-hook 'minibuffer-setup-hook #'m4--record-minibuf-depth)
  (define-key global-map (kbd "C-c o") #'m4-cmd-outer)
  (define-key global-map (kbd "C-c p") #'m4-cmd-async-proc-minibuf)
  (define-key minibuffer-local-map (kbd "C-c n") #'m4-cmd-inner)

  (cond
   ((eq test-sym 't1)
    (setq m4--work-buf (get-buffer-create "*m4-t1*"))
    (switch-to-buffer m4--work-buf)
    (erase-buffer)
    (define-key global-map (kbd "C-c w") #'m4-cmd-fallback-dump)
    (define-key minibuffer-local-map (kbd "C-c w") #'m4-cmd-fallback-dump))

   ((eq test-sym 't2)
    (setq m4--work-buf (get-buffer-create "*m4-t2*"))
    (switch-to-buffer m4--work-buf)
    (erase-buffer)
    (insert "KEEP_OUTER")
    (goto-char 5)
    (define-key global-map (kbd "C-c d") #'m4-cmd-probe-depth)
    (define-key minibuffer-local-map (kbd "C-c d") #'m4-cmd-probe-depth)
    (define-key global-map (kbd "C-c w") #'m4-cmd-dump-t2)
    (define-key minibuffer-local-map (kbd "C-c w") #'m4-cmd-dump-t2))

   ((eq test-sym 't3)
    (setq m4--work-buf (get-buffer-create "*m4-t3*"))
    (switch-to-buffer m4--work-buf)
    (erase-buffer)
    (define-key global-map (kbd "C-c w") #'m4-cmd-fallback-dump)
    (define-key minibuffer-local-map (kbd "C-c w") #'m4-cmd-fallback-dump))

   ((eq test-sym 't4)
    (setq m4--work-buf (get-buffer-create "*m4-t4*"))
    (switch-to-buffer m4--work-buf)
    (erase-buffer)
    (insert "abcdef")
    (goto-char 1)
    (define-key global-map (kbd "C-c w") #'m4-cmd-dump-t4)
    (define-key minibuffer-local-map (kbd "C-c w") #'m4-cmd-dump-t4)
    (add-hook 'pre-command-hook #'m4--t4-pre-hook)
    (add-hook 'post-command-hook #'m4--t4-post-hook))

   ((eq test-sym 't5)
    (setq m4--work-buf (get-buffer-create "*m4-t5*"))
    (switch-to-buffer m4--work-buf)
    (erase-buffer)
    (define-key global-map (kbd "C-c w") #'m4-cmd-fallback-dump)
    (define-key minibuffer-local-map (kbd "C-c w") #'m4-cmd-fallback-dump)))

  (m4--touch-file loaded-path "loaded")
  (when (and m4--work-buf (buffer-live-p m4--work-buf))
    (switch-to-buffer m4--work-buf)
    (cond
     ((eq test-sym 't2) (goto-char 5))
     ((eq test-sym 't4) (goto-char 1))))
  (run-with-timer 0.1 nil (lambda () (m4--touch-file ready-path "ready"))))

(provide 'm4-oracle-helper)
;;; m4_oracle_helper.el ends here
