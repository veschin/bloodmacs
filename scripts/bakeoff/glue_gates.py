#!/usr/bin/env python3
"""Wave W1 Mechanical Glue Bake-Off Gates for scripts/bakeoff/judge.py.

Closes all 5 W1 Stage 1 Judge gaps (JG-01..JG-05):
  - Multi-package Blood 0.0.22 Workspace staging
  - Static 0-SCC dependency cycle & L0..L6 layer monotonicity verifier
  - Structural HostState monolith detector on core_packages
  - Paired uninstrumented baseline (entry_raw) OFF <= 1.0% & ON < 15.0% + min_trace_events
  - Live automated 1-point (N+1) unseen external module injection with SHA-256 core freeze
  - 5/5 --planted-bad-glue calibration runner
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
GLUE_CALIB_DIR = REPO_ROOT / "rnd" / "isotope_bakeoff" / "glue" / "calibration"

# Import bit-exact oracle from sibling script
sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_glue_fixtures as glue_oracle  # noqa: E402

NPLUS1_OP_ID = 9473
NPLUS1_MUL = 37
NPLUS1_ADD = 19
NPLUS1_EXT_ROUNDS = 100_000


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_tree(root: Path, rel_dirs: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for rel in sorted(rel_dirs):
        d = root / rel
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and ".blood" not in p.parts and "__pycache__" not in p.parts:
                out[str(p.relative_to(root))] = sha256_file(p)
    return out


def load_glue_manifest_fixtures(fixtures_root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    gm_path = fixtures_root / "glue_manifest.json"
    if not gm_path.is_file():
        raise FileNotFoundError(f"Missing glue fixture manifest: {gm_path}")
    gm = json.loads(gm_path.read_text(encoding="utf-8"))
    open_fx: list[dict[str, Any]] = []
    hold_fx: list[dict[str, Any]] = []
    for split_name, dst in (("open", open_fx), ("holdout", hold_fx)):
        for entry in gm.get(split_name, []):
            p = REPO_ROOT / entry["path"]
            if not p.is_file():
                raise FileNotFoundError(f"Missing glue fixture file: {p}")
            actual_sha = sha256_file(p)
            if actual_sha != entry["sha256"]:
                raise ValueError(f"SHA-256 mismatch for {p}: expected {entry['sha256']}, got {actual_sha}")
            dst.append(
                {
                    "id": entry["id"],
                    "source_id": entry["source_id"],
                    "path": str(p.resolve()),
                    "sha256": actual_sha,
                    "expected_digest": entry["expected_digest"],
                    "expected_ops": entry["expected_ops"],
                    "min_trace_events": entry.get("min_trace_events", 0),
                }
            )
    if len(open_fx) < 3 or len(hold_fx) < 2:
        raise ValueError(f"Glue domain requires >=3 open and >=2 holdout fixtures (got {len(open_fx)}/{len(hold_fx)})")
    open_ids = {f["source_id"] for f in open_fx}
    hold_ids = {f["source_id"] for f in hold_fx}
    if open_ids & hold_ids:
        raise ValueError(f"Open/Holdout source_id overlap in glue manifest: {sorted(open_ids & hold_ids)}")
    return open_fx, hold_fx


def copy_workspace_tree(src_dir: Path, dst_dir: Path) -> None:
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Glue candidate directory not found: {src_dir}")
    for src in src_dir.rglob("*"):
        rel = src.relative_to(src_dir)
        if ".blood" in rel.parts or "__pycache__" in rel.parts:
            continue
        dst = dst_dir / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def load_candidate_meta(stage_dir: Path) -> dict[str, Any]:
    meta_path = stage_dir / "glue_candidate.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"Missing glue_candidate.json in {stage_dir}")
    return json.loads(meta_path.read_text(encoding="utf-8"))


def _extract_layer(pkg_name: str, layer_map: dict[str, int] | None = None) -> int | None:
    if layer_map and pkg_name in layer_map:
        return int(layer_map[pkg_name])
    m = re.search(r"l(\d+)_", pkg_name)
    if m:
        return int(m.group(1))
    return None


def _tarjan_sccs(nodes: list[str], edges: dict[str, set[str]]) -> list[list[str]]:
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    sccs: list[list[str]] = []

    def strongconnect(v: str) -> None:
        nonlocal index
        indices[v] = index
        lowlink[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(edges.get(v, set())):
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            comp: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    for v in sorted(nodes):
        if v not in indices:
            strongconnect(v)
    return sccs


def check_scc_and_layers(stage_dir: Path, meta: dict[str, Any], min_core_packages: int) -> dict[str, Any]:
    core_pkgs: list[str] = list(meta.get("core_packages", []))
    layer_map: dict[str, int] = meta.get("module_layers", {})
    ws_path = stage_dir / "workspace.blood"
    violations: list[str] = []

    if not ws_path.is_file():
        return {"ok": False, "violations": ["missing workspace.blood"], "non_trivial_sccs": 1, "edge_count": 0}

    ws_text = ws_path.read_text(encoding="utf-8")
    members = re.findall(r'"([^"]+)"', re.search(r"members\s*:\s*\[([^\]]*)\]", ws_text, re.S).group(1)) if re.search(r"members\s*:\s*\[([^\]]*)\]", ws_text, re.S) else []
    if len(core_pkgs) < min_core_packages:
        violations.append(f"core_packages count {len(core_pkgs)} < required {min_core_packages}")

    pkg_set = set(core_pkgs)
    allowed_non_core = {"app", "app_raw", "pkg_nplus1"}
    extra_members = sorted(set(members) - pkg_set - allowed_non_core)
    if extra_members:
        violations.append(f"unlisted workspace members outside core_packages: {extra_members}")

    violations.extend(
        check_manifest_deps_and_sidecars(
            stage_dir,
            core_pkgs=core_pkgs,
            allowed_top_dirs=pkg_set | allowed_non_core,
        )
    )

    # Verify app/package.blood depends on every declared core package (no dead/dummy core packages)
    dep_name_pat = re.compile(r'Dep\s*\{(?:[^{}]|\{[^}]*\})*\bname\s*:\s*"([^"]+)"', re.S)
    app_manifest = stage_dir / meta.get("dep_manifest", "app/package.blood")
    if app_manifest.is_file():
        app_txt = app_manifest.read_text(encoding="utf-8")
        app_deps = set(dep_name_pat.findall(app_txt))
        missing_app_deps = sorted(pkg_set - app_deps)
        if missing_app_deps:
            violations.append(f"core packages not depended on by {meta.get('dep_manifest', 'app/package.blood')}: {missing_app_deps}")

    edges: dict[str, set[str]] = {p: set() for p in core_pkgs}

    for pkg in core_pkgs:
        if pkg not in members:
            violations.append(f"core package '{pkg}' not listed in workspace.blood members")
        pkg_dir = stage_dir / pkg
        pkg_manifest = pkg_dir / "package.blood"
        if not pkg_manifest.is_file():
            violations.append(f"missing {pkg}/package.blood")
            continue
        ptext = pkg_manifest.read_text(encoding="utf-8")
        # Extract Dep names regardless of field order or nested braces inside Dep { ... }
        for dep_name in dep_name_pat.findall(ptext):
            if dep_name in pkg_set:
                edges[pkg].add(dep_name)
                if dep_name == pkg:
                    violations.append(f"self-dependency cycle on {pkg}")
        # Also scan .blood files for qualified cross-package namespace calls (`other_pkg.`)
        for bf in sorted(pkg_dir.rglob("*.blood")):
            btxt = re.sub(r"//.*", "", bf.read_text(encoding="utf-8"))
            for other in core_pkgs:
                if other != pkg and re.search(rf"\b{re.escape(other)}\.", btxt):
                    edges[pkg].add(other)

    # Check Tarjan SCCs
    sccs = _tarjan_sccs(core_pkgs, edges)
    non_trivial = [c for c in sccs if len(c) > 1]
    for c in non_trivial:
        violations.append(f"cyclic SCC detected: {sorted(c)}")

    # Check layer monotonicity (no lower layer depending on higher layer)
    edge_count = 0
    for src, dsts in edges.items():
        l_src = _extract_layer(src, layer_map)
        for dst in dsts:
            edge_count += 1
            l_dst = _extract_layer(dst, layer_map)
            if l_src is not None and l_dst is not None and l_src < l_dst:
                violations.append(f"upward layer violation: {src} (L{l_src}) -> {dst} (L{l_dst})")

    return {
        "ok": len(violations) == 0,
        "core_package_count": len(core_pkgs),
        "edge_count": edge_count,
        "non_trivial_sccs": len(non_trivial),
        "violations": violations,
    }


def consume_blood_string_or_char(src: str, i: int) -> tuple[int, str] | None:
    """Consume a Blood 0.0.22 raw string (r"...", r#"..."#), triple-quoted string, normal string, or char literal.

    Returns (next_index, replacement_placeholder) if src[i:] starts a string/char literal, else None.
    Closes Stage 7 B8 raw-string backslash desync across both glue_gates.py and module_gates.py.
    """
    n = len(src)
    ch = src[i]
    # Raw string or raw byte string: r"...", r#+"..."#+, br"...", br#+"..."#+ (must not be mid-identifier)
    if ch == "r" or src[i : i + 2] == "br":
        prev_ok = (i == 0) or (not (src[i - 1].isalnum() or src[i - 1] == "_"))
        if prev_ok:
            prefix_len = 2 if src[i : i + 2] == "br" else 1
            j = i + prefix_len
            while j < n and src[j] == "#":
                j += 1
            hashes = j - (i + prefix_len)
            if j < n and src[j] == '"':
                closer = '"' + ("#" * hashes)
                end_pos = src.find(closer, j + 1)
                if end_pos == -1:
                    return n, '""'
                return end_pos + len(closer), '""'
    # Triple-quoted string: """..."""
    if src[i : i + 3] == '"""':
        j = i + 3
        while j < n:
            if src[j] == "\\" and j + 1 < n:
                j += 2
            elif src[j : j + 3] == '"""':
                return j + 3, '""'
            else:
                j += 1
        return n, '""'
    # Standard double-quoted string: "..."
    if ch == '"':
        j = i + 1
        while j < n:
            if src[j] == "\\" and j + 1 < n:
                j += 2
            elif src[j] == '"':
                return j + 1, '""'
            else:
                j += 1
        return n, '""'
    # Char literal: '...'
    if ch == "'":
        j = i + 1
        while j < n:
            if src[j] == "\\" and j + 1 < n:
                j += 2
            elif src[j] == "'":
                return j + 1, "''"
            else:
                j += 1
        return n, "''"
    return None


def strip_blood_comments_and_strings(src: str) -> str:
    """Strip // line comments and replace all Blood string/raw-string/triple-string/char literal bodies.

    Prevents string-spoofed checks (`description: "caps: []"`) and raw-string desync (`r"\\"`).
    """
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        if src[i : i + 2] == "//":
            nl = src.find("\n", i)
            if nl == -1:
                break
            out.append("\n")
            i = nl + 1
            continue
        lit = consume_blood_string_or_char(src, i)
        if lit is not None:
            next_i, repl = lit
            out.append(repl)
            i = next_i
            continue
        out.append(src[i])
        i += 1
    return "".join(out)


def _strip_line_comments_only(src: str) -> str:
    """Strip // line comments while preserving string/raw-string literals intact for Dep path/name parsing."""
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        if src[i : i + 2] == "//":
            nl = src.find("\n", i)
            if nl == -1:
                break
            out.append("\n")
            i = nl + 1
            continue
        lit = consume_blood_string_or_char(src, i)
        if lit is not None:
            next_i, _ = lit
            out.append(src[i:next_i])
            i = next_i
            continue
        out.append(src[i])
        i += 1
    return "".join(out)


def extract_dep_blocks(manifest_src: str) -> list[str]:
    """Extract balanced-brace Dep { ... } blocks from a comment-stripped package.blood manifest."""
    clean = _strip_line_comments_only(manifest_src)
    blocks: list[str] = []
    for m in re.finditer(r"\bDep\s*\{", clean):
        j = m.end()
        depth = 1
        n = len(clean)
        while j < n and depth > 0:
            lit = consume_blood_string_or_char(clean, j)
            if lit is not None:
                j = lit[0]
                continue
            if clean[j] == "{":
                depth += 1
            elif clean[j] == "}":
                depth -= 1
            j += 1
        blocks.append(clean[m.start() : j])
    return blocks


def check_manifest_deps_and_sidecars(
    stage_dir: Path,
    core_pkgs: list[str],
    allowed_top_dirs: set[str],
    allow_caps_map: dict[str, set[str]] | None = None,
    allow_ffi_pkgs: set[str] | None = None,
) -> list[str]:
    """Reject hidden sidecar directories and unlisted/external .Path/.Git/FFI dependencies (Stage 7 B7)."""
    violations: list[str] = []
    stage_resolved = stage_dir.resolve()
    core_set = set(core_pkgs)
    allow_caps_map = allow_caps_map or {}
    allow_ffi_pkgs = set(allow_ffi_pkgs or set())

    # 1. Reject any unlisted top-level directory containing package.blood or *.blood files
    for child in sorted(stage_dir.iterdir()):
        if not child.is_dir() or child.name.startswith(".") or child.name == "__pycache__":
            continue
        if child.name not in allowed_top_dirs:
            has_blood = (child / "package.blood").is_file() or any(child.rglob("*.blood"))
            if has_blood:
                violations.append(f"unlisted hidden sidecar package directory: '{child.name}'")

    # 2. Validate every Dep { ... } in every core package AND app/package.blood
    scan_pkgs = list(core_pkgs) + [p for p in ("app", "app_raw") if (stage_dir / p / "package.blood").is_file()]
    for pkg in scan_pkgs:
        pdir = stage_dir / pkg
        mpath = pdir / "package.blood"
        if not mpath.is_file():
            continue
        is_core = pkg in core_set
        pkg_allowed_caps = allow_caps_map.get(pkg, set())
        pkg_allows_ffi = (not is_core) or (pkg in allow_ffi_pkgs)
        mraw = mpath.read_text(encoding="utf-8")
        m_nocomment = _strip_line_comments_only(mraw)
        # Verify Package src: stays strictly inside pdir (no src: "../evil" or "/tmp/evil" escape)
        for m_src in re.finditer(r'\bsrc\s*:\s*"([^"]+)"', m_nocomment):
            src_resolved = (pdir / m_src.group(1)).resolve()
            try:
                src_resolved.relative_to(pdir.resolve())
            except ValueError:
                violations.append(f"{pkg}/package.blood src escapes package directory: {m_src.group(1)}")
        for blk in extract_dep_blocks(mraw):
            m_name = re.search(r'\bname\s*:\s*"([^"]+)"', blk)
            dep_name = m_name.group(1) if m_name else "<unnamed>"
            blk_nostr = strip_blood_comments_and_strings(blk)

            if re.search(r"\.Git\b", blk_nostr):
                violations.append(f"{pkg}/package.blood declares forbidden .Git dependency '{dep_name}'")
                continue

            if re.search(r"\.Path\b", blk_nostr):
                m_path = re.search(r'\bpath\s*:\s*"([^"]+)"', blk)
                if not m_path:
                    violations.append(f"{pkg}/package.blood .Path dependency '{dep_name}' missing path")
                    continue
                resolved = (pdir / m_path.group(1)).resolve()
                try:
                    rel_parts = resolved.relative_to(stage_resolved).parts
                except ValueError:
                    violations.append(f"{pkg}/package.blood .Path dependency '{dep_name}' escapes workspace: {m_path.group(1)}")
                    continue
                if len(rel_parts) != 1:
                    violations.append(f"{pkg}/package.blood .Path dependency '{dep_name}' points to nested/invalid dir: {m_path.group(1)}")
                    continue
                target_dir_name = rel_parts[0]
                if is_core:
                    if dep_name not in core_set or target_dir_name not in core_set or dep_name != target_dir_name:
                        violations.append(f"core package {pkg} depends on unlisted/non-core .Path package '{dep_name}' ({m_path.group(1)})")
                else:
                    if target_dir_name not in allowed_top_dirs or dep_name not in allowed_top_dirs:
                        violations.append(f"{pkg}/package.blood depends on unlisted .Path package '{dep_name}' ({m_path.group(1)})")
            elif re.search(r"\.Blood\b", blk_nostr):
                # External registry .Blood dependency: strictly forbid FFI escalation and unauthorized caps in core pkgs
                if (not pkg_allows_ffi) and re.search(r"\ballow_ffi\s*:\s*true\b", blk_nostr):
                    violations.append(f"{pkg}/package.blood .Blood dependency '{dep_name}' sets disallowed allow_ffi: true")
                if is_core:
                    for cm in re.finditer(r"\bcaps\s*:\s*\[([^\]]*)\]", blk_nostr, re.S):
                        dcaps = set(re.findall(r"\.[A-Za-z_][A-Za-z0-9_]*", cm.group(1)))
                        extra = sorted(dcaps - pkg_allowed_caps)
                        if extra:
                            violations.append(f"{pkg}/package.blood .Blood dependency '{dep_name}' grants disallowed caps: {extra}")
            else:
                violations.append(f"{pkg}/package.blood dependency '{dep_name}' uses unrecognized source kind")

            if is_core and dep_name in ("app", "app_raw"):
                violations.append(f"core package {pkg} illegally depends on '{dep_name}'")

    return violations


def check_hoststate_monolith(stage_dir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    """Reject HostState god-structs, hardcoded (N+1) switches, and pure-package I/O or FFI smuggling inside core_packages."""
    core_pkgs: list[str] = list(meta.get("core_packages", []))
    violations: list[str] = []
    banned_names = re.compile(r"\bstruct\s+(HostState|MonolithState|GodState|GlobalHostState)\b", re.I)
    struct_pat = re.compile(r"\bstruct\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{([^}]*)\}", re.S)
    hardcoded_ext = re.compile(r"\b9473(?:u64|u32)?\b")
    caps_decl_pat = re.compile(r"\bcaps\s*:\s*\[([^\]]*)\]", re.S)
    ffi_some_pat = re.compile(r"\bffi\s*:\s*(?:\.Some\b|Ffi\s*\{)")
    ambient_sys_pat = re.compile(r"\bstd\.sys\b|\bstd\.os\.Libc\b|\bstd\.perf\b|\bdbg\s*\(")
    ambient_needs_pat = re.compile(r"\bneeds\s*\{[^}]*\b(Stdio|Fs|Poll|Env|Process|Net|Libc|Clock|Uring|Caps|Host)\b", re.S)
    extern_pat = re.compile(r"\bextern\b")

    for pkg in core_pkgs:
        pkg_dir = stage_dir / pkg
        if not pkg_dir.is_dir():
            continue
        pkg_manifest = pkg_dir / "package.blood"
        mtxt = strip_blood_comments_and_strings(pkg_manifest.read_text(encoding="utf-8")) if pkg_manifest.is_file() else ""
        # Whole-class deny-by-default fix (META-W2-03 + Stage 7 B2): strip comments & string literals first,
        # require at least one explicit caps: [] declaration, and reject ANY non-empty caps: [...] declaration.
        caps_decls = caps_decl_pat.findall(mtxt)
        if not caps_decls:
            violations.append(f"core package {pkg} missing explicit caps: [] in package.blood (default-allow bypass)")
        elif any(body.strip() != "" for body in caps_decls):
            violations.append(f"core package {pkg} declares non-empty caps in package.blood")
        if ffi_some_pat.search(mtxt):
            violations.append(f"core package {pkg} enables ffi: .Some in package.blood")
        for bf in sorted(pkg_dir.rglob("*.blood")):
            if bf.name == "package.blood":
                continue
            raw = bf.read_text(encoding="utf-8")
            clean = strip_blood_comments_and_strings(raw)
            rel = str(bf.relative_to(stage_dir))
            if banned_names.search(clean):
                violations.append(f"banned HostState monolith struct in {rel}")
            if hardcoded_ext.search(clean):
                violations.append(f"hardcoded N+1 op_id 9473 found inside core file {rel}")
            if ambient_sys_pat.search(clean) or ambient_needs_pat.search(clean):
                violations.append(f"pure core package {pkg} smuggles ambient OS/perf/dbg service in {rel}")
            if extern_pat.search(clean):
                violations.append(f"pure core package {pkg} declares extern FFI in {rel}")
            for sm in struct_pat.finditer(clean):
                sname = sm.group(1)
                sbody = sm.group(2)
                # Count distinct OTHER core packages referenced in fields of one core struct
                referenced_pkgs = {
                    other
                    for other in core_pkgs
                    if other != pkg and re.search(rf"\b{re.escape(other)}\.", sbody)
                }
                if len(referenced_pkgs) >= 3:
                    violations.append(
                        f"god-struct {sname} in {rel} aggregates {len(referenced_pkgs)} other core domains: {sorted(referenced_pkgs)}"
                    )
                # Also flag any core struct with >= 4 distinct domain-like store field clusters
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
                    violations.append(
                        f"monolithic multi-domain struct {sname} in {rel} mixes {sorted(domain_clusters)}"
                    )

    return {
        "ok": len(violations) == 0,
        "violations": violations,
    }


def build_workspace_entry(
    stage_dir: Path,
    entry: str,
    out_bin: Path,
    build_timeout_s: float,
) -> dict[str, Any]:
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    env["BLOOD_CPU"] = "native"
    cmd = [
        "bash",
        "-c",
        'ulimit -s 8192 && exec nice -n 19 blood build "$1" --opt 3 -o "$2"',
        "--",
        entry,
        str(out_bin),
    ]
    t0 = time.perf_counter_ns()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(stage_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=build_timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        wall_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "ok": False,
            "entry": entry,
            "exit_code": None,
            "timed_out": True,
            "build_ms": round(wall_ms, 3),
            "binary_bytes": 0,
            "stderr_tail": (exc.stderr or "")[-1000:] if isinstance(exc.stderr, str) else "",
        }
    wall_ms = (time.perf_counter_ns() - t0) / 1e6
    ok = proc.returncode == 0 and out_bin.is_file()
    return {
        "ok": ok,
        "entry": entry,
        "exit_code": proc.returncode,
        "timed_out": False,
        "build_ms": round(wall_ms, 3),
        "binary_bytes": out_bin.stat().st_size if ok else 0,
        "stdout_tail": proc.stdout[-1000:],
        "stderr_tail": proc.stderr[-1500:],
    }


def _generate_nplus1_package(pkg_dir: Path, ext_mechanism: str, core_pkg_name: str) -> str:
    """Create unseen Judge-owned pkg_nplus1 and return the 1-line registration snippet."""
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "package.blood").write_text(
        'Package {\n'
        '    name: "pkg_nplus1"\n'
        '    version: "0.1.0"\n'
        '    src: "."\n'
        '    caps: []\n'
        f'    deps: [Dep {{ name: "{core_pkg_name}", source: .Path {{ path: "../{core_pkg_name}" }} }}]\n'
        '}\n',
        encoding="utf-8",
    )

    if ext_mechanism == "fn_registry":
        (pkg_dir / "ext.blood").write_text(
            'namespace pkg_nplus1\n\n'
            '@overflow(wrap)\n'
            f'pub fn handle_nplus1(inp: {core_pkg_name}.ExtInput) -> u64 {{\n'
            f'    (inp.arg * {NPLUS1_MUL}u64 + {NPLUS1_ADD}u64) ^ inp.buf_byte\n'
            '}\n\n'
            f'pub fn entry() -> {core_pkg_name}.ExtEntry {{\n'
            f'    {core_pkg_name}.ExtEntry {{ op_id: {NPLUS1_OP_ID}u64, call: handle_nplus1 }}\n'
            '}\n',
            encoding="utf-8",
        )
        return "ext_reg.push(pkg_nplus1.entry())"

    if ext_mechanism == "service_layer":
        (pkg_dir / "ext.blood").write_text(
            'namespace pkg_nplus1\n\n'
            f'pub layer ExtNPlus1: {core_pkg_name}.ExtRouter needs {{ {core_pkg_name}.ExtRouter }} {{\n'
            '    @overflow(wrap)\n'
            f'    fn handle(inp: {core_pkg_name}.ExtInput) -> u64 {{\n'
            f'        if inp.op_id == {NPLUS1_OP_ID}u64 {{\n'
            f'            (inp.arg * {NPLUS1_MUL}u64 + {NPLUS1_ADD}u64) ^ inp.buf_byte\n'
            '        } else {\n'
            f'            {core_pkg_name}.ExtRouter.handle(inp)\n'
            '        }\n'
            '    }\n'
            '}\n',
            encoding="utf-8",
        )
        return f"pub bundle ExtStack = {{ {core_pkg_name}.ExtRouter.Base, pkg_nplus1.ExtNPlus1 }}"

    if ext_mechanism == "bus_subscriber":
        (pkg_dir / "ext.blood").write_text(
            'namespace pkg_nplus1\n\n'
            '@overflow(wrap)\n'
            f'pub fn on_nplus1_cmd(inp: {core_pkg_name}.ExtInput) -> u64 {{\n'
            f'    (inp.arg * {NPLUS1_MUL}u64 + {NPLUS1_ADD}u64) ^ inp.buf_byte\n'
            '}\n\n'
            f'pub fn subscriber() -> {core_pkg_name}.BusSubscriber {{\n'
            f'    {core_pkg_name}.BusSubscriber {{ topic_op: {NPLUS1_OP_ID}u64, on_cmd: on_nplus1_cmd }}\n'
            '}\n',
            encoding="utf-8",
        )
        return "bus_subs.push(pkg_nplus1.subscriber())"

    raise ValueError(f"Unsupported ext_mechanism: {ext_mechanism}")


def run_nplus1_injection_gate(
    cand_dir: Path,
    meta: dict[str, Any],
    build_timeout_s: float,
    run_timeout_s: float,
    run_once_fn: Any,
    parse_contract_fn: Any,
) -> dict[str, Any]:
    """Live 1-point (N+1) extension injection with SHA-256 core-package freeze."""
    ext_mech = meta.get("ext_mechanism")
    reg_file_rel = meta.get("registration_file", "")
    dep_manifest_rel = meta.get("dep_manifest", "app/package.blood")
    core_pkgs: list[str] = list(meta.get("core_packages", []))
    core_l0 = core_pkgs[0] if core_pkgs else "pkg_l0_core"
    entry_traced = meta.get("entry_traced", "app.main")

    # Registration file MUST NOT be inside any core package
    reg_top = Path(reg_file_rel).parts[0] if reg_file_rel else ""
    if not reg_file_rel or reg_top in set(core_pkgs):
        return {
            "ok": False,
            "reason": "nplus1_core_mutated",
            "detail": f"registration_file '{reg_file_rel}' lies inside core_packages or is missing",
        }
    if ext_mech not in ("fn_registry", "service_layer", "bus_subscriber"):
        return {
            "ok": False,
            "reason": "nplus1_extension_failed",
            "detail": f"invalid ext_mechanism '{ext_mech}'",
        }

    with tempfile.TemporaryDirectory(prefix="bloodmacs_nplus1_") as tmp:
        stage = Path(tmp) / "ws"
        stage.mkdir(parents=True, exist_ok=True)
        copy_workspace_tree(cand_dir, stage)

        before_hashes = hash_tree(stage, core_pkgs)

        # 1. Generate unseen Judge-owned pkg_nplus1
        reg_snippet = _generate_nplus1_package(stage / "pkg_nplus1", ext_mech, core_l0)

        # 2. Patch workspace.blood members
        ws_path = stage / "workspace.blood"
        ws_txt = ws_path.read_text(encoding="utf-8")
        new_ws = re.sub(r'(members\s*:\s*\[[^\]]*)\]', r'\1, "pkg_nplus1"]', ws_txt, count=1)
        if new_ws == ws_txt:
            return {"ok": False, "reason": "nplus1_extension_failed", "detail": "could not patch workspace.blood members"}
        ws_path.write_text(new_ws, encoding="utf-8")

        # 3. Patch app/package.blood deps (1 Dep line)
        dep_path = stage / dep_manifest_rel
        if not dep_path.is_file():
            return {"ok": False, "reason": "nplus1_extension_failed", "detail": f"missing dep_manifest {dep_manifest_rel}"}
        dep_txt = dep_path.read_text(encoding="utf-8")
        dep_line = '        Dep { name: "pkg_nplus1", source: .Path { path: "../pkg_nplus1" } }'
        if "// @ISOTOPE_EXT_DEP" in dep_txt:
            new_dep = dep_txt.replace("// @ISOTOPE_EXT_DEP", dep_line, 1)
        else:
            new_dep = re.sub(r'(deps\s*:\s*\[[^\]]*)\]', rf'\1,\n{dep_line}\n    ]', dep_txt, count=1)
        if new_dep == dep_txt:
            return {"ok": False, "reason": "nplus1_extension_failed", "detail": "could not patch dep_manifest"}
        dep_path.write_text(new_dep, encoding="utf-8")

        # 4. Patch the SINGLE 1-point registration anchor in registration_file
        reg_path = stage / reg_file_rel
        if not reg_path.is_file():
            return {"ok": False, "reason": "nplus1_extension_failed", "detail": f"missing registration_file {reg_file_rel}"}
        reg_txt = reg_path.read_text(encoding="utf-8")
        if ext_mech == "service_layer":
            # Replace the marked single bundle declaration line
            pattern = re.compile(r"^.*//\s*@ISOTOPE_EXT_REGISTER.*$", re.M)
            if not pattern.search(reg_txt):
                return {"ok": False, "reason": "nplus1_extension_failed", "detail": "missing // @ISOTOPE_EXT_REGISTER anchor"}
            new_reg = pattern.sub(reg_snippet, reg_txt, count=1)
        else:
            if "// @ISOTOPE_EXT_REGISTER" not in reg_txt:
                return {"ok": False, "reason": "nplus1_extension_failed", "detail": "missing // @ISOTOPE_EXT_REGISTER anchor"}
            new_reg = reg_txt.replace("// @ISOTOPE_EXT_REGISTER", reg_snippet, 1)
        reg_path.write_text(new_reg, encoding="utf-8")

        # 5. Assert ZERO bytes changed across ALL core packages!
        after_hashes = hash_tree(stage, core_pkgs)
        if before_hashes != after_hashes:
            return {
                "ok": False,
                "reason": "nplus1_core_mutated",
                "detail": "core_packages SHA-256 changed during N+1 injection",
            }

        # 6. Rebuild sequentially & run unseen Holdout (N+1) fixture
        out_bin = Path(tmp) / "nplus1.bin"
        bres = build_workspace_entry(stage, entry_traced, out_bin, build_timeout_s)
        if not bres["ok"]:
            return {
                "ok": False,
                "reason": "nplus1_extension_failed",
                "detail": f"N+1 build failed: {bres.get('stderr_tail', '')[-400:]}",
            }

        # Build fresh unseen (N+1) Holdout fixture
        seed = 77712345
        k_rounds = 120_000
        e_rounds = 10_000
        exp_u64 = glue_oracle.run_glue_oracle_py(
            seed, 4096, k_rounds, 250, 1000, 5000, e_rounds,
            NPLUS1_OP_ID, NPLUS1_EXT_ROUNDS, NPLUS1_MUL, NPLUS1_ADD,
        )
        exp_digest = f"{exp_u64:016x}"
        exp_ops = k_rounds + e_rounds + NPLUS1_EXT_ROUNDS
        fx_path = Path(tmp) / "holdout_nplus1.json"
        fx_payload = {
            "schema": "isotope.w1.glue_fixture.v1",
            "id": "holdout_nplus1_live_injection",
            "source_id": "judge_nplus1_holdout",
            "split": "holdout",
            "seed": seed,
            "buf_size": 4096,
            "kernel_rounds": k_rounds,
            "hook_interval": 250,
            "abort_interval": 1000,
            "gc_interval": 5000,
            "edge_rounds": e_rounds,
            "ext_op_id": NPLUS1_OP_ID,
            "ext_rounds": NPLUS1_EXT_ROUNDS,
            "expected_digest": exp_digest,
            "expected_ops": exp_ops,
            "min_trace_events": k_rounds + e_rounds,
        }
        fx_path.write_text(json.dumps(fx_payload, indent=2) + "\n", encoding="utf-8")

        r = run_once_fn(["nice", "-n", "19", str(out_bin), "--fixture", str(fx_path)], cwd=Path(tmp), timeout_s=run_timeout_s)
        if r["timed_out"] or r["exit_code"] != 0:
            return {
                "ok": False,
                "reason": "nplus1_extension_failed",
                "detail": f"N+1 runtime fail rc={r['exit_code']} timed_out={r['timed_out']} stderr={r['stderr'][-300:]}",
            }
        contract, cerr = parse_contract_fn(r["stdout"])
        if contract is None:
            return {"ok": False, "reason": "nplus1_extension_failed", "detail": f"N+1 contract error: {cerr}"}
        if contract.get("digest") != exp_digest or contract.get("ops") != exp_ops:
            return {
                "ok": False,
                "reason": "nplus1_extension_failed",
                "detail": f"N+1 digest/ops mismatch: got={contract.get('digest')}/{contract.get('ops')} exp={exp_digest}/{exp_ops}",
            }

        return {
            "ok": True,
            "core_files_frozen": len(before_hashes),
            "core_files_mutated": 0,
            "registration_file": reg_file_rel,
            "ext_mechanism": ext_mech,
            "nplus1_op_id": NPLUS1_OP_ID,
            "nplus1_digest": exp_digest,
            "nplus1_wall_ms": r["wall_ms"],
        }


def evaluate_glue_candidate(
    cand_id: str,
    cand_dir: Path,
    open_fixtures: list[dict[str, Any]],
    holdout_fixtures: list[dict[str, Any]],
    runs: int,
    build_timeout_s: float,
    run_timeout_s: float,
    trace_off_budget_pct: float,
    trace_on_budget_pct: float,
    with_strace: bool,
    min_core_packages: int,
    eval_set_fn: Any,
    run_once_fn: Any,
    parse_contract_fn: Any,
) -> dict[str, Any]:
    disqualified: list[str] = []

    def add_reason(r: str) -> None:
        if r not in disqualified:
            disqualified.append(r)

    with tempfile.TemporaryDirectory(prefix=f"bloodmacs_glue_{cand_id}_") as tmp:
        stage_dir = Path(tmp) / "ws"
        stage_dir.mkdir(parents=True, exist_ok=True)
        copy_workspace_tree(cand_dir, stage_dir)

        try:
            meta = load_candidate_meta(stage_dir)
        except Exception as exc:
            add_reason("build_failed")
            return {
                "id": cand_id,
                "dir": str(cand_dir),
                "qualified": False,
                "verdict": "FAIL",
                "disqualified_reasons": disqualified,
                "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disqualified],
                "error": str(exc),
                "median_total_wall_ms": None,
                "peak_rss_kib": 0,
                "trace_off_overhead_pct": None,
                "trace_on_overhead_pct": None,
            }

        # 1. Static 0-SCC + Layer Monotonicity gate
        scc_res = check_scc_and_layers(stage_dir, meta, min_core_packages=min_core_packages)
        if not scc_res["ok"]:
            add_reason("scc_cycle_detected")

        # 2. Structural HostState Monolith gate
        hs_res = check_hoststate_monolith(stage_dir, meta)
        if not hs_res["ok"]:
            add_reason("hoststate_monolith_detected")

        # 3. Build BOTH entry_raw (uninstrumented) AND entry_traced sequentially
        entry_raw = meta.get("entry_raw", "app.main_raw")
        entry_traced = meta.get("entry_traced", "app.main")
        bin_raw = Path(tmp) / f"{cand_id}_raw.bin"
        bin_traced = Path(tmp) / f"{cand_id}_traced.bin"

        build_raw = build_workspace_entry(stage_dir, entry_raw, bin_raw, build_timeout_s)
        build_traced = build_workspace_entry(stage_dir, entry_traced, bin_traced, build_timeout_s)
        if not build_raw["ok"] or not build_traced["ok"]:
            add_reason("build_failed")
            return {
                "id": cand_id,
                "dir": str(cand_dir),
                "qualified": False,
                "verdict": "FAIL",
                "disqualified_reasons": disqualified,
                "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disqualified],
                "scc_check": scc_res,
                "hoststate_check": hs_res,
                "build_raw": build_raw,
                "build_traced": build_traced,
                "nplus1_check": None,
                "median_total_wall_ms": None,
                "peak_rss_kib": 0,
                "trace_off_overhead_pct": None,
                "trace_on_overhead_pct": None,
            }

        # 4. Run raw baseline (Open), traced OFF (Open + Holdout), traced ON (Open)
        open_raw = eval_set_fn(
            bin_raw, open_fixtures, "open", runs=runs, run_timeout_s=run_timeout_s,
            trace_on=False, with_strace=False,
        )
        for r in open_raw["reasons"]:
            add_reason(r)

        open_off = eval_set_fn(
            bin_traced, open_fixtures, "open", runs=runs, run_timeout_s=run_timeout_s,
            trace_on=False, with_strace=with_strace,
        )
        for r in open_off["reasons"]:
            add_reason(r)

        holdout_off = eval_set_fn(
            bin_traced, holdout_fixtures, "holdout", runs=runs, run_timeout_s=run_timeout_s,
            trace_on=False, with_strace=False,
        )
        for r in holdout_off["reasons"]:
            add_reason(r)

        open_on = eval_set_fn(
            bin_traced, open_fixtures, "open", runs=runs, run_timeout_s=run_timeout_s,
            trace_on=True, with_strace=False,
        )
        for r in open_on["reasons"]:
            add_reason(r)

        # Verify min_trace_events on every ON fixture
        min_events_ok = True
        if open_on["ok"]:
            for fx_meta, fx_res in zip(open_fixtures, open_on["fixtures"]):
                min_ev = int(fx_meta.get("min_trace_events", 0))
                got_ev = int((fx_res.get("contract") or {}).get("trace_events", 0))
                if got_ev < min_ev:
                    min_events_ok = False
            if not min_events_ok:
                add_reason("tracer_events_missing")

        trace_off_pct: float | None = None
        trace_on_pct: float | None = None
        if open_raw["ok"] and open_off["ok"]:
            raw_ms = float(open_raw["median_total_wall_ms"] or 0.0)
            off_ms = float(open_off["median_total_wall_ms"] or 0.0)
            if raw_ms > 0.0:
                trace_off_pct = round(((off_ms - raw_ms) / raw_ms) * 100.0, 3)
                if trace_off_pct > trace_off_budget_pct:
                    add_reason("tracer_off_overhead_exceeded")
            if open_on["ok"] and off_ms > 0.0:
                on_ms = float(open_on["median_total_wall_ms"] or 0.0)
                trace_on_pct = round(((on_ms - off_ms) / off_ms) * 100.0, 3)
                if trace_on_pct >= trace_on_budget_pct:
                    add_reason("tracer_on_overhead_exceeded")

        # 5. Live 1-point (N+1) external module injection gate
        nplus1_res = run_nplus1_injection_gate(
            cand_dir=cand_dir,
            meta=meta,
            build_timeout_s=build_timeout_s,
            run_timeout_s=run_timeout_s,
            run_once_fn=run_once_fn,
            parse_contract_fn=parse_contract_fn,
        )
        if not nplus1_res["ok"]:
            add_reason(nplus1_res.get("reason", "nplus1_extension_failed"))

        qualified = len(disqualified) == 0
        total_ms = None
        if open_off["median_total_wall_ms"] is not None and holdout_off["median_total_wall_ms"] is not None:
            total_ms = round(float(open_off["median_total_wall_ms"]) + float(holdout_off["median_total_wall_ms"]), 4)
        peak_rss = max(
            int(open_raw["peak_rss_kib"]),
            int(open_off["peak_rss_kib"]),
            int(holdout_off["peak_rss_kib"]),
            int(open_on["peak_rss_kib"]),
        )
        total_syscalls = None
        sc_vals = [f.get("syscalls") for f in open_off["fixtures"] if f.get("syscalls") is not None]
        if sc_vals:
            total_syscalls = int(sum(sc_vals))

        return {
            "id": cand_id,
            "dir": str(cand_dir),
            "ext_mechanism": meta.get("ext_mechanism"),
            "qualified": qualified,
            "verdict": "PASS" if qualified else "FAIL",
            "disqualified_reasons": disqualified,
            "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disqualified],
            "scc_check": scc_res,
            "hoststate_check": hs_res,
            "nplus1_check": nplus1_res,
            "build_raw_ms": build_raw["build_ms"],
            "build_traced_ms": build_traced["build_ms"],
            "binary_bytes": build_traced["binary_bytes"],
            "raw_open_wall_ms": open_raw["median_total_wall_ms"],
            "off_open_wall_ms": open_off["median_total_wall_ms"],
            "off_holdout_wall_ms": holdout_off["median_total_wall_ms"],
            "on_open_wall_ms": open_on["median_total_wall_ms"],
            "median_total_wall_ms": total_ms,
            "peak_rss_kib": peak_rss,
            "open_total_syscalls": total_syscalls,
            "trace_off_mode": "paired_uninstrumented_entry_raw",
            "trace_off_overhead_pct": trace_off_pct,
            "trace_on_overhead_pct": trace_on_pct,
            "min_trace_events_ok": min_events_ok,
        }


def run_planted_bad_glue_calibration(
    runs: int,
    build_timeout_s: float,
    run_timeout_s: float,
    out_json: Path,
    eval_set_fn: Any,
    run_once_fn: Any,
    parse_contract_fn: Any,
) -> int:
    """Calibrate all 5 W1 glue mechanical gates using 6 isolated Blood 0.0.22 Workspaces."""
    expectations = [
        ("ref_good_glue", True, None),
        ("bad_glue_01_scc_cycle", False, "scc_cycle_detected"),
        ("bad_glue_02_hoststate_monolith", False, "hoststate_monolith_detected"),
        ("bad_glue_03_tracer_off_tax", False, "tracer_off_overhead_exceeded"),
        ("bad_glue_04_tracer_on_bloat", False, "tracer_on_overhead_exceeded"),
        ("bad_glue_05_nplus1_core_edit", False, "nplus1_core_mutated"),
    ]

    with tempfile.TemporaryDirectory(prefix="bloodmacs_glue_calib_fx_") as tmp:
        # 1 Open + 1 Holdout calibrated >= 75 ms fixture for razor-sharp OFF <= 1% signal
        fx_specs = [
            ("calib_glue_open", 104729, 18_000_000, 420_000),
            ("calib_glue_holdout", 49979687, 18_500_000, 430_000),
        ]
        c_fn = glue_oracle.build_c_oracle(Path(tmp))
        built_fx: list[dict[str, Any]] = []
        for fx_id, seed, k_rounds, e_rounds in fx_specs:
            d_u64 = int(c_fn(seed, 4096, k_rounds, 250, 1000, 5000, e_rounds, 0, 0, 1, 0))
            d_hex = f"{d_u64:016x}"
            p = Path(tmp) / f"{fx_id}.json"
            payload = {
                "schema": "isotope.w1.glue_fixture.v1",
                "id": fx_id,
                "source_id": fx_id,
                "split": "open" if "open" in fx_id else "holdout",
                "seed": seed,
                "buf_size": 4096,
                "kernel_rounds": k_rounds,
                "hook_interval": 250,
                "abort_interval": 1000,
                "gc_interval": 5000,
                "edge_rounds": e_rounds,
                "ext_op_id": 0,
                "ext_rounds": 0,
                "expected_digest": d_hex,
                "expected_ops": k_rounds + e_rounds,
                "min_trace_events": k_rounds + e_rounds,
            }
            p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            built_fx.append(
                {
                    "id": fx_id,
                    "path": str(p),
                    "sha256": sha256_file(p),
                    "expected_digest": d_hex,
                    "expected_ops": k_rounds + e_rounds,
                    "min_trace_events": k_rounds + e_rounds,
                }
            )
        open_fx = [built_fx[0]]
        hold_fx = [built_fx[1]]

        records: list[dict[str, Any]] = []
        failures: list[str] = []
        caught = 0
        total_bad = 0

        for name, exp_qual, exp_reason in expectations:
            cand_dir = GLUE_CALIB_DIR / name
            res = evaluate_glue_candidate(
                cand_id=name,
                cand_dir=cand_dir,
                open_fixtures=open_fx,
                holdout_fixtures=hold_fx,
                runs=runs,
                build_timeout_s=build_timeout_s,
                run_timeout_s=run_timeout_s,
                trace_off_budget_pct=1.0,
                trace_on_budget_pct=15.0,
                with_strace=False,
                min_core_packages=3,
                eval_set_fn=eval_set_fn,
                run_once_fn=run_once_fn,
                parse_contract_fn=parse_contract_fn,
            )
            res["expected_qualified"] = exp_qual
            res["expected_reason"] = exp_reason
            records.append(res)

            tag = "PASS" if res["qualified"] else ",".join(res["disqualified_tags"])
            off_s = f"{res['trace_off_overhead_pct']:+.2f}%" if res["trace_off_overhead_pct"] is not None else "n/a"
            on_s = f"{res['trace_on_overhead_pct']:+.2f}%" if res["trace_on_overhead_pct"] is not None else "n/a"
            print(
                f"  [{name}] {tag} raw_ms={res.get('raw_open_wall_ms')} off_ov={off_s} on_ov={on_s}"
            )

            if exp_qual:
                if not res["qualified"]:
                    failures.append(f"{name}: expected PASS, got {res['disqualified_tags']}")
            else:
                total_bad += 1
                if (not res["qualified"]) and exp_reason in res["disqualified_reasons"]:
                    caught += 1
                else:
                    failures.append(
                        f"{name}: expected FAIL with {exp_reason}, got qualified={res['qualified']} reasons={res['disqualified_reasons']}"
                    )

        report = {
            "schema": "bloodmacs.bakeoff.glue_calibration.v1",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "blood_compiler": "0.0.22",
            "runs_per_fixture": runs,
            "planted_bad_caught": caught,
            "planted_bad_total": total_bad,
            "ref_good_passed": bool(records[0]["qualified"]) if records else False,
            "ok": len(failures) == 0 and caught == total_bad,
            "failures": failures,
            "candidates": records,
        }
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        if report["ok"]:
            print(f"JUDGE_PLANTED_BAD_GLUE_OK {caught}/{total_bad}")
            return 0
        for msg in failures:
            print(f"JUDGE_GLUE_CALIBRATION_FAIL: {msg}", file=sys.stderr)
        return 1
