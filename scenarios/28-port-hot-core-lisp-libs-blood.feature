# src: emacs/lisp/subr.el; simple.el; seq.el; files.el; window.el; faces.el; font-lock.el; url/
# tests: emacs/test/lisp/subr-tests.el; simple-tests.el; files-tests.el; faces-tests.el; font-lock-tests.el; url/; Doom smoke
Feature: P1-28 Порт горячих Lisp-библиотек ядра (`subr`/`simple`/`files`/`font-lock`/`url`) на Blood
  @bad @P1
  Scenario: Внешний пакет или Doom вешает advice/fset на портированную функцию Blood
    Given сторонний :around advice или fset поверх функции из subr/files/font-lock
    When вызывается функция напрямую и из других встроенных функций
    Then нативный вызов обходит advice/fset и ломает Doom/пакет
    And invariant: вызовы уважают symbol-function/advice и хуки 1:1 с GNU Emacs
  @bad @P1
  Scenario: Порт модуля вызывает регрессию в ERT или Doom Emacs
    Given прогон ERT + Doom sync/doctor/start после каждого портированного модуля
    When сравниваются результаты с G27 и оракулом
    Then хотя бы один ERT или сценарий Doom сломался
    And invariant: 0 регрессий в ERT и Doom Emacs
  @bad @P1
  Scenario: Порт модуля на Blood не дал реального ускорения
    Given bench-gate до/после порта на font-lock 50k, find-file, subr/seq и старте Doom
    When сравниваются время и RSS
    Then порт не быстрее байткода GNU Emacs (>= 1,0x)
    And invariant: каждый портированный модуль строго < 1,0x vs GNU Emacs (цель < 0,5x)
  @bad @P1
  Scenario: Ретроспектива и профилирование (P1-28)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-13 после пары 27–28: аудит Doom и портированных модулей Blood, профили старта Doom и `font-lock` vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1
  Scenario: Порт горячих Lisp-библиотек ядра (`subr`/`simple`/`files`/`font-lock`/`url`) на Blood — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/lisp/subr-tests.el; simple-tests.el; files-tests.el; faces-tests.el; font-lock-tests.el; url/; Doom smoke)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Горячие Lisp-библиотеки ядра портированы на Blood, уважают `advice`/Doom и радикально быстрее GNU Emacs.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
