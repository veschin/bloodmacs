# src: emacs/lisp/emacs-lisp/bytecomp.el; emacs/lisp/emacs-lisp/comp-common.el
# tests: перекрёстный тест .elc Blood<->Emacs 32 + non-buffer bytecomp/byte-opt/bytecode ERT
Feature: P0.B-12 Двусторонний `.elc` Gate (`Blood <-> Emacs 32`) и выход MVP-2
  @bad @P0
  Scenario: .elc от Blood не загружается или расходится в GNU Emacs 32.0.50
    Given набор модулей emacs/lisp/emacs-lisp/*.el, скомпилированных bloodmacs
    When загружаются и исполняются в эталонном GNU Emacs 32.0.50
    Then ошибка формата .elc или расхождение результата
    And invariant: 100% двусторонняя бинарная совместимость .elc между Blood и GNU Emacs 32
  @bad @P0
  Scenario: Неверные категории предупреждений или exit code при byte-compile-error-on-warn
    Given файлы с предупреждениями при byte-compile-error-on-warn nil/t
    When выполняется batch-byte-compile
    Then exit code или диагностика отличается от оракула
    And invariant: exit code и предупреждения 1:1 с GNU Emacs
  @bad @P0
  Scenario: Компиляция или прогон .elc >= 1,0x vs GNU Emacs
    Given bench-gate компиляции и исполнения набора .elc
    When сравниваются bloodmacs и oracle emacs
    Then любой замер >= 1,0x vs Emacs
    And invariant: компиляция и исполнение строго < 1,0x vs Emacs по времени и RSS
  @happy @P0
  Scenario: Двусторонний `.elc` Gate (`Blood <-> Emacs 32`) и выход MVP-2 — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (перекрёстный тест .elc Blood<->Emacs 32 + non-buffer bytecomp/byte-opt/bytecode ERT)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then **MVP-2 готов**: полноценный нативный компилятор Elisp и байткод-VM работают в обе стороны с GNU Emacs 32 и быстрее него.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
