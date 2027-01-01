#!/usr/bin/env python3
"""Production P2-LLVM-Cov + M4 Multi-Axis Blind-Spot Analyzer.

Runs the isolated Clang llvm-cov coverage build of GNU Emacs 32.0.50 with
strict empty-baseline delta subtraction across all E2E X-ray scenarios,
tracks M4 4-tier Doom package coverage across the 305 working Doom packages
(with straight/repos upstream test discovery), and checks non-batch contour
and META-01..META-05 blind-spot suites.

Output: e2e_xray_out/coverage_gaps.yaml
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
COV_BIN = REPO_ROOT / "artifacts" / "benchmarks" / "oracle_cov_build" / "src" / "emacs"
BYTECODE_C = REPO_ROOT / "emacs" / "src" / "bytecode.c"
SCENARIOS_DIR = REPO_ROOT / "scripts" / "e2e_xray" / "scenarios"
ROOT_MAGIT_SCENARIO = REPO_ROOT / "scripts" / "e2e_xray" / "e2e_magit_dev_session.el"
XRAY_RUNNER_PY = REPO_ROOT / "scripts" / "e2e_xray" / "xray_runner.py"
XRAY_OUT = REPO_ROOT / "e2e_xray_out"
DOOM_AUDIT_YAML = XRAY_OUT / "doom_311_audit.yaml"
ATLAS_JSON = XRAY_OUT / "GLOBAL_ARCHITECTURE_ATLAS.json"
OWNERSHIP_MAP_YAML = REPO_ROOT / "docs" / "arch" / "isotope" / "module_ownership_map.yaml"
M4_EL = REPO_ROOT / "rnd" / "isotope_bakeoff" / "w0_discovery_pocs" / "m4_funnel" / "package_funnel.el"
STRAIGHT_BUILD = Path("/home/veschin/.config/emacs/.local/straight/build-32.0.50")
STRAIGHT_REPOS = Path("/home/veschin/.config/emacs/.local/straight/repos")
PROFRAW_INBOX = XRAY_OUT / "cov_profraw"
DEFAULT_OUT_YAML = XRAY_OUT / "coverage_gaps.yaml"

KEY_INTERNAL_HELPERS = [
    "signal_after_change",
    "internal_lisp_condition_case",
    "exec_byte_code",
    "read_process_output",
    "redisplay_internal",
    "garbage_collect",
    "unwind_to_catch",
    "specbind",
    "unbind_to",
    "run_hook_with_args",
    "safe_eval",
    "eval_sub",
    "funcall_lambda",
    "funcall_subr",
]

DOMAIN_CLUSTER_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("org_knowledge", ("org", "calfw", "markdown", "ox-", "ob-", "nov", "epg", "deft", "roam", "denote", "adoc", "rst")),
    ("git_vc", ("magit", "git", "diff", "forge", "vc-", "blamer", "smerge", "ediff", "timemachine", "ghub", "treepy")),
    ("langs_clojure_jvm", ("clj", "clojure", "cider", "parseclj", "sesman", "edn", "java", "groovy", "scala", "kotlin", "gradle", "maven", "dartclojure", "clomacs")),
    ("langs_systems_scripting", ("rust", "go-", "go_", "python", "pyvenv", "pipenv", "lua", "c-", "cc-", "cmake", "cuda", "zig", "nix", "sh-", "bash", "fish", "makefile", "docker", "terraform", "sql", "ejc", "beancount")),
    ("langs_web_data_markup", ("json", "yaml", "toml", "csv", "xml", "html", "css", "scss", "js", "ts", "typescript", "vue", "web-", "d2-", "graphviz", "plantuml", "mermaid", "dag-draw", "svg", "feature-mode", "latex", "tex", "pdf")),
    ("completion_nav_evil", ("evil", "vertico", "orderless", "consult", "marginalia", "corfu", "cape", "company", "embark", "avy", "ace-", "hydra", "transient", "which-key", "smartparens", "paredit", "lispy", "undo", "vundo", "wgrep", "swiper", "helm", "ivy", "prescient", "yasnippet", "expand-region", "aggressive-indent", "better-jumper")),
    ("ui_themes_modeline", ("theme", "doom-modeline", "solaire", "treemacs", "dirvish", "dired", "nerd-icons", "all-the-icons", "hl-todo", "rainbow", "centered-window", "writeroom", "focus", "persp", "tab-", "winum", "popper", "posframe", "cfrs", "lv", "nano", "pulsar", "beacon", "xterm", "clipetty", "visual-fill")),
    ("async_http_llm_sqlite", ("sqlite", "emacsql", "gptel", "aider", "llm", "http", "url", "request", "plz", "aio", "async", "deferred", "queue", "pcache", "persistent", "jsonrpc", "eglot", "lsp", "dape", "websocket", "alert", "powerthesaurus", "define-word", "wordnut", "synosaurus", "confluence")),
    ("testing_lint_devtools", ("ert", "buttercup", "overseer", "flycheck", "flymake", "package-lint", "helpful", "macrostep", "elisp", "profiler", "benchmark", "apheleia", "refactor", "pkg-info", "epl", "proof", "coq", "company-coq", "android")),
    ("core_utils_misc", ()),
]

REQUIRED_TOP_KEYS = [
    "schema_version",
    "generated_at",
    "engine",
    "binaries",
    "c_primitive_coverage",
    "bytecode_opcode_coverage",
    "internal_helper_coverage",
    "module_coverage",
    "doom_packages",
    "non_batch_contours",
    "meta_blind_spots",
    "scenarios_summary",
]


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["LC_ALL"] = "C.UTF-8"
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    if extra:
        env.update(extra)
    return env


def _extract_subr_universe(bin_path: Path) -> tuple[dict[str, str], list[str]]:
    """Extract live S* subr structs from binary via nm and map Sfoo -> Ffoo.

    Also captures static Swatch_* GC watcher structs (stripping .N suffixes).
    Returns (s_to_f_map, watcher_names).
    """
    out = subprocess.check_output(
        ["nm", str(bin_path)],
        text=True,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    s_to_f: dict[str, str] = {}
    watchers: list[str] = []
    for line in out.splitlines():
        m = re.search(r"\s[dDbB]\s(S[A-Za-z0-9_]+)(?:\.\d+)?$", line)
        if not m:
            continue
        sym = m.group(1)
        if sym.startswith("Swatch_"):
            watchers.append(sym)
            s_to_f[sym] = "F" + sym[1:]
        else:
            s_to_f[sym] = "F" + sym[1:]
    return s_to_f, sorted(set(watchers))


def _find_all_bytecode_case_lines(bytecode_c: Path) -> dict[str, int]:
    """Locate CASE (B<opcode>): line numbers in emacs/src/bytecode.c."""
    if not bytecode_c.exists():
        return {}
    found: dict[str, int] = {}
    pat = re.compile(r"\bCASE\s*\((B[A-Za-z0-9_]+)\)\s*:")
    for idx, line in enumerate(bytecode_c.read_text(errors="ignore").splitlines(), 1):
        m = pat.search(line)
        if m and m.group(1) not in found:
            found[m.group(1)] = idx
    return found


def _merge_profraws(profraws: list[Path], out_profdata: Path) -> None:
    cmd = ["llvm-profdata", "merge", "-sparse", *[str(p) for p in profraws], "-o", str(out_profdata)]
    subprocess.run(
        cmd,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _export_cov_data(
    cov_bin: Path,
    profdata: Path,
    include_bytecode_lines: bool = True,
) -> tuple[dict[str, int], dict[int, int]]:
    """Export function execution counts and bytecode.c line counts via llvm-cov export."""
    cmd = [
        "llvm-cov",
        "export",
        "-skip-expansions",
        "-skip-branches",
        f"-instr-profile={profdata}",
        str(cov_bin),
    ]
    out = subprocess.check_output(
        cmd,
        text=True,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    payload = json.loads(out)["data"][0]
    funcs: dict[str, int] = {}
    for fn in payload.get("functions", []):
        name = fn.get("name", "")
        short = name.split(":")[-1]
        funcs[short] = funcs.get(short, 0) + int(fn.get("count", 0))

    bc_lines: dict[int, int] = {}
    if include_bytecode_lines:
        for fentry in payload.get("files", []):
            if Path(fentry.get("filename", "")).name != "bytecode.c":
                continue
            for seg in fentry.get("segments", []):
                # [line, col, count, has_count, is_region_entry, is_gap]
                if len(seg) >= 4 and seg[3]:
                    ln = int(seg[0])
                    cnt = int(seg[2])
                    if cnt > bc_lines.get(ln, 0):
                        bc_lines[ln] = cnt
    return funcs, bc_lines


def _run_emacs_profiled(
    cov_bin: Path,
    emacs_args: list[str],
    prof_dir: Path,
    prefix: str,
    extra_env: dict[str, str] | None = None,
    timeout: int = 45,
) -> tuple[int, str, str, float, list[Path]]:
    prof_dir.mkdir(parents=True, exist_ok=True)
    env_extra = {"LLVM_PROFILE_FILE": str(prof_dir / f"{prefix}_%p.profraw")}
    if extra_env:
        env_extra.update(extra_env)
    env = _clean_env(env_extra)
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [str(cov_bin), *emacs_args],
            cwd=str(REPO_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        rc = proc.returncode
        stdout = proc.stdout
        stderr = proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc = 124
        stdout = (exc.stdout or b"").decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = f"[TIMEOUT after {timeout}s]"
    wall_ms = round((time.monotonic() - t0) * 1000.0, 2)
    raws = sorted(p for p in prof_dir.glob(f"{prefix}_*.profraw") if p.stat().st_size > 0)
    return rc, stdout, stderr, wall_ms, raws


def _delta_map(cur: dict[Any, int], base: dict[Any, int]) -> dict[Any, int]:
    return {k: v - base.get(k, 0) for k, v in cur.items() if v > base.get(k, 0)}


def _hit_bytecode_opcodes(
    bc_cases: dict[str, int],
    delta_lines: dict[int, int],
) -> set[str]:
    ordered = sorted(bc_cases.items(), key=lambda kv: kv[1])
    hits: set[str] = set()
    for i, (op, ln) in enumerate(ordered):
        next_ln = ordered[i + 1][1] if i + 1 < len(ordered) else ln + 7
        end_ln = max(ln + 1, min(ln + 7, next_ln))
        if any(delta_lines.get(k, 0) > 0 for k in range(ln, end_ln)):
            hits.add(op)
    return hits


def _load_ownership_mapping(ownership_path: Path) -> tuple[dict[str, str], list[str], dict[str, str]]:
    """Parse docs/arch/isotope/module_ownership_map.yaml flexibly.

    Returns (f_sym_to_module, ordered_modules, c_file_to_module).
    """
    if not ownership_path.exists():
        return {}, [], {}
    data = yaml.safe_load(ownership_path.read_text(errors="replace")) or {}
    f_to_mod: dict[str, str] = {}
    file_to_mod: dict[str, str] = {}
    mod_names: list[str] = []

    def _register_sym(mod_name: str, item: Any) -> None:
        if isinstance(item, str):
            sym = item.strip()
        elif isinstance(item, dict):
            sym = str(item.get("c_func") or item.get("c_sym") or item.get("subr_sym") or item.get("symbol") or "").strip()
        else:
            return
        if not sym:
            return
        if sym.startswith("F"):
            f_to_mod[sym] = mod_name
        elif sym.startswith("S"):
            f_to_mod["F" + sym[1:]] = mod_name
        else:
            # Lisp name fallback
            f_to_mod["F" + sym.replace("-", "_")] = mod_name

    def _register_file(mod_name: str, item: Any) -> None:
        if isinstance(item, str):
            file_to_mod[Path(item).name] = mod_name
        elif isinstance(item, dict):
            fp = str(item.get("file") or item.get("path") or "").strip()
            if fp:
                file_to_mod[Path(fp).name] = mod_name

    def _walk_module(mod_name: str, body: dict[str, Any]) -> None:
        if mod_name not in mod_names:
            mod_names.append(mod_name)
        for key in ("defuns", "primitives", "c_primitives", "symbols", "subrs", "f_functions", "watchers", "owned_defuns"):
            vals = body.get(key)
            if isinstance(vals, list):
                for v in vals:
                    _register_sym(mod_name, v)
            elif isinstance(vals, dict):
                for k, v in vals.items():
                    _register_sym(mod_name, k)
                    if isinstance(v, dict):
                        _register_sym(mod_name, v)
        for key in ("c_files", "files", "src_files", "owned_files"):
            vals = body.get(key)
            if isinstance(vals, list):
                for v in vals:
                    _register_file(mod_name, v)

    modules_obj = data.get("modules")
    if isinstance(modules_obj, dict):
        for mname, body in modules_obj.items():
            if isinstance(body, dict):
                _walk_module(str(mname), body)
    elif isinstance(modules_obj, list):
        for entry in modules_obj:
            if isinstance(entry, dict):
                mname = str(entry.get("id") or entry.get("name") or entry.get("module") or "UNKNOWN")
                _walk_module(mname, entry)

    # Also support flat defun_owner / symbol_to_module / primitive_ownership tables
    for flat_key in ("defun_to_module", "primitive_to_module", "symbol_to_module", "c_func_to_module", "ownership"):
        flat = data.get(flat_key)
        if isinstance(flat, dict):
            for sym, mod_name in flat.items():
                if isinstance(mod_name, str):
                    if mod_name not in mod_names:
                        mod_names.append(mod_name)
                    if sym.startswith("S"):
                        f_to_mod["F" + sym[1:]] = mod_name
                    elif sym.startswith("F"):
                        f_to_mod[sym] = mod_name
                    else:
                        f_to_mod["F" + sym.replace("-", "_")] = mod_name

    # Flat list of records: [{c_func, subr_sym, module, file}, ...]
    for list_key in ("primitives", "defuns", "entries", "all_defuns"):
        lst = data.get(list_key)
        if isinstance(lst, list):
            for rec in lst:
                if not isinstance(rec, dict):
                    continue
                mod_name = str(rec.get("module") or rec.get("owner") or "").strip()
                if not mod_name:
                    continue
                if mod_name not in mod_names:
                    mod_names.append(mod_name)
                _register_sym(mod_name, rec)
                if rec.get("file"):
                    _register_file(mod_name, rec["file"])

    return f_to_mod, mod_names, file_to_mod


def _collect_scenario_files() -> list[Path]:
    files: list[Path] = []
    if ROOT_MAGIT_SCENARIO.exists():
        files.append(ROOT_MAGIT_SCENARIO)
    if SCENARIOS_DIR.exists():
        files.extend(sorted(SCENARIOS_DIR.glob("*.el")))
    return files


def _run_self_check_baseline(cov_bin: Path, oracle_bin: Path, timeout: int) -> int:
    if not cov_bin.exists():
        print(f"ERROR: coverage binary missing: {cov_bin}", file=sys.stderr)
        return 2
    s_to_f, _ = _extract_subr_universe(oracle_bin if oracle_bin.exists() else cov_bin)
    valid_f = set(s_to_f.values())
    with tempfile.TemporaryDirectory(prefix="cov_selfcheck_") as td:
        td_path = Path(td)
        rc1, _, err1, _, raws1 = _run_emacs_profiled(
            cov_bin, ["-Q", "--batch", "--eval", "(progn nil)"], td_path / "run1", "b1", timeout=timeout
        )
        rc2, _, err2, _, raws2 = _run_emacs_profiled(
            cov_bin, ["-Q", "--batch", "--eval", "(progn nil)"], td_path / "run2", "b2", timeout=timeout
        )
        if rc1 != 0 or rc2 != 0 or not raws1 or not raws2:
            print(
                f"BASELINE_SELF_CHECK_FAIL rc1={rc1} rc2={rc2} err1={err1[:200]} err2={err2[:200]}",
                file=sys.stderr,
            )
            return 1
        p1 = td_path / "b1.profdata"
        p2 = td_path / "b2.profdata"
        _merge_profraws(raws1, p1)
        _merge_profraws(raws2, p2)
        f1, _ = _export_cov_data(cov_bin, p1, include_bytecode_lines=False)
        f2, _ = _export_cov_data(cov_bin, p2, include_bytecode_lines=False)
        d12 = {k: v for k, v in _delta_map(f2, f1).items() if k in valid_f}
        d21 = {k: v for k, v in _delta_map(f1, f2).items() if k in valid_f}
        if d12 or d21:
            print(
                f"BASELINE_SELF_CHECK_FAIL d12={len(d12)}({list(d12.keys())[:5]}) d21={len(d21)}({list(d21.keys())[:5]})",
                file=sys.stderr,
            )
            return 1
        base_f_hits = sum(1 for k in valid_f if f1.get(k, 0) > 0)
        print(f"BASELINE_SELF_CHECK_OK startup_F_hits={base_f_hits} delta_run2_vs_run1=0 delta_run1_vs_run2=0")
        return 0


def _classify_domain_cluster(pkg_name: str) -> str:
    low = pkg_name.lower()
    for cluster, prefixes in DOMAIN_CLUSTER_RULES:
        if not prefixes:
            return cluster
        if any(p in low for p in prefixes):
            return cluster
    return "core_utils_misc"


def _resolve_straight_repo_and_tests(pkg_name: str) -> tuple[str | None, list[str]]:
    """Map straight/build-32.0.50/<pkg> symlinks back to straight/repos/<repo> and list upstream test files."""
    repo_dir: Path | None = None
    bdir = STRAIGHT_BUILD / pkg_name
    if bdir.exists():
        for entry in sorted(bdir.iterdir()):
            if entry.is_symlink():
                try:
                    resolved = entry.resolve()
                except OSError:
                    continue
                if STRAIGHT_REPOS in resolved.parents:
                    rel = resolved.relative_to(STRAIGHT_REPOS)
                    if rel.parts:
                        cand = STRAIGHT_REPOS / rel.parts[0]
                        if cand.is_dir():
                            repo_dir = cand
                            break
    if repo_dir is None and STRAIGHT_REPOS.exists():
        for cand_name in (pkg_name, f"{pkg_name}-mode", f"emacs-{pkg_name}", f"{pkg_name}.el"):
            cand = STRAIGHT_REPOS / cand_name
            if cand.is_dir():
                repo_dir = cand
                break
    if repo_dir is None:
        return None, []

    test_files: list[str] = []
    seen: set[str] = set()
    for pattern in ("*test*.el", "*tests*.el", "test/**/*.el", "tests/**/*.el", "t/**/*.el"):
        for tf in sorted(repo_dir.glob(pattern)):
            if not tf.is_file():
                continue
            s = str(tf)
            if s not in seen:
                seen.add(s)
                test_files.append(s)
    return repo_dir.name, test_files[:20]


def _pkg_feature_stems(pkg_name: str, entry: str) -> set[str]:
    stems: set[str] = {pkg_name}
    if entry:
        stems.add(entry)
    bdir = STRAIGHT_BUILD / pkg_name
    if bdir.exists():
        for f in bdir.iterdir():
            if not f.name.endswith(".el"):
                continue
            if f.name.endswith(("-autoloads.el", "-pkg.el", "-test.el", "-tests.el")):
                continue
            stems.add(f.name[:-3])
    return {s for s in stems if s}


def _load_validated_traces() -> list[tuple[str, dict[str, Any]]]:
    traces: list[tuple[str, dict[str, Any]]] = []
    root_magit = XRAY_OUT / "xray_gnu_emacs_32.yaml"
    if root_magit.exists():
        d = yaml.safe_load(root_magit.read_text(errors="replace")) or {}
        if d.get("exit_code") == 0 and d.get("steps"):
            traces.append(("e2e_magit_dev_session", d))
    if XRAY_OUT.exists():
        for sub in sorted(XRAY_OUT.iterdir()):
            if not sub.is_dir():
                continue
            xp = sub / "xray_gnu_emacs_32.yaml"
            vp = sub / "validation.yaml"
            if not xp.exists():
                continue
            d = yaml.safe_load(xp.read_text(errors="replace")) or {}
            v = yaml.safe_load(vp.read_text(errors="replace")) if vp.exists() else {"verdict": "PASS"}
            verdict = (v or {}).get("verdict") or ((v or {}).get("validation") or {}).get("verdict")
            if d.get("exit_code") == 0 and verdict == "PASS":
                traces.append((sub.name, d))
    return traces


def _extract_tokens_from_trace(trace: dict[str, Any]) -> tuple[set[str], set[str]]:
    """Return (loaded_features, runtime_call_tokens) from a validated xray trace."""
    loaded: set[str] = set()
    runtime_tokens: set[str] = set()

    for k, deps in (trace.get("package_dependency_graph") or {}).items():
        if k != "ROOT":
            loaded.add(str(k))
        for dep in deps or []:
            loaded.add(str(dep))

    def _add_symbol_tokens(raw: str) -> None:
        tok = raw.strip()
        if not tok or tok in ("let", "let*", "progn", "cond", "if", "when", "unless", "while", "dolist", "lambda", "Automatic GC", "apply", "funcall"):
            return
        runtime_tokens.add(tok)

    for st in trace.get("steps") or []:
        ct = st.get("call_trees") or {}
        for kind in ("cpu", "memory_bytes"):
            node = ct.get(kind) or {}
            for chain in node.get("top_call_chains") or []:
                for part in str(chain.get("path", "")).split("->"):
                    _add_symbol_tokens(part)
            for edge in node.get("top_call_edges") or []:
                for part in str(edge.get("edge", "")).split("->"):
                    _add_symbol_tokens(part)
        ops = (st.get("operations") or {}).get("counts") or {}
        if isinstance(ops, dict):
            for op_name, cnt in ops.items():
                if int(cnt or 0) > 0:
                    _add_symbol_tokens(str(op_name).replace("_", "-"))
        ds = st.get("data_shape") or {}
        for feat in ds.get("sample_features_added") or []:
            loaded.add(str(feat))

    return loaded, runtime_tokens


def _run_live_m4_probe(cov_bin: Path, working_pkgs: list[dict[str, Any]], scenarios: list[Path], timeout: int) -> dict[str, dict[str, Any]]:
    """Optional live M4 4-tier hook execution across scenarios using package_funnel.el."""
    if not M4_EL.exists():
        return {}
    pkg_dir_pairs = [
        (p["pkg"], str(STRAIGHT_BUILD / p["pkg"]))
        for p in working_pkgs
        if (STRAIGHT_BUILD / p["pkg"]).exists()
    ]
    agg: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="m4_live_") as td:
        td_path = Path(td)
        pairs_file = td_path / "pkg_dirs.json"
        pairs_file.write_text(json.dumps(pkg_dir_pairs))
        wrapper_el = td_path / "m4_wrapper.el"
        wrapper_el.write_text(
            f"""(require 'json)
(load-file "{M4_EL}")
(defvar m4-live-out (getenv "M4_LIVE_OUT"))
(defvar m4-live-pairs
  (mapcar (lambda (x) (cons (aref x 0) (aref x 1)))
          (json-parse-string (with-temp-buffer (insert-file-contents "{pairs_file}") (buffer-string)))))
(defvar m4-live-armed-p nil)
(defun m4-live-maybe-arm ()
  (unless m4-live-armed-p
    (setq m4-live-armed-p t)
    (isotope-m4-snapshot-and-arm m4-live-pairs)))
(add-hook 'kill-emacs-hook (lambda () (when m4-live-out (isotope-m4-report-json m4-live-out))))
"""
        )
        for idx, scen in enumerate(scenarios):
            out_json = td_path / f"m4_{idx}.json"
            env = _clean_env({"M4_LIVE_OUT": str(out_json), "XRAY_TMPDIR": str(td_path / f"tmp_{idx}"), "XRAY_MODE": "clean"})
            scen_body = scen.read_text(errors="replace")
            # Arm right before the second xray-run-step (after typical step_1 package load)
            injected_el = td_path / f"scen_{idx}.el"
            parts = scen_body.split("(xray-run-step", 2)
            if len(parts) == 3:
                injected = parts[0] + "(xray-run-step" + parts[1] + "\n(m4-live-maybe-arm)\n(xray-run-step" + parts[2]
            else:
                injected = scen_body + "\n(m4-live-maybe-arm)\n"
            injected_el.write_text(injected)
            try:
                subprocess.run(
                    [str(cov_bin), "-Q", "--batch", "-l", str(wrapper_el), "-l", str(injected_el)],
                    cwd=str(REPO_ROOT),
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired:
                continue
            if not out_json.exists():
                continue
            try:
                rep = json.loads(out_json.read_text())
            except json.JSONDecodeError:
                continue
            for pkg, rec in rep.items():
                cur = agg.setdefault(pkg, {"present": False, "api_calls": 0, "cmd_calls": 0, "defined_fns": 0})
                if rec.get("tier") != "TIER_0_ABSENT":
                    cur["present"] = True
                cur["api_calls"] += int(rec.get("api_calls") or 0)
                cur["cmd_calls"] += int(rec.get("cmd_calls") or 0)
                cur["defined_fns"] = max(cur["defined_fns"], int(rec.get("defined_fns") or 0))
    return agg


def _analyze_doom_packages(
    traces: list[tuple[str, dict[str, Any]]],
    live_m4: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if not DOOM_AUDIT_YAML.exists():
        return {
            "audit_present": False,
            "total_packages": 0,
            "working_total": 0,
            "batch_error_packages": 0,
            "asset_only_packages": 0,
            "covered_count": 0,
            "uncovered_count": 0,
            "coverage_pct": 0.0,
            "tier_2_3_exercised_pct": 0.0,
            "m4_source": "missing_audit",
            "m4_tier_breakdown": {},
            "uncovered_and_tier1_clusters": {},
        }

    audit = yaml.safe_load(DOOM_AUDIT_YAML.read_text(errors="replace")) or {}
    pkgs = audit.get("packages") or []
    working = [p for p in pkgs if p.get("status") == "OK"]
    errors = [p for p in pkgs if p.get("status") == "ERR"]
    assets = [p for p in pkgs if p.get("status") == "NO_EL"]

    all_loaded: set[str] = set()
    all_runtime: set[str] = set()
    for _sid, tr in traces:
        ld, rt = _extract_tokens_from_trace(tr)
        all_loaded |= ld
        all_runtime |= rt

    tier_counts = {
        "TIER_0_ABSENT": 0,
        "TIER_1_LOAD_ONLY": 0,
        "TIER_2_API_EXERCISED": 0,
        "TIER_3_INTERACTIVE_EXERCISED": 0,
    }
    clusters: dict[str, list[dict[str, Any]]] = {}
    covered_pkgs: list[str] = []
    tier1_pkgs: list[str] = []
    tier0_pkgs: list[str] = []

    for p in working:
        pkg_name = str(p.get("pkg", ""))
        entry = str(p.get("entry", ""))
        stems = _pkg_feature_stems(pkg_name, entry)
        present_in_traces = bool(stems & all_loaded)

        # Runtime symbol prefix matching: require stem + "-" or exact stem in call-tree/op tokens
        trace_api_hit = False
        if present_in_traces:
            for st in stems:
                if len(st) < 3:
                    continue
                if st in all_runtime or any(tok.startswith(st + "-") or tok.startswith(st + "/") for tok in all_runtime):
                    trace_api_hit = True
                    break

        live = (live_m4 or {}).get(pkg_name) if live_m4 else None
        if live is not None:
            present = bool(live["present"] or present_in_traces)
            if not present:
                tier = "TIER_0_ABSENT"
            elif live["cmd_calls"] > 0:
                tier = "TIER_3_INTERACTIVE_EXERCISED"
            elif live["api_calls"] > 0 or trace_api_hit:
                tier = "TIER_2_API_EXERCISED"
            else:
                tier = "TIER_1_LOAD_ONLY"
        else:
            if not present_in_traces:
                tier = "TIER_0_ABSENT"
            elif trace_api_hit:
                tier = "TIER_2_API_EXERCISED"
            else:
                tier = "TIER_1_LOAD_ONLY"

        tier_counts[tier] += 1
        if tier != "TIER_0_ABSENT":
            covered_pkgs.append(pkg_name)
        if tier == "TIER_0_ABSENT":
            tier0_pkgs.append(pkg_name)
        elif tier == "TIER_1_LOAD_ONLY":
            tier1_pkgs.append(pkg_name)

        if tier in ("TIER_0_ABSENT", "TIER_1_LOAD_ONLY"):
            cname = _classify_domain_cluster(pkg_name)
            repo_name, test_files = _resolve_straight_repo_and_tests(pkg_name)
            clusters.setdefault(cname, []).append(
                {
                    "pkg": pkg_name,
                    "entry": entry,
                    "tier": tier,
                    "el_count": int(p.get("el_count") or 0),
                    "straight_repo": repo_name or "",
                    "upstream_test_count": len(test_files),
                    "upstream_tests_sample": test_files[:5],
                }
            )

    working_total = len(working)
    covered_count = len(covered_pkgs)
    t23 = tier_counts["TIER_2_API_EXERCISED"] + tier_counts["TIER_3_INTERACTIVE_EXERCISED"]
    cluster_summary = {
        cname: {
            "count": len(items),
            "tier_0_count": sum(1 for x in items if x["tier"] == "TIER_0_ABSENT"),
            "tier_1_count": sum(1 for x in items if x["tier"] == "TIER_1_LOAD_ONLY"),
            "with_upstream_tests": sum(1 for x in items if x["upstream_test_count"] > 0),
            "packages": sorted(items, key=lambda x: (0 if x["tier"] == "TIER_0_ABSENT" else 1, -x["upstream_test_count"], x["pkg"])),
        }
        for cname, items in sorted(clusters.items(), key=lambda kv: -len(kv[1]))
    }

    return {
        "audit_present": True,
        "total_packages": int(audit.get("total_packages") or len(pkgs)),
        "working_total": working_total,
        "batch_error_packages": len(errors),
        "asset_only_packages": len(assets),
        "covered_count": covered_count,
        "uncovered_count": len(tier0_pkgs),
        "tier1_load_only_count": len(tier1_pkgs),
        "coverage_pct": round(100.0 * covered_count / max(1, working_total), 2),
        "tier_2_3_exercised_count": t23,
        "tier_2_3_exercised_pct": round(100.0 * t23 / max(1, working_total), 2),
        "m4_source": "live_m4_hook_plus_traces" if live_m4 else "trace_inferred_call_trees",
        "m4_tier_breakdown": tier_counts,
        "uncovered_and_tier1_clusters": cluster_summary,
    }


def _check_json_report(path: Path) -> tuple[bool, dict[str, Any]]:
    if not path.exists():
        return False, {}
    try:
        data = json.loads(path.read_text(errors="replace"))
        return isinstance(data, dict), data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return False, {}


def _check_nonbatch_contours() -> dict[str, Any]:
    pty_path = XRAY_OUT / "nonbatch_pty_suite.json"
    dc_path = XRAY_OUT / "nonbatch_daemon_cabi_suite.json"
    neg_path = XRAY_OUT / "nonbatch_negative_suite.json"

    pty_ok, pty_data = _check_json_report(pty_path)
    dc_ok, dc_data = _check_json_report(dc_path)
    neg_ok, neg_data = _check_json_report(neg_path)

    pty_pass = bool(pty_ok and pty_data.get("passed") is True)
    neg_pass = bool(neg_ok and neg_data.get("passed") is True)

    contours_sub = dc_data.get("contours") if isinstance(dc_data.get("contours"), dict) else {}
    daemon_node = contours_sub.get("daemon") if isinstance(contours_sub.get("daemon"), dict) else dc_data.get("daemon")
    cabi_node = contours_sub.get("cabi_threads") if isinstance(contours_sub.get("cabi_threads"), dict) else dc_data.get("cabi_threads")

    daemon_pass = bool(dc_ok and (daemon_node.get("passed") is True if isinstance(daemon_node, dict) else dc_data.get("passed") is True))
    cabi_pass = bool(dc_ok and (cabi_node.get("passed") is True if isinstance(cabi_node, dict) else dc_data.get("passed") is True))

    statuses = {
        "pty": {"file": str(pty_path.relative_to(REPO_ROOT)), "present": pty_ok, "passed": pty_pass},
        "daemon": {"file": str(dc_path.relative_to(REPO_ROOT)), "present": dc_ok, "passed": daemon_pass},
        "cabi_threads": {"file": str(dc_path.relative_to(REPO_ROOT)), "present": dc_ok, "passed": cabi_pass},
        "negative": {"file": str(neg_path.relative_to(REPO_ROOT)), "present": neg_ok, "passed": neg_pass},
    }
    passing = sum(1 for v in statuses.values() if v["passed"])
    return {
        "required": 4,
        "passing": passing,
        "contours": statuses,
        "_raw_dc": dc_data,
        "_raw_neg": neg_data,
    }


def _check_meta_blind_spots(
    traces: list[tuple[str, dict[str, Any]]],
    dc_data: dict[str, Any],
) -> dict[str, Any]:
    # META-01: xray_runner.py 10-bucket substring heuristic purged
    meta01_ok = False
    if XRAY_RUNNER_PY.exists():
        txt = XRAY_RUNNER_PY.read_text(errors="replace")
        has_map_ref = "module_ownership_map.yaml" in txt
        has_old_heuristic = "def classify_entity(" in txt and "ElispHeap_GC" in txt and "Subprocess_Git" in txt
        meta01_ok = bool(has_map_ref and not has_old_heuristic)

    trace_ids = [sid for sid, _ in traces]
    meta02_hits = [s for s in trace_ids if any(k in s for k in ("collision", "multi_pkg", "w0_doom_"))]
    meta03_hits = [s for s in trace_ids if any(k in s for k in ("stress", "longline", "pathology"))]
    meta04_hits = [s for s in trace_ids if any(k in s for k in ("unicode", "bidi", "rawbyte", "raw_byte", "w0_core_"))]

    m5_node = dc_data.get("meta_05") or dc_data.get("elc_eln_parity") or (dc_data.get("contours") or {}).get("elc_eln_parity")
    meta05_ok = bool(
        (isinstance(m5_node, dict) and m5_node.get("passed") is True)
        or (isinstance(m5_node, bool) and m5_node)
    )

    return {
        "META-01_xray_10_bucket_purged": {"status": "PASS" if meta01_ok else "GAP", "passed": meta01_ok},
        "META-02_multi_pkg_collision": {
            "status": "PASS" if bool(meta02_hits) else "GAP",
            "passed": bool(meta02_hits),
            "matching_scenarios": meta02_hits,
        },
        "META-03_stress_pathology": {
            "status": "PASS" if bool(meta03_hits) else "GAP",
            "passed": bool(meta03_hits),
            "matching_scenarios": meta03_hits,
        },
        "META-04_unicode_bidi_raw_byte": {
            "status": "PASS" if bool(meta04_hits) else "GAP",
            "passed": bool(meta04_hits),
            "matching_scenarios": meta04_hits,
        },
        "META-05_elc_eln_parity": {
            "status": "PASS" if meta05_ok else "GAP",
            "passed": meta05_ok,
        },
    }


def _collect_nonbatch_profraws(
    cov_bin: Path,
    base_funcs: dict[str, int],
    base_bc_lines: dict[int, int],
    bc_cases: dict[str, int],
    valid_f: set[str],
    td_path: Path,
) -> tuple[set[str], set[str], int, dict[str, int]]:
    """Ingest optional non-batch .profraw files saved under e2e_xray_out/cov_profraw/."""
    if not PROFRAW_INBOX.exists():
        return set(), set(), 0, {}
    raws = sorted(p for p in PROFRAW_INBOX.rglob("*.profraw") if p.stat().st_size > 0)
    if not raws:
        return set(), set(), 0, {}
    groups: dict[str, list[Path]] = {}
    for p in raws:
        rel_parent = str(p.parent.relative_to(PROFRAW_INBOX))
        groups.setdefault(rel_parent, []).append(p)
    hit_f: set[str] = set()
    hit_bc: set[str] = set()
    group_hits: dict[str, int] = {}
    for idx, (gname, plist) in enumerate(sorted(groups.items())):
        pdata = td_path / f"ext_{idx}.profdata"
        _merge_profraws(plist, pdata)
        funcs, bc_lines = _export_cov_data(cov_bin, pdata, include_bytecode_lines=True)
        # Conservative baseline subtraction scaled by number of files in group
        n = len(plist)
        g_f = {
            k
            for k in valid_f
            if funcs.get(k, 0) > (0 if base_funcs.get(k, 0) == 0 else n * base_funcs[k])
        }
        scaled_bc = {ln: cnt * n for ln, cnt in base_bc_lines.items()}
        g_bc = _hit_bytecode_opcodes(bc_cases, _delta_map(bc_lines, scaled_bc))
        hit_f |= g_f
        hit_bc |= g_bc
        group_hits[gname] = len(g_f)
    return hit_f, hit_bc, len(raws), group_hits


def run_analysis(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    cov_bin = Path(args.cov_bin)
    oracle_bin = Path(args.oracle_bin)
    out_yaml = Path(args.out)

    if not cov_bin.exists():
        print(f"ERROR: coverage binary not found: {cov_bin}", file=sys.stderr)
        return 2
    if not oracle_bin.exists():
        print(f"ERROR: oracle binary not found: {oracle_bin}", file=sys.stderr)
        return 2

    oracle_s_to_f, oracle_watchers = _extract_subr_universe(oracle_bin)
    cov_s_to_f, cov_watchers = _extract_subr_universe(cov_bin)
    oracle_f_set = set(oracle_s_to_f.values())
    cov_f_set = set(cov_s_to_f.values())
    uninstrumented_f = sorted(oracle_f_set - cov_f_set)
    f_to_mod, mod_names, _file_to_mod = _load_ownership_mapping(OWNERSHIP_MAP_YAML)
    bc_cases = _find_all_bytecode_case_lines(BYTECODE_C)
    scenarios = _collect_scenario_files()

    with tempfile.TemporaryDirectory(prefix="p2_cov_analyze_") as td:
        td_path = Path(td)

        # 1. Empty baseline (-Q --batch --eval '(progn nil)')
        rc_b, _, err_b, base_ms, b_raws = _run_emacs_profiled(
            cov_bin,
            ["-Q", "--batch", "--eval", "(progn nil)"],
            td_path / "base",
            "base",
            timeout=args.timeout,
        )
        if rc_b != 0 or not b_raws:
            print(f"ERROR: empty baseline run failed rc={rc_b} err={err_b[:300]}", file=sys.stderr)
            return 1
        base_profdata = td_path / "base.profdata"
        _merge_profraws(b_raws, base_profdata)
        base_funcs, base_bc_lines = _export_cov_data(cov_bin, base_profdata, include_bytecode_lines=True)
        startup_f_hits = {k for k in oracle_f_set if base_funcs.get(k, 0) > 0}

        # 2. Sequential scenario runs with strict per-scenario delta vs 1 * baseline
        passing_scenarios: list[dict[str, Any]] = []
        failing_scenarios: list[dict[str, Any]] = []
        agg_f_hits: set[str] = set()
        agg_f_delta_calls: dict[str, int] = {}
        agg_bc_hits: set[str] = set()
        agg_helper_deltas: dict[str, int] = {h: 0 for h in KEY_INTERNAL_HELPERS}
        all_passing_raws: list[Path] = []

        for idx, scen in enumerate(scenarios):
            s_prof_dir = td_path / f"s_{idx}"
            s_tmp_dir = td_path / f"tmp_{idx}"
            s_tmp_dir.mkdir(parents=True, exist_ok=True)
            rc, _out, err, wall_ms, s_raws = _run_emacs_profiled(
                cov_bin,
                ["-Q", "--batch", "-l", str(scen)],
                s_prof_dir,
                "s",
                extra_env={"XRAY_TMPDIR": str(s_tmp_dir), "XRAY_MODE": "clean"},
                timeout=args.timeout,
            )
            rel_scen = str(scen.relative_to(REPO_ROOT)) if REPO_ROOT in scen.parents else str(scen)
            if rc != 0 or not s_raws:
                tail = " | ".join(line.strip() for line in err.splitlines()[-3:] if line.strip())[:240]
                failing_scenarios.append(
                    {
                        "scenario": scen.stem,
                        "file": rel_scen,
                        "rc": rc,
                        "wall_ms": wall_ms,
                        "reason": "timeout" if rc == 124 else ("no_profraw" if rc == 0 else "non_zero_exit"),
                        "stderr_tail": tail,
                    }
                )
                continue

            all_passing_raws.extend(s_raws)
            s_profdata = td_path / f"s_{idx}.profdata"
            _merge_profraws(s_raws, s_profdata)
            s_funcs, s_bc_lines = _export_cov_data(cov_bin, s_profdata, include_bytecode_lines=True)

            df = _delta_map(s_funcs, base_funcs)
            dbc = _delta_map(s_bc_lines, base_bc_lines)
            s_f_hits = {k for k in df if k in oracle_f_set}
            s_bc_hits = _hit_bytecode_opcodes(bc_cases, dbc)

            agg_f_hits |= s_f_hits
            agg_bc_hits |= s_bc_hits
            for k in s_f_hits:
                agg_f_delta_calls[k] = agg_f_delta_calls.get(k, 0) + int(df[k])
            for h in KEY_INTERNAL_HELPERS:
                if df.get(h, 0) > 0:
                    agg_helper_deltas[h] += int(df[h])

            passing_scenarios.append(
                {
                    "scenario": scen.stem,
                    "file": rel_scen,
                    "wall_ms": wall_ms,
                    "profraw_count": len(s_raws),
                    "delta_c_primitives_hit": len(s_f_hits),
                    "delta_bytecode_opcodes_hit": len(s_bc_hits),
                }
            )

        # 3. Single aggregate merge sanity check (fast llvm-profdata merge -sparse)
        merged_all_ok = False
        if all_passing_raws:
            merged_profdata = td_path / "merged_all.profdata"
            _merge_profraws(all_passing_raws, merged_profdata)
            merged_all_ok = merged_profdata.exists() and merged_profdata.stat().st_size > 0

        # 4. Ingest non-batch .profraw files saved under e2e_xray_out/cov_profraw/
        nb_f_hits, nb_bc_hits, nb_profraw_count, nb_group_hits = _collect_nonbatch_profraws(
            cov_bin, base_funcs, base_bc_lines, bc_cases, oracle_f_set, td_path
        )

    combined_f_hits = agg_f_hits | nb_f_hits
    combined_bc_hits = agg_bc_hits | nb_bc_hits
    zero_hit_f = sorted(oracle_f_set - combined_f_hits)
    zero_hit_instrumented_f = sorted(cov_f_set - combined_f_hits)

    # 5. Module ownership breakdown (if docs/arch/isotope/module_ownership_map.yaml exists)
    mod_cov: dict[str, Any] = {}
    if f_to_mod:
        buckets: dict[str, dict[str, list[str]]] = {}
        for fn in sorted(oracle_f_set):
            mname = f_to_mod.get(fn, "UNMAPPED")
            entry = buckets.setdefault(mname, {"hit": [], "zero_hit": [], "uninstrumented": []})
            if fn in combined_f_hits:
                entry["hit"].append(fn)
            else:
                entry["zero_hit"].append(fn)
            if fn not in cov_f_set:
                entry["uninstrumented"].append(fn)
        ordered = [m for m in mod_names if m in buckets] + sorted(m for m in buckets if m not in mod_names)
        for mname in ordered:
            b = buckets[mname]
            tot = len(b["hit"]) + len(b["zero_hit"])
            mod_cov[mname] = {
                "total_c_primitives": tot,
                "hit_c_primitives": len(b["hit"]),
                "zero_hit_c_primitives": len(b["zero_hit"]),
                "uninstrumented_in_cov_bin": len(b["uninstrumented"]),
                "hit_pct": round(100.0 * len(b["hit"]) / max(1, tot), 2),
                "zero_hit_list": b["zero_hit"],
            }

    # 6. M4 Doom package funnel + validated traces
    traces = _load_validated_traces()
    live_m4 = None
    if args.run_m4_live:
        audit = yaml.safe_load(DOOM_AUDIT_YAML.read_text(errors="replace")) if DOOM_AUDIT_YAML.exists() else {}
        working_pkgs = [p for p in (audit.get("packages") or []) if p.get("status") == "OK"]
        passing_paths = [REPO_ROOT / r["file"] for r in passing_scenarios]
        live_m4 = _run_live_m4_probe(cov_bin, working_pkgs, passing_paths, timeout=args.timeout)
    doom_stats = _analyze_doom_packages(traces, live_m4=live_m4)

    # 7. Non-batch contours & META-01..05 tracking
    nb_contours = _check_nonbatch_contours()
    raw_dc = nb_contours.pop("_raw_dc", {})
    nb_contours.pop("_raw_neg", None)
    meta_bs = _check_meta_blind_spots(traces, raw_dc)

    atlas_meta: dict[str, Any] = {}
    if ATLAS_JSON.exists():
        try:
            atlas_meta = (json.loads(ATLAS_JSON.read_text(errors="replace"))).get("corpus_coverage") or {}
        except json.JSONDecodeError:
            atlas_meta = {}

    total_wall_s = round(time.monotonic() - t0, 2)
    report: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "engine": "P2-LLVM-Cov+M4",
        "wall_seconds": total_wall_s,
        "binaries": {
            "oracle_bin": str(oracle_bin.relative_to(REPO_ROOT)) if REPO_ROOT in oracle_bin.parents else str(oracle_bin),
            "cov_bin": str(cov_bin.relative_to(REPO_ROOT)) if REPO_ROOT in cov_bin.parents else str(cov_bin),
            "oracle_s_subr_count": len(oracle_s_to_f),
            "oracle_watchers": oracle_watchers,
            "cov_bin_s_subr_count": len(cov_s_to_f),
            "cov_bin_watchers": cov_watchers,
            "uninstrumented_in_cov_bin_count": len(uninstrumented_f),
            "uninstrumented_in_cov_bin": uninstrumented_f,
        },
        "c_primitive_coverage": {
            "oracle_denominator": len(oracle_f_set),
            "cov_bin_instrumented_denominator": len(cov_f_set),
            "baseline_startup_f_hits_subtracted": len(startup_f_hits),
            "baseline_wall_ms": base_ms,
            "batch_scenarios_hit_count": len(agg_f_hits),
            "nonbatch_profraw_files": nb_profraw_count,
            "nonbatch_profraw_group_hits": nb_group_hits,
            "nonbatch_extra_hit_count": len(nb_f_hits - agg_f_hits),
            "total_hit_count": len(combined_f_hits),
            "total_hit_pct_of_oracle": round(100.0 * len(combined_f_hits) / max(1, len(oracle_f_set)), 2),
            "total_hit_pct_of_instrumented": round(100.0 * len(combined_f_hits) / max(1, len(cov_f_set)), 2),
            "zero_hit_oracle_count": len(zero_hit_f),
            "zero_hit_instrumented_count": len(zero_hit_instrumented_f),
            "merged_all_profdata_ok": merged_all_ok,
            "hit_primitives": sorted(combined_f_hits),
            "zero_hit_primitives": zero_hit_f,
            "top_25_by_delta_calls": [
                {"c_func": k, "delta_calls": v}
                for k, v in sorted(agg_f_delta_calls.items(), key=lambda kv: -kv[1])[:25]
            ],
        },
        "bytecode_opcode_coverage": {
            "total_case_opcodes": len(bc_cases),
            "hit_count": len(combined_bc_hits),
            "hit_pct": round(100.0 * len(combined_bc_hits) / max(1, len(bc_cases)), 2),
            "hit_opcodes": sorted(combined_bc_hits),
            "zero_hit_opcodes": sorted(set(bc_cases.keys()) - combined_bc_hits),
        },
        "internal_helper_coverage": {
            h: {
                "baseline_count": int(base_funcs.get(h, 0)),
                "scenario_delta_calls": int(agg_helper_deltas.get(h, 0)),
                "hit": bool(agg_helper_deltas.get(h, 0) > 0),
            }
            for h in KEY_INTERNAL_HELPERS
        },
        "module_coverage": {
            "ownership_map_present": OWNERSHIP_MAP_YAML.exists(),
            "ownership_map_path": str(OWNERSHIP_MAP_YAML.relative_to(REPO_ROOT)),
            "mapped_f_symbols": len(f_to_mod),
            "modules": mod_cov,
        },
        "doom_packages": doom_stats,
        "non_batch_contours": nb_contours,
        "meta_blind_spots": meta_bs,
        "scenarios_summary": {
            "total_discovered": len(scenarios),
            "passing_count": len(passing_scenarios),
            "failing_count": len(failing_scenarios),
            "atlas_validated_scenarios": int(atlas_meta.get("validated_e2e_scenarios") or len(traces)),
            "passing": passing_scenarios,
            "failing": failing_scenarios,
        },
    }

    out_yaml.parent.mkdir(parents=True, exist_ok=True)
    out_yaml.write_text(yaml.safe_dump(report, sort_keys=False, allow_unicode=False))
    print(
        f"COVERAGE_GAPS_WRITTEN out={out_yaml} wall_s={total_wall_s} "
        f"c_prims={len(combined_f_hits)}/{len(oracle_f_set)} ({len(cov_f_set)} instrumented) "
        f"base_subtracted={len(startup_f_hits)} "
        f"bc_ops={len(combined_bc_hits)}/{len(bc_cases)} "
        f"doom={doom_stats['covered_count']}/{doom_stats['working_total']} ({doom_stats['coverage_pct']}%) "
        f"doom_t23={doom_stats['tier_2_3_exercised_count']}/{doom_stats['working_total']} ({doom_stats['tier_2_3_exercised_pct']}%) "
        f"nonbatch={nb_contours['passing']}/4 "
        f"scenarios={len(passing_scenarios)}/{len(scenarios)} passing"
    )
    return 0


def _verify_schema(path: Path) -> int:
    if not path.exists():
        print(f"SCHEMA_FAIL: missing file {path}", file=sys.stderr)
        return 1
    data = yaml.safe_load(path.read_text(errors="replace"))
    if not isinstance(data, dict):
        print("SCHEMA_FAIL: top-level YAML is not a dict", file=sys.stderr)
        return 1
    missing = [k for k in REQUIRED_TOP_KEYS if k not in data]
    if missing:
        print(f"SCHEMA_FAIL: missing keys {missing}", file=sys.stderr)
        return 1
    cp = data["c_primitive_coverage"]
    if not isinstance(cp, dict) or int(cp.get("oracle_denominator") or 0) <= 0:
        print("SCHEMA_FAIL: c_primitive_coverage.oracle_denominator must be > 0", file=sys.stderr)
        return 1
    if int(cp.get("baseline_startup_f_hits_subtracted") or 0) <= 0:
        print("SCHEMA_FAIL: baseline_startup_f_hits_subtracted must be > 0", file=sys.stderr)
        return 1
    bc = data["bytecode_opcode_coverage"]
    if not isinstance(bc, dict) or int(bc.get("total_case_opcodes") or 0) <= 0:
        print("SCHEMA_FAIL: bytecode_opcode_coverage.total_case_opcodes must be > 0", file=sys.stderr)
        return 1
    dp = data["doom_packages"]
    if not isinstance(dp, dict) or int(dp.get("working_total") or 0) <= 0:
        print("SCHEMA_FAIL: doom_packages.working_total must be > 0", file=sys.stderr)
        return 1
    nb = data["non_batch_contours"]
    if not isinstance(nb, dict) or int(nb.get("required") or 0) != 4:
        print("SCHEMA_FAIL: non_batch_contours.required must equal 4", file=sys.stderr)
        return 1
    print(
        f"SCHEMA_OK c_prims={cp['total_hit_count']}/{cp['oracle_denominator']} "
        f"bc_ops={bc['hit_count']}/{bc['total_case_opcodes']} "
        f"doom={dp['covered_count']}/{dp['working_total']} ({dp['coverage_pct']}%) "
        f"nonbatch={nb['passing']}/{nb['required']}"
    )
    return 0


def _check_assertions(path: Path, doom_min: float | None, nonbatch_min: int | None) -> int:
    if not path.exists():
        print(f"ASSERT_FAIL: missing file {path}", file=sys.stderr)
        return 1
    data = yaml.safe_load(path.read_text(errors="replace")) or {}
    failed = False
    if doom_min is not None:
        dp = data.get("doom_packages") or {}
        pct = float(dp.get("coverage_pct") or 0.0)
        t23 = float(dp.get("tier_2_3_exercised_pct") or 0.0)
        if pct < doom_min:
            print(f"ASSERT_FAIL: doom coverage_pct={pct:.2f}% < required {doom_min:.2f}% (tier_2_3={t23:.2f}%)", file=sys.stderr)
            failed = True
        else:
            print(f"ASSERT_OK: doom coverage_pct={pct:.2f}% >= {doom_min:.2f}% (tier_2_3={t23:.2f}%)")
    if nonbatch_min is not None:
        nb = data.get("non_batch_contours") or {}
        passing = int(nb.get("passing") or 0)
        if passing < nonbatch_min:
            print(f"ASSERT_FAIL: non_batch_contours passing={passing} < required {nonbatch_min}", file=sys.stderr)
            failed = True
        else:
            print(f"ASSERT_OK: non_batch_contours passing={passing} >= {nonbatch_min}")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="P2-LLVM-Cov + M4 multi-axis blind-spot analyzer")
    ap.add_argument("--cov-bin", default=str(COV_BIN))
    ap.add_argument("--oracle-bin", default=str(ORACLE_BIN))
    ap.add_argument("--out", default=str(DEFAULT_OUT_YAML))
    ap.add_argument("--timeout", type=int, default=45)
    ap.add_argument("--run", action="store_true", help="Run full sequential P2-LLVM-Cov + M4 + contour analysis")
    ap.add_argument("--run-m4-live", action="store_true", help="Also run live package_funnel.el hook pass for exact M4 Tier 2/3 counts")
    ap.add_argument("--self-check-baseline", action="store_true", help="Run empty -Q --batch twice and verify 0 delta F* hits")
    ap.add_argument("--verify-schema", action="store_true", help="Validate coverage_gaps.yaml schema and denominators")
    ap.add_argument("--assert-doom-min", type=float, default=None, help="Assert working Doom coverage pct >= value")
    ap.add_argument("--assert-nonbatch", type=int, default=None, help="Assert non_batch_contours passing >= value")
    args = ap.parse_args()

    out_path = Path(args.out)
    ran_any = False
    if args.self_check_baseline:
        ran_any = True
        rc = _run_self_check_baseline(Path(args.cov_bin), Path(args.oracle_bin), args.timeout)
        if rc != 0:
            return rc
    if args.run:
        ran_any = True
        rc = run_analysis(args)
        if rc != 0:
            return rc
    if args.verify_schema:
        ran_any = True
        rc = _verify_schema(out_path)
        if rc != 0:
            return rc
    if args.assert_doom_min is not None or args.assert_nonbatch is not None:
        ran_any = True
        rc = _check_assertions(out_path, args.assert_doom_min, args.assert_nonbatch)
        if rc != 0:
            return rc
    if not ran_any:
        ap.print_help()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
