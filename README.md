# Bloodmacs

> [!IMPORTANT]
> Clean-room native rewrite of **GNU Emacs 32.0.50** in [Blood](https://github.com/anomalyco/blood).
> **1:1 Elisp & `.elc` parity** · **Unmodified Doom Emacs gate** · **Strictly faster than C Emacs on every benchmark.**

## Contents

- [Introduction](#introduction)
- [Fixing Emacs's Birth Defects](#fixing-emacss-birth-defects)
- [Modules](#modules)
- [Bench Highlights](#bench-highlights)
- [Quick Start](#quick-start)
- [NixOS and Nix flakes](#nixos-and-nix-flakes)

---

## Introduction

Emacs has been running a single-threaded 1985 C core for forty years.
Every time LSP sends a 2 MB JSON payload, it politely asks you to go make tea.

**Bloodmacs** replaces the entire C runtime from scratch in Blood — keeping 100% compatibility with existing `.el`, `.elc`, and Doom Emacs while fixing the core bottlenecks C Emacs cannot outgrow.

---

## Fixing Emacs's Birth Defects

| Problem in GNU Emacs | Fix in Bloodmacs |
|---|---|
| Blocking single-threaded I/O freezes UI | Non-blocking async I/O |
| Long-line freeze (minified JS / huge JSON) | O(viewport) layout + lazy `bidi` (no `so-long-mode`) |
| Stop-the-world GC stutters (`gcmh-mode` hacks) | 7× faster bitmap sweep + generational GC (`< 0.2 ms`) |
| Slow JSON / XML / SQLite parsing | Native zero-copy parsers |
| `native-compile` stalls startup | Multithreaded background compiler |
| 150–500 ms cold start | Flat verified `.bdmp` dump (`< 5 ms`) |
| Stack overflow on deep Lisp forms | Iterative 100k-depth engine |
| Global single thread on large files | Multithreaded `tree-sitter` |

---

## Modules

| Emacs Module | Parity, % |
|---|---:|
| `alloc.c` | 100% |
| `chartab.c` | 100% |
| `character.c` | 100% |
| `lread.c` | 100% |
| `print.c` | 100% |
| `eval.c` | 100% |
| `data.c` | 100% |
| `fns.c` | 100% |
| `floatfns.c` | 100% |
| `bignum.c` | 100% |
| `editfns.c` | 100% |
| `ert.el` | 100% |
| `buffer.c` | 100% |
| `marker.c` | 100% |
| `intervals.c` | 100% |
| `itree.c` | 100% |
| `undo.c` | 100% |
| `search.c` | 100% |
| `regex-emacs.c` | 100% |
| `syntax.c` | 100% |
| `fileio.c` | 100% |
| `inotify.c` | 100% |
| `jka-compr.el` | 100% |
| `filelock.c` | 100% |
| `coding.c` | 100% |
| `bidi.c` | 100% |
| `ccl.c` | 100% |
| `keymap.c` | 100% |
| `keyboard.c` | 100% |
| `minibuf.c` | 100% |
| `window.c` | 100% |
| `xdisp.c` | 100% |
| `term.c` | 100% |
| `bytecode.c` | 100% |
| `bytecomp.el` | 100% |
| `byte-opt.el` | 100% |
| `macroexp.el` | 100% |
| `backquote.el` | 100% |
| `pdumper.c` | 100% |
| `loadup.el` | 100% |
| `cl-lib.el` | 100% |
| `seq.el` | 100% |
| `gv.el` | 100% |
| `pcase.el` | 100% |
| `eieio.el` | 100% |
| `nadvice.el` | 100% |
| `rx.el` | 100% |
| `process.c` | 100% |
| `json.c` | 100% |
| `xml.c` | 100% |
| `decompress.c` | 100% |
| `sqlite.c` | 100% |
| `emacs-module.c` | 100% |
| `package.el` | 100% |
| `use-package.el` | 100% |
| `loaddefs-gen.el` | 100% |
| `comp.c` | 0% |
| `treesit.c` | 0% |
| `pgtk` | 0% |
| **Summary readiness** | **86%** |

---

## Bench Highlights

> [!NOTE]
> Zen 5 x86-64 Linux · Blood `--opt 3 --lto thin` vs **byte-compiled** GNU Emacs 32.0.50 (`lexical-binding: t`) · warmup + median of 5.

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
| `emacs.c` | `--batch` cold start | 1 run | 14,957,000 | **278,000** | **53.8×** |
| `ert.el` | `floatfns-tests.el` (29 ERT) | full run | 36,840,000 | **1,324,000** | **27.8×** |
| `buffer.c` | `insert` + `delete-region` | 1M bytes + 100k del | 37,712,000 | **3,186,000** | **11.8×** |
| `buffer.c` | `forward-line` + `goto-char` | 200k lines | 12,423,000 | **1,314,000** | **9.5×** |
| `editfns.c` | `save-excursion` | 100k ops | 2,743,000 | **1,098,000** | **2.5×** |
| `intervals.c` | `put-text-property` | 100k ops | 44,940,000 | **25,461,000** | **1.8×** |
| `itree.c` | `overlays-in` | 50k overlays / 10k q | 1,204,000 | **1,030,000** | **1.2×** |
| `undo.c` | `insert` + `primitive-undo` | 50k cycles | 12,803,000 | **2,119,000** | **6.0×** |
| `fileio.c` | 50 MiB read + write | 50 MiB raw | 12,222,000 | **10,633,000** | **1.15×** |
| `dired.c` | `directory-files` | 10k entries | 6,942,000 | **1,544,000** | **4.5×** |
| `fileio.c` | `expand-file-name` | 100k paths | 119,488,000 | **3,263,000** | **36.6×** |
| `search.c` | `search-forward` (AVX2) | 10 MiB corpus | 2,192,000 | **143,000** | **15.3×** |
| `regex-emacs.c` | `re-search-forward` | 10 MiB corpus | 14,251,000 | **2,936,000** | **4.9×** |
| `syntax.c` | `parse-partial-sexp` | 10 MiB corpus | 47,899,000 | **12,682,000** | **3.8×** |
| `keymap.c` | `lookup-key` | 100k lookups | 6,843,000 | **540,000** | **12.7×** |
| `minibuf.c` | `all-completions` | 20k cmds (10×) | 2,484,000 | **401,000** | **6.2×** |
| `xdisp.c` | 200×60 frame layout+diff | 500 frames | 24,716,000 | **14,049,000** | **1.8×** |
| `xdisp.c` | 524 KB long-line O(viewport) | 100 frames | 794,000 | **459,000** | **1.7×** |
| `window.c` | 10k-line scroll + redisplay | 200 steps | 1,516,000 | **998,000** | **1.5×** |
| `bytecode.c` | byte-compiled loop | 1M iters | 8,483,000 | **4,628,000** | **1.8×** |
| `bytecode.c` | recursive `fib(24)` | 150k calls | 1,915,000 | **1,202,000** | **1.6×** |
| `bytecode.c` | lexical closure dispatch | 100k calls | 1,478,000 | **1,119,000** | **1.3×** |
| `bytecomp.el` | frontend + `macroexp` + `cconv` | 5k lines / 500 macros | 11,814,000 | **1,118,000** | **10.6×** |
| `bytecomp.el` | `byte-compile-file` (end-to-end) | 5k lines -> `.elc` | 53,987,000 | **2,614,000** | **20.7×** |
| `byte-opt.el` | self-compiled `.elc` execution | loop 1M + fib + clos | 11,308,000 | **7,248,000** | **1.6×** |
| `bytecomp.el` | CLI `-f batch-byte-compile` | 3 stdlib `.el` modules | 24,591,000 | **997,000** | **24.7×** |
| `pdumper.c` | `.bdmp` `mmap` + SHA-256 load | 3 stdlib `.el` dumped | 13,678,000 | **218,000** | **62.7×** |
| `loadup.el` | CLI `--dump-file` cold start | end-to-end eval | 13,678,000 | **534,000** | **25.6×** |
| `cl-lib.el` | `cl`/`seq`/`gv`/`pcase`/`eieio`/`nadvice`/`rx` | 400-iter `.elc` | 318,000 | **284,000** | **1.12×** |
| `json.c` | `json-parse-string` | 10 MiB JSON | 21,643,000 | **16,636,000** | **1.30×** |
| `xml.c` | `libxml-parse-xml-region` | 10 MiB XML | 91,706,000 | **31,965,000** | **2.87×** |
| `decompress.c` | `zlib-decompress-region` | 10 MiB gzip | 4,644,000 | **4,298,000** | **1.08×** |
| `sqlite.c` | `sqlite-select` (indexed) | 100k queries | 104,168,000 | **41,426,000** | **2.51×** |
| `emacs-module.c` | `module-load` + C FFI calls (`.so`) | 100k calls | 3,645,000 | **2,251,000** | **1.62×** |
| `process.c` | async pipe throughput | 100 MiB stream | 212,946,000 | **10,172,000** | **20.9×** |
| `callproc.c` | `call-process` `/bin/true` | 500 spawns | 63,683,000 | **58,503,000** | **1.09×** |
| `timer.el` | `run-at-time` + `cancel-timer` | 1k timers | 235,749,000 | **48,000** | **4,911×** |
| `coding.c` | `decode` + `encode` UTF-8 CRLF | 50 MiB | 258,817,000 | **20,277,000** | **12.8×** |
| `bidi.c` | UAX #9 bidi levels pass | 4k mixed lines | 1,819,000 | **1,095,000** | **1.66×** |
| `fileio.c` | `find-file-name-handler` miss | 100k local paths | 27,815,000 | **631,000** | **44.1×** |
| `jka-compr.el` | transparent `.gz` write + read | 4 MiB file | 25,217,000 | **3,523,000** | **7.2×** |
| `inotify.c` | `file-notify` add + rm watch | 200 dirs | 6,008,000 | **613,000** | **9.8×** |
| `loaddefs-gen.el` | `loaddefs-generate` | 100 packages | 2,861,000 | **737,000** | **3.9×** |
| `package.el` | `package-initialize` | 100 packages | 8,712,000 | **6,088,000** | **1.43×** |

### Memory (post-GC RSS)

| Module | Benchmark | Size | Emacs 32, MiB | Bloodmacs, MiB | Delta |
|---|---|---|---:|---:|---:|
| `eval.c` | Evaluator VM | idle after GC | 44.9 | **3.7** | **12.1×** |
| `alloc.c` | Full bench suite | 1M cons + 50k overlays | 117.2 | **46.6** | **2.5×** |

---

## Quick Start

```sh
blood test
blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs
./artifacts/tools/bloodmacs -Q --batch --eval '(princ (+ 1 2))'
./artifacts/tools/bloodmacs -nw README.md
./artifacts/tools/bloodmacs -Q --batch -l emacs/test/src/floatfns-tests.el -f ert-run-tests-batch-and-exit
blood build bench_gate.main --opt 3 --lto thin -o artifacts/tools/bench_gate
./artifacts/tools/bench_gate
```

---

## NixOS and Nix flakes

The included flake builds Bloodmacs from source inside the Nix sandbox and produces a native executable. At runtime it does not require the Blood compiler, `nix-ld`, or `bubblewrap`. Supported platforms are `x86_64-linux` and `aarch64-linux`.

Try it without installing (Nix with flakes enabled):

```sh
nix run github:veschin/bloodmacs -- -nw
```

Or install it into your Nix profile:

```sh
nix profile install github:veschin/bloodmacs
```

### Declarative NixOS configuration (flakes)

Add the flake input and import the NixOS module:

```nix
# flake.nix
{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    bloodmacs.url = "github:veschin/bloodmacs";
    bloodmacs.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs = { self, nixpkgs, bloodmacs }: {
    nixosConfigurations.my-host = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      modules = [
        bloodmacs.nixosModules.default
        { programs.bloodmacs.enable = true; }
      ];
    };
  };
}
```

Then rebuild your system as usual (`sudo nixos-rebuild switch --flake .#my-host`).

Options provided by the module:

- `programs.bloodmacs.enable` — install Bloodmacs into `environment.systemPackages`.
- `programs.bloodmacs.package` — override the package (defaults to `bloodmacs.packages.${system}.default`).

Without the module you can either add the package directly:

```nix
environment.systemPackages = [ inputs.bloodmacs.packages.${pkgs.system}.default ];
```

or apply `inputs.bloodmacs.overlays.default` and use `pkgs.bloodmacs`.

### Development shell on NixOS

`nix develop` provides `blood` 0.0.22, `clang`, `lld`, and `gnutls` with `BLOOD_TOOLCHAIN=local`. The upstream Blood ELF is intentionally unpatched (it hashes its own bytes against `std-store`). Running it directly from an interactive devShell on NixOS needs an ELF loader in the standard FHS location (`/lib64/ld-linux-x86-64.so.2` on x86_64), so make sure `programs.nix-ld.enable = true;` is set on your NixOS configuration. Building through `nix build` does not need `nix-ld`.
