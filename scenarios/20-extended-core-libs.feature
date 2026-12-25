# src: emacs/lisp/emacs-lisp/cl-lib.el; seq.el; gv.el; pcase.el; eieio.el; nadvice.el; rx.el
# tests: emacs/test/lisp/emacs-lisp/cl-lib-tests.el; seq-tests.el; gv-tests.el; pcase-tests.el; eieio-tests.el; nadvice-tests.el; rx-tests.el
Feature: P1-20 Расширенные библиотеки Elisp (`cl-lib`, `seq`, `gv`, `pcase`, `eieio`, `nadvice`, `rx`)
  @bad @P1
  Scenario: Расхождение advice-add/advice-remove или порядка :before/:after/:around
    Given цепочка из нескольких advice на байткодной и встроенной функции
    When добавляются, вызываются и снимаются advice
    Then неверный порядок или утечка обёртки после advice-remove
    And invariant: порядок, результат и снятие advice 1:1 с оракулом
  @bad @P1
  Scenario: Неверный диспатч cl-defmethod / eieio или сбой gv-setf
    Given множественное наследование eieio, cl-defgeneric и сложные места setf
    When выполняются методы и setf
    Then неверный метод или ошибка макроса
    And invariant: диспатч, наследование и setf 1:1 с GNU Emacs 32.0.50
  @bad @P1
  Scenario: Прогон ERT расширенных библиотек >= 1,0x vs GNU Emacs
    Given bench-gate прогона ERT cl-lib/seq/pcase/eieio/rx
    When сравниваются время и RSS с оракулом
    Then время или память >= 1,0x vs Emacs
    And invariant: все ERT зелёные и строго < 1,0x vs GNU Emacs
  @bad @P1
  Scenario: Ретроспектива и профилирование (P1-20)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-9 после пары 19–20: аудит выхода P0 и расширенных библиотек, профиль старта и ERT vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1
  Scenario: Расширенные библиотеки Elisp (`cl-lib`, `seq`, `gv`, `pcase`, `eieio`, `nadvice`, `rx`) — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/lisp/emacs-lisp/cl-lib-tests.el; seq-tests.el; gv-tests.el; pcase-tests.el; eieio-tests.el; nadvice-tests.el; rx-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Расширенные библиотеки Elisp проходят ERT 1:1 и быстрее GNU Emacs.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
