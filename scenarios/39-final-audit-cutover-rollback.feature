# src: весь проект bloodmacs; card.json; TZ.md; docs/contracts/acceptance.md
# tests: полный аудит всех 39 задач, 6914 ERT, Doom (Linux/macOS/Win), полная матрица bench-gate и учение отката
Feature: P3-39 Финальный аудит карточки, акт приёмки, вывод GNU Emacs и откат (MVP-6)
  @bad @P1 @P3
  Scenario: Любое расхождение между продуктом и card.json / TZ.md / bench-gate
    Given финальная сверка всех сценариев, ограничений и бенчмарков
    When выполняется полный аудит
    Then найден незакрытый дефект, недоказанное требование или замер >= 1,0x vs C
    And invariant: каждое расхождение открывает P0-задачу и повторяет аудит; выпуск блокируется
  @bad @P1 @P3
  Scenario: Откат на GNU Emacs после переключения портит конфиги или кэш пользователя
    Given учебный cutover рабочего профиля на bloodmacs и откат обратно на GNU Emacs
    When выполняется процедура cutover -> rollback
    Then повреждён DOOMDIR, ~/.emacs.d или нечитаемы файлы
    And invariant: откат < 1 мин без потерь данных, артефакты оракула и evidence сохранены
  @happy @P1 @P3
  Scenario: Финальный аудит карточки, акт приёмки, вывод GNU Emacs и откат (MVP-6) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (полный аудит всех 39 задач, 6914 ERT, Doom (Linux/macOS/Win), полная матрица bench-gate и учение отката)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then **MVP-6 / Финальная приёмка**: `bloodmacs` полностью заменяет GNU Emacs 32.0.50 (Linux/macOS/Windows) со 100% совместимостью и `< 1,0x` скоростью на каждом замере.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
