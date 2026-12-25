# src: emacs/src/emacs-module.c; emacs/src/emacs-module.h.in; emacs/src/dynlib.c
# tests: emacs/test/data/emacs-module/mod-test.c; emacs/test/src/emacs-module-tests.el
Feature: P1-25 Динамические модули C ABI (`emacs-module.h`) через Blood FFI
  @bad @P1
  Scenario: Non-local exit из C-модуля или невалидный user_ptr/global_ref
    Given модуль вызывает non_local_exit_signal/throw или передаёт освобождённый ref
    When выполняется вызов функции модуля и GC
    Then утечка global_ref, UAF или потерянный сигнал
    And invariant: local refs освобождены, global refs отслеживаются GC, non-local exit 1:1 с оракулом
  @bad @P1
  Scenario: Модуль без plugin_is_GPL_compatible или с неверной версией ABI
    Given библиотека без символа GPL или с битым emacs_runtime
    When вызывается module-load
    Then crash dlopen или загрузка несовместимого модуля
    And invariant: module-load-failed / module-open-failed 1:1 с оракулом
  @bad @P1
  Scenario: Overhead FFI-вызова >= 1,0x vs GNU Emacs C
    Given bench-gate на 100k вызовов mod-test
    When сравнивается время с GNU Emacs C
    Then замер >= 1,0x vs C
    And invariant: время вызова модуля < 1,0x vs GNU Emacs C
  @happy @P1
  Scenario: Динамические модули C ABI (`emacs-module.h`) через Blood FFI — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/data/emacs-module/mod-test.c; emacs/test/src/emacs-module-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Существующие динамические C-модули (`mod-test.so` и внешние `.so`) работают 1:1 без перекомпиляции.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
