# src: emacs/src/frame.c; emacs/src/window.c; emacs/src/dispnew.c; emacs/src/xdisp.c; emacs/src/term.c
# tests: emacs/test/src/window-tests.el; emacs/test/src/xdisp-tests.el
Feature: P0.C-18 Терминальный бэкенд (`pkg/terminal`), окна/фреймы и 1-`write` дифф-redisplay
  @bad @P0
  Scenario: Аварийный выход, ошибка mode-line или SIGWINCH оставляет сломанный терминал
    Given ошибка в mode-line-format, ресайз 1x1..300x100 и SIGTERM/error
    When выполняется redisplay и выход процесса
    Then termios не восстановлен, падение на 1x1 или бесконечный redraw
    And invariant: defer всегда восстанавливает termios, окно 1x1 не падает
  @bad @P0
  Scenario: Широкие CJK/emoji, combining и invisible/display свойства сбивают курсор
    Given буфер с CJK, combining, табами, invisible и display-строками
    When выполняется redisplay и позиционирование курсора
    Then курсор съезжает или расходится с desired matrix
    And invariant: ширина колонок, курсор и видимый текст 1:1 с оракулом
  @bad @P0
  Scenario: Нарушение инвариантов дерева окон при split/delete/balance
    Given серия split-window/delete-window на малом фрейме
    When пересчитываются размеры и window-point
    Then отрицательный размер окна или потеря selected-window
    And invariant: сумма размеров окон равна фрейму, selected-window всегда живое
  @bad @P0
  Scenario: Скорость кадра или число write/аллокаций хуже GNU Emacs C
    Given bench-gate на 1000 кадров 200x60 и скролл + strace/alloc audit
    When сравниваются время кадра, syscalls и аллокации с GNU Emacs C
    Then кадр >= 1,0x vs C, >1 write на кадр или heap allocs в стабильном кадре
    And invariant: кадр < 1,0x vs C, 1 write на кадр, @budget(max_heap_allocs: 0)
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.C-18)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-8 после пары 17–18: аудит командного цикла и TTY redisplay, профиль кадра и latency ввода vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Терминальный бэкенд (`pkg/terminal`), окна/фреймы и 1-`write` дифф-redisplay — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/window-tests.el; emacs/test/src/xdisp-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Окна, фреймы и 1-`write` дифф-redisplay в TTY стабильны, чисты и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
