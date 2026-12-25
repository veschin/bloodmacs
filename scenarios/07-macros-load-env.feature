# src: emacs/src/lread.c; emacs/src/eval.c; emacs/lisp/emacs-lisp/macroexp.el; emacs/lisp/emacs-lisp/backquote.el
# tests: emacs/test/src/lread-tests.el; emacs/test/lisp/emacs-lisp/macroexp-tests.el; emacs/test/lisp/emacs-lisp/backquote-tests.el
Feature: P0.A-07 Макросы, backquote, `macroexp`, `load`/`require`/`autoload` и `load-history`
  @bad @P0
  Scenario: Ошибка или циклический require оставляет полузагруженную feature или битый load-history
    Given отсутствующий файл, цикл A->B->A или ошибка посередине файла
    When выполняются load и require
    Then feature помечена загруженной или load-history повреждён
    And invariant: ошибка 1:1 с оракулом, полузагруженного состояния нет
  @bad @P0
  Scenario: Неверный выбор .el vs .elc при load-prefer-newer и load-suffixes
    Given пара .el/.elc с разными mtime при load-prefer-newer nil/t
    When вызывается load
    Then загружается не тот файл или нарушен порядок load-path
    And invariant: выбор файла и mtime-логика 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Бесконечное раскрытие макроса или сбой autoload
    Given рекурсивный defmacro и autoload на отсутствующий/битый файл
    When выполняется macroexpand или вызов autoload
    Then зависание, stack overflow или порча autoload-определения
    And invariant: лимит/ошибка и сохранность autoload 1:1 с оракулом
  @bad @P0
  Scenario: Скорость load и macroexpand >= 1,0x vs GNU Emacs C
    Given bench-gate загрузки и раскрытия макросов на реальных файлах emacs/lisp/emacs-lisp/
    When сравнивается время с GNU Emacs C
    Then Blood >= 1,0x vs C
    And invariant: load и macroexpand строго < 1,0x vs C
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.A-07)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-3 после пары 06–07: профиль примитивов, `load` и `macroexpand` против C, устранение всех аллокаций.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Макросы, backquote, `macroexp`, `load`/`require`/`autoload` и `load-history` — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/lread-tests.el; emacs/test/lisp/emacs-lisp/macroexp-tests.el; emacs/test/lisp/emacs-lisp/backquote-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Макросы, backquote, `load`/`require`/`autoload` и `load-history` совпадают с оракулом и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
