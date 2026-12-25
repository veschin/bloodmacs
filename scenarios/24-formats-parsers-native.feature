# src: emacs/src/json.c; emacs/src/xml.c; emacs/src/decompress.c; emacs/src/sqlite.c
# tests: emacs/test/src/json-tests.el; emacs/test/src/xml-tests.el; emacs/test/src/decompress-tests.el; emacs/test/src/sqlite-tests.el
Feature: P1-24 Нативные форматы на Blood `std`/`pkg`: JSON, XML, zlib/gzip, SQLite под Elisp API
  @bad @P1
  Scenario: Битый JSON/XML/gzip или SQL-ошибка оставляет незакрытую транзакцию/утечку
    Given невалидный JSON, глубокая вложенность, битый gzip, заблокированная БД
    When вызываются json/xml/zlib/sqlite примитивы
    Then паника, утечка хэндла БД или расхождение условия ошибки
    And invariant: json-parse-error/sqlite-error и очистка ресурсов 1:1 с оракулом
  @bad @P1
  Scenario: Неверные опции :object-type/:array-type/:null-object/:false-object в JSON
    Given все комбинации опций json-parse-string и json-serialize
    When выполняются парсинг и сериализация
    Then тип объектов или сериализация nil/:json-false расходится
    And invariant: все комбинации опций 1:1 с json-tests.el
  @bad @P1
  Scenario: Скорость JSON/XML/zlib/SQLite >= 1,0x vs GNU Emacs C
    Given bench-gate на 10МБ JSON/XML/gzip и 100k SQLite select
    When сравниваются время и RSS против GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: все 4 подсистемы строго < 1,0x vs GNU Emacs
  @bad @P1
  Scenario: Ретроспектива и профилирование (P1-24)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-11 после пары 23–24: аудит файловых handlers и парсеров, профиль JSON/SQLite/file-notify vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1
  Scenario: Нативные форматы на Blood `std`/`pkg`: JSON, XML, zlib/gzip, SQLite под Elisp API — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/json-tests.el; emacs/test/src/xml-tests.el; emacs/test/src/decompress-tests.el; emacs/test/src/sqlite-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then JSON, XML, zlib и SQLite на Blood проходят ERT 1:1 и быстрее C-связок GNU Emacs.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
