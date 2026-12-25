# src: emacs/src/lread.c; emacs/src/print.c; emacs/src/editfns.c (Fformat); emacs/src/character.c
# tests: emacs/test/src/lread-tests.el; emacs/test/src/print-tests.el; emacs/test/src/editfns-tests.el
Feature: P0.A-04 Zero-copy `[u8]` Reader, `Bytes` Printer, `format` и компактный Unicode
  @bad @P0
  Scenario: Обрыв входа, битый синтаксис, неверная метка #n=/#n# или raw-байты/суррогаты
    Given незакрытые скобки/строки, битые escape, невалидные #n#, raw-байты и суррогаты
    When выполняются read-from-string, prin1-to-string и format
    Then неверный тип ошибки, паника UTF-8 или подмена байтов на U+FFFD
    And invariant: ошибки и сырые байты строк 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Глубокая вложенность 10000+ переполняет нативный стек 8 МБ
    Given список глубины 10000 и 100000 при ulimit -s 8192
    When выполняются чтение и печать
    Then stack overflow или рекурсивный обход
    And invariant: reader и printer итеративны, 10000 читается < 3,625 мс и печатает 20001 символ
  @bad @P0
  Scenario: Циклические графы и print-circle/print-level/print-length искажают вывод
    Given графы с разделяемыми поддеревьями и циклами через cons/vector/record
    When печатаются с print-circle=t/nil, print-level и print-length
    Then зацикливание, неверная нумерация #1=/#1# или O(N^2)
    And invariant: вывод 1:1 с оракулом, детектор циклов O(N)
  @bad @P0
  Scenario: format расходится по спецификаторам %s/%S/%d/%x/%o/%e/%f/%g/%c или позиционным %2$s
    Given сложные формат-строки, флаги ширины/точности, нехватка/неверный тип аргументов
    When вызывается format
    Then форматирование или условие ошибки отличается от оракула
    And invariant: вывод и ошибки format 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Скорость reader/printer/format/Unicode или RSS >= порога
    Given bench-gate по всем 6 кейсам чтения/печати/format/Unicode/deep10k
    When сравниваются нс/оп и RSS против GNU Emacs C
    Then любой замер >= 1,0x vs C или RSS >= 30 МиБ
    And invariant: все 6 замеров строго < 1,0x vs C, нет 2МБ-монолита unicode_names
  @happy @P0
  Scenario: Zero-copy `[u8]` Reader, `Bytes` Printer, `format` и компактный Unicode — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/lread-tests.el; emacs/test/src/print-tests.el; emacs/test/src/editfns-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Reader, printer, format и компактный Unicode проходят 1:1 тесты, deep10k и строго `< 1,0x` против C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
