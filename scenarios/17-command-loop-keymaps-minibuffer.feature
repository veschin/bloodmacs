# src: emacs/src/keyboard.c; emacs/src/keymap.c; emacs/src/callint.c; emacs/src/minibuf.c
# tests: emacs/test/src/keymap-tests.el; emacs/test/src/minibuf-tests.el; emacs/test/src/keyboard-tests.el
Feature: P0.C-17 Командный цикл, keymaps, `interactive`, минибуфер и completion
  @bad @P0
  Scenario: Циклическая цепочка parent keymap или конфликт приоритетов карт
    Given keymap с циклом в set-keymap-parent и перекрывающиеся local/minor/overriding карты
    When вызывается lookup-key / key-binding
    Then зависание или неверный приоритет
    And invariant: цикл детектируется с ошибкой оракула, приоритет 1:1 с GNU Emacs 32
  @bad @P0
  Scenario: Ошибка или C-g (QUIT) внутри pre-command-hook, interactive или вложенного минибуфера
    Given исключение в хуке, отмена C-g внутри рекурсивного completing-read
    When командный цикл обрабатывает событие
    Then минибуфер зависает, recursion-depth не сброшен или редактор падает
    And invariant: командный цикл восстанавливается, minibuffer-depth и хуки 1:1 с оракулом
  @bad @P0
  Scenario: Неверные interactive-коды или сброс prefix-arg
    Given команды с interactive "p"/"P"/"r"/"s"/"f"/"b" и выражениями
    When вызывается call-interactively
    Then неверные аргументы или порча current-prefix-arg
    And invariant: аргументы и prefix-arg 1:1 с оракулом
  @bad @P0
  Scenario: Latency команды или completion >= 1,0x vs GNU Emacs C
    Given bench-gate на lookup-key 100k и all-completions 20k
    When сравнивается время с GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: lookup-key и completion строго < 1,0x vs C
  @happy @P0
  Scenario: Командный цикл, keymaps, `interactive`, минибуфер и completion — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/keymap-tests.el; emacs/test/src/minibuf-tests.el; emacs/test/src/keyboard-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Командный цикл, keymaps и минибуфер проходят ERT 1:1 и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
