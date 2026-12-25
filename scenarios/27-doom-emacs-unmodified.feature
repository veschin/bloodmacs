# src: внешний Doom Emacs (unmodified); emacs/lisp/startup.el; emacs/lisp/files.el; straight.el
# tests: doom doctor; doom sync; интеграционные тесты Doom TTY и модулей
Feature: P1-27 Doom Emacs без правок Doom: `install`/`sync`/`doctor` и модули (ДО порта Lisp!)
  @bad @P1
  Scenario: Обрыв сети/git во время doom sync или два параллельных doom sync
    Given прерывание sync посередине и конкурентный запуск второго sync
    When выполняется повторный doom sync
    Then битые пакеты не лечатся повторным sync или повреждён DOOMDIR
    And invariant: повторный doom sync восстанавливает рабочее состояние, DOOMDIR цел
  @bad @P1
  Scenario: Отсутствие native-comp API на этапе P1 ломает старт Doom
    Given запуск Doom без включённого comp/native-comp
    When выполняются doom sync и bloodmacs -nw
    Then Doom падает с void-function вместо байткод-режима
    And invariant: Doom стартует на байткоде с тем же поведением команд
  @bad @P1
  Scenario: Ошибка в init.el / модуле вешает TTY или портит DOOMDIR
    Given отсутствующий/битый DOOMDIR или ошибка init-хука
    When запускается Doom на bloodmacs
    Then файлы пользователя перезаписаны или TTY неуправляем
    And invariant: диагностика 1:1 с оракулом, файлы целы, TTY управляем
  @bad @P1
  Scenario: Старт Doom или doom sync >= 1,0x vs GNU Emacs C
    Given bench-gate doom sync и cold/warm старта Doom TTY на одном DOOMDIR
    When сравниваются время и RSS против GNU Emacs C
    Then замер >= 1,0x vs Emacs
    And invariant: старт Doom и doom sync строго < 1,0x vs GNU Emacs
  @happy @P1
  Scenario: Doom Emacs без правок Doom: `install`/`sync`/`doctor` и модули (ДО порта Lisp!) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (doom doctor; doom sync; интеграционные тесты Doom TTY и модулей)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Немодифицированный Doom Emacs устанавливается, синхронизируется и стартует на `bloodmacs` быстрее GNU Emacs.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
