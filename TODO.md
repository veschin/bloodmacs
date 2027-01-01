# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage E1

- [ ] 01 E1-Probe: Deterministic machine extraction of 204 Emacs 32.0.50 passports, C structs, hooks, DEFVARs, and seam graph -- `tasks/01-e1-extract-emacs32-arch-digest.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Never approximate counts or cite header line numbers from memory; parse artifacts/audit/v3_passports.tar.gz and emacs/src/ directly with Python so every number and file:line reference is 100% reproducible. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-10, FR-13, NFR-11, NFR-12).
- [ ] 02 E1-M1: Deep As-Is GNU Emacs 32.0.50 Runtime, Bytecode VM, Native Comp, and GC Architecture + D2 Pipeline -- `tasks/02-e1-m1-runtime-vm-gc.toml` -- G01 -> G02 -- inline fail_cases
  Bad paths: Shallow prose or hallucinated emacs/src/ file:line citations; Uninspected or malformed D2 pipeline diagram (`TZ.md` FR-01, FR-02, FR-07, FR-10, FR-13, NFR-11).
- [ ] 03 E1-M2/M3: Deep As-Is GNU Emacs 32.0.50 Buffer, Text Properties, Overlays, Search, Regex, and Syntax Architecture + D2 -- `tasks/03-e1-m2-m3-buffer-text-search.toml` -- G01 -> G03 -- inline fail_cases
  Bad paths: Missing Outer Chemistry vs Legacy C Nucleus separation or insufficient verified citations; Uninspected or malformed D2 buffer/search diagram (`TZ.md` FR-03, FR-04, FR-12, FR-13, NFR-11).
- [ ] 04 E1-M4/M5/M6/M8: Deep As-Is GNU Emacs 32.0.50 Command Loop, Minibuffer, Windows/Frames/Faces, Redisplay, and TTY/PGTK + D2 Sequence -- `tasks/04-e1-m4-m5-m6-m8-ui-redisplay.toml` -- G01 -> G04 -- inline fail_cases
  Bad paths: Incomplete coverage of M4/M5/M6/M8 seams or < 30 verified citations; Uninspected or malformed D2 command-loop/redisplay sequence diagram (`TZ.md` FR-06, FR-12, FR-13, NFR-11).
- [ ] 05 E1-M7: Deep As-Is GNU Emacs 32.0.50 OS, File I/O, Process/PTY, Timers, Threads, Module ABI, and emacsclient Architecture + D2 -- `tasks/05-e1-m7-os-io-abi-daemon.toml` -- G01 -> G05 -- inline fail_cases
  Bad paths: Missing file-name-handler, emacs-module.h ABI, or emacsclient protocol details; Uninspected or malformed D2 process/daemon diagram (`TZ.md` FR-05, FR-07, FR-08, FR-10, FR-13, NFR-11).
- [ ] 06 RETRO-E1-1: Adversarial depth, citation, and visual diagram audit of E1 domain specs (01..04) -- `tasks/06-e1-retro-domain-specs-audit.toml` -- G02, G03, G04, G05 -> G06 -- inline fail_cases
  Bad paths: Reject any domain doc that paraphrases file names instead of explaining actual C state machines, failure/GC/quit semantics, and concrete design constraints needed by Epic 3 (Isotope). (`TZ.md` FR-13, NFR-09, NFR-10, NFR-11, NFR-12).
- [ ] 07 E1-Synthesis: As-Is GNU Emacs 32.0.50 C4 Overview (3 D2 Diagrams) and 100% 180-File Compatibility Contract Matrix -- `tasks/07-e1-overview-and-180-file-compat-matrix.toml` -- G06 -> G07 -- inline fail_cases
  Bad paths: Any of the 180 Emacs files omitted from 05-compatibility-contract-matrix.md; Any C4 D2 diagram fails --style c4 --auto-trace --best-seed /audit or lacks visual inspection (`TZ.md` FR-13, NFR-11).
- [ ] 08 EPIC-EXIT E1: Full Frozen-Judge Verification and Independent Review of As-Is GNU Emacs 32.0.50 Blueprint -- `tasks/08-e1-epic-exit-as-is-emacs.toml` -- G07 -> G08 -- `scenarios/v4-e1-as-is-emacs-gate.feature`
  Bad paths: Do NOT unlock Epic 2 if any citation, denominator total, diagram audit, or Outer Chemistry boundary has unresolved ambiguity. (`TZ.md` FR-13, NFR-07, NFR-10, NFR-11, NFR-12).
## Stage E2

- [ ] 09 E2-Probe: Deterministic Bloodmacs Codebase X-Ray, Blood 0.0.22 Feature Census, JIT Bailout Scan, and Live Profiles -- `tasks/09-e2-extract-bloodmacs-xray-and-profiles.toml` -- G08 -> G09 -- inline fail_cases
  Bad paths: Never quote performance numbers from chat history or old prose: run live measurements on ./artifacts/tools/bloodmacs vs artifacts/oracle/install/bin/emacs (with headless PTY/Xvfb isolation, never touching live WAYLAND_DISPLAY/DISPLAY) and record raw outputs. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-09, FR-14, NFR-03, NFR-11, NFR-12).
- [ ] 10 E2-M1: Deep Forensic Audit of Bloodmacs VM, JIT, GC, Value Representation, and Blood 0.0.22 Utilization + D2 -- `tasks/10-e2-m1-vm-jit-gc-forensics.toml` -- G09 -> G10 -- inline fail_cases
  Bad paths: Unbacked VM/JIT claims or missing any of the 5 forensic axes; Uninspected or malformed D2 VM/JIT boundary diagram (`TZ.md` FR-01, FR-02, FR-10, FR-14, NFR-03, NFR-05, NFR-11).
- [ ] 11 E2-M2/M3: Deep Forensic Audit of Bloodmacs Buffer, Overlays, Regex, Syntax, Coding, and SIMD Utilization + D2 -- `tasks/11-e2-m2-m3-text-search-forensics.toml` -- G09 -> G11 -- inline fail_cases
  Bad paths: Missing 5-axis forensics or < 25 live-verified core/ citations; Uninspected or malformed D2 buffer/SIMD diagram (`TZ.md` FR-03, FR-04, FR-14, NFR-03, NFR-11).
- [ ] 12 E2-M4/M5/M6/M8: Deep Forensic Audit of Bloodmacs Command Loop, Preemption, DisplayList, and TTY/PGTK Backends + D2 -- `tasks/12-e2-m4-m5-m6-m8-ui-forensics.toml` -- G09 -> G12 -- inline fail_cases
  Bad paths: Missing 5-axis UI/display forensics or < 25 live-verified core/ citations; Uninspected or malformed D2 display/PGTK diagram (`TZ.md` FR-06, FR-12, FR-14, NFR-03, NFR-11).
- [ ] 13 E2-M7: Deep Forensic Audit of Bloodmacs OS, VFS/File I/O, Process/Git-Fast, Scheduler, C-Bridge, and CLI + D2 -- `tasks/13-e2-m7-os-io-abi-forensics.toml` -- G09 -> G13 -- inline fail_cases
  Bad paths: Missing syscall/duplication metrics or < 25 live-verified core/ citations; Uninspected or malformed D2 OS/C-bridge diagram (`TZ.md` FR-05, FR-07, FR-08, FR-10, FR-14, NFR-03, NFR-11).
- [ ] 14 RETRO-E2-1: Adversarial forensic audit of E2 domain docs (01..04) vs live X-ray, profiles, and visual PNG checks -- `tasks/14-e2-retro-forensics-audit.toml` -- G10, G11, G12, G13 -> G14 -- inline fail_cases
  Bad paths: Attack any excuse-making ('that is just OS overhead' or 'good enough because 0.95x vs Emacs'): Epic 2 exists to expose every microsecond and megabyte wasted by current Bloodmacs design so Isotope can beat Emacs by orders of magnitude. (`TZ.md` FR-14, NFR-09, NFR-10, NFR-11, NFR-12).
- [ ] 15 E2-Synthesis: As-Is Bloodmacs C4 Overview (3 D2 Diagrams), 100% Keep/Refactor/Rewrite/Delete Matrix, and Ranked B01..B10 Ledger -- `tasks/15-e2-overview-and-keep-refactor-rewrite-matrix.toml` -- G14 -> G15 -- inline fail_cases
  Bad paths: Any production Bloodmacs file omitted from Keep/Refactor/Rewrite/Delete matrix or missing B01..B10; Any E2 C4 D2 diagram fails /audit or lacks visual inspection (`TZ.md` FR-14, NFR-03, NFR-11).
- [ ] 16 EPIC-EXIT E2: Full Frozen-Judge Verification and Independent Review of As-Is Bloodmacs Forensic Blueprint -- `tasks/16-e2-epic-exit-as-is-bloodmacs.toml` -- G15 -> G16 -- `scenarios/v4-e2-as-is-bloodmacs-gate.feature`
  Bad paths: Do NOT unlock Epic 3 until every B01..B10 bottleneck has an observed measurement and verified root cause in core/. (`TZ.md` FR-14, NFR-07, NFR-10, NFR-11, NFR-12).
## Stage E3

- [ ] 17 E3-Core: To-Be Isotope Nanosecond Cold VM, Direct C-ABI Subrs, Inline Unwind-Protect, Nursery GC, and Disk Stencil Cache + D2 -- `tasks/17-e3-isotope-vm-core.toml` -- G16 -> G17 -- inline fail_cases
  Bad paths: Unquantified VM targets or missing cache-invalidation / GC safety paths; Uninspected or malformed D2 Isotope VM pipeline diagram (`TZ.md` FR-01, FR-02, FR-10, FR-15, NFR-02, NFR-03, NFR-05, NFR-11).
- [ ] 18 E3-Compat: To-Be Isotope Isolated Emacs Compatibility Layer (Outer Chemistry), Epoch VFS Cache, and Module/Client ABI + D2 -- `tasks/18-e3-emacs-compatibility-layer.toml` -- G16 -> G18 -- inline fail_cases
  Bad paths: Leaked Legacy C Nucleus quirks into Isotope Core or missing VFS invalidation triggers; Uninspected or malformed D2 compatibility boundary diagram (`TZ.md` FR-03, FR-04, FR-05, FR-08, FR-10, FR-11, FR-15, NFR-01, NFR-04, NFR-11).
- [ ] 19 E3-Concurrency: To-Be Isotope Multi-Core PoolTasks, Pure Incremental Display (TTY/Wayland), Async UX, and Resident CLI Daemon + D2 -- `tasks/19-e3-concurrency-display-and-daemon.toml` -- G16 -> G19 -- inline fail_cases
  Bad paths: Missing deadlock/cancellation safety or unaddressed CLI daemon isolation failure modes; Uninspected or malformed D2 concurrency/display diagram (`TZ.md` FR-06, FR-07, FR-12, FR-15, NFR-03, NFR-04, NFR-05, NFR-11).
- [ ] 20 RETRO-E3-1: Adversarial Principal-Engineer Attack on Isotope Target Specs (01..03) Before Locking ADRs and Roadmap -- `tasks/20-e3-retro-adversarial-design-attack.toml` -- G17, G18, G19 -> G20 -- inline fail_cases
  Bad paths: Zero sycophancy toward our own To-Be design: every design claim that cannot be falsified by a concrete PoC command or that violates an E1 Must-Keep 1:1 invariant MUST be pushed back and fixed in 01..03 before unlocking Task 21. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11, NFR-12).
- [ ] 21 E3-Synthesis: Isotope C4 Overview (3 D2 Diagrams), Formal ADR Catalog (>= 10 ADRs), and PoC-First Migration Roadmap -- `tasks/21-e3-overview-adrs-and-poc-roadmap.toml` -- G20 -> G21 -- inline fail_cases
  Bad paths: Fewer than 10 complete 8-section ADRs or missing Rejected Alternatives / fenced PoC command; Broken cross-epic traceability to B01..B10 or M1..M8 or < 6 PoC gates (`TZ.md` FR-15, NFR-03, NFR-07, NFR-11).
- [ ] 22 EPIC-EXIT E3 FINAL: Cross-Epic Frozen-Judge Sign-Off (E1+E2+E3, 18 Docs, 20 D2 Diagrams, Traceability, Zero-Trust Review) -- `tasks/22-e3-epic-exit-final-signoff.toml` -- G21 -> G22 -- `scenarios/v4-e3-to-be-isotope-gate.feature`
  Bad paths: Verify zero regressions in git working tree (core/, cli/, emacs/, artifacts/oracle/ completely untouched) and zero private local path leaks or Cyrillic across all 18 docs and 20 D2 diagrams. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
