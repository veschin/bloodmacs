# src: emacs/lisp/progmodes/; textmodes/; org/; dired.el; vc/; calc/; eshell/
# tests: emacs/test/lisp/progmodes/; textmodes/; org/; dired-tests.el; vc/; calc/; eshell/
Feature: P2-32 Порт `progmodes`, `textmodes` и прикладных подсистем (Org, Dired, VC, Calc) на Blood
  @bad @P1 @P2
  Scenario: Расхождение индентации, Org AST, dired или хуков major-mode с оракулом
    Given сложные файлы C/Python/Elisp/.org и dired с пробелами/симлинками
    When выполняются indent-region, org-element-parse-buffer, dired и vc-diff
    Then отступы, AST или файловые операции отличаются от оракула
    And invariant: 100% ERT progmodes/textmodes/org/dired/vc/calc/eshell 1:1 с Emacs 32
  @bad @P1 @P2
  Scenario: Портированные режимы или Org/Dired >= 1,0x vs GNU Emacs
    Given bench-gate на indent-region 20k, 5МБ .org, dired 20k и grep 100k
    When сравниваются время и RSS против GNU Emacs
    Then любой замер >= 1,0x vs Emacs
    And invariant: все замеры строго < 1,0x vs GNU Emacs
  @bad @P1 @P2
  Scenario: Ретроспектива и профилирование (P2-32)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-15 после пары 31–32: аудит native-comp и портированных режимов/Org, профили до/после vs Emacs.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1 @P2
  Scenario: Порт `progmodes`, `textmodes` и прикладных подсистем (Org, Dired, VC, Calc) на Blood — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/lisp/progmodes/; textmodes/; org/; dired-tests.el; vc/; calc/; eshell/)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then `progmodes`, `textmodes` и ключевые прикладные подсистемы портированы на Blood, 1:1 по ERT и быстрее GNU Emacs.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
