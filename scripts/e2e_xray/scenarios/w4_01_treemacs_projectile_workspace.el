;;; w4_01_treemacs_projectile_workspace.el --- Treemacs, Projectile, Magit & Nerd-Icons workspace E2E workflow -*- lexical-binding: t; -*-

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

;; Isolate all persistence/state files inside xray-out-dir before loading packages
(defvar projectile-known-projects-file
  (expand-file-name "projectile-bookmarks.eld" xray-out-dir))
(defvar projectile-frecency-file
  (expand-file-name "projectile-frecency.eld" xray-out-dir))
(defvar treemacs-persist-file
  (expand-file-name "treemacs-persist" xray-out-dir))
(defvar treemacs-last-error-persist-file
  (expand-file-name "treemacs-persist-at-last-error" xray-out-dir))

;; Shared deterministic state across steps (no absolute xray-out-dir paths in 'contract)
(defvar xray--tp-repo-root nil)
(defvar xray--tp-main-dir nil)
(defvar xray--tp-main-root nil)
(defvar xray--tp-aux-dir nil)
(defvar xray--tp-aux-root nil)
(defvar xray--tp-main-project nil)
(defvar xray--tp-aux-project nil)

(defun xray--tp-write-file (path content)
  "Write deterministic CONTENT to PATH cleanly."
  (make-directory (file-name-directory path) t)
  (with-temp-buffer
    (insert content)
    (write-region (point-min) (point-max) path nil 'silent)))

(defun xray--tp-collect-buttons ()
  "Collect deterministic button descriptors from the current treemacs buffer."
  (let ((rows nil)
        (btn nil))
    (save-excursion
      (goto-char (point-min))
      (while (setq btn (next-button (if btn (treemacs-button-end btn) (point))))
        (push (list (cons 'state (symbol-name (treemacs-button-get btn :state)))
                    (cons 'depth (treemacs-button-get btn :depth))
                    (cons 'label (treemacs--get-label-of btn)))
              rows)))
    (nreverse rows)))

;; Step 1: Load target package cluster & configure deterministic nerd-icons theme
(xray-run-step
 "step_1_load_treemacs_projectile_stack"
 (let ((before-feats (length features)))
   (require 'projectile)
   (require 'treemacs)
   (require 'treemacs-projectile)
   (require 'treemacs-magit)
   (require 'treemacs-nerd-icons)
   ;; Deterministic non-interactive setup isolated from user home and async watchers
   (setq projectile-known-projects-file (expand-file-name "projectile-bookmarks.eld" xray-out-dir)
         projectile-frecency-file (expand-file-name "projectile-frecency.eld" xray-out-dir)
         projectile-known-projects nil
         projectile-enable-caching t
         projectile-async-indexing nil
         treemacs-persist-file (expand-file-name "treemacs-persist" xray-out-dir)
         treemacs-last-error-persist-file (expand-file-name "treemacs-persist-at-last-error" xray-out-dir)
         treemacs-buffer-name-function (lambda (_scope) "Isotope-XRay*")
         treemacs-collapse-dirs 0
         treemacs-show-hidden-files nil
         treemacs-pulse-on-success nil
         treemacs-pulse-on-failure nil)
   (treemacs-filewatch-mode -1)
   (treemacs-git-mode -1)
   (treemacs-nerd-icons-config)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats)))))
          (theme (treemacs-current-theme))
          (tui-cnt (hash-table-count (treemacs-theme->tui-icons theme)))
          (gui-cnt (hash-table-count (treemacs-theme->gui-icons theme))))
     (list
      (cons 'contract
            (list
             (cons 'projectile_loaded (if (featurep 'projectile) t :json-false))
             (cons 'treemacs_loaded (if (featurep 'treemacs) t :json-false))
             (cons 'treemacs_projectile_loaded (if (featurep 'treemacs-projectile) t :json-false))
             (cons 'treemacs_magit_loaded (if (featurep 'treemacs-magit) t :json-false))
             (cons 'treemacs_nerd_icons_loaded (if (featurep 'treemacs-nerd-icons) t :json-false))
             (cons 'nerd_icons_loaded (if (featurep 'nerd-icons) t :json-false))
             (cons 'active_theme (treemacs-theme->name theme))
             (cons 'nerd_icons_tui_count tui-cnt)
             (cons 'nerd_icons_gui_count gui-cnt)
             (cons 'magit_hook_registered
                   (if (memq #'treemacs-magit--schedule-update magit-post-commit-hook)
                       t :json-false))
             (cons 'features_added (- after-feats before-feats))))
      (cons 'data_shape
            (list (cons 'features_added_count (- after-feats before-feats))
                  (cons 'sample_features_added
                        (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'nerd_icons_theme_loaded t)))))))

;; Step 2: Build deterministic 30-file / 5-subdir fixture + exercise Projectile discovery & caching
(xray-run-step
 "step_2_projectile_discovery_and_caching"
 (let* ((repo-dir (file-name-as-directory (expand-file-name ".")))
        (main-raw (expand-file-name "treemacs_ws_main" xray-out-dir))
        (aux-raw (expand-file-name "treemacs_ws_aux" xray-out-dir))
        (tree-spec
         '(("src" . ("engine.c" "vm.blood" "lexer.blood" "parser.el" "dispatch.c" "types.blood"))
           ("test" . ("test_vm.el" "test_lexer.blood" "test_parser.el" "bench.py" "cases.json" "smoke.el"))
           ("docs" . ("arch.md" "design.md" "api.md" "notes.org" "changelog.md" "glossary.txt"))
           ("config" . ("settings.json" "build.toml" "manifest.yaml" "rules.el" "theme.el" "ignore.txt"))
           ("assets" . ("layout.css" "icon.svg" "schema.sql" "index.html" "runner.sh" "Makefile"))))
        (aux-spec
         '(("bin" . ("cli.sh" "run.py" "check.el"))
           ("lib" . ("core.blood" "util.el" "types.json")))))
   ;; Recreate deterministic workspace fixtures cleanly inside xray-out-dir
   (when (file-exists-p main-raw) (delete-directory main-raw t))
   (when (file-exists-p aux-raw) (delete-directory aux-raw t))
   (make-directory main-raw t)
   (make-directory aux-raw t)
   (setq xray--tp-main-dir (file-name-as-directory (file-truename main-raw))
         xray--tp-aux-dir (file-name-as-directory (file-truename aux-raw)))
   (xray--tp-write-file (expand-file-name ".projectile" xray--tp-main-dir) "-/tmp\n")
   (xray--tp-write-file (expand-file-name ".projectile" xray--tp-aux-dir) "-/tmp\n")
   (dolist (entry tree-spec)
     (let ((subdir (car entry)))
       (dolist (fname (cdr entry))
         (xray--tp-write-file
          (expand-file-name (concat subdir "/" fname) xray--tp-main-dir)
          (format ";; Deterministic fixture file %s/%s\n(defvar fixture-%s '%s)\n"
                  subdir fname (file-name-sans-extension fname) subdir)))))
   (dolist (entry aux-spec)
     (let ((subdir (car entry)))
       (dolist (fname (cdr entry))
         (xray--tp-write-file
          (expand-file-name (concat subdir "/" fname) xray--tp-aux-dir)
          (format ";; Aux fixture %s/%s\n" subdir fname)))))

   ;; (A) Projectile discovery and cache verification on real Bloodmacs repo
   (clrhash projectile-projects-cache)
   (clrhash projectile-projects-cache-time)
   (setq projectile-project-root-cache (make-hash-table :test 'equal))
   (let* ((default-directory repo-dir)
          (repo-root (projectile-project-root repo-dir))
          (repo-name (projectile-project-name repo-root))
          (repo-vcs (projectile-project-vcs repo-root))
          (repo-files-1 (projectile-project-files repo-root))
          (repo-files-2 (projectile-project-files repo-root))
          (cache-hit-eq (equal repo-files-1 repo-files-2))
          (agents-cached (if (projectile-file-cached-p "AGENTS.md" repo-root) t :json-false))
          (readme-cached (if (projectile-file-cached-p "README.md" repo-root) t :json-false))
          (tz-cached (if (projectile-file-cached-p "TZ.md" repo-root) t :json-false))
          (core-blood (sort (cl-remove-if-not
                             (lambda (f)
                               (and (string-prefix-p "core/" f)
                                    (string-suffix-p ".blood" f)))
                             (copy-sequence repo-files-1))
                            #'string<))
          (core-native (let ((projectile-indexing-method 'native))
                         (sort (projectile-dir-files-native
                                (expand-file-name "core" repo-root) repo-root)
                               #'string<))))
     (setq xray--tp-repo-root repo-root)
     (projectile-add-known-project repo-root)

     ;; (B) Native indexing, caching & invalidation on deterministic 30-file project
     (let ((projectile-indexing-method 'native)
           (default-directory xray--tp-main-dir))
       (let* ((main-root (projectile-project-root xray--tp-main-dir))
              (aux-root (projectile-project-root xray--tp-aux-dir))
              (main-files-raw (projectile-project-files main-root))
              (main-non-dot (sort (cl-remove-if (lambda (f) (string-prefix-p "." f))
                                                (copy-sequence main-files-raw))
                                  #'string<))
              (main-dirs (sort (copy-sequence (projectile-project-dirs main-root)) #'string<))
              (aux-files-raw (projectile-project-files aux-root))
              (aux-non-dot (sort (cl-remove-if (lambda (f) (string-prefix-p "." f))
                                               (copy-sequence aux-files-raw))
                                 #'string<))
              (vm-cached (if (projectile-file-cached-p "src/vm.blood" main-root) t :json-false))
              (tp-detected (treemacs--projectile-current-user-project-function)))
         (setq xray--tp-main-root main-root
               xray--tp-aux-root aux-root)
         (projectile-add-known-project main-root)
         (projectile-add-known-project aux-root)
         ;; Test cache invalidation and re-indexing
         (projectile-invalidate-cache nil)
         (let* ((cleared (if (null (gethash main-root projectile-projects-cache)) t :json-false))
                (reindexed (sort (cl-remove-if (lambda (f) (string-prefix-p "." f))
                                               (copy-sequence (projectile-project-files main-root)))
                                 #'string<))
                (reindex-eq (if (equal main-non-dot reindexed) t :json-false)))
           (list
            (cons 'contract
                  (list
                   (cons 'repo_project_name repo-name)
                   (cons 'repo_vcs (symbol-name repo-vcs))
                   (cons 'repo_total_files (length repo-files-1))
                   (cons 'repo_cache_hit_equal (if cache-hit-eq t :json-false))
                   (cons 'repo_agents_cached agents-cached)
                   (cons 'repo_readme_cached readme-cached)
                   (cons 'repo_tz_cached tz-cached)
                   (cons 'core_blood_count (length core-blood))
                   (cons 'core_native_count (length core-native))
                   (cons 'core_blood_sample (cl-subseq core-blood 0 (min 8 (length core-blood))))
                   (cons 'main_project_name (projectile-project-name main-root))
                   (cons 'main_total_files (length main-files-raw))
                   (cons 'main_non_dot_files (length main-non-dot))
                   (cons 'main_subdirs_count (length main-dirs))
                   (cons 'main_subdirs main-dirs)
                   (cons 'main_files_sample (cl-subseq main-non-dot 0 (min 10 (length main-non-dot))))
                   (cons 'main_vm_cached vm-cached)
                   (cons 'aux_non_dot_files (length aux-non-dot))
                   (cons 'invalidate_cleared cleared)
                   (cons 'reindex_matches reindex-eq)
                   (cons 'treemacs_projectile_detected
                         (if (and tp-detected
                                  (string= (treemacs-canonical-path tp-detected)
                                           (treemacs-canonical-path main-root)))
                             t :json-false))
                   (cons 'known_projects_count (length projectile-known-projects))))
            (cons 'data_shape
                  (list (cons 'repo_file_count (length repo-files-1))
                        (cons 'main_file_count (length main-non-dot))
                        (cons 'main_subdir_count (length main-dirs))
                        (cons 'aux_file_count (length aux-non-dot))))
            (cons 'invariants
                  (list (cons 'projectile_alien_git_discovery t)
                        (cons 'projectile_native_discovery t)
                        (cons 'projectile_cache_hit_and_invalidation t)
                        (cons 'treemacs_projectile_root_detection t))))))))))

;; Step 3: Build Treemacs workspace, render multi-project tree with nerd-icons, and expand all subdirs
(xray-run-step
 "step_3_treemacs_workspace_render_and_expand"
 (let ((ws-res (treemacs-do-create-workspace "Isotope-XRay")))
   (treemacs-do-switch-workspace "Isotope-XRay")
   ;; Add main project before treemacs--init so init never prompts for first project path
   (let ((add-main (treemacs-do-add-project-to-workspace xray--tp-main-dir "ws-main")))
     (setq xray--tp-main-project (cadr add-main)))
   (treemacs--init)
   (let ((add-aux (treemacs-do-add-project-to-workspace xray--tp-aux-dir "ws-aux")))
     (setq xray--tp-aux-project (cadr add-aux)))
   (let* ((menu (treemacs--projectile-project-mouse-selection-menu))
          (menu-labels (mapcar (lambda (vec)
                                 (file-name-nondirectory (directory-file-name (aref vec 0))))
                               menu))
          (tbuf (treemacs-get-local-buffer)))
     (with-current-buffer tbuf
       ;; Expand all 5 subdirs under ws-main and 2 subdirs under ws-aux via treemacs-toggle-node
       (dolist (proj (list xray--tp-main-project xray--tp-aux-project))
         (let ((root-btn (treemacs-project->position proj)))
           (dolist (child (treemacs-collect-child-nodes root-btn))
             (when (eq 'dir-node-closed (treemacs-button-get child :state))
               (goto-char (treemacs-button-start child))
               (treemacs-toggle-node)))))
       (goto-char (treemacs-project->position xray--tp-main-project))
       (hl-line-highlight)
       (let* ((buttons (xray--tp-collect-buttons))
              (roots (cl-count-if (lambda (b) (string-prefix-p "root-" (cdr (assq 'state b)))) buttons))
              (dirs (cl-count-if (lambda (b) (string-prefix-p "dir-" (cdr (assq 'state b)))) buttons))
              (files (cl-count-if (lambda (b) (string-prefix-p "file-" (cdr (assq 'state b)))) buttons))
              (ws (treemacs-current-workspace))
              (snap (xray--buffer-snapshot)))
         (setcdr (assq 'contract snap)
                 (append (cdr (assq 'contract snap))
                         (list (cons 'workspace_name (treemacs-workspace->name ws))
                               (cons 'project_names
                                     (mapcar #'treemacs-project->name
                                             (treemacs-workspace->projects ws)))
                               (cons 'dom_node_count (hash-table-count treemacs-dom))
                               (cons 'total_buttons (length buttons))
                               (cons 'root_buttons_count roots)
                               (cons 'dir_buttons_count dirs)
                               (cons 'file_buttons_count files)
                               (cons 'mouse_menu_project_count (length menu))
                               (cons 'mouse_menu_has_repo
                                     (if (member "bloodmacs" menu-labels) t :json-false))
                               (cons 'rendered_labels_sample
                                     (mapcar (lambda (b) (cdr (assq 'label b)))
                                             (cl-subseq buttons 0 (min 15 (length buttons))))))))
         (append snap
                 (list (cons 'invariants
                             (list (cons 'treemacs_workspace_created t)
                                   (cons 'text_properties_active t)
                                   (cons 'overlays_active t)
                                   (cons 'treemacs_dom_populated t)
                                   (cons 'nerd_icons_rendered t))))))))))

;; Step 4: Interactive-style navigation, node goto, collapse/re-expand, indent guides & recursive expand
(xray-run-step
 "step_4_treemacs_navigation_collapse_and_reexpand"
 (with-current-buffer (treemacs-get-local-buffer)
   (let* ((lines-initial (count-lines (point-min) (point-max)))
          ;; Navigate down 3 nodes then back 1
          (_ (progn (goto-char (point-min))
                    (treemacs-next-line 1)
                    (treemacs-next-line 1)
                    (treemacs-next-line 1)))
          (nav-next-label (treemacs--get-label-of (treemacs-current-button)))
          (_ (treemacs-previous-line 1))
          (nav-prev-label (treemacs--get-label-of (treemacs-current-button)))
          ;; Goto specific file node inside ws-main/src/vm.blood and jump to its parent
          (vm-path (expand-file-name "src/vm.blood" xray--tp-main-dir))
          (_ (treemacs-goto-file-node vm-path xray--tp-main-project))
          (goto-file-btn (treemacs-current-button))
          (goto-file-label (treemacs--get-label-of goto-file-btn))
          (goto-file-state (symbol-name (treemacs-button-get goto-file-btn :state)))
          (goto-file-depth (treemacs-button-get goto-file-btn :depth))
          (_ (treemacs-goto-parent-node))
          (goto-parent-btn (treemacs-current-button))
          (goto-parent-label (treemacs--get-label-of goto-parent-btn))
          (goto-parent-state (symbol-name (treemacs-button-get goto-parent-btn :state)))
          (goto-parent-depth (treemacs-button-get goto-parent-btn :depth))
          ;; Collapse src and test directories
          (_ (treemacs-toggle-node))
          (test-dir (treemacs-canonical-path (expand-file-name "test" xray--tp-main-dir)))
          (_ (progn (treemacs-goto-node test-dir xray--tp-main-project)
                    (treemacs-toggle-node)))
          (lines-after-collapse-2 (count-lines (point-min) (point-max)))
          ;; Re-expand src directory
          (src-dir (treemacs-canonical-path (expand-file-name "src" xray--tp-main-dir)))
          (_ (progn (treemacs-goto-node src-dir xray--tp-main-project)
                    (treemacs-toggle-node)))
          (lines-after-reexpand-src (count-lines (point-min) (point-max)))
          ;; Enable indent-guide-mode (refreshes tree with line guide properties)
          (_ (let ((treemacs-indent-guide-style 'line))
               (treemacs-indent-guide-mode 1)))
          (indent-guide-lines
           (save-excursion
             (goto-char (point-min))
             (let ((cnt 0))
               (while (search-forward " ┃ " nil t)
                 (setq cnt (1+ cnt)))
               cnt)))
          ;; Collapse all projects, then recursively expand ws-main and ws-aux (depth 2)
          (_ (treemacs-collapse-all-projects))
          (lines-after-collapse-all (count-lines (point-min) (point-max)))
          (_ (let ((main-pos (treemacs-project->position xray--tp-main-project)))
               (goto-char main-pos)
               (treemacs--expand-root-node main-pos 2)))
          (_ (let ((aux-pos (treemacs-project->position xray--tp-aux-project)))
               (goto-char aux-pos)
               (treemacs--expand-root-node aux-pos 2)))
          (lines-after-recursive-expand (count-lines (point-min) (point-max)))
          (_ (treemacs-indent-guide-mode -1))
          (snap (xray--buffer-snapshot)))
     (setcdr (assq 'contract snap)
             (append (cdr (assq 'contract snap))
                     (list (cons 'nav_next_label nav-next-label)
                           (cons 'nav_prev_label nav-prev-label)
                           (cons 'goto_file_label goto-file-label)
                           (cons 'goto_file_state goto-file-state)
                           (cons 'goto_file_depth goto-file-depth)
                           (cons 'goto_parent_label goto-parent-label)
                           (cons 'goto_parent_state goto-parent-state)
                           (cons 'goto_parent_depth goto-parent-depth)
                           (cons 'lines_before_collapse lines-initial)
                           (cons 'lines_after_collapse_2_dirs lines-after-collapse-2)
                           (cons 'lines_after_reexpand_src lines-after-reexpand-src)
                           (cons 'indent_guide_lines_count indent-guide-lines)
                           (cons 'lines_after_collapse_all lines-after-collapse-all)
                           (cons 'lines_after_recursive_expand lines-after-recursive-expand))))
     (append snap
             (list (cons 'invariants
                         (list (cons 'button_navigation_active t)
                               (cons 'collapse_and_expand_dom_sync t)
                               (cons 'indent_guide_rendering t)
                               (cons 'overlays_active t)
                               (cons 'text_properties_active t))))))))

;; Step 5: Treemacs annotations, treemacs-projectile cache sync, deterministic snapshot & teardown
(xray-run-step
 "step_5_treemacs_annotations_cache_sync_and_teardown"
 (let* ((tbuf (treemacs-get-local-buffer))
        (new-file (expand-file-name "src/new_module.blood" xray--tp-main-dir))
        (src-dir (treemacs-canonical-path (expand-file-name "src" xray--tp-main-dir)))
        (vm-file (treemacs-canonical-path (expand-file-name "src/vm.blood" xray--tp-main-dir)))
        (snap-out (expand-file-name "treemacs_tree_snapshot.txt" xray-out-dir)))
   (with-current-buffer tbuf
     ;; 1) Create new file, sync to projectile cache via treemacs-projectile, update treemacs node
     (xray--tp-write-file new-file "pub fn xray_new_module() -> i64 { 42 }\n")
     (treemacs-projectile--add-file-to-projectile-cache new-file)
     (let ((new-cached (if (projectile-file-cached-p "src/new_module.blood" xray--tp-main-root)
                           t :json-false)))
       (treemacs-do-update-node src-dir t)
       (let* ((found-new (treemacs-goto-file-node new-file xray--tp-main-project))
              (new-visible (if (and found-new
                                    (string= (treemacs--get-label-of (treemacs-current-button))
                                             "new_module.blood"))
                               t :json-false)))
         ;; 2) Apply treemacs annotation face + suffix on src/vm.blood
         (treemacs-set-annotation-face vm-file 'warning "xray-status")
         (treemacs-set-annotation-suffix vm-file (copy-sequence " [modified]") "xray-status")
         (treemacs-apply-single-annotation vm-file)
         (treemacs-goto-file-node vm-file xray--tp-main-project)
         (let* ((vm-line (buffer-substring-no-properties (line-beginning-position) (line-end-position)))
                (suffix-present (if (string-match-p "\\[modified\\]" vm-line) t :json-false))
                (vm-face (get-text-property (treemacs-button-start (treemacs-current-button)) 'face))
                ;; 3) Write deterministic button/tree snapshot (no absolute paths) to xray-out-dir
                (buttons (xray--tp-collect-buttons))
                (snapshot-text
                 (mapconcat (lambda (b)
                              (format "%s|%d|%s"
                                      (cdr (assq 'state b))
                                      (cdr (assq 'depth b))
                                      (cdr (assq 'label b))))
                            buttons "\n")))
           (xray--tp-write-file snap-out (concat snapshot-text "\n"))
           (let ((snap-sha (with-temp-buffer
                             (insert-file-contents snap-out)
                             (secure-hash 'sha256 (current-buffer))))
                 (snap-bytes (nth 7 (file-attributes snap-out))))
             ;; 4) Remove new_module.blood from treemacs & projectile cache
             (treemacs-do-delete-single-node new-file xray--tp-main-project)
             (delete-file new-file)
             (let ((default-directory xray--tp-main-dir))
               (treemacs-projectile--remove-from-cache new-file))
             (let ((purged-cache (if (null (projectile-file-cached-p
                                            "src/new_module.blood" xray--tp-main-root))
                                     t :json-false))
                   (dom-absent (if (null (treemacs-find-in-dom new-file)) t :json-false))
                   (snap (xray--buffer-snapshot)))
               (setcdr (assq 'contract snap)
                       (append (cdr (assq 'contract snap))
                               (list (cons 'new_file_cached_via_treemacs_projectile new-cached)
                                     (cons 'new_file_visible_after_update new-visible)
                                     (cons 'annotated_node_suffix_present suffix-present)
                                     (cons 'annotated_node_face (format "%S" vm-face))
                                     (cons 'removed_file_purged_from_cache purged-cache)
                                     (cons 'removed_file_dom_absent dom-absent)
                                     (cons 'snapshot_bytes snap-bytes)
                                     (cons 'snapshot_sha256 snap-sha))))
               (prog1
                   (append snap
                           (list (cons 'invariants
                                       (list (cons 'treemacs_projectile_cache_sync t)
                                             (cons 'treemacs_annotations_active t)
                                             (cons 'dom_node_delete_sync t)
                                             (cons 'disk_io_write t)
                                             (cons 'overlays_active t)
                                             (cons 'text_properties_active t)))))
                 ;; Cleanly tear down treemacs buffer & annotations after snapshot
                 (treemacs-clear-annotation-faces "xray-status")
                 (treemacs-clear-annotation-suffixes "xray-status")
                 (when (buffer-live-p tbuf)
                   (kill-buffer tbuf)))))))))))
;;; w4_01_treemacs_projectile_workspace.el ends here
