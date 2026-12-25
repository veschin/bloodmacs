;;; golden.el --- deterministic observable facts of the oracle -*- lexical-binding: t; -*-

(princ (format "version=%s\n" emacs-version))
(princ (format "system=%s %s\n" system-configuration system-type))
(princ (format "features=%S\n"
               (list (fboundp 'native-compile)
                     (fboundp 'module-load)
                     (fboundp 'json-parse-string)
                     (fboundp 'make-network-process)
                     (fboundp 'display-graphic-p))))
(princ (format "eval=%S\n"
               (list (+ 1 2)
                     (funcall (lambda (x) (* x x)) 7)
                     (symbol-name 'foo)
                     (prin1-to-string '(a b . c))
                     (condition-case nil (car 1) (error 'caught))
                     (let ((x 1)) (setq x 2) x))))
(princ (format "buffer=%S\n"
               (with-temp-buffer
                 (insert "hello\nworld\n")
                 (goto-char (point-min))
                 (search-forward "world")
                 (list (buffer-size)
                       (point)
                       (count-lines (point-min) (point-max))
                       (upcase "abc")
                       (string-to-number "42")
                       (concat (reverse (string-to-list "abc")))))))

(defun oracle--rss-kb ()
  (with-temp-buffer
    (insert-file-contents "/proc/self/status")
    (goto-char (point-min))
    (if (re-search-forward "^VmHWM:[ \t]+\\([0-9]+\\)" nil t)
        (string-to-number (match-string 1))
      0)))

(message "rss_kb=%d" (oracle--rss-kb))
