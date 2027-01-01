# V4 Owner Review Pack: Verified As-Is (Emacs 32 + Bloodmacs), SOTA Research, and Blood 0.0.22 Learning PoCs

**Status:** Ready for Owner Architectural Review (Gate `11`). Production packages (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`) remain completely untouched. To-Be Isotope (`Stage E3`, Task `12`) stays intentionally un-authored until the owner locks the 4 architectural forks below.

## 1. Verified Artifact Inventory (`check_arch_vnext.py --as-is`)

- **Epic E1 — As-Is GNU Emacs 32.0.50 (`docs/arch/vnext/01-as-is-emacs/`):**
  - Machine digest: `artifacts/audit/emacs32_arch_digest.json` (`152` `src/*.c` + `8` macOS `.m` + `98` `src/*.h` + `12` `lib-src/*.c` + `1,679` `emacs/lisp/*.el` + `204` V3 passports reconciled; **`17` active Linux C files omitted from V3** recovered; live Oracle = `1,412` C subrs + `3,906` `.eln` subrs).
  - Specs & Diagrams: `00-overview.md`, `01-core-runtime-text-os.md`, `02-ui-redisplay-platforms.md` + `5` D2 v0.12 diagrams (`3` C4 + `2` runtime/sequence, all `0` crossings, PNG visually inspected).
- **Epic E2 — As-Is Bloodmacs & Platform Boundary (`docs/arch/vnext/02-as-is-bloodmacs/`):**
  - Machine X-ray: `artifacts/audit/bloodmacs_arch_xray.json` (all **`5` workspace packages**: `core` `271.4k` LOC, `cli` `5.9k` LOC, `bootstrap` `3.8k` LOC, `compiler` `7.7k` LOC [phantom, `0` prod calls], `vm` `0.7k` LOC [unreachable]; `55` files `> 1,500` LOC; `89.2k` LOC `host*.blood` glue; `flp/` `25` files / `11.6k` LOC detached over subprocesses; strictly reproducible vanilla A/B profiles with zero personal repo leaks).
  - Specs & Diagrams: `00-overview.md` (with ranked measured `B01..B10`), `01-engine-compiler-bootstrap-forensics.md`, `02-ui-os-abi-platform-forensics.md` + `5` D2 v0.12 diagrams (`3` C4 + `2` runtime, all `0` crossings, PNG visually inspected).
- **Stage R1 — Comparative Research & Blood 0.0.22 Learning PoCs (`docs/arch/vnext/03-research-and-pocs/`):**
  - SOTA dossier: `01-sota-architecture-research.md` (V8/Sparkplug, SpiderMonkey Stencil, LuaJIT FFI, Emacs `comp.c` & `feature/igc`, Zed GPUI/SumTree, Xi-editor retrospective, Helix Ropey, Neovim, VS Code ExtHost, `fLP` `H09`/`H10`/`H12`).
  - Compiled Blood 0.0.22 PoCs: `rnd/isotope_pocs/main.blood` -> `artifacts/audit/isotope_learning_pocs.json` -> `02-blood-learning-pocs.md` (`PoC-1..PoC-4` with honest negative controls).

## 2. Four Architectural Forks Requiring Owner Decision Before Authoring E3 (To-Be Isotope)

1. **Core Identity (Isotope Core vs Emacs Compatibility Layer):**
   - *Option A (Recommended):* True layered separation — **Isotope Core** owns native chunked CoW buffer/SumTree, generational runtime/VM, capability-scoped OS/Poll/PoolTasks, and pure `DisplayList` (with virtual Lens layer); **Emacs Compatibility Layer** sits strictly above Core mapping `1,516` DEFUNs, hooks, `DEFVAR`s, raw-byte strings, `.elc`, and `emacs-module.h` v32.
   - *Option B:* Incremental refactor of existing Elisp-centric `core/` (faster short-term, keeps Emacs semantics wired through core).
2. **Platform Scope (`fLP` & 6 P4+ Vectors):**
   - *Option A (Recommended):* Build the 3 proven `fLP` hooks (`H09` COW fork/undo, `H10` fail-closed capability gate via split C-bridges, `H12` branch-level/toggled `64 KiB` edge-bitmap) + CoW buffer snapshots + virtual Lens overlays into Isotope Core from Wave 1 so `flp/` and P4+ vectors run in-process without Xi-style subprocess IPC.
   - *Option B:* Keep `flp/` external over CLI/IPC and defer platform hooks.
3. **Cross-Platform Display (`FR-12`: Linux / macOS / Windows):**
   - *Option A (Recommended):* Single minimal unified surface/glyph/event backend beneath pure `DisplayList` (avoiding GNU Emacs's `138k`-LOC per-OS backend sprawl).
   - *Option B:* Keep Linux PGTK (`pgtk_bridge.c`) for V1 and explicitly defer macOS/Windows GUI backends.
4. **Product Naming & Coexistence Boundary (`Isotope`):**
   - Binary/CLI name (`isotope` / `isoclient` with optional `emacs`/`emacsclient` compatibility symlinks), dump format (`.idmp` / `.bdmp`), and config namespace isolation from stock GNU Emacs.
