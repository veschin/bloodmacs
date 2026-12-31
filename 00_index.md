# bloodmacs — V3 Workspace Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract — zero code dumps to owner, Blood 0.0.22 taboos, sequential build discipline).
   - [TZ.md](TZ.md) (`FR-01..12`, `NFR-01..10`, plus `2026-12-30` V2 redesign and `2026-12-31` V3 Contract-Driven Differential Audit revision).
   - [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), [card.json](card.json), `docs/arch/*.yaml` (9 executable V2 module contracts `SYSTEM + M1..M8`), `docs/contracts/`, and [docs/audits/differential-contract-re.md](docs/audits/differential-contract-re.md) (3-track contract-driven differential reverse-engineering methodology for parallel low-cost worker fleets).
2. **Archived Releases & Current V3 Wave Map (`A0..A3`):**
   - **V1 Archive:** immutable branch `archive/v1-pre-redesign` (`d136ad1`).
   - **V2 Archive (`W0..W3`, `31/31` tasks closed):** immutable branch `archive/v2-w0-w3` (`1174b7f`), frozen non-regression baseline `artifacts/audit/snapshot_w3.json` (`461/461` ERT, `40/40` invariants, `0/500` diff-fuzz, `0` stubs/arities/unbound, `66/66` `bench_gate --strict-all` at `42%` geomean, `6/6` `poc_h6`, `6/6` `real_ux_audit`).
   - **V3 Wave `A0` (`01..07`, DONE):** 100% 4-layer reverse engineering (`180` files, `463,613` LOC, `204` slices, `2,003` FPs, `1,677` contracts, `94.5%` effective runnable parity, `72` actionable gaps clustered into `11` orthogonal classes `C1..C11` in [reference-architecture-emacs32.md](docs/audits/reference-architecture-emacs32.md) and [bloodmacs-architecture-and-fp-diff.md](docs/audits/bloodmacs-architecture-and-fp-diff.md)).
   - **V3 Remediation Waves `D1..D3` (`08..25`, ACTIVE — 100% disjoint parallel worker batches, every task verified directly via `./artifacts/tools/bloodmacs`):**
     - **Wave `D1` (P0 User Pain — `08..13`):** Parallel Batch `D1-B1` (`08` C1 streaming/`call-process`/`CP-09`, `09` C3 window/frame/minibuf geometry, `10` C4 folding ellipsis/`display`/`XD-09`+`KM-03` cursor) -> `11` `RETRO-D1-1` -> Batch `D1-B2` (`12` C2 Vertico `completion-regexp-list` in `dired`/`fileio` + `file-system-info`) -> `13` `WAVE-EXIT D1`.
     - **Wave `D2` (P1 Core/Text/Input/Faces — `14..20`):** Parallel Batch `D2-B1` (`14` C5 `doom doctor` `(listp :all)` + M1 runtime/obarray, `15` C6a intervals/markers/category, `16` C7 `callint`/keyboard/menu) -> `17` `RETRO-D2-1` -> Parallel Batch `D2-B2` (`18` C6b coding/charset/`daemon-initialized`, `19` C8 `frame-face-hash-table`/dispnew/images) -> `20` `WAVE-EXIT D2`.
     - **Wave `D3` (P2 Printer/Validation/GTK3-M8/ABI — `21..25`):** Parallel Batch `D3-B1` (`21` C9 `#<process NAME>`/`#<frame NAME>` printer, `22` C10 process/json/sound/module validation, `23` C11 PGTK guards + GTK3-Oracle M8 calibration + `emacsclient` gate) -> `24` `RETRO-D3-1` -> `25` `WAVE-EXIT D3` (full 180-file re-audit + README sync).
   - **Post-Parity Wave `D4` (`26..42`, ACTIVE — Next-Gen Vectorized, Multi-Core, Formally Verified Engine):**
     - **D4.1 (`26..27`, DONE):** Permanent real-workload profiler (`scripts/audit/d4_real_profiler.py`, 14 GNU ELPA `elisp-benchmarks` + 10 real workloads + 3 PTY UI-stall/`C-g` probes + `blood profile --alloc` forensics) -> `artifacts/audit/d4_profile_baseline.json` + `docs/audits/d4-real-workload-profile.md`.
     - **D4.2 (`28..31`, ACTIVE):** Parallel Batch `D4.2-B1` (`28` `pkg/verify` 8-core scheduler/task registry, `29` 8ms Elisp + OSR-JIT preemption `PoC-X`, `30` `[⟳ N]` mode-line + `*Tasks*` + TTY typeahead ring + 8ms Wayland pump) -> `31` `WAVE-EXIT D4.2`.
     - **D4.3 (`32..35`):** Parallel Batch `D4.3-B1` (`32` Auto-GC in hot loops + Cons slab + zero-copy Unix LF file open, `33` lazy AVX-512 + `SoA` JSON/LSP facade, `34` fast bignum/`pidigits` + closures/`dhrystone`) -> `35` `WAVE-EXIT D4.3`.
     - **D4.4 (`36..38`):** Parallel Batch `D4.4-B1` (`36` AVX-512 structural line/heading index over 2-segment gap buffer, `37` AVX-512 search + O(N^2) overlay/interval fix for instant 250k-line `z m`) -> `38` `WAVE-EXIT D4.4`.
     - **D4.5 (`39..42`):** Parallel Batch `D4.5-B1` (`39` 9 `PoC-Y` C-bridge thread-safety fixes, `40` 8-core in-process `.elc`/`.eln` + autoloads over shared `.bdmp`, `41` Zero-Fork Git + parallel file walk) -> `42` `WAVE-EXIT D4 FINAL`.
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
