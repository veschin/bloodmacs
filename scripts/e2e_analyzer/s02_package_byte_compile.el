;;; s02_package_byte_compile.el --- Real S02: Package byte-compilation & execution -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_analyzer/probe.el") nil t)
(require 'cl-lib)

(defvar isotope-profile-p (equal (getenv "ISOTOPE_PROFILE") "1"))
(defvar isotope-out-dir (or (getenv "ISOTOPE_TMPDIR") "/tmp/isotope_s02"))
(make-directory isotope-out-dir t)

(let ((seq-src (expand-file-name "emacs/lisp/emacs-lisp/seq.el"))
      (cc-src (expand-file-name "emacs/lisp/progmodes/cc-mode.el"))
      (seq-copy (expand-file-name "seq.el" isotope-out-dir))
      (cc-copy (expand-file-name "cc-mode.el" isotope-out-dir))
      (seq-elc (expand-file-name "seq.elc" isotope-out-dir))
      (cc-elc (expand-file-name "cc-mode.elc" isotope-out-dir)))
  (copy-file seq-src seq-copy t)
  (copy-file cc-src cc-copy t)

  ;; Step 1: Load bytecomp compiler subsystem
  (isotope-run-step
   "step_1_load_bytecomp" isotope-profile-p
   (require 'bytecomp)
   (list
    (cons 'contract (list (cons 'bytecomp_loaded (if (featurep 'bytecomp) t :json-false))
                          (cons 'byte_compile_file_bound (if (fboundp 'byte-compile-file) t :json-false))))
    (cons 'data_shape (list (cons 'source_files_prepared 2)))
    (cons 'invariants (list (cons 'macroexpansion_used t)
                            (cons 'dynamic_vars_bound t)))))

  ;; Step 2: Byte-compile real seq.el
  (isotope-run-step
   "step_2_compile_seq_el" isotope-profile-p
   (let ((byte-compile-warnings nil)
         (inhibit-message t))
     (byte-compile-file seq-copy))
   (let* ((exists (file-exists-p seq-elc))
          (sz (if exists (file-attribute-size (file-attributes seq-elc)) -1)))
     (list
      (cons 'contract (list (cons 'elc_produced (if exists t :json-false))
                            (cons 'elc_bytes_nonzero (if (> sz 5000) t :json-false))))
      (cons 'data_shape (list (cons 'source_bytes (file-attribute-size (file-attributes seq-copy)))
                              (cons 'elc_bytes sz)))
      (cons 'invariants (list (cons 'macroexpansion_used t)
                              (cons 'lexical_binding_used t)
                              (cons 'disk_io_write t))))))

  ;; Step 3: Byte-compile real cc-mode.el (132 KiB heavy macros)
  (isotope-run-step
   "step_3_compile_cc_mode_el" isotope-profile-p
   (let ((byte-compile-warnings nil)
         (inhibit-message t))
     (byte-compile-file cc-copy))
   (let* ((exists (file-exists-p cc-elc))
          (sz (if exists (file-attribute-size (file-attributes cc-elc)) -1)))
     (list
      (cons 'contract (list (cons 'elc_produced (if exists t :json-false))
                            (cons 'elc_bytes_nonzero (if (> sz 20000) t :json-false))))
      (cons 'data_shape (list (cons 'source_bytes (file-attribute-size (file-attributes cc-copy)))
                              (cons 'elc_bytes sz)))
      (cons 'invariants (list (cons 'macroexpansion_used t)
                              (cons 'dynamic_vars_bound t)
                              (cons 'disk_io_write t))))))

  ;; Step 4: Load compiled seq.elc and run real public API checks
  (isotope-run-step
   "step_4_load_and_exec_elc" isotope-profile-p
   (load seq-elc nil t t)
   (let* ((part (seq-partition '(1 2 3 4 5 6 7) 3))
          (grp (seq-group-by (lambda (x) (mod x 3)) '(1 2 3 4 5 6 7 8 9)))
          (flat (seq-mapcat (lambda (x) (list x (* x x))) '(1 2 3 4 5))))
     (list
      (cons 'contract (list (cons 'seq_partition (format "%S" part))
                            (cons 'seq_group_by (format "%S" grp))
                            (cons 'seq_mapcat (format "%S" flat))
                            (cons 'seq_partition_compiled (if (byte-code-function-p (symbol-function 'seq-partition)) t :json-false))))
      (cons 'data_shape (list (cons 'loaded_elc_bytes (file-attribute-size (file-attributes seq-elc)))))
      (cons 'invariants (list (cons 'bytecode_vm_used t)
                              (cons 'closures_used t)))))))
;;; s02_package_byte_compile.el ends here
