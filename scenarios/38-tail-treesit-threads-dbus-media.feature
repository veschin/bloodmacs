# src: emacs/src/treesit.c; emacs/src/thread.c; emacs/src/dbusbind.c; emacs/src/sound.c
# tests: emacs/test/src/treesit-tests.el; emacs/test/src/thread-tests.el; emacs/test/lisp/net/dbus-tests.el
Feature: P3-38 Хвост возможностей: инкрементальный `treesit` (`pkg/tree_sitter`), потоки, D-Bus и медиа
  @bad @P1 @P3
  Scenario: Инкрементальная правка буфера рассинхронизирует дерево tree-sitter
    Given серия правок, narrowing и undo с активным treesit-парсером
    When вызываются treesit-node-at и treesit-query-capture
    Then устаревшие диапазоны узлов или crash парсера
    And invariant: инкрементальные диапазоны и запросы 1:1 с treesit-tests.el
  @bad @P1 @P3
  Scenario: Deadlock, гонка или необработанный сигнал в дочернем Elisp-потоке
    Given два потока с mutex/condvar и thread-signal
    When выполняются thread-join и переключение потоков
    Then deadlock без диагностики или порча кучи VM
    And invariant: поведение потоков и ошибок 1:1 с thread-tests.el, память безопасна
  @bad @P1 @P3
  Scenario: Отсутствие D-Bus/аудио или скорость treesit >= 1,0x vs GNU Emacs C
    Given отсутствующая шина D-Bus и bench-gate treesit на 50k строк
    When выполняются dbus и treesit-прогоны
    Then падение без D-Bus или treesit >= 1,0x vs C
    And invariant: ошибки D-Bus 1:1 с оракулом, treesit строго < 1,0x vs GNU Emacs C
  @bad @P1 @P3
  Scenario: Ретроспектива и профилирование (P3-38)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-18 после пары 37–38: аудит Windows-адаптера и хвоста (`treesit`/потоки), профили до/после vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1 @P3
  Scenario: Хвост возможностей: инкрементальный `treesit` (`pkg/tree_sitter`), потоки, D-Bus и медиа — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/treesit-tests.el; emacs/test/src/thread-tests.el; emacs/test/lisp/net/dbus-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then `treesit`, потоки, D-Bus и медиа проходят ERT 1:1 и быстрее GNU Emacs C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
