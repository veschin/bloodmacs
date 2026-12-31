#!/usr/bin/env python3
"""Deterministic zero-token summary-first C slicer for GNU Emacs (`emacs/src/*.c`).

Extracts a full structural inventory (DEFUNs, DEFVAR_* declarations, top-level
static/exported C helper functions, and branch sites) and splits a C source file
into condensed ~600-800 LOC slices (~1 slice per 2,500 raw LOC, or focused anchor
slices for interactive Track 3 auditing) without silently dropping branches.

Every emitted slice writes both a `.txt` slice payload and an Evidence v2 `.json`
metadata card recording:
  - file, raw_loc, slice_loc
  - included_defuns, uncovered_defuns
  - included_helpers
  - included_branches, uncovered_branches
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
import tempfile
from dataclasses import dataclass
from typing import Any


def resolve_repo_root() -> pathlib.Path:
    """Resolve repository root containing `emacs/src`, handling git worktrees."""
    local_root = pathlib.Path(__file__).resolve().parent.parent.parent
    if (local_root / "emacs" / "src").is_dir():
        return local_root
    git_entry = local_root / ".git"
    if git_entry.is_file():
        text = git_entry.read_text(encoding="utf-8", errors="ignore").strip()
        if text.startswith("gitdir:"):
            gitdir = pathlib.Path(text.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = (local_root / gitdir).resolve()
            common_file = gitdir / "commondir"
            if common_file.is_file():
                rel = common_file.read_text(encoding="utf-8", errors="ignore").strip()
                common_dir = (gitdir / rel).resolve()
                candidate = common_dir.parent
                if (candidate / "emacs" / "src").is_dir():
                    return candidate
    return local_root


REPO_ROOT = resolve_repo_root()
DEFAULT_EMACS_SRC = REPO_ROOT / "emacs" / "src"

DEFUN_START_RE = re.compile(r'^DEFUN\s*\(\s*"([^"]+)"')
DEFUN_CSYM_RE = re.compile(r'DEFUN\s*\(\s*"[^"]+"\s*,\s*([A-Za-z_][A-Za-z0-9_]*)', re.S)
DEFVAR_RE = re.compile(r'\bDEFVAR_[A-Z0-9_]+\s*\(\s*"([^"]+)"')
BRANCH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("else_if", re.compile(r"^\s*\}\s*else\s+if\s*\((.*)$|^\s*else\s+if\s*\((.*)$")),
    ("if", re.compile(r"^\s*if\s*\((.*)$")),
    ("else", re.compile(r"^\s*(?:\}\s*)?else\b")),
    ("switch", re.compile(r"^\s*switch\s*\((.*)$")),
    ("case", re.compile(r"^\s*case\s+([^:]+):")),
    ("default", re.compile(r"^\s*default\s*:")),
    ("pp_if", re.compile(r"^\s*#\s*(?:if|ifdef|ifndef|elif)\s+(.*)$")),
]
C_KEYWORDS = frozenset(
    {
        "if",
        "else",
        "for",
        "while",
        "switch",
        "do",
        "return",
        "sizeof",
        "typeof",
        "struct",
        "union",
        "enum",
        "typedef",
        "extern",
        "static",
        "const",
        "volatile",
        "inline",
        "register",
        "auto",
        "goto",
        "case",
        "default",
        "break",
        "continue",
        "DEFUN",
        "DEFINE_GDB_SYMBOL_END",
    }
)


@dataclass
class BranchSite:
    unit_name: str
    line_no: int
    kind: str
    label: str

    def tag(self) -> str:
        return f"{self.unit_name}:L{self.line_no}:{self.kind}:{self.label}"


@dataclass
class CodeUnit:
    kind: str  # "defun" | "helper"
    name: str
    c_symbol: str
    is_static: bool
    start_line: int  # 1-based inclusive
    body_start_line: int  # 1-based line with '{'
    end_line: int  # 1-based inclusive line with '}'
    lines: list[str]
    branches: list[BranchSite]

    @property
    def total_lines(self) -> int:
        return self.end_line - self.start_line + 1


def _clean_snippet(raw: str, max_len: int = 44) -> str:
    s = re.sub(r"/\*.*?\*/", "", raw)
    s = re.sub(r"//.*$", "", s)
    s = " ".join(s.strip().split())
    if len(s) > max_len:
        s = s[: max_len - 3] + "..."
    return s or "_"


def extract_branches_from_lines(unit_name: str, lines: list[str], first_line_no: int) -> list[BranchSite]:
    """Deterministically extract control-flow and preprocessor branch sites."""
    out: list[BranchSite] = []
    in_block_comment = False
    for offset, raw in enumerate(lines):
        line_no = first_line_no + offset
        line = raw
        if in_block_comment:
            end_idx = line.find("*/")
            if end_idx == -1:
                continue
            line = line[end_idx + 2 :]
            in_block_comment = False
        # Strip inline block comments; track multi-line block comment entry
        while True:
            b_start = line.find("/*")
            if b_start == -1:
                break
            b_end = line.find("*/", b_start + 2)
            if b_end == -1:
                line = line[:b_start]
                in_block_comment = True
                break
            line = line[:b_start] + " " + line[b_end + 2 :]
        stripped = line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("*"):
            continue
        for kind, rx in BRANCH_PATTERNS:
            m = rx.match(line)
            if m:
                grp = ""
                if m.groups():
                    grp = next((g for g in m.groups() if g is not None), "")
                label = _clean_snippet(grp) if grp else kind
                out.append(BranchSite(unit_name=unit_name, line_no=line_no, kind=kind, label=label))
                break
    return out


def extract_defvars(text: str) -> list[str]:
    return sorted(set(DEFVAR_RE.findall(text)))


def _parse_helper_header(header_lines: list[str]) -> tuple[str | None, bool]:
    """Extract C function name and static flag from header lines preceding `{`."""
    joined = " ".join(ln.strip() for ln in header_lines if not ln.strip().startswith("#"))
    joined = re.sub(r"/\*.*?\*/", " ", joined)
    joined = re.sub(r"//.*", " ", joined)
    joined = " ".join(joined.split())
    if not joined or "(" not in joined or ")" not in joined:
        return None, False
    # Reject struct/enum/union/typedef/array initializers
    if "=" in joined.split("(", 1)[0]:
        return None, False
    if re.search(r"\b(?:struct|union|enum)\s+[A-Za-z0-9_]*\s*$", joined):
        return None, False
    # Strip trailing attributes like ATTRIBUTE_CONST / NO_INLINE
    # Find the function identifier immediately before the first parameter-list `(`
    # Prefer a GNU-style line starting with `func_name (` first.
    func_name: str | None = None
    for ln in header_lines:
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("/*") or s.startswith("*"):
            continue
        m = re.match(r"^(?:[A-Za-z_][A-Za-z0-9_\s\*]*?\s+)?\*?([A-Za-z_][A-Za-z0-9_]*)\s*\(", s)
        if m:
            cand = m.group(1)
            if cand not in C_KEYWORDS and not cand.startswith("ATTRIBUTE_"):
                func_name = cand
    if not func_name:
        m = re.search(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", joined)
        if m and m.group(1) not in C_KEYWORDS:
            func_name = m.group(1)
    is_static = bool(re.search(r"\bstatic\b", joined))
    return func_name, is_static


def parse_c_inventory(filename: str, text: str) -> dict[str, Any]:
    """Parse all DEFUNs, DEFVAR_*s, top-level C helpers, and branches from a C file."""
    lines = text.splitlines()
    n = len(lines)
    defvars = extract_defvars(text)
    units: list[CodeUnit] = []
    claimed_ranges: list[tuple[int, int]] = []

    # Pass 1: DEFUN blocks (strict column-0 DEFUN ... { ... }, supporting wrapped C symbol lines)
    i = 0
    while i < n:
        m = DEFUN_START_RE.match(lines[i])
        if not m:
            i += 1
            continue
        lisp_name = m.group(1)
        head_blob = "\n".join(lines[i : min(n, i + 4)])
        cm = DEFUN_CSYM_RE.search(head_blob)
        c_sym = cm.group(1) if cm else f"F{lisp_name.replace('-', '_')}"
        start = i
        j = i
        while j < n and not lines[j].startswith("{"):
            j += 1
        if j >= n:
            i += 1
            continue
        k = j + 1
        while k < n and not lines[k].startswith("}"):
            k += 1
        end = min(k, n - 1)
        unit_lines = lines[start : end + 1]
        body_branches = extract_branches_from_lines(lisp_name, lines[j : end + 1], j + 1)
        units.append(
            CodeUnit(
                kind="defun",
                name=lisp_name,
                c_symbol=c_sym,
                is_static=False,
                start_line=start + 1,
                body_start_line=j + 1,
                end_line=end + 1,
                lines=unit_lines,
                branches=body_branches,
            )
        )
        claimed_ranges.append((start, end))
        i = end + 1

    def _is_claimed(line_idx: int) -> bool:
        for lo, hi in claimed_ranges:
            if lo <= line_idx <= hi:
                return True
        return False

    # Pass 2: Top-level static/exported C helper functions
    i = 0
    while i < n:
        if _is_claimed(i) or not lines[i].startswith("{"):
            i += 1
            continue
        j = i
        k = j + 1
        while k < n and not lines[k].startswith("}"):
            k += 1
        if k >= n:
            break
        closing = lines[k].strip()
        # Skip struct/enum/union/array initializers ending with `};` or `},`
        if closing.startswith("};") or closing.startswith("},"):
            i = k + 1
            continue
        # Walk backwards up to 14 lines to gather function signature header
        hdr_start = j - 1
        min_hdr = max(0, j - 14)
        while hdr_start >= min_hdr:
            if _is_claimed(hdr_start):
                hdr_start += 1
                break
            s = lines[hdr_start].strip()
            if not s or s.endswith(";") or s.endswith("}") or s.startswith("*/"):
                hdr_start += 1
                break
            if s.startswith("#endif") or s.startswith("#define"):
                hdr_start += 1
                break
            hdr_start -= 1
        if hdr_start < min_hdr:
            hdr_start = min_hdr
        header_lines = lines[hdr_start:j]
        func_name, is_static = _parse_helper_header(header_lines)
        if func_name:
            # Skip syms_of_* boilerplate only? No — keep in inventory, it's a real C helper!
            unit_lines = lines[hdr_start : k + 1]
            body_branches = extract_branches_from_lines(func_name, lines[j : k + 1], j + 1)
            units.append(
                CodeUnit(
                    kind="helper",
                    name=func_name,
                    c_symbol=func_name,
                    is_static=is_static,
                    start_line=hdr_start + 1,
                    body_start_line=j + 1,
                    end_line=k + 1,
                    lines=unit_lines,
                    branches=body_branches,
                )
            )
            claimed_ranges.append((hdr_start, k))
        i = k + 1

    units.sort(key=lambda u: u.start_line)
    all_defuns = [u.name for u in units if u.kind == "defun"]
    all_helpers = [u.name for u in units if u.kind == "helper"]
    all_branches = [b.tag() for u in units for b in u.branches]
    return {
        "file": filename,
        "raw_loc": n,
        "defvars": defvars,
        "units": units,
        "all_defuns": all_defuns,
        "all_helpers": all_helpers,
        "all_branches": all_branches,
    }


def condense_unit(
    unit: CodeUnit,
    max_lines: int,
) -> tuple[list[str], list[str], list[str]]:
    """Condense a CodeUnit to at most `max_lines`, tracking included vs omitted branches.

    Returns (emitted_lines, included_branch_tags, omitted_branch_tags).
    """
    hdr_count = unit.body_start_line - unit.start_line
    hdr_lines = unit.lines[:hdr_count]
    body_lines = unit.lines[hdr_count:]

    if len(unit.lines) <= max_lines:
        return (
            list(unit.lines),
            [b.tag() for b in unit.branches],
            [],
        )

    # Keep header (capped if huge docstring) + head + tail of body
    max_hdr = min(len(hdr_lines), max(6, int(max_lines * 0.35)))
    if len(hdr_lines) > max_hdr:
        kept_hdr = hdr_lines[: max_hdr - 1] + [f"  /* ... {len(hdr_lines) - (max_hdr - 1)} header/doc lines omitted ... */"]
    else:
        kept_hdr = hdr_lines

    body_budget = max(8, max_lines - len(kept_hdr) - 1)
    if len(body_lines) <= body_budget:
        emitted = kept_hdr + body_lines
        return emitted, [b.tag() for b in unit.branches], []

    head_n = max(4, int(body_budget * 0.65))
    tail_n = max(3, body_budget - head_n)
    if head_n + tail_n >= len(body_lines):
        emitted = kept_hdr + body_lines
        return emitted, [b.tag() for b in unit.branches], []

    head_end_line = unit.body_start_line + head_n - 1
    tail_start_line = unit.end_line - tail_n + 1
    included_b: list[str] = []
    omitted_b: list[str] = []
    for b in unit.branches:
        if b.line_no <= head_end_line or b.line_no >= tail_start_line:
            included_b.append(b.tag())
        else:
            omitted_b.append(b.tag())

    omitted_lines = len(body_lines) - head_n - tail_n
    marker = (
        f"  /* ... {omitted_lines} lines omitted "
        f"({len(omitted_b)} branches tracked in uncovered_branches) ... */"
    )
    emitted = kept_hdr + body_lines[:head_n] + [marker] + body_lines[-tail_n:]
    return emitted, included_b, omitted_b


def partition_units(units: list[CodeUnit], raw_loc: int, raw_per_slice: int) -> list[list[CodeUnit]]:
    """Partition units into ~1 slice per `raw_per_slice` raw LOC in source order."""
    if not units:
        return [[]]
    slice_count = max(1, round(raw_loc / max(500, raw_per_slice)))
    slice_count = min(slice_count, len(units))
    if slice_count == 1:
        return [list(units)]

    total_unit_loc = sum(u.total_lines for u in units)
    target_per_bucket = total_unit_loc / slice_count
    buckets: list[list[CodeUnit]] = []
    cur: list[CodeUnit] = []
    cur_loc = 0
    for idx, u in enumerate(units):
        remaining_units = len(units) - idx
        remaining_buckets = slice_count - len(buckets)
        if cur and remaining_buckets > 1 and (cur_loc + u.total_lines * 0.5 > target_per_bucket):
            buckets.append(cur)
            cur = []
            cur_loc = 0
        elif cur and remaining_units == remaining_buckets - 1:
            buckets.append(cur)
            cur = []
            cur_loc = 0
        cur.append(u)
        cur_loc += u.total_lines
    if cur:
        buckets.append(cur)
    return buckets


def _allocate_budgets(units: list[CodeUnit], body_budget: int) -> list[int]:
    """Distribute `body_budget` lines fairly across `units` without starving small ones."""
    if not units:
        return []
    # Reserve 2 overhead lines per unit for banner + blank separator
    usable = max(len(units) * 10, body_budget - len(units) * 2)
    raw_sizes = [u.total_lines for u in units]
    if sum(raw_sizes) <= usable:
        return raw_sizes

    # Water-filling allocation: small units keep full size, large units share remaining budget
    alloc = [0] * len(units)
    remaining = usable
    active = set(range(len(units)))
    while active:
        share = max(8, remaining // len(active))
        settled = [idx for idx in active if raw_sizes[idx] <= share]
        if not settled:
            # Distribute remaining proportionally with floor >= 10, slightly favoring DEFUNs
            weights = [1.35 if units[idx].kind == "defun" else 1.0 for idx in active]
            w_sum = sum(weights)
            for idx, w in zip(active, weights):
                alloc[idx] = max(10, int(remaining * (w / w_sum)))
            break
        for idx in settled:
            alloc[idx] = raw_sizes[idx]
            remaining -= raw_sizes[idx]
            active.remove(idx)
    return alloc


def render_slice(
    inv: dict[str, Any],
    slice_units: list[CodeUnit],
    slice_index: int,
    slice_count: int,
    target_loc: int,
    mode: str,
    anchor_patterns: list[str] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Render one condensed slice text and its Evidence v2 JSON metadata."""
    filename = inv["file"]
    stem = pathlib.Path(filename).stem
    slice_id = f"{stem}_s{slice_index:02d}"
    defvars: list[str] = inv["defvars"]

    header_lines = [
        f"=== SOURCE: emacs/src/{filename} | SLICE {slice_index}/{slice_count} ({mode}) ===",
        f"RAW_LOC: {inv['raw_loc']} | FILE_DEFUNS: {len(inv['all_defuns'])} | FILE_HELPERS: {len(inv['all_helpers'])} | FILE_DEFVARS: {len(defvars)}",
    ]
    if defvars:
        # Wrap DEFVAR list cleanly in compact lines
        dv_chunks = [", ".join(defvars[i : i + 10]) for i in range(0, min(len(defvars), 80), 10)]
        header_lines.append("DEFVARs:")
        for ch in dv_chunks:
            header_lines.append(f"  {ch}")
        if len(defvars) > 80:
            header_lines.append(f"  /* ... {len(defvars) - 80} additional DEFVARs in manifest ... */")
    if anchor_patterns:
        header_lines.append(f"ANCHORS: {', '.join(anchor_patterns)}")
    header_lines.append("")

    # Keep total slice_loc within ~[600, 800] (soft cap at target_loc + 60)
    max_total_loc = max(200, target_loc)
    body_budget = max(120, max_total_loc - len(header_lines))

    # If a slice has too many units to fit even at 12 lines each, prioritize DEFUNs + largest helpers
    selected_units = list(slice_units)
    dropped_units: list[CodeUnit] = []
    max_units_for_budget = max(4, body_budget // 14)
    if len(selected_units) > max_units_for_budget:
        defuns = [u for u in selected_units if u.kind == "defun"]
        helpers = [u for u in selected_units if u.kind == "helper"]
        keep_set: set[int] = set()
        for u in defuns[:max_units_for_budget]:
            keep_set.add(u.start_line)
        rem = max_units_for_budget - len(keep_set)
        if rem > 0:
            # Prefer helpers with the most branches
            for u in sorted(helpers, key=lambda x: (-len(x.branches), x.start_line))[:rem]:
                keep_set.add(u.start_line)
        new_sel = []
        for u in selected_units:
            if u.start_line in keep_set:
                new_sel.append(u)
            else:
                dropped_units.append(u)
        selected_units = new_sel

    budgets = _allocate_budgets(selected_units, body_budget)
    parts = list(header_lines)
    included_defuns: list[str] = []
    included_helpers: list[str] = []
    included_branches: list[str] = []
    uncovered_branches: list[str] = []

    for unit, u_budget in zip(selected_units, budgets):
        emitted, inc_b, om_b = condense_unit(unit, u_budget)
        tag = "DEFUN" if unit.kind == "defun" else ("STATIC HELPER" if unit.is_static else "HELPER")
        parts.append(
            f"--- {tag} {unit.name} (L{unit.start_line}-L{unit.end_line}, "
            f"{unit.total_lines} raw lines -> {len(emitted)} emitted) ---"
        )
        parts.extend(emitted)
        parts.append("")
        if unit.kind == "defun":
            included_defuns.append(unit.name)
        else:
            included_helpers.append(unit.name)
        included_branches.extend(inc_b)
        uncovered_branches.extend(om_b)

    for u in dropped_units:
        uncovered_branches.extend(b.tag() for b in u.branches)

    # In anchor or single-subset mode, also account for branches outside the selected subset
    selected_starts = {u.start_line for u in selected_units} | {u.start_line for u in dropped_units}
    outside_branches: list[str] = []
    if mode in ("anchor", "only_defun"):
        for u in inv["units"]:
            if u.start_line not in selected_starts:
                outside_branches.extend(b.tag() for b in u.branches)
        uncovered_branches.extend(outside_branches)

    # If a multi-slice bucket had zero internal truncation, still record file-outside branches
    # only if the file itself has uncovered branches outside this slice? Wait: keep per-slice
    # uncovered_branches explicitly populated with slice-omitted branches, and if empty while
    # other slices exist, record the file's other-slice uncovered branches (bounded cleanly)
    # so Evidence v2 never misreports 0 uncovered branches on a partial slice.
    other_slice_branch_count = 0
    if mode == "partition":
        other_branches = [
            b.tag()
            for u in inv["units"]
            if u.start_line not in selected_starts
            for b in u.branches
        ]
        other_slice_branch_count = len(other_branches)
        if not uncovered_branches and other_branches:
            uncovered_branches = other_branches

    inc_defun_set = set(included_defuns)
    uncovered_defuns = [d for d in inv["all_defuns"] if d not in inc_defun_set]
    content = "\n".join(parts)
    slice_loc = len(content.splitlines())

    meta = {
        "schema": "evidence_v2_slice",
        "file": filename,
        "slice_id": slice_id,
        "slice_index": slice_index,
        "slice_count": slice_count,
        "mode": mode,
        "raw_loc": inv["raw_loc"],
        "slice_loc": slice_loc,
        "condensation_ratio": round(slice_loc / max(1, inv["raw_loc"]), 4),
        "included_defuns": included_defuns,
        "uncovered_defuns": uncovered_defuns,
        "included_helpers": included_helpers,
        "included_branches": included_branches,
        "uncovered_branches": uncovered_branches,
        "counts": {
            "included_defuns": len(included_defuns),
            "uncovered_defuns": len(uncovered_defuns),
            "included_helpers": len(included_helpers),
            "included_branches": len(included_branches),
            "uncovered_branches": len(uncovered_branches),
            "other_slices_branches": other_slice_branch_count,
            "file_total_defuns": len(inv["all_defuns"]),
            "file_total_helpers": len(inv["all_helpers"]),
            "file_total_defvars": len(inv["defvars"]),
            "file_total_branches": len(inv["all_branches"]),
        },
    }
    return content, meta


def slice_c_file(
    source_path: pathlib.Path,
    out_dir: pathlib.Path,
    target_loc: int = 700,
    raw_per_slice: int = 2500,
    anchors: list[str] | None = None,
    only_defuns: list[str] | None = None,
) -> dict[str, Any]:
    """Slice a single Emacs C source file into out_dir and emit Evidence v2 manifest."""
    filename = source_path.name
    stem = source_path.stem
    text = source_path.read_text(encoding="utf-8", errors="ignore")
    inv = parse_c_inventory(filename, text)
    out_dir.mkdir(parents=True, exist_ok=True)

    units: list[CodeUnit] = inv["units"]
    if anchors:
        rxs = [re.compile(p) for p in anchors]
        matched = [
            u
            for u in units
            if any(rx.search(u.name) or rx.search(u.c_symbol) or any(rx.search(ln) for ln in u.lines[:6]) for rx in rxs)
        ]
        buckets = [matched]
        mode = "anchor"
    elif only_defuns:
        wanted = set(only_defuns)
        matched = [u for u in units if u.kind == "defun" and u.name in wanted]
        buckets = [matched]
        mode = "only_defun"
    else:
        buckets = partition_units(units, inv["raw_loc"], raw_per_slice)
        mode = "partition"

    slice_metas: list[dict[str, Any]] = []
    all_inc_defuns: set[str] = set()
    all_inc_helpers: set[str] = set()
    all_inc_branches: set[str] = set()

    for idx, bucket in enumerate(buckets, start=1):
        content, meta = render_slice(
            inv=inv,
            slice_units=bucket,
            slice_index=idx,
            slice_count=len(buckets),
            target_loc=target_loc,
            mode=mode,
            anchor_patterns=anchors,
        )
        txt_path = out_dir / f"{meta['slice_id']}.txt"
        json_path = out_dir / f"{meta['slice_id']}.json"
        txt_path.write_text(content, encoding="utf-8")
        meta["slice_txt_path"] = str(txt_path)
        meta["slice_json_path"] = str(json_path)
        json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        slice_metas.append(meta)
        all_inc_defuns.update(meta["included_defuns"])
        all_inc_helpers.update(meta["included_helpers"])
        all_inc_branches.update(meta["included_branches"])

    file_uncovered_defuns = [d for d in inv["all_defuns"] if d not in all_inc_defuns]
    file_uncovered_branches = [b for b in inv["all_branches"] if b not in all_inc_branches]

    manifest = {
        "schema": "evidence_v2_file_manifest",
        "file": filename,
        "source_path": str(source_path),
        "mode": mode,
        "raw_loc": inv["raw_loc"],
        "slice_count": len(slice_metas),
        "defvars": inv["defvars"],
        "all_defuns": inv["all_defuns"],
        "all_helpers": inv["all_helpers"],
        "included_defuns": sorted(all_inc_defuns),
        "uncovered_defuns": file_uncovered_defuns,
        "included_helpers": sorted(all_inc_helpers),
        "included_branch_count": len(all_inc_branches),
        "uncovered_branch_count": len(file_uncovered_branches),
        "total_branch_count": len(inv["all_branches"]),
        "uncovered_branches_sample": file_uncovered_branches[:100],
        "slices": [
            {
                "slice_id": m["slice_id"],
                "slice_loc": m["slice_loc"],
                "slice_txt_path": m["slice_txt_path"],
                "slice_json_path": m["slice_json_path"],
                "counts": m["counts"],
            }
            for m in slice_metas
        ],
    }
    manifest_path = out_dir / f"{stem}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def resolve_c_source(file_arg: str, emacs_src: pathlib.Path) -> pathlib.Path:
    p = pathlib.Path(file_arg)
    if p.is_file():
        return p.resolve()
    cand = emacs_src / file_arg
    if cand.is_file():
        return cand.resolve()
    cand2 = REPO_ROOT / file_arg
    if cand2.is_file():
        return cand2.resolve()
    raise FileNotFoundError(f"C source file not found: {file_arg} (searched {emacs_src})")


def run_self_test(emacs_src: pathlib.Path) -> int:
    """Verify deterministic slicing & Evidence v2 metadata on minibuf.c, callproc.c, xdisp.c."""
    targets = ["minibuf.c", "callproc.c", "xdisp.c"]
    summary: dict[str, Any] = {"self_test": "c_slicer", "files": {}, "anchor_test": {}}

    with tempfile.TemporaryDirectory(prefix="bloodmacs_c_slicer_test_") as tmp:
        tmp_dir = pathlib.Path(tmp)
        for fname in targets:
            src = resolve_c_source(fname, emacs_src)
            out_dir = tmp_dir / src.stem
            manifest = slice_c_file(src, out_dir, target_loc=700, raw_per_slice=2500)

            assert manifest["raw_loc"] > 1000, f"{fname}: unexpected raw_loc={manifest['raw_loc']}"
            assert manifest["slice_count"] >= 1, f"{fname}: no slices emitted"
            assert len(manifest["all_defuns"]) > 0, f"{fname}: no DEFUNs extracted"
            assert len(manifest["all_helpers"]) > 0, f"{fname}: no C helpers extracted"
            assert len(manifest["defvars"]) > 0, f"{fname}: no DEFVARs extracted"

            # Verify every emitted slice JSON parses cleanly and carries Evidence v2 fields
            required_keys = {
                "file",
                "raw_loc",
                "slice_loc",
                "included_defuns",
                "included_helpers",
                "included_branches",
                "uncovered_branches",
                "uncovered_defuns",
            }
            total_inc_branches = 0
            total_unc_branches = 0
            max_slice_loc = 0
            for s_entry in manifest["slices"]:
                meta = json.loads(pathlib.Path(s_entry["slice_json_path"]).read_text(encoding="utf-8"))
                missing = required_keys - set(meta.keys())
                assert not missing, f"{fname} {s_entry['slice_id']}: missing keys {missing}"
                assert meta["slice_loc"] <= 860, (
                    f"{fname} {s_entry['slice_id']}: slice_loc={meta['slice_loc']} exceeds bound"
                )
                assert len(meta["included_branches"]) > 0, (
                    f"{fname} {s_entry['slice_id']}: empty included_branches"
                )
                assert len(meta["uncovered_branches"]) > 0, (
                    f"{fname} {s_entry['slice_id']}: empty uncovered_branches"
                )
                total_inc_branches += len(meta["included_branches"])
                total_unc_branches += len(meta["uncovered_branches"])
                max_slice_loc = max(max_slice_loc, meta["slice_loc"])

            assert manifest["included_branch_count"] > 0, f"{fname}: 0 included branches in manifest"
            assert manifest["uncovered_branch_count"] > 0, f"{fname}: 0 uncovered branches in manifest"
            assert (
                manifest["included_branch_count"] + manifest["uncovered_branch_count"]
                == manifest["total_branch_count"]
            ), f"{fname}: branch accounting mismatch"

            summary["files"][fname] = {
                "raw_loc": manifest["raw_loc"],
                "slices": manifest["slice_count"],
                "max_slice_loc": max_slice_loc,
                "defuns": len(manifest["all_defuns"]),
                "helpers": len(manifest["all_helpers"]),
                "defvars": len(manifest["defvars"]),
                "included_branches": manifest["included_branch_count"],
                "uncovered_branches": manifest["uncovered_branch_count"],
                "total_branches": manifest["total_branch_count"],
            }

        # Verify explicit anchor slicing on xdisp.c (interactive Track 3 mode)
        xdisp_src = resolve_c_source("xdisp.c", emacs_src)
        anchor_dir = tmp_dir / "xdisp_anchors"
        a_manifest = slice_c_file(
            xdisp_src,
            anchor_dir,
            target_loc=650,
            anchors=[
                r"^load_overlay_strings$",
                r"^handle_display_prop$",
                r"^resize_mini_window$",
                r"^display_mode_line$",
            ],
        )
        assert a_manifest["slice_count"] == 1
        a_meta = json.loads(pathlib.Path(a_manifest["slices"][0]["slice_json_path"]).read_text(encoding="utf-8"))
        assert len(a_meta["included_helpers"]) >= 3, f"anchor helpers missing: {a_meta['included_helpers']}"
        assert len(a_meta["included_branches"]) > 0
        assert len(a_meta["uncovered_branches"]) > 0
        summary["anchor_test"] = {
            "file": "xdisp.c",
            "slice_loc": a_meta["slice_loc"],
            "included_helpers": a_meta["included_helpers"],
            "included_branches": len(a_meta["included_branches"]),
            "uncovered_branches": len(a_meta["uncovered_branches"]),
        }

    summary["status"] = "PASS"
    print(json.dumps(summary, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Deterministic zero-token summary-first C slicer for emacs/src/*.c"
    )
    ap.add_argument("--file", type=str, help="C filename (e.g. minibuf.c) or path to slice")
    ap.add_argument("--out-dir", type=pathlib.Path, help="Output directory for slices and Evidence v2 JSON")
    ap.add_argument("--emacs-src", type=pathlib.Path, default=DEFAULT_EMACS_SRC, help="Path to emacs/src")
    ap.add_argument("--target-loc", type=int, default=700, help="Target condensed slice size in LOC (default 700)")
    ap.add_argument("--raw-per-slice", type=int, default=2500, help="Raw C LOC per slice (default 2500)")
    ap.add_argument("--anchor", action="append", default=None, help="Regex anchor pattern (repeatable)")
    ap.add_argument("--only-defun", action="append", default=None, help="Filter to specific DEFUN name (repeatable)")
    ap.add_argument("--inventory-only", action="store_true", help="Print JSON inventory without writing slices")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification on minibuf.c, callproc.c, xdisp.c")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test(args.emacs_src)

    if not args.file:
        ap.error("--file is required unless --self-test is set")

    src_path = resolve_c_source(args.file, args.emacs_src)
    if args.inventory_only:
        inv = parse_c_inventory(src_path.name, src_path.read_text(encoding="utf-8", errors="ignore"))
        payload = {
            "file": inv["file"],
            "raw_loc": inv["raw_loc"],
            "defvars": inv["defvars"],
            "defuns": inv["all_defuns"],
            "helpers": inv["all_helpers"],
            "total_branches": len(inv["all_branches"]),
        }
        print(json.dumps(payload, indent=2))
        return 0

    if not args.out_dir:
        ap.error("--out-dir is required unless --self-test or --inventory-only is set")

    manifest = slice_c_file(
        source_path=src_path,
        out_dir=args.out_dir,
        target_loc=args.target_loc,
        raw_per_slice=args.raw_per_slice,
        anchors=args.anchor,
        only_defuns=args.only_defun,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
