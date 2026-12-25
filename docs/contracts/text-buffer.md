# Contract: text, buffer and file layer

- Буфер -- линейная последовательность символов/байтов с явным gap/rope-представлением; позиции и маркеры инвалидируются при правке по правилам оракула.
- Text properties, overlays, intervals, undo-boundary, narrowing и buffer-locals сохраняют наблюдаемое поведение GNU Emacs 32.0.50.
- Multibyte-инвариант не нарушается; сырые байты проходят через `coding-system` и `unibyte`.
- Запись файла атомарна: временный файл, fsync, rename; при ENOSPC/ошибке исходник, backup и autosave не повреждаются.
- Lock/autosave/backup и symlink-проверки не перезаписывают чужие файлы и снимают блокировки после выхода.
- Файловые дескрипторы -- линейные handles; утечка FD и зомби-процесс запрещены.
