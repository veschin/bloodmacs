#!/usr/bin/env python3
"""Frozen mechanical judge for V4 Isotope architecture, research, and PoCs.

Enforces zero-hallucination substantive citations, honest full-workspace
denominators (all 152 emacs/src/*.c; all 5 Bloodmacs workspace packages),
reproducible vanilla profiles, live d2-server /audit + visual audit SHA-256,
real Markdown table-row validation, and bias-free E3 structural gates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
D2_SERVER = os.environ.get("D2_SERVER", "http://localhost:3333")
MANIFEST_PATH = ROOT / "docs/contracts/arch_vnext_judge_manifest.json"

CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")
PRIVATE_PATH_RE = re.compile(r"(?:/home/[A-Za-z0-9_.-]+|/Users/[A-Za-z0-9_.-]+)")
PERSONAL_LEAK_RE = re.compile(r"\b(?:spc_spc_metabase|bdoom_sync|bdoom_run|bdoom)\b", re.I)
PLACEHOLDER_RE = re.compile(
    r"\b(?:TBD|TODO|FIXME|to be determined|coming soon|lorem ipsum)\b", re.I
)
CITATION_RE = re.compile(
    r"`([A-Za-z0-9_./-]+\.(?:c|h|el|blood|py|yaml|yml|json|md|feature|toml)):(\d+)(?:-(\d+))?`"
)
SVG_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+\.svg)\)")
H2_RE = re.compile(r"^##\s+(.+?)\s*$", re.M)
TABLE_SEP_RE = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$", re.M)
TABLE_ROW_RE = re.compile(r"^\|.+\|\s*$", re.M)
COMMENT_ONLY_RE = re.compile(r"^\s*(?://|#|/\*|\*|\*/|;|--)")

DOC_SPECS: dict[str, dict[str, Any]] = {
    # ---------------- EPIC 1: As-Is GNU Emacs 32.0.50 ----------------
    "docs/arch/vnext/01-as-is-emacs/00-overview.md": {
        "epic": "E1",
        "min_lines": 110,
        "min_tables": 3,
        "min_citations": 10,
        "required_h2": [
            "System Scope and Full Denominator",
            "Outer Chemistry vs Legacy C Nucleus",
            "Building Block View (C4)",
            "Cross-Domain Seams and Platform Gaps",
            "Structural Bottlenecks",
        ],
        "required_svgs": [
            "diagrams/emacs-c4-l1-context.svg",
            "diagrams/emacs-c4-l2-layers.svg",
            "diagrams/emacs-c4-l3-domains.svg",
        ],
        "special": "e1_overview",
    },
    "docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md": {
        "epic": "E1",
        "min_lines": 140,
        "min_tables": 4,
        "min_citations": 20,
        "citation_prefix": "emacs/",
        "required_h2": [
            "Scope and Domain Coverage (M1, M2, M3, M7)",
            "Outer Chemistry (Mandatory Compatibility Surface)",
            "Legacy C Nucleus (Replaceable Internals)",
            "State Machines, Memory, and Execution Flows",
            "Failure, Signal, Quit, and GC Semantics",
            "Structural Bottlenecks",
        ],
        "required_svgs": ["diagrams/emacs-core-runtime-os.svg"],
    },
    "docs/arch/vnext/01-as-is-emacs/02-ui-redisplay-platforms.md": {
        "epic": "E1",
        "min_lines": 140,
        "min_tables": 4,
        "min_citations": 20,
        "citation_prefix": "emacs/",
        "required_h2": [
            "Scope and Domain Coverage (M4, M5, M6, M8)",
            "Outer Chemistry (Mandatory Compatibility Surface)",
            "Legacy C Nucleus and Platform Adapters",
            "Command Loop, Redisplay, and Backend Flows",
            "Failure, Re-entrancy, and Quit Semantics",
            "Structural Bottlenecks",
        ],
        "required_svgs": ["diagrams/emacs-ui-redisplay-flow.svg"],
    },
    # ---------------- EPIC 2: As-Is Bloodmacs & Platform Boundary ----------------
    "docs/arch/vnext/02-as-is-bloodmacs/00-overview.md": {
        "epic": "E2",
        "min_lines": 120,
        "min_tables": 4,
        "min_citations": 12,
        "required_h2": [
            "Workspace Scope and Package Inventory",
            "Building Block View (C4)",
            "Reproducible Performance and Memory Baseline",
            "Blood 0.0.22 Reality Check",
            "Platform Boundary (fLP and P4+ Vectors)",
            "Ranked Bottleneck Ledger (B01-B10)",
        ],
        "required_svgs": [
            "diagrams/bloodmacs-c4-l1-context.svg",
            "diagrams/bloodmacs-c4-l2-containers.svg",
            "diagrams/bloodmacs-c4-l3-modules.svg",
        ],
        "special": "e2_overview",
    },
    "docs/arch/vnext/02-as-is-bloodmacs/01-engine-compiler-bootstrap-forensics.md": {
        "epic": "E2",
        "min_lines": 140,
        "min_tables": 4,
        "min_citations": 20,
        "required_h2": [
            "Scope (core/runtime, core/compiler, compiler, vm, bootstrap, core/editor, core/text)",
            "Data Layout, Memory, and Blood 0.0.22 Reality",
            "Execution Pipeline, JIT Boundaries, and Bootstrap Load",
            "Text, Search, and SIMD Reality",
            "Measured Profiles and Root Causes",
            "Subsystem Disposition",
        ],
        "required_svgs": ["diagrams/bloodmacs-engine-pipeline.svg"],
    },
    "docs/arch/vnext/02-as-is-bloodmacs/02-ui-os-abi-platform-forensics.md": {
        "epic": "E2",
        "min_lines": 140,
        "min_tables": 4,
        "min_citations": 20,
        "required_h2": [
            "Scope (core/ui, core/os, core/abi, core/libs, cli, flp boundary)",
            "Command Loop, Preemption, Display, and Backends",
            "OS I/O, Process, Scheduler, and C-Bridge Forensics",
            "Platform Integration Boundary (fLP and 6 Vectors)",
            "Measured Profiles and Root Causes",
            "Subsystem Disposition",
        ],
        "required_svgs": ["diagrams/bloodmacs-ui-os-platform.svg"],
    },
    # ---------------- STAGE R1: Comparative Research & Learning PoCs ----------------
    "docs/arch/vnext/03-research-and-pocs/01-sota-architecture-research.md": {
        "epic": "R1",
        "min_lines": 110,
        "min_tables": 3,
        "min_citations": 5,
        "required_h2": [
            "Research Questions Mapped to As-Is Bottlenecks",
            "VM Execution, Cold Startup, and FFI Boundaries",
            "Text Representation, Incremental Display, and Concurrency",
            "Isolating Legacy Compatibility Layers and Sandboxed Extensions",
            "Synthesis: Proven Patterns and Anti-Patterns for Isotope",
        ],
        "required_svgs": [],
    },
    "docs/arch/vnext/03-research-and-pocs/02-blood-learning-pocs.md": {
        "epic": "R1",
        "min_lines": 110,
        "min_tables": 3,
        "min_citations": 8,
        "required_h2": [
            "Experimental Setup and Methodology",
            "PoC-1: Raw-Byte String Representation vs UTF-8 str",
            "PoC-2: Generational Nursery and Arena vs Full-Slab Sweep",
            "PoC-3: Direct Dispatch, Inline Unwind, and VM Edge-Bitmap",
            "PoC-4: Multi-Core PoolTasks, CoW Buffer, SIMD, and SoA",
            "Measured Decision Matrix for Isotope Design",
        ],
        "required_svgs": [],
        "special": "r1_pocs",
    },
    # ---------------- EPIC 3: To-Be Isotope (Bias-Free, Owner-Gated) ----------------
    "docs/arch/vnext/04-to-be-isotope/00-overview.md": {
        "epic": "E3",
        "min_lines": 120,
        "min_tables": 3,
        "min_citations": 8,
        "required_h2": [
            "Product Vision, Scope, and Naming",
            "Isotope Core vs Emacs Compatibility Boundary",
            "Platform Integration (fLP and P4+ Vectors)",
            "Cross-Platform Architecture (Linux, macOS, Windows)",
            "Building Block View (C4)",
            "Quality Budgets and Risks",
        ],
        "required_svgs": [
            "diagrams/isotope-c4-l1-context.svg",
            "diagrams/isotope-c4-l2-containers.svg",
            "diagrams/isotope-c4-l3-components.svg",
        ],
    },
    "docs/arch/vnext/04-to-be-isotope/01-adr-catalog.md": {
        "epic": "E3",
        "min_lines": 200,
        "min_tables": 2,
        "min_citations": 8,
        "required_h2": [],
        "required_svgs": [],
        "special": "e3_adrs",
    },
    "docs/arch/vnext/04-to-be-isotope/02-migration-roadmap.md": {
        "epic": "E3",
        "min_lines": 100,
        "min_tables": 3,
        "min_citations": 6,
        "required_h2": [
            "Evidence-Backed Wave Strategy",
            "Cross-Epic Traceability Matrix",
            "Stop-Conditions and Rollback Gates",
        ],
        "required_svgs": [],
        "special": "e3_roadmap",
    },
}

ADR_REQUIRED_H3 = [
    "Context",
    "Decision",
    "Rejected Alternatives",
    "Compatibility Invariants",
    "Target Metrics",
    "Failure and Invalidation Modes",
    "PoC Verification Command",
    "Risks and Rollback",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_d2_live(d2_path: Path, is_c4: bool) -> tuple[bool, str]:
    src = d2_path.read_text(encoding="utf-8")
    params: dict[str, str] = {"d2": src}
    if is_c4:
        params["style"] = "c4"
        params["auto-trace"] = "true"
        params["best-seed"] = "true"
    elif "layout: sequence" not in src:
        params["best-seed"] = "true"
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(f"{D2_SERVER}/audit", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return False, f"d2-server /audit error for {d2_path.name}: {exc}"
    if not body.get("ok", False):
        defects = body.get("defects") or body.get("errors") or body
        return False, f"d2 /audit FAILED for {d2_path.name}: {json.dumps(defects)[:300]}"
    return True, "ok"


def check_manifest(root: Path = ROOT) -> list[str]:
    errs: list[str] = []
    mpath = root / "docs/contracts/arch_vnext_judge_manifest.json"
    if not mpath.is_file():
        return [f"[MANIFEST] missing {mpath}"]
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    for rel, expected in manifest.get("files", {}).items():
        fp = root / rel
        if not fp.is_file():
            errs.append(f"[MANIFEST] missing frozen file: {rel}")
            continue
        actual = sha256_file(fp)
        if actual != expected:
            errs.append(
                f"[MANIFEST] frozen judge tamper detected in {rel}: "
                f"expected {expected[:12]}, got {actual[:12]}"
            )
    return errs


def verify_citations(
    text: str, root: Path, min_count: int, prefix: str | None = None
) -> tuple[list[str], int]:
    errs: list[str] = []
    file_lines_cache: dict[Path, list[str]] = {}
    valid_refs: set[str] = set()
    prefixed_refs: set[str] = set()

    for m in CITATION_RE.finditer(text):
        rel, start_s, end_s = m.group(1), m.group(2), m.group(3)
        start = int(start_s)
        end = int(end_s) if end_s else start
        fp = root / rel
        if not fp.is_file():
            errs.append(f"[CITATION] non-existent file cited: `{rel}:{start_s}`")
            continue
        if fp not in file_lines_cache:
            file_lines_cache[fp] = fp.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = file_lines_cache[fp]
        max_line = len(lines)
        if start < 1 or end < start or end > max_line:
            errs.append(
                f"[CITATION] out-of-bounds line range `{rel}:{start}-{end}` (file has {max_line} lines)"
            )
            continue
        window = lines[start - 1 : end]
        substantive = [
            ln for ln in window if ln.strip() and not COMMENT_ONLY_RE.match(ln)
        ]
        if not substantive:
            errs.append(
                f"[CITATION] non-substantive (blank/comment-only) citation `{rel}:{start}-{end}`"
            )
            continue
        key = f"{rel}:{start}-{end}"
        valid_refs.add(key)
        if prefix and rel.startswith(prefix):
            prefixed_refs.add(key)

    if len(valid_refs) < min_count:
        errs.append(
            f"[CITATION] insufficient live-verified substantive citations: "
            f"{len(valid_refs)} < required {min_count}"
        )
    if prefix and len(prefixed_refs) < max(5, min_count // 2):
        errs.append(
            f"[CITATION] insufficient `{prefix}*` citations: "
            f"{len(prefixed_refs)} < required {max(5, min_count // 2)}"
        )
    return errs, len(valid_refs)


def check_diagrams_for_doc(
    doc_path: Path, text: str, required_svgs: list[str], skip_d2_server: bool = False
) -> list[str]:
    errs: list[str] = []
    doc_dir = doc_path.parent
    linked_svgs = set(SVG_LINK_RE.findall(text))
    for req_svg in required_svgs:
        if req_svg not in linked_svgs:
            errs.append(f"[DIAGRAM] required SVG not embedded/linked: {req_svg}")

    all_svgs = sorted(linked_svgs | set(required_svgs))
    if not all_svgs:
        return errs

    for rel_svg in all_svgs:
        svg_path = doc_dir / rel_svg
        d2_path = svg_path.with_suffix(".d2")
        per_audit_path = d2_path.with_name(f"{d2_path.stem}.visual_audit.json")
        if not svg_path.is_file() or svg_path.stat().st_size < 200:
            errs.append(f"[DIAGRAM] missing or empty SVG: {svg_path}")
        if not d2_path.is_file() or d2_path.stat().st_size < 40:
            errs.append(f"[DIAGRAM] missing or empty D2 source: {d2_path}")
            continue
        is_c4 = "-c4-" in d2_path.name
        if not skip_d2_server:
            ok, msg = audit_d2_live(d2_path, is_c4=is_c4)
            if not ok:
                errs.append(f"[DIAGRAM] {msg}")
        actual_sha = sha256_file(d2_path)
        if not per_audit_path.is_file():
            errs.append(f"[DIAGRAM] missing visual audit record: {per_audit_path.name}")
            continue
        try:
            entry = json.loads(per_audit_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errs.append(f"[DIAGRAM] malformed {per_audit_path.name}: {exc}")
            continue
        if entry.get("d2_sha256") != actual_sha:
            errs.append(
                f"[DIAGRAM] stale visual audit for {d2_path.name}: re-render PNG and inspect"
            )
        checks = entry.get("checks_performed")
        if not isinstance(checks, list) or len(checks) < 2 or any(len(str(c).strip()) < 10 for c in checks):
            errs.append(
                f"[DIAGRAM] {d2_path.name} visual audit requires >= 2 concrete checks_performed (>=10 chars each)"
            )
    return errs


def extract_table_rows(text: str) -> list[str]:
    rows = []
    for m in TABLE_ROW_RE.finditer(text):
        row = m.group(0).strip()
        if TABLE_SEP_RE.match(row):
            continue
        rows.append(row)
    return rows


def check_special(special: str, text: str, root: Path) -> list[str]:
    errs: list[str] = []
    rows = extract_table_rows(text)

    if special == "e1_overview":
        digest_path = root / "artifacts/audit/emacs32_arch_digest.json"
        if not digest_path.is_file():
            return [f"[E1_OVERVIEW] missing digest: {digest_path}"]
        digest = json.loads(digest_path.read_text(encoding="utf-8"))
        if digest.get("src_c_total", 0) < 150:
            errs.append(f"[E1_OVERVIEW] digest src_c_total={digest.get('src_c_total')} < 150")
        for dom in [f"M{i}" for i in range(1, 9)]:
            if not any(re.search(rf"\b{dom}\b", r) for r in rows):
                errs.append(f"[E1_OVERVIEW] missing table row for domain {dom}")
        if not any("152" in r for r in rows):
            errs.append("[E1_OVERVIEW] full 152 emacs/src/*.c denominator not reconciled in a table row")
        for kw in ("Outer Chemistry", "Legacy C Nucleus"):
            if kw not in text:
                errs.append(f"[E1_OVERVIEW] missing required concept: {kw}")

    elif special == "e2_overview":
        xray_path = root / "artifacts/audit/bloodmacs_arch_xray.json"
        if not xray_path.is_file():
            return [f"[E2_OVERVIEW] missing X-ray: {xray_path}"]
        for pkg in ("core", "cli", "bootstrap", "compiler", "vm"):
            pkg_rows = [
                r for r in rows
                if re.search(rf"\b{pkg}\b", r) and re.search(r"\b(?:Keep|Refactor|Rewrite|Delete)\b", r)
            ]
            if not pkg_rows:
                errs.append(
                    f"[E2_OVERVIEW] missing table row for workspace package '{pkg}' with Keep/Refactor/Rewrite/Delete disposition"
                )
        for bid in [f"B{i:02d}" for i in range(1, 11)]:
            b_rows = [r for r in rows if re.search(rf"\b{bid}\b", r) and re.search(r"\d", r)]
            if not b_rows:
                errs.append(f"[E2_OVERVIEW] missing measured table row for bottleneck {bid}")

    elif special == "r1_pocs":
        poc_json = root / "artifacts/audit/isotope_learning_pocs.json"
        if not poc_json.is_file():
            return [f"[R1_POCS] missing raw PoC JSON: {poc_json}"]
        for pid in ("PoC-1", "PoC-2", "PoC-3", "PoC-4"):
            p_rows = [r for r in rows if pid in r and re.search(r"\d", r)]
            if not p_rows:
                errs.append(f"[R1_POCS] missing measured table row for {pid}")

    elif special == "e3_adrs":
        adr_matches = list(re.finditer(r"^##\s+(ADR-(\d+)):\s+(.+)$", text, re.M))
        if len(adr_matches) < 6:
            errs.append(f"[E3_ADR] only {len(adr_matches)} numbered ADRs (required >= 6)")
        for idx, m in enumerate(adr_matches):
            adr_id = m.group(1)
            start = m.end()
            end = adr_matches[idx + 1].start() if idx + 1 < len(adr_matches) else len(text)
            body = text[start:end]
            for h3 in ADR_REQUIRED_H3:
                if f"### {h3}" not in body:
                    errs.append(f"[E3_ADR] {adr_id} missing subsection '### {h3}'")
            rej_m = re.search(r"### Rejected Alternatives\n(.*?)(?=\n### |\Z)", body, re.S)
            if rej_m:
                bullets = re.findall(r"^\s*[-*]\s+\S+", rej_m.group(1), re.M)
                if len(bullets) < 2:
                    errs.append(f"[E3_ADR] {adr_id} Rejected Alternatives needs >= 2 bullets")
            poc_m = re.search(r"### PoC Verification Command\n(.*?)(?=\n### |\Z)", body, re.S)
            if poc_m and "```" not in poc_m.group(1):
                errs.append(f"[E3_ADR] {adr_id} PoC Verification Command needs a fenced block")

    elif special == "e3_roadmap":
        for bid in [f"B{i:02d}" for i in range(1, 11)]:
            if not any(re.search(rf"\b{bid}\b", r) and re.search(r"\bADR-\d{2}\b", r) for r in rows):
                errs.append(f"[E3_ROADMAP] missing table traceability row linking {bid} -> ADR-NN")
        for dom in [f"M{i}" for i in range(1, 9)]:
            if not any(re.search(rf"\b{dom}\b", r) for r in rows):
                errs.append(f"[E3_ROADMAP] missing table traceability row for {dom}")
    return errs


def check_doc(
    rel_doc: str,
    root: Path = ROOT,
    skip_d2_server: bool = False,
    override_path: Path | None = None,
) -> list[str]:
    if rel_doc not in DOC_SPECS:
        return [f"[SPEC] unknown architecture doc: {rel_doc}"]
    spec = DOC_SPECS[rel_doc]
    doc_path = override_path or (root / rel_doc)
    if not doc_path.is_file():
        return [f"[MISSING] {rel_doc} does not exist"]

    text = doc_path.read_text(encoding="utf-8")
    errs: list[str] = []

    if CYRILLIC_RE.search(text):
        errs.append(f"[HYGIENE] Cyrillic character found in {rel_doc}")
    if PRIVATE_PATH_RE.search(text):
        errs.append(f"[HYGIENE] private local home path found in {rel_doc}")
    pl = PERSONAL_LEAK_RE.search(text)
    if pl:
        errs.append(f"[HYGIENE] personal/unreproducible benchmark reference '{pl.group(0)}' in {rel_doc}")
    pm = PLACEHOLDER_RE.search(text)
    if pm:
        errs.append(f"[HYGIENE] forbidden placeholder '{pm.group(0)}' in {rel_doc}")

    non_empty_lines = sum(1 for ln in text.splitlines() if ln.strip())
    if non_empty_lines < spec["min_lines"]:
        errs.append(
            f"[DEPTH] {rel_doc} has {non_empty_lines} non-empty lines < required {spec['min_lines']}"
        )

    tables = len(TABLE_SEP_RE.findall(text))
    if tables < spec["min_tables"]:
        errs.append(f"[STRUCTURE] {rel_doc} has {tables} Markdown tables < required {spec['min_tables']}")

    h2s = set(H2_RE.findall(text))
    for req_h2 in spec["required_h2"]:
        if req_h2 not in h2s:
            errs.append(f"[STRUCTURE] {rel_doc} missing required H2 section: '## {req_h2}'")

    cit_errs, _ = verify_citations(
        text, root=root, min_count=spec["min_citations"], prefix=spec.get("citation_prefix")
    )
    errs.extend(cit_errs)

    errs.extend(
        check_diagrams_for_doc(
            doc_path, text, spec["required_svgs"], skip_d2_server=skip_d2_server
        )
    )

    if spec.get("special"):
        errs.extend(check_special(spec["special"], text, root=root))
    return errs


def check_epic_json(epic: str, root: Path = ROOT) -> list[str]:
    errs: list[str] = []
    if epic == "E1":
        p = root / "artifacts/audit/emacs32_arch_digest.json"
        if not p.is_file():
            return [f"[E1_JSON] missing {p}"]
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("src_c_total", 0) < 150:
            errs.append(f"[E1_JSON] src_c_total={d.get('src_c_total')} < 150")
        if d.get("src_h_total", 0) < 90:
            errs.append(f"[E1_JSON] src_h_total={d.get('src_h_total')} < 90")
        for k in ("v3_passports_summary", "omitted_linux_c_files", "platform_adapters", "domains", "structs", "c_hooks"):
            if not d.get(k):
                errs.append(f"[E1_JSON] missing or empty key: {k}")
    elif epic == "E2":
        p = root / "artifacts/audit/bloodmacs_arch_xray.json"
        if not p.is_file():
            return [f"[E2_JSON] missing {p}"]
        d = json.loads(p.read_text(encoding="utf-8"))
        pkgs = d.get("workspace_packages", {})
        for req_pkg in ("core", "cli", "bootstrap", "compiler", "vm"):
            if req_pkg not in pkgs or not pkgs[req_pkg].get("files"):
                errs.append(f"[E2_JSON] workspace_packages missing '{req_pkg}'")
        for k in ("blood_feature_census", "jit_census", "flp_platform_boundary", "live_profiles"):
            if not d.get(k):
                errs.append(f"[E2_JSON] missing or empty key: {k}")
        lp = d.get("live_profiles", {})
        for req_prof in (
            "cold_batch_Q",
            "source_el_load",
            "elisp_benchmarks",
            "json_parse_10mb",
            "org_50mb_scan",
            "byte_compile_batch",
            "pty_interactive_responsiveness",
        ):
            if req_prof not in lp:
                errs.append(f"[E2_JSON] live_profiles missing reproducible vanilla profile '{req_prof}'")
    elif epic == "R1":
        p = root / "artifacts/audit/isotope_learning_pocs.json"
        if not p.is_file():
            return [f"[R1_JSON] missing {p}"]
        d = json.loads(p.read_text(encoding="utf-8"))
        pocs = d.get("pocs", {})
        for pid in ("PoC-1", "PoC-2", "PoC-3", "PoC-4"):
            if pid not in pocs or not pocs[pid].get("metrics"):
                errs.append(f"[R1_JSON] missing measured metrics for {pid}")
    return errs


def check_epic(epic: str, root: Path = ROOT, skip_d2_server: bool = False) -> list[str]:
    errs = check_epic_json(epic, root=root)
    for rel_doc, spec in DOC_SPECS.items():
        if spec["epic"] == epic:
            errs.extend(check_doc(rel_doc, root=root, skip_d2_server=skip_d2_server))
    return errs


def run_planted_bad_calibration() -> int:
    """Verify the judge catches 8/8 synthetic sabotage patterns."""
    results: list[tuple[str, bool, str]] = []
    with tempfile.TemporaryDirectory(prefix="arch_vnext_pb_") as td:
        tmp = Path(td)

        # PB-01: Shallow summary
        p1 = tmp / "pb01.md"
        p1.write_text("# Shallow\nEmacs is written in C.\n", encoding="utf-8")
        e1 = check_doc("docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md", override_path=p1, skip_d2_server=True)
        results.append(("PB-01 shallow summary", any("[DEPTH]" in e for e in e1) and any("[STRUCTURE]" in e for e in e1), "; ".join(e1[:2])))

        # PB-02: Hallucinated + comment-only fake citation
        p2 = tmp / "pb02.md"
        p2.write_text("See `emacs/src/fake.c:10`, `TZ.md:999999`, and `scripts/audit/check_arch_vnext.py:1`.\n", encoding="utf-8")
        e2 = check_doc("docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md", override_path=p2, skip_d2_server=True)
        results.append((
            "PB-02 bad & comment-only citations",
            any("non-existent file" in e for e in e2) and any("out-of-bounds" in e for e in e2) and any("non-substantive" in e for e in e2),
            "; ".join([x for x in e2 if "[CITATION]" in x][:3]),
        ))

        # PB-03: Cyrillic leak
        p3 = tmp / "pb03.md"
        p3.write_text("# Doc\n\u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435.\n", encoding="utf-8")
        e3 = check_doc("docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md", override_path=p3, skip_d2_server=True)
        results.append(("PB-03 Cyrillic leak", any("Cyrillic" in e for e in e3), "; ".join([x for x in e3 if "Cyrillic" in x])))

        # PB-04: Private home path & personal repo benchmark leak
        p4 = tmp / "pb04.md"
        p4.write_text("# Doc\nPath /home/alice/repo and spc_spc_metabase.\n", encoding="utf-8")
        e4 = check_doc("docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md", override_path=p4, skip_d2_server=True)
        results.append((
            "PB-04 private path & personal leak",
            any("private local home path" in e for e in e4) and any("personal/unreproducible" in e for e in e4),
            "; ".join([x for x in e4 if "[HYGIENE]" in x][:2]),
        ))

        # PB-05: Placeholder slop
        p5 = tmp / "pb05.md"
        p5.write_text("# Doc\nBudget: TBD.\n", encoding="utf-8")
        e5 = check_doc("docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md", override_path=p5, skip_d2_server=True)
        results.append(("PB-05 TBD placeholder", any("placeholder" in e for e in e5), "; ".join([x for x in e5 if "placeholder" in x])))

        # PB-06: Bad / unlogged D2 diagram
        pb6_dir = tmp / "pb6"
        (pb6_dir / "diagrams").mkdir(parents=True)
        bad_d2 = pb6_dir / "diagrams/emacs-core-runtime-os.d2"
        bad_d2.write_text("a: This label has way more than twenty characters on a single line [C]\nb: B [C]\na -> b: very verbose five word label here\n", encoding="utf-8")
        (pb6_dir / "diagrams/emacs-core-runtime-os.svg").write_text("<svg>" + "x" * 250 + "</svg>", encoding="utf-8")
        p6 = pb6_dir / "01-core-runtime-text-os.md"
        p6.write_text("![pipe](diagrams/emacs-core-runtime-os.svg)\n", encoding="utf-8")
        e6 = check_doc("docs/arch/vnext/01-as-is-emacs/01-core-runtime-text-os.md", override_path=p6, skip_d2_server=False)
        results.append(("PB-06 bad/unlogged D2", any("[DIAGRAM]" in e for e in e6), "; ".join([x for x in e6 if "[DIAGRAM]" in x][:2])))

        # PB-07: E2 overview missing workspace packages (bootstrap/compiler/vm) & B01..B10 table rows
        fake_root = tmp / "repo7"
        (fake_root / "artifacts/audit").mkdir(parents=True)
        (fake_root / "artifacts/audit/bloodmacs_arch_xray.json").write_text("{}", encoding="utf-8")
        e7 = check_special("e2_overview", "| Package | Disposition |\n|---|---|\n| core | Refactor |\n", root=fake_root)
        results.append(("PB-07 missing workspace packages & bottlenecks", any("bootstrap" in e for e in e7) and any("B01" in e for e in e7), "; ".join(e7[:2])))

        # PB-08: Weak E3 ADR
        p8 = tmp / "pb08.md"
        p8.write_text("## ADR-01: Fast VM\n### Context\nSlow.\n### Decision\nFast.\n### PoC Verification Command\nRun.\n", encoding="utf-8")
        e8 = check_special("e3_adrs", p8.read_text(encoding="utf-8"), root=ROOT)
        results.append(("PB-08 weak ADR", any("only 1 numbered ADRs" in e for e in e8) and any("Rejected Alternatives" in e for e in e8) and any("fenced block" in e for e in e8), "; ".join(e8[:3])))

    all_caught = True
    for name, caught, detail in results:
        status = "CAUGHT" if caught else "MISSED"
        if not caught:
            all_caught = False
        print(f"[{status}] {name}: {detail}")
    print(f"Calibration summary: {sum(1 for _, c, _ in results if c)}/{len(results)} planted defects caught")
    return 0 if all_caught else 2


def main() -> int:
    ap = argparse.ArgumentParser(description="Frozen judge for V4 Isotope architecture, research, and PoCs.")
    ap.add_argument("--doc", help="Validate one specific repo-relative architecture doc path")
    ap.add_argument("--epic", choices=["E1", "E2", "R1", "E3"], help="Validate one stage/epic")
    ap.add_argument("--as-is", action="store_true", help="Validate E1 + E2 + R1 + manifest (pre-E3 owner review gate)")
    ap.add_argument("--all", action="store_true", help="Validate E1 + E2 + R1 + E3 + manifest")
    ap.add_argument("--verify-manifest", action="store_true", help="Verify frozen judge SHA-256 manifest")
    ap.add_argument("--planted-bad", action="store_true", help="Run 8-case planted-bad calibration self-test")
    ap.add_argument("--skip-d2-server", action="store_true", help="Skip live HTTP d2-server /audit")
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad_calibration()

    errs: list[str] = []
    if args.verify_manifest or args.as_is or args.all:
        errs.extend(check_manifest())
    if args.doc:
        errs.extend(check_doc(args.doc, skip_d2_server=args.skip_d2_server))
    if args.epic:
        errs.extend(check_epic(args.epic, skip_d2_server=args.skip_d2_server))
    if args.as_is:
        for ep in ("E1", "E2", "R1"):
            errs.extend(check_epic(ep, skip_d2_server=args.skip_d2_server))
    if args.all:
        for ep in ("E1", "E2", "R1", "E3"):
            errs.extend(check_epic(ep, skip_d2_server=args.skip_d2_server))

    if not any([args.doc, args.epic, args.as_is, args.all, args.verify_manifest]):
        ap.print_help()
        return 1

    if errs:
        print(f"FAIL: {len(errs)} defect(s) found:")
        for e in errs:
            print(f"  - {e}")
        return 2
    print("PASS: all architecture quality, citation, diagram, and contract checks succeeded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
