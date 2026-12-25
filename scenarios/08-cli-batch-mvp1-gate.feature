# src: emacs/src/emacs.c; emacs/lisp/startup.el; emacs/lisp/emacs-lisp/ert.el
# tests: emacs/test/src/eval-tests.el; data-tests.el; fns-tests.el; floatfns-tests.el; lread-tests.el; print-tests.el
Feature: P0.A-08 CLI `--batch`/`--eval` и выход MVP-1: реальные ERT оракула быстрее C
  @bad @P0
  Scenario: Неизвестный флаг, ошибка в --eval или отсутствующий файл в -l
    Given невалидные аргументы CLI, (error "boom") в --eval и несуществующий файл в -l
    When запускается bloodmacs --batch
    Then неверный exit code, потерян stderr или panic
    And invariant: exit code и диагностика 1:1 с GNU Emacs 32.0.50, panic отсутствует
  @bad @P0
  Scenario: Неверный порядок выполнения флагов (-L, -l, --eval, -f) и --
    Given комбинация -L dir -l file --eval form -f fn -- extra
    When запускается bloodmacs --batch
    Then нарушен порядок исполнения или command-line-args-left
    And invariant: порядок и command-line-args-left 1:1 с оракулом
  @bad @P0
  Scenario: Расхождение ERT MVP-1 или провал bench-gate (< 1,0x vs C)
    Given полный дифференциальный прогон ERT MVP-1 и cold-start бенчмарк
    When сравниваются bloodmacs --batch и oracle emacs --batch
    Then есть красный ERT или любой замер времени/RSS >= 1,0x vs C
    And invariant: 100% ERT MVP-1 зелёные, cold-start и время прогона < 1,0x vs C
  @happy @P0
  Scenario: CLI `--batch`/`--eval` и выход MVP-1: реальные ERT оракула быстрее C — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/eval-tests.el; data-tests.el; fns-tests.el; floatfns-tests.el; lread-tests.el; print-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then **MVP-1 готов**: `bloodmacs --batch` исполняет реальный Elisp и замороженные ERT 1:1 быстрее GNU Emacs C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
