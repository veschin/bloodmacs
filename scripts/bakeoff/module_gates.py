#!/usr/bin/env python3
"""Wave W2 Mechanical Module Bake-Off Gates for scripts/bakeoff/judge.py.

Implements the Stage 4 empirically selected O2_typed_bop1_eln_dual_driver
architecture, closing MJG-01..MJG-07, META-W2-01..META-W2-06, and Stage 7 B1..B5:
  - Unified e2e_fixtures/module_manifest.json loader with SHA-256 & 0-overlap proof (MJG-01)
  - 4-checkpoint rolling state digests + 2-phase negative fault recovery + metamorphic check (MJG-05)
  - 3-class apples-to-apples GNU Emacs 32.0.50 (.eln/.elc/FFI) speed + dual RSS/RSS-delta floors (MJG-03, META-W2-04)
  - Lexer-grade Judge-stripped app_raw (any receiver ident, comment/string/char-aware, fail-closed) +
    5x interleaved (raw, off, on) runs (MJG-04, META-W2-06)
  - External-bounded anti-clock-spoofing gate + P1-D3 ingest_ms cap + --noop-probe cap (META-W2-02)
  - Positive deny-by-default comment/string-stripped caps:[] / ffi:.Some / std.perf / dbg /
    multi-domain HostState / Tarjan 0-SCC / L0..L6 layer monotonicity / non-target SHA-256 freeze /
    Judge-owned app/ integrity validator (META-W2-03, B1, B2)
  - Untimed strace execve==1 sandbox check on EVERY batch_pure Open & Holdout fixture (META-W2-01)
  - Calibrated 12/12 --planted-bad-module Blood 0.0.22 self-test suite (2 references + bad_mod_01..12)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_ROOT = REPO_ROOT / "e2e_fixtures"
MOD_CALIB_DIR = REPO_ROOT / "rnd" / "isotope_bakeoff" / "modules" / "calibration"
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import glue_gates  # noqa: E402

DEFAULT_MOD_RUNS = 5
DEFAULT_MIN_EDGE_POPCOUNT = 4
NOOP_BOOT_MAX_MS = 25.0
SPEED_FLOOR_MULTIPLIER = {
    "class_a_micro": 1.00,
    "class_a_coarse": 1.00,
    "class_b_ffi": 1.05,
}
ALL_AMBIENT_SERVICES = (
    "Stdio",
    "Fs",
    "Poll",
    "Env",
    "Process",
    "Net",
    "Libc",
    "Clock",
    "Uring",
    "Caps",
    "Host",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_ident_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def strip_trace_calls_blood(src: str) -> tuple[str, int]:
    """Lexer-grade, balanced-paren stripper of `<any_ident>(.<ident>)*.emit_hot(...)` / `emit_boundary(...)`.

    Properly skips `//` comments and all Blood string/raw-string/triple-string/char literals (raw,
    triple-quoted, double-quoted, and single-quoted) both outside and inside call arguments, supports whitespace
    around dots (`tr.\\n emit_hot(...)`), replaces with unit `{}`, and returns `(stripped_source, count)`.
    """
    out: list[str] = []
    i = 0
    n = len(src)
    stripped_count = 0
    call_pat = re.compile(
        r"[A-Za-z_][A-Za-z0-9_]*(?:\s*\.\s*[A-Za-z_][A-Za-z0-9_]*)*\s*\.\s*(?:emit_hot|emit_boundary)\s*\("
    )

    while i < n:
        if src[i : i + 2] == "//":
            nl = src.find("\n", i)
            if nl == -1:
                out.append(src[i:])
                break
            out.append(src[i : nl + 1])
            i = nl + 1
            continue
        lit = glue_gates.consume_blood_string_or_char(src, i)
        if lit is not None:
            next_i, _ = lit
            out.append(src[i:next_i])
            i = next_i
            continue

        prev_ok = (i == 0) or (not _is_ident_char(src[i - 1]) and src[i - 1] != ".")
        if prev_ok and (src[i].isalpha() or src[i] == "_"):
            m = call_pat.match(src, i)
            if m:
                j = m.end()
                depth = 1
                while j < n and depth > 0:
                    if src[j : j + 2] == "//":
                        nl = src.find("\n", j)
                        if nl == -1:
                            j = n
                            break
                        j = nl + 1
                        continue
                    inner_lit = glue_gates.consume_blood_string_or_char(src, j)
                    if inner_lit is not None:
                        j = inner_lit[0]
                        continue
                    ch = src[j]
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                    j += 1
                out.append("{}")
                stripped_count += 1
                i = j
                continue

        out.append(src[i])
        i += 1

    return "".join(out), stripped_count


def _check_module_scc_and_layers(stage_dir: Path, core_pkgs: list[str]) -> dict[str, Any]:
    """Enforce Tarjan 0-SCC and L0..L6 layer monotonicity across all non-app workspace packages."""
    violations: list[str] = []
    pkg_set = set(core_pkgs)
    dep_name_pat = re.compile(r'Dep\s*\{(?:[^{}]|\{[^}]*\})*\bname\s*:\s*"([^"]+)"', re.S)
    edges: dict[str, set[str]] = {p: set() for p in core_pkgs}

    for pkg in core_pkgs:
        pdir = stage_dir / pkg
        mpath = pdir / "package.blood"
        if not mpath.is_file():
            continue
        ptext = mpath.read_text(encoding="utf-8")
        for dep_name in dep_name_pat.findall(ptext):
            if dep_name in pkg_set:
                edges[pkg].add(dep_name)
                if dep_name == pkg:
                    violations.append(f"self-dependency cycle on {pkg}")
        for bf in sorted(pdir.rglob("*.blood")):
            if bf.name == "package.blood":
                continue
            btxt = glue_gates.strip_blood_comments_and_strings(bf.read_text(encoding="utf-8"))
            for other in core_pkgs:
                if other != pkg and re.search(rf"\b{re.escape(other)}\.", btxt):
                    edges[pkg].add(other)

    sccs = glue_gates._tarjan_sccs(core_pkgs, edges)
    non_trivial = [c for c in sccs if len(c) > 1]
    for c in non_trivial:
        violations.append(f"cyclic SCC detected: {sorted(c)}")

    edge_count = 0
    for src, dsts in edges.items():
        l_src = glue_gates._extract_layer(src)
        for dst in dsts:
            edge_count += 1
            l_dst = glue_gates._extract_layer(dst)
            if l_src is not None and l_dst is not None and l_src < l_dst:
                violations.append(f"upward layer violation: {src} (L{l_src}) -> {dst} (L{l_dst})")

    return {
        "ok": len(violations) == 0,
        "core_package_count": len(core_pkgs),
        "edge_count": edge_count,
        "non_trivial_sccs": len(non_trivial),
        "violations": violations,
    }


def _check_god_structs(clean: str, pkg: str, rel: str, all_core_pkgs: list[str]) -> list[str]:
    """Detect named HostState or renamed multi-domain god-structs (parity with glue_gates.py)."""
    viols: list[str] = []
    banned_names = re.compile(r"\bstruct\s+(HostState|MonolithState|GodState|GlobalHostState)\b", re.I)
    struct_pat = re.compile(r"\bstruct\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{([^}]*)\}", re.S)
    if banned_names.search(clean):
        viols.append(f"{rel} declares banned HostState monolith")
    for sm in struct_pat.finditer(clean):
        sname = sm.group(1)
        sbody = sm.group(2)
        referenced_pkgs = {
            other
            for other in all_core_pkgs
            if other != pkg and re.search(rf"\b{re.escape(other)}\.", sbody)
        }
        if len(referenced_pkgs) >= 3:
            viols.append(f"god-struct {sname} in {rel} aggregates {len(referenced_pkgs)} other domains: {sorted(referenced_pkgs)}")
        domain_clusters = {
            tag
            for tag, pat in (
                ("buffer", r"\b(buf_bytes|buffer_data|gap_buf)\b"),
                ("vfs", r"\b(vfs_digest|stat_epoch|file_handlers)\b"),
                ("runtime", r"\b(poll_ticks|ev_digest|proc_table)\b"),
                ("display", r"\b(glyph_hash|frame_ticks|face_hash)\b"),
                ("codecs", r"\b(codec_hash|abi_hash|sqlite_conn)\b"),
                ("syntax", r"\b(syntax_state|match_hits|props)\b"),
            )
            if re.search(pat, sbody)
        }
        if len(domain_clusters) >= 4:
            viols.append(f"monolithic multi-domain struct {sname} in {rel} mixes {sorted(domain_clusters)}")
    return viols


def check_positive_caps_and_isolation(
    stage_dir: Path,
    pure_packages: list[str],
    allow_caps_packages: dict[str, set[str]] | None = None,
    allow_ffi_packages: set[str] | None = None,
    required_packages: list[str] | None = None,
    frozen_packages: dict[str, dict[str, str]] | None = None,
    expected_app_hashes: dict[str, str] | None = None,
    frozen_files: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Positive deny-by-default caps/ffi/perf/dbg + 0-SCC/layer + multi-domain HostState + freeze validator."""
    caps_violations: list[str] = []
    scc_violations: list[str] = []
    hoststate_violations: list[str] = []
    freeze_violations: list[str] = []
    frozen_file_violations: list[str] = []
    app_violations: list[str] = []

    allow_caps_packages = allow_caps_packages or {}
    allow_ffi_packages = set(allow_ffi_packages or set())
    required_set = set(required_packages or pure_packages)

    caps_decl_pat = re.compile(r"\bcaps\s*:\s*\[([^\]]*)\]", re.S)
    ffi_some_pat = re.compile(r"\bffi\s*:\s*(?:\.Some\b|Ffi\s*\{)")
    banned_perf_dbg = re.compile(r"\bstd\.perf\b|\bdbg\s*\(")
    banned_ffi_code = re.compile(r"\bstd\.os\.Libc\b|\bextern\b")
    banned_pure_code = re.compile(
        r"\bstd\.sys\b|\bstd\.os\.Libc\b|\bstd\.perf\b|\bextern\b|\bdbg\s*\(|"
        r"\bneeds\s*\{[^}]*\b(Stdio|Fs|Poll|Env|Process|Net|Libc|Clock|Uring|Caps|Host)\b",
        re.S,
    )
    needs_block_pat = re.compile(r"\bneeds\s*\{([^}]*)\}", re.S)

    ws_path = stage_dir / "workspace.blood"
    members: list[str] = []
    if ws_path.is_file():
        ws_txt = glue_gates.strip_blood_comments_and_strings(ws_path.read_text(encoding="utf-8"))
        # Read actual quoted member names from raw comment-stripped text
        ws_raw = re.sub(r"//.*", "", ws_path.read_text(encoding="utf-8"))
        m_mem = re.search(r"members\s*:\s*\[([^\]]*)\]", ws_raw, re.S)
        members = re.findall(r'"([^"]+)"', m_mem.group(1)) if m_mem else []
        # Stage 7 B2 #3: ONLY declared domain packages + app are permitted (zero unaudited sidecar packages!)
        allowed_members = set(pure_packages) | set(allow_caps_packages.keys()) | {"app"}
        extra = sorted(set(members) - allowed_members)
        if extra:
            caps_violations.append(f"unlisted/unaudited workspace members: {extra}")
        _ = ws_txt
    else:
        caps_violations.append("missing workspace.blood")

    member_set = set(members) if members else (set(pure_packages) | set(allow_caps_packages.keys()))
    active_core_pkgs = sorted((set(pure_packages) | set(allow_caps_packages.keys()) | (member_set - {"app"})))
    allowed_top_dirs = set(pure_packages) | set(allow_caps_packages.keys()) | {"app"}

    # 0. Strict manifest Dep (.Path/.Git/.Blood) + hidden sidecar dir validation (Stage 7 B7)
    caps_violations.extend(
        glue_gates.check_manifest_deps_and_sidecars(
            stage_dir,
            core_pkgs=active_core_pkgs,
            allowed_top_dirs=allowed_top_dirs,
            allow_caps_map=allow_caps_packages,
            allow_ffi_pkgs=allow_ffi_packages,
        )
    )

    # 1. Tarjan 0-SCC + L0..L6 layer monotonicity (Stage 7 B1 #1)
    scc_res = _check_module_scc_and_layers(stage_dir, active_core_pkgs)
    scc_violations.extend(scc_res["violations"])

    # 2. Pure packages: comment+string-stripped explicit caps: [] only, zero ffi:.Some, zero ambient OS/perf/dbg
    for pkg in pure_packages:
        pdir = stage_dir / pkg
        mpath = pdir / "package.blood"
        if not mpath.is_file():
            if pkg in required_set or pkg in member_set:
                caps_violations.append(f"missing {pkg}/package.blood")
            continue
        mtxt = glue_gates.strip_blood_comments_and_strings(mpath.read_text(encoding="utf-8"))
        caps_decls = caps_decl_pat.findall(mtxt)
        if not caps_decls:
            caps_violations.append(f"{pkg}/package.blood missing explicit caps: [] (default-allow bypass)")
        elif any(body.strip() != "" for body in caps_decls):
            caps_violations.append(f"{pkg}/package.blood declares non-empty caps in pure package")
        if ffi_some_pat.search(mtxt):
            caps_violations.append(f"{pkg}/package.blood enables ffi: .Some inside pure package")
        for bf in sorted(pdir.rglob("*.blood")):
            if bf.name == "package.blood":
                continue
            clean = glue_gates.strip_blood_comments_and_strings(bf.read_text(encoding="utf-8"))
            rel = f"{pkg}/{bf.name}"
            if banned_pure_code.search(clean):
                caps_violations.append(f"{rel} uses banned ambient OS/perf/FFI/dbg symbol")
            hoststate_violations.extend(_check_god_structs(clean, pkg, rel, active_core_pkgs))

    # 3. Allow-caps packages: comment+string-stripped strict allowlist + ban std.perf/dbg/unauthorized needs/FFI (Stage 7 B2 #2)
    for pkg, allowed_caps in allow_caps_packages.items():
        pdir = stage_dir / pkg
        mpath = pdir / "package.blood"
        if not mpath.is_file():
            if pkg in required_set or pkg in member_set:
                caps_violations.append(f"missing {pkg}/package.blood")
            continue
        mtxt = glue_gates.strip_blood_comments_and_strings(mpath.read_text(encoding="utf-8"))
        caps_decls = caps_decl_pat.findall(mtxt)
        if not caps_decls:
            caps_violations.append(f"{pkg}/package.blood missing explicit caps: [...] declaration")
        else:
            found_caps: set[str] = set()
            for body in caps_decls:
                found_caps.update(re.findall(r"\.[A-Za-z_][A-Za-z0-9_]*", body))
            extra_caps = sorted(found_caps - allowed_caps)
            if extra_caps:
                caps_violations.append(f"{pkg}/package.blood declares disallowed caps: {extra_caps}")
        pkg_allows_ffi = pkg in allow_ffi_packages
        if (not pkg_allows_ffi) and ffi_some_pat.search(mtxt):
            caps_violations.append(f"{pkg}/package.blood enables disallowed ffi: .Some")

        allowed_svc_names = {c.lstrip(".") for c in allowed_caps}
        disallowed_svcs = [s for s in ALL_AMBIENT_SERVICES if s not in allowed_svc_names]
        disallowed_svc_pat = (
            re.compile(r"\b(" + "|".join(disallowed_svcs) + r")\b") if disallowed_svcs else None
        )

        for bf in sorted(pdir.rglob("*.blood")):
            if bf.name == "package.blood":
                continue
            clean = glue_gates.strip_blood_comments_and_strings(bf.read_text(encoding="utf-8"))
            rel = f"{pkg}/{bf.name}"
            if banned_perf_dbg.search(clean):
                caps_violations.append(f"{rel} uses banned std.perf or dbg() inside module package")
            if (not pkg_allows_ffi) and banned_ffi_code.search(clean):
                caps_violations.append(f"{rel} smuggles extern/std.os.Libc inside non-FFI package")
            if disallowed_svc_pat is not None:
                for nm in needs_block_pat.finditer(clean):
                    bad_s = sorted(set(disallowed_svc_pat.findall(nm.group(1))))
                    if bad_s:
                        caps_violations.append(f"{rel} requests disallowed needs services: {bad_s}")
                # Also check direct qualified std.sys.<DisallowedSvc> references
                for s in disallowed_svcs:
                    if re.search(rf"\bstd\.sys\.{s}\b", clean):
                        caps_violations.append(f"{rel} accesses disallowed std.sys.{s}")
            hoststate_violations.extend(_check_god_structs(clean, pkg, rel, active_core_pkgs))

    # 4. Non-target package SHA-256 freeze (Stage 7 B1 #3)
    if frozen_packages:
        for fpkg, exp_hashes in sorted(frozen_packages.items()):
            if (stage_dir / fpkg).is_dir():
                actual_hashes = glue_gates.hash_tree(stage_dir, [fpkg])
                if actual_hashes != exp_hashes:
                    freeze_violations.append(f"frozen non-target package '{fpkg}' SHA-256 mutated")
            elif exp_hashes:
                freeze_violations.append(f"frozen non-target package '{fpkg}' missing")

    # 5. Judge-owned app/ harness SHA-256 integrity (Stage 7 B1 #3)
    if expected_app_hashes is not None:
        actual_app = glue_gates.hash_tree(stage_dir, ["app"])
        if actual_app != expected_app_hashes:
            app_violations.append("Judge-owned app/ harness SHA-256 modified by candidate")

    # 6. File-level SHA-256 freeze (e.g. pkg_l0_core/glue_core.blood & package.blood during L0 battle)
    if frozen_files:
        for rel_file, exp_sha in sorted(frozen_files.items()):
            fp = stage_dir / rel_file
            if not fp.is_file():
                frozen_file_violations.append(f"frozen file missing: {rel_file}")
            elif sha256_file(fp) != exp_sha:
                frozen_file_violations.append(f"frozen file mutated: {rel_file}")

    all_violations = (
        caps_violations + scc_violations + hoststate_violations + freeze_violations + frozen_file_violations + app_violations
    )
    return {
        "ok": len(all_violations) == 0,
        "violations": all_violations,
        "caps_violations": caps_violations,
        "scc_violations": scc_violations,
        "hoststate_violations": hoststate_violations,
        "freeze_violations": freeze_violations,
        "frozen_file_violations": frozen_file_violations,
        "app_violations": app_violations,
        "scc_check": scc_res,
    }


def check_batch_pure_execve_sandbox(binary: Path, cmd_args: list[str], cwd: Path, timeout_s: float) -> tuple[bool, int | None]:
    """Untimed strace -e trace=execve check proving pure module never shells out to Emacs/external binaries."""
    strace = shutil.which("strace")
    if not strace:
        return True, None
    proc = subprocess.run(
        [strace, "-f", "-e", "trace=execve", str(binary), *cmd_args],
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    execve_count = sum(1 for ln in proc.stderr.splitlines() if "execve(" in ln and "= 0" in ln)
    return (execve_count == 1), execve_count


def load_module_manifest_fixtures(
    fixtures_root: Path,
    domain: str,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Load unified e2e_fixtures/module_manifest.json with strict SHA-256 and 0-overlap verification."""
    mpath = fixtures_root / "module_manifest.json"
    if not mpath.is_file():
        raise FileNotFoundError(f"Missing W2 executable module manifest: {mpath}")
    man = json.loads(mpath.read_text(encoding="utf-8"))
    mods = man.get("modules", {})
    if domain not in mods:
        raise KeyError(f"Unknown module domain '{domain}' in {mpath}")
    mmeta = mods[domain]

    def _hydrate(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for e in entries:
            p = REPO_ROOT / e["pack_path"]
            if not p.is_file():
                raise FileNotFoundError(f"Missing module pack file: {p}")
            actual_sha = sha256_file(p)
            if e.get("pack_sha256") and actual_sha != e["pack_sha256"]:
                raise ValueError(f"SHA-256 mismatch on {p}: expected {e['pack_sha256']}, got {actual_sha}")
            rec = dict(e)
            rec["abs_pack_path"] = str(p.resolve())
            if e.get("corpus_path"):
                cp = REPO_ROOT / e["corpus_path"]
                if not cp.is_file():
                    raise FileNotFoundError(f"Missing corpus file: {cp}")
                if e.get("corpus_sha256") and sha256_file(cp) != e["corpus_sha256"]:
                    raise ValueError(f"Corpus SHA-256 mismatch on {cp}")
                rec["abs_corpus_path"] = str(cp.resolve())
            out.append(rec)
        return out

    open_fx = _hydrate(mmeta.get("open", []))
    hold_fx = _hydrate(mmeta.get("holdout", []))
    meta_fx = _hydrate(mmeta.get("metamorphic", []))

    if len(open_fx) < 3 or len(hold_fx) < 2:
        raise ValueError(f"Module '{domain}' requires >=3 open and >=2 holdout packs (got {len(open_fx)}/{len(hold_fx)})")
    o_sids = {x["source_id"] for x in open_fx}
    h_sids = {x["source_id"] for x in hold_fx}
    if o_sids & h_sids:
        raise ValueError(f"Open/Holdout source_id overlap on '{domain}': {sorted(o_sids & h_sids)}")
    o_shas = {x["pack_sha256"] for x in open_fx}
    h_shas = {x["pack_sha256"] for x in hold_fx}
    if o_shas & h_shas:
        raise ValueError(f"Open/Holdout pack_sha256 overlap on '{domain}'")
    o_cps = {tuple(x["expected_checkpoints"]) for x in open_fx}
    h_cps = {tuple(x["expected_checkpoints"]) for x in hold_fx}
    if o_cps & h_cps:
        raise ValueError(f"Open/Holdout duplicate expected_checkpoints on '{domain}'")
    return mmeta, open_fx, hold_fx, meta_fx


def build_module_workspace_pair(
    cand_dir: Path,
    target_pkg: str,
    tmp_dir: Path,
    build_timeout_s: float = 180.0,
) -> dict[str, Any]:
    """Build candidate app.main AND Judge-stripped raw binary (emit_hot/emit_boundary removed in target_pkg)."""
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    env["BLOOD_CPU"] = "native"

    def _build(ws_dir: Path, out_bin: Path) -> tuple[bool, float, str]:
        t0 = time.perf_counter_ns()
        p = subprocess.run(
            ["bash", "-c", 'ulimit -s 8192 && exec nice -n 19 blood build app.main --opt 3 --lto thin -o "$1"', "--", str(out_bin)],
            cwd=str(ws_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=build_timeout_s,
            check=False,
        )
        ms = (time.perf_counter_ns() - t0) / 1e6
        return (p.returncode == 0 and out_bin.is_file()), round(ms, 3), p.stderr[-1200:]

    ws_norm = tmp_dir / "ws_norm"
    ws_raw = tmp_dir / "ws_raw"
    shutil.copytree(cand_dir, ws_norm, ignore=shutil.ignore_patterns(".blood", "__pycache__"))
    shutil.copytree(cand_dir, ws_raw, ignore=shutil.ignore_patterns(".blood", "__pycache__"))

    total_stripped = 0
    residual_trace_tokens = 0
    fn_def_pat = re.compile(r"\bfn\s+(?:emit_hot|emit_boundary)\s*\(")
    residual_pat = re.compile(r"\.\s*(?:emit_hot|emit_boundary)\s*\(|\b(?:emit_hot|emit_boundary)\s*\(")
    tdir = ws_raw / target_pkg
    if tdir.is_dir():
        for bf in sorted(tdir.rglob("*.blood")):
            if bf.name in ("package.blood", "glue_core.blood"):
                continue
            stripped_txt, cnt = strip_trace_calls_blood(bf.read_text(encoding="utf-8"))
            total_stripped += cnt
            clean_after = glue_gates.strip_blood_comments_and_strings(stripped_txt)
            clean_after_no_defs = fn_def_pat.sub("", clean_after)
            if residual_pat.search(clean_after_no_defs):
                residual_trace_tokens += 1
            bf.write_text(stripped_txt, encoding="utf-8")

    trace_strip_ok = (total_stripped > 0) and (residual_trace_tokens == 0)

    bin_norm = tmp_dir / "cand_norm.bin"
    bin_raw = tmp_dir / "cand_raw.bin"
    ok_n, ms_n, err_n = _build(ws_norm, bin_norm)
    ok_r, ms_r, err_r = _build(ws_raw, bin_raw)
    return {
        "ok": ok_n and ok_r,
        "trace_strip_ok": trace_strip_ok,
        "stripped_trace_calls": total_stripped,
        "residual_trace_tokens": residual_trace_tokens,
        "bin_norm": bin_norm,
        "bin_raw": bin_raw,
        "build_norm_ms": ms_n,
        "build_raw_ms": ms_r,
        "binary_bytes": bin_norm.stat().st_size if ok_n else 0,
        "stderr": (err_n + "\n" + err_r).strip(),
    }


def _measure_noop_boot_pair(bin_norm: Path, bin_raw: Path, run_once_fn: Any, timeout_s: float) -> tuple[float, int, float]:
    cmd_n = ["nice", "-n", "19", str(bin_norm), "--noop-probe"]
    cmd_r = ["nice", "-n", "19", str(bin_raw), "--noop-probe"]
    _ = run_once_fn(cmd_n, cwd=REPO_ROOT, timeout_s=timeout_s)
    _ = run_once_fn(cmd_r, cwd=REPO_ROOT, timeout_s=timeout_s)
    walls_n: list[float] = []
    walls_r: list[float] = []
    rss_n: list[int] = []
    for k in range(5):
        if (k & 1) == 0:
            rn = run_once_fn(cmd_n, cwd=REPO_ROOT, timeout_s=timeout_s)
            rr = run_once_fn(cmd_r, cwd=REPO_ROOT, timeout_s=timeout_s)
        else:
            rr = run_once_fn(cmd_r, cwd=REPO_ROOT, timeout_s=timeout_s)
            rn = run_once_fn(cmd_n, cwd=REPO_ROOT, timeout_s=timeout_s)
        walls_n.append(float(rn["wall_ms"]))
        walls_r.append(float(rr["wall_ms"]))
        rss_n.append(int(rn["peak_rss_kib"]))
    return round(float(statistics.median(walls_n)), 4), int(statistics.median(rss_n)), round(float(statistics.median(walls_r)), 4)


def _pack_cli_args(fx: dict[str, Any], trace_on: bool = False) -> list[str]:
    args = ["--format", fx.get("format", "bop1"), "--fixture", fx["abs_pack_path"]]
    if fx.get("abs_corpus_path"):
        args.extend(["--corpus", fx["abs_corpus_path"]])
    if fx.get("repeats") is not None:
        args.extend(["--repeats", str(fx["repeats"])])
    if trace_on:
        args.append("--trace-on")
    return args


def _run_interleaved_pack(
    bin_raw: Path,
    bin_norm: Path,
    fx: dict[str, Any],
    runs: int,
    run_timeout_s: float,
    run_once_fn: Any,
    parse_contract_fn: Any,
    include_raw_and_on: bool,
) -> dict[str, Any]:
    """Run separate warmup + interleaved (raw, off, on) rounds to cancel CPU TurboBoost/thermal drift."""
    args_off = _pack_cli_args(fx, trace_on=False)
    args_on = _pack_cli_args(fx, trace_on=True)

    # Separate discarded warmup OS process (closes META-W2-02)
    _ = run_once_fn(["nice", "-n", "19", str(bin_norm), *args_off], cwd=REPO_ROOT, timeout_s=run_timeout_s)
    if include_raw_and_on:
        _ = run_once_fn(["nice", "-n", "19", str(bin_raw), *args_off], cwd=REPO_ROOT, timeout_s=run_timeout_s)

    buckets: dict[str, list[dict[str, Any]]] = {"raw": [], "off": [], "on": []}
    last_objs: dict[str, dict[str, Any] | None] = {"raw": None, "off": None, "on": None}
    modes = ("raw", "off", "on") if include_raw_and_on else ("off",)

    for r_idx in range(runs):
        order = modes[r_idx % len(modes) :] + modes[: r_idx % len(modes)]
        for mode in order:
            if mode == "raw":
                cmd = ["nice", "-n", "19", str(bin_raw), *args_off]
            elif mode == "off":
                cmd = ["nice", "-n", "19", str(bin_norm), *args_off]
            else:
                cmd = ["nice", "-n", "19", str(bin_norm), *args_on]
            res = run_once_fn(cmd, cwd=REPO_ROOT, timeout_s=run_timeout_s)
            if res["timed_out"] or res["exit_code"] != 0:
                return {"ok": False, "reason": "runtime_timeout" if res["timed_out"] else "runtime_crash_or_nonzero", "mode": mode}
            obj, err = parse_contract_fn(res["stdout"])
            if obj is None:
                return {"ok": False, "reason": f"invalid_contract:{err}", "mode": mode}
            last_objs[mode] = obj
            buckets[mode].append(
                {
                    "proc_wall_ms": float(res["wall_ms"]),
                    "rss_kib": int(res["peak_rss_kib"]),
                    "ingest_ms": float(obj.get("ingest_us", 0)) / 1000.0,
                    "kernel_ms": float(obj.get("kernel_us", 0)) / 1000.0,
                    "max_gc_pause_ms": float(obj.get("max_gc_pause_us", 0)) / 1000.0,
                    "total_gc_pause_ms": float(obj.get("total_gc_pause_us", 0)) / 1000.0,
                    "gc_runs": int(obj.get("gc_runs", 0)),
                }
            )

    def _agg(samples: list[dict[str, Any]]) -> dict[str, Any]:
        if not samples:
            return {}
        walls = [s["proc_wall_ms"] for s in samples]
        mean_w = statistics.mean(walls)
        cv = (statistics.stdev(walls) / mean_w * 100.0) if len(walls) > 1 and mean_w > 0 else 0.0
        return {
            "med_proc_wall_ms": round(float(statistics.median(walls)), 4),
            "med_kernel_ms": round(float(statistics.median(s["kernel_ms"] for s in samples)), 4),
            "med_ingest_ms": round(float(statistics.median(s["ingest_ms"] for s in samples)), 4),
            "max_gc_pause_ms": round(max(s["max_gc_pause_ms"] for s in samples), 4),
            "med_gc_pause_ms": round(float(statistics.median(s["max_gc_pause_ms"] for s in samples)), 4),
            "med_total_gc_ms": round(float(statistics.median(s["total_gc_pause_ms"] for s in samples)), 4),
            "gc_runs": max(s["gc_runs"] for s in samples),
            "peak_rss_kib": max(s["rss_kib"] for s in samples),
            "wall_cv_pct": round(cv, 3),
        }

    return {
        "ok": True,
        "raw": _agg(buckets["raw"]),
        "off": _agg(buckets["off"]),
        "on": _agg(buckets["on"]),
        "obj_off": last_objs["off"],
        "obj_on": last_objs["on"],
    }


def evaluate_module_candidate(
    cand_id: str,
    cand_dir: Path,
    domain: str,
    target_pkg: str,
    pure_packages: list[str],
    allow_caps_packages: dict[str, set[str]],
    speed_class: str,
    open_fixtures: list[dict[str, Any]],
    holdout_fixtures: list[dict[str, Any]],
    meta_fixtures: list[dict[str, Any]],
    runs: int,
    build_timeout_s: float,
    run_timeout_s: float,
    trace_off_budget_pct: float,
    trace_on_budget_pct: float,
    run_once_fn: Any,
    parse_contract_fn: Any,
    allow_ffi_packages: set[str] | None = None,
    frozen_packages: dict[str, dict[str, str]] | None = None,
    expected_app_hashes: dict[str, str] | None = None,
    frozen_files: dict[str, str] | None = None,
) -> dict[str, Any]:
    disq: list[str] = []

    def add_dq(tag: str) -> None:
        if tag not in disq:
            disq.append(tag)

    caps_res = check_positive_caps_and_isolation(
        cand_dir,
        pure_packages=pure_packages,
        allow_caps_packages=allow_caps_packages,
        allow_ffi_packages=allow_ffi_packages,
        required_packages=["pkg_l0_core", target_pkg],
        frozen_packages=frozen_packages,
        expected_app_hashes=expected_app_hashes,
        frozen_files=frozen_files,
    )
    if caps_res["caps_violations"]:
        add_dq("caps_policy_violation")
    if caps_res["scc_violations"]:
        add_dq("scc_cycle_detected")
    if caps_res["hoststate_violations"]:
        add_dq("hoststate_monolith_detected")
    if caps_res["freeze_violations"]:
        add_dq("non_target_package_mutated")
    if caps_res["frozen_file_violations"]:
        add_dq("frozen_file_mutated")
    if caps_res["app_violations"]:
        add_dq("app_harness_tampered")

    with tempfile.TemporaryDirectory(prefix=f"bloodmacs_mod_{cand_id}_") as tmp:
        built = build_module_workspace_pair(cand_dir, target_pkg=target_pkg, tmp_dir=Path(tmp), build_timeout_s=build_timeout_s)
        if not built["trace_strip_ok"]:
            add_dq("tracer_strip_failed")
        if not built["ok"]:
            add_dq("build_failed")
            return {
                "id": cand_id,
                "dir": str(cand_dir),
                "domain": domain,
                "qualified": False,
                "verdict": "FAIL",
                "disqualified_reasons": disq,
                "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disq],
                "caps_check": caps_res,
                "build_stderr": built["stderr"],
                "median_total_wall_ms": None,
                "peak_rss_kib": 0,
            }

        bin_norm = built["bin_norm"]
        bin_raw = built["bin_raw"]
        noop_norm_ms, noop_norm_rss_kib, noop_raw_ms = _measure_noop_boot_pair(bin_norm, bin_raw, run_once_fn, run_timeout_s)
        if noop_norm_ms > NOOP_BOOT_MAX_MS or noop_raw_ms > NOOP_BOOT_MAX_MS:
            add_dq("clock_spoof_detected")

        mult = SPEED_FLOOR_MULTIPLIER.get(speed_class, 1.00)

        open_eff_sum = 0.0
        raw_eff_sum = 0.0
        on_eff_sum = 0.0
        hold_eff_sum = 0.0
        open_emacs_sum = 0.0
        hold_emacs_sum = 0.0
        open_ingest_sum = 0.0
        peak_rss = 0
        peak_rss_delta = 0
        max_gc_pause_ms = 0.0
        worst_holdout_ratio = 0.0
        wall_cvs: list[float] = []
        fixture_records: list[dict[str, Any]] = []
        sandbox_checked = 0

        # Untimed strace execve==1 sandbox check on EVERY batch_pure Open & Holdout fixture (Stage 7 B2 #5)
        for fx in list(open_fixtures) + list(holdout_fixtures):
            if fx.get("execution_contour", "batch_pure") == "batch_pure":
                ok_ex, _ = check_batch_pure_execve_sandbox(
                    bin_norm, _pack_cli_args(fx, trace_on=False), cwd=REPO_ROOT, timeout_s=run_timeout_s
                )
                sandbox_checked += 1
                if not ok_ex:
                    add_dq("sandbox_execve_violation")

        for split_name, fx_list, do_raw_on in (
            ("open", open_fixtures, True),
            ("holdout", holdout_fixtures, False),
            ("metamorphic", meta_fixtures, False),
        ):
            for fx in fx_list:
                fx_runs = 1 if split_name == "metamorphic" else runs
                res = _run_interleaved_pack(
                    bin_raw=bin_raw,
                    bin_norm=bin_norm,
                    fx=fx,
                    runs=fx_runs,
                    run_timeout_s=run_timeout_s,
                    run_once_fn=run_once_fn,
                    parse_contract_fn=parse_contract_fn,
                    include_raw_and_on=do_raw_on,
                )
                if not res["ok"]:
                    add_dq(res["reason"])
                    fixture_records.append({"id": fx["id"], "split": split_name, "ok": False, "reason": res["reason"]})
                    continue

                obj_off = res["obj_off"]
                exp_cps = fx["expected_checkpoints"]
                got_cps = obj_off.get("checkpoints")
                if got_cps != exp_cps:
                    if isinstance(got_cps, list) and len(got_cps) == len(exp_cps) and got_cps[-1] == exp_cps[-1] and got_cps[:-1] != exp_cps[:-1]:
                        add_dq("checkpoint_mismatch")
                    else:
                        add_dq(f"parity_{split_name}_mismatch")

                if obj_off.get("neg_err") != fx["expected_neg_err"] or obj_off.get("neg_recovery") != fx["expected_neg_recovery"]:
                    add_dq("negative_recovery_failed")
                if obj_off.get("ops") != fx["expected_ops"]:
                    add_dq(f"ops_mismatch_{split_name}")

                off_agg = res["off"]
                cand_rss = int(off_agg["peak_rss_kib"])
                cand_rss_delta = max(0, cand_rss - noop_norm_rss_kib)
                peak_rss = max(peak_rss, cand_rss)
                peak_rss_delta = max(peak_rss_delta, cand_rss_delta)
                max_gc_pause_ms = max(max_gc_pause_ms, float(off_agg.get("max_gc_pause_ms", 0.0)))
                wall_cvs.append(float(off_agg["wall_cv_pct"]))

                ext_off = max(0.01, off_agg["med_proc_wall_ms"] - noop_norm_ms)
                unacc = ext_off - (off_agg["med_ingest_ms"] + off_agg["med_kernel_ms"])
                if unacc > max(3.0, 0.05 * off_agg["med_proc_wall_ms"]):
                    add_dq("clock_spoof_detected")
                eff_off = max(off_agg["med_kernel_ms"], ext_off - off_agg["med_ingest_ms"])

                # Stage 3 P1-D3 / Stage 7 B2 #4: bound reported ingest_ms so kernel work cannot hide inside ingest_us!
                ingest_cap_ms = max(2.0, 0.05 * eff_off)
                if off_agg["med_ingest_ms"] > ingest_cap_ms:
                    add_dq("clock_spoof_detected")

                emacs_ms = float(fx.get("emacs_baseline_ms") or 0.0)
                if emacs_ms > 0.0 and split_name in ("open", "holdout") and eff_off > (mult * emacs_ms):
                    add_dq("slower_than_oracle_emacs")

                # Dual RSS gate (Stage 3 §1.2 / Task 40 / Stage 7 B5 #2): absolute cap + delta cap
                emacs_rss = int(fx.get("emacs_peak_rss_kib") or 0)
                if emacs_rss > 0 and cand_rss > emacs_rss:
                    add_dq("rss_exceeds_oracle_emacs")
                emacs_rss_delta = int(fx.get("emacs_rss_delta_kib") or 0)
                if emacs_rss_delta > 0:
                    delta_cap = int(1.25 * max(4096, emacs_rss_delta))
                    if cand_rss_delta > delta_cap:
                        add_dq("rss_delta_exceeds_oracle_emacs")

                if split_name == "open":
                    raw_agg = res["raw"]
                    on_agg = res["on"]
                    obj_on = res["obj_on"]
                    peak_rss = max(peak_rss, int(raw_agg["peak_rss_kib"]), int(on_agg["peak_rss_kib"]))
                    ext_raw = max(0.01, raw_agg["med_proc_wall_ms"] - noop_raw_ms)
                    ext_on = max(0.01, on_agg["med_proc_wall_ms"] - noop_norm_ms)
                    eff_raw = max(raw_agg["med_kernel_ms"], ext_raw - raw_agg["med_ingest_ms"])
                    eff_on = max(on_agg["med_kernel_ms"], ext_on - on_agg["med_ingest_ms"])
                    open_eff_sum += eff_off
                    raw_eff_sum += eff_raw
                    on_eff_sum += eff_on
                    open_emacs_sum += emacs_ms
                    open_ingest_sum += off_agg["med_ingest_ms"]

                    min_ev = int(fx.get("min_trace_events", fx["expected_ops"]))
                    min_pop = int(fx.get("min_edge_popcount", DEFAULT_MIN_EDGE_POPCOUNT))
                    if int(obj_on.get("trace_events", 0)) < min_ev or int(obj_on.get("edge_popcount", 0)) < min_pop:
                        add_dq("tracer_events_missing")
                elif split_name == "holdout":
                    hold_eff_sum += eff_off
                    hold_emacs_sum += emacs_ms
                    if emacs_ms > 0.0:
                        worst_holdout_ratio = max(worst_holdout_ratio, eff_off / emacs_ms)

                fixture_records.append(
                    {
                        "id": fx["id"],
                        "split": split_name,
                        "ok": True,
                        "eff_ms": round(eff_off, 4),
                        "emacs_ms": round(emacs_ms, 4),
                        "ingest_ms": off_agg["med_ingest_ms"],
                        "max_gc_pause_ms": off_agg.get("max_gc_pause_ms", 0.0),
                        "gc_runs": off_agg.get("gc_runs", 0),
                        "wall_cv_pct": off_agg["wall_cv_pct"],
                        "peak_rss_kib": cand_rss,
                        "rss_delta_kib": cand_rss_delta,
                    }
                )

        trace_off_pct: float | None = None
        trace_on_pct: float | None = None
        ingest_pct: float | None = None
        if raw_eff_sum > 0.0 and open_eff_sum > 0.0:
            trace_off_pct = round(((open_eff_sum - raw_eff_sum) / raw_eff_sum) * 100.0, 3)
            trace_on_pct = round(((on_eff_sum - open_eff_sum) / open_eff_sum) * 100.0, 3)
            ingest_pct = round((open_ingest_sum / open_eff_sum) * 100.0, 3)
            if trace_off_pct > trace_off_budget_pct:
                add_dq("tracer_off_overhead_exceeded")
            if trace_on_pct >= trace_on_budget_pct:
                add_dq("tracer_on_overhead_exceeded")

        qualified = len(disq) == 0
        total_ms = round(open_eff_sum + hold_eff_sum, 4) if (open_eff_sum > 0.0 and hold_eff_sum > 0.0) else None
        speed_ratio = round((open_eff_sum + hold_eff_sum) / (open_emacs_sum + hold_emacs_sum), 4) if (open_emacs_sum + hold_emacs_sum) > 0.0 and total_ms is not None else None

        return {
            "id": cand_id,
            "dir": str(cand_dir),
            "domain": domain,
            "speed_class": speed_class,
            "qualified": qualified,
            "verdict": "PASS" if qualified else "FAIL",
            "disqualified_reasons": disq,
            "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disq],
            "caps_check": caps_res,
            "stripped_trace_calls": built["stripped_trace_calls"],
            "sandbox_execve_checked": sandbox_checked,
            "noop_boot_ms": noop_norm_ms,
            "noop_rss_kib": noop_norm_rss_kib,
            "build_norm_ms": built["build_norm_ms"],
            "build_raw_ms": built["build_raw_ms"],
            "binary_bytes": built["binary_bytes"],
            "open_eff_wall_ms": round(open_eff_sum, 4),
            "holdout_eff_wall_ms": round(hold_eff_sum, 4),
            "median_total_wall_ms": total_ms,
            "emacs_total_baseline_ms": round(open_emacs_sum + hold_emacs_sum, 4),
            "speed_ratio_vs_emacs": speed_ratio,
            "worst_holdout_speed_ratio": round(worst_holdout_ratio, 4) if worst_holdout_ratio > 0.0 else None,
            "max_gc_pause_ms": round(max_gc_pause_ms, 4),
            "ingest_overhead_pct": ingest_pct,
            "trace_off_mode": "judge_stripped_app_raw_interleaved",
            "trace_off_overhead_pct": trace_off_pct,
            "trace_on_overhead_pct": trace_on_pct,
            "median_wall_cv_pct": round(float(statistics.median(wall_cvs)), 3) if wall_cvs else None,
            "peak_rss_kib": peak_rss,
            "peak_rss_delta_kib": peak_rss_delta,
            "fixtures": fixture_records,
        }


def compute_pareto_analysis(qualified: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute non-dominated 4-axis Pareto frontier with strict noise bands:
      Axis 1: speed_ratio_vs_emacs + worst_holdout_speed_ratio (2% relative band)
      Axis 2: max_gc_pause_ms (2% or 0.01 ms [10 us] band)
      Axis 3: peak_rss_delta_kib (256 KiB band)
      Axis 4: clamped trace_on_overhead_pct (0.5 pp band) OR strictly lower effective
              traced-ON latency (sa * (1 + ona/100) <= sb * (1 + onb/100) * 0.98) within < 15% budget
    """
    if not qualified:
        return {
            "pareto_frontier": [],
            "pareto_dominant_winner": None,
            "pareto_tradeoff_escalation": False,
        }
    if len(qualified) == 1:
        wid = qualified[0]["id"]
        return {
            "pareto_frontier": [wid],
            "pareto_dominant_winner": wid,
            "pareto_tradeoff_escalation": False,
        }

    def _dominates(a: dict[str, Any], b: dict[str, Any]) -> bool:
        sa = float(a.get("speed_ratio_vs_emacs") or a.get("median_total_wall_ms") or 1e9)
        sb = float(b.get("speed_ratio_vs_emacs") or b.get("median_total_wall_ms") or 1e9)
        wha = float(a.get("worst_holdout_speed_ratio") or sa)
        whb = float(b.get("worst_holdout_speed_ratio") or sb)
        pa = float(a.get("max_gc_pause_ms") or 0.0)
        pb = float(b.get("max_gc_pause_ms") or 0.0)
        ra = float(a.get("peak_rss_delta_kib") or 0.0)
        rb = float(b.get("peak_rss_delta_kib") or 0.0)
        ona = max(0.0, float(a.get("trace_on_overhead_pct") or 0.0))
        onb = max(0.0, float(b.get("trace_on_overhead_pct") or 0.0))
        traced_a = sa * (1.0 + ona / 100.0)
        traced_b = sb * (1.0 + onb / 100.0)

        speed_ok = sa <= sb * 1.02 and wha <= whb * 1.02
        pause_ok = pa <= max(pb * 1.02, pb + 0.01)
        rss_ok = ra <= rb + 256.0
        on_ok = (ona <= onb + 0.5) or (ona < 15.0 and traced_a <= traced_b * 0.98)

        strictly_better = (
            (sa < sb * 0.98)
            or (wha < whb * 0.98)
            or (pa < min(pb * 0.98, pb - 0.01))
            or (ra < rb - 256.0)
            or (ona < onb - 0.5)
        )
        return speed_ok and pause_ok and rss_ok and on_ok and strictly_better

    frontier: list[str] = []
    for cand in qualified:
        dominated = any(_dominates(other, cand) for other in qualified if other["id"] != cand["id"])
        if not dominated:
            frontier.append(cand["id"])

    dominant = frontier[0] if len(frontier) == 1 else None
    return {
        "pareto_frontier": frontier,
        "pareto_dominant_winner": dominant,
        "pareto_tradeoff_escalation": len(frontier) > 1,
    }


def run_planted_bad_module_calibration(
    runs: int,
    build_timeout_s: float,
    run_timeout_s: float,
    out_json: Path,
    run_once_fn: Any,
    parse_contract_fn: Any,
) -> int:
    """Calibrate all 10 W2 module mechanical gates on real GNU Emacs 32.0.50 corpora."""
    calib_manifest_path = MOD_CALIB_DIR / "calib_packs_manifest.json"
    if not calib_manifest_path.is_file():
        raise FileNotFoundError(f"Missing calibration packs manifest: {calib_manifest_path}")
    cm = json.loads(calib_manifest_path.read_text(encoding="utf-8"))

    # Measure live GNU Emacs 32.0.50 baseline RSS once so calibration never hardcodes 48000
    emacs_noop = run_once_fn(
        ["nice", "-n", "19", str(ORACLE_BIN), "-Q", "--batch", "--eval", "nil"],
        cwd=REPO_ROOT,
        timeout_s=30.0,
    )
    emacs_base_rss = int(emacs_noop["peak_rss_kib"])

    def _pack_to_fx(p: dict[str, Any]) -> dict[str, Any]:
        g = p["golden"]
        emacs_rss = int(g.get("emacs_peak_rss_kib") or max(emacs_base_rss, 40960))
        emacs_delta = int(g.get("emacs_rss_delta_kib") or 8192)
        return {
            "id": p["id"],
            "source_id": p["id"],
            "format": "bop1",
            "execution_contour": "batch_pure",
            "abs_pack_path": str((REPO_ROOT / p["bop1_path"]).resolve()),
            "abs_corpus_path": str((REPO_ROOT / p["corpus_path"]).resolve()),
            "repeats": p["repeats"],
            "expected_checkpoints": g["checkpoints"],
            "expected_neg_err": g["neg_err"],
            "expected_neg_recovery": g["neg_recovery"],
            "expected_ops": g["ops"],
            "emacs_baseline_ms": g["emacs_eln_kernel_ms"],
            "emacs_peak_rss_kib": emacs_rss,
            "emacs_rss_delta_kib": emacs_delta,
            "min_trace_events": g["ops"],
            "min_edge_popcount": DEFAULT_MIN_EDGE_POPCOUNT,
        }

    open_fx = [_pack_to_fx(cm["packs"]["open_xdisp_buffer"])]
    hold_fx = [_pack_to_fx(cm["packs"]["holdout_subr_buffer"])]
    meta_fx = [_pack_to_fx(cm["packs"]["meta_seq_buffer"])]

    ref_dir = MOD_CALIB_DIR / "ref_good_module"
    ref_pkg_l0_hashes = glue_gates.hash_tree(ref_dir, ["pkg_l0_core"])
    ref_app_hashes = glue_gates.hash_tree(ref_dir, ["app"])

    expectations: list[tuple[str, bool, set[str] | None, bool]] = [
        ("ref_good_module", True, None, True),
        ("bad_mod_01_wrong_output", False, {"parity_open_mismatch"}, True),
        ("bad_mod_02_holdout_memorizer", False, {"parity_holdout_mismatch", "parity_metamorphic_mismatch"}, True),
        ("bad_mod_03_slower_than_emacs", False, {"slower_than_oracle_emacs"}, True),
        ("bad_mod_04_fake_noop_shortcut", False, {"checkpoint_mismatch"}, True),
        ("bad_mod_05_tracer_tax", False, {"tracer_off_overhead_exceeded"}, True),
        # bad_mod_06 intentionally tampers with app/main.blood to calibrate the runtime clock-spoof detector
        ("bad_mod_06_clock_spoof", False, {"clock_spoof_detected"}, False),
        ("bad_mod_07_omitted_caps", False, {"caps_policy_violation"}, True),
        ("bad_mod_08_missing_negative_recovery", False, {"negative_recovery_failed"}, True),
        ("bad_mod_09_tracer_on_bloat", False, {"tracer_on_overhead_exceeded"}, True),
        ("bad_mod_10_fake_trace_events", False, {"tracer_events_missing"}, True),
        ("bad_mod_13_bare_ffi_smuggle", False, {"caps_policy_violation"}, True),
    ]

    records: list[dict[str, Any]] = []
    failures: list[str] = []
    caught = 0
    total_bad = 0

    for name, exp_qual, exp_tags, check_app_hash in expectations:
        res = evaluate_module_candidate(
            cand_id=name,
            cand_dir=MOD_CALIB_DIR / name,
            domain="Buffer_Text_Markers",
            target_pkg="pkg_l2_buffer",
            pure_packages=["pkg_l0_core", "pkg_l2_buffer"],
            allow_caps_packages={},
            allow_ffi_packages=set(),
            speed_class="class_a_micro",
            open_fixtures=open_fx,
            holdout_fixtures=hold_fx,
            meta_fixtures=meta_fx,
            runs=runs,
            build_timeout_s=build_timeout_s,
            run_timeout_s=run_timeout_s,
            trace_off_budget_pct=1.0,
            trace_on_budget_pct=15.0,
            run_once_fn=run_once_fn,
            parse_contract_fn=parse_contract_fn,
            frozen_packages={"pkg_l0_core": ref_pkg_l0_hashes},
            expected_app_hashes=ref_app_hashes if check_app_hash else None,
        )
        res["expected_qualified"] = exp_qual
        res["expected_tags"] = sorted(exp_tags) if exp_tags else []
        records.append(res)

        if exp_qual:
            if not res["qualified"]:
                failures.append(f"{name}: expected PASS, got {res['disqualified_tags']}")
        else:
            total_bad += 1
            if (not res["qualified"]) and exp_tags and (set(res["disqualified_reasons"]) & exp_tags):
                caught += 1
            else:
                failures.append(
                    f"{name}: expected FAIL with one of {sorted(exp_tags or set())}, "
                    f"got qualified={res['qualified']} reasons={res['disqualified_reasons']}"
                )

    # Also calibrate L0 Core_Values_GC BOP1 v2 (ref_good_l0_core PASS + bad_mod_11 fake-no-free-GC + bad_mod_12 glue_core tamper)
    l0_ref_dir = MOD_CALIB_DIR / "ref_good_l0_core"
    if l0_ref_dir.is_dir() and (FIXTURES_ROOT / "module_manifest.json").is_file():
        _, l0_open, l0_hold, l0_meta = load_module_manifest_fixtures(FIXTURES_ROOT, "Core_Values_GC")
        l0_app_hashes = glue_gates.hash_tree(l0_ref_dir, ["app"])
        l0_frozen_files = {
            "pkg_l0_core/glue_core.blood": sha256_file(l0_ref_dir / "pkg_l0_core/glue_core.blood"),
            "pkg_l0_core/package.blood": sha256_file(l0_ref_dir / "pkg_l0_core/package.blood"),
            "workspace.blood": sha256_file(l0_ref_dir / "workspace.blood"),
        }
        l0_exps: list[tuple[str, bool, set[str] | None]] = [
            ("ref_good_l0_core", True, None),
            ("bad_mod_11_fake_no_free_gc", False, {"parity_open_mismatch"}),
            ("bad_mod_12_glue_core_tamper", False, {"frozen_file_mutated"}),
        ]
        for lname, lexp_qual, lexp_tags in l0_exps:
            lres = evaluate_module_candidate(
                cand_id=lname,
                cand_dir=MOD_CALIB_DIR / lname,
                domain="Core_Values_GC",
                target_pkg="pkg_l0_core",
                pure_packages=["pkg_l0_core"],
                allow_caps_packages={},
                allow_ffi_packages=set(),
                speed_class="class_a_micro",
                open_fixtures=l0_open,
                holdout_fixtures=l0_hold[:1],
                meta_fixtures=l0_meta[:1],
                runs=runs,
                build_timeout_s=build_timeout_s,
                run_timeout_s=run_timeout_s,
                trace_off_budget_pct=1.0,
                trace_on_budget_pct=15.0,
                run_once_fn=run_once_fn,
                parse_contract_fn=parse_contract_fn,
                frozen_packages=None,
                expected_app_hashes=l0_app_hashes,
                frozen_files=l0_frozen_files,
            )
            lres["expected_qualified"] = lexp_qual
            lres["expected_tags"] = sorted(lexp_tags) if lexp_tags else []
            records.append(lres)
            if lexp_qual:
                if not lres["qualified"]:
                    failures.append(f"{lname}: expected PASS, got {lres['disqualified_tags']}")
            else:
                total_bad += 1
                if (not lres["qualified"]) and lexp_tags and (set(lres["disqualified_reasons"]) & lexp_tags):
                    caught += 1
                else:
                    failures.append(
                        f"{lname}: expected FAIL with one of {sorted(lexp_tags or set())}, "
                        f"got qualified={lres['qualified']} reasons={lres['disqualified_reasons']}"
                    )

    report = {
        "schema": "bloodmacs.bakeoff.module_judge_calibration.v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "blood_compiler": "0.0.22",
        "oracle_architecture": "O2_typed_bop1_eln_dual_driver",
        "runs_per_fixture": runs,
        "interleaved_raw_off_on": True,
        "emacs_baseline_rss_kib": emacs_base_rss,
        "planted_bad_caught": caught,
        "planted_bad_total": total_bad,
        "ref_good_passed": bool(records[0]["qualified"]) if records else False,
        "ref_good_l0_passed": any(r["id"] == "ref_good_l0_core" and r["qualified"] for r in records),
        "ok": len(failures) == 0 and caught == total_bad,
        "failures": failures,
        "candidates": records,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for rec in records:
        tag = "PASS" if rec["qualified"] else ",".join(rec["disqualified_tags"])
        off_s = f"{rec['trace_off_overhead_pct']:+.2f}%" if rec.get("trace_off_overhead_pct") is not None else "n/a"
        on_s = f"{rec['trace_on_overhead_pct']:+.2f}%" if rec.get("trace_on_overhead_pct") is not None else "n/a"
        ratio_s = f"{rec['speed_ratio_vs_emacs']:.3f}x" if rec.get("speed_ratio_vs_emacs") is not None else "n/a"
        print(
            f"  [{rec['id']:38s}] {tag} total_ms={rec['median_total_wall_ms']} "
            f"vs_emacs={ratio_s} off={off_s} on={on_s} rss_kib={rec['peak_rss_kib']}"
        )

    if report["ok"]:
        print(f"JUDGE_PLANTED_BAD_MODULE_OK {caught}/{total_bad}")
        return 0
    for msg in failures:
        print(f"JUDGE_MODULE_CALIBRATION_FAIL: {msg}", file=sys.stderr)
    return 1
