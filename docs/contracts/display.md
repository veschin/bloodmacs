# Contract: command loop, TTY and display

- Командный цикл: события, prefix arg, keymaps, remap, function-key-map, минибуфер, completion и history совпадают с оракулом.
- Redisplay TTY: screen-сетка, курсор, mode line, echo area, faces, scrolling, resize и SIGWINCH соответствуют оракулу.
- **Сверхдлинные строки (O(viewport), без `so-long-mode`):** рендер и раскладка читают строго видимый срез окна `[hscroll .. hscroll + cols]` за O(viewport), никогда не сканируя 500k-символьные строки целиком; `bidi` включается лениво только при наличии реальных RTL-символов (`>= 0x0590`), обеспечивая 0 затрат на LTR-коде.
- Выход/падение терминала и SIGTSTP/SIGCONT оставляют терминал в корректном режиме.
- GUI-слои X11/PGTK/macOS/Windows имеют единый контракт frame/window/face/font/image и не ломают TTY.
- Все PTY/GUI проверки идут с реальными окнами/эмуляторами и снимками, а не с заглушками.
