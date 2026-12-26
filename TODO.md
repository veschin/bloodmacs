# TODO — bloodmacs (честный план после полного аудита 2026-12-26)

> **Жёсткие правила (см. `.agents/skills/bloodmacs-integrity/SKILL.md` и `AGENTS.md`):**
> 1. **Нет `subr` в живом `./artifacts/tools/bloodmacs` = задача НЕ закрыта.** Юнит-тесты отдельных Blood-библиотек не закрывают гейт.
> 2. **Никаких фейковых `compat/` и макетов.** Все встроенные Lisp-библиотеки грузятся из настоящего `emacs/lisp/`; Doom тестируется ТОЛЬКО на реальном немодифицированном Doom Emacs.
> 3. **Процент готовности в `README.md` считается автоматически** скриптом `scripts/parity_report.sh` по реальным тестам `emacs/test/`.

---

## Подтверждённый фундамент (P0.A + P0.C.core — реальное ядро Elisp/VM/Compiler)

- [x] 01 Оракул, TDD-корпус, стенд 1:1 и каркас сборки -- `tasks/01-oracle-tdd.md`
- [x] 02 8Б tagged Value (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate` -- `tasks/02-value-slabs-gc-benchgate.md`
- [x] 03 Символы с битовыми флагами, Obarray, `hash-table`, `char-table` и `purecopy` -- `tasks/03-symbols-obarray-tables.md`
- [x] 04 Zero-copy `[u8]` Reader, `Bytes` Printer, `format` и компактный Unicode *(долечить 6 багов ридера на `emacs/test/src/` в Фазе 1)* -- `tasks/04-reader-printer-format.md`
- [x] 05 Гибридный zero-alloc вычислитель, `lex_stack`/`specpdl` и единый `HandlerStack` *(починить таймаут `eval-tests.el` в Фазе 1)* -- `tasks/05-evaluator-control-hybrid.md`
- [x] 06 Базовые встроенные функции C-ядра (`data`, `fns`, `arith`, списки, векторы, строки) -- `tasks/06-core-subrs-builtins.md`
- [x] 07 Макросы, backquote, `macroexp`, `load`/`require`/`autoload` и `load-history` -- `tasks/07-macros-load-env.md`
- [x] 08 CLI `--batch`/`--eval` и базовый выход MVP-1 (`floatfns-tests.el` 29/29 PASS) -- `tasks/08-cli-batch-mvp1-gate.md`
- [x] 09 Байткод-VM (опкоды Emacs 32, общий `HandlerStack`) и `.elc` loader -- `tasks/09-bytecode-vm-elc-loader.md`
- [x] 10 Нативный Blood-фронтенд компилятора Elisp: macroexp, `cconv` и IR -- `tasks/10-compiler-frontend-cconv.md`
- [x] 11 Кодогенерация байткода, оптимизатор (`byte-opt`) и атомарный `.elc` эмиттер -- `tasks/11-compiler-codegen-opt-elc.md`
- [x] 12 Двусторонний `.elc` Gate (`Blood <-> Emacs 32`) и CLI `batch-byte-compile` -- `tasks/12-compiler-cross-elc-mvp2-gate.md`

---

## Фаза 0 — Санитарная чистка и честный аудит (закрыта)

- [x] P0-CLEAN Удаление `compat/`, откат ветки 28 (`stdlib_el/`), удаление 11 untracked-папок, рефлексия в скиллы/AGENTS.md, честный `scripts/parity_report.sh`, чистка `bench_gate` и `README.md`.

---

## Фаза 1 — Архитектурная развязка + починка ридера и `eval-tests.el` (закрыта)

- [x] P1-ARCH Развязка циклического графа пакетов: единый пакет `core/` (`runtime` + `editor` + `os` + `text` + `ui` + `libs` + `abi`), `HostState` с GC-рутингом на `Vm`, живой диспетчер `sid >= 600` (первые 32 host-subr: буферы, keymaps, `getenv`, предикаты).
- [x] P1-READ Починены все 4 бага ридера (`#("str" ...)` propertized strings, `#[...]` closures, `#^[...]` char-tables, `#&N"..."` bool-vectors, `#s(hash-table ...)`, Unicode `\N{...}`): **`read_syntax=0` на всех 49/49 `emacs/test/src/*-tests.el`**.
- [x] P1-EVAL Добавлен Floyd cycle detection в `let`/`let*` (`timeout=0` на всех 49/49 `emacs/test/src/*-tests.el`).

---

## Фаза 2 — Подключение написанных Blood-движков к Elisp VM (закрыта: 753 живых `subr`, 43/44 реальных `emacs/lisp/` грузятся без `compat/`)

> Все 10 подсистем подключены к живому Elisp VM (`core/host_{editor,os,ui,libs}.blood`), GC-рутинг и OClosure/keyword `sort`/реальный `call-process` работают из `./artifacts/tools/bloodmacs`, `blood lint` = 0 warnings, `54/54` core-тестов PASS. Полный паритет `emacs/test/src/*-tests.el` дожимается в Фазе 3 после реального `loadup.el` + дефолтного `.bdmp`.

- [x] 13 Подключить `editor/buffer` + `marker` к VM (`get-buffer-create`, `insert`, `delete-region`, `point`, `goto-char`, `buffer-substring`, buffer-locals, `save-excursion`/`save-restriction`/`save-current-buffer`) -- `tasks/13-buffer-gap-markers.md`
- [x] 14 Подключить `editor/intervals` + `overlay` + `undo` к VM (`put-text-property`, `make-overlay`, `overlays-in`, `narrow-to-region`, `undo-boundary`) -- `tasks/14-textprops-overlays-undo.md`
- [x] 15 Подключить `editor/search` + `regex` + `syntax` + `casefiddle` к VM (`search-forward`, `re-search-forward`, `string-match`, `string-search`, `match-data`, `replace-match`, `parse-partial-sexp`, `string-to-syntax`, `standard-case-table`) -- `tasks/15-search-regex-syntax.md`
- [x] 16 Подключить `os/fileio` + `filelock` + `sys` к VM (`insert-file-contents`, `write-region`, `directory-files`, `file-attributes`, `set-file-modes`, `default-file-modes`, `current-time`, `locate-file-internal`) -- `tasks/16-files-codings-os-core.md`
- [x] 17 Подключить `ui/keymap` + `keyboard` + `minibuf` к VM (`make-sparse-keymap`, `define-key`, `lookup-key`, `try-completion`, `all-completions`, `read-from-minibuffer`, `interactive`, `read`, `obarray-make`, `mapatoms`) -- `tasks/17-command-loop-keymaps-minibuffer.md`
- [x] 21 Подключить `os/process` + `timers` к VM (реальный OS `call-process`, `call-process-region`, `make-process`, `start-process`, `process-*`, `run-at-time`, `cancel-timer`) -- `tasks/21-process-pty-net-tls-timers.md`
- [x] 22 Подключить `text/coding_full` + `unicode_props` + charset/coding к VM (`encode-coding-string`, `decode-coding-string`, `char-width`, `charset-plist`, `define-coding-system-internal`) -- `tasks/22-codings-unicode-ccl-locales.md`
- [x] 23 Подключить `os/file_handlers` + `notify` к VM (`find-file-name-handler`, `file-notify-add-watch`, `file-notify-rm-watch`, `file-notify-valid-p`) -- `tasks/23-full-file-layer-tramp-notify.md`
- [x] 24 Подключить `libs/{json,xml,zlib,sqlite}` к VM (`json-parse-string`, `libxml-parse-xml-region`, `zlib-decompress-region`, `sqlite-open`/`sqlite-select`; реальные `xml-tests.el` и `decompress-tests.el` PASS) -- `tasks/24-formats-parsers-native.md`
- [x] 25 Подключить `abi/module` к VM (`module-load`, `module-function-p`, `user-ptrp`) -- `tasks/25-dynamic-modules-abi.md`

---

## Фаза 3 — Настоящий `emacs/lisp/loadup.el` и полный дамп `.bdmp` (следующая — активна!)

- [ ] 19 [unreviewed] Реальная загрузка штатного `emacs/lisp/loadup.el` (108 файлов GNU Emacs 32: `subr`, `simple`, `files`, `keymap`, `custom`, `mule`, `faces`, `cl-preloaded`, `startup`...) и дамп полного состояния в `bloodmacs.bdmp` -- `tasks/19-bootstrap-dump-p0-exit.md`
- [ ] 20 [unreviewed] Верификация штатных `cl-lib`, `seq`, `gv`, `pcase`, `eieio`, `nadvice`, `rx` напрямую из `emacs/lisp/` (БЕЗ `compat/`) на реальных `emacs/test/lisp/emacs-lisp/*.el` -- `tasks/20-extended-core-libs.md`
- [ ] 26 [unreviewed] Верификация штатных `package.el`, `use-package`, `loaddefs-gen.el` + реального `straight.el` напрямую из `emacs/lisp/` (БЕЗ `compat/`) -- `tasks/26-packages-ecosystem.md`

---

## Фаза 4 — Настоящий интерактивный `bloodmacs -nw` поверх живого `Emacs`/`Vm`

- [ ] 18 [unreviewed] Выкинуть хардкодный блокнот из `cli/tty_app.blood`; связать `bloodmacs -nw` с живым `Emacs`/`Vm`, реальным `command-loop`, keymaps, минибуфером (`M-x`, `C-x C-f`, `M-:`), `faces` и `ui/redisplay` -- `tasks/18-tty-terminal-redisplay.md`

---

## Фаза 5 — ЧЕСТНЫЙ Gate 27: НАСТОЯЩИЙ немодифицированный Doom Emacs

- [ ] 27 [unreviewed] Реальный немодифицированный Doom Emacs (`EMACS=./artifacts/tools/bloodmacs bin/doom sync`, `bin/doom doctor`, интерактивный `bloodmacs -nw` на реальном `DOOMDIR`, честный subprocess `bench-gate < 1.0x` vs GNU Emacs 32) -- `tasks/27-doom-emacs-unmodified.md`

---

## Фаза 6 — Заморожено строго ДО закрытия реального Gate 27 (живого Doom)

- [ ] 28 Порт реально горячих Lisp-библиотек ядра на Blood (по профилю живого Doom, подключённых в VM) -- `tasks/28-port-hot-core-lisp-libs-blood.md`
- [ ] 29 Отладка (`edebug`/`ert`/`profiler`) и выход P1 -- `tasks/29-debug-ert-profiler-p1-exit.md`
- [ ] 30 Настоящий Linux GUI (реальный Wayland/X11 + рендер шрифтов, не пустые структуры) -- `tasks/30-unified-gui-pkg-ui-linux.md`
- [ ] 31 Настоящая нативная компиляция Elisp (`comp` API) -- `tasks/31-native-compilation-comp-api.md`
- [ ] 32 Порт горячих режимов и приложений (Org, Dired, VC, Calc) -- `tasks/32-port-modes-and-apps-blood.md`
- [ ] 33 Демон (`--daemon`), `emacsclient` и утилиты `lib-src` -- `tasks/33-daemon-client-libsrc-blood.md`
- [ ] 34 Полный паритет P2: весь корпус `emacs/test/` (6 914 ERT) + Doom TTY/GUI -- `tasks/34-full-parity-p2.md`
- [ ] 35 PGO/LTO оптимизация, упаковка и миграция -- `tasks/35-pgo-packaging-migration-p2-exit.md`
- [ ] 36–39 macOS/Windows адаптеры, `treesit`/потоки/D-Bus/медиа, финальный cutover -- `tasks/36..39`
