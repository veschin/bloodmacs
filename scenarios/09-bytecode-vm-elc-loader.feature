# src: emacs/src/bytecode.c; emacs/src/lread.c (.elc); emacs/lisp/emacs-lisp/byte-run.el
# tests: emacs/test/src/bytecode-tests.el; реальные .elc из emacs/lisp/emacs-lisp/
Feature: P0.B-09 Байткод-VM (все опкоды Emacs 32, общий `HandlerStack`) и `.elc` loader
  @bad @P0
  Scenario: Битый .elc, невалидный опкод, jump за границы или переполнение maxdepth
    Given повреждённый .elc, невалидный опкод, jump мимо массива, stack underflow/overflow
    When вызывается byte-code или load .elc
    Then выход за пределы памяти, trap или частичное исполнение
    And invariant: валидатор байткода отвергает битый вход с ошибкой оракула без порчи памяти
  @bad @P0
  Scenario: Нелокальный выход (signal/throw/quit) пересекает границу VM <-> interpreter
    Given вложенные байткодные и интерпретируемые condition-case/catch/unwind-protect
    When выбрасывается сигнал или throw
    Then утечка стека VM или specpdl
    And invariant: общий HandlerStack и specpdl восстанавливаются 1:1 с оракулом
  @bad @P0
  Scenario: Несовместимость с реальными .elc, собранными GNU Emacs 32.0.50
    Given набор .elc из emacs/lisp/emacs-lisp/ (subr, macroexp, gv, seq)
    When загружаются и исполняются на Blood VM
    Then неподдержанный опкод или расхождение результата
    And invariant: все опкоды и замыкания .elc Emacs 32 исполняются 1:1
  @bad @P0
  Scenario: Байткод-VM медленнее emacs/src/bytecode.c
    Given bench-gate на байткодных циклах, замыканиях и вызовах
    When сравниваются нс/оп и RSS против GNU Emacs C
    Then VM >= 1,0x vs C
    And invariant: VM строго < 1,0x vs C (цель < 0,8x)
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.B-09)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-4 после пары 08–09: аудит MVP-1 и VM, `blood profile --asm` цикла диспетчеризации байткода.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Байткод-VM (все опкоды Emacs 32, общий `HandlerStack`) и `.elc` loader — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/bytecode-tests.el; реальные .elc из emacs/lisp/emacs-lisp/)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Байткод-VM исполняет `.elc` от GNU Emacs 32.0.50 1:1 и быстрее `bytecode.c`.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
