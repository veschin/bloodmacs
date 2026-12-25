# src: emacs/src/eval.c; emacs/src/lisp.h; emacs/src/data.c; emacs/src/keyboard.c (QUIT)
# tests: emacs/test/src/eval-tests.el; emacs/test/src/data-tests.el; emacs/test/src/emacs-tests.el
Feature: P0.A-05 Гибридный zero-alloc вычислитель, `lex_stack`/`specpdl` и единый `HandlerStack`
  @bad @P0
  Scenario: Сигнал, throw или QUIT оставляет specpdl/lex_stack/HandlerStack грязными
    Given ошибки void-function/void-variable/wrong-type-argument, throw и quit внутри let + unwind-protect
    When управление разворачивается через condition-case и catch
    Then глубина стеков не восстановлена или unwind-protect выполнен != 1 раз
    And invariant: specpdl, lex_stack и HandlerStack восстановлены 1:1 с оракулом, cleanup ровно 1 раз
  @bad @P0
  Scenario: Конфликт lexical-binding и special-переменных (defvar/defconst) в замыканиях
    Given замыкание внутри let над обычной и special-переменной с setq
    When замыкание вызывается после выхода из let и при динамическом пересвязывании
    Then захвачена special или потеряна разделяемая лексическая мутация
    And invariant: special динамическая, лексическая разделяется мутабельно 1:1 с Emacs 32
  @bad @P0
  Scenario: Переход через границу глубины 256 (fast-path -> spill) и глубина 100k при стеке 8 МБ
    Given рекурсия глубины 255, 256, 257, 10000 и превышение max-lisp-eval-depth при ulimit -s 8192
    When выполняется eval с сигналами и catch через границу spill
    Then stack overflow, расхождение поведения на границе 256 или неверный лимит глубины
    And invariant: поведение на 255/256/257/10k идентично, стек 8 МБ не переполняется
  @bad @P0
  Scenario: Неверная арность, не-функция или improper-list в apply/funcall и QUIT при inhibit-quit
    Given вызов числа, improper tail, неверная арность, quit-flag при inhibit-quit nil/t
    When выполняются apply/funcall и цикл с quit-flag
    Then условие ошибки или обработка QUIT расходится с оракулом
    And invariant: invalid-function/wrong-number-of-arguments/quit 1:1 с оракулом
  @bad @P0
  Scenario: Любой из 4 замеров eval >= порога C или есть аллокации на let+*/catch
    Given bench-gate на let+*, defun+call, condition-case, catch+unwind + blood profile --alloc
    When сравниваются нс/оп, аллокации и RSS с GNU Emacs C
    Then любой замер >= 1,0x vs C или let+*/catch аллоцирует на куче
    And invariant: все 4 замера < 1,0x vs C (<259, <4714, <417, <366 нс), 0 allocs на let+*/catch, RSS < 16 МиБ
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.A-05)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-2 после пары 04–05: полный профиль reader/printer/format/eval (`blood profile --alloc --asm`), закрытие всех находок.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Гибридный zero-alloc вычислитель, `lex_stack`/`specpdl` и единый `HandlerStack` — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/eval-tests.el; emacs/test/src/data-tests.el; emacs/test/src/emacs-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Гибридный вычислитель и единый `HandlerStack` проходят 1:1 тесты, глубину 100k и в разы быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
