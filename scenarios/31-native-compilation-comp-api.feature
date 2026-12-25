# src: emacs/src/comp.c; emacs/lisp/emacs-lisp/comp.el; comp-cstr.el
# tests: emacs/test/src/comp-tests.el; emacs/test/lisp/emacs-lisp/comp-tests.el
Feature: P2-31 Нативная компиляция Elisp и `comp` API (`native-compile-async` на `PoolTasks`)
  @bad @P1 @P2
  Scenario: Гонка двух процессов или kill -9 портит кэш eln
    Given два параллельных native-compile-async на один .el и обрыв одного kill -9
    When выполняется сборка и загрузка из кэша
    Then битый артефакт в кэше, crash или зависший воркер
    And invariant: запись атомарна, битый артефакт отвергнут, fallback на байткод
  @bad @P1 @P2
  Scenario: Нативная функция расходится с байткодом или обходит advice/trampoline
    Given fset, advice-add, signal/throw и переполнение fixnum->bignum в native-коде
    When вызывается скомпилированная функция
    Then неверный результат или обход advice
    And invariant: семантика 1:1 с байткодом и GNU Emacs 32.0.50
  @bad @P1 @P2
  Scenario: Время native-compile или скорость нативного Elisp >= 1,0x vs libgccjit
    Given bench-gate comp-tests и вычислительных циклов против GNU Emacs native-comp
    When сравниваются время компиляции, исполнения и RSS
    Then замер >= 1,0x vs Emacs native-comp
    And invariant: компиляция и исполнение строго < 1,0x vs GNU Emacs
  @happy @P1 @P2
  Scenario: Нативная компиляция Elisp и `comp` API (`native-compile-async` на `PoolTasks`) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/comp-tests.el; emacs/test/lisp/emacs-lisp/comp-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Нативная компиляция Elisp и `comp` API безопасны, конкурентны и быстрее `libgccjit`.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
