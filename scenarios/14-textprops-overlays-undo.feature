# src: emacs/src/intervals.c; emacs/src/textprop.c; emacs/src/itree.c; emacs/src/undo.c; emacs/src/buffer.c
# tests: emacs/test/src/textprop-tests.el; emacs/test/src/undo-tests.el; emacs/test/src/itree-tests.el
Feature: P0.C-14 Text properties (interval tree), overlays (`itree`), narrowing, locals и undo
  @bad @P0
  Scenario: Рассыпание интервалов text properties при вставке/удалении/склейке
    Given свойства с front-sticky/rear-nonsticky при частых правках
    When выполняются insert, delete-region, buffer-substring
    Then интервалы перекрываются, имеют дыры или теряют свойства
    And invariant: дерево интервалов сбалансировано, покрывает [1..Z] без дыр 1:1 с оракулом
  @bad @P0
  Scenario: Деградация overlays в O(N) или нарушение границ при narrowing
    Given 50000 overlays + narrow-to-region/save-restriction + правки и signal
    When вызываются overlays-in, overlays-at, widen, правка вне narrowing
    Then O(N) просадка, args-out-of-range нарушен или narrowing не откатился
    And invariant: поиск overlays O(log N + k), narrowing и save-restriction 1:1 с оракулом
  @bad @P0
  Scenario: Порча undo-цепочки при отмене, повторе или усечении по undo-limit
    Given серия правок с undo-boundary, маркерами, text-properties и усечением
    When выполняются primitive-undo и повторные правки
    Then текст после undo не равен исходному или undo зацикливается
    And invariant: буфер и маркеры 1:1 с оракулом, память в пределах undo-strong-limit
  @bad @P0
  Scenario: Скорость intervals/overlays/undo >= 1,0x vs GNU Emacs C
    Given bench-gate на 100k textprop, 50k overlays-in, 100k undo
    When сравниваются время и RSS против GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: все операции строго < 1,0x vs C
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.C-14)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-6 после пары 12–14: аудит компилятора (MVP-2) и текстового ядра (buffer+intervals+overlays+undo), профили 1M строк vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Text properties (interval tree), overlays (`itree`), narrowing, locals и undo — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/textprop-tests.el; emacs/test/src/undo-tests.el; emacs/test/src/itree-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Text properties, overlays, narrowing, locals и undo проходят ERT и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
