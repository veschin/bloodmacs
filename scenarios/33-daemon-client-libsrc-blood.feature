# src: emacs/lisp/server.el; emacs/lib-src/emacsclient.c; etags.c; hexl.c
# tests: emacs/test/lisp/server-tests.el; emacs/test/lib-src/etags-tests.el; перекрёстные тесты emacsclient TTY+GUI
Feature: P2-33 Демон (`--daemon`), `emacsclient` и утилиты `lib-src` на Blood
  @bad @P1 @P2
  Scenario: Зависший сокет после kill -9 или небезопасные права каталога сокета
    Given мёртвый сокет-файл и каталог с правами 0777
    When запускается --daemon или emacsclient
    Then демон не стартует или открывает небезопасный сокет
    And invariant: проверка прав 0700 и очистка мёртвого сокета 1:1 с оракулом
  @bad @P1 @P2
  Scenario: SIGKILL клиента -t/-c ломает демон или другие открытые фреймы
    Given принудительное убийство одного клиента при живых других фреймах
    When демон обрабатывает EOF
    Then демон падает или теряет буферы
    And invariant: закрывается только фрейм упавшего клиента, буферы и другие фреймы целы
  @bad @P1 @P2
  Scenario: Формат TAGS/hexl или latency emacsclient хуже C-версий
    Given bench-gate emacsclient -e/-t, etags на emacs/src/ и hexl 50МБ
    When сравниваются вывод и время с GNU Emacs C
    Then расхождение формата или замер >= 1,0x vs C
    And invariant: формат 1:1 с lib-src, все замеры строго < 1,0x vs C
  @happy @P1 @P2
  Scenario: Демон (`--daemon`), `emacsclient` и утилиты `lib-src` на Blood — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/lisp/server-tests.el; emacs/test/lib-src/etags-tests.el; перекрёстные тесты emacsclient TTY+GUI)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then Демон, `emacsclient` и утилиты `lib-src` на Blood совместимы 1:1 и быстрее C.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
