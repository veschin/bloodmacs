# src: emacs/src/fileio.c; emacs/src/inotify.c; emacs/lisp/filenotify.el; emacs/lisp/jka-cmpr-hook.el
# tests: emacs/test/lisp/filenotify-tests.el; emacs/test/lisp/jka-compr-tests.el; emacs/test/lisp/net/tramp-tests.el
Feature: P1-23 Полный файловый слой: `file-name-handlers`, TRAMP-примитивы, `file-notify` и архивы
  @bad @P1
  Scenario: Рекурсивный file-name-handler или игнорирование inhibit-file-name-handlers
    Given обработчик вызывает базовую операцию с inhibit-file-name-operation
    When вызывается insert-file-contents / file-exists-p
    Then бесконечная рекурсия или пропуск обработчика
    And invariant: диспетчеризация и inhibit-переменные 1:1 с GNU Emacs 32.0.50
  @bad @P1
  Scenario: Утечка watch-дескрипторов file-notify при удалении каталога
    Given 1000 watches и удаление отслеживаемого каталога
    When вызываются file-notify-add-watch / rm-watch
    Then утечка inotify fd или потеря события
    And invariant: 0 утечек watch fd, события 1:1 с filenotify-tests.el
  @bad @P1
  Scenario: Сбой записи в .gz или удалённый путь портит исходник
    Given ошибка сжатия или обрыв канала при write-region через handler
    When выполняется сохранение
    Then исходный архив повреждён
    And invariant: ошибка возвращена по контракту, исходник цел
  @happy @P1
  Scenario: Полный файловый слой: `file-name-handlers`, TRAMP-примитивы, `file-notify` и архивы — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/lisp/filenotify-tests.el; emacs/test/lisp/jka-compr-tests.el; emacs/test/lisp/net/tramp-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Полный файловый слой, handlers и `file-notify` проходят ERT и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
