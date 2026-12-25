# src: emacs/src/lread.c; emacs/src/fns.c; emacs/src/chartab.c; emacs/src/data.c
# tests: emacs/test/src/fns-tests.el; emacs/test/src/chartab-tests.el; emacs/test/src/data-tests.el
Feature: P0.A-03 Символы с битовыми флагами, Obarray, `hash-table`, `char-table` и `purecopy`
  @bad @P0
  Scenario: Нарушен статус константы, keyword или uninterned-символа
    Given set на nil/t/:kw и unintern символа с живыми ссылками
    When выполняются set, makunbound, intern-soft и unintern
    Then константа изменена или живая ссылка на uninterned сломана
    And invariant: setting-constant 1:1 с оракулом, uninterned-ячейка жива пока достижима
  @bad @P0
  Scenario: Коллизии, циклические ключи и слабые режимы hash-table расходятся с оракулом
    Given hash-table с eq/eql/equal, циклами и weakness key/value/key-or-value/key-and-value
    When выполняются puthash/gethash/remhash/maphash и GC
    Then бесконечный цикл, неверный хэш или сбой при rehash
    And invariant: семантика равенства, rehash и слабость 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Перекрытие диапазонов, parent-наследование и extra-slots в char-table
    Given char-table с parent, перекрывающимися диапазонами и границами 0..MAX_CHAR
    When выполняются set-char-table-range, char-table-range и map-char-table
    Then неверный приоритет диапазонов или пропуск выхода за MAX_CHAR
    And invariant: диапазоны, наследование и ошибки 1:1 с оракулом
  @bad @P0
  Scenario: Перфоманс таблиц или проверка флагов символа >= 1,0x vs C
    Given bench-gate на intern, gethash/puthash 100k и char-table range
    When сравниваются Blood и GNU Emacs C
    Then любой замер >= 1,0x vs C или используются Set<str>
    And invariant: все замеры < 1,0x vs C, все флаги символов — битовые маски
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.A-03)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-1 после пары 02–03: аудит пулов/GC/таблиц, `blood profile --alloc` и `bench-gate` против C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Символы с битовыми флагами, Obarray, `hash-table`, `char-table` и `purecopy` — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/fns-tests.el; emacs/test/src/chartab-tests.el; emacs/test/src/data-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Символы, obarray, hash-table и char-table проходят 1:1 тесты и строго `< 1,0x` против C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
