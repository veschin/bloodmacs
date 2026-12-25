# src: emacs/lisp/loadup.el; emacs/lisp/startup.el; emacs/src/pdumper.c; emacs/src/emacs.c
# tests: emacs/test/src/pdumper-tests.el; emacs/test/lisp/startup-tests.el; emacs/test/lisp/emacs-lisp/bytecomp-tests.el; весь P0 ERT
Feature: P0.C-19 Bootstrap (`loadup.el`), быстрый дамп `.bdmp`, буферные `bytecomp-tests` и выход P0 (MVP-3)
  @bad @P0
  Scenario: Битый, обрезанный или чужой файл .bdmp при старте
    Given повреждённый или от другой сборки файл .bdmp
    When запускается bloodmacs
    Then crash, UB или тихое чтение битой памяти
    And invariant: контрольная сумма и версия отклоняют битый дамп с чистой диагностикой/fallback
  @bad @P0
  Scenario: Ошибка в пользовательском init.el или циклический loadup
    Given init.el с ошибкой при -nw и --debug-init
    When запускается bloodmacs
    Then редактор падает вместо управляемого TTY или портит файлы
    And invariant: ошибка репортится 1:1 с оракулом, TTY управляем
  @bad @P0
  Scenario: Любой тест P0 (включая bytecomp-tests.el с буферами) или bench-gate >= 1,0x vs C
    Given полный приёмочный прогон P0 (batch + compiler + TTY editor)
    When сравниваются bloodmacs и oracle emacs
    Then есть красный ERT или любой замер >= 1,0x vs C
    And invariant: P0 не закрывается до 100% зелёных ERT P0 и bench-gate exit 0
  @happy @P0
  Scenario: Bootstrap (`loadup.el`), быстрый дамп `.bdmp`, буферные `bytecomp-tests` и выход P0 (MVP-3) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/pdumper-tests.el; emacs/test/lisp/startup-tests.el; emacs/test/lisp/emacs-lisp/bytecomp-tests.el; весь P0 ERT)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then **MVP-3 / Выход P0**: полноценный TTY-редактор и компилятор Elisp на Blood, строго быстрее GNU Emacs C по всем метрикам.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
