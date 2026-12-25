# src: emacs/src/buffer.c; emacs/src/insdel.c; emacs/src/marker.c; emacs/src/editfns.c
# tests: emacs/test/src/buffer-tests.el; emacs/test/src/editfns-tests.el
Feature: P0.C-13 Буферный движок: gap-buffer, raw multibyte/unibyte байты и маркеры
  @bad @P0
  Scenario: Рассинхронизация charpos/bytepos на multibyte, combining или raw-byte тексте
    Given смешанные ASCII, UTF-8, combining и raw-байты
    When выполняются insert, delete-region, goto-char и string-as-unibyte/multibyte
    Then charpos не соответствует bytepos или рвётся символ
    And invariant: инвариант charpos<->bytepos и целостность байтов сохраняются после каждой правки
  @bad @P0
  Scenario: Неверный сдвиг маркеров при вставке в точку маркера или kill-buffer
    Given маркеры с insertion-type nil/t в точке правки и при удалении буфера
    When выполняются insert, delete-region, kill-buffer
    Then маркер сместился неверно или указывает на убитый буфер
    And invariant: позиции маркеров и очистка при kill-buffer 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: save-excursion не восстанавливает буфер или point при signal/throw
    Given вложенные save-excursion с ошибкой внутри тела
    When выбрасывается signal/throw
    Then текущий буфер или point испорчены
    And invariant: текущий буфер и point восстановлены 1:1 с оракулом
  @bad @P0
  Scenario: 1M вставок/удалений или forward-line >= 1,0x vs GNU Emacs C
    Given bench-gate на 1M вставок, удалений, перемещений gap и forward-line
    When сравниваются время и RSS против GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: все операции буфера строго < 1,0x vs C, RSS <= C
  @happy @P0
  Scenario: Буферный движок: gap-buffer, raw multibyte/unibyte байты и маркеры — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/buffer-tests.el; emacs/test/src/editfns-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Буферный движок и маркеры проходят `buffer`/`editfns` ERT и быстрее GNU Emacs C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
