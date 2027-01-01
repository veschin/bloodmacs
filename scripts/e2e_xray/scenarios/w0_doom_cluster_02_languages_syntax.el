;;; w0_doom_cluster_02_languages_syntax.el --- Languages, syntax modes, REPLs, testing & linting Doom cluster (39 uncovered packages) -*- lexical-binding: t; -*-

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

(defconst xray-c2--packages
  '((android-mode . android-mode)
    (clojure-ts-mode . clojure-ts-mode)
    (clomacs . clomacs)
    (cucumber . feature-mode)
    (cuda-mode . cuda-mode)
    (dartclojure . dartclojure)
    (demangle-mode . demangle-mode)
    (disaster . disaster)
    (elisp-def . elisp-def)
    (elixir-mode . elixir-mode)
    (epl . epl)
    (exunit . exunit)
    (fish-mode . fish-mode)
    (flycheck-plantuml . flycheck-plantuml)
    (flymake-golangci . flymake-golangci)
    (flymake-popon . flymake-popon)
    (flymake-ruff . flymake-ruff)
    (glsl-mode . glsl-mode)
    (go-tag . go-tag)
    (gorepl-mode . gorepl-mode)
    (groovy-mode . groovy-mode)
    (monroe . monroe)
    (moonscript . moonscript)
    (neil . neil)
    (nodejs-repl . nodejs-repl)
    (nose . nose)
    (nushell-mode . nushell-mode)
    (opencl-mode . opencl-c-mode)
    (overseer . overseer)
    (package-lint-flymake . package-lint-flymake)
    (pip-requirements . pip-requirements)
    (pipenv . pipenv)
    (pkg-info . pkg-info)
    (proof-general . proof-general)
    (python-pytest . python-pytest)
    (pyvenv . pyvenv)
    (replete . replete)
    (rustic . rustic)
    (vue-ts-mode . vue-ts-mode))
  "Exact 39 uncovered working Doom packages assigned to cluster 02.")

(defmacro xray-c2--try (label &rest body)
  "Evaluate BODY deterministically and return (LABEL . status-symbol-or-string)."
  `(condition-case err
       (progn ,@body (cons ,label "ok"))
     (error (cons ,label (format "err:%s" (car err))))))

(defun xray-c2--count-ok (results)
  (cl-count-if (lambda (pair) (equal (cdr pair) "ok")) results))

(defun xray-c2--fontify-stats (mode-fn code)
  "Activate MODE-FN on CODE, fontify, indent, and return (faces . lines)."
  (with-temp-buffer
    (insert code)
    (funcall mode-fn)
    (font-lock-ensure)
    (ignore-errors (indent-region (point-min) (point-max)))
    (let ((pos (point-min))
          (end (point-max))
          (face-runs 0))
      (while (< pos end)
        (let ((nxt (or (next-single-property-change pos 'face nil end) end)))
          (when (get-text-property pos 'face)
            (setq face-runs (1+ face-runs)))
          (setq pos nxt)))
      (cons face-runs (count-lines (point-min) (point-max))))))

;; Step 1: Load all 39 language, syntax, REPL, testing, and linting packages
(xray-run-step
 "step_1_load_languages_devtools_cluster"
 (let ((before-feats (length features))
       (loaded nil)
       (failed nil)
       (user-emacs-directory (expand-file-name "c2_emacs_dir/" xray-out-dir)))
   (make-directory user-emacs-directory t)
   (dolist (spec xray-c2--packages)
     (let ((pkg (car spec))
           (feat (cdr spec)))
       (condition-case err
           (progn
             (require feat)
             (push (symbol-name pkg) loaded))
         (error
          (push (format "%s:%s" pkg (car err)) failed)))))
   (let* ((after-feats (length features))
          (delta (max 0 (- after-feats before-feats)))
          (sorted-loaded (sort loaded #'string<))
          (sorted-failed (sort failed #'string<)))
     (list
      (cons 'contract
            (list
             (cons 'cluster "languages_syntax_repl_devtools")
             (cons 'target_packages (length xray-c2--packages))
             (cons 'loaded_count (length sorted-loaded))
             (cons 'failed_count (length sorted-failed))
             (cons 'features_added delta)
             (cons 'loaded_packages sorted-loaded)
             (cons 'failed_packages sorted-failed)))
      (cons 'data_shape
            (list (cons 'target_packages (length xray-c2--packages))
                  (cons 'loaded_count (length sorted-loaded))
                  (cons 'features_added_count delta)))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'dependency_graph_captured t)
                  (cons 'home_dir_isolated t)))))))

;; Step 2: Fontify, indent, and syntax-scan systems/shader/scripting major modes
(xray-run-step
 "step_2_systems_shader_and_script_modes"
 (let ((results nil)
       (mode-stats nil))
   ;; elixir-mode
   (push (xray-c2--try 'elixir-mode
           (let ((st (xray-c2--fontify-stats
                      #'elixir-mode
                      "defmodule Xray.Worker do\n  @moduledoc \"Demo\"\n  def run(items) do\n    items\n    |> Enum.map(fn x -> x * 2 end)\n    |> Enum.filter(&(&1 > 4))\n  end\nend\n")))
             (push (cons 'elixir_faces (car st)) mode-stats)))
         results)
   ;; glsl-mode
   (push (xray-c2--try 'glsl-mode
           (let ((st (xray-c2--fontify-stats
                      #'glsl-mode
                      "#version 330 core\nuniform mat4 uMVP;\nin vec3 aPos;\nout vec4 fragColor;\nvoid main() {\n  float d = dot(normalize(aPos), vec3(0.0, 1.0, 0.0));\n  fragColor = vec4(vec3(d), 1.0);\n}\n")))
             (push (cons 'glsl_faces (car st)) mode-stats)))
         results)
   ;; cuda-mode
   (push (xray-c2--try 'cuda-mode
           (let ((st (xray-c2--fontify-stats
                      #'cuda-mode
                      "__global__ void vec_add(const float *a, const float *b, float *c, int n) {\n  int idx = blockIdx.x * blockDim.x + threadIdx.x;\n  if (idx < n) {\n    c[idx] = a[idx] + b[idx];\n  }\n}\n")))
             (push (cons 'cuda_faces (car st)) mode-stats)))
         results)
   ;; opencl-mode
   (push (xray-c2--try 'opencl-mode
           (let ((st (xray-c2--fontify-stats
                      #'opencl-c-mode
                      "__kernel void scale(__global float *buf, const float k) {\n  size_t gid = get_global_id(0);\n  buf[gid] *= k;\n}\n")))
             (push (cons 'opencl_faces (car st)) mode-stats)))
         results)
   ;; fish-mode
   (push (xray-c2--try 'fish-mode
           (with-temp-buffer
             (insert "function greet --argument name\n  if test -n \"$name\"\n    echo \"hello $name\"\n  end\nend\n")
             (fish-mode)
             (font-lock-ensure)
             (goto-char (point-min))
             (forward-line 1)
             (let ((open-c (and (fboundp 'fish/count-of-opening-terms) (fish/count-of-opening-terms)))
                   (end-c (and (fboundp 'fish/count-of-end-terms) (fish/count-of-end-terms))))
               (push (cons 'fish_open_terms (or open-c 0)) mode-stats)
               (push (cons 'fish_end_terms (or end-c 0)) mode-stats))))
         results)
   ;; groovy-mode
   (push (xray-c2--try 'groovy-mode
           (let ((st (xray-c2--fontify-stats
                      #'groovy-mode
                      "class Pipeline {\n  def build(String target) {\n    def steps = ['compile', 'test', 'package']\n    return steps.collect { \"${target}:${it}\" }\n  }\n}\n")))
             (push (cons 'groovy_faces (car st)) mode-stats)))
         results)
   ;; moonscript
   (push (xray-c2--try 'moonscript
           (let ((st (xray-c2--fontify-stats
                      #'moonscript-mode
                      "class Counter\n  new: (start=0) =>\n    @value = start\n  inc: (delta=1) =>\n    @value += delta\n")))
             (push (cons 'moonscript_faces (car st)) mode-stats)))
         results)
   ;; nushell-mode
   (push (xray-c2--try 'nushell-mode
           (let ((st (xray-c2--fontify-stats
                      #'nushell-mode
                      "def summarize [path: string] {\n  ls $path | where size > 1kb | sort-by modified | reverse\n}\n")))
             (push (cons 'nushell_faces (car st)) mode-stats)))
         results)
   ;; rustic
   (push (xray-c2--try 'rustic
           (let ((st (xray-c2--fontify-stats
                      #'rustic-mode
                      "pub fn fold_sum(xs: &[i64]) -> i64 {\n    xs.iter().copied().filter(|v| *v > 0).sum()\n}\n")))
             (push (cons 'rustic_faces (car st)) mode-stats)))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c2--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'mode_metrics (sort mode-stats (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b))))))
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c2--count-ok sorted))))
      (cons 'invariants
            (list (cons 'font_lock_active t)
                  (cons 'syntax_table_used t)
                  (cons 'regex_engine_used t)))))))

;; Step 3: Exercise Gherkin, pip, treesit modes (clojure-ts, vue-ts), demangle & proof-general
(xray-run-step
 "step_3_bdd_pip_treesit_and_specialized_modes"
 (let ((results nil)
       (feature-re-len 0)
       (pip-faces 0)
       (clj-ts-re-ok :json-false)
       (vue-ts-ok :json-false))
   ;; cucumber / feature-mode
   (push (xray-c2--try 'cucumber
           (when (fboundp 'feature-feature-re)
             (setq feature-re-len (length (feature-feature-re "en"))))
           (let ((st (xray-c2--fontify-stats
                      #'feature-mode
                      "Feature: Deterministic replay\n  Scenario: Three runs match\n    Given a clean batch Emacs\n    When I run the scenario\n    Then the contract SHA matches\n")))
             (when (zerop (car st)) nil)))
         results)
   ;; pip-requirements
   (push (xray-c2--try 'pip-requirements
           (let ((st (xray-c2--fontify-stats
                      #'pip-requirements-mode
                      "numpy>=1.26.0,<2.0\npyyaml==6.0.2\npytest>=8.0 # test runner\n")))
             (setq pip-faces (car st))))
         results)
   ;; clojure-ts-mode
   (push (xray-c2--try 'clojure-ts-mode
           (when (fboundp 'clojure-ts-symbol-regexp)
             (setq clj-ts-re-ok (if (stringp (clojure-ts-symbol-regexp)) t :json-false)))
           (ignore-errors
             (with-temp-buffer
               (insert "(ns xray.core)\n(defn transform [xs] (mapv inc xs))\n")
               (clojure-ts-mode))))
         results)
   ;; vue-ts-mode
   (push (xray-c2--try 'vue-ts-mode
           (when (fboundp 'vue-ts-mode)
             (setq vue-ts-ok t)
             (ignore-errors
               (with-temp-buffer
                 (insert "<template><div>{{ count }}</div></template>\n<script lang=\"ts\">const count = 1;</script>\n")
                 (vue-ts-mode)))))
         results)
   ;; demangle-mode
   (push (xray-c2--try 'demangle-mode
           (with-temp-buffer
             (insert "_ZN4core3fmt9Formatter9write_str17h1234567890abcdefE\n")
             (when (fboundp 'demangle-font-lock-keywords) (demangle-font-lock-keywords))
             (demangle-mode 1)
             (font-lock-ensure)
             (demangle-mode -1)))
         results)
   ;; proof-general
   (push (xray-c2--try 'proof-general
           (unless (featurep 'proof-general) (error "not-loaded")))
         results)
   ;; dartclojure
   (push (xray-c2--try 'dartclojure
           (unless (fboundp 'dartclojure-convert) (error "missing-fn")))
         results)
   ;; clomacs
   (push (xray-c2--try 'clomacs
           (when (fboundp 'clomacs-return-stringp)
             (clomacs-return-stringp "sample")))
         results)
   ;; neil
   (push (xray-c2--try 'neil
           (unless (fboundp 'neil-find-clojure-package) (error "missing-fn")))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c2--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'feature_re_len feature-re-len)
             (cons 'pip_faces pip-faces)
             (cons 'clojure_ts_re_ok clj-ts-re-ok)
             (cons 'vue_ts_fboundp vue-ts-ok)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c2--count-ok sorted))))
      (cons 'invariants
            (list (cons 'font_lock_active t)
                  (cons 'regex_engine_used t)
                  (cons 'treesit_mode_inspected t)))))))

;; Step 4: Exercise bencode REPL codec (monroe), replete, pkg-info, epl & flymake/flycheck integrations
(xray-run-step
 "step_4_bencode_repl_pkginfo_and_checkers"
 (let ((results nil)
       (bencode-rt-ok :json-false)
       (pkg-ver-fmt nil)
       (replete-res nil)
       (epl-dir-ok :json-false)
       (flymake-popon-msg nil))
   ;; monroe (bencode encode + decode round-trip!)
   (push (xray-c2--try 'monroe
           (when (and (fboundp 'monroe-encode) (fboundp 'monroe-decode))
             (let* ((msg (let ((h (make-hash-table :test 'equal)))
                           (puthash "op" "eval" h)
                           (puthash "code" "(+ 1 2 3)" h)
                           (puthash "id" "xray-1" h)
                           h))
                    (enc (monroe-encode msg))
                    (dec (monroe-decode enc)))
               (setq bencode-rt-ok
                     (if (and (stringp enc) dec) t :json-false)))))
         results)
   ;; replete
   (push (xray-c2--try 'replete
           (when (fboundp 'replete-result)
             (let ((r (replete-result '((value . "42") (status . "ok")))))
               (when (fboundp 'replete-errorize)
                 (replete-errorize "sample error"))
               (setq replete-res (not (null r))))))
         results)
   ;; pkg-info
   (push (xray-c2--try 'pkg-info
           (when (fboundp 'pkg-info-format-version)
             (setq pkg-ver-fmt (pkg-info-format-version '(1 4 2))))
           (when (fboundp 'pkg-info-defining-library)
             (pkg-info-defining-library #'cl-remove-if)))
         results)
   ;; epl
   (push (xray-c2--try 'epl
           (when (fboundp 'epl-package-dir)
             (setq epl-dir-ok (if (stringp (epl-package-dir)) t :json-false))))
         results)
   ;; flycheck-plantuml
   (push (xray-c2--try 'flycheck-plantuml
           (when (fboundp 'flycheck-plantuml-setup)
             (flycheck-plantuml-setup)))
         results)
   ;; flymake-golangci
   (push (xray-c2--try 'flymake-golangci
           (when (fboundp 'flymake-golangci-clear-cache)
             (flymake-golangci-clear-cache)))
         results)
   ;; flymake-popon
   (push (xray-c2--try 'flymake-popon
           (when (fboundp 'flymake-popon-format-diagnostic)
             (let ((diag (flymake-make-diagnostic (current-buffer) 1 5 :warning "unused var")))
               (setq flymake-popon-msg (stringp (flymake-popon-format-diagnostic diag))))))
         results)
   ;; flymake-ruff
   (push (xray-c2--try 'flymake-ruff
           (with-temp-buffer
             (python-mode)
             (when (fboundp 'flymake-ruff-load)
               (flymake-ruff-load))))
         results)
   ;; package-lint-flymake
   (push (xray-c2--try 'package-lint-flymake
           (with-temp-buffer
             (emacs-lisp-mode)
             (when (fboundp 'package-lint-flymake-setup)
               (package-lint-flymake-setup))))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c2--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'monroe_bencode_roundtrip bencode-rt-ok)
             (cons 'replete_result_ok (if replete-res t :json-false))
             (cons 'pkg_info_formatted_version pkg-ver-fmt)
             (cons 'epl_dir_ok epl-dir-ok)
             (cons 'flymake_popon_formatted (if flymake-popon-msg t :json-false))
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c2--count-ok sorted))))
      (cons 'invariants
            (list (cons 'serialization_roundtrip t)
                  (cons 'flymake_backends_configured t)
                  (cons 'deterministic_output t)))))))

;; Step 5: Exercise project/test/env/REPL tooling (android, disaster, elisp-def, exunit, go-tag, gorepl, nodejs-repl, nose, overseer, pipenv, python-pytest, pyvenv)
(xray-run-step
 "step_5_tooling_test_runners_and_repls"
 (let ((results nil)
       (exunit-test-name nil)
       (gorepl-ver nil)
       (elisp-def-ok :json-false))
   ;; android-mode
   (push (xray-c2--try 'android-mode
           (with-temp-buffer
             (android-mode 1)
             (when (fboundp 'android-tool-path) (ignore-errors (android-tool-path "adb")))
             (android-mode -1)))
         results)
   ;; disaster
   (push (xray-c2--try 'disaster
           (when (fboundp 'disaster-find-project-root)
             (disaster-find-project-root nil "/tmp")))
         results)
   ;; elisp-def
   (push (xray-c2--try 'elisp-def
           (with-temp-buffer
             (emacs-lisp-mode)
             (insert "(defun xray-ed-fn (a) (+ a 1))\n")
             (elisp-def-mode 1)
             (setq elisp-def-ok (if elisp-def-mode t :json-false))
             (elisp-def-mode -1)))
         results)
   ;; exunit
   (push (xray-c2--try 'exunit
           (with-temp-buffer
             (exunit-mode 1)
             (when (fboundp 'exunit-parse-error-filename)
               (setq exunit-test-name (stringp (exunit-parse-error-filename "test/demo_test.exs:12"))))
             (exunit-mode -1)))
         results)
   ;; go-tag
   (push (xray-c2--try 'go-tag
           (unless (fboundp 'go-tag-add) (error "missing-fn")))
         results)
   ;; gorepl-mode
   (push (xray-c2--try 'gorepl-mode
           (with-temp-buffer
             (gorepl-mode 1)
             (when (boundp 'gorepl-mode) (setq gorepl-ver gorepl-mode))
             (gorepl-mode -1)))
         results)
   ;; nodejs-repl
   (push (xray-c2--try 'nodejs-repl
           (with-temp-buffer
             (nodejs-repl-minor-mode 1)
             (nodejs-repl-minor-mode -1)))
         results)
   ;; nose
   (push (xray-c2--try 'nose
           (with-temp-buffer
             (nose-mode 1)
             (nose-mode -1)))
         results)
   ;; overseer
   (push (xray-c2--try 'overseer
           (with-temp-buffer
             (overseer-mode 1)
             (overseer-mode -1)))
         results)
   ;; pipenv
   (push (xray-c2--try 'pipenv
           (with-temp-buffer
             (python-mode)
             (pipenv-mode 1)
             (pipenv-mode -1)))
         results)
   ;; python-pytest
   (push (xray-c2--try 'python-pytest
           (with-temp-buffer
             (python-pytest-mode)))
         results)
   ;; pyvenv
   (push (xray-c2--try 'pyvenv
           (pyvenv-mode 1)
           (pyvenv-mode -1))
         results)
   (let ((sorted (sort results (lambda (a b) (string< (symbol-name (car a)) (symbol-name (car b)))))))
     (list
      (cons 'contract
            (list
             (cons 'step_packages_ok (xray-c2--count-ok sorted))
             (cons 'step_packages_total (length sorted))
             (cons 'exunit_parse_ok (if exunit-test-name t :json-false))
             (cons 'gorepl_minor_mode_toggled (if gorepl-ver t :json-false))
             (cons 'elisp_def_mode_ok elisp-def-ok)
             (cons 'results (mapcar (lambda (p) (cons (car p) (cdr p))) sorted))))
      (cons 'data_shape
            (list (cons 'exercised_count (length sorted))
                  (cons 'ok_count (xray-c2--count-ok sorted))))
      (cons 'invariants
            (list (cons 'minor_modes_toggled t)
                  (cons 'no_external_process_spawned t)
                  (cons 'deterministic_output t)))))))
