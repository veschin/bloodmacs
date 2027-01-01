;;; w3_06_lang_beancount_go_rust_lua.el --- Real 5-step multi-language editing workflow (Beancount, PlantUML, Go, Rust, Lua, Fennel) -*- lexical-binding: t; -*-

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

(defun xray-lang--flatten-imenu (alist)
  "Convert imenu ALIST into a deterministic list of (CATEGORY . NAME) pairs."
  (let ((items nil))
    (dolist (entry alist)
      (when (consp entry)
        (let ((head (car entry))
              (tail (cdr entry)))
          (unless (equal head "*Rescan*")
            (if (and (listp tail) (consp (car tail)) (stringp (car (car tail))))
                (dolist (sub tail)
                  (when (consp sub)
                    (push (format "%s:%s" head (car sub)) items)))
              (when (stringp head)
                (push head items)))))))
    (nreverse items)))

(defun xray-lang--face-counts (max-chars)
  "Return sorted alist of (FACE-NAME . CHAR-SPAN-COUNT) up to MAX-CHARS."
  (let ((counts (make-hash-table :test 'equal))
        (pos (point-min))
        (lim (min (point-max) (+ (point-min) max-chars)))
        (out nil))
    (while (< pos lim)
      (let* ((face (get-text-property pos 'face))
             (nxt (or (next-single-property-change pos 'face nil lim) lim)))
        (when face
          (let ((fname (cond
                        ((symbolp face) (symbol-name face))
                        ((and (listp face) (symbolp (car face))) (symbol-name (car face)))
                        (t (format "%S" face)))))
            (puthash fname (1+ (gethash fname counts 0)) counts)))
        (setq pos nxt)))
    (maphash (lambda (k v) (push (cons k v) out)) counts)
    (sort out (lambda (a b) (string< (car a) (car b))))))

;; Step 1: Load target language major modes and verify dependency graph
(xray-run-step
 "step_1_load_lang_cluster"
 (let ((before-feats (length features)))
   (require 'imenu)
   (require 'beancount)
   (require 'plantuml-mode)
   (require 'go-mode)
   (require 'rust-mode)
   (require 'lua-mode)
   (require 'fennel-mode)
   (let* ((after-feats (length features))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 (- after-feats before-feats))))))
     (list
      (cons 'contract
            (list
             (cons 'beancount_loaded (if (featurep 'beancount) t :json-false))
             (cons 'plantuml_loaded (if (featurep 'plantuml-mode) t :json-false))
             (cons 'go_loaded (if (featurep 'go-mode) t :json-false))
             (cons 'rust_loaded (if (featurep 'rust-mode) t :json-false))
             (cons 'lua_loaded (if (featurep 'lua-mode) t :json-false))
             (cons 'fennel_loaded (if (featurep 'fennel-mode) t :json-false))
             (cons 'features_added (- after-feats before-feats))
             (cons 'key_deps_loaded
                   (list (cons 'dash (if (featurep 'dash) t :json-false))
                         (cons 'deflate (if (featurep 'deflate) t :json-false))
                         (cons 'rust_prog_mode (if (featurep 'rust-prog-mode) t :json-false))
                         (cons 'rust_utils (if (featurep 'rust-utils) t :json-false))
                         (cons 'outline (if (featurep 'outline) t :json-false))
                         (cons 'rx (if (featurep 'rx) t :json-false))
                         (cons 'xref (if (featurep 'xref) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count (- after-feats before-feats))
                  (cons 'sample_features_added (cl-subseq new-feats 0 (min 20 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)))))))

;; Step 2: Beancount — 200 ledger transactions, alignment, indentation, flag toggling, imenu & save
(xray-run-step
 "step_2_beancount_ledger_align_and_query"
 (let ((buf (generate-new-buffer "*xray-beancount*"))
       (out-file (expand-file-name "ledger_xray.beancount" xray-out-dir))
       (accounts nil)
       (pushed-tags nil)
       (cleared-toggles 0)
       (inside-txn nil)
       (imenu-items nil)
       (face-counts nil)
       (sha nil))
   (unwind-protect
       (with-current-buffer buf
         (insert "option \"title\" \"Isotope Engineering Ledger 2025\"\n"
                 "option \"operating_currency\" \"USD\"\n\n"
                 "2025-01-01 open Assets:Bank:Checking USD\n"
                 "2025-01-01 open Assets:Savings:Vault USD\n"
                 "2025-01-01 open Liabilities:Card:Visa USD\n"
                 "2025-01-01 open Expenses:Cloud:Compute USD\n"
                 "2025-01-01 open Expenses:Hardware:Workstations USD\n"
                 "2025-01-01 open Expenses:Operations:Software USD\n"
                 "2025-01-01 open Income:Consulting USD\n\n"
                 "pushtag #fy2025\n"
                 "pushtag #audit-ready\n\n")
         (dotimes (i 200)
           (when (= (mod i 50) 0)
             (insert (format "* Q%d Ledger Section\n\n" (1+ (/ i 50)))))
           (let* ((month (+ 1 (mod (/ i 20) 12)))
                  (day (+ 1 (mod i 28)))
                  (flag (if (= (mod i 5) 0) "!" "*"))
                  (expense-acct (cl-case (mod i 3)
                                  (0 "Expenses:Cloud:Compute")
                                  (1 "Expenses:Hardware:Workstations")
                                  (t "Expenses:Operations:Software")))
                  (source-acct (if (= (mod i 2) 0)
                                   "Assets:Bank:Checking"
                                 "Liabilities:Card:Visa"))
                  (amount (+ 15.25 (* (1+ (mod i 37)) 12.5)))
                  (pad-sp (make-string (1+ (mod i 4)) ?\s)))
             (insert (format "2025-%02d-%02d %s \"Vendor batch %03d\" #sprint-%02d ^inv-%03d\n"
                             month day flag (1+ i) (1+ (mod i 12)) (1+ i))
                     (format "  category: \"batch-%02d\"\n" (1+ (mod i 10)))
                     (format " %s%s%s%.2f USD\n"
                             (if (= (mod i 2) 0) "" "  ")
                             expense-acct pad-sp amount)
                     (format "  %s  -%.2f USD\n\n" source-acct amount))
             (when (= (mod (1+ i) 25) 0)
               (insert (format "2025-%02d-%02d balance Assets:Bank:Checking  %.2f USD\n\n"
                               month day (+ 10000.0 (* (1+ i) 10.0)))))))
         (insert "poptag #fy2025\n")
         (beancount-mode)
         (outline-minor-mode 1)
         (font-lock-ensure (point-min) (point-max))
         (setq accounts (beancount-get-account-names))
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (beancount-align-numbers (point-min) (point-max))
         (beancount-indent-region (point-min) (point-max))
         (goto-char (point-min))
         (dotimes (_ 10)
           (beancount-goto-next-transaction t)
           (when (looking-at beancount-transaction-regexp)
             (beancount-transaction-clear)
             (undo-boundary)
             (setq cleared-toggles (1+ cleared-toggles))))
         (dotimes (_ 5)
           (beancount-goto-previous-transaction))
         (setq inside-txn (beancount-inside-transaction-p))
         (remove-hook 'after-change-functions #'xray--after-change-hook t)
         (setq pushed-tags (sort (beancount-collect-pushed-tags (point-min) (point-max)) #'string<))
         (setq imenu-items (xray-lang--flatten-imenu (imenu--make-index-alist t)))
         (font-lock-ensure (point-min) (point-max))
         (setq face-counts (xray-lang--face-counts (buffer-size)))
         (write-region (point-min) (point-max) out-file nil 'silent)
         (setq sha (secure-hash 'sha256 (current-buffer)))
         (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list (cons 'transactions_count 200)
                                 (cons 'accounts_count (length accounts))
                                 (cons 'accounts accounts)
                                 (cons 'cleared_toggles cleared-toggles)
                                 (cons 'inside_transaction (if inside-txn t :json-false))
                                 (cons 'pushed_tags pushed-tags)
                                 (cons 'imenu_sections imenu-items)
                                 (cons 'face_counts face-counts)
                                 (cons 'aligned_sha256 sha))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'outline_minor_mode_active t)
                                     (cons 'imenu_index_built t)
                                     (cons 'alignment_and_edits t)
                                     (cons 'undo_boundary_used t)
                                     (cons 'disk_io_write t)))))))
     (kill-buffer buf))))

;; Step 3: PlantUML — offline local language spec init, indentation, completion & deflate/hex URL encode
(xray-run-step
 "step_3_plantuml_diagram_indent_encode"
 (let ((buf (generate-new-buffer "*xray-plantuml*"))
       (lang-dir (expand-file-name "plantuml_lang" xray-out-dir))
       (url-cfg (expand-file-name "url_cfg" xray-out-dir))
       (out-file (expand-file-name "diagram_xray.puml" xray-out-dir))
       (depth-nested 0)
       (cap-match nil)
       (deflate-url nil)
       (hex-url nil)
       (kwd-count 0)
       (face-counts nil)
       (sha nil))
   (make-directory lang-dir t)
   (make-directory url-cfg t)
   (let ((lang-file (expand-file-name "language" lang-dir)))
     (with-temp-file lang-file
       (insert "; type\n7\nactor\nparticipant\nclass\ninterface\ncomponent\nstate\ndatabase\n"
               "; keyword\n14\n@startuml\n@enduml\nactivate\ndeactivate\nalt\nelse\nend\n"
               "group\nloop\nnote\ntitle\nlegend\nreturn\nbox\n"
               "; preprocessor\n4\n!define\n!include\n!pragma\n!theme\n"
               "; builtin\n6\nautonumber\nfooter\nheader\nnewpage\nskinparam\nscale\n"
               "; EOF\n")))
   (unwind-protect
       (with-current-buffer buf
         (insert "@startuml\n"
                 "!define SERVICE_TIMEOUT 5000\n"
                 "skinparam componentStyle uml2\n"
                 "title Distributed Ledger and Compiler Pipeline\n"
                 "/' Block comment for architecture diagram '/\n"
                 "box \"Client Tier\" #LightBlue\n"
                 "actor Operator\n"
                 "participant Gateway\n"
                 "end box\n"
                 "component Core {\n"
                 "interface Compiler\n"
                 "database Ledger\n"
                 "}\n")
         (dotimes (i 12)
           (insert (format "group Batch_%02d\n" (1+ i))
                   (format "Operator -> Gateway : submit_%02d\n" (1+ i))
                   "activate Gateway\n"
                   "alt valid payload\n"
                   "loop retry <= 3\n"
                   "Gateway -> Compiler : compile\n"
                   "note left of Compiler\n"
                   "Deterministic pass\n"
                   "end note\n"
                   "end\n"
                   "else invalid payload\n"
                   "Gateway --> Operator : reject\n"
                   "end\n"
                   "deactivate Gateway\n"
                   "end\n"))
         (insert "@enduml\n")
         (let ((url-configuration-directory url-cfg)
               (url-history-track nil)
               (url-cookie-save-interval 0)
               (plantuml-default-exec-mode 'server)
               (plantuml-server-url (concat "file://" lang-dir)))
           (plantuml-mode))
         (font-lock-ensure (point-min) (point-max))
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (indent-region (point-min) (point-max))
         (goto-char (point-min))
         (re-search-forward "Gateway -> Compiler" nil t)
         (setq depth-nested (plantuml-current-block-depth))
         (save-excursion
           (goto-char (point-max))
           (forward-line -1)
           (insert "partic")
           (let ((cap (plantuml-completion-at-point-function)))
             (when (and cap (nth 2 cap))
               (setq cap-match (try-completion "partic" (nth 2 cap)))))
           (delete-region (line-beginning-position) (line-end-position)))
         (remove-hook 'after-change-functions #'xray--after-change-hook t)
         (font-lock-ensure (point-min) (point-max))
         (let ((sample-src (buffer-substring-no-properties
                            (point-min) (min (point-max) (+ (point-min) 1200))))
               (plantuml-server-url "https://example.invalid/plantuml"))
           (let ((plantuml-server-encode-mode 'deflate))
             (setq deflate-url (plantuml-server-encode-url sample-src)))
           (let ((plantuml-server-encode-mode 'hex))
             (setq hex-url (plantuml-server-encode-url sample-src))))
         (setq kwd-count (if (hash-table-p plantuml-kwdList)
                             (hash-table-count plantuml-kwdList)
                           0))
         (setq face-counts (xray-lang--face-counts (buffer-size)))
         (write-region (point-min) (point-max) out-file nil 'silent)
         (setq sha (secure-hash 'sha256 (current-buffer)))
         (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 5000))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list (cons 'kwd_count kwd-count)
                                 (cons 'nested_block_depth depth-nested)
                                 (cons 'completion_match cap-match)
                                 (cons 'deflate_url_len (length deflate-url))
                                 (cons 'hex_url_len (length hex-url))
                                 (cons 'deflate_url_sha256 (secure-hash 'sha256 deflate-url))
                                 (cons 'face_counts face-counts)
                                 (cons 'indented_sha256 sha))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)
                                     (cons 'indentation_engine_used t)
                                     (cons 'zlib_deflate_encode_used t)
                                     (cons 'completion_at_point_used t)
                                     (cons 'disk_io_write t)))))))
     (kill-buffer buf))))

;; Step 4: Go & Rust — syntax propertize, indentation, imenu, defun nav & mutability/dbg transforms
(xray-run-step
 "step_4_go_and_rust_modes_syntax_indent_imenu"
 (let ((go-buf (generate-new-buffer "*xray-go*"))
       (rs-buf (generate-new-buffer "*xray-rust*"))
       (go-snap nil)
       (go-imenu nil)
       (go-faces nil)
       (go-fn-name nil)
       (go-indent-col 0)
       (go-sha nil)
       (rs-imenu nil)
       (rs-faces nil)
       (rs-paren-lvl 0)
       (rs-in-str nil)
       (rs-mut-edits 0)
       (rs-dbg-edits 0)
       (rs-sha nil)
       (rs-lines 0)
       (rs-bytes 0))
   (unwind-protect
       (progn
         ;; Go workflow
         (with-current-buffer go-buf
           (insert "package engine\n\n"
                   "import (\n"
                   "\"fmt\"\n"
                   "\"strings\"\n"
                   "\"sync\"\n"
                   ")\n\n")
           (dotimes (i 10)
             (insert (format "type Service%02d struct {\n" (1+ i))
                     "mu sync.Mutex\n"
                     (format "items []string // service %02d items\n" (1+ i))
                     "limit int\n"
                     "}\n\n"
                     (format "type Runner%02d interface {\n" (1+ i))
                     (format "Run%02d(ctx string, count int) (int, error)\n" (1+ i))
                     "}\n\n"))
           (dotimes (i 20)
             (let ((svc (1+ (mod i 10))))
               (insert (format "// ProcessBatch%02d normalizes and counts entries.\n" (1+ i))
                       (format "func (s *Service%02d) ProcessBatch%02d(items []string, anyVal interface{}) (int, error) {\n"
                               svc (1+ i))
                       "total := 0\n"
                       "raw := `raw \"quoted\" string`\n"
                       "/* multi-line\n"
                       "comment block */\n"
                       "for _, item := range items {\n"
                       "if strings.TrimSpace(item) == \"\" {\n"
                       "continue\n"
                       "}\n"
                       "switch v := anyVal.(type) {\n"
                       "case string:\n"
                       "total += len(v) + len(raw)\n"
                       "case int:\n"
                       "total += v\n"
                       "default:\n"
                       "total++\n"
                       "}\n"
                       "}\n"
                       "if total < 0 {\n"
                       "return 0, fmt.Errorf(\"negative: %d\", total)\n"
                       "}\n"
                       "return total, nil\n"
                       "}\n\n")))
           (go-mode)
           (font-lock-ensure (point-min) (point-max))
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (indent-region (point-min) (point-max))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (setq go-imenu (xray-lang--flatten-imenu (imenu--make-index-alist t)))
           (goto-char (point-min))
           (re-search-forward "total \\+= len(v)" nil t)
           (setq go-indent-col (go-indentation-at-point))
           (go-beginning-of-defun)
           (setq go-fn-name (go--function-name t))
           (go-goto-function-name t)
           (go-goto-arguments t)
           (go-goto-return-values t)
           (font-lock-ensure (point-min) (point-max))
           (setq go-faces (xray-lang--face-counts (buffer-size)))
           (setq go-sha (secure-hash 'sha256 (current-buffer)))
           (setq go-snap (xray--buffer-snapshot (point-min) (min (point-max) 5000))))

         ;; Rust workflow
         (with-current-buffer rs-buf
           (insert "pub mod runtime;\n\n"
                   "macro_rules! define_metric {\n"
                   "($name:ident, $val:expr) => {\n"
                   "pub fn $name() -> usize { $val }\n"
                   "};\n"
                   "}\n\n")
           (dotimes (i 10)
             (insert (format "pub struct Node%02d<'a, T> where T: Clone + Send {\n" (1+ i))
                     "pub label: &'a str,\n"
                     "pub payload: Vec<T>,\n"
                     "}\n\n"
                     (format "pub enum State%02d {\n" (1+ i))
                     "Idle,\n"
                     "Active(usize),\n"
                     "}\n\n"
                     (format "pub trait Handler%02d {\n" (1+ i))
                     "fn handle(&self, input: usize) -> usize;\n"
                     "}\n\n"))
           (dotimes (i 20)
             (insert (format "pub fn step_%02d<'a, T>(ctx: &'a str, items: &[T]) -> Result<usize, &'static str>\n" (1+ i))
                     "where T: Clone + Send,\n"
                     "{\n"
                     "let acc = 0usize;\n"
                     "let banner = r#\"raw \"rust\" literal\"#;\n"
                     "for (idx, _item) in items.iter().enumerate() {\n"
                     "if idx % 2 == 0 {\n"
                     "println!(\"ctx={} banner={} idx={}\", ctx, banner, idx);\n"
                     "}\n"
                     "}\n"
                     "if acc > 1000 {\n"
                     "return Err(\"overflow\");\n"
                     "}\n"
                     "Ok(acc + ctx.len())\n"
                     "}\n\n"))
           (rust-mode)
           (font-lock-ensure (point-min) (point-max))
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (indent-region (point-min) (point-max))
           (goto-char (point-min))
           (dotimes (_ 5)
             (when (re-search-forward "\\_<let acc = 0usize" nil t)
               (beginning-of-line)
               (rust-toggle-mutability)
               (undo-boundary)
               (setq rs-mut-edits (1+ rs-mut-edits))))
           (goto-char (point-min))
           (dotimes (_ 3)
             (when (re-search-forward "Ok(\\(acc\\) \\+" nil t)
               (goto-char (match-beginning 1))
               (rust-dbg-wrap-or-unwrap)
               (undo-boundary)
               (setq rs-dbg-edits (1+ rs-dbg-edits))))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (setq rs-imenu (xray-lang--flatten-imenu (imenu--make-index-alist t)))
           (goto-char (point-min))
           (re-search-forward "println!" nil t)
           (setq rs-paren-lvl (rust-paren-level))
           (re-search-forward "rust" nil t)
           (setq rs-in-str (if (rust-in-str-or-cmnt) t :json-false))
           (rust-beginning-of-defun)
           (rust-end-of-defun)
           (font-lock-ensure (point-min) (point-max))
           (setq rs-faces (xray-lang--face-counts (buffer-size)))
           (setq rs-sha (secure-hash 'sha256 (current-buffer)))
           (setq rs-lines (count-lines (point-min) (point-max)))
           (setq rs-bytes (buffer-size)))

         (setcdr (assq 'contract go-snap)
                 (append (cdr (assq 'contract go-snap))
                         (list (cons 'go_summary
                                     (list (cons 'imenu_count (length go-imenu))
                                           (cons 'imenu_sample (cl-subseq go-imenu 0 (min 10 (length go-imenu))))
                                           (cons 'nav_function_name go-fn-name)
                                           (cons 'nested_indent_col go-indent-col)
                                           (cons 'face_counts go-faces)
                                           (cons 'sha256 go-sha)))
                               (cons 'rust_summary
                                     (list (cons 'buffer_size rs-bytes)
                                           (cons 'line_count rs-lines)
                                           (cons 'imenu_count (length rs-imenu))
                                           (cons 'imenu_sample (cl-subseq rs-imenu 0 (min 10 (length rs-imenu))))
                                           (cons 'nested_paren_level rs-paren-lvl)
                                           (cons 'raw_str_detected rs-in-str)
                                           (cons 'mutability_toggles rs-mut-edits)
                                           (cons 'dbg_wraps rs-dbg-edits)
                                           (cons 'face_counts rs-faces)
                                           (cons 'sha256 rs-sha))))))
         (append go-snap
                 (list (cons 'invariants
                             (list (cons 'syntax_table_used t)
                                   (cons 'syntax_propertize_used t)
                                   (cons 'text_properties_active t)
                                   (cons 'imenu_index_built t)
                                   (cons 'indentation_engine_used t)
                                   (cons 'undo_boundary_used t))))))
     (when (buffer-live-p go-buf) (kill-buffer go-buf))
     (when (buffer-live-p rs-buf) (kill-buffer rs-buf)))))

;; Step 5: Lua & Fennel — multiline string/comment syntax, indentation, block matching, docstrings & imenu
(xray-run-step
 "step_5_lua_and_fennel_modes_syntax_indent_imenu"
 (let ((lua-buf (generate-new-buffer "*xray-lua*"))
       (fnl-buf (generate-new-buffer "*xray-fennel*"))
       (lua-snap nil)
       (lua-imenu nil)
       (lua-faces nil)
       (lua-matched-pos nil)
       (lua-fn-at-pt nil)
       (lua-in-long-str nil)
       (lua-sha nil)
       (fnl-imenu nil)
       (fnl-faces nil)
       (fnl-doc-face nil)
       (fnl-str-face nil)
       (fnl-sexp-count 0)
       (fnl-sha nil)
       (fnl-lines 0)
       (fnl-bytes 0))
   (unwind-protect
       (progn
         ;; Lua workflow
         (with-current-buffer lua-buf
           (insert "local json = require(\"json\")\n"
                   "local util = require(\"util\")\n"
                   "local crypto = require(\"crypto\")\n"
                   "local store = require(\"store\")\n\n"
                   "--[[\n"
                   "Multi-line header comment for Lua runtime tests\n"
                   "]]\n\n"
                   "local banner = [[\n"
                   "multiline long bracket string\n"
                   "with nested [brackets]\n"
                   "]]\n\n"
                   "local escaped = [=[level 1 long string [[inner]] end]=]\n\n")
           (dotimes (i 20)
             (insert (format "local function eval_step_%02d(state, items)\n" (1+ i))
                     "local acc = {\n"
                     "count = 0,\n"
                     "tags = { \"alpha\", \"beta\" },\n"
                     "}\n"
                     "for idx, val in ipairs(items) do\n"
                     "if val > 10 then\n"
                     "acc.count = acc.count + val\n"
                     "elseif val == 0 then\n"
                     "acc.count = acc.count + 1\n"
                     "else\n"
                     "acc.count = acc.count - 1\n"
                     "end\n"
                     "end\n"
                     "local tries = 0\n"
                     "repeat\n"
                     "tries = tries + 1\n"
                     "until tries >= 3\n"
                     "return util.merge(state, acc), json.encode(acc)\n"
                     "end\n\n"))
           (lua-mode)
           (font-lock-ensure (point-min) (point-max))
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (indent-region (point-min) (point-max))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (setq lua-imenu (xray-lang--flatten-imenu (imenu--make-index-alist t)))
           (goto-char (point-min))
           (re-search-forward "long bracket string" nil t)
           (setq lua-in-long-str (if (lua-comment-or-string-p) t :json-false))
           (re-search-forward "util\\.merge" nil t)
           (backward-char 2)
           (setq lua-fn-at-pt (lua-funcname-at-point))
           (lua-beginning-of-proc)
           (re-search-forward "\\_<function\\_>" nil t)
           (goto-char (match-beginning 0))
           (setq lua-matched-pos (lua-goto-matching-block t))
           (lua-end-of-proc)
           (font-lock-ensure (point-min) (point-max))
           (setq lua-faces (xray-lang--face-counts (buffer-size)))
           (setq lua-sha (secure-hash 'sha256 (current-buffer)))
           (setq lua-snap (xray--buffer-snapshot (point-min) (min (point-max) 5000))))

         ;; Fennel workflow
         (with-current-buffer fnl-buf
           (insert "(local lume (require :lume))\n\n"
                   ";; Helper macro\n"
                   "(macro when-valid [pred body]\n"
                   "  \"Evaluate BODY only when PRED holds.\"\n"
                   "  `(when ,pred ,body))\n\n")
           (dotimes (i 16)
             (insert (format "(fn process-batch-%02d [items opts]\n" (1+ i))
                     "\"Process deterministic batch items and return summary.\"\n"
                     "(let [acc []\n"
                     "limit (or (. opts :limit) 100)]\n"
                     "(each [idx val (ipairs items)]\n"
                     "(when (and (> val 0) (<= idx limit))\n"
                     "(table.insert acc {:idx idx :val (* val 2)})))\n"
                     "acc))\n\n"))
           (insert "(λ reduce-events [state evt]\n"
                   "\"Reduce immutable state event.\"\n"
                   "(match evt\n"
                   "{:kind :add :n n} (+ state n)\n"
                   "{:kind :sub :n n} (- state n)\n"
                   "_ state))\n")
           (fennel-mode)
           (font-lock-ensure (point-min) (point-max))
           (add-hook 'after-change-functions #'xray--after-change-hook nil t)
           (indent-region (point-min) (point-max))
           (remove-hook 'after-change-functions #'xray--after-change-hook t)
           (setq fnl-imenu (xray-lang--flatten-imenu (imenu--make-index-alist t)))
           (font-lock-ensure (point-min) (point-max))
           (goto-char (point-min))
           (when (re-search-forward "Process deterministic batch" nil t)
             (let ((f (get-text-property (match-beginning 0) 'face)))
               (setq fnl-doc-face (if (symbolp f) (symbol-name f) (format "%S" f)))))
           (goto-char (point-min))
           (when (re-search-forward "Evaluate BODY" nil t)
             (let ((f (get-text-property (match-beginning 0) 'face)))
               (setq fnl-str-face (if (symbolp f) (symbol-name f) (format "%S" f)))))
           (goto-char (point-min))
           (forward-comment (point-max))
           (while (< (point) (point-max))
             (let ((prev (point)))
               (if (and (ignore-errors (forward-sexp 1) t)
                        (> (point) prev))
                   (progn
                     (setq fnl-sexp-count (1+ fnl-sexp-count))
                     (forward-comment (point-max)))
                 (goto-char (point-max)))))
           (setq fnl-faces (xray-lang--face-counts (buffer-size)))
           (setq fnl-sha (secure-hash 'sha256 (current-buffer)))
           (setq fnl-lines (count-lines (point-min) (point-max)))
           (setq fnl-bytes (buffer-size)))

         (setcdr (assq 'contract lua-snap)
                 (append (cdr (assq 'contract lua-snap))
                         (list (cons 'lua_summary
                                     (list (cons 'imenu_count (length lua-imenu))
                                           (cons 'imenu_sample (cl-subseq lua-imenu 0 (min 10 (length lua-imenu))))
                                           (cons 'matched_block_pos lua-matched-pos)
                                           (cons 'funcname_at_point lua-fn-at-pt)
                                           (cons 'multiline_string_detected lua-in-long-str)
                                           (cons 'face_counts lua-faces)
                                           (cons 'sha256 lua-sha)))
                               (cons 'fennel_summary
                                     (list (cons 'buffer_size fnl-bytes)
                                           (cons 'line_count fnl-lines)
                                           (cons 'imenu_count (length fnl-imenu))
                                           (cons 'imenu_sample (cl-subseq fnl-imenu 0 (min 10 (length fnl-imenu))))
                                           (cons 'docstring_face fnl-doc-face)
                                           (cons 'macro_docstring_face fnl-str-face)
                                           (cons 'top_level_sexps fnl-sexp-count)
                                           (cons 'face_counts fnl-faces)
                                           (cons 'sha256 fnl-sha))))))
         (append lua-snap
                 (list (cons 'invariants
                             (list (cons 'syntax_table_used t)
                                   (cons 'syntax_propertize_used t)
                                   (cons 'text_properties_active t)
                                   (cons 'imenu_index_built t)
                                   (cons 'indentation_engine_used t)
                                   (cons 'docstring_detection_used t))))))
     (when (buffer-live-p lua-buf) (kill-buffer lua-buf))
     (when (buffer-live-p fnl-buf) (kill-buffer fnl-buf)))))
;;; w3_06_lang_beancount_go_rust_lua.el ends here
