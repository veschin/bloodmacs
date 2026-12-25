# src: emacs/src/fileio.c; emacs/src/dired.c; emacs/src/filelock.c; emacs/src/coding.c
# tests: emacs/test/src/fileio-tests.el; emacs/test/src/filelock-tests.el; emacs/test/src/dired-tests.el
Feature: P0.C-16 Файлы, базовые кодировки, атомарная запись (`fsync`+rename), lock/backup и ОС-слой
  @bad @P0
  Scenario: Сбой записи (ENOSPC / read-only / kill -9) портит исходный файл или backup
    Given read-only каталог, ENOSPC или обрыв при write-region
    When выполняется сохранение буфера
    Then исходник обрезан/испорчен или утёк FD
    And invariant: исходник и backup целы, file-error 1:1 с оракулом, 0 утечек FD
  @bad @P0
  Scenario: Циклический symlink, битый UTF-8 или сырые байты при раундтрипе
    Given цикл симлинков, битый UTF-8 при insert-file-contents, CRLF/LF
    When вызываются file-truename и insert-file-contents
    Then бесконечный цикл или потеря сырых байтов
    And invariant: сырые байты сохраняются без потерь, ошибки 1:1 с оракулом
  @bad @P0
  Scenario: Конфликт filelock или зависшая блокировка после падения владельца
    Given два процесса правят один файл и аварийный выход владельца lock
    When проверяется lock-buffer / unlock-buffer
    Then чужой файл перезаписан молча или мёртвый lock не распознаётся
    And invariant: протокол .#lock 1:1 с GNU Emacs 32.0.50
  @bad @P0
  Scenario: Скорость file I/O или обхода каталогов >= 1,0x vs GNU Emacs C
    Given bench-gate на 50МБ insert-file-contents/write-region и directory-files 10k
    When сравниваются время, syscalls и RSS с GNU Emacs C
    Then любой замер >= 1,0x vs C
    And invariant: файловые операции строго < 1,0x vs C, 0 утечек FD
  @bad @P0
  Scenario: Ретроспектива и профилирование (P0.C-16)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-7 после пары 15–16: аудит поиска/regex/файлов, профиль 10МБ regex и 50МБ file I/O против C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P0
  Scenario: Файлы, базовые кодировки, атомарная запись (`fsync`+rename), lock/backup и ОС-слой — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/src/fileio-tests.el; emacs/test/src/filelock-tests.el; emacs/test/src/dired-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Файлы, базовые кодировки, атомарная запись и блокировки проходят ERT и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
