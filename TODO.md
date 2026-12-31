# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage A0

- [x] 01 Behavior-first live pain stands and traces (bdoom sync, Vertico autocomplete, z m folding) -- `tasks/01-behavior-first-live-pain-stands-and-traces.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Auditing 80 C files alphabetically wastes tokens on rarely hit code and misses cross-file interactive seams; behavior-first tracing ensures Wave-0 slices target exact failing Vertico and z m chains. (`TZ.md` FR-05, FR-06, FR-09, NFR-01, NFR-03, NFR-10).
- [x] 02 Permanent 3-track differential audit engine (summary-first slicer, batch/stream/PTY-cursor judge, Evidence v2) -- `tasks/02-permanent-three-track-differential-audit-engine.toml` -- no deps -> G02 -- inline fail_cases
  Bad paths: Uncalibrated judge exits 0 on --planted-bad or misclassifies an Oracle-failing probe as a Bloodmacs defect; C slicer truncates large functions silently without recording omitted branches for Evidence v2 coverage (`TZ.md` FR-06, NFR-01, NFR-06, NFR-10).
- [x] 03 Build 4-layer 180-file compatibility manifest and 231 deterministic slices (src/*.c, src/*.h, lib-src/*.c, core lisp/*.el) -- `tasks/03-four-layer-180-file-manifest-and-slices.toml` -- G01, G02 -> G03 -- inline fail_cases
  Bad paths: Manifest omits any of the 4 compatibility layers (src/*.c, src/*.h, lib-src/*.c, core interface lisp/*.el) or drops active Linux DEFUN files (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-11, FR-12, NFR-01, NFR-06, NFR-10).
- [-] 04 Stage 1: Parallel cheap-model fleet extraction of all 180 file passports (231 slices: FPs, contracts, probes, seams) -- `tasks/04-stage1-parallel-fleet-file-passports.toml` -- G03 -> G04 -- inline fail_cases
  Bad paths: Workers must NEVER read Bloodmacs code (zero visual confirmation bias) and every slice result must persist incrementally to disk so any transient worker failure retries cleanly without losing prior slices. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-11, FR-12, NFR-01, NFR-06, NFR-10).
- [ ] 05 RETRO-A0-1: Audit Stage 1 fleet completeness (180/180 files, 231/231 slices, schema & Evidence v2 integrity) -- `tasks/05-retro-a0-1-stage1-fleet-completeness.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Catch any silent empty slices, missing layers, or probe-schema drift before feeding passports into Stage 2 reference architecture synthesis and Stage 3 differential judging. (`TZ.md` FR-01, FR-06, FR-07, FR-10, NFR-01, NFR-06, NFR-09, NFR-10).
- [ ] 06 Stage 2 & 3: Synthesize reference Emacs 32 architecture, evaluate Bloodmacs M1..M8, and compute 3-track FP/contract diff -- `tasks/06-stage2-3-reference-arch-and-fp-contract-diff.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: Bloodmacs binary MUST be frozen at clean snapshot_w3 (main) with zero mixed development edits so the diff is 100% apples-to-apples. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-03, NFR-06, NFR-10).
- [ ] 07 WAVE-EXIT A0 (Stage 4): Owner review of architecture & FP/contract diff and development backlog slicing -- `tasks/07-wave-exit-a0-stage4-dev-backlog-slice.toml` -- G06 -> G07 -- `scenarios/v3-a0-differential-audit-gate.feature`
  Bad paths: Every sliced development task in Stage 4 MUST map directly to a verified architectural or contract gap in full_diff_ledger.json (zero speculative tasks). (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
