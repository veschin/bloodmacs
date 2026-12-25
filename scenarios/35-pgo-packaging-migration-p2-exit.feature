# src: Makefile; packaging/; docs/contracts/perf.md
# tests: полная матрица bench-gate P0..P2 + тесты миграции и отката
Feature: P2-35 PGO/LTO оптимизация, упаковка, миграция конфигов и выход P2 (MVP-5)
  @bad @P1 @P2
  Scenario: Хотя бы один бенчмарк P0..P2 >= 1,0x vs GNU Emacs C или RSS выше C
    Given полная матрица bench-gate (прогрев, медиана 5 запусков)
    When сравниваются bloodmacs (PGO+LTO) и GNU Emacs 32.0.50
    Then любой замер >= 1,0x vs C
    And invariant: bench-gate exit 0: 100% замеров < 1,0x vs C, RSS <= C
  @bad @P1 @P2
  Scenario: Миграция ~/.emacs.d или DOOMDIR портит конфиги или ломает откат на GNU Emacs
    Given существующий профиль с custom.el, bookmarks, history и DOOMDIR
    When выполняется переключение на bloodmacs и откат обратно на GNU Emacs
    Then файлы повреждены или нечитаемы при откате
    And invariant: миграция не разрушает файлы, откат проходит чисто
  @happy @P1 @P2
  Scenario: PGO/LTO оптимизация, упаковка, миграция конфигов и выход P2 (MVP-5) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (полная матрица bench-gate P0..P2 + тесты миграции и отката)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then **MVP-5 / Выход P2**: упакованный, воспроизводимый, 100% совместимый Linux `bloodmacs` (TTY+GUI+native-comp+Doom) строго быстрее C везде.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
