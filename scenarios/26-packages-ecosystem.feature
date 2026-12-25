# src: emacs/lisp/emacs-lisp/package.el; emacs/lisp/use-package/; emacs/lisp/emacs-lisp/loaddefs-gen.el
# tests: emacs/test/lisp/emacs-lisp/package-tests.el; emacs/test/lisp/use-package/use-package-tests.el
Feature: P1-26 Пакеты: `package.el`, `use-package`, `straight.el`, `autoloads` и `load-path`
  @bad @P1
  Scenario: Обрыв установки или ошибка компиляции пакета оставляет битое состояние
    Given сбой диска/сети или битый .el в устанавливаемом пакете
    When вызываются package-install / straight-use-package
    Then битый каталог, сломанный autoloads или грязный load-path
    And invariant: неудачная установка откатывается атомарно, остальные пакеты целы
  @bad @P1
  Scenario: Конфликт версий встроенного и внешнего пакета в load-path
    Given встроенный и более новый внешний пакет
    When выполняется package-initialize
    Then подхватывается устаревший встроенный пакет
    And invariant: приоритет load-path и package-activated-list 1:1 с оракулом
  @bad @P1
  Scenario: Активация 100 пакетов или loaddefs >= 1,0x vs GNU Emacs
    Given bench-gate package-initialize и loaddefs-generate на 100 пакетах
    When сравниваются время и RSS против GNU Emacs C
    Then замер >= 1,0x vs Emacs
    And invariant: активация и loaddefs строго < 1,0x vs GNU Emacs
  @bad @P1
  Scenario: Ретроспектива и профилирование (P1-26)
    Given пара задач завершена кандидатами на приёмку
    When выполняется RETRO-12 после пары 25–26: аудит ABI-модулей и пакетной экосистемы, профиль активации 100 пакетов vs C.
    Then остаются открытые находки, непрофилированный горячий путь или bench-gate >= 1,0x vs C
    And invariant: нет открытых дефектов, профиль до/после зафиксирован и bench-gate exit 0
  @happy @P1
  Scenario: Пакеты: `package.el`, `use-package`, `straight.el`, `autoloads` и `load-path` — паритет 1:1 и перфоманс < 1,0x vs C
    Given замороженный оракул GNU Emacs 32.0.50 и эталонные входы/ERT (emacs/test/lisp/emacs-lisp/package-tests.el; emacs/test/lisp/use-package/use-package-tests.el)
    When выполняются дифференциальные тесты и bench-gate --opt 3 --lto thin
    Then `package.el`, `use-package` и `straight.el` работают с внешними пакетами без правок быстрее GNU Emacs.
    And bench-gate возвращает 0 (все показатели времени < 1,0x vs C, RSS <= C)
