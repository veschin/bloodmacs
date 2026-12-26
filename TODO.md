# TODO — bloodmacs (финальная архитектура v2 после полного аудита 2026-12-25)

39 листовых задач в 6 рабочих MVP-вехах (P0.A → P0.B → P0.C → P1 → P2 → P3).
Ключевые инженерные решения (без оверинженерии):
1. **62-bit signed Fixnum** в 8-байтном `Value = u64` (`v & 3 == 2`, ровно `[-2^61, 2^61-1]`) + типизированные пулы (`Cons = 16 Б`, интрузивный O(1) freelist).
2. **Единая модель исполнения (`eval` + `VM`)**: общий `Vm`/`lex_stack`/`specpdl`/`HandlerStack` + гибридный `eval` (быстрая рекурсия до 256 -> ~50 нс, spill > 256 -> глубина 100k на 8 МБ стеке).
3. **Автоматический `bench-gate`** начиная с задачи `02`: `--opt 3 --lto thin`, медиана 5 запусков, **exit 2** при любом замере `>= 1,0x` vs GNU Emacs 32.0.50 или росте RSS. Порог достаточной производительности на P0: `<= 0,8x` vs C (при достижении порога и прохождении ревью задача закрывается без избыточной оптимизации).
4. **Ранний интерактивный редактор в P0**: порядок фаз `P0.A (01–08 пакетный режим)` -> `P0.B (13–18 терминальный редактор TTY)` -> `P0.C (09–12, 19 байт-код, компилятор и loadup.el)`.
5. **Правильный порядок P1**: асинхронный ввод-вывод + потоки (`21`), нативные парсеры (`24`), C-модули (`25`), пакеты (`26`), затем немодифицированный **Doom Emacs (`27`)** и порт горячих Lisp-библиотек (`28`) под защитой живого Doom и ERT.
6. **Один кросс-платформенный GUI (`pkg/ui`, `30`)** + тонкие адаптеры Linux/macOS/Windows вместо 7 legacy C-бэкендов; мёртвые Haiku/MS-DOS/Android/Xwidgets выведены из релизных блокеров.
7. **RETRO + профиль** после каждой пары задач; параллельные ветки DAG на непересекающихся файлах.

## P0.A — MVP-1: сверхбыстрый batch-рантайм Elisp (`bloodmacs --batch`, строго < 1,0x vs C)

- [x] 01 Оракул, TDD-корпус, стенд 1:1 и каркас сборки -- `tasks/01-oracle-tdd.md` -- no deps -> G01 -- `scenarios/01-oracle-tdd.feature`
- [x] 02 8Б tagged Value (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate` -- `tasks/02-value-slabs-gc-benchgate.md` -- G01 -> G02 -- `scenarios/02-value-slabs-gc-benchgate.feature`
- [x] 03 Символы с битовыми флагами, Obarray, `hash-table`, `char-table` и `purecopy` -- `tasks/03-symbols-obarray-tables.md` -- G02 -> G03 -- `scenarios/03-symbols-obarray-tables.feature`
- [x] 04 Zero-copy `[u8]` Reader, `Bytes` Printer, `format` и компактный Unicode -- `tasks/04-reader-printer-format.md` -- G03 -> G04 -- `scenarios/04-reader-printer-format.feature`
- [x] 05 Гибридный zero-alloc вычислитель, `lex_stack`/`specpdl` и единый `HandlerStack` -- `tasks/05-evaluator-control-hybrid.md` -- G04 -> G05 -- `scenarios/05-evaluator-control-hybrid.feature`
- [x] 06 Базовые встроенные функции C-ядра (`data`, `fns`, `arith`, списки, векторы, строки) -- `tasks/06-core-subrs-builtins.md` -- G05 -> G06 -- `scenarios/06-core-subrs-builtins.feature`
- [x] 07 Макросы, backquote, `macroexp`, `load`/`require`/`autoload` и `load-history` -- `tasks/07-macros-load-env.md` -- G06 -> G07 -- `scenarios/07-macros-load-env.feature`
- [x] 08 CLI `--batch`/`--eval` и выход MVP-1: реальные ERT оракула быстрее C -- `tasks/08-cli-batch-mvp1-gate.md` -- G07 -> G08 -- `scenarios/08-cli-batch-mvp1-gate.feature`

## P0.B — MVP-2: текстовый движок, ОС-слой и интерактивный TTY-редактор

- [x] 13 Буферный движок: gap-buffer, raw multibyte/unibyte байты и маркеры -- `tasks/13-buffer-gap-markers.md` -- G08 -> G13 -- `scenarios/13-buffer-gap-markers.feature`
- [x] 14 Text properties (interval tree), overlays (`itree`), narrowing, locals и undo -- `tasks/14-textprops-overlays-undo.md` -- G13 -> G14 -- `scenarios/14-textprops-overlays-undo.feature`
- [x] 15 Поиск (SIMD `u8x32`), Emacs-регулярки, синтаксис и регистр -- `tasks/15-search-regex-syntax.md` -- G14 -> G15 -- `scenarios/15-search-regex-syntax.feature`
- [x] 16 Файлы, базовые кодировки, атомарная запись (`fsync`+rename), lock/backup и ОС-слой -- `tasks/16-files-codings-os-core.md` -- G13 -> G16 -- `scenarios/16-files-codings-os-core.feature`
- [x] 17 Командный цикл, keymaps, `interactive`, минибуфер и completion -- `tasks/17-command-loop-keymaps-minibuffer.md` -- G15, G16 -> G17 -- `scenarios/17-command-loop-keymaps-minibuffer.feature`
- [x] 18 Терминальный бэкенд (`pkg/terminal`), окна/фреймы и 1-`write` дифф-redisplay -- `tasks/18-tty-terminal-redisplay.md` -- G17 -> G18 -- `scenarios/18-tty-terminal-redisplay.feature`

## P0.C — MVP-3: байткод-VM, нативный компилятор `.el <-> .elc` и `loadup.el` (выход P0)

- [x] 09 Байткод-VM (все опкоды Emacs 32, общий `HandlerStack`) и `.elc` loader -- `tasks/09-bytecode-vm-elc-loader.md` -- G08 -> G09 -- `scenarios/09-bytecode-vm-elc-loader.feature`
- [x] 10 Нативный Blood-фронтенд компилятора Elisp: macroexp, `cconv` и IR -- `tasks/10-compiler-frontend-cconv.md` -- G09 -> G10 -- `scenarios/10-compiler-frontend-cconv.feature`
- [x] 11 Кодогенерация байткода, оптимизатор (`byte-opt`) и атомарный `.elc` эмиттер -- `tasks/11-compiler-codegen-opt-elc.md` -- G10 -> G11 -- `scenarios/11-compiler-codegen-opt-elc.feature`
- [x] 12 Двусторонний `.elc` Gate (`Blood <-> Emacs 32`) и выход компилятора -- `tasks/12-compiler-cross-elc-mvp2-gate.md` -- G11 -> G12 -- `scenarios/12-compiler-cross-elc-mvp2-gate.feature`
- [x] 19 Bootstrap (`loadup.el`), быстрый дамп `.bdmp`, буферные `bytecomp-tests` и выход P0 (MVP-3) -- `tasks/19-bootstrap-dump-p0-exit.md` -- G12, G18 -> G19 -- `scenarios/19-bootstrap-dump-p0-exit.feature`

## P1 — MVP-4: экосистема, ABI-модули, немодифицированный Doom Emacs и порт горячего ядра Lisp

- [x] 20 Расширенные библиотеки Elisp (`cl-lib`, `seq`, `gv`, `pcase`, `eieio`, `nadvice`, `rx`) -- `tasks/20-extended-core-libs.md` -- G19 -> G20 -- `scenarios/20-extended-core-libs.feature`
- [x] 21 Процессы, PTY (`pkg/pty`), пайпы, сокеты (`Poll`/`Uring`), системный TLS и таймеры -- `tasks/21-process-pty-net-tls-timers.md` -- G19 -> G21 -- `scenarios/21-process-pty-net-tls-timers.feature`
- [ ] 22 Полные кодировки, Unicode (`bidi`/normalization/categories), CCL и локали -- `tasks/22-codings-unicode-ccl-locales.md` -- G20 -> G22 -- `scenarios/22-codings-unicode-ccl-locales.feature`
- [ ] 23 Полный файловый слой: `file-name-handlers`, TRAMP-примитивы, `file-notify` и архивы -- `tasks/23-full-file-layer-tramp-notify.md` -- G21, G22 -> G23 -- `scenarios/23-full-file-layer-tramp-notify.feature`
- [x] 24 Нативные форматы на Blood `std`/`pkg`: JSON, XML, zlib/gzip, SQLite под Elisp API -- `tasks/24-formats-parsers-native.md` -- G20 -> G24 -- `scenarios/24-formats-parsers-native.feature`
- [x] 25 Динамические модули C ABI (`emacs-module.h`) через Blood FFI -- `tasks/25-dynamic-modules-abi.md` -- G20 -> G25 -- `scenarios/25-dynamic-modules-abi.feature`
- [ ] 26 Пакеты: `package.el`, `use-package`, `straight.el`, `autoloads` и `load-path` -- `tasks/26-packages-ecosystem.md` -- G23, G24, G25 -> G26 -- `scenarios/26-packages-ecosystem.feature`
- [ ] 27 Doom Emacs без правок Doom: `install`/`sync`/`doctor` и модули (ДО порта Lisp!) -- `tasks/27-doom-emacs-unmodified.md` -- G26 -> G27 -- `scenarios/27-doom-emacs-unmodified.feature`
- [ ] 28 Порт горячих Lisp-библиотек ядра (`subr`/`simple`/`files`/`font-lock`/`url`) на Blood -- `tasks/28-port-hot-core-lisp-libs-blood.md` -- G27 -> G28 -- `scenarios/28-port-hot-core-lisp-libs-blood.feature`
- [ ] 29 Отладка (`edebug`/`ert`/`profiler`) и выход P1 (MVP-4) -- `tasks/29-debug-ert-profiler-p1-exit.md` -- G28 -> G29 -- `scenarios/29-debug-ert-profiler-p1-exit.feature`

## P2 — MVP-5: единый кросс-платформенный GUI (`pkg/ui`), native-comp, полный порт и упаковка

- [ ] 30 Единый кросс-платформенный GUI-слой (`pkg/ui`) + Linux (X11/Wayland) -- `tasks/30-unified-gui-pkg-ui-linux.md` -- G29 -> G30 -- `scenarios/30-unified-gui-pkg-ui-linux.feature`
- [ ] 31 Нативная компиляция Elisp и `comp` API (`native-compile-async` на `PoolTasks`) -- `tasks/31-native-compilation-comp-api.md` -- G29 -> G31 -- `scenarios/31-native-compilation-comp-api.feature`
- [ ] 32 Порт `progmodes`, `textmodes` и прикладных подсистем (Org, Dired, VC, Calc) на Blood -- `tasks/32-port-modes-and-apps-blood.md` -- G29 -> G32 -- `scenarios/32-port-modes-and-apps-blood.feature`
- [ ] 33 Демон (`--daemon`), `emacsclient` и утилиты `lib-src` на Blood -- `tasks/33-daemon-client-libsrc-blood.md` -- G30, G31 -> G33 -- `scenarios/33-daemon-client-libsrc-blood.feature`
- [ ] 34 Полный паритет P2: весь корпус `emacs/test/` (6914 ERT) + Doom TTY/GUI -- `tasks/34-full-parity-p2.md` -- G32, G33 -> G34 -- `scenarios/34-full-parity-p2.feature`
- [ ] 35 PGO/LTO оптимизация, упаковка, миграция конфигов и выход P2 (MVP-5) -- `tasks/35-pgo-packaging-migration-p2-exit.md` -- G34 -> G35 -- `scenarios/35-pgo-packaging-migration-p2-exit.feature`

## P3 — MVP-6: macOS/Windows адаптеры, хвост (`treesit`/потоки/D-Bus) и финальный cutover

- [ ] 36 Адаптер macOS (тонкие хуки к `pkg/ui` + `pkg/objc`, Retina/Metal, `kqueue`, `.app`) -- `tasks/36-platform-macos-adapter.md` -- G35 -> G36 -- `scenarios/36-platform-macos-adapter.feature`
- [ ] 37 Адаптер Windows (тонкие хуки к `pkg/ui`, ConPTY, пути Win32/UNC/UTF-16, `WSAPoll`) -- `tasks/37-platform-windows-adapter.md` -- G35 -> G37 -- `scenarios/37-platform-windows-adapter.feature`
- [ ] 38 Хвост возможностей: инкрементальный `treesit` (`pkg/tree_sitter`), потоки, D-Bus и медиа -- `tasks/38-tail-treesit-threads-dbus-media.md` -- G35 -> G38 -- `scenarios/38-tail-treesit-threads-dbus-media.feature`
- [ ] 39 Финальный аудит карточки, акт приёмки, вывод GNU Emacs и откат (MVP-6) -- `tasks/39-final-audit-cutover-rollback.md` -- G36, G37, G38 -> G39 -- `scenarios/39-final-audit-cutover-rollback.feature`
