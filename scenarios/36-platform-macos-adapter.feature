# src: emacs/src/nsterm.m; nsfns.m; macfont.m; kqueue.c
# tests: платформенные тесты macOS (Retina, keymaps, IME, kqueue, Doom macOS)
Feature: P3-36 Адаптер macOS (тонкие хуки к `pkg/ui` + `pkg/objc`, Retina/Metal, `kqueue`, `.app`)
  @bad @P1 @P3
  Scenario: Неверные модификаторы Command/Option, IME или масштаб Retina
    Given ввод с IME/dead-keys, перенос окна между Retina и обычным экраном
    When выполняются ввод и перерисовка
    Then потеря символов, мыльный шрифт или crash AppKit
    And invariant: ввод, IME и рендеринг 1:1 с GNU Emacs macOS
  @bad @P1 @P3
  Scenario: Старт или скролл на macOS >= 1,0x vs GNU Emacs NS
    Given bench-gate на macOS
    When сравниваются время и RSS против GNU Emacs NS
    Then замер >= 1,0x vs C
    And invariant: все замеры < 1,0x vs GNU Emacs macOS
  @bad @P1 @P3
  Scenario: Ретроспектива и профилирование (P3-36)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-17 после пары 35–36: аудит P2 упаковки и macOS-адаптера, проверка отсутствия платформенного мусора в ядре.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1 @P3
  Scenario: Адаптер macOS (тонкие хуки к `pkg/ui` + `pkg/objc`, Retina/Metal, `kqueue`, `.app`) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (платформенные тесты macOS (Retina, keymaps, IME, kqueue, Doom macOS))
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then macOS-сборка `bloodmacs` проходит платформенные тесты и быстрее GNU Emacs NS.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
