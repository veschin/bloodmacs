# bloodmacs — V3 Workspace Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract — zero code dumps to owner, Blood 0.0.22 taboos, sequential build discipline).
   - [TZ.md](TZ.md) (`FR-01..12`, `NFR-01..10`, plus `2026-12-30` V2 redesign and `2026-12-31` V3 Contract-Driven Differential Audit revision).
   - [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), [card.json](card.json), `docs/arch/*.yaml` (9 executable V2 module contracts `SYSTEM + M1..M8`), `docs/contracts/`, and [docs/audits/differential-contract-re.md](docs/audits/differential-contract-re.md) (3-track contract-driven differential reverse-engineering methodology for parallel low-cost worker fleets).
2. **Archived Releases & Current V3 Wave Map (`A0..A3`):**
   - **V1 Archive:** immutable branch `archive/v1-pre-redesign` (`d136ad1`).
   - **V2 Archive (`W0..W3`, `31/31` tasks closed):** immutable branch `archive/v2-w0-w3` (`1174b7f`), frozen non-regression baseline `artifacts/audit/snapshot_w3.json` (`461/461` ERT, `40/40` invariants, `0/500` diff-fuzz, `0` stubs/arities/unbound, `66/66` `bench_gate --strict-all` at `42%` geomean, `6/6` `poc_h6`, `6/6` `real_ux_audit`).
   - **V3 Wave `A0` (`01..09`, ACTIVE):**
     - Parallel Batch `A0-B1`: `01` behavior-first live pain stands & traces (`bdoom sync`, Vertico, `z m`), `02` permanent 3-track differential audit engine (`summary-first` slicer + batch/stream/PTY-cursor judge + `Evidence v2`), `03` confirmed `bdoom sync` + `PoC B` fixes (live `--batch` streaming, `posix_spawn` + `poll()` `call-process`, `CP-09` `getenv-internal`)
     - `04` `RETRO-A0-1`
     - Parallel Batch `A0-B2`: `05` confirmed `PoC C` minibuffer overlay cursor parity (`XD-09` + `KM-03`), `06` Wave-0 14-file manifest & fleet orchestrator (`52` batch/stream + `14` PTY slices)
     - Batch `A0-B3`: `07` run Wave-0 parallel `Gemini Helium (Low)` fleet + sequential 3-track judge -> `artifacts/audit/wave0_defect_ledger.json`
     - `08` `RETRO-A0-2` -> `09` `WAVE-EXIT A0` (`snapshot_a0.json` Pareto gate vs `snapshot_w3.json` + data-driven Wave `A1` slice)
   - **V3 Waves `A1..A3` (rolling):** `A1` whole-class Wave-0 defect closure (real Vertico, `z m`, hot-core gaps) -> `A2` Wave-1 fleet (`+22` files / `45` slices -> `36/80`) -> `A3` Wave-2 fleet (`+44` files / `75` slices -> `80/80` = `100%` active Linux C core).
3. **Immutable Baselines, Archives & Frozen Oracles:**
   - Archives: `archive/v1-pre-redesign` (`d136ad1`), `archive/v2-w0-w3` (`1174b7f`); protected P4+ skills (NEVER touch): `.agents/skills/bloodmacs-vector-author`, `.agents/skills/bloodmacs-design-contribute`.
   - Baselines: `artifacts/audit/baseline_b0.json`, `artifacts/audit/snapshot_w0.json` .. `snapshot_w3.json`.
   - Audit & frozen oracle suite: `scripts/audit/{measure_delta,check_arch_yaml,poc_h1_full_ert_census,poc_h2_static_forensics,poc_h3_layered_invariants,poc_h4_interactive_tui_diff,poc_h5_m4_interactive_oracle,poc_h6_daily_workflow}.py`, `scripts/real_ux_audit.py`.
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
