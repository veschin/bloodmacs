---
id: "21"
title: "Процессы, PTY (`pkg/pty`), пайпы, сокеты (`Poll`/`Uring`), системный TLS и таймеры"
priority: "P1"
status: unreviewed
depends_on: ["G19"]
gate_out: "G21"
tz: ["FR-05", "NFR-01", "NFR-03", "NFR-04", "NFR-05", "NFR-10"]
scenarios: ["scenarios/21-process-pty-net-tls-timers.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["os/process.blood", "os/pty.blood", "os/net.blood", "os/timers.blood", "tests/os-process-net"]
---

## Outcome

Подпроцессы (`call-process`, `start-process`, `make-process`), PTY (`pkg/pty`), пайпы, TCP/UDP/Unix сокеты (`std.sys.Poll`/`Uring`), системный TLS через FFI (GnuTLS/OpenSSL — Blood TLS unaudited!), process filters/sentinels, `accept-process-output` и таймеры (`run-at-time`, `run-with-idle-timer`, `cancel-timer`). *(Параллельно с `20`!)*

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/src/process.c; emacs/src/callproc.c; emacs/src/gnutls.c; emacs/lisp/emacs-lisp/timer.el`
- **Эталонные ERT-тесты:** `emacs/test/src/process-tests.el; emacs/test/src/callproc-tests.el; emacs/test/lisp/emacs-lisp/timer-tests.el`
- **Архитектура, data flow и перф-бюджет:** Единый событийный цикл `std.sys.Poll` без busy-wait; линейные `Fd` исключают утечки дескрипторов; проверенный системный TLS по правилу `blood-lang`. Бюджет (`bench-gate`): 100МБ через pipe/PTY, 500 `call-process` и точность таймеров строго `< 1,0x` vs GNU Emacs C, 0 зомби и 0 утечек FD.

## Subtasks

- Bad path: массовый spawn/SIGKILL дочерних процессов и RST на сокете -> вызываются delete-process, signal-process, accept-process-output; then остаётся зомби, утекает FD или sentinel не вызван; invariant: все дети reaped, 0 утечек FD, sentinel 1:1 с оракулом.
- Bad path: исключение внутри фильтра процесса или повторяющегося таймера -> приходят данные из пайпа и тикает таймер; then событийный цикл падает или зависает; invariant: ошибка изолирована 1:1 с оракулом, остальные процессы/таймеры работают.
- Bad path: просроченный/недоверенный сертификат и таймаут сокета -> вызывается open-network-stream / gnutls-negotiate; then тихий пропуск битого сертификата или зависание UI; invariant: проверка сертификата и ошибки TLS 1:1 с GNU Emacs 32.0.50.
- Bad path: bench-gate на 100МБ pipe/PTY и 500 call-process -> сравниваются время, CPU и RSS с GNU Emacs C; then замеры >= 1,0x vs C; invariant: pipe, PTY, сеть и таймеры строго < 1,0x vs C.
- Happy path: Процессы, PTY, сеть, системный TLS и таймеры проходят ERT, не текут FD/зомби и быстрее C.

## Exit gate

G21: `process`/`callproc`/`timer` ERT зелёные, 0 зомби/FD leaks, `bench-gate` < 1,0x vs C, ревью и 2 чистых прохода.

## Verification evidence


- `os/process.blood`, `os/pty.blood`, `os/net.blood`, `os/timers.blood`, `os/package.blood`, `tests/os-process-net/os_process_net_tests.blood`: non-blocking `std.sys.Poll` subprocesses, POSIX PTY (`TIOCSWINSZ`/`TIOCGWINSZ`, `termios` ECHO, `SIGKILL`/`SIGHUP`), `SIGPIPE` parent ignore + child `SPAWN_SETSIGDEF` reset, TCP/UDP/Unix sockets (async `.Connect`/`.Listen`, TCP RST), audited system `libgnutls` FFI (`gnutls_certificate_verify_peers3`, RFC 6066 SNI, `gnutls_record_check_pending`), binary-heap `TimerQueue` with freelist reclamation and exception isolation.
- Independent adversarial RDD audit (`8a2a6f90`): `VERDICT: ACCEPT` (all 7 Critical + 11 Major/Minor findings verified fixed).
- 2 consecutive clean passes: `blood check` ok, `0 lint findings`, `279/279` tests passed (`14/14` in `tests/os-process-net/`), `64/64 bench_gate PASS` (`proc_pipe_100mb`: `10.2 ms` vs `212.9 ms` = `4%` / 20.9× faster; `proc_call_500`: `58.5 ms` vs `63.7 ms` = `91%`; `proc_timers_1k`: `44 us` vs `229.7 ms` = `0%`; RSS `50.8 MiB` vs `119.2 MiB`, `--planted-slow` exit `2`, `leaked_tmp=0`).
- blood check && blood lint && blood test && bench_gate | 279/279 tests, 0 lint, 64/64 bench PASS (pipe=4%, call500=88%, timers=0%), VERDICT ACCEPT | none

