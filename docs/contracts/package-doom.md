# Contract: packages and Doom

- package.el, package-vc, use-package, straight.el и autoloads сохраняют поведение GNU Emacs 32.0.50.
- Установка и активация пакета атомарны: обрыв/ошибка не оставляет частично активированных пакетов и битых autoloads.
- load-path, `package-alist`, `package-activated-list`, `load-history` и хуки совпадают с оракулом.
- Doom Emacs запускается без правок Doom: DOOMDIR, модули, doom sync/doctor/install, native-comp fallback работают.
- Внешние пакеты и Doom не редактируются; все обходы только через совместимость Blood.
