# src: emacs/src/profiler.c; emacs/src/eval.c (backtrace); emacs/lisp/emacs-lisp/edebug.el
# tests: emacs/test/src/profiler-tests.el; emacs/test/lisp/emacs-lisp/edebug-tests.el; весь non-GUI emacs/test/
Feature: P1-29 Отладка (`edebug`/`ert`/`profiler`) и выход P1 (MVP-4)
  @bad @P1
  Scenario: Включённый profiler или debug-on-error искажает вычисление или ломает стек
    Given рекурсия с profiler-start и debug-on-error=t
    When выполняются функции и ошибки
    Then профайлер падает, портит specpdl или даёт пустой отчёт
    And invariant: backtrace и profiler-report 1:1 с оракулом, 0 искажений семантики
  @bad @P1
  Scenario: Регрессия любого теста P0/P1 или bench-gate >= 1,0x на выходе P1
    Given полный сквозной прогон non-GUI emacs/test + Doom + пакеты + bench-gate
    When сравниваются bloodmacs и oracle emacs
    Then есть красный тест или любой замер >= 1,0x vs C
    And invariant: P1 не закрывается до 100% зелёных тестов и bench-gate exit 0
  @happy @P1
  Scenario: Отладка (`edebug`/`ert`/`profiler`) и выход P1 (MVP-4) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/profiler-tests.el; emacs/test/lisp/emacs-lisp/edebug-tests.el; весь non-GUI emacs/test/)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then **MVP-4 / Выход P1**: полный паритет non-GUI Elisp, пакетов, ABI-модулей и немодифицированного Doom быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
