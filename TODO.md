# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage E1

- [x] 01 E1-Probe: Full deterministic extraction of GNU Emacs 32.0.50 (152 src/*.c, 98 src/*.h, lib-src, lisp, 204 passports) -- `tasks/01-e1-extract-emacs32-digest.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Never approximate counts or omit active Linux C files (bignum.c, macros.c, dynlib.c, doprnt.c, cm.c, scroll.c, sort.c, region-cache.c, systhread.c, ftcrfont.c, hbfont.c, emacsgtkfixed.c, terminfo.c) or platform adapters (ns*, w32*). (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-10, FR-12, FR-13, NFR-11, NFR-12).
- [x] 02 E1-Core: As-Is GNU Emacs 32.0.50 Runtime, Text/Search, and OS/ABI/Daemon Architecture (M1, M2, M3, M7) + D2 -- `tasks/02-e1-core-runtime-text-os.toml` -- G01 -> G02 -- inline fail_cases
  Bad paths: Shallow summary or non-substantive emacs/ citations; Malformed or uninspected D2 diagram (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-07, FR-08, FR-10, FR-13, NFR-11).
- [x] 03 E1-UI: As-Is GNU Emacs 32.0.50 Command Loop, Redisplay, Backends, and Platform Adapters (M4, M5, M6, M8) + D2 -- `tasks/03-e1-ui-redisplay-platforms.toml` -- G01 -> G03 -- inline fail_cases
  Bad paths: Incomplete M4-M8 / platform seam coverage or non-substantive citations; Malformed or uninspected D2 UI/redisplay sequence diagram (`TZ.md` FR-06, FR-12, FR-13, NFR-11).
- [x] 04 EPIC-EXIT E1: As-Is GNU Emacs 32.0.50 C4 Overview (3 D2 Diagrams) and Full Gate Verification -- `tasks/04-e1-overview-and-epic-exit.toml` -- G02, G03 -> G04 -- `scenarios/v4-e1-as-is-emacs-gate.feature`
  Bad paths: Reconcile all 152 src/*.c files honestly in tables (active Linux, omitted V3 Linux files, macOS/Windows/other platform adapters) rather than hand-typing 180-row prose lists; keep full per-file registry in artifacts/audit/emacs32_arch_digest.json. (`TZ.md` FR-13, NFR-07, NFR-10, NFR-11, NFR-12).
## Stage E2

- [x] 05 E2-Probe: Full 5-Package Bloodmacs X-Ray (core, cli, bootstrap, compiler, vm), flp Boundary, Blood 0.0.22 Census, and Reproducible Profiles -- `tasks/05-e2-extract-bloodmacs-xray.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Cover ALL 5 workspace packages (core, cli, bootstrap, compiler, vm) — never omit bootstrap/dump.blood, compiler/, or vm/. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-14, NFR-03, NFR-11, NFR-12).
- [x] 06 E2-Engine: As-Is Bloodmacs VM, JIT, GC, Compiler, Bootstrap, and Text/Search Forensics + D2 -- `tasks/06-e2-engine-compiler-bootstrap-forensics.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: Unbacked claims or non-substantive source citations; Malformed or uninspected D2 engine pipeline diagram (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-10, FR-14, NFR-03, NFR-05, NFR-11).
- [x] 07 E2-Platform: As-Is Bloodmacs UI, Redisplay, OS/ABI/CLI, and fLP/P4+ Platform Boundary Forensics + D2 -- `tasks/07-e2-ui-os-abi-platform-forensics.toml` -- G05 -> G07 -- inline fail_cases
  Bad paths: Missing platform boundary forensics or non-substantive citations; Malformed or uninspected D2 UI/OS/platform diagram (`TZ.md` FR-05, FR-06, FR-07, FR-08, FR-10, FR-12, FR-14, NFR-03, NFR-11).
- [x] 08 EPIC-EXIT E2: As-Is Bloodmacs C4 Overview (3 D2 Diagrams), 5-Package Disposition, Ranked B01..B10, and Gate Verification -- `tasks/08-e2-overview-and-epic-exit.toml` -- G06, G07 -> G08 -- `scenarios/v4-e2-as-is-bloodmacs-gate.feature`
  Bad paths: Every B01..B10 bottleneck must carry an observed measurement from bloodmacs_arch_xray.json; zero personal repo leaks or unverified claims. (`TZ.md` FR-14, NFR-03, NFR-07, NFR-10, NFR-11, NFR-12).
## Stage E3

- [-] 11 OWNER-REVIEW GATE: Present Verified As-Is (E1+E2), Research (R1), and Learning PoCs Before Designing To-Be Isotope (E3) -- `tasks/11-e3-owner-as-is-review-gate.toml` -- G09, G10 -> G11 -- `scenarios/v4-e3-to-be-isotope-gate.feature`
  Bad paths: Do NOT author E3 (Task 12) until the owner explicitly reviews the As-Is + Research + PoC evidence and locks the Isotope architectural direction. (`TZ.md` FR-13, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 12 E3-ToBe: Bias-Free Isotope Target Architecture, C4 Diagrams, Formal ADRs, and Migration Roadmap (Post-Owner-Review) -- `tasks/12-e3-to-be-isotope-blueprint.toml` -- G11 -> G12 -- inline fail_cases
  Bad paths: Weak ADRs lacking alternatives, failure modes, or runnable PoC commands; Broken cross-epic traceability to B01..B10 or M1..M8 (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
- [ ] 13 EPIC-EXIT E3 FINAL: Full V4 Cross-Epic Architecture Sign-Off (E1 + E2 + R1 + E3) -- `tasks/13-e3-final-signoff.toml` -- G12 -> G13 -- `scenarios/v4-e3-to-be-isotope-gate.feature`
  Bad paths: Verify zero regressions in git working tree (core/, cli/, bootstrap/, compiler/, vm/, emacs/, artifacts/oracle/ untouched) and zero private/personal leaks. (`TZ.md` FR-13, FR-14, FR-15, NFR-07, NFR-10, NFR-11, NFR-12).
## Stage R1

- [x] 09 R1-Research: Comparative SOTA Architecture Research (VMs, Editors, Compatibility Isolation, Sandboxing) -- `tasks/09-r1-sota-architecture-research.toml` -- G08 -> G09 -- inline fail_cases
  Bad paths: Include concrete failure modes and why celebrated designs failed or had to pivot (e.g., Xi-editor async RPC retrospective, V8/Emacs deopt traps, raw-byte vs UTF-8 tradeoffs), not marketing summaries. (`TZ.md` FR-15, NFR-03, NFR-11).
- [x] 10 R1-PoCs: 4 Standalone Blood 0.0.22 Learning PoCs (SSO/RawStr, Nursery/Arena, Dispatch/Unwind/Bitmap, PoolTasks/SIMD/SoA) -- `tasks/10-r1-blood-learning-pocs.toml` -- G08 -> G10 -- inline fail_cases
  Bad paths: Build sequentially with nice -n 19 BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native and report honest failures or diminishing returns — if an idea loses or complicates semantics, record the negative result clearly. (`TZ.md` FR-15, NFR-03, NFR-05, NFR-11).
