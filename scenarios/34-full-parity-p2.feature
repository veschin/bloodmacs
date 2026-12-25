# src: emacs/test/ (709 .el, 6914 ERT)
# tests: весь замороженный корпус emacs/test/ + Doom TTY/GUI + пакеты
Feature: P2-34 Полный паритет P2: весь корпус `emacs/test/` (6914 ERT) + Doom TTY/GUI
  @bad @P1 @P2
  Scenario: Любое расхождение ERT или флакающий тест между байткодом, native-comp и оракулом
    Given 3 последовательных прогона всех 6914 ERT
    When сравниваются bloodmacs и oracle emacs
    Then есть хотя бы 1 unexpected failure или флак
    And invariant: 0 unexpected failures во всех 3 прогонах, 100% паритет с оракулом
  @bad @P1 @P2
  Scenario: Изменение замороженного корпуса emacs/test
    Given проверка corpus.sha256 против manifest.json
    When выполняется oracle verify
    Then хэш корпуса изменился
    And invariant: corpus.sha256 неизменен 1:1
  @bad @P1 @P2
  Scenario: Ретроспектива и профилирование (P2-34)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-16 после пары 33–34: аудит демона и полного паритета 6914 ERT, устранение всех хвостов перед упаковкой.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1 @P2
  Scenario: Полный паритет P2: весь корпус `emacs/test/` (6914 ERT) + Doom TTY/GUI — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (весь замороженный корпус emacs/test/ + Doom TTY/GUI + пакеты)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Полный паритет P2 на всех 6914 ERT и Doom TTY/GUI доказан.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
