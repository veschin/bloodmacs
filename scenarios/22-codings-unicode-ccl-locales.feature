# src: emacs/src/coding.c; emacs/src/ccl.c; emacs/src/charset.c; emacs/src/bidi.c; emacs/src/character.c
# tests: emacs/test/src/coding-tests.el; emacs/test/src/charset-tests.el; emacs/test/src/bidi-tests.el
Feature: P1-22 Полные кодировки, Unicode (`bidi`/normalization/categories), CCL и локали
  @bad @P1
  Scenario: Битые байты теряются вместо raw-byte раундтрипа
    Given невалидный UTF-8 и смешанные кодировки
    When выполняется decode-coding-string -> encode-coding-string
    Then байты заменены на ?/U+FFFD
    And invariant: раундтрип raw-байтов и приоритет кодировок 1:1 с GNU Emacs 32
  @bad @P1
  Scenario: Цикл или выход за границы в CCL-программе
    Given некорректный или зацикленный CCL-байткод
    When выполняется ccl-execute
    Then порча памяти или зависание
    And invariant: валидация и ошибки CCL 1:1 с оракулом
  @bad @P1
  Scenario: Расхождение bidi или Unicode-нормализации NFC/NFD
    Given строки RTL/LTR с вложенными изолятами и combining
    When выполняются bidi и ucs-normalize
    Then порядок отображения или нормализация отличается
    And invariant: результат 1:1 с bidi-tests.el и оракулом
  @bad @P1
  Scenario: Кодеки или bidi >= 1,0x vs GNU Emacs C
    Given bench-gate на 50МБ encode/decode и bidi
    When сравнивается время с GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: кодеки и bidi строго < 1,0x vs C
  @bad @P1
  Scenario: Ретроспектива и профилирование (P1-22)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-10 после пары 21–22: аудит процессов/сети/кодировок, профиль pipe/PTY и кодеков против C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1
  Scenario: Полные кодировки, Unicode (`bidi`/normalization/categories), CCL и локали — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/coding-tests.el; emacs/test/src/charset-tests.el; emacs/test/src/bidi-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Полные кодировки, Unicode, CCL и bidi проходят ERT 1:1 и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
