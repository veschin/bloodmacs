# src: emacs/src/xterm.c; xfns.c; pgtkterm.c; ftfont.c; image.c
# tests: emacs/test/src/image-tests.el; GUI/Xvfb интеграционные тесты фреймов, child-frame и Doom GUI
Feature: P2-30 Единый кросс-платформенный GUI-слой (`pkg/ui`) + Linux (X11/Wayland)
  @bad @P1 @P2
  Scenario: Отсутствующий DISPLAY/Wayland, битое изображение или разрыв с X11/Wayland
    Given запуск без DISPLAY, битый PNG/SVG и разрыв соединения
    When создаётся GUI-фрейм или грузится изображение
    Then segfault, потеря буферов или неверный fallback в TTY
    And invariant: ошибки и fallback/autosave 1:1 с оракулом
  @bad @P1 @P2
  Scenario: Смещение координат мыши, зависание clipboard или битые child-frames на HiDPI
    Given разный DPI, child-frame, copy/paste и быстрый ресайз
    When выполняются клики, clipboard и перерисовка
    Then координаты смещены или clipboard зависает
    And invariant: ввод, clipboard и child-frame 1:1 с GNU Emacs
  @bad @P1 @P2
  Scenario: GUI cold start или frame time >= 1,0x vs GNU Emacs C
    Given bench-gate cold GUI start и 1000 кадров скролла
    When сравниваются время и RSS против GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: GUI start, frame time и RSS строго < 1,0x vs C
  @bad @P1 @P2
  Scenario: Ретроспектива и профилирование (P2-30)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-14 на границе P1->P2 (29–30): аудит выхода P1 и архитектуры единого GUI, профиль GUI-кадров vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1 @P2
  Scenario: Единый кросс-платформенный GUI-слой (`pkg/ui`) + Linux (X11/Wayland) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/image-tests.el; GUI/Xvfb интеграционные тесты фреймов, child-frame и Doom GUI)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Единый GUI-слой на Blood + Linux (X11/Wayland) работает с фреймами/child-frames/Doom быстрее GNU Emacs C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
