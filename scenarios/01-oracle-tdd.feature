# src: emacs/configure.ac; emacs/test/; emacs/lisp/loadup.el
# tests: emacs/test/ (709 .el, 6914 ERT); emacs/test/src/; emacs/test/lib-src/
Feature: P0-01 Оракул, TDD-корпус, стенд 1:1 и каркас сборки
  @bad @P0
  Scenario: Оракул собран не из закреплённого дерева
    Given исходники emacs/ на commit 6e3df2a4b3e
    When бинарник собран из другого коммита или версия не 32.0.50
    Then гейт отклоняет оракул
    And invariant: хэш бинарника и дерева тестов совпадает с закреплённой записью
  @bad @P0
  Scenario: Тестовый корпус изменён
    Given замороженный снимок emacs/test
    When изменён, удалён или переформатирован любой существующий тест
    Then гейт TDD-корпуса падает
    And invariant: правки корпуса только новыми файлами вне замороженного дерева
  @bad @P0
  Scenario: Сборка требует сеть
    Given чистое окружение и отключённая сеть
    When запускается сборка или тест
    Then сборка падает до артефактов
    And invariant: только локальные закреплённые зависимости и Blood 0.0.22
  @bad @P0
  Scenario: Две сборки дают разный результат
    Given один вход и одно окружение
    When сборка запускается дважды
    Then хэши различаются и гейт падает
    And invariant: битовая воспроизводимость артефактов
  @bad @P0
  Scenario: Baseline оракула не записан
    Given эталон GNU Emacs 32.0.50
    When отсутствует golden-вывод, хэш корпуса или baseline перфоманса
    Then задачи P0 не открываются
    And invariant: все задачи ссылаются на один зафиксированный стенд
  @bad @P0
  Scenario: Runner скрывает падение теста
    Given заведомо падающий ERT-тест
    When runner возвращает код 0 или занижает число проверок
    Then гейт тестового раннера падает
    And invariant: код возврата и число ERT/assert совпадают с сырым прогоном
  @happy @P0
  Scenario: Стенд 1:1 и каркас готовы
    Given GNU Emacs 32.0.50 и замороженный emacs/test
    When запускаются baseline оракула и blood build/test офлайн
    Then записаны хэши, полный прогон, golden-выборки и baseline метрик
    And все 42 задачи получают доступ к оракулу и корпусу
