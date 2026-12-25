# Contract: GUI and platform backends

- Единый внутренний контракт frame/window/face/font/image/event для всех платформ.
- X11/Xft, PGTK/Wayland, macOS, Windows, Haiku, Android и MS-DOS: отсутствие библиотеки/протокола даёт fallback или ошибку оракула, не падение.
- Ресурсы (XID, Wayland fd, Cocoa объекты, HWND, потоки, шрифты, изображения) освобождаются при удалении кадра и GC.
- Платформенные различия документируются и проверяются отдельными сценариями; TTY-контракт не деградирует.
- Хвостовые возможности (tree-sitter, media, D-Bus, xwidget, notifications) следуют тем же правилам ресурсов и ошибок.
