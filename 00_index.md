# bloodmacs — V2 Workspace Index

1. Read [TZ.md](TZ.md) (`FR-01..12`, `NFR-01..10`, plus `2026-12-30` V2 redesign revision), [AGENTS.md](AGENTS.md), [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), `docs/arch/*.yaml` (executable V2 architecture fitness contracts), and `docs/contracts/`.
2. Baseline & archive references:
   - Immutable v1 archive branch: `archive/v1-pre-redesign` (`d136ad1`).
   - Immutable 5-axis Baseline B0: `artifacts/audit/baseline_b0.json` (checked by `scripts/audit/measure_delta.py`).
3. Verify tracker and architecture gates (must exit `0`):
   ```sh
   python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs validate
   python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs audit-links
   python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs next
   ```
4. **Sequential lowest-priority build workflow (`NFR-08`):**
   - Fast inner dev loop (`~2s` incremental): `ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build cli.main --dev -o artifacts/tools/bloodmacs-dev`
   - Release gate build (single build at a time): `ulimit -s 8192 && BLOOD_JOBS=4 BLOOD_THREADS=4 BLOOD_CPU=native nice -n 19 blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs`
5. **Vanilla Emacs First & Zero-Trust Policy:** every fix and verification targets vanilla GNU Emacs 32.0.50 (`emacs/src/*.c`, `emacs/test/`, `artifacts/oracle/install/bin/emacs`). Read-only oracles are never modified. All repository artifacts are strictly English-only.
