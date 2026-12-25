;;; bench-edit.el --- insert 1M lines and walk them -*- lexical-binding: t; -*-

(defun oracle--rss-kb ()
  (with-temp-buffer
    (insert-file-contents "/proc/self/status")
    (goto-char (point-min))
    (if (re-search-forward "^VmHWM:[ \t]+\\([0-9]+\\)" nil t)
        (string-to-number (match-string 1))
      0)))

(let ((start (float-time)))
  (with-temp-buffer
    (dotimes (_ 1000000)
      (insert "line of text\n"))
    (let ((bytes (buffer-size)))
      (goto-char (point-min))
      (while (not (eobp))
        (forward-line 1))
      (let ((elapsed-ms (* 1000.0 (- (float-time) start))))
        (erase-buffer)
        (princ (format "edit_ms=%.3f\n" elapsed-ms))
        (princ (format "lines=%d\n" 1000000))
        (princ (format "bytes=%d\n" bytes))
        (princ (format "rss_kb=%d\n" (oracle--rss-kb)))))))
