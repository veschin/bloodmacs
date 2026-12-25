# src: emacs/src/search.c; emacs/src/regex-emacs.c; emacs/src/syntax.c; emacs/src/casefiddle.c; emacs/src/casetab.c
# tests: emacs/test/src/search-tests.el; emacs/test/src/regex-emacs-tests.el; emacs/test/src/syntax-tests.el; emacs/test/src/casefiddle-tests.el
Feature: P0.C-15 Поиск (SIMD `u8x32`), Emacs-регулярки, синтаксис и регистр
  @bad @P0
  Scenario: Катастрофический backtracking, битый паттерн или QUIT внутри regex
    Given некорректный регэксп, глубокий backtracking и взведённый quit-flag
    When вызывается re-search-forward / string-match
    Then invalid-regexp расходится, переполнен стек или QUIT не срабатывает
    And invariant: ошибки, лимит памяти и реакция на QUIT 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Неверные match-data, Unicode case-folding или replace-match с FIXEDCASE/LITERAL
    Given группы захвата, Unicode case-folding (ß/İ/кириллица) и save-match-data
    When выполняются string-match, re-search и replace-match
    Then группы, регистр или match-data расходятся с оракулом
    And invariant: match-data, регистр и замена 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Ошибки parse-partial-sexp на комментариях, строках и 2-символьных флагах
    Given вложенные комментарии, escape-символы, syntax-propertize
    When вызываются scan-sexps, scan-lists и parse-partial-sexp
    Then состояние парсера или scan-error отличается от оракула
    And invariant: все 10 полей состояния parse-partial-sexp и scan-error 1:1 с оракулом
  @bad @P0
  Scenario: Поиск, regex или parse-partial-sexp >= 1,0x vs GNU Emacs C
    Given bench-gate на 10МБ файле: search-forward, re-search-forward, parse-partial-sexp
    When сравниваются время и RSS против GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: все операции поиска и синтаксиса строго < 1,0x vs C
  @happy @P0
  Scenario: Поиск (SIMD `u8x32`), Emacs-регулярки, синтаксис и регистр — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/search-tests.el; emacs/test/src/regex-emacs-tests.el; emacs/test/src/syntax-tests.el; emacs/test/src/casefiddle-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Поиск (SIMD), Emacs-регулярки, синтаксис и регистр проходят ERT 1:1 и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
