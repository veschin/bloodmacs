# src: emacs/src/data.c; emacs/src/fns.c; emacs/src/floatfns.c; emacs/src/bignum.c
# tests: emacs/test/src/data-tests.el; emacs/test/src/fns-tests.el; emacs/test/src/floatfns-tests.el
Feature: P0.A-06 Базовые встроенные функции C-ядра (`data`, `fns`, `arith`, списки, векторы, строки)
  @bad @P0
  Scenario: Деструктивные операции (nconc, nreverse, sort, aset) на циклах или выходе за границы
    Given циклический список, improper list, индекс вне диапазона или неверный тип
    When вызываются nconc, nreverse, sort, nth, aref, aset, substring
    Then зависание, паника по индексу или неверный тип ошибки
    And invariant: circular-list/args-out-of-range/wrong-type-argument 1:1 с оракулом
  @bad @P0
  Scenario: Деление на ноль, сдвиги и смешанная арифметика fixnum/bignum/float
    Given 0, отрицательные сдвиги, bignum+float, Inf/NaN, mod/%/floor/ceiling/truncate/round
    When вызываются арифметические и математические примитивы
    Then trap компилятора Blood или расхождение округления/знака с оракулом
    And invariant: arith-error/range-error и округление 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: equal на глубоких и циклических графах
    Given два циклических графа cons/vector/string/hash-table
    When вызывается equal
    Then stack overflow или зависание
    And invariant: equal завершается за конечное время и 1:1 с оракулом
  @bad @P0
  Scenario: Скорость базовых примитивов >= 1,0x vs GNU Emacs C
    Given bench-gate на sort 10k, assq/memq, concat, mapcar и arith loop
    When сравниваются время и аллокации с GNU Emacs C
    Then любой примитив >= 1,0x vs C
    And invariant: все измеряемые примитивы строго < 1,0x vs C
  @happy @P0
  Scenario: Базовые встроенные функции C-ядра (`data`, `fns`, `arith`, списки, векторы, строки) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/data-tests.el; emacs/test/src/fns-tests.el; emacs/test/src/floatfns-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Базовые C-примитивы готовы, проходят дифф-тесты 1:1 и быстрее GNU Emacs C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
