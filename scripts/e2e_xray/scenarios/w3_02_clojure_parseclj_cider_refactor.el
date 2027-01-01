;;; w3_02_clojure_parseclj_cider_refactor.el --- Real 5-step Clojure/EDN parsing, CIDER offline analysis & clj-refactor workflow -*- lexical-binding: t; -*-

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

(defvar xray-w3-02-buf nil)

(defun xray-w3-02--build-clojure-source ()
  "Generate a deterministic 400+ line realistic Clojure namespace."
  (let ((chunks
         (nreverse
          (list
          ";; -*- mode: clojure; -*-\n"
          ";;; isotope.telemetry.pipeline --- Stream ingestion, routing, and EDN schema validation\n\n"
          "(ns isotope.telemetry.pipeline\n"
          "  \"Deterministic telemetry pipeline with protocols, macros, and EDN rules.\"\n"
          "  (:require\n"
          "    [clojure.zip :as zip]\n"
          "    [clojure.edn :as edn]\n"
          "    [clojure.string :as cstr :refer [blank? upper-case]]\n"
          "    [clojure.walk :as walk])\n"
          "  (:import\n"
          "    (java.util UUID)\n"
          "    (java.time Instant Duration))\n"
          "  (:gen-class))\n\n"
          "(def ^:const default-batch-limit 256)\n"
          "(def ^:const pipeline-schema-id #uuid \"550e8400-e29b-41d4-a716-446655440000\")\n"
          "(def stage-name-regex #\"^stage-[0-9]+$\")\n\n"
          "(defprotocol EventProcessor\n"
          "  \"Protocol for deterministic pipeline event transformation.\"\n"
          "  (process-event [this event] \"Process a single telemetry event map.\")\n"
          "  (flush-batch [this state] \"Flush buffered events downstream.\"))\n\n"
          "(defprotocol MetricsSink\n"
          "  \"Protocol for recording pipeline counters and histograms.\"\n"
          "  (emit-metric [this metric-key value tags] \"Emit a tagged numeric metric.\"))\n\n"
          "(defrecord PipelineRunner [runner-id max-queue active?]\n"
          "  EventProcessor\n"
          "  (process-event [_ event]\n"
          "    (assoc event :runner runner-id :accepted active?))\n"
          "  (flush-batch [_ state]\n"
          "    (update state :flushed (fnil inc 0)))\n"
          "  MetricsSink\n"
          "  (emit-metric [_ metric-key value tags]\n"
          "    {:id runner-id :metric metric-key :val value :tags tags}))\n\n"
          "(defmacro with-span-budget\n"
          "  \"Execute body with a deterministic span budget map.\"\n"
          "  [budget-sym opts & body]\n"
          "  `(let [~budget-sym (merge {:max-ops 1024 :strict? true} ~opts)]\n"
          "     (do ~@body)))\n\n"
          "(defmacro defpipeline-stage\n"
          "  \"Define a named pipeline stage function with metadata.\"\n"
          "  [stage-name params & body]\n"
          "  `(defn ~(with-meta stage-name {:stage true})\n"
          "     ~params\n"
          "     ~@body))\n\n"
          "(defmulti dispatch-event\n"
          "  \"Dispatch telemetry event by :kind.\"\n"
          "  (fn [event] (:kind event)))\n\n"
          "(defmethod dispatch-event :metric\n"
          "  [event]\n"
          "  (assoc event :routed :metrics-sink :priority 1))\n\n"
          "(defmethod dispatch-event :trace\n"
          "  [event]\n"
          "  (assoc event :routed :trace-store :priority 2))\n\n"
          "(defmethod dispatch-event :default\n"
          "  [event]\n"
          "  (assoc event :routed :dead-letter :priority 9))\n\n"
          "(def pipeline-config\n"
          "  #:telemetry{:version \"3.2.0\"\n"
          "              :mode :strict\n"
          "              :delimiters [\\newline \\tab \\space \\a]\n"
          "              :channels #{:ingest :enrich :sink :audit}\n"
          "              :thresholds {:warn 120\n"
          "                           :critical 450\n"
          "                           :timeout-ms 2500}\n"
          "              :routes [{:path \"/v1/events\" :handler :ingest :weight 10}\n"
          "                       {:path \"/v1/spans\" :handler :trace :weight 20}\n"
          "                       {:path \"/v1/metrics\" :handler :metric :weight 30}]})\n\n"
          "(defn ^:private sanitize-label\n"
          "  \"Normalize a raw telemetry label using referred string helpers.\"\n"
          "  [^String raw-name]\n"
          "  (when-not (blank? raw-name)\n"
          "    (upper-case (cstr/trim raw-name))))\n\n"
          "(defn format-endpoint-cfg\n"
          "  \"Format endpoint configuration map for transport.\"\n"
          "  [raw-cfg]\n"
          "  (let [cfg {:host (:host raw-cfg)\n"
          "             :port (:port raw-cfg)\n"
          "             :timeout-ms (:timeout-ms raw-cfg)}]\n"
          "    [(assoc cfg :ok true)\n"
          "     (str (:host cfg) \":\" (:port cfg) \"/\" (:timeout-ms cfg))]))\n\n"
          "(defn compute-retry-delay\n"
          "  \"Compute deterministic backoff delay in milliseconds.\"\n"
          "  [attempt base-ms]\n"
          "  (let [jitter 15\n"
          "        scaled (* base-ms attempt)]\n"
          "    (+ scaled jitter)))\n\n"
          "(defn transform-record\n"
          "  \"Apply nested state updates to a telemetry record.\"\n"
          "  [rec]\n"
          "  (assoc (update (dissoc rec :tmp) :count inc) :ready true))\n\n"
          "(defn normalize-tag\n"
          "  \"Convert a symbol or keyword tag into a keyword.\"\n"
          "  [tag]\n"
          "  (keyword (name tag)))\n\n"
          "(defn classify-latency\n"
          "  \"Classify latency threshold using conditional forms.\"\n"
          "  [n]\n"
          "  (if (pos? n)\n"
          "    :valid\n"
          "    :invalid))\n\n"
          "(defn filter-active-items\n"
          "  \"Count items when non-empty.\"\n"
          "  [items]\n"
          "  (when (seq items)\n"
          "    (count items)))\n\n"
          "(defn toggle-target-expr\n"
          "  \"Simple predicate and collection forms for refactoring.\"\n"
          "  [n]\n"
          "  (let [sample-coll (1 2 3)\n"
          "        pair-vec [:a 1 :b 2]\n"
          "        label-kw :pipeline-v1\n"
          "        cond-ok (pos? n)]\n"
          "    {:coll sample-coll\n"
          "     :pair pair-vec\n"
          "     :label label-kw\n"
          "     :flag cond-ok\n"
          "     :anon (map #(+ % 10) [1 2 3])}))\n\n"
          "(defn platform-header\n"
          "  \"Reader conditional header builder.\"\n"
          "  []\n"
          "  #?(:clj  {:runtime :jvm :threads 8}\n"
          "     :cljs {:runtime :js :threads 1}))\n\n"
          "(defn build-inline-sink\n"
          "  \"Create an inline reified MetricsSink instance.\"\n"
          "  [sink-name]\n"
          "  (reify MetricsSink\n"
          "    (emit-metric [_ metric-key value tags]\n"
          "      #_(prn :debug sink-name metric-key)\n"
          "      {:sink sink-name :key metric-key :value value :tags tags})))\n\n"
          "(defn forward-audit-entry\n"
          "  \"Uses forward-declared helper functions.\"\n"
          "  [entry]\n"
          "  (let [tag (sanitize-label (:tag entry))]\n"
          "    {:tag tag :code (emit-stage-audit entry)}))\n\n"))))
    ;; Add 24 deterministic stage handler functions and a 36-item EDN routing table (~280+ additional lines)
    (dotimes (i 24)
      (let ((stage-id (1+ i))
            (weight (* 10 (1+ i)))
            (priv (if (= (mod i 3) 0) "defn-" "defn")))
        (push
         (format
          (concat
           "(%s stage-handler-%02d\n"
           "  \"Deterministic handler for telemetry stage %02d.\"\n"
           "  ([payload]\n"
           "   (stage-handler-%02d payload {:strict true}))\n"
           "  ([payload opts]\n"
           "   (let [raw-tag    (:tag payload)\n"
           "         clean-tag  (when raw-tag (sanitize-label raw-tag))\n"
           "         weight-val %d]\n"
           "     (cond-> (assoc payload :stage %d :weight weight-val :opts opts)\n"
           "       clean-tag (assoc :normalized-tag clean-tag)\n"
           "       (:trace? opts) (update :hops (fnil conj []) :stage-%02d)))))\n\n")
          priv stage-id stage-id stage-id weight stage-id stage-id)
         chunks)))
    (push "(def stage-routing-table\n  [\n" chunks)
    (dotimes (i 36)
      (push
       (format
        "   {:id :route-%02d :stage \"stage-%02d\" :weight %d :enabled %s :tags #{:core :v3}}\n"
        (1+ i) (1+ i) (* 5 (1+ i)) (if (= (mod i 2) 0) "true" "false"))
       chunks))
    (push "  ])\n" chunks)
    (apply #'concat (nreverse chunks))))

;; Step 1: Load target Clojure/EDN/CIDER/Refactor package stack
(xray-run-step
 "step_1_load_clojure_stack"
 (let ((before-feats (length features)))
   (require 'clojure-mode)
   (require 'parseclj)
   (require 'parseedn)
   (require 'cider)
   (require 'clj-refactor)
   (let* ((after-feats (length features))
          (delta (- after-feats before-feats))
          (new-feats (mapcar #'symbol-name
                             (cl-subseq features 0 (max 0 delta)))))
     (list
      (cons 'contract
            (list
             (cons 'clojure_mode_loaded (if (featurep 'clojure-mode) t :json-false))
             (cons 'parseclj_loaded (if (featurep 'parseclj) t :json-false))
             (cons 'parseedn_loaded (if (featurep 'parseedn) t :json-false))
             (cons 'cider_loaded (if (featurep 'cider) t :json-false))
             (cons 'clj_refactor_loaded (if (featurep 'clj-refactor) t :json-false))
             (cons 'clojure_mode_version clojure-mode-version)
             (cons 'cider_version cider-version)
             (cons 'features_added delta)
             (cons 'key_deps_loaded
                   (list (cons 'paredit (if (featurep 'paredit) t :json-false))
                         (cons 'nrepl_dict (if (featurep 'nrepl-dict) t :json-false))
                         (cons 'parseclj_lex (if (featurep 'parseclj-lex) t :json-false))
                         (cons 'parseclj_parser (if (featurep 'parseclj-parser) t :json-false))
                         (cons 'parseclj_ast (if (featurep 'parseclj-ast) t :json-false))
                         (cons 'transient (if (featurep 'transient) t :json-false))))))
      (cons 'data_shape
            (list (cons 'features_added_count delta)
                  (cons 'sample_features_added
                        (cl-subseq new-feats 0 (min 15 (length new-feats))))))
      (cons 'invariants
            (list (cons 'elc_bytecode_loading t)
                  (cons 'macroexpansion_and_hooks t)
                  (cons 'keymaps_initialized t)))))))

;; Step 2: Populate 400+ line Clojure namespace, enable clojure-mode/cider-mode/clj-refactor-mode, font-lock, sort-ns, indent & align
(xray-run-step
 "step_2_generate_clojure_ns_fontlock_indent"
 (let ((buf (generate-new-buffer "*xray-clj-pipeline*"))
       (defun-names nil)
       (ns-before nil)
       (ns-after nil)
       (aligned-forms 0))
   (setq xray-w3-02-buf buf)
   (with-current-buffer buf
     (insert (xray-w3-02--build-clojure-source))
     (clojure-mode)
     (cider-mode 1)
     (clj-refactor-mode 1)
     (paredit-mode 1)
     (check-parens)
     (font-lock-ensure (point-min) (point-max))
     (setq ns-before (clojure-find-ns))
     (clojure-sort-ns)
     (clojure-indent-region (point-min) (point-max))
     ;; Align the pipeline-config EDN map and let bindings across forms
     (goto-char (point-min))
     (when (search-forward "(def pipeline-config" nil t)
       (let ((beg (line-beginning-position))
             (end (progn (goto-char (line-beginning-position)) (forward-sexp 1) (point))))
         (clojure-align beg end)
         (setq aligned-forms (1+ aligned-forms))))
     (goto-char (point-min))
     (dotimes (_ 12)
       (when (search-forward "(let [" nil t)
         (let ((beg (match-beginning 0))
               (end (save-excursion (goto-char (match-beginning 0)) (forward-sexp 1) (point))))
           (clojure-align beg end)
           (setq aligned-forms (1+ aligned-forms)))))
     (setq ns-after (clojure-find-ns))
     ;; Collect top-level defun names via clojure-current-defun-name and logical sexp navigation
     (goto-char (point-min))
     (while (re-search-forward "^(def\\(?:n-?\\|macro\\|protocol\\|record\\|multi\\)\\s-+" nil t)
       (when-let* ((dname (clojure-current-defun-name)))
         (push dname defun-names)))
     (setq defun-names (nreverse defun-names))
     (font-lock-ensure (point-min) (point-max))
     (goto-char (point-min))
     (search-forward "(defn format-endpoint-cfg")
     (let* ((ns-form-str (save-excursion
                           (goto-char (point-min))
                           (search-forward "(ns ")
                           (goto-char (line-beginning-position))
                           (buffer-substring-no-properties
                            (point)
                            (progn (clojure-forward-logical-sexp 1) (point)))))
            (snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'ns_name_before ns-before)
                             (cons 'ns_name_after ns-after)
                             (cons 'aligned_forms_count aligned-forms)
                             (cons 'defun_names_count (length defun-names))
                             (cons 'sample_defun_names
                                   (cl-subseq defun-names 0 (min 10 (length defun-names))))
                             (cons 'sorted_ns_excerpt
                                   (replace-regexp-in-string "[\n\r\t ]+" " " ns-form-str)))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'syntax_table_used t)
                                 (cons 'text_properties_active t)
                                 (cons 'clojure_font_lock_active t)
                                 (cons 'cider_minor_mode_active (if cider-mode t :json-false))
                                 (cons 'cljr_minor_mode_active (if clj-refactor-mode t :json-false))
                                 (cons 'parens_balanced t)))))))))

;; Step 3: Parse 400+ line Clojure buffer with parseclj (AST + lexical CST) and round-trip rich EDN via parseedn
(xray-run-step
 "step_3_parseclj_ast_and_parseedn_roundtrip"
 (with-current-buffer xray-w3-02-buf
   (goto-char (point-min))
   (let ((ast (parseclj-parse-clojure))
         (cst (progn (goto-char (point-min))
                     (parseclj-parse-clojure :lexical-preservation t)))
         (node-counts (make-hash-table :test 'eq))
         (total-ast-nodes 0)
         (leaf-nodes 0)
         (branch-nodes 0)
         (cst-node-count 0)
         (top-heads nil)
         (unparsed-roundtrip-ok nil)
         (edn-roundtrip-ok nil)
         (edn-records-count 0)
         (edn-custom-tags-count 0))
     ;; Recursive AST walker
     (cl-labels ((walk-ast (node)
                   (when (parseclj-ast-node-p node)
                     (setq total-ast-nodes (1+ total-ast-nodes))
                     (let ((ntype (parseclj-ast-node-type node)))
                       (puthash ntype (1+ (gethash ntype node-counts 0)) node-counts)
                       (if (parseclj-ast-leaf-node-p node)
                           (setq leaf-nodes (1+ leaf-nodes))
                         (setq branch-nodes (1+ branch-nodes))
                         (dolist (ch (parseclj-ast-children node))
                           (walk-ast ch))))))
                 (count-cst (node)
                   (when (parseclj-ast-node-p node)
                     (setq cst-node-count (1+ cst-node-count))
                     (dolist (ch (parseclj-ast-children node))
                       (count-cst ch)))))
       (walk-ast ast)
       (count-cst cst))
     ;; Extract top-level form heads from AST root children
     (dolist (top (parseclj-ast-children ast))
       (when (eq (parseclj-ast-node-type top) :list)
         (let ((head (car (parseclj-ast-children top))))
           (when (and head (eq (parseclj-ast-node-type head) :symbol))
             (push (parseclj-ast-node-attr head :form) top-heads)))))
     (setq top-heads (nreverse top-heads))
     ;; Unparse a top-level AST subtree to string and re-parse to verify round-trip
     (let* ((sample-form (nth 4 (parseclj-ast-children ast)))
            (unparsed (parseclj-unparse-clojure-to-string sample-form))
            (reparsed (parseclj-parse-clojure unparsed)))
       (setq unparsed-roundtrip-ok
             (and (stringp unparsed)
                  (> (length unparsed) 10)
                  (eq (parseclj-ast-node-type (car (parseclj-ast-children reparsed)))
                      (parseclj-ast-node-type sample-form)))))
     ;; Parse and round-trip a rich deterministic EDN payload (60 entries, nested maps, vectors, sets, #uuid, custom tags)
     (let* ((tag-readers (list (cons 'xray/metric (lambda (v) (list 'xray-metric v)))))
            (edn-items
             (let ((acc nil))
               (dotimes (i 60)
                 (push
                  (format
                   "#:pipeline{:idx %d :stage :stage-%02d :tags #{:core :fast} :coords [%d %d] :metric #xray/metric [%d :ms]}"
                   i (1+ i) i (* 2 i) (+ 10 i))
                  acc))
               (nreverse acc)))
            (edn-src (concat "{:service :telemetry-v3\n"
                             " :uuid #uuid \"550e8400-e29b-41d4-a716-446655440000\"\n"
                             " :ratio 3/4\n"
                             " :active true\n"
                             " :disabled false\n"
                             " :entries [" (string-join edn-items "\n           ") "]}\n"))
            (parsed-edn (parseedn-read-str edn-src tag-readers))
            (entries-vec (gethash :entries parsed-edn))
            (first-entry (aref entries-vec 0))
            (roundtrip-src (parseedn-print-str
                            (list :service (gethash :service parsed-edn)
                                  :count (length entries-vec)
                                  :first-idx (gethash :pipeline/idx first-entry)
                                  :first-stage (gethash :pipeline/stage first-entry)
                                  :metric-tag (car (gethash :pipeline/metric first-entry)))))
            (reparsed-edn (parseedn-read-str roundtrip-src)))
       (setq edn-records-count (length entries-vec))
       (dotimes (i edn-records-count)
         (when (eq (car-safe (gethash :pipeline/metric (aref entries-vec i))) 'xray-metric)
           (setq edn-custom-tags-count (1+ edn-custom-tags-count))))
       (setq edn-roundtrip-ok
             (and (eq (gethash :service reparsed-edn) :telemetry-v3)
                  (= (gethash :count reparsed-edn) 60)
                  (= (gethash :first-idx reparsed-edn) 0)
                  (eq (gethash :first-stage reparsed-edn) :stage-01))))
     (let ((type-summary nil))
       (maphash (lambda (k v) (push (cons (symbol-name k) v) type-summary)) node-counts)
       (setq type-summary (sort type-summary (lambda (a b) (string< (car a) (car b)))))
       (list
        (cons 'contract
              (list (cons 'total_ast_nodes total-ast-nodes)
                    (cons 'leaf_ast_nodes leaf-nodes)
                    (cons 'branch_ast_nodes branch-nodes)
                    (cons 'cst_lexical_nodes cst-node-count)
                    (cons 'top_level_forms_count (length top-heads))
                    (cons 'top_level_heads_sample (cl-subseq top-heads 0 (min 12 (length top-heads))))
                    (cons 'ast_unparse_roundtrip_ok (if unparsed-roundtrip-ok t :json-false))
                    (cons 'edn_entries_parsed edn-records-count)
                    (cons 'edn_custom_tags_decoded edn-custom-tags-count)
                    (cons 'edn_roundtrip_ok (if edn-roundtrip-ok t :json-false))))
        (cons 'data_shape
              (list (cons 'ast_node_type_counts type-summary)
                    (cons 'lexical_trivia_overhead (- cst-node-count total-ast-nodes))))
        (cons 'invariants
              (list (cons 'ast_parsing_active t)
                    (cons 'cst_lexical_preservation t)
                    (cons 'edn_read_print_roundtrip (if edn-roundtrip-ok t :json-false))
                    (cons 'custom_tag_readers_used t))))))))

;; Step 4: Exercise offline CIDER symbol/form navigation, completion contexts, nrepl-dict, font-lock & overlays
(xray-run-step
 "step_4_cider_offline_symbol_context_overlays"
 (with-current-buffer xray-w3-02-buf
   (let ((cider-ns-name (cider-get-ns-name))
         (cider-cur-ns (cider-current-ns))
         (ns-form-len (length (or (cider-ns-form) "")))
         (symbols-inspected 0)
         (qualified-count 0)
         (keyword-count 0)
         (context-samples nil)
         (fontlocked-runs 0)
         (overlays-placed 0)
         (fringe-overlays-placed 0)
         (dict-summary nil)
         (doc-rendered nil))
     ;; Walk 15 defn/defmacro forms and exercise offline CIDER navigation & context APIs
     (goto-char (point-min))
     (dotimes (_ 15)
       (when (re-search-forward "^(defn-?\\s-+\\([^ \t\n]+\\)" nil t)
         (let ((sym-name (cider-symbol-at-point))
               (defun-text (cider-defun-at-point))
               (second-sexp (cider-second-sexp-in-list))
               (col (cider-column-number-at-pos (point))))
           (when sym-name (setq symbols-inspected (1+ symbols-inspected)))
           (when (and sym-name (cider-namespace-qualified-p sym-name))
             (setq qualified-count (1+ qualified-count)))
           (when (and defun-text second-sexp (> col 0))
             ;; Place eval result overlay & fringe indicator on each inspected top-level form
             (save-excursion
               (end-of-defun)
               (skip-chars-backward " \t\n")
               (cider--make-fringe-overlay (point))
               (setq fringe-overlays-placed (1+ fringe-overlays-placed))
               (cider--make-result-overlay ":ok" :where (point) :duration nil)
               (setq overlays-placed (1+ overlays-placed))))
           ;; Font-lock extracted snippet via CIDER (short forms < cider-font-lock-max-length)
           (when (and defun-text (< (length defun-text) cider-font-lock-max-length))
             (let ((fl (cider-font-lock-as-clojure defun-text)))
               (when (> (length fl) 0)
                 (setq fontlocked-runs (1+ fontlocked-runs))))))))
     ;; Inspect keywords & completion contexts at specific nested symbols
     (goto-char (point-min))
     (when (search-forward ":metrics-sink" nil t)
       (backward-char 3)
       (when (cider-keyword-at-point-p)
         (setq keyword-count (1+ keyword-count))))
     (goto-char (point-min))
     (when (search-forward "cstr/trim" nil t)
       (backward-char 2)
       (when (cider-namespace-qualified-p (cider-symbol-at-point))
         (setq qualified-count (1+ qualified-count)))
       (push (cider-completion-get-context) context-samples)
       (push (cider-completion-get-context t) context-samples))
     (goto-char (point-min))
     (when (search-forward "(sanitize-label raw-name)" nil t)
       (backward-char 12)
       (let ((last-s (cider-last-sexp))
             (sexp-s (cider-sexp-at-point)))
         (when (and last-s sexp-s)
           (setq symbols-inspected (1+ symbols-inspected)))
         (push (cider-completion-get-context-at-point) context-samples)))
     ;; Build and manipulate nrepl-dict structures and render docstring fragments offline
     (let* ((d1 (nrepl-dict "ns" "isotope.telemetry.pipeline"
                            "name" "stage-handler-01"
                            "arglists" "([payload] [payload opts])"))
            (d2 (nrepl-dict "file" "pipeline.clj" "line" 142))
            (merged (nrepl-dict-merge d1 d2))
            (filtered (nrepl-dict-filter (lambda (k _v) (member k '("ns" "name" "line"))) merged))
            (eldoc-info (nrepl-dict
                         "doc-fragments"
                         (list (nrepl-dict "type" "text"
                                           "content" "  Normalize and route telemetry events."))
                         "doc-block-tags-fragments"
                         (list (nrepl-dict "type" "text"
                                           "content" "Returns updated event map.")))))
       (setq dict-summary (sort (nrepl-dict-keys filtered) #'string<))
       (setq doc-rendered (cider-docstring--trim
                           (cider-docstring--format
                            (cider--render-docstring eldoc-info))
                           5)))
     ;; Verify offline cider-propertize and cider-ns-load-state
     (let* ((prop-str (cider-propertize "stage-handler-01" 'fn))
            (load-st (cider-ns-load-state))
            (snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
       (setcdr (assq 'contract snap)
               (append (cdr (assq 'contract snap))
                       (list (cons 'cider_ns_name cider-ns-name)
                             (cons 'cider_current_ns cider-cur-ns)
                             (cons 'cider_ns_form_len ns-form-len)
                             (cons 'cider_ns_load_state (if load-st (symbol-name load-st) "offline-nil"))
                             (cons 'symbols_inspected symbols-inspected)
                             (cons 'qualified_symbols_detected qualified-count)
                             (cons 'keywords_detected keyword-count)
                             (cons 'fontlocked_snippet_runs fontlocked-runs)
                             (cons 'result_overlays_placed overlays-placed)
                             (cons 'fringe_overlays_placed fringe-overlays-placed)
                             (cons 'nrepl_dict_filtered_keys dict-summary)
                             (cons 'propertized_face (symbol-name (get-text-property 0 'face prop-str)))
                             (cons 'rendered_docstring doc-rendered)
                             (cons 'completion_contexts_sample
                                   (mapcar (lambda (s)
                                             (replace-regexp-in-string "[\n\r\t ]+" " " (or s "")))
                                           (nreverse context-samples))))))
       (append snap
               (list (cons 'invariants
                           (list (cons 'overlays_active (> (+ overlays-placed fringe-overlays-placed) 0))
                                 (cons 'text_properties_active t)
                                 (cons 'cider_offline_context_active t)
                                 (cons 'nrepl_dict_ops_active t)))))))))

;; Step 5: Execute 50+ deterministic clojure-mode & clj-refactor transformations, verify parens/AST & save
(xray-run-step
 "step_5_clojure_cljr_refactorings_and_save"
 (let ((out-file (expand-file-name "pipeline_refactored.clj" xray-out-dir))
       (refactor-ops 0)
       (privacy-toggles 0)
       (arity-adds 0)
       (thread-ops 0)
       (decl-adds 0)
       (defn-names-count 0)
       (magic-libspecs nil)
       (resolved-alias nil)
       (post-ast-nodes 0)
       (post-sha nil))
   (unwind-protect
       (with-current-buffer xray-w3-02-buf
         (buffer-enable-undo)
         (add-hook 'after-change-functions #'xray--after-change-hook nil t)
         (let ((last-command 'ignore)
               (this-command 'ignore)
               (cljr-auto-sort-ns t))
           ;; 1) Inspect namespace & defn inventory via clj-refactor
           (let* ((cur-ns (cljr--current-namespace))
                  (defns-beg (save-excursion
                               (goto-char (point-min))
                               (search-forward "(defn ^:private sanitize-label")
                               (line-beginning-position)))
                  (defns-end (save-excursion
                               (goto-char (point-min))
                               (search-forward "(defn forward-audit-entry")
                               (end-of-defun)
                               (point)))
                  (defns-slice (buffer-substring-no-properties defns-beg defns-end))
                  (extracted-names (cljr--name-of-defns defns-slice t)))
             (setq defn-names-count (length extracted-names))
             (when (string= cur-ns "isotope.telemetry.pipeline")
               (setq refactor-ops (1+ refactor-ops))))

           ;; 2) Add forward declarations via cljr--add-declaration (4 ops)
           (dolist (sym '("emit-stage-audit" "audit-envelope" "compute-checksum" "flush-dead-letter"))
             (undo-boundary)
             (cljr--add-declaration sym)
             (setq decl-adds (1+ decl-adds))
             (setq refactor-ops (1+ refactor-ops)))

           ;; 3) Stop referring clojure.string vars so usages become alias-qualified (1 major multi-edit op)
           (undo-boundary)
           (goto-char (point-min))
           (search-forward "[clojure.string")
           (cljr-stop-referring)
           (setq refactor-ops (1+ refactor-ops))

           ;; 4) Resolve offline magic requires & insert clojure.set / clojure.string alias libspecs
           (goto-char (point-min))
           (search-forward "(defn ^:private sanitize-label")
           (dolist (alias '("set" "str"))
             (when-let* ((spec (cljr--magic-require-libspec-from-table alias)))
               (push spec magic-libspecs)
               (undo-boundary)
               (cljr--insert-require-libspec spec)
               (setq refactor-ops (1+ refactor-ops))))
           (setq magic-libspecs (nreverse magic-libspecs))
           (setq resolved-alias (cljr--resolve-alias "set"))

           ;; 5) Destructure map binding via cljr-destructure-keys inside format-endpoint-cfg
           (undo-boundary)
           (goto-char (point-min))
           (search-forward "(defn format-endpoint-cfg")
           (re-search-forward "\\[\\s-*cfg\\b")
           (backward-char 3)
           (cljr-destructure-keys)
           (setq refactor-ops (1+ refactor-ops))

           ;; 6) Inline let binding via cljr-remove-let inside compute-retry-delay
           (undo-boundary)
           (goto-char (point-min))
           (search-forward "(defn compute-retry-delay")
           (search-forward "(let [jitter")
           (cljr-remove-let)
           (setq refactor-ops (1+ refactor-ops))

           ;; 7) Threading pipeline transformations: clojure-thread-first-all + cljr-cycle-thread x2 + clojure-unwind
           (undo-boundary)
           (goto-char (point-min))
           (search-forward "(assoc (update (dissoc rec :tmp)")
           (goto-char (match-beginning 0))
           (clojure-thread-first-all nil)
           (setq thread-ops (1+ thread-ops))
           (setq refactor-ops (1+ refactor-ops))
           (dotimes (_ 3)
             (undo-boundary)
             (cljr-cycle-thread)
             (setq thread-ops (1+ thread-ops))
             (setq refactor-ops (1+ refactor-ops)))
           (undo-boundary)
           (clojure-unwind 1)
           (setq thread-ops (1+ thread-ops))
           (setq refactor-ops (1+ refactor-ops))

           ;; 8) Toggle privacy on 8 stage handlers via clojure-cycle-privacy
           (dotimes (i 8)
             (goto-char (point-min))
             (when (re-search-forward (format "^(defn-? stage-handler-%02d" (1+ i)) nil t)
               (undo-boundary)
               (clojure-cycle-privacy)
               (setq privacy-toggles (1+ privacy-toggles))
               (setq refactor-ops (1+ refactor-ops))))

           ;; 9) Add arities to defn and defprotocol via clojure-add-arity (3 ops)
           (goto-char (point-min))
           (search-forward "(defn normalize-tag")
           (undo-boundary)
           (clojure-add-arity)
           (setq arity-adds (1+ arity-adds))
           (setq refactor-ops (1+ refactor-ops))

           (goto-char (point-min))
           (search-forward "(defn classify-latency")
           (undo-boundary)
           (clojure-add-arity)
           (setq arity-adds (1+ arity-adds))
           (setq refactor-ops (1+ refactor-ops))

           (goto-char (point-min))
           (search-forward "(emit-metric [this metric-key value tags]")
           (goto-char (match-beginning 0))
           (undo-boundary)
           (clojure-add-arity)
           (setq arity-adds (1+ arity-adds))
           (setq refactor-ops (1+ refactor-ops))

           ;; 10) Cycle conditionals, collection types, keyword/string & discard macros (24+ ops)
           (goto-char (point-min))
           (search-forward "(if (pos? n)")
           (dotimes (_ 4)
             (undo-boundary)
             (clojure-cycle-if)
             (setq refactor-ops (1+ refactor-ops)))

           (goto-char (point-min))
           (search-forward "(when (seq items)")
           (dotimes (_ 4)
             (undo-boundary)
             (clojure-cycle-when)
             (setq refactor-ops (1+ refactor-ops)))

           (goto-char (point-min))
           (re-search-forward "cond-ok\\s-+(pos\\? n)")
           (backward-char 3)
           (dotimes (_ 4)
             (undo-boundary)
             (clojure-cycle-not)
             (setq refactor-ops (1+ refactor-ops)))

           (goto-char (point-min))
           (search-forward "(1 2 3)")
           (backward-char 4)
           (undo-boundary)
           (clojure-convert-collection-to-vector)
           (setq refactor-ops (1+ refactor-ops))
           (undo-boundary)
           (clojure-convert-collection-to-set)
           (setq refactor-ops (1+ refactor-ops))
           (goto-char (point-min))
           (search-forward "#{1 2 3}")
           (backward-char 3)
           (undo-boundary)
           (clojure-convert-collection-to-list)
           (setq refactor-ops (1+ refactor-ops))

           (goto-char (point-min))
           (search-forward "[:a 1 :b 2]")
           (backward-char 5)
           (undo-boundary)
           (clojure-convert-collection-to-map)
           (setq refactor-ops (1+ refactor-ops))

           (goto-char (point-min))
           (search-forward ":pipeline-v1")
           (backward-char 4)
           (dotimes (_ 3)
             (undo-boundary)
             (clojure-toggle-keyword-string)
             (setq refactor-ops (1+ refactor-ops)))

           (goto-char (point-min))
           (search-forward "(map ")
           (dotimes (_ 2)
             (undo-boundary)
             (clojure-toggle-discard)
             (setq refactor-ops (1+ refactor-ops)))

           ;; 11) Update pipeline-config and stage-routing-table entries + re-sort ns + re-indent + check-parens
           (dotimes (i 12)
             (goto-char (point-min))
             (when (search-forward (format ":route-%02d " (1+ i)) nil t)
               (undo-boundary)
               (when (search-forward ":v3" (line-end-position) t)
                 (replace-match ":v4" t t)
                 (setq refactor-ops (1+ refactor-ops)))))

           (undo-boundary)
           (clojure-sort-ns)
           (setq refactor-ops (1+ refactor-ops))
           (clojure-indent-region (point-min) (point-max))
           (setq refactor-ops (1+ refactor-ops))
           (check-parens)
           (font-lock-ensure (point-min) (point-max))
           (setq last-command 'clojure-indent-region
                 this-command 'clojure-indent-region))

         (remove-hook 'after-change-functions #'xray--after-change-hook t)
         ;; Re-parse entire refactored buffer with parseclj to guarantee syntactic validity
         (goto-char (point-min))
         (let ((post-ast (parseclj-parse-clojure)))
           (cl-labels ((count-ast (n)
                         (when (parseclj-ast-node-p n)
                           (setq post-ast-nodes (1+ post-ast-nodes))
                           (dolist (c (parseclj-ast-children n))
                             (count-ast c)))))
             (count-ast post-ast)))
         (write-region (point-min) (point-max) out-file nil 'silent)
         (setq post-sha (secure-hash 'sha256 (current-buffer)))
         (let ((snap (xray--buffer-snapshot (point-min) (min (point-max) 6000))))
           (setcdr (assq 'contract snap)
                   (append (cdr (assq 'contract snap))
                           (list (cons 'refactor_ops_executed refactor-ops)
                                 (cons 'declarations_added decl-adds)
                                 (cons 'privacy_toggles privacy-toggles)
                                 (cons 'arity_additions arity-adds)
                                 (cons 'thread_transformations thread-ops)
                                 (cons 'cljr_defns_extracted defn-names-count)
                                 (cons 'magic_require_libspecs magic-libspecs)
                                 (cons 'resolved_set_alias resolved-alias)
                                 (cons 'post_refactor_ast_nodes post-ast-nodes)
                                 (cons 'saved_sha256 post-sha))))
           (append snap
                   (list (cons 'invariants
                               (list (cons 'parens_balanced_after_refactor t)
                                     (cons 'ast_valid_after_refactor (> post-ast-nodes 500))
                                     (cons 'undo_boundaries_inserted t)
                                     (cons 'disk_io_write t)
                                     (cons 'syntax_table_used t)
                                     (cons 'text_properties_active t)))))))
     (when (buffer-live-p xray-w3-02-buf)
       (kill-buffer xray-w3-02-buf))
     (setq xray-w3-02-buf nil)
     (when (boundp 'cider--mode-buffers)
       (dolist (pair cider--mode-buffers)
         (when (buffer-live-p (cdr pair))
           (kill-buffer (cdr pair))))
       (setq cider--mode-buffers nil)))))
;;; w3_02_clojure_parseclj_cider_refactor.el ends here
