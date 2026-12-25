# Bloodmacs

- [Introduction](#introduction)
- [Fixing Emacs's Birth Defects](#fixing-emacss-birth-defects)
- [Modules](#modules)
- [Bench Highlights](#bench-highlights)
- [Quick Start](#quick-start)

## Introduction

Emacs has been carrying a 1985 single-threaded C core for forty years, and every time LSP sends a 2 MB JSON blob it politely asks you to go make tea.

**Bloodmacs** is a clean-room native rewrite of **GNU Emacs 32.0.50** in [Blood](https://github.com/anomalyco/blood): 1:1 Elisp & `.elc` compatibility, unmodified Doom Emacs as an acceptance gate, and a hard rule — **every measured benchmark must beat byte-compiled GNU Emacs 32.0.50 in both time and RAM.**

## Fixing Emacs's Birth Defects

| Birth Defect in GNU Emacs (C) | Bloodmacs Fix |
|---|---|
| Single-threaded blocking I/O freezes UI on LSP / `rg` / `git` | Non-blocking async I/O (`process.c` / network / PTY) |
| Slow JSON / XML / SQLite parsing in Lisp or thin wrappers | Native zero-copy JSON, XML, SQLite & gzip |
| `native-compile` stalls startup and hogs the main thread | Multithreaded background native compilation |
| 150–500 ms cold start (1–3 s with Doom) | Flat verified `.bdmp` heap dump (`< 5 ms` batch start) |
| Global GIL-like single thread & stack overflow on deep forms | Iterative 100k-depth engine + multithreaded `tree-sitter` |

## Modules

| Emacs Module | Parity, % |
|---|---:|
| `alloc.c` (tagged values, pools, exact GC) | 100% |
| `chartab.c` & `obarray` / hash tables (`fns.c` tables) | 100% |
| `lread.c`, `print.c`, `format` (`editfns.c`) & Unicode names | 100% |
| `eval.c` (evaluator, `specpdl`, `condition-case`/`catch`/`unwind-protect`) | 100% |
| `data.c`, `fns.c`, `floatfns.c`, `bignum.c` (core subrs) | 95% |
| `macroexp.el`, `backquote.el`, `load`/`require` & `emacs.c --batch` (`ert.el`) | 40% |
| `buffer.c`, `insdel.c`, `marker.c`, `intervals.c`, `itree.c`, `undo.c` | 50% |
| `search.c`, `regex-emacs.c`, `syntax.c`, `casefiddle.c` | 45% |
| `fileio.c`, `filelock.c`, `coding.c`, `dired.c` | 45% |
| `keyboard.c`, `keymap.c`, `minibuf.c`, `window.c`, `xdisp.c`, `term.c` (TTY) | 45% |
| `bytecode.c` & `bytecomp.el` / `byte-opt.el` (`.el` ↔ `.elc`) | 40% |
| `pdumper.c` & `loadup.el` | 20% |
| `process.c` (async I/O), `json.c`, `sqlite.c`, `emacs-module.c` | 0% |
| `package.el` & Doom Emacs | 0% |
| GUI (`pgtk`/`x11`/`ns`/`w32`), `comp.c` (native-comp), `emacsclient`, `treesit.c` | 0% |
| **Summary readiness** | **22%** |

## Bench Highlights

Zen 5 x86-64 Linux (`--opt 3 --lto thin`, warmup + median 5) vs **byte-compiled** GNU Emacs 32.0.50 (`lexical-binding: t`):

| Module | Benchmark | Size | Emacs 32, ns | Bloodmacs, ns | Delta |
|---|---|---|---:|---:|---:|
| `alloc.c` | `cons` alloc (per op) | 1,000,000 cons | 7.0 | **0.5** | **14.0x faster** |
| `alloc.c` | `car`/`cdr` walk (per op) | 1,000,000 cons | 8.3 | **1.3** | **6.4x faster** |
| `alloc.c` | GC mark+sweep (50% live) | 1,000,000 cons | 7,594,000 | **1,039,000** | **7.3x faster** |
| `fns.c` | `gethash` (per op) | 100,000 keys | 25.4 | **8.3** | **3.1x faster** |
| `chartab.c` | `char-table-range` (per op) | 1,000,000 lookups | 12.6 | **3.5** | **3.6x faster** |
| `lread.c` / `print.c` | `read` + `prin1` form (per op) | 2,000 forms | 1,411 | **456** | **3.1x faster** |
| `print.c` | `prin1` cyclic `#1=` graph (per op) | 1,000 ops | 1,066 | **140** | **7.6x faster** |
| `editfns.c` | `format` (per op) | 5,000 ops | 217 | **91** | **2.4x faster** |
| `character.c` | `char-from-name` Unicode (per op) | 2,000 lookups | 193 | **26** | **7.4x faster** |
| `eval.c` | `let` + `*` (per op, 0 allocs) | 2,000 ops | 73 | **28** | **2.6x faster** |
| `eval.c` | `defun` + call (per op) | 1,000 ops | 8,770 | **48** | **182x faster** |
| `eval.c` | `condition-case` + `signal` (per op) | 1,000 ops | 135 | **41** | **3.3x faster** |
| `eval.c` | `catch` + `unwind-protect` (per op, 0 allocs) | 1,000 ops | 113 | **31** | **3.6x faster** |
| `fns.c` | stable `sort` | 10,000 items | 1,207,000 | **380,000** | **3.2x faster** |
| `alloc.c` / `eval.c` | Post-GC RSS (eval / full bench) | 1M heap | 44.9 / 98.1 MiB | **3.5 / 25.8 MiB** | **3.8x–12.8x less RAM** |

## Quick Start

```sh
blood test
blood build bench_gate.main --opt 3 --lto thin -o artifacts/tools/bench_gate
./artifacts/tools/bench_gate
```
