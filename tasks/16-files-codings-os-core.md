---
id: "16"
title: "Файлы, базовые кодировки, атомарная запись (`fsync`+rename), lock/backup и ОС-слой"
priority: "P0"
status: unreviewed
depends_on: ["G13"]
gate_out: "G16"
tz: ["FR-05", "NFR-01", "NFR-03", "NFR-04", "NFR-05", "NFR-09", "NFR-10"]
scenarios: ["scenarios/16-files-codings-os-core.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["os/fileio.blood", "os/coding_core.blood", "os/filelock.blood", "os/sys.blood", "tests/os-files"]
---

## Outcome

Ядро файлового и ОС-слоя на сервисах Blood (`std.sys.Fs`, `std.sys.Env`, `std.sys.Clock`, линейные `std.os.Fd` + `defer close`): `insert-file-contents`, `write-region`, `expand-file-name`, `file-truename`, `file-attributes`, `directory-files`, `make-directory`, `delete-file`, базовые кодировки (`utf-8`, `raw-text`, `no-conversion`, LF/CRLF/CR), атомарная запись (`tmp + SyncMode.Stable + rename`), `filelock` (`.#lock`), backup и autosave. *(Параллельно с `14–15`!)*

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/src/fileio.c; emacs/src/dired.c; emacs/src/filelock.c; emacs/src/coding.c`
- **Эталонные ERT-тесты:** `emacs/test/src/fileio-tests.el; emacs/test/src/filelock-tests.el; emacs/test/src/dired-tests.el`
- **Архитектура, data flow и перф-бюджет:** Zero-copy чтение в gap-buffer (`Fs.read`/`mmap_ro_fd`); линейные `Fd` гарантируют 0 утечек дескрипторов на уровне типов Blood; отказы (`ENOSPC`/`EACCES`/`ELOOP`) тестируются на `MemFs` и tmpfs. Бюджет (`bench-gate`): 50МБ file I/O, `directory-files` 10k, `expand-file-name` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: read-only каталог, ENOSPC или обрыв при write-region -> выполняется сохранение буфера; then исходник обрезан/испорчен или утёк FD; invariant: исходник и backup целы, file-error 1:1 с оракулом, 0 утечек FD.
- Bad path: цикл симлинков, битый UTF-8 при insert-file-contents, CRLF/LF -> вызываются file-truename и insert-file-contents; then бесконечный цикл или потеря сырых байтов; invariant: сырые байты сохраняются без потерь, ошибки 1:1 с оракулом.
- Bad path: два процесса правят один файл и аварийный выход владельца lock -> проверяется lock-buffer / unlock-buffer; then чужой файл перезаписан молча или мёртвый lock не распознаётся; invariant: протокол .#lock 1:1 с GNU Emacs 32.0.50.
- Bad path: bench-gate на 50МБ insert-file-contents/write-region и directory-files 10k -> сравниваются время, syscalls и RSS с GNU Emacs C; then любой замер >= 1,0x vs C; invariant: файловые операции строго < 1,0x vs C, 0 утечек FD.
- Retro: RETRO-7 после пары 15–16: аудит поиска/regex/файлов, профиль 10МБ regex и 50МБ file I/O против C.
- Happy path: Файлы, базовые кодировки, атомарная запись и блокировки проходят ERT и быстрее C.

## Exit gate

G16: `fileio`/`filelock`/`dired` ERT зелёные, отказы ENOSPC/read-only пройдены, `bench-gate` < 1,0x vs C, RETRO-7 (15–16).

## Verification evidence


- `Evidence: ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood check && blood lint os/ editor/{gap,buffer}.blood tests/os-files/ scripts/bench_gate/ && blood test | ok: check, 0 lint findings, 122/122 PASS (12 Task 16 tests incl. SimDisk/SimFs deterministic ENOSPC & EIO preserving BOTH original & backup with 0 temp leftovers, 0 FD leaks, raw bytes 0x00..0xFF 0 U+FFFD, mixed-EOL detect_eol, symlink loops/dangling, bidirectional Emacs 32 .#lock + spoiled-dir parity) | Zen 5 Linux`
- `Evidence: BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate && ./artifacts/tools/bench_gate --planted-slow | 38/38 PASS (file_io_50mb=10.6ms vs 12.2ms [86% / 1.15x], dir_files_10k=1.54ms vs 6.94ms [22% / 4.5x], expand_fname_100k=3.26ms vs 119.5ms [2% / 36.6x], post_gc_rss=46.5 MiB vs 117.2 MiB); --planted-slow exit 2 | 2 consecutive clean passes`
- `Evidence: Independent RDD Review (2988731f REJECT 4 Major + 6 Minor -> all 10 fixed -> 2988731f VERDICT: ACCEPT) | 0 Critical, 0 Major, 0 Minor remaining | merged --no-ff`
- blood check && blood lint && blood test && ./artifacts/tools/bench_gate | 122/122 PASS, 0 lint, 38/38 bench_gate PASS (file_io_50mb 74%, dir_files_10k 24%, expand_fname_100k 2%, RSS 44.5 vs 115.9 MiB), SimFs ENOSPC+EIO & Emacs 32 .#lock interop PASS, Review 2988731f ACCEPT | Zen 5 Linux, 2 clean passes

