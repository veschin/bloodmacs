;;; bench-search.el --- regexp search over a 100k line buffer -*- lexical-binding: t; -*-

(defun oracle--rss-kb ()
  (with-temp-buffer
    (insert-file-contents "/proc/self/status")
    (goto-char (point-min))
    (if (re-search-forward "^VmHWM:[ \t]+\\([0-9]+\\)" nil t)
        (string-to-number (match-string 1))
      0)))

(let ((lines 100000)
      (passes 20)
      (hits 0))
  (with-temp-buffer
    (dotimes (i lines)
      (insert "line " (number-to-string i) "\n"))
    (let ((start (float-time)))
      (dotimes (_ passes)
        (goto-char (point-min))
        (while (re-search-forward "^line [0-9]+" nil t)
          (setq hits (1+ hits))))
      (princ (format "search_ms=%.3f\n" (* 1000.0 (- (float-time) start)))))
    (princ (format "lines=%d\n" lines))
    (princ (format "passes=%d\n" passes))
    (princ (format "hits=%d\n" hits))
    (princ (format "rss_kb=%d\n" (oracle--rss-kb)))))
