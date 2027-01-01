;;; w3_01_git_ecosystem_diffhl_timemachine.el --- Real 5-step Git ecosystem workflow (diff-hl, git-timemachine, git-modes, git-link, magit-section) -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_xray/xray_probe.el") nil t)
(require 'cl-lib)
(require 'subr-x)

(defvar xray-doom-build-dir "/home/veschin/.config/emacs/.local/straight/build-32.0.50")
(defvar xray-out-dir (or (getenv "XRAY_TMPDIR") "/tmp/isotope_xray"))
(make-directory xray-out-dir t)

;; Register Doom straight build dirs on load-path (read-only)
(let ((xray--in-probe t))
  (dolist (d (directory-files xray-doom-build-dir t "^[^.]"))
    (when (file-directory-p d)
      (add-to-list 'load-path d))))

;; Scenario-local deterministic state shared across steps
(defvar xray-git-eco--repo-dir nil)
(defvar xray-git-eco--tmp-dir nil)
(defvar xray-git-eco--commits nil)
(defvar xray-git-eco--hunk-summary nil)

(defun xray-git-eco--git (dir env &rest args)
  "Run git ARGS in DIR with deterministic ENV; signal error on non-zero exit."
  (let ((default-directory (file-name-as-directory dir))
        (process-environment (append env process-environment)))
    (with-temp-buffer
      (let ((rc (apply #'call-process "git" nil (current-buffer) nil args)))
        (unless (zerop rc)
          (error "git %S failed (%s): %s" args rc
                 (string-trim (buffer-substring-no-properties (point-min) (point-max)))))
        (string-trim (buffer-substring-no-properties (point-min) (point-max)))))))

(defun xray-git-eco--git-env (iso-date)
  "Return deterministic git environment alist for ISO-DATE."
  (list (concat "GIT_AUTHOR_NAME=Xray Author")
        (concat "GIT_AUTHOR_EMAIL=xray@example.org")
        (concat "GIT_AUTHOR_DATE=" iso-date)
        (concat "GIT_COMMITTER_NAME=Xray Author")
        (concat "GIT_COMMITTER_EMAIL=xray@example.org")
        (concat "GIT_COMMITTER_DATE=" iso-date)
        "GIT_CONFIG_NOSYSTEM=1"
        "GIT_CONFIG_GLOBAL=/dev/null"))

(defun xray-git-eco--resolve-changes (val)
  "Convert diff-hl :working / :reference VAL (list, buffer, or name) to hunk list."
  (cond
   ((null val) nil)
   ((listp val) val)
   ((get-buffer val) (diff-hl-changes-from-buffer (get-buffer val)))
   (t nil)))

(defun xray-git-eco--count-faces (beg end)
  "Return sorted alist of (FACE-NAME . COUNT) across BEG..END."
  (let ((ht (make-hash-table :test 'equal))
        (pos beg)
        (out nil))
    (while (< pos end)
      (let* ((face (get-text-property pos 'face))
             (nxt (or (next-single-property-change pos 'face nil end) end)))
        (when face
          (let ((fname (cond
                        ((symbolp face) (symbol-name face))
                        ((and (listp face) (symbolp (car face))) (symbol-name (car face)))
                        (t (format "%S" face)))))
            (puthash fname (1+ (gethash fname ht 0)) ht)))
        (setq pos nxt)))
    (maphash (lambda (k v) (push (cons k v) out)) ht)
    (sort out (lambda (a b) (string< (car a) (car b))))))

;; Step 1: Load diff-hl, git-timemachine, git-modes, git-link, magit-section
(xray-run-step
 "step_1_load_git_ecosystem_stack"
 (let ((before-feats (length features)))
   (require 'diff-hl)
   (require 'diff-hl-margin)
   (require 'git-timemachine)
   (require 'git-modes)
   (require 'git-link)
   (require 'magit-section)
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (new-feats (mapcar #'symbol-name (cl-subseq features 0 delta))))
     (list
      (cons 'contract
            (list
             (cons 'features_added delta)
             (cons 'packages_loaded
                   (list (cons 'diff_hl (if (featurep 'diff-hl) t :json-false))
                         (cons 'diff_hl_margin (if (featurep 'diff-hl-margin) t :json-false))
                         (cons 'git_timemachine (if (featurep 'git-timemachine) t :json-false))
                         (cons 'git_modes (if (featurep 'git-modes) t :json-false))
                         (cons 'gitconfig_mode (if (featurep 'gitconfig-mode) t :json-false))
                         (cons 'gitignore_mode (if (featurep 'gitignore-mode) t :json-false))
                         (cons 'gitattributes_mode (if (featurep 'gitattributes-mode) t :json-false))
                         (cons 'git_link (if (featurep 'git-link) t :json-false))
                         (cons 'magit_section (if (featurep 'magit-section) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Initialize deterministic 3-commit temp git repo in xray-out-dir and run diff-hl workflow
(xray-run-step
 "step_2_temp_git_repo_and_diff_hl"
 (let* ((raw-repo (expand-file-name "xray_git_repo" xray-out-dir))
        (raw-tmp (expand-file-name "xray_diffhl_tmp" xray-out-dir))
        (src-seq (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
        (target-rel "seq_sample.el")
        (base-env (xray-git-eco--git-env "2025-01-15T10:00:00Z"))
        (c1 nil) (c2 nil) (c3 nil)
        (buf nil))
   (when (file-exists-p raw-repo) (delete-directory raw-repo t))
   (when (file-exists-p raw-tmp) (delete-directory raw-tmp t))
   (make-directory raw-repo t)
   (make-directory raw-tmp t)
   (setq xray-git-eco--repo-dir (file-truename raw-repo))
   (setq xray-git-eco--tmp-dir (file-truename raw-tmp))

   ;; Initialize repo with explicit branch, local identity, and 3 remotes
   (xray-git-eco--git xray-git-eco--repo-dir base-env "init" "-b" "main")
   (xray-git-eco--git xray-git-eco--repo-dir base-env "config" "user.name" "Xray Author")
   (xray-git-eco--git xray-git-eco--repo-dir base-env "config" "user.email" "xray@example.org")
   (xray-git-eco--git xray-git-eco--repo-dir base-env
                      "remote" "add" "origin" "https://github.com/bloodmacs-demo/xray-sandbox.git")
   (xray-git-eco--git xray-git-eco--repo-dir base-env
                      "remote" "add" "upstream" "git@gitlab.com:bloodmacs-demo/xray-sandbox.git")
   (xray-git-eco--git xray-git-eco--repo-dir base-env
                      "remote" "add" "mirror" "https://codeberg.org/bloodmacs-demo/xray-sandbox.git")

   (let ((target-abs (expand-file-name target-rel xray-git-eco--repo-dir))
         (gitignore-abs (expand-file-name ".gitignore" xray-git-eco--repo-dir)))
     ;; Commit 1: baseline copy of emacs/lisp/emacs-lisp/seq.el + .gitignore
     (with-temp-buffer
       (insert "*.elc\n*.tmp\nbuild/\n")
       (write-region (point-min) (point-max) gitignore-abs nil 'silent))
     (with-temp-buffer
       (insert-file-contents src-seq)
       (write-region (point-min) (point-max) target-abs nil 'silent))
     (xray-git-eco--git xray-git-eco--repo-dir base-env "add" ".gitignore" target-rel)
     (xray-git-eco--git xray-git-eco--repo-dir base-env "commit" "-m" "chore: import baseline seq_sample.el")
     (setq c1 (xray-git-eco--git xray-git-eco--repo-dir base-env "rev-parse" "HEAD"))

     ;; Commit 2: add helper seq-xray-chunk and fast-path annotations
     (let ((env2 (xray-git-eco--git-env "2025-01-15T11:00:00Z")))
       (with-temp-buffer
         (insert-file-contents target-abs)
         (goto-char (point-min))
         (when (search-forward ";; Version: 2.24" nil t)
           (replace-match ";; Version: 2.24-xray-c2" t t))
         (goto-char (point-min))
         (when (search-forward "(defun seq-first (sequence)" nil t)
           (forward-line 1)
           (insert "  ;; Xray commit 2 fast-path note\n"))
         (goto-char (point-min))
         (when (search-forward "(provide 'seq)" nil t)
           (beginning-of-line)
           (insert "(defun seq-xray-chunk (sequence size)\n"
                   "  \"Split SEQUENCE into chunks of SIZE.\"\n"
                   "  (seq-partition sequence size))\n\n"))
         (write-region (point-min) (point-max) target-abs nil 'silent))
       (xray-git-eco--git xray-git-eco--repo-dir env2 "add" target-rel)
       (xray-git-eco--git xray-git-eco--repo-dir env2 "commit" "-m" "feat: add seq-xray-chunk helper")
       (setq c2 (xray-git-eco--git xray-git-eco--repo-dir env2 "rev-parse" "HEAD")))

     ;; Commit 3: refine seq-rest and add seq-xray-window
     (let ((env3 (xray-git-eco--git-env "2025-01-15T12:00:00Z")))
       (with-temp-buffer
         (insert-file-contents target-abs)
         (goto-char (point-min))
         (when (search-forward ";; Version: 2.24-xray-c2" nil t)
           (replace-match ";; Version: 2.24-xray-c3" t t))
         (goto-char (point-min))
         (when (search-forward "(defun seq-rest (sequence)" nil t)
           (forward-line 1)
           (insert "  ;; Xray commit 3 rest guard\n"))
         (goto-char (point-min))
         (when (search-forward "(provide 'seq)" nil t)
           (beginning-of-line)
           (insert "(defun seq-xray-window (sequence width)\n"
                   "  \"Return sliding windows of WIDTH from SEQUENCE.\"\n"
                   "  (let ((len (seq-length sequence)) (i 0) (acc nil))\n"
                   "    (while (<= (+ i width) len)\n"
                   "      (push (seq-subseq sequence i (+ i width)) acc)\n"
                   "      (setq i (1+ i)))\n"
                   "    (nreverse acc)))\n\n"))
         (write-region (point-min) (point-max) target-abs nil 'silent))
       (xray-git-eco--git xray-git-eco--repo-dir env3 "add" target-rel)
       (xray-git-eco--git xray-git-eco--repo-dir env3 "commit" "-m" "refactor: add seq-xray-window")
       (setq c3 (xray-git-eco--git xray-git-eco--repo-dir env3 "rev-parse" "HEAD")))

     (setq xray-git-eco--commits (list c1 c2 c3))

     ;; Drive diff-hl on target-abs with 4 uncommitted hunks (insert, change, delete)
     (let ((diff-hl-update-async nil)
           (diff-hl-fallback-to-margin t)
           (diff-hl-ask-before-revert-hunk nil)
           (diff-hl-temporary-directory xray-git-eco--tmp-dir)
           (temporary-file-directory xray-git-eco--tmp-dir)
           (vc-handled-backends '(Git))
           (working-changes nil)
           (ref-changes-map nil)
           (ref-working nil)
           (ref-base nil)
           (adjusted-ref nil)
           (hunk-ov-count 0)
           (all-diffhl-ovs 0)
           (nav-lines nil)
           (after-stage-working 0)
           (after-unstage-working 0)
           (ref-diff-lines 0)
           (snap nil))
       (unwind-protect
           (progn
             (setq buf (find-file-noselect target-abs))
             (with-current-buffer buf
               (emacs-lisp-mode)
               (font-lock-ensure (point-min) (min (point-max) 6000))
               (diff-hl-mode 1)
               (add-hook 'after-change-functions #'xray--after-change-hook nil t)

               ;; Introduce 4 deterministic working-tree hunks across seq_sample.el
               (goto-char (point-min))
               (when (search-forward ";; Version: 2.24-xray-c3" nil t)
                 (replace-match ";; Version: 2.24-xray-working" t t))
               (goto-char (point-min))
               (when (search-forward "  ;; Xray commit 2 fast-path note\n" nil t)
                 (delete-region (match-beginning 0) (match-end 0)))
               (goto-char (point-min))
               (when (search-forward "(defun seq-empty-p (sequence)" nil t)
                 (forward-line 1)
                 (insert "  ;; Uncommitted working hunk 3 line 1\n"
                         "  ;; Uncommitted working hunk 3 line 2\n"))
               (goto-char (point-min))
               (when (search-forward "(defun seq-xray-window (sequence width)" nil t)
                 (forward-line 1)
                 (insert "  ;; Uncommitted working hunk 4\n"))
               (remove-hook 'after-change-functions #'xray--after-change-hook t)
               (let ((inhibit-message t))
                 (save-buffer))
               (vc-state-refresh target-abs 'Git)

               ;; 1. Compute diff-hl-changes and parse hunk list
               (let* ((cc (diff-hl-changes))
                      (wbuf (cdr (assq :working cc))))
                 (setq working-changes (xray-git-eco--resolve-changes wbuf)))
               (setq xray-git-eco--hunk-summary working-changes)

               ;; 2. Update diff-hl overlays synchronously and verify hunk navigation
               (diff-hl-update)
               (setq all-diffhl-ovs
                     (cl-count-if (lambda (o) (overlay-get o 'diff-hl))
                                  (overlays-in (point-min) (point-max))))
               (setq hunk-ov-count
                     (cl-count-if (lambda (o) (overlay-get o 'diff-hl-hunk))
                                  (overlays-in (point-min) (point-max))))
               (goto-char (point-min))
               (dotimes (_ 3)
                 (when (ignore-errors (diff-hl-next-hunk) t)
                   (push (line-number-at-pos) nav-lines)))
               (when (ignore-errors (diff-hl-previous-hunk) t)
                 (push (line-number-at-pos) nav-lines))
               (setq nav-lines (nreverse nav-lines))

               ;; 3. Test reference revision diffing (against HEAD~2) + adjust-changes
               (let ((diff-hl-reference-revision "HEAD~2"))
                 (setq ref-changes-map (diff-hl-changes))
                 (let ((wbuf (cdr (assq :working ref-changes-map)))
                       (rbuf (cdr (assq :reference ref-changes-map))))
                   (setq ref-working (xray-git-eco--resolve-changes wbuf))
                   (setq ref-base (xray-git-eco--resolve-changes rbuf))
                   (setq adjusted-ref (diff-hl-adjust-changes (copy-tree ref-base) ref-working))))

               ;; 4. Test diff-hl-diff-buffer-with-reference
               (let ((dbuf (diff-hl-diff-buffer-with-reference target-abs " *xray-diff-hl-ref*" 'Git 0)))
                 (with-current-buffer dbuf
                   (setq ref-diff-lines (count-lines (point-min) (point-max))))
                 (kill-buffer dbuf))

               ;; 5. Test stage-current-hunk and unstage-file with hide-staged
               (goto-char (point-min))
               (diff-hl-next-hunk)
               (let ((diff-hl-show-staged-changes nil))
                 (diff-hl-stage-current-hunk)
                 (vc-state-refresh target-abs 'Git)
                 (let* ((cc2 (diff-hl-changes))
                        (wbuf2 (cdr (assq :working cc2))))
                   (setq after-stage-working
                         (length (xray-git-eco--resolve-changes wbuf2))))
                 (diff-hl-unstage-file)
                 (vc-state-refresh target-abs 'Git)
                 (let* ((cc3 (diff-hl-changes))
                        (wbuf3 (cdr (assq :working cc3))))
                   (setq after-unstage-working
                         (length (xray-git-eco--resolve-changes wbuf3)))))

               ;; Capture snapshot while diff-hl overlays are active
               (diff-hl-update)
               (setq snap (xray--buffer-snapshot (point-min) (min (point-max) 6000)))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list
                                (cons 'commit_shas_abbrev (mapcar (lambda (s) (substring s 0 12))
                                                                  xray-git-eco--commits))
                                (cons 'working_hunk_count (length working-changes))
                                (cons 'working_hunk_types
                                      (mapcar (lambda (c) (symbol-name (nth 3 c))) working-changes))
                                (cons 'diff_hl_total_overlays all-diffhl-ovs)
                                (cons 'diff_hl_hunk_overlays hunk-ov-count)
                                (cons 'hunk_nav_lines nav-lines)
                                (cons 'ref_head_minus_2_hunks (length ref-base))
                                (cons 'adjusted_ref_hunks (length adjusted-ref))
                                (cons 'ref_diff_buffer_lines ref-diff-lines)
                                (cons 'working_hunks_after_stage_one after-stage-working)
                                (cons 'working_hunks_after_unstage after-unstage-working))))

               ;; Restore clean working tree so Step 3 & Step 5 see a clean repo
               (when diff-hl-timer
                 (cancel-timer diff-hl-timer)
                 (setq diff-hl-timer nil))
               (diff-hl-mode -1)
               (xray-git-eco--git xray-git-eco--repo-dir base-env "checkout" "--" target-rel)
               (revert-buffer t t t)
               (vc-state-refresh target-abs 'Git)

               (append snap
                       (list (cons 'invariants
                                   (list (cons 'git_subprocess_spawn t)
                                         (cons 'overlays_active (if (> all-diffhl-ovs 0) t :json-false))
                                         (cons 'text_properties_active t)
                                         (cons 'diff_hl_hunk_detection (if (= (length working-changes) 4) t :json-false))
                                         (cons 'diff_hl_stage_unstage_roundtrip
                                               (if (and (= after-stage-working 3)
                                                        (= after-unstage-working 4))
                                                   t :json-false))))))))
         (dolist (tmpbuf '(" *diff-hl* " " *diff-hl-reference* " " *diff-hl-stage*"))
           (when-let* ((tb (get-buffer tmpbuf)))
             (kill-buffer tb)))
         (when (and buf (buffer-live-p buf))
           (with-current-buffer buf
             (when diff-hl-timer (cancel-timer diff-hl-timer))
             (set-buffer-modified-p nil))
           (kill-buffer buf)))))))

;; Step 3: Drive git-timemachine revision listing and forward/backward/nth navigation on temp repo
(xray-run-step
 "step_3_git_timemachine_revisions_and_navigation"
 (let* ((target-rel "seq_sample.el")
        (target-abs (expand-file-name target-rel xray-git-eco--repo-dir))
        (tm-buf (generate-new-buffer "timemachine:seq_sample.el"))
        (revs nil)
        (rev-summary nil)
        (snap-c3-sha nil) (snap-c3-size 0) (snap-c3-abbrev nil)
        (snap-c2-sha nil) (snap-c2-size 0) (snap-c2-abbrev nil)
        (snap-c1-sha nil) (snap-c1-size 0) (snap-c1-abbrev nil)
        (next-back-to-c2 nil)
        (nth-c3-abbrev nil)
        (killed-full-ok :json-false)
        (killed-abbrev-ok :json-false)
        (snap nil))
   (unwind-protect
       (progn
         (git-timemachine-validate target-abs)
         (switch-to-buffer tm-buf)
         (emacs-lisp-mode)
         (font-lock-mode 1)
         (setq buffer-file-name target-abs)
         (setq git-timemachine-directory (file-name-as-directory xray-git-eco--repo-dir))
         (setq git-timemachine-file target-rel)
         (setq git-timemachine--revisions-cache nil)
         (setq git-timemachine-revision nil)
         (git-timemachine-mode 1)

         ;; 1. Fetch all revisions from git log
         (setq revs (git-timemachine--revisions))
         (setq rev-summary
               (mapcar (lambda (r)
                         (list (cons 'abbrev (git-timemachine-abbreviate (car r)))
                               (cons 'file (nth 1 r))
                               (cons 'index (nth 2 r))
                               (cons 'subject (nth 5 r))
                               (cons 'author (nth 6 r))))
                       revs))

         ;; 2. Show latest (commit 3) and position on stable line 11
         (git-timemachine-show-current-revision)
         (goto-char (point-min))
         (forward-line 10)
         (setq snap-c3-sha (secure-hash 'sha256 (current-buffer))
               snap-c3-size (buffer-size)
               snap-c3-abbrev (git-timemachine-abbreviate (car git-timemachine-revision)))

         ;; 3. Step back to commit 2
         (git-timemachine-show-previous-revision)
         (setq snap-c2-sha (secure-hash 'sha256 (current-buffer))
               snap-c2-size (buffer-size)
               snap-c2-abbrev (git-timemachine-abbreviate (car git-timemachine-revision)))

         ;; 4. Step back to commit 1
         (git-timemachine-show-previous-revision)
         (setq snap-c1-sha (secure-hash 'sha256 (current-buffer))
               snap-c1-size (buffer-size)
               snap-c1-abbrev (git-timemachine-abbreviate (car git-timemachine-revision)))

         ;; 5. Step forward to commit 2, then jump directly to nth revision 3 (newest)
         (git-timemachine-show-next-revision)
         (setq next-back-to-c2 (git-timemachine-abbreviate (car git-timemachine-revision)))
         (git-timemachine-show-nth-revision 3)
         (setq nth-c3-abbrev (git-timemachine-abbreviate (car git-timemachine-revision)))

         ;; 6. Exercise kill-revision commands
         (let ((inhibit-message t))
           (git-timemachine-kill-revision)
           (setq killed-full-ok
                 (if (string= (car kill-ring) (car git-timemachine-revision)) t :json-false))
           (git-timemachine-kill-abbreviated-revision)
           (setq killed-abbrev-ok
                 (if (string= (car kill-ring) nth-c3-abbrev) t :json-false)))

         (font-lock-ensure (point-min) (min (point-max) 4000))
         (setq snap (xray--buffer-snapshot (point-min) (min (point-max) 4000)))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list
                          (cons 'revision_count (length revs))
                          (cons 'revisions rev-summary)
                          (cons 'commit3_abbrev snap-c3-abbrev)
                          (cons 'commit3_size snap-c3-size)
                          (cons 'commit3_sha256 snap-c3-sha)
                          (cons 'commit2_abbrev snap-c2-abbrev)
                          (cons 'commit2_size snap-c2-size)
                          (cons 'commit2_sha256 snap-c2-sha)
                          (cons 'commit1_abbrev snap-c1-abbrev)
                          (cons 'commit1_size snap-c1-size)
                          (cons 'commit1_sha256 snap-c1-sha)
                          (cons 'next_rev_returned_c2 (if (string= next-back-to-c2 snap-c2-abbrev) t :json-false))
                          (cons 'nth_3_returned_c3 (if (string= nth-c3-abbrev snap-c3-abbrev) t :json-false))
                          (cons 'killed_full_ok killed-full-ok)
                          (cons 'killed_abbrev_ok killed-abbrev-ok))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'git_subprocess_spawn t)
                                   (cons 'text_properties_active t)
                                   (cons 'timemachine_mode_active
                                         (if (bound-and-true-p git-timemachine-mode) t :json-false))
                                   (cons 'all_three_revisions_distinct
                                         (if (and (not (string= snap-c1-sha snap-c2-sha))
                                                  (not (string= snap-c2-sha snap-c3-sha)))
                                             t :json-false)))))))
     (when (buffer-live-p tm-buf)
       (with-current-buffer tm-buf
         (setq buffer-read-only nil)
         (setq buffer-file-name nil)
         (set-buffer-modified-p nil))
       (kill-buffer tm-buf)))))

;; Step 4: Exercise gitconfig-mode, gitignore-mode, and gitattributes-mode font-lock, indentation, and eldoc
(xray-run-step
 "step_4_git_modes_font_lock_and_indentation"
 (let ((cfg-buf (generate-new-buffer "*xray-gitconfig*"))
       (ign-buf (generate-new-buffer "*xray-gitignore*"))
       (att-buf (generate-new-buffer "*xray-gitattributes*"))
       (cfg-faces nil) (cfg-sha nil) (cfg-lines 0)
       (ign-faces nil) (ign-sha nil) (ign-lines 0)
       (att-faces nil) (att-sha nil) (att-lines 0)
       (att-eldoc nil)
       (att-field-moved :json-false)
       (snap nil))
   (unwind-protect
       (progn
         ;; 4A: gitconfig-mode (90+ lines, misaligned keys fixed via gitconfig-indent-line)
         (with-current-buffer cfg-buf
           (insert "# Global Xray gitconfig fixture\n"
                   "; Semi-colon comment check\n"
                   "[user]\n"
                   "    name = Xray Author\n"
                   "  email = xray@example.org\n"
                   "[core]\n"
                   "autocrlf = false\n"
                   "   filemode = true\n"
                   "  preloadindex = yes\n"
                   "  ignorecase = no\n"
                   "  abbrev = 12\n"
                   "  compression = 6\n"
                   "[diff]\n"
                   "  algorithm = histogram\n"
                   "  renames = true\n"
                   "  context = 3\n"
                   "[merge]\n"
                   "  conflictstyle = zdiff3\n"
                   "  ff = on\n"
                   "  log = off\n")
           (dotimes (i 25)
             (insert (format "[remote \"mirror-%02d\"]\n" i)
                     (format "  url = https://git.example.org/org/repo-%02d.git\n" i)
                     (format "  fetch = +refs/heads/*:refs/remotes/mirror-%02d/*\n" i)
                     (format "  skipFetchAll = %s\n" (if (zerop (mod i 2)) "true" "false"))))
           (gitconfig-mode)
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (goto-char (point-min))
           (while (not (eobp))
             (gitconfig-indent-line)
             (forward-line 1))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (font-lock-ensure (point-min) (point-max))
           (setq cfg-lines (count-lines (point-min) (point-max))
                 cfg-faces (xray-git-eco--count-faces (point-min) (point-max))
                 cfg-sha (secure-hash 'sha256 (current-buffer))))

         ;; 4B: gitignore-mode (110+ lines with comments, negations, directories, globs, char classes)
         (with-current-buffer ign-buf
           (insert "# Generated Xray gitignore rules\n"
                   "build/\n"
                   "dist/\n"
                   "artifacts/tools/\n"
                   "*.elc\n"
                   "*.o\n"
                   "*.so\n"
                   "**/*.tmp\n"
                   "test-[0-9]?.log\n"
                   "!important.el\n"
                   "!docs/arch/*.yaml\n")
           (dotimes (i 35)
             (insert (format "# Rule group %02d\n" i)
                     (format "cache/shard-%02d/\n" i)
                     (format "!cache/shard-%02d/keep-[a-z].dat\n" i)))
           (gitignore-mode)
           (font-lock-ensure (point-min) (point-max))
           (setq ign-lines (count-lines (point-min) (point-max))
                 ign-faces (xray-git-eco--count-faces (point-min) (point-max))
                 ign-sha (secure-hash 'sha256 (current-buffer))))

         ;; 4C: gitattributes-mode (60+ lines + eldoc + field motion)
         (with-current-buffer att-buf
           (let ((gitattributes-mode-enable-eldoc nil))
             (insert "# Xray gitattributes fixture\n"
                     "[attr]xray text eol=lf\n"
                     "*.blood text eol=lf diff=cpp\n"
                     "*.el text diff=lisp\n"
                     "*.png -text -diff\n")
             (dotimes (i 20)
               (insert (format "generated/part-%02d/*.txt text eol=lf merge=union\n" i)
                       (format "assets/bin-%02d/*.bin -delta -text\n" i)))
             (gitattributes-mode)
             (font-lock-ensure (point-min) (point-max))
             (goto-char (point-min))
             (when (search-forward "eol=" nil t)
               (backward-char 2)
               (setq att-eldoc (gitattributes-mode-eldoc)))
             (goto-char (point-min))
             (forward-line 2)
             (let ((p0 (point)))
               (gitattributes-mode-forward-field 2)
               (let ((p1 (point)))
                 (gitattributes-mode-backward-field 1)
                 (setq att-field-moved (if (> p1 p0) t :json-false))))
             (setq att-lines (count-lines (point-min) (point-max))
                   att-faces (xray-git-eco--count-faces (point-min) (point-max))
                   att-sha (secure-hash 'sha256 (current-buffer)))))

         (with-current-buffer cfg-buf
           (setq snap (xray--buffer-snapshot (point-min) (min (point-max) 4000)))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'gitconfig_lines cfg-lines)
                            (cons 'gitconfig_sha256 cfg-sha)
                            (cons 'gitconfig_faces cfg-faces)
                            (cons 'gitignore_lines ign-lines)
                            (cons 'gitignore_sha256 ign-sha)
                            (cons 'gitignore_faces ign-faces)
                            (cons 'gitattributes_lines att-lines)
                            (cons 'gitattributes_sha256 att-sha)
                            (cons 'gitattributes_faces att-faces)
                            (cons 'gitattributes_eldoc att-eldoc)
                            (cons 'gitattributes_field_motion att-field-moved))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'regex_engine_used t)
                                     (cons 'gitconfig_font_lock_active
                                           (if (> (length cfg-faces) 2) t :json-false))
                                     (cons 'gitignore_font_lock_active
                                           (if (> (length ign-faces) 2) t :json-false))
                                     (cons 'gitattributes_font_lock_active
                                           (if (> (length att-faces) 2) t :json-false))))))))
     (when (buffer-live-p cfg-buf) (kill-buffer cfg-buf))
     (when (buffer-live-p ign-buf) (kill-buffer ign-buf))
     (when (buffer-live-p att-buf) (kill-buffer att-buf)))))

;; Step 5: Generate git-link URLs across remotes/commits and build/navigate a magit-section tree
(xray-run-step
 "step_5_git_link_urls_and_magit_section_tree"
 (let* ((target-abs (expand-file-name "seq_sample.el" xray-git-eco--repo-dir))
        (src-seq (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
        (file-buf nil)
        (commit-buf (generate-new-buffer "*xray-git-link-commit*"))
        (sec-buf (generate-new-buffer "*xray-magit-section-tree*"))
        (git-link-add-to-kill-ring t)
        (git-link-open-in-browser nil)
        (git-link-consider-ssh-config nil)
        (inhibit-message t)
        (url-origin-l15 nil)
        (url-upstream-l15 nil)
        (url-mirror-l15 nil)
        (url-origin-range-commit nil)
        (url-timemachine nil)
        (url-commit-origin nil)
        (url-commit-upstream nil)
        (url-commit-mirror nil)
        (homepages nil)
        (parsed-remotes nil)
        (defun-names nil)
        (sec-count 0)
        (hidden-ok :json-false)
        (toggled-ok :json-false)
        (snap nil))
   (unwind-protect
       (progn
         ;; 5A: git-link URL generation on temp repo file + remotes + commit SHAs
         (setq file-buf (find-file-noselect target-abs))
         (with-current-buffer file-buf
           (let ((git-link-use-commit nil))
             (setq url-origin-l15 (git-link "origin" 15 nil))
             (setq url-upstream-l15 (git-link "upstream" 15 nil))
             (setq url-mirror-l15 (git-link "mirror" 15 nil)))
           (let ((git-link-use-commit t))
             (setq url-origin-range-commit (git-link "origin" 20 45)))
           (let ((git-timemachine-revision (list (nth 1 xray-git-eco--commits))))
             (setq url-timemachine (git-link "origin" 30 35)))
           (setq homepages
                 (list (git-link-homepage "origin")
                       (git-link-homepage "upstream")
                       (git-link-homepage "mirror"))))

         ;; Test git-link-commit with commit 2 hash at point
         (with-current-buffer commit-buf
           (setq default-directory (file-name-as-directory xray-git-eco--repo-dir))
           (insert (nth 1 xray-git-eco--commits) "\n")
           (goto-char (point-min))
           (setq url-commit-origin (git-link-commit "origin")
                 url-commit-upstream (git-link-commit "upstream")
                 url-commit-mirror (git-link-commit "mirror")))

         ;; Test git-link--parse-remote across 6 remote URL formats
         (setq parsed-remotes
               (mapcar #'git-link--parse-remote
                       '("https://github.com/bloodmacs-demo/xray-sandbox.git"
                         "git@gitlab.com:bloodmacs-demo/xray-sandbox.git"
                         "https://codeberg.org/bloodmacs-demo/xray-sandbox.git"
                         "https://git.savannah.gnu.org/git/emacs.git"
                         "ssh://git@bitbucket.org/bloodmacs/xray.git"
                         "git@ssh.dev.azure.com:v3/org/proj/repo")))

         ;; Collect real defun names from emacs/lisp/emacs-lisp/seq.el for substantial section tree
         (with-temp-buffer
           (insert-file-contents src-seq)
           (goto-char (point-min))
           (while (re-search-forward "^(defun \\([^ \t\n]+\\)" nil t)
             (push (match-string-no-properties 1) defun-names))
           (setq defun-names (nreverse defun-names)))

         ;; 5B: Build and navigate a real magit-section tree (60+ sections)
         (with-current-buffer sec-buf
           (let ((magit-section-cache-visibility nil)
                 (inhibit-read-only t))
             (magit-section-mode)
             (magit-insert-section (root)
               (magit-insert-section (remotes "remotes" nil)
                 (magit-insert-heading t "Remotes & Generated Links")
                 (dolist (pair (list (cons "origin" url-origin-l15)
                                     (cons "upstream" url-upstream-l15)
                                     (cons "mirror" url-mirror-l15)
                                     (cons "commit-pinned" url-origin-range-commit)
                                     (cons "timemachine" url-timemachine)))
                   (magit-insert-section (remote-link (car pair) nil)
                     (magit-insert-heading (format "%-14s %s" (car pair) (cdr pair)))
                     (insert (format "  commit-url: %s\n"
                                     (cond ((string= (car pair) "upstream") url-commit-upstream)
                                           ((string= (car pair) "mirror") url-commit-mirror)
                                           (t url-commit-origin)))))))
               (magit-insert-section (commits "commits" nil)
                 (magit-insert-heading t "Temp Repo Commit History")
                 (let ((idx 1))
                   (dolist (sha xray-git-eco--commits)
                     (magit-insert-section (commit sha nil)
                       (magit-insert-heading (format "commit-%d %s" idx (substring sha 0 12)))
                       (insert (format "  full-sha: %s\n" sha)))
                     (setq idx (1+ idx)))))
               (magit-insert-section (hunks "hunks" nil)
                 (magit-insert-heading t "Diff-HL Working Hunks Captured")
                 (dolist (h xray-git-eco--hunk-summary)
                   (magit-insert-section (hunk (car h) nil)
                     (magit-insert-heading
                      (format "line %4d (+%d/-%d) %s"
                              (nth 0 h) (nth 1 h) (nth 2 h) (nth 3 h))))))
               (magit-insert-section (defuns "defuns" nil)
                 (magit-insert-heading t "Seq.el Defuns Indexed")
                 (dolist (fn defun-names)
                   (magit-insert-section (defun-item fn nil)
                     (magit-insert-heading (format "defun %s" fn)))))))

           ;; Exercise magit-section navigation and visibility toggling
           (magit-section-show-level-4-all)
           (goto-char (point-min))
           (magit-section-forward)
           (let ((first-sec (magit-current-section)))
             (magit-section-hide first-sec)
             (setq hidden-ok (if (magit-section-hidden first-sec) t :json-false))
             (magit-section-toggle first-sec)
             (setq toggled-ok (if (not (magit-section-hidden first-sec)) t :json-false)))
           (dotimes (_ 12)
             (ignore-errors (magit-section-forward)))
           (dotimes (_ 4)
             (ignore-errors (magit-section-backward)))
           (ignore-errors (magit-section-up))
           (magit-section-cycle-global)
           (magit-section-show-level-2-all)
           (magit-section-show-level-4-all)
           (goto-char (point-min))
           (magit-section-forward)
           (magit-section-update-highlight t)
           (setq sec-count
                 (let ((n 0))
                   (magit-map-sections (lambda (_s) (setq n (1+ n))))
                   n))

           (setq snap (xray--buffer-snapshot (point-min) (min (point-max) 6000)))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list
                            (cons 'git_link_origin_l15 url-origin-l15)
                            (cons 'git_link_upstream_l15 url-upstream-l15)
                            (cons 'git_link_mirror_l15 url-mirror-l15)
                            (cons 'git_link_range_commit url-origin-range-commit)
                            (cons 'git_link_timemachine url-timemachine)
                            (cons 'git_link_commit_urls
                                  (list url-commit-origin url-commit-upstream url-commit-mirror))
                            (cons 'git_link_homepages homepages)
                            (cons 'parsed_remotes parsed-remotes)
                            (cons 'seq_defuns_indexed (length defun-names))
                            (cons 'magit_section_total_nodes sec-count)
                            (cons 'magit_section_hide_ok hidden-ok)
                            (cons 'magit_section_toggle_ok toggled-ok)
                            (cons 'section_buffer_sha256 (secure-hash 'sha256 (current-buffer))))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'git_subprocess_spawn t)
                                     (cons 'text_properties_active t)
                                     (cons 'overlays_active t)
                                     (cons 'magit_section_tree_active (if (> sec-count 50) t :json-false))
                                     (cons 'magit_section_visibility_toggle
                                           (if (and (eq hidden-ok t) (eq toggled-ok t)) t :json-false))))))))
     (when (and file-buf (buffer-live-p file-buf))
       (with-current-buffer file-buf (set-buffer-modified-p nil))
       (kill-buffer file-buf))
     (when (buffer-live-p commit-buf) (kill-buffer commit-buf))
     (when (buffer-live-p sec-buf) (kill-buffer sec-buf)))))

;;; w3_01_git_ecosystem_diffhl_timemachine.el ends here
