# src: emacs/src/w32.c; w32term.c; w32fns.c; w32proc.c
# tests: платформенные тесты Windows (пути, ConPTY, GUI, кодировки)
Feature: P3-37 Адаптер Windows (тонкие хуки к `pkg/ui`, ConPTY, пути Win32/UNC/UTF-16, `WSAPoll`)
  @bad @P1 @P3
  Scenario: Пути Windows (C:\, UNC, >260 символов, кириллица) или ConPTY работают неверно
    Given UNC-пути, длинные пути, не-ASCII и дочерние процессы в ConPTY
    When выполняются fileio и start-process на Windows
    Then обрезка пути, битая кодировка или зависание пайпа
    And invariant: пути и процессы 1:1 с GNU Emacs Windows
  @bad @P1 @P3
  Scenario: Производительность на Windows >= 1,0x vs GNU Emacs Windows
    Given bench-gate старта, file I/O и Win32 redisplay
    When сравниваются время и RSS против GNU Emacs Windows
    Then замер >= 1,0x vs C
    And invariant: все замеры < 1,0x vs GNU Emacs Windows
  @happy @P1 @P3
  Scenario: Адаптер Windows (тонкие хуки к `pkg/ui`, ConPTY, пути Win32/UNC/UTF-16, `WSAPoll`) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (платформенные тесты Windows (пути, ConPTY, GUI, кодировки))
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Windows-сборка `bloodmacs` проходит платформенные тесты и быстрее GNU Emacs Windows.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
