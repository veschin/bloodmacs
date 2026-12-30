# bloodmacs — V2 Workspace Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract — zero code dumps to owner, Blood 0.0.22 taboos, sequential build discipline).
   - [TZ.md](TZ.md) (`FR-01..12`, `NFR-01..10`, plus `2026-12-30` V2 redesign revision).
   - [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), [card.json](card.json), `docs/arch/*.yaml` (9 executable V2 module contracts `SYSTEM + M1..M8`), and `docs/contracts/`.
2. **Current Wave & Parallel Execution Map:**
   - **Wave `W0` (`01..08`):** DONE & closed (`artifacts/audit/snapshot_w0.json`: `461/461` ERT, `0.124x` gap search, `100%` HostState GC roots, `0` shadowed stubs/duplicates, `3/3` `-Q -nw` `111ms`, `6/6` `real_ux_audit`, `0` GUI stdout leak).
   - **Wave `W1` (`09..16`, READY NOW):** 6 hardened architectural PoCs (`W1A-HARD`, `W1B-HARD`, `W1C`, `W2A-HARD`, `W2B-HARD`, `W3A`) are complete and verified. Each task in `tasks/09..16-*.toml` declares `owner_tier` (`architect-neon` vs `worker`) and `parallel_batch`:
     - **Parallel Batch `W1-B1` (0 overlapping files, all unlocked):** `09` (`M7`, `architect-neon`), `10` (`M1`, `worker`), `12` (`M2+M3`, `worker`) -> blocking **`11 RETRO-W1-1`** (`architect-neon`).
     - **Parallel Batch `W1-B2` (0 overlapping files, unlocked after `G11`):** `13` (`M4`, `architect-neon`), `15` (`M5+M6`, `architect-neon`) -> blocking **`14 RETRO-W1-2`** -> **`16 WAVE-EXIT W1`** (`architect-neon`).
   - **Deferred to `W2`/`W3` (DO NOT schedule in `W1`):** pure `>1,500 LOC` file splitting (`W2`), `DisplayList` (`M6` `W2`), clean GTK3/Pango/Cairo C-bridge (`M8b` `W2`), `126` arities / `39` stubs / `9+48` defvars (`W2`), `magit` batch-byte-compile macros & `.eln` runtime speedup (`W3`).
3. **Immutable Baselines, Archives & Frozen Oracles:**
   - Archive branch: `archive/v1-pre-redesign` (`d136ad1`); protected P4+ skills (NEVER touch): `.agents/skills/bloodmacs-vector-author`, `.agents/skills/bloodmacs-design-contribute`.
   - Baselines: `artifacts/audit/baseline_b0.json`, `artifacts/audit/snapshot_w0.json`.
   - Audit & frozen oracle suite: `scripts/audit/{measure_delta,check_arch_yaml,poc_h1_full_ert_census,poc_h2_static_forensics,poc_h3_layered_invariants,poc_h4_interactive_tui_diff,poc_h5_m4_interactive_oracle}.py`, `scripts/real_ux_audit.py`.
4. **Verify tracker and architecture gates (must exit `0`):**
   ```sh
   python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs validate
   python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs audit-links
   python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs next
   python3 scripts/audit/check_arch_yaml.py --validate-schema --wave W0 --report
   ```
5. **Sequential lowest-priority build & canonical `.bdmp` rebuild (`NFR-08` — NEVER run parallel builds!):**
   - Fast inner dev loop (`~2s` incremental): `ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build cli.main --dev -o artifacts/tools/bloodmacs-dev`
   - Release gate build (single build at a time): `ulimit -s 8192 && BLOOD_JOBS=4 BLOOD_THREADS=4 BLOOD_CPU=native nice -n 19 blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs`
   - Canonical 13 MiB byte-compiled `bloodmacs.bdmp` rebuild (ALWAYS load `.elc` + `subdirs.el` for all 25 `load-path` dirs!):
     ```sh
     LISP_DIR=/home/veschin/work/bloodmacs/emacs/lisp
     rm -f artifacts/tools/bloodmacs.bdmp artifacts/tools/bootstrap-emacs.pdmp
     BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bloodmacs --batch -L "$LISP_DIR" --eval '(setq dump-mode "pbootstrap" load-suffixes (list ".elc" ".el"))' -l "$LISP_DIR/loadup.el"
     BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bloodmacs --batch --dump-file=artifacts/tools/bootstrap-emacs.pdmp --eval "(progn (setq load-suffixes (list \".elc\" \".el\") dump-mode nil load-path (list \"$LISP_DIR\")) (let ((default-directory \"$LISP_DIR/\")) (load (expand-file-name \"subdirs.el\" default-directory) t t t)))" --dump-out=artifacts/tools/bloodmacs.bdmp
     rm -f artifacts/tools/bootstrap-emacs.pdmp
     ```
6. **Vanilla Emacs First & Zero-Trust Policy:** every fix and verification targets vanilla GNU Emacs 32.0.50 (`emacs/src/*.c`, `emacs/test/`, `artifacts/oracle/install/bin/emacs`). Read-only oracles are never modified. All repository artifacts are strictly English-only.
