"""Dynamic workflow script for parallel E2E X-ray scenario authoring + sequential Oracle validation + 1-round self-repair.
Pure Python stdlib only (no third-party imports required inside workflow runtime).
"""

import json
import subprocess
from pathlib import Path

REPO = Path(WORKSPACES[0])
RUNNER = REPO / "scripts" / "e2e_xray" / "xray_runner.py"
CONTRACT_PATH = REPO / "scripts" / "e2e_xray" / "SCENARIO_CONTRACT.md"
REF_SCEN_PATH = REPO / "scripts" / "e2e_xray" / "e2e_magit_dev_session.el"
LEDGER_PATH = REPO / "e2e_xray_out" / "campaign_ledger.json"

SCHEMA = {
    "type": "object",
    "properties": {
        "scenario_id": {"type": "string"},
        "file_path": {"type": "string"},
        "steps_count": {"type": "integer"},
        "apis_verified": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
    "required": ["scenario_id", "file_path", "steps_count", "apis_verified"],
}

wave_name = args["wave"]
specs = args["specs"]
model_tier = args.get("model", "flash")

phase(f"{wave_name}: Parallel Authoring ({len(specs)} scenarios)")

agents = {}


async def author_one(spec):
    sid = spec["id"]
    out_file = str(REPO / "scripts" / "e2e_xray" / "scenarios" / f"{sid}.el")
    if spec.get("repair_hint") and Path(out_file).exists():
        prompt = f"""Repair existing E2E X-ray scenario `{out_file}` so it passes GNU Emacs 32 validation cleanly.

Observed failure on previous run:
{spec['repair_hint']}

1. Read `{out_file}` and `{CONTRACT_PATH}`.
2. Fix the exact root cause (inspect installed `.el` source if needed; never guess APIs; avoid infinite loops, ensure < 5s runtime, 100% deterministic across 3 runs, zero interactive hangs, >=4 steps, >=5000 conses, >=100 ops).
3. Do NOT run `emacs`, `bloodmacs`, or `xray_runner.py` yourself — ONLY edit `{out_file}` and call `finish`."""
    else:
        prompt = f"""Author ONE real, non-trivial, 100% deterministic E2E X-ray scenario for GNU Emacs 32.0.50: `{sid}`.

1. FIRST read:
   - `{CONTRACT_PATH}`
   - `{REF_SCEN_PATH}` (reference example)
2. Inspect the ACTUAL installed `.el` source files for your target packages before writing any code (never guess function names or signatures!):
   - Built-in Emacs Lisp root: `{REPO}/emacs/lisp/`
   - Doom straight build root (311 packages): `/home/veschin/.config/emacs/.local/straight/build-32.0.50/`
   - Target package cluster: {spec['packages']}
   - Cluster goal: {spec['goal']}
3. Write `{out_file}` with 4 to 5 cohesive real user workflow steps wrapped in `(xray-run-step "step_N_..." ...)`:
   - Step 1 MUST load (`require`) the target packages so `package_dep_edges` and `features_added` are recorded.
   - Steps 2..5 MUST run real non-trivial workflows on real repo files (`emacs/src/xdisp.c`, `emacs/lisp/org/org.el`, `emacs/lisp/emacs-lisp/seq.el`, etc.; NOTE: `emacs/` is NOT tracked in git HEAD, so for git/vc commands use tracked repo files like `AGENTS.md`, `README.md`, or `TZ.md`!) or substantial deterministic generated data (200+ items / 50+ operations), returning rich `'contract`, `'data_shape`, and `'invariants` alists (use `(xray--buffer-snapshot)` where applicable).
   - Follow EVERY rule in `SCENARIO_CONTRACT.md`: 100% deterministic across 3 runs (ZERO timestamps, `random`, `ox-html`, PIDs, or `xray-out-dir` absolute paths in `'contract`), ZERO `ert`, ZERO interactive blocking (`read-char`/`y-or-n-p`/`read-from-minibuffer`), ZERO writes outside `xray-out-dir`.
   - When simulating command-loop packages (`undo-fu`, `evil`, etc.), insert `(undo-boundary)` and update `last-command` cleanly.
   - Check parentheses balance carefully before finishing.
4. DO NOT run `emacs`, `bloodmacs`, or `xray_runner.py` yourself — ONLY read source files and write `{out_file}`.
5. Call `finish` with `{{"scenario_id": "{sid}", "file_path": "{out_file}", "steps_count": N, "apis_verified": [...]}}`.
"""
    a = agent(role=f"{wave_name}:{sid}", model=model_tier)
    agents[sid] = a
    try:
        res = await a(prompt, SCHEMA)
        log(f"[authored] {sid}: steps={res.get('steps_count')} apis={len(res.get('apis_verified', []))}")
        return {"id": sid, "ok": True, "res": res, "file": out_file}
    except Exception as exc:
        log(f"[author-err] {sid}: {exc}")
        return {"id": sid, "ok": False, "error": str(exc), "file": out_file}


authored = await parallel(specs, author_one)

phase(f"{wave_name}: Sequential Oracle Validation + 1-Round Auto-Repair")


def run_validate(scen_file):
    cmd = ["nice", "-n", "19", "python3", str(RUNNER), "--scenario", scen_file, "--validate"]
    try:
        proc = subprocess.run(cmd, cwd=str(REPO), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return 124, "", "validate_timeout_120s", {"verdict": "FAIL", "issues": ["timeout_exceeded_120s"]}, {"exit_code": 124, "stderr_tail": "Timed out after 120s (likely interactive hang or infinite loop)", "drift_details": []}
    sid = Path(scen_file).stem
    vjson = REPO / "e2e_xray_out" / sid / "validation.json"
    if vjson.exists():
        meta = json.loads(vjson.read_text())
        val = meta.get("validation", {"verdict": "FAIL", "issues": ["bad_validation_json"]})
    else:
        meta = {"exit_code": proc.returncode, "stderr_tail": proc.stderr[-500:], "drift_details": []}
        val = {"verdict": "FAIL", "issues": [f"runner_failed_rc_{proc.returncode}"]}
    return proc.returncode, proc.stdout, proc.stderr, val, meta


results = []
for item in authored:
    sid = item["id"]
    sfile = item["file"]
    if not item["ok"] or not Path(sfile).exists():
        results.append({"id": sid, "wave": wave_name, "verdict": "FAIL", "attempts": 0, "issues": [item.get("error", "file_missing")]})
        continue

    rc, out, err, val, meta = run_validate(sfile)
    attempts = 1
    if val.get("verdict") != "PASS":
        issues = val.get("issues", [])
        stderr_tail = meta.get("stderr_tail") or err[-500:]
        drift = meta.get("drift_details", [])
        log(f"[retry-1] {sid}: issues={issues} stderr={stderr_tail[:180]}")
        fix_prompt = f"""Validation of `{sfile}` on GNU Emacs 32 FAILED on attempt 1:
- Validator issues: {issues}
- Determinism drift: {drift}
- Emacs stderr tail:
{stderr_tail}

Inspect the actual installed `.el` source and fix `{sfile}` so it passes ALL checks in `SCENARIO_CONTRACT.md` (exit 0, deterministic across 3 runs, >=4 steps, >=5000 conses, >=100 ops, >=5 unique ops, zero interactive hangs). Do NOT run emacs yourself; edit `{sfile}` and call `finish`."""
        try:
            await agents[sid](fix_prompt, SCHEMA)
            rc, out, err, val, meta = run_validate(sfile)
            attempts = 2
        except Exception as exc:
            log(f"[retry-err] {sid}: {exc}")

    qm = val.get("quality_metrics", {})
    rec = {
        "id": sid,
        "wave": wave_name,
        "verdict": val.get("verdict", "FAIL"),
        "attempts": attempts,
        "wall_ms": meta.get("total_wall_ms"),
        "peak_rss_mb": meta.get("peak_rss_mb"),
        "steps": qm.get("steps_count", 0),
        "total_ops": qm.get("total_ops", 0),
        "total_conses": qm.get("total_conses", 0),
        "features_loaded": qm.get("features_loaded", 0),
        "dep_edges": qm.get("package_dep_edges", 0),
        "issues": val.get("issues", []),
    }
    log(f"[result] {sid}: {rec['verdict']} (att={attempts}) wall={rec['wall_ms']}ms ops={rec['total_ops']} conses={rec['total_conses']} issues={rec['issues']}")
    results.append(rec)

# Atomic ledger update (JSON)
LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
ledger = json.loads(LEDGER_PATH.read_text()) if LEDGER_PATH.exists() else {"waves": {}}
ledger["waves"][wave_name] = {
    "passed": sum(1 for r in results if r["verdict"] == "PASS"),
    "total": len(results),
    "scenarios": results,
}
LEDGER_PATH.write_text(json.dumps(ledger, indent=2))

print(json.dumps({"wave": wave_name, "passed": ledger["waves"][wave_name]["passed"], "total": len(results), "results": results}, indent=2))
