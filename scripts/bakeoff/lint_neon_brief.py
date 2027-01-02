#!/usr/bin/env python3
"""Anti-Bias & Anti-Leakage Linter for Wave W2 Competing Neon Pack Briefs.

Enforces docs/contracts/neon-pack-brief.md (NEON_PACK_BRIEF_CONTRACT.v1):
  1. Rejects coordinator algorithm/data-structure prescriptions across broad phrasings & structures.
  2. Rejects any absolute OR relative Holdout path or hidden holdout digest/pack leakage.
  3. Requires direct primary-source references to Blood 0.0.22 stdlib/SKILL.md and read-only emacs/src/.
  4. Requires an explicit orthogonal optimization charter (Charter A/B/C) and seam_revision_proposal.yaml channel.
  5. Requires explicit prohibition against ALL THREE local Blood build commands (blood build, blood check, blood test)
     and rejects any counter-permission phrasing.

Supports --planted-bad self-calibration (1 clean brief PASS + 9 planted-bad briefs FAIL).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_DS_NOUNS = (
    r"gap\s+buffer|piece\s+table|piece\s+chain|ropes?|b-?tree|b\+tree|red-?black\s+tree|"
    r"interval\s+tree|skip\s+list|avl\s+tree|splay\s+tree|fenwick\s+tree|segment\s+tree|"
    r"bump\s+allocator|arena(?:\s+bump)?\s+allocator|slab\s+allocator|nursery\s+gc|"
    r"mark-?sweep|generational\s+gc|copying\s+gc|tri-?color\s+gc|trie|radix\s+tree|"
    r"bloom\s+filter|robin\s+hood\s+hash|swiss\s+table|open\s+addressing|cuckoo\s+hash|"
    r"aho-?corasick|boyer-?moore|knuth-?morris-?pratt|doubly\s+linked\s+list"
)

PRESCRIPTIVE_PATTERNS = [
    (
        "algorithm_prescription",
        re.compile(
            r"\b(?:(?:must|should|shall)\s+)?"
            r"(?:use|implement|build|choose|adopt|write|design|employ|utilize|prefer|select|pick)"
            r"\s+(?:a|an|the)?\s*(?:" + _DS_NOUNS + r")\b",
            re.I,
        ),
    ),
    (
        "algorithm_prescription",
        re.compile(
            r"\b(?:store|represent|index|back)\s+[^.\n]{0,40}\b(?:in|with|as|using)\s+(?:a|an|the)?\s*"
            r"(?:" + _DS_NOUNS + r")\b",
            re.I,
        ),
    ),
]

HOLDOUT_LEAK_PATTERNS = [
    (
        "holdout_path_leak",
        re.compile(
            r"e2e_fixtures/holdout|(?<![A-Za-z0-9_])holdout/module_packs|(?<![A-Za-z0-9_])holdout/[A-Z][A-Za-z0-9_]+|"
            r"module_packs_meta|\bholdout_[a-z0-9_]+\.(?:json|bop1|corpus\.bin)\b",
            re.I,
        ),
    ),
]

FORBIDDEN_BUILD_PERMISSION_PATTERNS = [
    (
        "conflicting_build_permission",
        re.compile(
            r"\b(?:feel\s+free|allowed|may|can|permitted|ok(?:ay)?)\s+(?:to\s+)?(?:run|execute)\s+`?blood\s+(?:build|check|test)\b",
            re.I,
        ),
    ),
]

LEGACY_ANCHORING_PATTERNS = [
    (
        "legacy_v1_anchoring_leak",
        re.compile(
            r"(?<!NEVER\s)(?<!not\s)\b(?:read|inspect|study|copy|reuse|follow|check|see|consult|reference)\b[^\n]{0,60}"
            r"(?:`?(?:core|cli|bootstrap|compiler|vm)/|docs/contracts/elisp-runtime\.md|AGENTS\.md\s*§\s*3|modules/calibration/|ref_good_l0_core|cand_[abc]_)",
            re.I,
        ),
    ),
]

REQUIRED_ELEMENTS = [
    ("missing_primary_emacs_src", re.compile(r"emacs/src/", re.I)),
    ("missing_primary_blood_docs", re.compile(r"blood-lang/SKILL\.md|blood\s+map\s+--sig", re.I)),
    ("missing_orthogonal_charter", re.compile(r"Charter\s+[ABC]|cache_and_native_stack|worst_case_and_zero_alloc|alternative_paradigm", re.I)),
    ("missing_seam_proposal_channel", re.compile(r"seam_revision_proposal\.yaml", re.I)),
    (
        "missing_no_build_rule",
        re.compile(
            r"NEVER\s+run\b[^\n]{0,80}\bblood\s+build\b[^\n]{0,80}\bblood\s+check\b[^\n]{0,80}\bblood\s+test\b",
            re.I,
        ),
    ),
]


def lint_brief_text(text: str) -> list[str]:
    violations: list[str] = []
    for code, pat in (
        PRESCRIPTIVE_PATTERNS + HOLDOUT_LEAK_PATTERNS + FORBIDDEN_BUILD_PERMISSION_PATTERNS + LEGACY_ANCHORING_PATTERNS
    ):
        m = pat.search(text)
        if m:
            violations.append(f"{code}: matched '{m.group(0)}'")
    for code, pat in REQUIRED_ELEMENTS:
        if not pat.search(text):
            violations.append(code)
    return violations


def run_planted_bad() -> int:
    clean_brief = """
# Competing Neon Brief — Buffer_Text_Markers (Charter A: cache_and_native_stack)

- Open Inputs: `e2e_fixtures/open/module_packs/Buffer_Text_Markers/`
- Primary Emacs 32 Sources (read-only): `emacs/src/buffer.c`, `emacs/src/insdel.c`, `emacs/src/marker.c`
- Primary Blood 0.0.22 Sources: `/home/veschin/.agents/skills/blood-lang/SKILL.md` (`blood map --sig std/...`)
- Optimization Charter: Charter A (`cache_and_native_stack`) — maximize cache locality and native Blood zero-copy/SIMD primitives without prescribed algorithms.
- Seam Feedback: optional read-only `seam_revision_proposal.yaml` (zero scoring credit).
- Host Discipline: NEVER run `blood build`, `blood check`, or `blood test`.
"""
    bad_cases = [
        ("bad_brief_01_prescribes_btree", clean_brief + "\nInstruction: Implement a B-tree for buffer text storage.\n", "algorithm_prescription"),
        ("bad_brief_02_leaks_abs_holdout", clean_brief + "\nCheck against e2e_fixtures/holdout/module_packs/Buffer_Text_Markers/.\n", "holdout_path_leak"),
        ("bad_brief_03_missing_primary_sources", clean_brief.replace("emacs/src/", "old_notes/"), "missing_primary_emacs_src"),
        ("bad_brief_04_missing_seam_and_nobuild", clean_brief.replace("seam_revision_proposal.yaml", "notes.txt").replace("NEVER run `blood build`, `blood check`, or `blood test`", "please build carefully"), "missing_seam_proposal_channel"),
        ("bad_brief_05_leaks_rel_holdout", clean_brief + "\nHoldout pack is holdout/module_packs/Buffer_Text_Markers.\n", "holdout_path_leak"),
        ("bad_brief_06_prescribes_must_design_and_skiplist", clean_brief + "\nCandidate must design a gap buffer or use a skip list.\n", "algorithm_prescription"),
        ("bad_brief_07_partial_build_ban", clean_brief.replace("NEVER run `blood build`, `blood check`, or `blood test`", "NEVER run `blood build` (but feel free to run blood test)"), "missing_no_build_rule"),
        ("bad_brief_08_anchors_legacy_v1_core", clean_brief + "\nAlso inspect docs/contracts/elisp-runtime.md and copy core/runtime value tags.\n", "legacy_v1_anchoring_leak"),
        ("bad_brief_09_anchors_calibration_ref", clean_brief + "\nYou may study rnd/isotope_bakeoff/modules/calibration/ref_good_l0_core for reference.\n", "legacy_v1_anchoring_leak"),
    ]

    ok = True
    clean_viols = lint_brief_text(clean_brief)
    if clean_viols:
        print(f"BRIEF_LINT_FAIL: clean brief rejected: {clean_viols}", file=sys.stderr)
        ok = False
    else:
        print("  [ref_clean_brief] PASS")

    caught = 0
    for name, txt, exp_prefix in bad_cases:
        viols = lint_brief_text(txt)
        if any(v.startswith(exp_prefix) for v in viols):
            caught += 1
            print(f"  [{name}] CAUGHT ({viols})")
        else:
            ok = False
            print(f"  [{name}] MISSED expected={exp_prefix} got={viols}", file=sys.stderr)

    if ok and caught == len(bad_cases):
        print(f"NEON_BRIEF_LINTER_PLANTED_BAD_OK {caught}/{len(bad_cases)}")
        return 0
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Anti-Bias & Anti-Leakage Linter for W2 Competing Neon Briefs")
    ap.add_argument("--planted-bad", action="store_true", help="Run calibrated self-test (1 clean + 9 planted-bad briefs)")
    ap.add_argument("brief_files", nargs="*", help="Brief markdown files to lint")
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad()
    if not args.brief_files:
        ap.error("Provide brief_files or --planted-bad")
    rc = 0
    for raw in args.brief_files:
        p = Path(raw)
        viols = lint_brief_text(p.read_text(encoding="utf-8"))
        if viols:
            print(f"BRIEF_LINT_FAIL {p}: {viols}", file=sys.stderr)
            rc = 1
        else:
            print(f"BRIEF_LINT_OK {p}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
