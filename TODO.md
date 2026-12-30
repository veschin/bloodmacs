# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage W0

- [x] 01 Groom skills, upgrade global blood-lang skill, and clean stale build artifacts -- `tasks/01-groom-skills-bloodlang-artifacts.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Preserved P4+ skills modified or deleted; Stale references to retired v1 skills remain in AGENTS.md; Read-only oracle binary damaged during artifact cleanup (`TZ.md` NFR-08, NFR-10).
- [x] 02 Author V2 YAML architecture contracts (M1..M8) and calibrated fitness validator -- `tasks/02-arch-yaml-contracts-validator.toml` -- G01 -> G02 -- inline fail_cases
  Bad paths: Planted pure-layer Stdio leak or silent nil stub passes architecture validator; Invalid YAML syntax or missing emacs_src_refs / fitness_rules fields; Non-English prose leaked into docs/arch/*.yaml (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
- [x] 03 Fail-loud stub purge, remove shadowed subr duplicates, and fix unrooted HostState handle -- `tasks/03-fail-loud-purge-stubs-gc-root.toml` -- G02 -> G03 -- inline fail_cases
  Bad paths: Unimplemented primitive silently returns nil instead of signaling unimplemented-primitive; Duplicate register_subr silently shadows an earlier registration; HostState Lisp handle child_env_head collected by GC while referenced (`TZ.md` FR-01, NFR-02, NFR-05, NFR-10).
- [x] 04 RETRO-W0-1: Hygiene, YAML architecture contracts, and fail-loud baseline audit -- `tasks/04-retro-w0-hygiene-arch-audit.toml` -- G03 -> G04 -- inline fail_cases
  Bad paths: Risk of rubber-stamping RETRO without running live checks — mitigated by executing measure_delta.py, check_arch_yaml.py, and todo.py validate inside verify. (`TZ.md` NFR-09, NFR-10).
- [x] 05 Fix all 6 upstream GNU Emacs ERT divergences (454/460 -> 460/460) -- `tasks/05-fix-six-upstream-ert-divergences.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Lexical closure parameter shadowed by defvar special binding (bug#47552); Special-form symbol marked SYM_SPECIAL breaks align-tests.el; Non-atomic replace corrupts save-excursion markers/overlays or quadratic regex/syntax times out (`TZ.md` FR-01, FR-03, FR-04, NFR-01, NFR-06).
- [x] 06 Fix the 4 live vanilla -Q -nw interactive bugs and 109 ms XTVERSION stall -- `tasks/06-fix-interactive-nw-bugs-stall.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: Pressing C-n in vanilla -Q -nw throws Wrong type argument: t; Menu-bar order is reversed or mode-line format diverges from Oracle; Startup stalls 109 ms waiting on XTVERSION reply (`TZ.md` FR-06, NFR-01, NFR-03).
- [ ] 07 Replace gap-moving search with GapSliceView (<=0.80x) and split cli/main.blood -- `tasks/07-gap-slice-view-and-cli-split.toml` -- G06 -> G07 -- inline fail_cases
  Bad paths: Search pattern spans the exact gap boundary and returns nil or wrong match-beginning; Any callsite in core/ still calls ensure_accessible_contiguous on hot search path; cli/main.blood exceeds 600 LOC after sibling-file split (`TZ.md` FR-03, FR-04, FR-07, NFR-02, NFR-03).
- [ ] 08 WAVE-EXIT W0: 5-axis Baseline B0 gate, PoC decision, and empirical Wave W1 slicing -- `tasks/08-wave-exit-w0-reeval-poc-w1-slice.toml` -- G07 -> G08 -- `scenarios/w0-redesign-gate.feature`
  Bad paths: Re-evaluation criterion 1 (Semantics & UX): 460/460 Oracle-clean ERT PASS, 0 live -Q -nw divergences, gui_fd1_stdout_leak_bytes = 0, real_ux_audit = 6/6, HostState GC rooting = 100%, 0 shadowed duplicates. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
