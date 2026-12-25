# src: emacs/lisp/emacs-lisp/cconv.el; emacs/lisp/emacs-lisp/macroexp.el; emacs/lisp/emacs-lisp/bytecomp.el
# tests: прямые дифф-тесты cconv/macroexp/warnings против GNU Emacs (без буферной зависимости)
Feature: P0.B-10 Нативный Blood-фронтенд компилятора Elisp: macroexp, `cconv` и IR
  @bad @P0
  Scenario: Мутируемая захваченная переменная или special классифицирована неверно
    Given замыкания с setq по внешней переменной, смешанный lexical/dynamic и defvar
    When выполняется cconv-анализ
    Then мутируемая переменная не обёрнута в cell или special попала в лексический слот
    And invariant: таблица захватов и предупреждения 1:1 с cconv.el GNU Emacs 32.0.50
  @bad @P0
  Scenario: Неверный порядок eval-when-compile / eval-and-compile / define-inline
    Given макрос, определённый в eval-when-compile, используется в том же файле
    When фронтенд раскрывает файл
    Then макрос не виден при компиляции или утекает в рантайм вопреки контракту
    And invariant: compile-time область видимости и эффекты 1:1 с оракулом
  @bad @P0
  Scenario: Циклический макрос или битая сигнатура arglist в компилируемом файле
    Given битый defun, бесконечное раскрытие, некорректный arglist
    When запускается фронтенд
    Then зависание или пропуск диагностики
    And invariant: диагностика и код ошибки 1:1 с оракулом, утечек состояния нет
  @bad @P0
  Scenario: Время фронтенда >= 1,0x vs bytecomp.el GNU Emacs
    Given bench-gate прохода macroexp+cconv на файлах emacs/lisp/emacs-lisp/
    When сравнивается время с GNU Emacs
    Then фронтенд >= 1,0x vs Emacs
    And invariant: время фронтенда строго < 1,0x vs Emacs
  @happy @P0
  Scenario: Нативный Blood-фронтенд компилятора Elisp: macroexp, `cconv` и IR — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (прямые дифф-тесты cconv/macroexp/warnings против GNU Emacs (без буферной зависимости))
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Нативный Blood-фронтенд и `cconv` строят точный IR и предупреждения 1:1 значительно быстрее `bytecomp.el`.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
