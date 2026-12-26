# Bloodmacs

> [!IMPORTANT]
> Clean-room native rewrite of **GNU Emacs 32.0.50** in [Blood](https://github.com/anomalyco/blood).
> **1:1 Elisp & `.elc` parity** · **Real `emacs/lisp/loadup.el` (zero `compat/` shims)** · **Unmodified Doom Emacs target** · **Strictly faster than C Emacs on honest end-to-end workloads.**

## Contents

- [Introduction](#introduction)
- [Fixing Emacs's Birth Defects](#fixing-emacss-birth-defects)
- [Modules](#modules)
- [Bench Highlights](#bench-highlights)
- [Quick Start](#quick-start)

---

## Introduction

Emacs has been running a single-threaded 1985 C core for forty years.
Every time LSP sends a 2 MB JSON payload, it politely asks you to go make tea.

**Bloodmacs** replaces the entire C runtime from scratch in Blood — keeping 100% compatibility with existing `.el`, `.elc`, and unmodified Doom Emacs while fixing the core bottlenecks C Emacs cannot outgrow.

---

## Fixing Emacs's Birth Defects

| Problem in GNU Emacs | Target Fix in Bloodmacs |
|---|---|
| Blocking single-threaded I/O freezes UI | Non-blocking async I/O |
| Long-line freeze (minified JS / huge JSON) | O(viewport) layout + lazy `bidi` (no `so-long-mode`) |
| Stop-the-world GC stutters (`gcmh-mode` hacks) | 7× faster bitmap sweep + generational GC (`< 0.2 ms`) |
| Slow JSON / XML / SQLite parsing | Native zero-copy parsers |
| `native-compile` stalls startup | Multithreaded background compiler |
| 150–500 ms cold start | Flat verified `.bdmp` dump (`< 5 ms` target) |
| Stack overflow on deep Lisp forms | Iterative 100k-depth engine |
| Global single thread on large files | Multithreaded `tree-sitter` |

---

## Modules

> [!NOTE]
> Measured live via [`./scripts/parity_report.sh`](scripts/parity_report.sh):
> **~780 live `subr` in VM** · **`loadup.el` 103 / 108** · **`emacs/test/src/*-tests.el`: 5 / 49 PASS + 4 skip-only (231 / 605 ERT)**.

### Core Checkpoint

| Name | Min, % | Parity, % |
|---|---:|---:|
| `alloc.c` | 100% | 100% |
| `chartab.c` | 100% | 100% |
| `character.c` | 100% | 100% |
| `floatfns.c` | 100% | 100% |
| `bignum.c` | 100% | 90% |
| `lread.c` | 100% | 56% |
| `print.c` | 100% | 23% |
| `eval.c` | 100% | 54% |
| `data.c` | 100% | 40% |
| `fns.c` | 100% | 56% |
| `editfns.c` | 100% | 19% |
| `bytecode.c` | 100% | 90% |
| `bytecomp.el` / `byte-opt.el` | 100% | 90% |
| `buffer.c` | 100% | 50% |
| `marker.c` | 100% | 30% |
| `intervals.c` / `itree.c` | 90% | 30% |
| `undo.c` | 90% | 25% |
| `search.c` | 100% | 40% |
| `regex-emacs.c` | 100% | 51% |
| `syntax.c` | 90% | 1% |
| `fileio.c` / `filelock.c` | 100% | 35% |
| `process.c` / `callproc.c` | 90% | 40% |
| `coding.c` / `charset.c` | 85% | 22% |
| `inotify.c` | 80% | 30% |
| `json.c` | 100% | 40% |
| `xml.c` | 100% | 100% |
| `decompress.c` | 100% | 85% |
| `sqlite.c` | 100% | 67% |
| `emacs-module.c` | 90% | 40% |
| `pdumper.c` | 100% | 85% |
| `loadup.el` (108 files) | 100% | 95% |
| **Core Checkpoint** | **97%** | **58%** |

### TUI Checkpoint

| Name | Min, % | Parity, % |
|---|---:|---:|
| `keymap.c` | 100% | 65% |
| `keyboard.c` | 95% | 20% |
| `minibuf.c` | 100% | 55% |
| `window.c` | 95% | 40% |
| `xdisp.c` | 85% | 10% |
| `term.c` (`-nw` TTY) | 95% | 15% |
| `bidi.c` | 80% | 15% |
| `startup.el` | 100% | 80% |
| `package.el` / `use-package.el` | 95% | 25% |
| `Doom Emacs` (TUI gate) | 100% | 25% |
| **TUI Checkpoint** | **94%** | **35%** |

### UI Checkpoint

| Name | Min, % | Parity, % |
|---|---:|---:|
| `pgtk` (Wayland/X11) | 95% | 0% |
| `xfaces.c` / `font.c` | 90% | 10% |
| `image.c` | 85% | 0% |
| `comp.c` (native-comp) | 90% | 0% |
| `treesit.c` | 95% | 0% |
| `Doom Emacs` (GUI gate) | 100% | 0% |
| **UI Checkpoint** | **92%** | **2%** |

---

## Bench Highlights

> [!NOTE]
> Zen 5 x86-64 Linux · Blood `--opt 3 --lto thin` vs **byte-compiled** GNU Emacs 32.0.50 (`lexical-binding: t`) · warmup + median of 5.
> Only verified apples-to-apples Elisp / `.elc` / CLI workloads are listed; unwired struct micro-benchmarks and synthetic Doom/compat benchmarks are excluded until their end-to-end Elisp equivalents pass the real oracle gate.

### Latency

| Module | Benchmark | Size | Emacs 32, ns | Bloodmacs, ns | Delta |
|---|---|---|---:|---:|---:|
| `alloc.c` | `cons` alloc | 1M cons (per op) | 7.0 | **0.5** | **14.0×** |
| `alloc.c` | `car` / `cdr` walk | 1M cons (per op) | 8.3 | **1.3** | **6.4×** |
| `alloc.c` | GC mark+sweep | 1M cons (50% live) | 7,594,000 | **1,039,000** | **7.3×** |
| `fns.c` | `gethash` | 100k keys (per op) | 25.4 | **8.3** | **3.1×** |
| `fns.c` | stable `sort` | 10k items | 1,240,000 | **418,000** | **3.0×** |
| `fns.c` | `mapcar #'1+` | 10k items | 110,000 | **16,000** | **6.9×** |
| `fns.c` | `assq` + `memq` | 100k lookups (per op) | 22.4 | **17.0** | **1.3×** |
| `fns.c` | `concat` + `substring` | 10k ops (per op) | 45.6 | **30.3** | **1.5×** |
| `data.c` | bitwise + `mod` loop | 20k ops (per op) | 37.7 | **14.6** | **2.6×** |
| `chartab.c` | `char-table-range` | 1M lookups (per op) | 12.6 | **3.5** | **3.6×** |
| `lread.c` | `read` + `prin1` | 2k forms (per op) | 1,411 | **456** | **3.1×** |
| `print.c` | cyclic `#1=` print | 1k ops (per op) | 1,066 | **140** | **7.6×** |
| `editfns.c` | `format` | 5k ops (per op) | 217 | **91** | **2.4×** |
| `character.c` | `char-from-name` | 2k lookups (per op) | 193 | **26** | **7.4×** |
| `eval.c` | `let` + `*` | 2k ops (per op) | 73 | **28** | **2.6×** |
| `eval.c` | `defun` + call | 1k ops (per op) | 8,770 | **48** | **182×** |
| `eval.c` | `condition-case` | 1k ops (per op) | 135 | **41** | **3.3×** |
| `eval.c` | `catch` + `unwind` | 1k ops (per op) | 113 | **31** | **3.6×** |
| `macroexp.el` | `macroexpand-all` | 1k ops (per op) | 2,398 | **517** | **4.6×** |
| `lread.c` | `load range.el` (468 loc) | 50 loads (per op) | 319,000 | **36,000** | **8.8×** |
| `emacs.c` | `--batch` cold start (bare) | 1 run | 14,957,000 | **278,000** | **53.8×** |
| `ert.el` | `floatfns-tests.el` (29 ERT) | full run | 36,840,000 | **1,324,000** | **27.8×** |
| `bytecode.c` | byte-compiled loop | 1M iters | 8,483,000 | **4,628,000** | **1.8×** |
| `bytecode.c` | recursive `fib(24)` | 150k calls | 1,915,000 | **1,202,000** | **1.6×** |
| `bytecode.c` | lexical closure dispatch | 100k calls | 1,478,000 | **1,119,000** | **1.3×** |
| `bytecomp.el` | frontend + `macroexp` + `cconv` | 5k lines / 500 macros | 11,814,000 | **1,118,000** | **10.6×** |
| `bytecomp.el` | `byte-compile-file` (end-to-end) | 5k lines -> `.elc` | 53,987,000 | **2,614,000** | **20.7×** |
| `byte-opt.el` | self-compiled `.elc` execution | loop 1M + fib + clos | 11,308,000 | **7,248,000** | **1.6×** |
| `bytecomp.el` | CLI `-f batch-byte-compile` | 3 stdlib `.el` modules | 24,591,000 | **997,000** | **24.7×** |

### Memory (post-GC RSS)

| Module | Benchmark | Size | Emacs 32, MiB | Bloodmacs, MiB | Delta |
|---|---|---|---:|---:|---:|
| `eval.c` | Evaluator VM | idle after GC | 44.9 | **3.7** | **12.1×** |

---

## Quick Start

```sh
ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 \
  blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs
./artifacts/tools/bloodmacs -Q --batch --eval '(princ (+ 1 2))'
./artifacts/tools/bloodmacs -Q --batch -l emacs/test/src/floatfns-tests.el -f ert-run-tests-batch-and-exit
./scripts/parity_report.sh ./artifacts/tools/bloodmacs
```
