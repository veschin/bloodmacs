# Contract: command loop, TTY and display

- Командный цикл: события, prefix arg, keymaps, remap, function-key-map, минибуфер, completion и history совпадают с оракулом.
- Redisplay TTY: screen-сетка, курсор, mode line, echo area, faces, scrolling, resize и SIGWINCH соответствуют оракулу.
- Выход/падение терминала и SIGTSTP/SIGCONT оставляют терминал в корректном режиме.
- GUI-слои X11/PGTK/macOS/Windows имеют единый контракт frame/window/face/font/image и не ломают TTY.
- Все PTY/GUI проверки идут с реальными окнами/эмуляторами и снимками, а не с заглушками.
