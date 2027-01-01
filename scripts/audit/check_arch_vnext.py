#!/usr/bin/env python3
"""Frozen mechanical judge for V4 Isotope architecture epics (E1, E2, E3).

Enforces anti-slacking, zero-hallucination, D2 /audit + visual-inspection,
100% denominator coverage, ADR completeness, and cross-epic traceability rules.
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
PLACEHOLDER_RE = re.compile(
    r"\b(?:TBD|TODO|FIXME|to be determined|coming soon|lorem ipsum)\b", re.I
)
CITATION_RE = re.compile(
    r"`([A-Za-z0-9_./-]+\.(?:c|h|el|blood|py|yaml|yml|json|md|feature|toml)):(\d+)(?:-(\d+))?`"
)
SVG_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+\.svg)\)")
H2_RE = re.compile(r"^##\s+(.+?)\s*$", re.M)
TABLE_SEP_RE = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$", re.M)

DOC_SPECS: dict[str, dict[str, Any]] = {
    # ---------------- EPIC 1: As-Is GNU Emacs 32.0.50 ----------------
    "docs/arch/vnext/01-as-is-emacs/00-overview.md": {
        "epic": "E1",
        "min_lines": 180,
        "min_tables": 4,
        "min_citations": 10,
        "required_h2": [
            "Introduction and Goals",
            "Architecture Constraints",
            "System Scope and Context",
            "Solution Strategy",
            "Building Block View",
            "Cross-Domain Seam Graph",
            "Quality and Structural Bottlenecks",
        ],
        "required_svgs": [
            "diagrams/emacs-c4-l1-context.svg",
            "diagrams/emacs-c4-l2-layers.svg",
            "diagrams/emacs-c4-l3-domains.svg",
        ],
    },
    "docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md": {
        "epic": "E1",
        "min_lines": 260,
        "min_tables": 5,
        "min_citations": 25,
        "citation_prefix": "emacs/",
        "required_h2": [
            "Scope and File Inventory",
            "Outer Chemistry (Mandatory Compatibility Surface)",
            "Legacy C Nucleus (Replaceable Internals)",
            "Core Data Structures and State Machines",
            "Runtime Execution Flows",
            "Cross-Domain Seams",
            "Failure, Signal, Quit, and GC Semantics",
            "Structural Bottlenecks",
        ],
        "required_svgs": ["diagrams/emacs-m1-exec-pipeline.svg"],
    },
    "docs/arch/vnext/01-as-is-emacs/02-m2-m3-buffer-text-search.md": {
        "epic": "E1",
        "min_lines": 260,
        "min_tables": 5,
        "min_citations": 25,
        "citation_prefix": "emacs/",
        "required_h2": [
            "Scope and File Inventory",
            "Outer Chemistry (Mandatory Compatibility Surface)",
            "Legacy C Nucleus (Replaceable Internals)",
            "Core Data Structures and State Machines",
            "Runtime Execution Flows",
            "Cross-Domain Seams",
            "Failure, Signal, Quit, and GC Semantics",
            "Structural Bottlenecks",
        ],
        "required_svgs": ["diagrams/emacs-m2-m3-buffer-search.svg"],
    },
    "docs/arch/vnext/01-as-is-emacs/03-m4-m5-m6-m8-ui-redisplay.md": {
        "epic": "E1",
        "min_lines": 280,
        "min_tables": 6,
        "min_citations": 30,
        "citation_prefix": "emacs/",
        "required_h2": [
            "Scope and File Inventory",
            "Outer Chemistry (Mandatory Compatibility Surface)",
            "Legacy C Nucleus (Replaceable Internals)",
            "Core Data Structures and State Machines",
            "Runtime Execution Flows",
            "Cross-Domain Seams",
            "Failure, Signal, Quit, and GC Semantics",
            "Structural Bottlenecks",
        ],
        "required_svgs": ["diagrams/emacs-m4-m6-command-redisplay.svg"],
    },
    "docs/arch/vnext/01-as-is-emacs/04-m7-os-io-abi-daemon.md": {
        "epic": "E1",
        "min_lines": 240,
        "min_tables": 5,
        "min_citations": 25,
        "citation_prefix": "emacs/",
        "required_h2": [
            "Scope and File Inventory",
            "Outer Chemistry (Mandatory Compatibility Surface)",
            "Legacy C Nucleus (Replaceable Internals)",
            "Core Data Structures and State Machines",
            "Runtime Execution Flows",
            "Cross-Domain Seams",
            "Failure, Signal, Quit, and GC Semantics",
            "Structural Bottlenecks",
        ],
        "required_svgs": ["diagrams/emacs-m7-process-daemon.svg"],
    },
    "docs/arch/vnext/01-as-is-emacs/05-compatibility-contract-matrix.md": {
        "epic": "E1",
        "min_lines": 250,
        "min_tables": 4,
        "min_citations": 20,
        "required_h2": [
            "Denominator Reconciliation",
            "Classification Taxonomy",
            "Complete 180-File Compatibility Matrix",
            "Critical C Hooks, DEFVARs, and Wire Protocols",
            "Replaceable C Nucleus Summary",
        ],
        "required_svgs": [],
        "special": "e1_matrix",
    },
    # ---------------- EPIC 2: As-Is Bloodmacs ----------------
    "docs/arch/vnext/02-as-is-bloodmacs/00-overview.md": {
        "epic": "E2",
        "min_lines": 180,
        "min_tables": 4,
        "min_citations": 15,
        "required_h2": [
            "Executive Audit Summary",
            "System Scope and Current Boundaries",
            "Building Block View",
            "Five-Axis Forensic Summary",
            "Live Measured Performance Baseline",
            "Blood 0.0.22 Feature Utilization Gap",
            "Top Architectural Bottlenecks",
        ],
        "required_svgs": [
            "diagrams/bloodmacs-c4-l1-context.svg",
            "diagrams/bloodmacs-c4-l2-containers.svg",
            "diagrams/bloodmacs-c4-l3-modules.svg",
        ],
    },
    "docs/arch/vnext/02-as-is-bloodmacs/01-m1-vm-jit-gc-forensics.md": {
        "epic": "E2",
        "min_lines": 260,
        "min_tables": 5,
        "min_citations": 25,
        "citation_prefix": "core/",
        "required_h2": [
            "Scope and Module Inventory",
            "Axis 1: Data Layout, Memory, and Blood 0.0.22 Utilization",
            "Axis 2: Boundary Tax (JIT, VM, Host, C-Bridge)",
            "Axis 3: Algorithmic Complexity and Redundant Work",
            "Axis 4: Hardware Idle (JIT Bailouts, SIMD, Multi-Core)",
            "Axis 5: Structural Entropy and Coupling",
            "Measured Profiles and Micro-Benchmarks",
            "Module Disposition Summary",
        ],
        "required_svgs": ["diagrams/bloodmacs-m1-vm-jit-boundary.svg"],
    },
    "docs/arch/vnext/02-as-is-bloodmacs/02-m2-m3-text-search-forensics.md": {
        "epic": "E2",
        "min_lines": 240,
        "min_tables": 5,
        "min_citations": 25,
        "citation_prefix": "core/",
        "required_h2": [
            "Scope and Module Inventory",
            "Axis 1: Data Layout, Memory, and Blood 0.0.22 Utilization",
            "Axis 2: Boundary Tax (JIT, VM, Host, C-Bridge)",
            "Axis 3: Algorithmic Complexity and Redundant Work",
            "Axis 4: Hardware Idle (JIT Bailouts, SIMD, Multi-Core)",
            "Axis 5: Structural Entropy and Coupling",
            "Measured Profiles and Micro-Benchmarks",
            "Module Disposition Summary",
        ],
        "required_svgs": ["diagrams/bloodmacs-m2-m3-buffer-simd.svg"],
    },
    "docs/arch/vnext/02-as-is-bloodmacs/03-m4-m5-m6-m8-ui-forensics.md": {
        "epic": "E2",
        "min_lines": 240,
        "min_tables": 5,
        "min_citations": 25,
        "citation_prefix": "core/",
        "required_h2": [
            "Scope and Module Inventory",
            "Axis 1: Data Layout, Memory, and Blood 0.0.22 Utilization",
            "Axis 2: Boundary Tax (JIT, VM, Host, C-Bridge)",
            "Axis 3: Algorithmic Complexity and Redundant Work",
            "Axis 4: Hardware Idle (JIT Bailouts, SIMD, Multi-Core)",
            "Axis 5: Structural Entropy and Coupling",
            "Measured Profiles and Micro-Benchmarks",
            "Module Disposition Summary",
        ],
        "required_svgs": ["diagrams/bloodmacs-m4-m8-display-pgtk.svg"],
    },
    "docs/arch/vnext/02-as-is-bloodmacs/04-m7-os-io-abi-forensics.md": {
        "epic": "E2",
        "min_lines": 240,
        "min_tables": 5,
        "min_citations": 25,
        "required_h2": [
            "Scope and Module Inventory",
            "Axis 1: Data Layout, Memory, and Blood 0.0.22 Utilization",
            "Axis 2: Boundary Tax (JIT, VM, Host, C-Bridge)",
            "Axis 3: Algorithmic Complexity and Redundant Work",
            "Axis 4: Hardware Idle (JIT Bailouts, SIMD, Multi-Core)",
            "Axis 5: Structural Entropy and Coupling",
            "Measured Profiles and Micro-Benchmarks",
            "Module Disposition Summary",
        ],
        "required_svgs": ["diagrams/bloodmacs-m7-os-cbridge.svg"],
    },
    "docs/arch/vnext/02-as-is-bloodmacs/05-keep-refactor-rewrite-matrix.md": {
        "epic": "E2",
        "min_lines": 250,
        "min_tables": 4,
        "min_citations": 20,
        "required_h2": [
            "Codebase Denominator Reconciliation",
            "Disposition Taxonomy",
            "Complete Production File Disposition Matrix",
            "Blood 0.0.22 Superpower Utilization Gap Matrix",
            "Ranked Top-10 Bottleneck Ledger (B01-B10)",
        ],
        "required_svgs": [],
        "special": "e2_matrix",
    },
    # ---------------- EPIC 3: To-Be Isotope ----------------
    "docs/arch/vnext/03-to-be-isotope/00-overview.md": {
        "epic": "E3",
        "min_lines": 200,
        "min_tables": 4,
        "min_citations": 10,
        "required_h2": [
            "Vision and Architectural Thesis (Isotope)",
            "Quality Goals and Measured Target Budgets",
            "System Scope and Context",
            "Core Engine vs Emacs Compatibility Boundary",
            "Building Block View",
            "Blood 0.0.22 Superpower Architecture Map",
            "Risks and Technical Debt Controls",
        ],
        "required_svgs": [
            "diagrams/isotope-c4-l1-context.svg",
            "diagrams/isotope-c4-l2-containers.svg",
            "diagrams/isotope-c4-l3-components.svg",
        ],
    },
    "docs/arch/vnext/03-to-be-isotope/01-isotope-vm-core.md": {
        "epic": "E3",
        "min_lines": 280,
        "min_tables": 5,
        "min_citations": 15,
        "required_h2": [
            "Target Execution Architecture",
            "Value Representation and Memory Model",
            "Direct C-ABI Subr Gateway and Inline Unwind-Protect",
            "Tiered Auto-JIT and Disk Stencil Cache",
            "Generational Nursery GC and Immortal Dump",
            "SIMD Scanners and Formal Verification (pkg/verify)",
            "Failure, Invalidation, and Safety Paths",
            "Quantified Target Budgets vs E2 Baseline",
        ],
        "required_svgs": ["diagrams/isotope-vm-exec-pipeline.svg"],
    },
    "docs/arch/vnext/03-to-be-isotope/02-emacs-compatibility-layer.md": {
        "epic": "E3",
        "min_lines": 260,
        "min_tables": 5,
        "min_citations": 15,
        "required_h2": [
            "Isolation Contract (Outer Chemistry)",
            "Compatibility Surface Mapping (M1-M8)",
            "Epoch VFS Cache and External-Mutation Invalidation",
            "Dynamic Module ABI (emacs-module.h) and emacsclient",
            "Invariants and Oracle Verification Strategy",
            "Failure Modes and Degraded Fallbacks",
        ],
        "required_svgs": ["diagrams/isotope-compat-boundary.svg"],
    },
    "docs/arch/vnext/03-to-be-isotope/03-concurrency-display-and-daemon.md": {
        "epic": "E3",
        "min_lines": 240,
        "min_tables": 5,
        "min_citations": 15,
        "required_h2": [
            "Multi-Core Execution Model (PoolTasks)",
            "Preemption, Responsiveness, and Async UX Telemetry",
            "Pure Incremental Display Pipeline (TTY and Wayland)",
            "Resident CLI Daemon Architecture (VFS and Stencil Reuse)",
            "Failure, Cancellation, and Deadlock Freedom",
            "Quantified Target Budgets vs E2 Baseline",
        ],
        "required_svgs": ["diagrams/isotope-concurrency-display.svg"],
    },
    "docs/arch/vnext/03-to-be-isotope/04-adr-catalog.md": {
        "epic": "E3",
        "min_lines": 320,
        "min_tables": 2,
        "min_citations": 10,
        "required_h2": [],
        "required_svgs": [],
        "special": "e3_adrs",
    },
    "docs/arch/vnext/03-to-be-isotope/05-poc-first-migration-roadmap.md": {
        "epic": "E3",
        "min_lines": 220,
        "min_tables": 4,
        "min_citations": 10,
        "required_h2": [
            "PoC-First Gate Strategy",
            "Critical-Risk PoC Catalog",
            "Wave-by-Wave Rewrite Roadmap",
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
    line_cache: dict[Path, int] = {}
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
        if fp not in line_cache:
            line_cache[fp] = sum(1 for _ in fp.open("rb"))
        max_line = line_cache[fp]
        if start < 1 or end < start or end > max_line:
            errs.append(
                f"[CITATION] out-of-bounds line range `{rel}:{start}-{end}` (file has {max_line} lines)"
            )
            continue
        key = f"{rel}:{start}-{end}"
        valid_refs.add(key)
        if prefix and rel.startswith(prefix):
            prefixed_refs.add(key)

    if len(valid_refs) < min_count:
        errs.append(
            f"[CITATION] insufficient live-verified file:line citations: "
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

    merged_log_path = doc_dir / "diagrams" / "visual_audit_log.json"
    merged_entries: dict[str, Any] = {}
    if merged_log_path.is_file():
        try:
            raw_log = json.loads(merged_log_path.read_text(encoding="utf-8"))
            merged_entries = raw_log.get("diagrams", {}) if isinstance(raw_log, dict) else {}
        except json.JSONDecodeError as exc:
            errs.append(f"[DIAGRAM] malformed visual_audit_log.json: {exc}")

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
        d2_key = d2_path.name
        entry: Any = None
        if per_audit_path.is_file():
            try:
                entry = json.loads(per_audit_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errs.append(f"[DIAGRAM] malformed {per_audit_path.name}: {exc}")
        elif d2_key in merged_entries:
            entry = merged_entries[d2_key]
        actual_sha = sha256_file(d2_path)
        if not isinstance(entry, dict):
            errs.append(
                f"[DIAGRAM] missing visual audit record for {d2_key} "
                f"(expected {per_audit_path.name} or visual_audit_log.json entry)"
            )
        else:
            if entry.get("d2_sha256") != actual_sha:
                errs.append(
                    f"[DIAGRAM] stale visual audit for {d2_key}: "
                    f"re-render PNG and visually inspect after editing .d2"
                )
            checks = entry.get("checks_performed")
            if not isinstance(checks, list) or len(checks) < 2:
                errs.append(
                    f"[DIAGRAM] {d2_key} visual audit requires >= 2 concrete checks_performed"
                )
    return errs


def check_special(special: str, text: str, root: Path) -> list[str]:
    errs: list[str] = []
    if special == "e1_matrix":
        digest_path = root / "artifacts/audit/emacs32_arch_digest.json"
        if not digest_path.is_file():
            return [f"[E1_MATRIX] missing digest: {digest_path}"]
        digest = json.loads(digest_path.read_text(encoding="utf-8"))
        files = digest.get("files", [])
        if len(files) < 180:
            errs.append(f"[E1_MATRIX] digest has only {len(files)} files (expected 180)")
        missing_files = [f for f in files if f not in text]
        if missing_files:
            errs.append(
                f"[E1_MATRIX] {len(missing_files)}/180 Emacs files missing from compatibility matrix: "
                f"{missing_files[:8]}"
            )
        for tag in ("Must-Keep 1:1", "Edge-Case", "Replaceable Nucleus"):
            if tag not in text:
                errs.append(f"[E1_MATRIX] missing required classification tag: {tag}")
        for num in ("180", "204", "2003", "1677"):
            if num not in text and f"{int(num):,}" not in text:
                errs.append(f"[E1_MATRIX] denominator number {num} not reconciled in matrix")

    elif special == "e2_matrix":
        xray_path = root / "artifacts/audit/bloodmacs_arch_xray.json"
        if not xray_path.is_file():
            return [f"[E2_MATRIX] missing X-ray: {xray_path}"]
        xray = json.loads(xray_path.read_text(encoding="utf-8"))
        prod_files = xray.get("production_files", [])
        if len(prod_files) < 100:
            errs.append(f"[E2_MATRIX] X-ray has only {len(prod_files)} production files")
        missing = [
            (f["path"] if isinstance(f, dict) else f)
            for f in prod_files
            if (f["path"] if isinstance(f, dict) else f) not in text
        ]
        if missing:
            errs.append(
                f"[E2_MATRIX] {len(missing)}/{len(prod_files)} Bloodmacs files missing from disposition matrix: "
                f"{missing[:8]}"
            )
        for tag in ("Keep", "Refactor", "Rewrite", "Delete"):
            if not re.search(rf"\b{tag}\b", text):
                errs.append(f"[E2_MATRIX] missing disposition category: {tag}")
        for bid in [f"B{i:02d}" for i in range(1, 11)]:
            if bid not in text:
                errs.append(f"[E2_MATRIX] missing ranked bottleneck ID {bid}")

    elif special == "e3_adrs":
        adr_matches = list(re.finditer(r"^##\s+(ADR-(\d+)):\s+(.+)$", text, re.M))
        if len(adr_matches) < 10:
            errs.append(f"[E3_ADR] only {len(adr_matches)} numbered ADRs (required >= 10)")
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
                    errs.append(
                        f"[E3_ADR] {adr_id} Rejected Alternatives needs >= 2 bullet alternatives"
                    )
            poc_m = re.search(r"### PoC Verification Command\n(.*?)(?=\n### |\Z)", body, re.S)
            if poc_m and "```" not in poc_m.group(1):
                errs.append(
                    f"[E3_ADR] {adr_id} PoC Verification Command must contain a fenced command block"
                )

    elif special == "e3_roadmap":
        for bid in [f"B{i:02d}" for i in range(1, 11)]:
            if bid not in text:
                errs.append(f"[E3_ROADMAP] missing traceability to E2 bottleneck {bid}")
        for dom in [f"M{i}" for i in range(1, 9)]:
            if dom not in text:
                errs.append(f"[E3_ROADMAP] missing traceability to E1 domain {dom}")
        adrs = set(re.findall(r"\bADR-\d{2}\b", text))
        pocs = set(re.findall(r"\bPoC-\d{2}\b", text))
        if len(adrs) < 10:
            errs.append(f"[E3_ROADMAP] references only {len(adrs)} ADRs (expected >= 10)")
        if len(pocs) < 6:
            errs.append(f"[E3_ROADMAP] defines only {len(pocs)} PoC gates (expected >= 6)")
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
        for k, expected in (("slices_total", 204), ("files_total", 180), ("fps_total", 2003), ("contracts_total", 1677)):
            if d.get(k) != expected:
                errs.append(f"[E1_JSON] {k}={d.get(k)} != expected {expected}")
        for k in ("domains", "files", "structs", "c_hooks", "seam_graph"):
            if not d.get(k):
                errs.append(f"[E1_JSON] missing or empty key: {k}")
        if isinstance(d.get("domains"), dict) and len(d["domains"]) < 8:
            errs.append("[E1_JSON] domains must cover all 8 domains M1..M8")
    elif epic == "E2":
        p = root / "artifacts/audit/bloodmacs_arch_xray.json"
        if not p.is_file():
            return [f"[E2_JSON] missing {p}"]
        d = json.loads(p.read_text(encoding="utf-8"))
        for k in ("production_files", "blood_feature_census", "jit_bailouts", "live_profiles"):
            if not d.get(k):
                errs.append(f"[E2_JSON] missing or empty key: {k}")
        if len(d.get("production_files", [])) < 100:
            errs.append("[E2_JSON] production_files must cover >= 100 Bloodmacs source files")
        lp = d.get("live_profiles", {})
        for req_prof in ("bdoom_sync", "bdoom_run", "spc_spc_metabase", "zm_250k", "vm_micro_matrix"):
            if req_prof not in lp:
                errs.append(f"[E2_JSON] live_profiles missing {req_prof}")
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
        # Helper dummy doc
        base_h2s = DOC_SPECS["docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md"]["required_h2"]

        # PB-01: Shallow summary (too few lines & missing sections)
        p1 = tmp / "pb01.md"
        p1.write_text("# Shallow\n## Scope and File Inventory\nEmacs is written in C.\n", encoding="utf-8")
        e1 = check_doc("docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md", override_path=p1, skip_d2_server=True)
        results.append(("PB-01 shallow summary", any("[DEPTH]" in e for e in e1) and any("[STRUCTURE]" in e for e in e1), "; ".join(e1[:2])))

        # PB-02: Hallucinated file:line citation (non-existent file + out-of-bounds line)
        p2 = tmp / "pb02.md"
        p2.write_text("See `emacs/src/nonexistent_fake.c:42` and `TZ.md:999999`.\n", encoding="utf-8")
        e2 = check_doc("docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md", override_path=p2, skip_d2_server=True)
        results.append(("PB-02 hallucinated citation", any("non-existent file" in e for e in e2) and any("out-of-bounds" in e for e in e2), "; ".join([x for x in e2 if "[CITATION]" in x][:2])))

        # PB-03: Cyrillic leak
        p3 = tmp / "pb03.md"
        p3.write_text("# Doc\n\u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435.\n", encoding="utf-8")
        e3 = check_doc("docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md", override_path=p3, skip_d2_server=True)
        results.append(("PB-03 Cyrillic leak", any("Cyrillic" in e for e in e3), "; ".join([x for x in e3 if "Cyrillic" in x])))

        # PB-04: Private local home path leak
        p4 = tmp / "pb04.md"
        p4.write_text("# Doc\nOracle at /home/alice/work/repo.\n", encoding="utf-8")
        e4 = check_doc("docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md", override_path=p4, skip_d2_server=True)
        results.append(("PB-04 private path leak", any("private local home path" in e for e in e4), "; ".join([x for x in e4 if "private" in x])))

        # PB-05: Placeholder slop (TBD)
        p5 = tmp / "pb05.md"
        p5.write_text("# Doc\nLatency budget: TBD.\n", encoding="utf-8")
        e5 = check_doc("docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md", override_path=p5, skip_d2_server=True)
        results.append(("PB-05 TBD placeholder", any("placeholder" in e for e in e5), "; ".join([x for x in e5 if "placeholder" in x])))

        # PB-06: Missing / uninspected D2 diagram (plus live d2-server bad diagram check if reachable)
        pb6_dir = tmp / "pb6"
        (pb6_dir / "diagrams").mkdir(parents=True)
        bad_d2 = pb6_dir / "diagrams/emacs-m1-exec-pipeline.d2"
        bad_d2.write_text("a: This label has way more than twenty characters on a single line [C]\nb: B [C]\na -> b: very verbose five word label here\n", encoding="utf-8")
        (pb6_dir / "diagrams/emacs-m1-exec-pipeline.svg").write_text("<svg>" + "x" * 250 + "</svg>", encoding="utf-8")
        p6 = pb6_dir / "01-m1-runtime-vm-gc.md"
        p6.write_text("![pipe](diagrams/emacs-m1-exec-pipeline.svg)\n", encoding="utf-8")
        e6 = check_doc("docs/arch/vnext/01-as-is-emacs/01-m1-runtime-vm-gc.md", override_path=p6, skip_d2_server=False)
        results.append(("PB-06 bad/unlogged D2", any("[DIAGRAM]" in e for e in e6), "; ".join([x for x in e6 if "[DIAGRAM]" in x][:2])))

        # PB-07: Incomplete E1 denominator coverage
        fake_root = tmp / "repo7"
        (fake_root / "artifacts/audit").mkdir(parents=True)
        (fake_root / "artifacts/audit/emacs32_arch_digest.json").write_text(
            json.dumps({"files": [f"emacs/src/f{i}.c" for i in range(180)]}), encoding="utf-8"
        )
        e7 = check_special("e1_matrix", "| File | Class |\n|---|---|\n| emacs/src/f0.c | Must-Keep 1:1 |\n", root=fake_root)
        results.append(("PB-07 incomplete 180-file matrix", any("179/180" in e for e in e7), "; ".join(e7[:2])))

        # PB-08: Weak E3 ADR (fewer than 10 ADRs, missing Rejected Alternatives & PoC code block)
        p8 = tmp / "pb08.md"
        p8.write_text("## ADR-01: Fast VM\n### Context\nSlow.\n### Decision\nMake it fast.\n### PoC Verification Command\nRun it.\n", encoding="utf-8")
        e8 = check_special("e3_adrs", p8.read_text(encoding="utf-8"), root=ROOT)
        results.append(("PB-08 weak ADR", any("only 1 numbered ADRs" in e for e in e8) and any("Rejected Alternatives" in e for e in e8) and any("fenced command block" in e for e in e8), "; ".join(e8[:3])))

    all_caught = True
    for name, caught, detail in results:
        status = "CAUGHT" if caught else "MISSED"
        if not caught:
            all_caught = False
        print(f"[{status}] {name}: {detail}")
    print(f"Calibration summary: {sum(1 for _, c, _ in results if c)}/{len(results)} planted defects caught")
    return 0 if all_caught else 2


def main() -> int:
    ap = argparse.ArgumentParser(description="Frozen judge for V4 Isotope architecture epics.")
    ap.add_argument("--doc", help="Validate one specific repo-relative architecture doc path")
    ap.add_argument("--epic", choices=["E1", "E2", "E3"], help="Validate an entire epic")
    ap.add_argument("--all", action="store_true", help="Validate E1 + E2 + E3 + manifest")
    ap.add_argument("--verify-manifest", action="store_true", help="Verify frozen judge SHA-256 manifest")
    ap.add_argument("--planted-bad", action="store_true", help="Run 8-case planted-bad calibration self-test")
    ap.add_argument("--skip-d2-server", action="store_true", help="Skip live HTTP d2-server /audit (for offline checks only)")
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad_calibration()

    errs: list[str] = []
    if args.verify_manifest or args.all:
        errs.extend(check_manifest())
    if args.doc:
        errs.extend(check_doc(args.doc, skip_d2_server=args.skip_d2_server))
    if args.epic:
        errs.extend(check_epic(args.epic, skip_d2_server=args.skip_d2_server))
    if args.all:
        for ep in ("E1", "E2", "E3"):
            errs.extend(check_epic(ep, skip_d2_server=args.skip_d2_server))

    if not any([args.doc, args.epic, args.all, args.verify_manifest]):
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
