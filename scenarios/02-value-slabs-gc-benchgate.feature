# src: emacs/src/lisp.h; emacs/src/alloc.c; emacs/src/data.c; emacs/src/bignum.c; emacs/src/floatfns.c
# tests: emacs/test/src/alloc-tests.el; emacs/test/src/data-tests.el; emacs/test/src/floatfns-tests.el
Feature: P0.A-02 8Б tagged Value (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate`
  @bad @P0
  Scenario: Границы 62-битного fixnum [-2^61, 2^61-1] переполняются или теряют знак
    Given граничные fixnum MOST_POSITIVE_FIXNUM (2^61-1) и MOST_NEGATIVE_FIXNUM (-2^61)
    When выполняются упаковка/распаковка, сложение, вычитание, умножение и унарный минус
    Then потеря бита знака, неверный диапазон или отсутствие промоута в bignum
    And invariant: диапазон 62-bit fixnum и промоут/демоут fixnum<->bignum 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Некорректное округление bignum->float или -0.0/NaN в eq/eql/equal
    Given большие bignum, -0.0, +0.0, Inf и разные NaN
    When выполняются big_to_f64 и сравнения eq/eql/equal
    Then округление ties-to-even или семантика eq/eql расходится с оракулом
    And invariant: big_to_f64 и eq/eql/equal 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: O(N) аллокация, порча интрузивного freelist или падение при OOM/alloc_budget
    Given 1M циклов alloc/gc/free и жёсткий лимит alloc_budget
    When пул переиспользует слоты и упирается в OOM
    Then линейный рост времени аллокации, UAF или паника вместо memory-full
    And invariant: аллокация O(1), живые корни не повреждены, OOM даёт memory-full
  @bad @P0
  Scenario: Слабые ссылки и финализаторы нарушают порядок фаз GC
    Given циклический граф с weak-table и финализатором, оживляющим объект
    When запускается полный цикл GC
    Then живой объект собран, финализатор вызван дважды или weak-запись не очищена
    And invariant: финализаторы выполняются ровно раз до очистки weak-таблиц
  @bad @P0
  Scenario: bench-gate пропускает медленный код или замер >= 1,0x vs GNU Emacs C
    Given запуск bench-gate на alloc 1M cons, car/cdr и GC + planted slow test
    When сравниваются Blood (--opt 3 --lto thin) и GNU Emacs C
    Then bench-gate возвращает 0 на замедленном коде или реальный замер >= 1,0x vs C
    And invariant: bench-gate валит с exit 2 при >= 1,0x; все реальные замеры < 1,0x vs C, @budget(max_heap_allocs: 0) на car/cdr
  @happy @P0
  Scenario: 8Б tagged Value (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate` — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/alloc-tests.el; emacs/test/src/data-tests.el; emacs/test/src/floatfns-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then 8Б `Value` (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate` проходят 1:1 тесты и строго `< 1,0x` против C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
