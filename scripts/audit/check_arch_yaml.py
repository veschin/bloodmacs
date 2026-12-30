#!/usr/bin/env python3
"""Executable architecture & fitness-function validator for docs/arch/*.yaml."""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ARCH_DIR = REPO_ROOT / "docs" / "arch"

REQUIRED_TOP_KEYS = (
    "schema_version",
    "id",
    "name",
    "layer",
    "disposition",
    "tz_refs",
    "emacs_src_refs",
    "why",
    "what_changes",
    "what_stays",
    "dependencies",
    "pure_isolation",
    "current_files",
    "target_invariants",
    "fitness_rules",
)

VALID_DISPOSITIONS = {"SYSTEM", "KEEP_REFACTOR", "REWRITE_TARGET"}
VALID_WAVES = {"W0-now", "W0-03", "W0-07", "W1", "W2"}
VALID_RULE_KINDS = {
    "english_only",
    "forbid_path",
    "file_loc_cap",
    "forbid_regex",
    "require_regex",
    "max_matches",
    "pure_no_io_needs",
    "no_gui_fd1_leak",
    "gc_root_and_no_duplicates",
    "composite_w0_07",
}

CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")
LINE_COMMENT_RE = re.compile(r"//.*$")


def strip_blood_comments(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        code = LINE_COMMENT_RE.sub("", raw)
        out.append((lineno, code))
    return out


def expand_paths(root: Path, patterns: list[str]) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()
    for pat in patterns:
        full_pat = str(root / pat)
        matches = sorted(glob.glob(full_pat, recursive=True))
        for m in matches:
            p = Path(m)
            if p.is_file() and p not in seen:
                seen.add(p)
                found.append(p)
    return found


def load_arch_specs(arch_dir: Path = ARCH_DIR) -> list[tuple[Path, dict[str, Any]]]:
    files = sorted(arch_dir.glob("*.yaml"))
    if not files:
        raise ValueError(f"No YAML files found in {arch_dir}")
    specs: list[tuple[Path, dict[str, Any]]] = []
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{path}: top-level YAML must be a mapping")
        specs.append((path, data))
    return specs


def validate_schema(root: Path = REPO_ROOT) -> list[str]:
    errors: list[str] = []
    specs = load_arch_specs(root / "docs" / "arch")
    seen_ids: set[str] = set()
    module_deps: dict[str, list[str]] = {}

    for path, data in specs:
        raw_text = path.read_text(encoding="utf-8")
        if CYRILLIC_RE.search(raw_text):
            errors.append(f"{path.name}: contains Cyrillic characters")
        for key in REQUIRED_TOP_KEYS:
            if key not in data:
                errors.append(f"{path.name}: missing required key '{key}'")
        if data.get("schema_version") != 1:
            errors.append(f"{path.name}: schema_version must be 1")
        mid = data.get("id")
        if not isinstance(mid, str) or not mid:
            errors.append(f"{path.name}: invalid id")
        elif mid in seen_ids:
            errors.append(f"{path.name}: duplicate id '{mid}'")
        else:
            seen_ids.add(mid)
        disp = data.get("disposition")
        if disp not in VALID_DISPOSITIONS:
            errors.append(f"{path.name}: invalid disposition '{disp}'")
        for ref in data.get("emacs_src_refs", []):
            if not (root / ref).is_file():
                errors.append(f"{path.name}: emacs_src_ref does not exist: {ref}")
        for cf in data.get("current_files", []):
            if not (root / cf).is_file():
                errors.append(f"{path.name}: current_file does not exist: {cf}")
        deps = data.get("dependencies", {})
        if isinstance(deps, dict):
            allowed = deps.get("allowed_modules", [])
            if isinstance(allowed, list) and mid and mid != "SYSTEM":
                module_deps[mid] = [m for m in allowed if m != mid]
        rules = data.get("fitness_rules", [])
        if not isinstance(rules, list) or not rules:
            errors.append(f"{path.name}: fitness_rules must be a non-empty list")
            continue
        for rule in rules:
            if not isinstance(rule, dict):
                errors.append(f"{path.name}: fitness_rule must be a mapping")
                continue
            for rk in ("id", "wave", "kind", "description", "paths"):
                if rk not in rule:
                    errors.append(f"{path.name}: rule missing '{rk}'")
            if rule.get("wave") not in VALID_WAVES:
                errors.append(f"{path.name}: rule '{rule.get('id')}' invalid wave '{rule.get('wave')}'")
            if rule.get("kind") not in VALID_RULE_KINDS:
                errors.append(f"{path.name}: rule '{rule.get('id')}' invalid kind '{rule.get('kind')}'")

    # Verify M1..M8 all exist and module dependency graph is acyclic
    expected_ids = {"SYSTEM", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"}
    missing_ids = sorted(expected_ids - seen_ids)
    if missing_ids:
        errors.append(f"Missing required architecture specs: {missing_ids}")

    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node: str) -> None:
        if node in visiting:
            errors.append(f"Cycle detected in module dependencies involving {node}")
            return
        if node in visited:
            return
        visiting.add(node)
        for nxt in module_deps.get(node, []):
            if nxt not in seen_ids:
                errors.append(f"Module {node} references unknown allowed_module {nxt}")
            else:
                dfs(nxt)
        visiting.remove(node)
        visited.add(node)

    for m in sorted(module_deps):
        dfs(m)

    return errors


def check_host_state_gc_roots(root: Path) -> tuple[bool, str]:
    host_path = root / "core" / "host.blood"
    if not host_path.is_file():
        return False, "missing core/host.blood"
    host_text = host_path.read_text(encoding="utf-8")
    hs_m = re.search(r"pub struct HostState\s*\{(.*?)\n\}", host_text, re.S)
    push_m = re.search(r"pub fn push_host_gc_roots\(.*?\n\}", host_text, re.S)
    if not hs_m or not push_m:
        return False, "HostState struct or push_host_gc_roots not found in core/host.blood"
    push_body = push_m.group(0)
    non_lisp_allow = {
        "gc_epoch", "mut_epoch", "fset_epoch", "syntax_chartab_epoch", "category_chartab_epoch",
        "next_timer_id", "next_proc_id", "next_inotify_id", "last_input_ns", "modiff",
        "chars_modiff", "save_modiff", "overlay_modiff", "random_seed", "eval_tick",
        "idle_start_ns", "startup_ns", "kbd_macro_end",
    }
    lisp_fields: list[str] = []
    unrooted: list[str] = []
    for line in hs_m.group(1).splitlines():
        fm = re.match(r"^\s*pub\s+([a-z0-9_]+)\s*:\s*([^/\n]+)", line)
        if not fm:
            continue
        fname, ftype = fm.group(1), fm.group(2).strip()
        if fname in non_lisp_allow or fname.endswith(("_ns", "_ms", "_epoch", "_id", "_count", "_tick", "_ts")):
            continue
        if ftype in ("u64", "Vec<u64>") or re.match(r"Map<[^,]+,\s*u64>", ftype):
            lisp_fields.append(fname)
            if fname not in push_body:
                unrooted.append(fname)
    if unrooted:
        return False, f"unrooted HostState fields ({len(lisp_fields) - len(unrooted)}/{len(lisp_fields)}): {unrooted}"
    return True, f"100% ({len(lisp_fields)}/{len(lisp_fields)}) HostState fields rooted in push_host_gc_roots"


def eval_rule(root: Path, rule: dict[str, Any]) -> tuple[bool, str]:
    kind = rule["kind"]
    paths = rule.get("paths", [])

    if kind == "english_only":
        bad: list[str] = []
        for p in expand_paths(root, paths):
            if CYRILLIC_RE.search(p.read_text(encoding="utf-8", errors="replace")):
                bad.append(str(p.relative_to(root)))
        return (not bad), ("ok" if not bad else f"Cyrillic found in: {bad}")

    if kind == "forbid_path":
        found = [p for p in paths if (root / p).exists()]
        return (not found), ("ok" if not found else f"forbidden paths exist: {found}")

    if kind == "file_loc_cap":
        max_loc = int(rule["max_loc"])
        offenders: list[str] = []
        for p in expand_paths(root, paths):
            loc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            if loc > max_loc:
                offenders.append(f"{p.relative_to(root)}:{loc}>{max_loc}")
        return (not offenders), (
            f"all <= {max_loc} LOC"
            if not offenders
            else f"{len(offenders)} files > {max_loc} LOC (top: {', '.join(offenders[:5])})"
        )

    if kind == "forbid_regex":
        rx = re.compile(rule["pattern"])
        hits: list[str] = []
        for p in expand_paths(root, paths):
            for ln, code in strip_blood_comments(p.read_text(encoding="utf-8", errors="replace")):
                if rx.search(code):
                    hits.append(f"{p.relative_to(root)}:{ln}")
        return (not hits), ("0 hits" if not hits else f"{len(hits)} forbidden hits (e.g. {', '.join(hits[:5])})")

    if kind == "require_regex":
        rx = re.compile(rule["pattern"])
        hits = 0
        for p in expand_paths(root, paths):
            for _, code in strip_blood_comments(p.read_text(encoding="utf-8", errors="replace")):
                if rx.search(code):
                    hits += 1
        return (hits > 0), (f"{hits} matches" if hits > 0 else f"required pattern /{rule['pattern']}/ not found")

    if kind == "max_matches":
        rx = re.compile(rule["pattern"])
        max_count = int(rule["max_count"])
        hits: list[str] = []
        for p in expand_paths(root, paths):
            for ln, code in strip_blood_comments(p.read_text(encoding="utf-8", errors="replace")):
                if rx.search(code):
                    hits.append(f"{p.relative_to(root)}:{ln}")
        return (len(hits) <= max_count), (
            f"{len(hits)} <= {max_count}"
            if len(hits) <= max_count
            else f"{len(hits)} > {max_count} hits ({', '.join(hits[:5])})"
        )

    if kind == "pure_no_io_needs":
        effects = rule.get("forbidden_effects", [])
        forbid_extern = bool(rule.get("forbid_extern", False))
        hits: list[str] = []
        needs_re = re.compile(r"\bneeds\s*\{([^}]*)\}")
        extern_re = re.compile(r"^\s*(?:pub\s+|priv\s+)?extern\b")
        for p in expand_paths(root, paths):
            for ln, code in strip_blood_comments(p.read_text(encoding="utf-8", errors="replace")):
                for nm in needs_re.finditer(code):
                    block = nm.group(1)
                    for eff in effects:
                        if eff in block:
                            hits.append(f"{p.relative_to(root)}:{ln} needs {eff}")
                if forbid_extern and extern_re.search(code):
                    hits.append(f"{p.relative_to(root)}:{ln} extern FFI")
        return (not hits), ("pure (0 forbidden needs/extern)" if not hits else f"violations: {', '.join(hits[:5])}")

    if kind == "no_gui_fd1_leak":
        rx = re.compile(rule["forbid_pattern"])
        hits: list[str] = []
        for p in expand_paths(root, paths):
            for ln, code in strip_blood_comments(p.read_text(encoding="utf-8", errors="replace")):
                if rx.search(code):
                    hits.append(f"{p.relative_to(root)}:{ln}")
        return (not hits), ("0 GUI stdout leaks" if not hits else f"GUI FD1 leak calls: {', '.join(hits[:5])}")

    if kind == "gc_root_and_no_duplicates":
        gc_ok, gc_msg = check_host_state_gc_roots(root)
        forensics = root / "scripts" / "audit" / "poc_h2_static_forensics.py"
        if not forensics.is_file():
            return False, f"{gc_msg}; missing {forensics}"
        proc = subprocess.run(
            [sys.executable, str(forensics)],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            return False, f"poc_h2_static_forensics failed: {proc.stderr.strip()[:160]}"
        data = json.loads(proc.stdout)
        dups = int(data.get("duplicate_subr_names", -1))
        shad = int(data.get("shadowed_dead_stubs_count", -1))
        stubs = int(data.get("active_trivial_stubs_count", -1))
        ok = gc_ok and dups == 0 and shad == 0
        return ok, f"gc=({gc_msg}), duplicate_subr_names={dups}, shadowed_dead_stubs={shad}, active_trivial_stubs={stubs}"

    if kind == "composite_w0_07":
        max_loc = int(rule["max_loc"])
        rx = re.compile(rule["forbid_pattern"])
        cli_bad: list[str] = []
        for p in expand_paths(root, ["cli/*.blood"]):
            loc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            if loc > max_loc:
                cli_bad.append(f"{p.relative_to(root)}:{loc}>{max_loc}")
        gap_hits: list[str] = []
        for p in expand_paths(root, ["core/**/*.blood"]):
            for ln, code in strip_blood_comments(p.read_text(encoding="utf-8", errors="replace")):
                if rx.search(code):
                    gap_hits.append(f"{p.relative_to(root)}:{ln}")
        ok = (not cli_bad) and (not gap_hits)
        return ok, f"cli_over_{max_loc}={len(cli_bad)} ({cli_bad[:3]}), ensure_accessible_contiguous={len(gap_hits)}"

    return False, f"unknown rule kind: {kind}"


def run_planted_bad_calibration() -> int:
    """Prove every fitness rule class fails loudly on a planted violation.

    Exits 2 (non-zero) when ALL planted violations are caught as expected.
    Exits 0 ONLY if calibration itself is broken (a planted violation slipped through),
    so shell checks `check_arch_yaml.py --planted-bad ; test $? -ne 0` catch weakened validators.
    """
    with tempfile.TemporaryDirectory(prefix="bm_arch_cal_") as td:
        tmp = Path(td)
        (tmp / "compat").mkdir()
        (tmp / "pure.blood").write_text(
            "namespace pure\npub fn leak() needs { std.sys.Stdio } {}\nextern \"C\" fn bad_ffi()\n",
            encoding="utf-8",
        )
        (tmp / "big.blood").write_text("\n".join(f"let x{i} = {i}" for i in range(650)) + "\n", encoding="utf-8")
        (tmp / "cyr.yaml").write_text("why: '\u043d\u0430\u0440\u0443\u0448\u0435\u043d\u0438\u0435'\n", encoding="utf-8")
        (tmp / "pgtk.blood").write_text("priv fn draw() { write_stdout_raw(s) }\n", encoding="utf-8")
        (tmp / "loop.blood").write_text("priv fn run_nw_loop() {}\npriv fn run_gui_loop() {}\n", encoding="utf-8")
        (tmp / "poll.blood").write_text("priv fn wait_sleep() { sleep_ms(50) }\n", encoding="utf-8")

        cases = [
            ("english_only", {"kind": "english_only", "paths": ["cyr.yaml"]}),
            ("forbid_path", {"kind": "forbid_path", "paths": ["compat"]}),
            ("file_loc_cap", {"kind": "file_loc_cap", "paths": ["big.blood"], "max_loc": 600}),
            ("forbid_regex", {"kind": "forbid_regex", "paths": ["loop.blood"], "pattern": "run_nw_loop"}),
            ("require_regex", {"kind": "require_regex", "paths": ["poll.blood"], "pattern": "std\\.sys\\.Poll"}),
            ("max_matches", {"kind": "max_matches", "paths": ["loop.blood"], "pattern": "fn run_(nw|gui)_loop", "max_count": 0}),
            (
                "pure_no_io_needs",
                {
                    "kind": "pure_no_io_needs",
                    "paths": ["pure.blood"],
                    "forbidden_effects": ["std.sys.Stdio"],
                    "forbid_extern": True,
                },
            ),
            ("no_gui_fd1_leak", {"kind": "no_gui_fd1_leak", "paths": ["pgtk.blood"], "forbid_pattern": "write_stdout_raw"}),
        ]

        slipped: list[str] = []
        caught: list[str] = []
        for name, rule in cases:
            passed, detail = eval_rule(tmp, rule)
            if passed:
                slipped.append(f"{name}: SLIPPED ({detail})")
            else:
                caught.append(f"{name}: CAUGHT ({detail})")

        for line in caught:
            print(f"[PLANTED-BAD] {line}")
        if slipped:
            for line in slipped:
                print(f"[CALIBRATION_ERROR] {line}", file=sys.stderr)
            return 0
        print(f"Planted-bad calibration rejected {len(caught)}/{len(cases)} planted violations (expected non-zero exit 2).")
        return 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-schema", action="store_true", help="Validate docs/arch/*.yaml schema and refs")
    parser.add_argument("--planted-bad", action="store_true", help="Run planted-bad calibration (exits 2 when all violations caught)")
    parser.add_argument("--report", action="store_true", help="Print full module-by-module architectural fitness report")
    parser.add_argument("--wave", choices=["W0", "W1", "W2", "ALL"], default="W0", help="Target wave for strict enforcement")
    parser.add_argument("--strict", action="store_true", help="Enforce ALL rules in the selected wave (including W0-03 and W0-07)")
    parser.add_argument("--rule", help="Evaluate and strictly enforce a single rule id")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report")
    args = parser.parse_args()

    if args.planted_bad:
        return run_planted_bad_calibration()

    schema_errors = validate_schema(REPO_ROOT)
    if schema_errors:
        for e in schema_errors:
            print(f"[SCHEMA_ERROR] {e}", file=sys.stderr)
        return 2
    if args.validate_schema and not args.report and not args.rule:
        print("Schema valid: 9 architecture YAML contracts (SYSTEM + M1..M8), all emacs_src_refs & current_files verified, DAG acyclic.")
        return 0

    specs = load_arch_specs(ARCH_DIR)
    results: list[dict[str, Any]] = []
    blocking_failures = 0

    for _, spec in specs:
        mid = spec["id"]
        for rule in spec["fitness_rules"]:
            if args.rule and rule["id"] != args.rule:
                continue
            ok, detail = eval_rule(REPO_ROOT, rule)
            rwave = rule["wave"]
            if args.rule:
                enforced = True
            elif args.wave == "W0":
                enforced = (rwave == "W0-now") or (args.strict and rwave in ("W0-now", "W0-03", "W0-07"))
            elif args.wave == "W1":
                enforced = rwave in ("W0-now", "W0-03", "W0-07", "W1")
            else:
                enforced = True

            if ok:
                status = "PASS"
            elif enforced:
                status = "FAIL"
                blocking_failures += 1
            elif rwave.startswith("W0-"):
                status = f"OPEN({rwave})"
            else:
                status = f"DEBT({rwave})"

            results.append(
                {
                    "module": mid,
                    "rule": rule["id"],
                    "wave": rwave,
                    "status": status,
                    "detail": detail,
                }
            )

    if args.rule and not results:
        print(f"Rule not found: {args.rule}", file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps({"blocking_failures": blocking_failures, "results": results}, indent=2))
    else:
        print(f"{'MOD':<7} {'WAVE':<7} {'STATUS':<11} {'RULE':<30} DETAIL")
        print("-" * 100)
        for r in results:
            print(f"{r['module']:<7} {r['wave']:<7} {r['status']:<11} {r['rule']:<30} {r['detail']}")
        print("-" * 100)
        print(f"Total rules={len(results)} blocking_failures={blocking_failures}")

    return 0 if blocking_failures == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
