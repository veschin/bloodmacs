# src: emacs/src/process.c; emacs/src/callproc.c; emacs/src/gnutls.c; emacs/lisp/emacs-lisp/timer.el
# tests: emacs/test/src/process-tests.el; emacs/test/src/callproc-tests.el; emacs/test/lisp/emacs-lisp/timer-tests.el
Feature: P1-21 Процессы, PTY (`pkg/pty`), пайпы, сокеты (`Poll`/`Uring`), системный TLS и таймеры
  @bad @P1
  Scenario: Зомби-процесс, утечка FD или потеря sentinel при обрыве PTY/сокета
    Given массовый spawn/SIGKILL дочерних процессов и RST на сокете
    When вызываются delete-process, signal-process, accept-process-output
    Then остаётся зомби, утекает FD или sentinel не вызван
    And invariant: все дети reaped, 0 утечек FD, sentinel 1:1 с оракулом
  @bad @P1
  Scenario: Ошибка в process-filter или таймере ломает цикл событий
    Given исключение внутри фильтра процесса или повторяющегося таймера
    When приходят данные из пайпа и тикает таймер
    Then событийный цикл падает или зависает
    And invariant: ошибка изолирована 1:1 с оракулом, остальные процессы/таймеры работают
  @bad @P1
  Scenario: Невалидный TLS-сертификат или неблокирующий connect-таймаут
    Given просроченный/недоверенный сертификат и таймаут сокета
    When вызывается open-network-stream / gnutls-negotiate
    Then тихий пропуск битого сертификата или зависание UI
    And invariant: проверка сертификата и ошибки TLS 1:1 с GNU Emacs 32.0.50
  @bad @P1
  Scenario: Пропускная способность pipe/PTY или spawn >= 1,0x vs GNU Emacs C
    Given bench-gate на 100МБ pipe/PTY и 500 call-process
    When сравниваются время, CPU и RSS с GNU Emacs C
    Then замеры >= 1,0x vs C
    And invariant: pipe, PTY, сеть и таймеры строго < 1,0x vs C
  @happy @P1
  Scenario: Процессы, PTY (`pkg/pty`), пайпы, сокеты (`Poll`/`Uring`), системный TLS и таймеры — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/process-tests.el; emacs/test/src/callproc-tests.el; emacs/test/lisp/emacs-lisp/timer-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Процессы, PTY, сеть, системный TLS и таймеры проходят ERT, не текут FD/зомби и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
