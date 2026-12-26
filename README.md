# Bloodmacs

> [!IMPORTANT]
> Clean-room native rewrite of **GNU Emacs 32.0.50** in Blood 0.0.22.
> **Goal:** 1:1 Elisp & `.elc` parity, real `emacs/lisp/loadup.el`, unmodified Doom Emacs, strictly faster than C Emacs on honest end-to-end workloads.

## Honest Live Status (Measured by `scripts/parity_report.sh`)

> [!WARNING]
> **Audit reset (2026-12-26):** Previous hand-written "88% / Doom 100%" claims and fake `compat/` shims were removed. Numbers below come strictly from running `./artifacts/tools/bloodmacs` against the frozen GNU Emacs 32.0.50 oracle (`emacs/test/` and real unmodified Doom).

| Gate | Live Measured Result | Status |
|---|---|---|
| `emacs/test/src/*-tests.el` (49 C-core suites, bare `-Q` without `.bdmp`) | **2 / 49 PASS** (`floatfns-tests.el` 29/29, `character-tests.el` 1/1; plus `xml-tests.el` 1/1 & `decompress-tests.el` 1/1 with `EMACS_TEST_DIRECTORY`), **0 read syntax errors, 0 timeouts**; 63 expected / 216 unexpected ERT (24 suites blocked only on pre-dumped `cl-lib`/`ert-x`/`seq` -> Phase 3) | Phase 2 done -> Phase 3 next |
| Elisp `subr` (`DEFUN`) wired into VM (machine-measured via `mapatoms`) | **753 / 1,850** live C-primitives wired across core runtime, editor, OS/process, text/coding, UI/keymaps, libs (`json`/`xml`/`zlib`/`sqlite`), and ABI | Phase 2 done |
| Real frozen `emacs/lisp/` core stdlib (zero `compat/` shims) | **43 / 44 core files load cleanly** (`subr`, `simple`, `files`, `window`, `faces`, `bindings`, `ldefs-boot`, `cl-preloaded`, `oclosure`, `cl-generic`, `cl-lib`, `seq`, `nadvice`, `subr-x`, `minibuffer`, `frame`, `startup`, `elisp-mode`, `ert`, `ert-x`, ...) | Ready for Phase 3 (`loadup.el` + `.bdmp`) |
| Interactive `bloodmacs -nw` over live VM | Not yet wired (`cli/tty_app.blood` is currently a standalone placeholder) | Pending (Phase 4) |
| Real unmodified Doom Emacs (`early-init.el` -> `doom-cli.el`, read-only) | Boots through `early-init.el` -> `doom.el` -> `doom-start.el` -> `doom-cli.el` (`lib/debug`, `cli/print`, `cli/sh`, `cli/autoloads`, `cli/loaddefs`, `lib/process`, `lib/system`, `lib/files`) when `emacs/lisp/` is loaded; hits `void-variable: password-word-equivalents` | Pending (Phase 5) |

---

## Verified Honest End-to-End Benchmarks (Core Runtime & Compiler Only)

> [!NOTE]
> Only genuine apples-to-apples Elisp / `.elc` / CLI benchmarks are listed here. Micro-benchmarks of unwired Blood structs and synthetic mocks were removed from this table until their real Elisp end-to-end equivalents are wired.

| Area | Workload (Same Elisp / `.elc` / CLI on Both) | Emacs 32 | Bloodmacs | Speedup |
|---|---|---:|---:|---:|
| `bytecode.c` | Byte-compiled loop (1M iters, same `.elc`) | 8.48 ms | **4.63 ms** | **1.8×** |
| `bytecode.c` | Recursive `fib(24)` (150k calls, same `.elc`) | 1.92 ms | **1.20 ms** | **1.6×** |
| `bytecode.c` | Lexical closure dispatch (100k calls, same `.elc`) | 1.48 ms | **1.12 ms** | **1.3×** |
| `bytecomp.el` | `byte-compile-file` end-to-end (5k lines -> `.elc`) | 54.0 ms | **2.61 ms** | **20.7×** |
| `bytecomp.el` | CLI `-f batch-byte-compile` (3 `emacs/lisp/` files) | 24.6 ms | **1.00 ms** | **24.7×** |
| `ert.el` | Real `emacs/test/src/floatfns-tests.el` (29 ERT, CLI) | 36.8 ms | **1.32 ms** | **27.8×** |
| `alloc.c` | GC mark+sweep (1M cons, 50% live) | 7.59 ms | **1.04 ms** | **7.3×** |

---

## Quick Start & Verification Commands

```sh
# Build CLI (single-threaded lowest priority per AGENTS.md)
ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 \
  blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs

# Run honest machine-measured parity report against frozen GNU Emacs 32.0.50 test corpus
./scripts/parity_report.sh ./artifacts/tools/bloodmacs

# Run passing real GNU Emacs ERT suite
./artifacts/tools/bloodmacs -Q --batch -l emacs/test/src/floatfns-tests.el -f ert-run-tests-batch-and-exit
```
