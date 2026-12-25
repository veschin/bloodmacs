# bloodmacs — индекс рабочего пространства

1. Прочитай `TZ.md` (требования FR-01..12 + ревизия 2026-12-25, NFR-01..10), `TODO.md` (6 MVP-вех, 39 задач) и `docs/contracts/perf.md`.
2. Проверь состояние трекером:
   `python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs validate`
   `python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs next`
3. Бери готовую задачу с открытым гейтом; работай в отдельной git-ветке и только в её `files`; слияние через `--no-ff`.
4. **Жёсткое правило скорости (NFR-03):** любая задача ядра/компилятора/редактора закрывается ТОЛЬКО при `blood bench --opt 3 --lto thin` строго `< 1,0x` vs GNU Emacs 32.0.50 и `RSS <= C`, плюс `@budget(max_heap_allocs: 0)` на горячих доступах.
5. Внешние `.el`/`.elc` пакеты, Doom Emacs и замороженный `emacs/test/` не редактируются; `.bel` запрещён.
6. Скилл языка Blood установлен локально в `/home/veschin/.gemini/config/skills/blood-lang/SKILL.md`.
