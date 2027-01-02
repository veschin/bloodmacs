#!/usr/bin/env python3
"""Extract real, disjoint Open and Hidden Holdout E2E fixtures for Isotope bake-offs.

All modules are discovered dynamically from docs/arch/isotope/module_ownership_map.yaml
(zero hardcoded module lists). Sources are validated real GNU Emacs 32.0.50 traces:
  - e2e_xray_out/*/xray_gnu_emacs_32.yaml (with validation.yaml verdict: PASS)
  - e2e_xray_out/xray_gnu_emacs_32.yaml (if present in GLOBAL_ARCHITECTURE_ATLAS.json)
  - e2e_xray_out/nonbatch_pty_suite.json
  - e2e_xray_out/nonbatch_daemon_cabi_suite.json
  - e2e_xray_out/nonbatch_negative_suite.json

Anti-leakage invariant (strictly enforced by --verify-all-modules):
  For every module, Open and Holdout have zero shared filenames, zero shared
  source_ids, zero shared content_sha256 digests, and zero shared file_sha256 digests.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

SCHEMA_VERSION = 1
MIN_OPEN_FIXTURES = 3
MIN_HOLDOUT_FIXTURES = 2
PGTK_BLOCKED_TAG = "ORACLE_BLOCKED_NEEDS_PGTK_32_0_50"
LIVE_HEADLESS_TAG = "LIVE_HEADLESS"
PARTITION_ALGO = "sha256(module_id::source_id)+stratified_source_type_60_40"

# Source-file stem rules map observed invariants, contract keys, and non-batch
# probes to GNU Emacs C source stems (without directory or .c suffix). Stems are
# resolved dynamically via module_ownership_map.yaml's `source_files` field so
# zero module IDs are hardcoded anywhere in this script.
INVARIANT_STEM_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    # FFI / dynamic modules
    (("module_load", "module-load", "dynlib", "cabi", "emacs_module"), ("emacs-module", "dynlib")),
    # Native codecs & built-in data libraries
    (("sqlite",), ("sqlite",)),
    (("zlib", "gzip", "deflate", "decompress"), ("decompress",)),
    (("libxml", "xml_", "svg_xml", "dom_xml"), ("xml",)),
    (("json_", "jsonrpc", "single_line_3mib_json"), ("json",)),
    (("gnutls", "tls", "crypto", "websocket"), ("gnutls",)),
    (("lcms",), ("lcms",)),
    (("treesit", "tree_sitter"), ("treesit",)),
    (("dbus",), ("dbusbind",)),
    (("image",), ("image",)),
    # Coding / Mule / Unicode / Bidi / Char-tables / Casefiddle
    (("bidi",), ("bidi",)),
    (("coding", "raw_byte", "utf16", "base64", "non_utf8"), ("coding",)),
    (("unicode", "composition", "char_fold"), ("character", "composite")),
    (("char_table",), ("chartab",)),
    (("category_table",), ("category",)),
    (("case_region", "case_fold", "upcase", "downcase", "capitalize"), ("casefiddle", "casetab")),
    # Display core (windows, frames, redisplay, TTY termcap/terminfo)
    (("window_", "window_swap", "window_delete", "window_parameters", "split_window"), ("window",)),
    (("make_frame", "delete_frame", "frame_list", "frame_parameters", "frame_live", "child_frame", "posframe", "selected_frame", "frame-"), ("frame",)),
    (("tabulated_list", "modeline", "mode_line", "redisplay", "ui_modes_toggled"), ("xdisp", "dispnew")),
    (("xterm", "truecolor", "carriage_motion", "tty_default_colors"), ("termcap", "terminfo", "dispnew")),
    # Faces, fonts, colors, fringes (GUI_PGTK_Fonts headless subset)
    (("face", "theme", "color", "font_lock", "fringe", "org_modern_styling", "diredfl", "solaire", "ansi_color"), ("xfaces", "font", "fringe")),
    # Runtime event loop: threads, timers, processes, file watches
    (("thread", "mutex", "condvar"), ("thread",)),
    (("timer",), ("atimer",)),
    (("subprocess", "call_process", "sigkill", "daemon", "async_subprocess", "diff_subprocess", "pipe_"), ("process", "callproc")),
    (("inotify", "file_watch"), ("inotify",)),
    # Interactive command loop, keymaps, macros, minibuffer, undo
    (("keymap", "key_binding", "which_key", "whichkey", "evil_", "transient", "hydra"), ("keymap", "keyboard")),
    (("minibuf", "recursive_edit", "inhibit_quit", "quit_"), ("minibuf", "keyboard")),
    (("kbd_macro", "execute_kbd_macro", "start_kbd_macro"), ("macros",)),
    (("completion", "vertico", "corfu", "company", "capf", "consult", "embark"), ("minibuf", "keymap")),
    # Observability, pdumper, native-comp, byte-compile, profiler, doc, hooks
    (("elc_", "eln", "comp_", "byte_compile", "corrupt_truncated_elc"), ("comp", "pdumper")),
    (("profiler", "elp_"), ("profiler",)),
    (("hook",), ("emacs",)),
    # Core values, GC, bignum, bool-vector, hash tables
    (("weak_key", "weak_value", "gc_introspection", "gc_runs"), ("alloc",)),
    (("bignum", "arbitrary_precision"), ("bignum",)),
    (("bool_vector",), ("alloc", "data")),
    (("hash_table",), ("fns",)),
    # Text properties & overlays
    (("overlay",), ("itree", "textprop")),
    (("text_propert", "text-propert"), ("textprop", "intervals")),
    # Buffer text, markers, narrowing, undo
    (("narrow",), ("buffer",)),
    (("marker",), ("marker",)),
    (("undo", "vundo"), ("undo",)),
    # Search & syntax
    (("regex",), ("regex-emacs", "search")),
    (("syntax", "ppss", "indent"), ("syntax", "indent")),
    # VFS / files / dired
    (("disk_io", "readonly_fs", "file_name_handler", "vfs_", "dired"), ("fileio", "dired")),
    # Elisp VM / eval / bytecode
    (("bytecode", "closure", "unwind_protect", "condition_case", "specpdl", "nesting", "cl_loop", "dynamic"), ("bytecode", "eval")),
)

# Individual C-ABI v32 contract probes extracted from the compiled
# isotope_abi_probe.so contour inside nonbatch_daemon_cabi_suite.json.
# Each entry maps to a distinct exported C function in isotope_abi_probe.c.
CABI_SUBPROBES: tuple[dict[str, Any], ...] = (
    {
        "sub_id": "cabi_v32_version",
        "probe_function": "Fisotope_abi_version",
        "contract_keys": ("feature_loaded", "abi_version"),
        "source_stems": ("emacs-module", "dynlib"),
    },
    {
        "sub_id": "cabi_v32_string_copy",
        "probe_function": "Fisotope_abi_str_upper",
        "contract_keys": ("str_upper_hello", "str_upper_empty", "signal_str_wrong_type"),
        "source_stems": ("emacs-module", "coding"),
    },
    {
        "sub_id": "cabi_v32_vec_sum_scale",
        "probe_function": "Fisotope_abi_vec_sum_and_scale",
        "contract_keys": ("vec_sum_original", "vec_scaled", "signal_vec_wrong_type"),
        "source_stems": ("emacs-module", "data"),
    },
    {
        "sub_id": "cabi_v32_user_ptr_finalizer",
        "probe_function": "Fisotope_abi_user_ptr_create+Fisotope_abi_finalizer_count",
        "contract_keys": ("user_ptr_valid", "finalizer_before", "finalizer_after", "finalizer_delta"),
        "source_stems": ("emacs-module", "alloc"),
    },
    {
        "sub_id": "cabi_v32_signal_error_pipe",
        "probe_function": "Fisotope_abi_signal_error+Fisotope_abi_open_channel",
        "contract_keys": ("signal_error", "pipe_bytes_written", "pipe_output"),
        "source_stems": ("emacs-module", "process"),
    },
    {
        "sub_id": "cabi_threads_coop",
        "probe_function": "make-thread+make-mutex+make-condition-variable",
        "contract_keys": ("thread_turn_final", "thread_counter", "thread_order", "thread_join_results"),
        "source_stems": ("thread",),
    },
)

NONBATCH_PTY_STEMS: dict[str, tuple[str, ...]] = {
    "pty_01_file_isearch_split_cg": ("window", "xdisp", "dispnew", "search", "keyboard", "keymap", "minibuf", "fileio", "buffer"),
    "pty_02_kbd_macro_macros_c": ("macros", "keyboard", "keymap", "xdisp", "dispnew", "buffer"),
    "pty_03_minibuf_mx_recursive_edit_undo": ("minibuf", "keyboard", "keymap", "undo", "casefiddle", "xdisp", "dispnew", "buffer"),
    "pty_04_evil_modal_editing": ("keymap", "keyboard", "undo", "xdisp", "dispnew", "buffer", "xfaces"),
}

NONBATCH_NEGATIVE_STEMS: dict[str, tuple[str, ...]] = {
    "neg_01_readonly_fs_eacces": ("fileio", "eval"),
    "neg_02_raw_non_utf8_bytes": ("coding", "character", "regex-emacs", "buffer"),
    "neg_03_sigkill_subprocess_sentinel": ("process", "callproc", "eval"),
    "neg_04_recursion_specpdl_overflow": ("eval", "bytecode", "alloc"),
    "neg_05_corrupt_truncated_elc": ("lread", "bytecode", "pdumper", "fileio"),
    "neg_06_narrow_markers_reentrant_hooks": ("buffer", "marker", "emacs", "eval"),
    "neg_07_file_name_handler_and_quit": ("fileio", "keyboard", "minibuf", "eval"),
}

NONBATCH_DAEMON_STEMS: tuple[str, ...] = ("process", "atimer", "emacs", "pdumper", "eval")
NONBATCH_ELC_ELN_STEMS: tuple[str, ...] = ("comp", "bytecode", "eval", "lread", "regex-emacs", "buffer", "fns")


@dataclass
class ModuleRegistry:
    modules: list[dict[str, Any]]
    modules_by_id: dict[str, dict[str, Any]]
    primitive_to_module: dict[str, str]
    stem_to_modules: dict[str, set[str]]
    hook_owner_module: str | None
    pgtk_total_absent_defuns: int
    oracle_binary: str
    oracle_build_profile: str
    summary: dict[str, Any]


@dataclass
class SourceRecord:
    source_type: str  # batch_xray | pty | daemon_cabi | negative
    source_id: str
    source_file: str
    oracle_wall_ms: float | None
    oracle_peak_rss_mb: float | None
    oracle_syscalls: dict[str, Any]
    os_rusage: dict[str, Any]
    deterministic: bool
    steps: list[dict[str, Any]]
    parent_suite: str | None = None
    parent_contour: str | None = None
    probe_function: str | None = None
    match_reasons_by_module: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize_filename_token(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._-")
    return cleaned or "fixture"


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_module_registry(repo_root: Path) -> ModuleRegistry:
    map_path = repo_root / "docs" / "arch" / "isotope" / "module_ownership_map.yaml"
    if not map_path.exists():
        raise FileNotFoundError(f"Missing module ownership map: {map_path}")
    raw = load_yaml(map_path)
    modules = list(raw.get("modules") or [])
    if not modules:
        raise ValueError(f"No modules found in {map_path}")

    modules_by_id: dict[str, dict[str, Any]] = {}
    stem_to_modules: dict[str, set[str]] = defaultdict(set)
    for mod in modules:
        mid = mod["id"]
        modules_by_id[mid] = mod
        for sf in mod.get("source_files") or []:
            stem = Path(sf).stem
            stem_to_modules[stem].add(mid)

    primitive_to_module: dict[str, str] = {}
    for key, mid in (raw.get("primitive_to_module") or {}).items():
        if mid in modules_by_id:
            primitive_to_module[str(key)] = str(mid)

    # Also ensure every defun's lisp_name/c_func/subr_sym resolves cleanly.
    for mod in modules:
        mid = mod["id"]
        for d in mod.get("defuns") or []:
            for fld in ("lisp_name", "c_func", "subr_sym"):
                val = d.get(fld)
                if val:
                    primitive_to_module.setdefault(str(val), mid)

    hook_owner = (
        ((raw.get("reconciliation_notes") or {}).get("hook_registry_contract") or {}).get("owner_module")
    )
    if hook_owner not in modules_by_id:
        hook_owner = None

    absent = raw.get("absent_without_x_classification") or {}
    pgtk_total = int((absent.get("pgtk_gui_pending") or {}).get("count") or 0)

    return ModuleRegistry(
        modules=modules,
        modules_by_id=modules_by_id,
        primitive_to_module=primitive_to_module,
        stem_to_modules=dict(stem_to_modules),
        hook_owner_module=hook_owner,
        pgtk_total_absent_defuns=pgtk_total,
        oracle_binary=str(raw.get("oracle_binary") or "artifacts/oracle/install/bin/emacs"),
        oracle_build_profile=str(raw.get("oracle_build_profile") or "GNU Emacs 32.0.50 --without-x"),
        summary=dict(raw.get("summary") or {}),
    )


def add_stems(rec: SourceRecord, registry: ModuleRegistry, stems: tuple[str, ...], reason: str) -> None:
    for stem in stems:
        if stem == "emacs" and registry.hook_owner_module and "hook" in reason.lower():
            rec.match_reasons_by_module[registry.hook_owner_module].add(reason)
        for mid in registry.stem_to_modules.get(stem, ()):
            rec.match_reasons_by_module[mid].add(reason)


def extract_batch_step(step: dict[str, Any]) -> dict[str, Any]:
    return {
        "step_id": step.get("step_id"),
        "mode": step.get("mode"),
        "contract": step.get("contract") or {},
        "data_shape": step.get("data_shape") or {},
        "invariants": step.get("invariants") or {},
        "operations": step.get("operations") or {},
        "cost": step.get("cost") or {},
        "allocations": step.get("allocations") or {},
    }


def match_batch_record(rec: SourceRecord, raw_trace: dict[str, Any], registry: ModuleRegistry) -> None:
    ptm = registry.primitive_to_module

    # 1. Exact operation hits and call-tree hits mapped via primitive_to_module.
    op_names: set[str] = set()
    active_invariants: set[str] = set()
    non_empty_faces = False
    gc_runs_total = 0

    for step in raw_trace.get("steps") or []:
        ops = (step.get("operations") or {}).get("counts") or {}
        for op_name in ops:
            op_names.add(str(op_name))
            lisp_name = str(op_name).replace("_", "-")
            mid = ptm.get(lisp_name) or ptm.get(str(op_name))
            if mid:
                rec.match_reasons_by_module[mid].add(f"op:{lisp_name}")

        for kind in ("cpu", "memory"):
            ct = (step.get("call_trees") or {}).get(kind) or {}
            for chain in ct.get("top_call_chains") or []:
                for tok in str(chain.get("path") or "").split(" -> "):
                    tok = tok.strip()
                    if not tok:
                        continue
                    mid = ptm.get(tok)
                    if mid:
                        rec.match_reasons_by_module[mid].add(f"call_tree:{tok}")

        invs = step.get("invariants") or {}
        for inv_k, inv_v in invs.items():
            if inv_v:
                active_invariants.add(str(inv_k))

        contract = step.get("contract") or {}
        vfs = contract.get("visible_faces_sample")
        if isinstance(vfs, list) and len(vfs) > 0:
            non_empty_faces = True

        cost = step.get("cost") or {}
        gc_runs_total += int(cost.get("gc_runs") or 0)

    # 2. Active invariants mapped to source stems -> owning modules.
    for inv_k in sorted(active_invariants):
        inv_low = inv_k.lower()
        for keywords, stems in INVARIANT_STEM_RULES:
            if any(kw in inv_low for kw in keywords):
                add_stems(rec, registry, stems, f"invariant:{inv_k}")

    # 3. Real non-empty visible_faces_sample exercises headless face attributes.
    if non_empty_faces:
        add_stems(rec, registry, ("xfaces",), "contract:visible_faces_sample")

    # 4. Real GC runs in step costs exercise Core Values / GC allocator.
    if gc_runs_total > 0:
        add_stems(rec, registry, ("alloc",), f"cost:gc_runs={gc_runs_total}")

    # 5. Scenario ID & package dependency graph feature names for codec/UI coverage.
    pdg_keys = [str(k).lower() for k in (raw_trace.get("package_dependency_graph") or {}).keys()]
    context_tokens = [rec.source_id.lower()] + pdg_keys
    for tok in context_tokens:
        if any(p in tok for p in ("doom-themes", "doom-modeline", "htmlize", "diredfl", "hl-todo")):
            add_stems(rec, registry, ("xfaces", "font"), f"package:{tok}")
        if any(p in tok for p in ("doom-modeline", "ace-window", "persp-mode", "tabulated-list", "writeroom")):
            add_stems(rec, registry, ("window", "frame", "xdisp"), f"package:{tok}")
        if "treesit" in tok:
            add_stems(rec, registry, ("treesit",), f"package:{tok}")
        if "sqlite" in tok or "emacsql" in tok:
            add_stems(rec, registry, ("sqlite",), f"package:{tok}")
        if "zlib" in tok or "deflate" in tok:
            add_stems(rec, registry, ("decompress",), f"package:{tok}")
        if "libxml" in tok or tok in ("shr", "dom", "xml"):
            add_stems(rec, registry, ("xml",), f"package:{tok}")
        if "gnutls" in tok:
            add_stems(rec, registry, ("gnutls",), f"package:{tok}")
        if "json" in tok:
            add_stems(rec, registry, ("json",), f"package:{tok}")
        if tok == "elp" or "bytecomp" in tok:
            add_stems(rec, registry, ("profiler", "comp"), f"package:{tok}")

    # 6. Guarantee hook-registry owner receives hook-firing traces explicitly.
    if registry.hook_owner_module and any("hook" in k.lower() for k in active_invariants):
        rec.match_reasons_by_module[registry.hook_owner_module].add("hook_registry:active_invariant")


def collect_batch_records(repo_root: Path, registry: ModuleRegistry) -> list[SourceRecord]:
    xray_root = repo_root / "e2e_xray_out"
    atlas_path = xray_root / "GLOBAL_ARCHITECTURE_ATLAS.json"
    atlas_ids: set[str] = set()
    if atlas_path.exists():
        atlas = load_json(atlas_path)
        atlas_ids = {str(s.get("scenario_id")) for s in atlas.get("scenarios") or [] if s.get("scenario_id")}

    records: list[SourceRecord] = []

    # Subdirectory validated traces (validation.yaml verdict: PASS).
    for xray_file in sorted(xray_root.glob("*/xray_gnu_emacs_32.yaml")):
        scen_dir = xray_file.parent
        val_file = scen_dir / "validation.yaml"
        if not val_file.exists():
            continue
        val = load_yaml(val_file) or {}
        if val.get("verdict") != "PASS":
            continue
        raw = load_yaml(xray_file) or {}
        if int(raw.get("exit_code", 1)) != 0:
            continue
        steps_raw = raw.get("steps") or []
        if not steps_raw:
            continue
        os_rusage = dict(raw.get("os_rusage") or {})
        rec = SourceRecord(
            source_type="batch_xray",
            source_id=scen_dir.name,
            source_file=str(xray_file.relative_to(repo_root)),
            oracle_wall_ms=round(float(raw.get("total_wall_ms") or 0.0), 3),
            oracle_peak_rss_mb=round(float(os_rusage.get("peak_rss_mb") or 0.0), 3) if "peak_rss_mb" in os_rusage else None,
            oracle_syscalls=dict(raw.get("os_syscalls") or {}),
            os_rusage=os_rusage,
            deterministic=bool(raw.get("deterministic_3x", True)),
            steps=[extract_batch_step(s) for s in steps_raw],
        )
        match_batch_record(rec, raw, registry)
        records.append(rec)

    # Root magit trace (validated inside GLOBAL_ARCHITECTURE_ATLAS.json).
    root_xray = xray_root / "xray_gnu_emacs_32.yaml"
    if root_xray.exists() and "e2e_magit_dev_session" in atlas_ids:
        raw = load_yaml(root_xray) or {}
        if int(raw.get("exit_code", 1)) == 0 and (raw.get("steps") or []):
            os_rusage = dict(raw.get("os_rusage") or {})
            rec = SourceRecord(
                source_type="batch_xray",
                source_id="e2e_magit_dev_session",
                source_file=str(root_xray.relative_to(repo_root)),
                oracle_wall_ms=round(float(raw.get("total_wall_ms") or 0.0), 3),
                oracle_peak_rss_mb=round(float(os_rusage.get("peak_rss_mb") or 0.0), 3) if "peak_rss_mb" in os_rusage else None,
                oracle_syscalls=dict(raw.get("os_syscalls") or {}),
                os_rusage=os_rusage,
                deterministic=bool(raw.get("deterministic_3x", True)),
                steps=[extract_batch_step(s) for s in raw.get("steps") or []],
            )
            match_batch_record(rec, raw, registry)
            records.append(rec)

    return records


def collect_pty_records(repo_root: Path, registry: ModuleRegistry) -> list[SourceRecord]:
    pty_path = repo_root / "e2e_xray_out" / "nonbatch_pty_suite.json"
    if not pty_path.exists():
        return []
    suite = load_json(pty_path)
    records: list[SourceRecord] = []
    rel = str(pty_path.relative_to(repo_root))
    term = dict(suite.get("terminal") or {})
    for flow in suite.get("flows") or []:
        if not flow.get("passed"):
            continue
        fid = str(flow["id"])
        step = {
            "step_id": fid,
            "mode": "pty_interactive",
            "contract": {
                "description": flow.get("description"),
                "terminal": term,
                "screen_digest": flow.get("screen_digest"),
                "cursor": flow.get("cursor"),
                "sgr_seen": flow.get("sgr_seen"),
                "raw_bytes": flow.get("raw_bytes"),
                "checks": flow.get("checks") or {},
                "non_empty_lines": flow.get("non_empty_lines") or [],
                "clean_exit_rc": flow.get("clean_exit_rc"),
            },
            "data_shape": {
                "terminal_cols": term.get("cols"),
                "terminal_rows": term.get("rows"),
                "raw_bytes": flow.get("raw_bytes"),
                "non_empty_line_count": len(flow.get("non_empty_lines") or []),
            },
            "invariants": {k: bool(v) for k, v in (flow.get("checks") or {}).items()},
            "operations": {
                "terminal_sgr_seen": bool(flow.get("sgr_seen")),
                "cov_run_screen_match": (flow.get("cov_run") or {}).get("screen_match"),
            },
            "cost": {
                "wall_ms": flow.get("wall_ms"),
                "run2_wall_ms": flow.get("run2_wall_ms"),
            },
            "allocations": {},
        }
        rec = SourceRecord(
            source_type="pty",
            source_id=fid,
            source_file=rel,
            oracle_wall_ms=round(float(flow.get("wall_ms") or 0.0), 3),
            oracle_peak_rss_mb=None,
            oracle_syscalls={},
            os_rusage={},
            deterministic=bool(flow.get("deterministic", False)),
            steps=[step],
            parent_suite="nonbatch_pty_suite",
            parent_contour="pty",
        )
        stems = NONBATCH_PTY_STEMS.get(fid, ("xdisp", "dispnew", "keyboard", "keymap"))
        add_stems(rec, registry, stems, f"nonbatch_pty:{fid}")
        records.append(rec)
    return records


def collect_daemon_cabi_records(repo_root: Path, registry: ModuleRegistry) -> list[SourceRecord]:
    dc_path = repo_root / "e2e_xray_out" / "nonbatch_daemon_cabi_suite.json"
    if not dc_path.exists():
        return []
    suite = load_json(dc_path)
    contours = suite.get("contours") or {}
    rel = str(dc_path.relative_to(repo_root))
    probe_compile = dict(suite.get("probe_compile") or {})
    records: list[SourceRecord] = []

    # 1. Daemon + emacsclient IPC + timer contour.
    daemon = contours.get("daemon") or {}
    if daemon.get("passed"):
        rec = SourceRecord(
            source_type="daemon_cabi",
            source_id="daemon_emacsclient_ipc",
            source_file=rel,
            oracle_wall_ms=round(float(daemon.get("wall_ms") or 0.0), 3),
            oracle_peak_rss_mb=None,
            oracle_syscalls={},
            os_rusage={},
            deterministic=bool((suite.get("determinism_by_contour") or {}).get("daemon", False)),
            steps=[{
                "step_id": "daemon_emacsclient_ipc",
                "mode": "daemon_ipc",
                "contract": daemon.get("contract") or {},
                "data_shape": {"calls_count": len(daemon.get("calls") or {})},
                "invariants": {
                    "daemon_exit_code_zero": (daemon.get("contract") or {}).get("daemon_exit_code") == 0,
                    "socket_removed": bool((daemon.get("contract") or {}).get("socket_removed")),
                    "forced_kill_false": not bool((daemon.get("contract") or {}).get("forced_kill")),
                },
                "operations": {"calls": daemon.get("calls") or {}},
                "cost": {"wall_ms": daemon.get("wall_ms")},
                "allocations": {},
            }],
            parent_suite="nonbatch_daemon_cabi_suite",
            parent_contour="daemon",
        )
        add_stems(rec, registry, NONBATCH_DAEMON_STEMS, "nonbatch_daemon_cabi:daemon")
        records.append(rec)

    # 2. .el == .elc == .eln native-comp parity contour.
    parity = contours.get("elc_eln_parity") or {}
    if parity.get("passed"):
        rec = SourceRecord(
            source_type="daemon_cabi",
            source_id="elc_eln_parity",
            source_file=rel,
            oracle_wall_ms=round(float(parity.get("wall_ms") or 0.0), 3),
            oracle_peak_rss_mb=None,
            oracle_syscalls={},
            os_rusage={},
            deterministic=bool((suite.get("determinism_by_contour") or {}).get("elc_eln_parity", False)),
            steps=[{
                "step_id": "elc_eln_parity",
                "mode": "elc_eln_parity",
                "contract": parity.get("contract") or {},
                "data_shape": {
                    "modes_present": parity.get("modes_present"),
                    "subsystem_count": len(parity.get("contract") or {}),
                },
                "invariants": {
                    "el_eq_elc": bool(parity.get("el_eq_elc")),
                    "el_eq_eln": bool(parity.get("el_eq_eln")),
                },
                "operations": {"subsystems": sorted((parity.get("contract") or {}).keys())},
                "cost": {"wall_ms": parity.get("wall_ms")},
                "allocations": {},
            }],
            parent_suite="nonbatch_daemon_cabi_suite",
            parent_contour="elc_eln_parity",
        )
        add_stems(rec, registry, NONBATCH_ELC_ELN_STEMS, "nonbatch_daemon_cabi:elc_eln_parity")
        records.append(rec)

    # 3. C-ABI v32 dynamic module & cooperative thread sub-probes.
    # Each sub-probe corresponds to a distinct exported function contract in
    # scripts/e2e_xray/c_abi_probe/isotope_abi_probe.c (disjoint contract keys
    # and disjoint content SHA-256 hashes, with full parent_contour provenance).
    cabi = contours.get("cabi_threads") or {}
    if cabi.get("passed"):
        full_contract = cabi.get("contract") or {}
        det = bool((suite.get("determinism_by_contour") or {}).get("cabi_threads", False))
        parent_wall_ms = round(float(cabi.get("wall_ms") or 0.0), 3)
        for spec in CABI_SUBPROBES:
            sub_id = spec["sub_id"]
            sub_contract = {k: full_contract[k] for k in spec["contract_keys"] if k in full_contract}
            if not sub_contract:
                continue
            rec = SourceRecord(
                source_type="daemon_cabi",
                source_id=sub_id,
                source_file=rel,
                oracle_wall_ms=parent_wall_ms,
                oracle_peak_rss_mb=None,
                oracle_syscalls={},
                os_rusage={},
                deterministic=det,
                steps=[{
                    "step_id": sub_id,
                    "mode": "cabi_v32_probe",
                    "contract": sub_contract,
                    "data_shape": {
                        "probe_so_bytes": probe_compile.get("so_bytes"),
                        "contract_key_count": len(sub_contract),
                        "shared_contour_wall_ms": parent_wall_ms,
                    },
                    "invariants": {
                        "parent_contour_passed": True,
                        "probe_compile_passed": bool(probe_compile.get("passed")),
                        "abi_v32_verified": full_contract.get("abi_version") == 32,
                    },
                    "operations": {
                        "probe_function": spec["probe_function"],
                        "contract_keys": list(sub_contract.keys()),
                    },
                    "cost": {"parent_contour_wall_ms": parent_wall_ms},
                    "allocations": {},
                }],
                parent_suite="nonbatch_daemon_cabi_suite",
                parent_contour="cabi_threads",
                probe_function=spec["probe_function"],
            )
            add_stems(rec, registry, spec["source_stems"], f"nonbatch_cabi:{sub_id}")
            records.append(rec)

    return records


def collect_negative_records(repo_root: Path, registry: ModuleRegistry) -> list[SourceRecord]:
    neg_path = repo_root / "e2e_xray_out" / "nonbatch_negative_suite.json"
    if not neg_path.exists():
        return []
    suite = load_json(neg_path)
    rel = str(neg_path.relative_to(repo_root))
    runs = suite.get("runs") or []
    suite_wall_ms = round(float(runs[0].get("wall_ms") or 0.0), 3) if runs else None
    det = bool(suite.get("deterministic", False))
    records: list[SourceRecord] = []

    for pid, probe in sorted((suite.get("probes") or {}).items()):
        if not probe.get("passed"):
            continue
        contract = dict(probe.get("contract") or {})
        details = dict(probe.get("details") or {})
        rec = SourceRecord(
            source_type="negative",
            source_id=str(pid),
            source_file=rel,
            oracle_wall_ms=suite_wall_ms,
            oracle_peak_rss_mb=None,
            oracle_syscalls={},
            os_rusage={},
            deterministic=det,
            steps=[{
                "step_id": str(pid),
                "mode": "negative_durability",
                "contract": contract,
                "data_shape": {
                    "contract_key_count": len(contract),
                    "details": details,
                    "shared_suite_wall_ms": suite_wall_ms,
                },
                "invariants": {
                    "probe_passed": True,
                    "post_fault_recovered": bool(contract.get("post_fault_recovered")),
                    "non_root_uid": bool(suite.get("non_root_uid")),
                },
                "operations": {"probe_id": str(pid)},
                "cost": {"shared_suite_wall_ms": suite_wall_ms},
                "allocations": {},
            }],
            parent_suite="nonbatch_negative_durability",
            parent_contour="negative",
        )
        stems = NONBATCH_NEGATIVE_STEMS.get(str(pid), ("eval",))
        add_stems(rec, registry, stems, f"nonbatch_negative:{pid}")
        records.append(rec)

    return records


def stratified_split(
    module_id: str,
    records: list[SourceRecord],
    min_open: int = MIN_OPEN_FIXTURES,
    min_holdout: int = MIN_HOLDOUT_FIXTURES,
) -> tuple[list[SourceRecord], list[SourceRecord]]:
    """Deterministically partition a module's records into disjoint Open and Holdout.

    Uses sha256(f"{module_id}::{source_id}") within each source_type bucket so
    both splits stay deterministic, unbiased, and diverse across batch/non-batch.
    """
    unique_by_id: dict[str, SourceRecord] = {}
    for rec in records:
        unique_by_id[rec.source_id] = rec
    deduped = list(unique_by_id.values())

    total = len(deduped)
    if total == 0:
        return [], []
    if total < (min_open + min_holdout):
        # Honest partial split without padding or duplication.
        ordered = sorted(
            deduped,
            key=lambda r: (sha256_bytes(f"{module_id}::{r.source_id}".encode("utf-8")), r.source_id),
        )
        split_at = max(1, (total + 1) // 2) if total > 1 else 1
        return ordered[:split_at], ordered[split_at:]

    by_type: dict[str, list[SourceRecord]] = defaultdict(list)
    for rec in deduped:
        by_type[rec.source_type].append(rec)

    open_recs: list[SourceRecord] = []
    holdout_recs: list[SourceRecord] = []

    for stype in sorted(by_type):
        bucket = sorted(
            by_type[stype],
            key=lambda r: (sha256_bytes(f"{module_id}::{r.source_id}".encode("utf-8")), r.source_id),
        )
        n = len(bucket)
        if n == 1:
            open_recs.append(bucket[0])
        elif n == 2:
            open_recs.append(bucket[0])
            holdout_recs.append(bucket[1])
        else:
            # Target 40% holdout per source_type bucket, at least 1.
            h_count = max(1, int(round(n * 0.4)))
            h_count = min(h_count, n - 1)
            open_recs.extend(bucket[: n - h_count])
            holdout_recs.extend(bucket[n - h_count :])

    # Rebalance deterministically if global min_open / min_holdout constraints need nudging.
    open_recs.sort(key=lambda r: (sha256_bytes(f"{module_id}::rebal::{r.source_id}".encode("utf-8")), r.source_id))
    holdout_recs.sort(key=lambda r: (sha256_bytes(f"{module_id}::rebal::{r.source_id}".encode("utf-8")), r.source_id))

    while len(holdout_recs) < min_holdout and len(open_recs) > min_open:
        holdout_recs.append(open_recs.pop())
    while len(open_recs) < min_open and len(holdout_recs) > min_holdout:
        open_recs.append(holdout_recs.pop())

    open_recs.sort(key=lambda r: (r.source_type, r.source_id))
    holdout_recs.sort(key=lambda r: (r.source_type, r.source_id))
    return open_recs, holdout_recs


def compute_global_split(
    all_records: list[SourceRecord],
    by_module: dict[str, list[SourceRecord]],
    min_open: int = MIN_OPEN_FIXTURES,
    min_holdout: int = MIN_HOLDOUT_FIXTURES,
    lock_path: Path | None = None,
) -> dict[str, str]:
    """Assign each unique source_id ONE global split ('open' or 'holdout') with 0 cross-module overlap.

    Honors append-only e2e_fixtures/global_split_lock.json so previously locked W0 source_ids
    never drift across Open/Holdout splits when new scenarios are appended.
    """
    locked_splits: dict[str, str] = {}
    if lock_path is not None and lock_path.is_file():
        locked_splits = dict(json.loads(lock_path.read_text(encoding="utf-8")).get("locked_splits", {}))

    dedup: dict[str, SourceRecord] = {}
    for rec in all_records:
        dedup.setdefault(rec.source_id, rec)

    by_type: dict[str, list[SourceRecord]] = defaultdict(list)
    for rec in dedup.values():
        if rec.source_id not in locked_splits:
            by_type[rec.source_type].append(rec)

    global_split: dict[str, str] = {sid: sp for sid, sp in locked_splits.items() if sid in dedup}
    for stype in sorted(by_type):
        bucket = sorted(
            by_type[stype],
            key=lambda r: (sha256_bytes(f"GLOBAL::{stype}::{r.source_id}".encode("utf-8")), r.source_id),
        )
        n = len(bucket)
        h_count = max(1, int(round(n * 0.4))) if n >= 2 else 0
        h_count = min(h_count, max(0, n - 1))
        for rec in bucket[: n - h_count]:
            global_split[rec.source_id] = "open"
        for rec in bucket[n - h_count :]:
            global_split[rec.source_id] = "holdout"

    # Deterministically nudge ONLY unlocked source_ids if any module dips below min_open/min_holdout.
    for _ in range(len(dedup) * 2):
        changed = False
        for mid in sorted(by_module):
            recs = list({r.source_id: r for r in by_module[mid]}.values())
            op = [r for r in recs if global_split.get(r.source_id) == "open" and r.source_id not in locked_splits]
            ho = [r for r in recs if global_split.get(r.source_id) == "holdout" and r.source_id not in locked_splits]
            total_op = sum(1 for r in recs if global_split.get(r.source_id) == "open")
            total_ho = sum(1 for r in recs if global_split.get(r.source_id) == "holdout")
            if total_ho < min_holdout and total_op > min_open and op:
                op.sort(key=lambda r: (sha256_bytes(f"NUDGE_H::{r.source_id}".encode("utf-8")), r.source_id))
                for cand in op:
                    safe = True
                    for omid, orecs in by_module.items():
                        osids = {r.source_id for r in orecs}
                        if cand.source_id in osids:
                            cur_op = sum(1 for s in osids if global_split.get(s) == "open")
                            if cur_op - 1 < min_open:
                                safe = False
                                break
                    if safe:
                        global_split[cand.source_id] = "holdout"
                        changed = True
                        break
            elif total_op < min_open and total_ho > min_holdout and ho:
                ho.sort(key=lambda r: (sha256_bytes(f"NUDGE_O::{r.source_id}".encode("utf-8")), r.source_id))
                for cand in ho:
                    safe = True
                    for omid, orecs in by_module.items():
                        osids = {r.source_id for r in orecs}
                        if cand.source_id in osids:
                            cur_ho = sum(1 for s in osids if global_split.get(s) == "holdout")
                            if cur_ho - 1 < min_holdout:
                                safe = False
                                break
                    if safe:
                        global_split[cand.source_id] = "open"
                        changed = True
                        break
        if not changed:
            break
    return global_split


def build_fixture_payload(
    rec: SourceRecord,
    module_meta: dict[str, Any],
    split: str,
    oracle_binary: str,
) -> tuple[str, dict[str, Any]]:
    module_id = str(module_meta["id"])
    oracle_tier = str(module_meta.get("oracle_tier") or "headless_live")
    fixture_id = f"{rec.source_type}__{sanitize_filename_token(rec.source_id)}"

    # Content hash covers only the recorded oracle evidence (independent of split
    # label or fixture filename), preventing cross-split duplicate payloads.
    evidence_core = {
        "source_type": rec.source_type,
        "source_id": rec.source_id,
        "parent_suite": rec.parent_suite,
        "parent_contour": rec.parent_contour,
        "probe_function": rec.probe_function,
        "oracle_wall_ms": rec.oracle_wall_ms,
        "oracle_peak_rss_mb": rec.oracle_peak_rss_mb,
        "steps": rec.steps,
    }
    content_sha256 = sha256_bytes(canonical_json_bytes(evidence_core))

    oracle_status = (
        f"HEADLESS_SUBSET_AND_{PGTK_BLOCKED_TAG}"
        if oracle_tier == "pgtk_gui_pending"
        else LIVE_HEADLESS_TAG
    )

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "fixture_id": fixture_id,
        "module_id": module_id,
        "module_oracle_tier": oracle_tier,
        "oracle_status": oracle_status,
        "split": split,
        "source_type": rec.source_type,
        "source_id": rec.source_id,
        "source_file": rec.source_file,
        "parent_suite": rec.parent_suite,
        "parent_contour": rec.parent_contour,
        "probe_function": rec.probe_function,
        "match_reasons": sorted(rec.match_reasons_by_module.get(module_id, set())),
        "oracle_binary": oracle_binary,
        "oracle_wall_ms": rec.oracle_wall_ms,
        "oracle_peak_rss_mb": rec.oracle_peak_rss_mb,
        "oracle_syscalls": rec.oracle_syscalls,
        "os_rusage": rec.os_rusage,
        "deterministic": rec.deterministic,
        "step_count": len(rec.steps),
        "steps": rec.steps,
        "content_sha256": content_sha256,
    }
    payload["sha256"] = sha256_bytes(canonical_json_bytes(payload))
    return fixture_id, payload


def collect_baselines(repo_root: Path, registry: ModuleRegistry) -> dict[str, Any]:
    xray_root = repo_root / "e2e_xray_out"
    baselines: dict[str, Any] = {
        "oracle_binary": registry.oracle_binary,
        "oracle_build_profile": registry.oracle_build_profile,
        "module_ownership_summary": registry.summary,
        "pgtk_only_defuns_total": registry.pgtk_total_absent_defuns,
        "pgtk_only_status": PGTK_BLOCKED_TAG if registry.pgtk_total_absent_defuns > 0 else "NONE",
    }

    atlas_path = xray_root / "GLOBAL_ARCHITECTURE_ATLAS.json"
    if atlas_path.exists():
        atlas = load_json(atlas_path)
        baselines["gnu_emacs_32_atlas"] = {
            "source_file": "e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json",
            "corpus_coverage": atlas.get("corpus_coverage") or {},
            "memory_and_gc_physics": atlas.get("memory_and_gc_physics") or {},
            "os_syscall_physics": atlas.get("os_syscall_physics") or {},
            "document_and_operation_physics": {
                k: v
                for k, v in (atlas.get("document_and_operation_physics") or {}).items()
                if k != "top_15_elementary_ops"
            },
        }

    cmp_path = xray_root / "comparison_bloodmacs_v1.yaml"
    if cmp_path.exists():
        cmp_v1 = load_yaml(cmp_path) or {}
        baselines["bloodmacs_v1_vs_oracle_magit"] = {
            "source_file": "e2e_xray_out/comparison_bloodmacs_v1.yaml",
            "oracle_engine": cmp_v1.get("oracle_engine"),
            "candidate_engine": cmp_v1.get("candidate_engine"),
            "oracle_total_wall_ms": cmp_v1.get("oracle_total_wall_ms"),
            "candidate_total_wall_ms": cmp_v1.get("candidate_total_wall_ms"),
            "overall_speedup_x": cmp_v1.get("overall_speedup_x"),
            "oracle_peak_rss_mb": cmp_v1.get("oracle_peak_rss_mb"),
            "candidate_peak_rss_mb": cmp_v1.get("candidate_peak_rss_mb"),
            "rss_ratio_x": cmp_v1.get("rss_ratio_x"),
            "steps_passed": cmp_v1.get("steps_passed"),
            "steps": [
                {
                    "step_id": s.get("step_id"),
                    "status": s.get("status"),
                    "oracle_ms": s.get("oracle_ms"),
                    "candidate_ms": s.get("candidate_ms"),
                    "speedup_x": s.get("speedup_x"),
                }
                for s in cmp_v1.get("steps") or []
            ],
        }

    cg_path = xray_root / "coverage_gaps.yaml"
    if cg_path.exists():
        cg = load_yaml(cg_path) or {}
        cp = cg.get("c_primitive_coverage") or {}
        baselines["coverage_gaps_snapshot"] = {
            "source_file": "e2e_xray_out/coverage_gaps.yaml",
            "generated_at": cg.get("generated_at"),
            "oracle_denominator": cp.get("oracle_denominator"),
            "cov_bin_instrumented_denominator": cp.get("cov_bin_instrumented_denominator"),
            "total_hit_count": cp.get("total_hit_count"),
            "total_hit_pct_of_oracle": cp.get("total_hit_pct_of_oracle"),
            "scenarios_passing_at_snapshot": (cg.get("scenarios_summary") or {}).get("passing_count"),
            "note": "Snapshot predates later w0_* batch runs; validation.yaml is authoritative for batch trace PASS status.",
        }

    return baselines


def run_extract(repo_root: Path, output_dir: Path) -> int:
    registry = load_module_registry(repo_root)

    batch_records = collect_batch_records(repo_root, registry)
    pty_records = collect_pty_records(repo_root, registry)
    dc_records = collect_daemon_cabi_records(repo_root, registry)
    neg_records = collect_negative_records(repo_root, registry)
    all_records = batch_records + pty_records + dc_records + neg_records

    # Index records per discovered module.
    by_module: dict[str, list[SourceRecord]] = {m["id"]: [] for m in registry.modules}
    for rec in all_records:
        for mid in rec.match_reasons_by_module:
            if mid in by_module:
                by_module[mid].append(rec)

    open_root = output_dir / "open"
    holdout_root = output_dir / "holdout"
    open_root.mkdir(parents=True, exist_ok=True)
    holdout_root.mkdir(parents=True, exist_ok=True)

    # Remove stale fixture files inside discovered module directories.
    for mod in registry.modules:
        mid = mod["id"]
        for split_root in (open_root, holdout_root):
            mod_dir = split_root / mid
            mod_dir.mkdir(parents=True, exist_ok=True)
            for old_file in mod_dir.glob("*.json"):
                old_file.unlink()

    manifest_modules: dict[str, Any] = {}
    total_files_written = 0
    global_split_map = compute_global_split(
        all_records,
        by_module,
        lock_path=output_dir / "global_split_lock.json",
    )
    global_open_sids: set[str] = set()
    global_holdout_sids: set[str] = set()

    for mod in registry.modules:
        mid = mod["id"]
        oracle_tier = str(mod.get("oracle_tier") or "headless_live")
        tier_counts = dict(mod.get("oracle_tier_counts") or {})
        dedup_mod = list({r.source_id: r for r in by_module[mid]}.values())
        open_recs = sorted(
            [r for r in dedup_mod if global_split_map.get(r.source_id) == "open"],
            key=lambda r: (r.source_type, r.source_id),
        )
        holdout_recs = sorted(
            [r for r in dedup_mod if global_split_map.get(r.source_id) == "holdout"],
            key=lambda r: (r.source_type, r.source_id),
        )
        global_open_sids.update(r.source_id for r in open_recs)
        global_holdout_sids.update(r.source_id for r in holdout_recs)

        mod_files: list[dict[str, Any]] = []
        open_source_ids: list[str] = []
        holdout_source_ids: list[str] = []
        open_content_shas: set[str] = set()
        holdout_content_shas: set[str] = set()
        open_file_shas: set[str] = set()
        holdout_file_shas: set[str] = set()
        open_filenames: set[str] = set()
        holdout_filenames: set[str] = set()
        open_type_counts: Counter[str] = Counter()
        holdout_type_counts: Counter[str] = Counter()

        for split_name, recs in (("open", open_recs), ("holdout", holdout_recs)):
            mod_dir = (open_root if split_name == "open" else holdout_root) / mid
            for rec in recs:
                fixture_id, payload = build_fixture_payload(rec, mod, split_name, registry.oracle_binary)
                filename = f"{fixture_id}.json"
                out_path = mod_dir / filename
                serialized = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
                out_path.write_text(serialized, encoding="utf-8")
                file_sha = sha256_file(out_path)
                total_files_written += 1

                rel_path = str(out_path.relative_to(output_dir))
                mod_files.append({
                    "fixture_id": fixture_id,
                    "split": split_name,
                    "path": rel_path,
                    "filename": filename,
                    "source_type": rec.source_type,
                    "source_id": rec.source_id,
                    "source_file": rec.source_file,
                    "parent_contour": rec.parent_contour,
                    "probe_function": rec.probe_function,
                    "step_count": len(rec.steps),
                    "oracle_wall_ms": rec.oracle_wall_ms,
                    "oracle_peak_rss_mb": rec.oracle_peak_rss_mb,
                    "content_sha256": payload["content_sha256"],
                    "payload_sha256": payload["sha256"],
                    "file_sha256": file_sha,
                })
                if split_name == "open":
                    open_source_ids.append(rec.source_id)
                    open_content_shas.add(payload["content_sha256"])
                    open_file_shas.add(file_sha)
                    open_filenames.add(filename)
                    open_type_counts[rec.source_type] += 1
                else:
                    holdout_source_ids.append(rec.source_id)
                    holdout_content_shas.add(payload["content_sha256"])
                    holdout_file_shas.add(file_sha)
                    holdout_filenames.add(filename)
                    holdout_type_counts[rec.source_type] += 1

        src_overlap = sorted(set(open_source_ids) & set(holdout_source_ids))
        csha_overlap = sorted(open_content_shas & holdout_content_shas)
        fsha_overlap = sorted(open_file_shas & holdout_file_shas)
        fn_overlap = sorted(open_filenames & holdout_filenames)
        disjoint_ok = not (src_overlap or csha_overlap or fsha_overlap or fn_overlap)

        meets_min = len(open_recs) >= MIN_OPEN_FIXTURES and len(holdout_recs) >= MIN_HOLDOUT_FIXTURES
        oracle_status = (
            f"HEADLESS_SUBSET_AND_{PGTK_BLOCKED_TAG}"
            if oracle_tier == "pgtk_gui_pending"
            else LIVE_HEADLESS_TAG
        )

        manifest_modules[mid] = {
            "module_id": mid,
            "layer": mod.get("layer"),
            "oracle_tier": oracle_tier,
            "oracle_status": oracle_status,
            "pgtk_only_defun_count": int(tier_counts.get("pgtk_gui_pending") or 0),
            "headless_live_defun_count": int(tier_counts.get("headless_live") or 0),
            "defun_count": int(mod.get("defun_count") or len(mod.get("defuns") or [])),
            "oracle_tier_counts": tier_counts,
            "open_count": len(open_recs),
            "holdout_count": len(holdout_recs),
            "total_count": len(open_recs) + len(holdout_recs),
            "source_type_counts": {
                "open": dict(sorted(open_type_counts.items())),
                "holdout": dict(sorted(holdout_type_counts.items())),
            },
            "open_source_ids": open_source_ids,
            "holdout_source_ids": holdout_source_ids,
            "disjointness_proof": {
                "source_id_overlap": src_overlap,
                "content_sha256_overlap": csha_overlap,
                "file_sha256_overlap": fsha_overlap,
                "filename_overlap": fn_overlap,
                "passed": disjoint_ok,
            },
            "meets_min_threshold": {
                "min_open": MIN_OPEN_FIXTURES,
                "min_holdout": MIN_HOLDOUT_FIXTURES,
                "passed": meets_min,
            },
            "files": mod_files,
        }

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "generator": "scripts/bakeoff/extract_fixtures.py",
        "module_ownership_map": "docs/arch/isotope/module_ownership_map.yaml",
        "deterministic_partition_algo": "global_source_id_sha256_stratified_60_40_zero_cross_module_leakage",
        "min_open_per_module": MIN_OPEN_FIXTURES,
        "min_holdout_per_module": MIN_HOLDOUT_FIXTURES,
        "global_disjointness_proof": {
            "unique_independent_scenarios": len(batch_records) + len(pty_records) + len(neg_records) + 3,
            "unique_source_records": len(global_open_sids | global_holdout_sids),
            "global_open_unique": len(global_open_sids),
            "global_holdout_unique": len(global_holdout_sids),
            "cross_module_overlap_count": len(global_open_sids & global_holdout_sids),
            "passed": len(global_open_sids & global_holdout_sids) == 0,
        },
        "sources_summary": {
            "batch_xray_scenarios": len(batch_records),
            "batch_xray_steps": sum(len(r.steps) for r in batch_records),
            "pty_flows": len(pty_records),
            "daemon_cabi_records": len(dc_records),
            "negative_probes": len(neg_records),
            "total_source_records": len(all_records),
            "module_projections_written": total_files_written,
            "modules_discovered": len(registry.modules),
        },
        "baselines": collect_baselines(repo_root, registry),
        "modules": manifest_modules,
    }

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8")

    print(
        f"Extracted {total_files_written} fixture files across {len(registry.modules)} discovered modules "
        f"(sources: {len(batch_records)} batch, {len(pty_records)} pty, {len(dc_records)} daemon_cabi, "
        f"{len(neg_records)} negative) -> {manifest_path}"
    )
    return 0


def run_verify_all_modules(repo_root: Path, output_dir: Path) -> int:
    registry = load_module_registry(repo_root)
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"FAIL: Missing manifest file: {manifest_path}", file=sys.stderr)
        return 1

    manifest = load_json(manifest_path)
    manifest_mods = manifest.get("modules") or {}
    expected_ids = {m["id"] for m in registry.modules}
    manifest_ids = set(manifest_mods.keys())

    errors: list[str] = []
    missing_mods = sorted(expected_ids - manifest_ids)
    extra_mods = sorted(manifest_ids - expected_ids)
    if missing_mods:
        errors.append(f"Modules in ownership map missing from manifest: {missing_mods}")
    if extra_mods:
        errors.append(f"Unexpected modules in manifest not in ownership map: {extra_mods}")

    print(
        f"{'MODULE':24s} {'TIER':16s} {'OPEN':>5s} {'HOLD':>5s} {'TOTAL':>5s} {'DISJOINT':>8s} {'STATUS'}"
    )
    print("-" * 86)

    global_open_source_ids: set[str] = set()
    global_holdout_source_ids: set[str] = set()
    global_open_content_shas: set[str] = set()
    global_holdout_content_shas: set[str] = set()

    for mod in registry.modules:
        mid = mod["id"]
        oracle_tier = str(mod.get("oracle_tier") or "headless_live")
        entry = manifest_mods.get(mid)
        if not entry:
            print(f"{mid:24s} {oracle_tier:16s} {'0':>5s} {'0':>5s} {'0':>5s} {'FAIL':>8s} MISSING")
            continue

        open_dir = output_dir / "open" / mid
        holdout_dir = output_dir / "holdout" / mid
        listed_files = entry.get("files") or []

        expected_open_files: set[str] = set()
        expected_holdout_files: set[str] = set()
        open_source_ids: set[str] = set()
        holdout_source_ids: set[str] = set()
        open_content_shas: set[str] = set()
        holdout_content_shas: set[str] = set()
        open_file_shas: set[str] = set()
        holdout_file_shas: set[str] = set()
        mod_errors: list[str] = []

        for fmeta in listed_files:
            split = fmeta.get("split")
            fpath = output_dir / str(fmeta.get("path"))
            fname = str(fmeta.get("filename"))
            if split not in ("open", "holdout"):
                mod_errors.append(f"Invalid split {split!r} for {fname}")
                continue
            if not fpath.exists():
                mod_errors.append(f"Missing fixture file on disk: {fpath}")
                continue

            actual_file_sha = sha256_file(fpath)
            if actual_file_sha != fmeta.get("file_sha256"):
                mod_errors.append(f"File SHA-256 mismatch for {fpath}")

            doc = load_json(fpath)
            recorded_payload_sha = doc.get("sha256")
            doc_wo_sha = {k: v for k, v in doc.items() if k != "sha256"}
            recomputed_payload_sha = sha256_bytes(canonical_json_bytes(doc_wo_sha))
            if recomputed_payload_sha != recorded_payload_sha:
                mod_errors.append(f"Internal payload SHA-256 mismatch in {fpath}")
            if recorded_payload_sha != fmeta.get("payload_sha256"):
                mod_errors.append(f"Manifest payload SHA-256 mismatch for {fpath}")
            if doc.get("content_sha256") != fmeta.get("content_sha256"):
                mod_errors.append(f"Content SHA-256 mismatch for {fpath}")
            if doc.get("module_id") != mid:
                mod_errors.append(f"Module mismatch in {fpath}: {doc.get('module_id')} != {mid}")
            if doc.get("split") != split:
                mod_errors.append(f"Split mismatch in {fpath}: {doc.get('split')} != {split}")

            sid = str(doc.get("source_id"))
            csha = str(doc.get("content_sha256"))
            if split == "open":
                if fname in expected_open_files:
                    mod_errors.append(f"Duplicate open filename: {fname}")
                if sid in open_source_ids:
                    mod_errors.append(f"Duplicate open source_id: {sid}")
                expected_open_files.add(fname)
                open_source_ids.add(sid)
                open_content_shas.add(csha)
                open_file_shas.add(actual_file_sha)
            else:
                if fname in expected_holdout_files:
                    mod_errors.append(f"Duplicate holdout filename: {fname}")
                if sid in holdout_source_ids:
                    mod_errors.append(f"Duplicate holdout source_id: {sid}")
                expected_holdout_files.add(fname)
                holdout_source_ids.add(sid)
                holdout_content_shas.add(csha)
                holdout_file_shas.add(actual_file_sha)

        disk_open = {p.name for p in open_dir.glob("*.json")} if open_dir.exists() else set()
        disk_holdout = {p.name for p in holdout_dir.glob("*.json")} if holdout_dir.exists() else set()
        if disk_open != expected_open_files:
            mod_errors.append(
                f"Open dir drift: extra={sorted(disk_open - expected_open_files)} missing={sorted(expected_open_files - disk_open)}"
            )
        if disk_holdout != expected_holdout_files:
            mod_errors.append(
                f"Holdout dir drift: extra={sorted(disk_holdout - expected_holdout_files)} missing={sorted(expected_holdout_files - disk_holdout)}"
            )

        # Anti-leakage checks.
        global_open_source_ids.update(open_source_ids)
        global_holdout_source_ids.update(holdout_source_ids)
        global_open_content_shas.update(open_content_shas)
        global_holdout_content_shas.update(holdout_content_shas)
        fn_ov = sorted(expected_open_files & expected_holdout_files)
        sid_ov = sorted(open_source_ids & holdout_source_ids)
        csha_ov = sorted(open_content_shas & holdout_content_shas)
        fsha_ov = sorted(open_file_shas & holdout_file_shas)
        disjoint_ok = not (fn_ov or sid_ov or csha_ov or fsha_ov)
        if not disjoint_ok:
            mod_errors.append(
                f"Leakage detected: filenames={fn_ov} source_ids={sid_ov} content_shas={csha_ov} file_shas={fsha_ov}"
            )

        open_n = len(expected_open_files)
        hold_n = len(expected_holdout_files)
        meets_min = open_n >= MIN_OPEN_FIXTURES and hold_n >= MIN_HOLDOUT_FIXTURES

        if not meets_min:
            if oracle_tier == "pgtk_gui_pending":
                status = f"PASS ({PGTK_BLOCKED_TAG})"
            else:
                status = f"FAIL (<{MIN_OPEN_FIXTURES}o/{MIN_HOLDOUT_FIXTURES}h)"
                mod_errors.append(
                    f"Below minimum threshold: open={open_n} (<{MIN_OPEN_FIXTURES}) or holdout={hold_n} (<{MIN_HOLDOUT_FIXTURES})"
                )
        else:
            status = (
                f"PASS (headless; pgtk:{PGTK_BLOCKED_TAG})"
                if oracle_tier == "pgtk_gui_pending"
                else "PASS"
            )

        if mod_errors:
            errors.extend(f"[{mid}] {e}" for e in mod_errors)
            status = "FAIL"

        print(
            f"{mid:24s} {oracle_tier:16s} {open_n:5d} {hold_n:5d} {open_n + hold_n:5d} "
            f"{('PASS' if disjoint_ok else 'FAIL'):>8s} {status}"
        )

    print("-" * 86)
    global_sid_ov = sorted(global_open_source_ids & global_holdout_source_ids)
    global_csha_ov = sorted(global_open_content_shas & global_holdout_content_shas)
    if global_sid_ov or global_csha_ov:
        errors.append(
            f"GLOBAL CROSS-MODULE LEAKAGE: source_ids={len(global_sid_ov)} ({global_sid_ov[:5]}), content_shas={len(global_csha_ov)}"
        )
    lock_file = output_dir / "global_split_lock.json"
    if lock_file.is_file():
        locked = json.loads(lock_file.read_text(encoding="utf-8")).get("locked_splits", {})
        for sid in global_open_source_ids:
            if sid in locked and locked[sid] != "open":
                errors.append(f"SPLIT_LOCK DRIFT: {sid} is open in manifest but locked={locked[sid]}")
        for sid in global_holdout_source_ids:
            if sid in locked and locked[sid] != "holdout":
                errors.append(f"SPLIT_LOCK DRIFT: {sid} is holdout in manifest but locked={locked[sid]}")
    if errors:
        print(f"VERIFICATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"VERIFICATION PASSED: {len(registry.modules)}/{len(registry.modules)} modules verified "
        f"(unique_open={len(global_open_source_ids)}, unique_holdout={len(global_holdout_source_ids)}, "
        f"global_cross_module_overlap=0, 0 SHA-256 mismatches, pgtk_only_defuns={registry.pgtk_total_absent_defuns} tagged {PGTK_BLOCKED_TAG})."
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Extract and verify disjoint Open/Holdout E2E fixtures for Isotope bake-offs."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=default_root,
        help="Repository root path (defaults to two levels above this script).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Fixture output directory (defaults to <repo-root>/e2e_fixtures).",
    )
    parser.add_argument(
        "--extract",
        action="store_true",
        help="Extract all real E2E fixtures and write e2e_fixtures/manifest.json.",
    )
    parser.add_argument(
        "--verify-all-modules",
        action="store_true",
        help="Verify coverage, disjointness, and SHA-256 integrity for all discovered modules.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.extract and not args.verify_all_modules:
        print("Error: specify --extract and/or --verify-all-modules.", file=sys.stderr)
        return 1

    repo_root = args.repo_root.resolve()
    output_dir = (args.output_dir or (repo_root / "e2e_fixtures")).resolve()

    if args.extract:
        rc = run_extract(repo_root, output_dir)
        if rc != 0:
            return rc

    if args.verify_all_modules:
        rc = run_verify_all_modules(repo_root, output_dir)
        if rc != 0:
            return rc

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
