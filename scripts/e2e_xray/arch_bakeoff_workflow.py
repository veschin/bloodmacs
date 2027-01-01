"""Competitive 3-Way Isotope Architecture Bake-Off Workflow (6 Modules x 3 Competing Architects + 6 Empirical Judges + Chief Coherency Synthesis).

Grounded strictly in the measured GLOBAL_ARCHITECTURE_ATLAS.json + Blood 0.0.22 learning PoCs.
Pure Python stdlib only.
"""

import json
from pathlib import Path

REPO = Path(WORKSPACES[0])
ATLAS_PATH = REPO / "e2e_xray_out" / "GLOBAL_ARCHITECTURE_ATLAS.json"
POCS_PATH = REPO / "artifacts" / "audit" / "isotope_learning_pocs.json"
OUT_ROOT = REPO / "docs" / "arch" / "isotope"
OUT_ROOT.mkdir(parents=True, exist_ok=True)

atlas_text = ATLAS_PATH.read_text() if ATLAS_PATH.exists() else "{}"
pocs_text = POCS_PATH.read_text() if POCS_PATH.exists() else "{}"
# Compact atlas summary for prompts (keep full metrics, trim long scenario list if huge)
atlas_obj = json.loads(atlas_text)
atlas_compact = json.dumps({k: v for k, v in atlas_obj.items() if k != "scenarios"}, indent=2)

PROPOSAL_SCHEMA = {
    "type": "object",
    "properties": {
        "module_id": {"type": "string"},
        "branch_id": {"type": "string"},
        "title": {"type": "string"},
        "core_data_structures": {"type": "array", "items": {"type": "string"}},
        "fast_path_design": {"type": "string"},
        "guarded_cold_escape": {"type": "string"},
        "blood_022_alignment": {"type": "string"},
        "targeted_atlas_bottlenecks": {"type": "array", "items": {"type": "string"}},
        "predicted_speedup_range": {"type": "string"},
        "predicted_ram_impact": {"type": "string"},
        "honest_risks_and_failure_modes": {"type": "array", "items": {"type": "string"}},
        "poc_verification_experiment": {"type": "string"},
    },
    "required": [
        "module_id", "branch_id", "title", "core_data_structures",
        "fast_path_design", "guarded_cold_escape", "blood_022_alignment",
        "targeted_atlas_bottlenecks", "predicted_speedup_range", "predicted_ram_impact",
        "honest_risks_and_failure_modes", "poc_verification_experiment",
    ],
}

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "module_id": {"type": "string"},
        "winner_branch_id": {"type": "string"},
        "hybrid_borrowings": {"type": "array", "items": {"type": "string"}},
        "scores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "branch_id": {"type": "string"},
                    "drop_in_invariant_fit_25": {"type": "number"},
                    "atlas_bottleneck_impact_25": {"type": "number"},
                    "ram_and_gc_fit_15": {"type": "number"},
                    "blood_022_feasibility_15": {"type": "number"},
                    "coupling_boundary_fit_10": {"type": "number"},
                    "risk_and_poc_clarity_10": {"type": "number"},
                    "total_100": {"type": "number"},
                    "verdict_note": {"type": "string"},
                },
                "required": ["branch_id", "total_100", "verdict_note"],
            },
        },
        "why_winner_beats_others": {"type": "string"},
        "rejected_branches_fatal_weaknesses": {"type": "array", "items": {"type": "string"}},
        "first_poc_experiment": {"type": "string"},
    },
    "required": ["module_id", "winner_branch_id", "scores", "why_winner_beats_others", "rejected_branches_fatal_weaknesses", "first_poc_experiment"],
}

COHERENCY_SCHEMA = {
    "type": "object",
    "properties": {
        "coherent": {"type": "boolean"},
        "cross_module_contracts": {"type": "array", "items": {"type": "string"}},
        "resolved_tensions": {"type": "array", "items": {"type": "string"}},
        "ordered_poc_roadmap": {"type": "array", "items": {"type": "string"}},
        "executive_summary": {"type": "string"},
    },
    "required": ["coherent", "cross_module_contracts", "resolved_tensions", "ordered_poc_roadmap", "executive_summary"],
}

MODULES = [
    {
        "id": "M1_Memory_Values",
        "name": "Memory, Tagged Values, Strings & GC",
        "branches": [
            ("A_Nursery_Arena_SSO", "8B tagged Value + 24B Copy InlineRawStr (SSO) + bump generational nursery + scoped std.mem.Arena scratch + 64-bit bitmap old-gen slabs"),
            ("B_Immix_NaNBox_Intern", "NaN-boxed Value + Immix mark-region opportunistic evacuating GC + global string interning/rope chunks"),
            ("C_DualRegion_COW", "8B tagged Value + split thread-local ephemeral copying regions + Copy-on-Write byte-slice strings + refcounted large objects"),
        ],
    },
    {
        "id": "M2_Execution_Compiler",
        "name": "Elisp Execution Engine, Bytecode VM & Native JIT",
        "branches": [
            ("A_RegVM_BaselineJIT_IC", "Register-based bytecode lowering from .elc + fast baseline x86-64 JIT + polymorphic inline call/symbol caches + 32B Copy unwind + lazy match-data"),
            ("B_DirectThread_TraceJIT", "Direct-threaded stack VM (zero lowering) + hot-loop tracing JIT + speculative fixnum/ASCII guards"),
            ("C_AOT_ElcCache_LLVM", "Persistent ahead-of-time native compilation cache (.elc -> native code via Cranelift/LLVM) + lightweight bytecode fallback"),
        ],
    },
    {
        "id": "M3_Document_Syntax_Search",
        "name": "Document Buffer, Text Properties, Overlays, Syntax & Regex Kernel",
        "branches": [
            ("A_DualGap_CursorInterval_SoA", "ASCII-fast Dual-Mode Gap Buffer (guarded raw-byte escape) + SIMD line/UTF-8 index + cursor-cached interval tree + @derive(SoA) overlays + incremental syntax-ppss cache + compiled DFA/NFA regex cache"),
            ("B_BTreeRope_UnifiedTree", "B-Tree Rope storing text + byte/char/line/UTF-8/text-prop/syntax-state summaries in one unified balanced tree + interval-tree overlays + hybrid regex"),
            ("C_PieceTable_Persistent", "Immutable Piece Table with structural sharing for O(1) undo snapshots & zero-copy reader threads + side-table intervals/overlays + lazy syntax rebuild"),
        ],
    },
    {
        "id": "M4_Reactor_VFS_Loader",
        "name": "OS Reactor, VFS/Loader, Subprocesses & Concurrency",
        "branches": [
            ("A_VFSIndex_ZeroForkGit_Poll", "In-memory inotify-invalidated load-path VFS index (kills 200k openat) + native libgit2 Zero-Fork interceptor for hot read-only git rev-parse/status/log + unified std.sys.Poll + TimerHeap + PoolTasks for multi-ms work"),
            ("B_StatCache_GitCoProc", "TTL stat/dir cache + persistent background git cat-file/status co-process pool + epoll/io_uring async I/O"),
            ("C_BundleSnapshot_AsyncIO", "Pre-indexed Doom/Lisp package bundle archive (.idmp mmap) + generic subprocess pool + lazy file-name-handler fast guard"),
        ],
    },
    {
        "id": "M5_Scene_Layout_Redisplay",
        "name": "Viewport Scene Graph, Layout & Pure Redisplay",
        "branches": [
            ("A_PureViewport_RetainedDL", "Pure zero-I/O viewport-only retained DisplayList + damage-rect dirty tracking + single-pass cursor merge of text-props/overlays + O(viewport) long-line slicing"),
            ("B_LineCacheMatrix_ScrollBlit", "Incremental 2D glyph matrix with line-hash caching + terminal/GPU scroll-blit deltas + lazy wrapping"),
            ("C_ImmediateTile_GPUAtlas", "Immediate-mode tile-based scene builder + shared text shaping cache + unified cell/glyph emitter for TTY and GUI"),
        ],
    },
    {
        "id": "M6_Surface_Daemon_ABI",
        "name": "Frontends (TTY/GUI), Daemon IPC & C-ABI (emacs-module.h v32)",
        "branches": [
            ("A_ThinSurface_PinTableABI", "Strict headless core emitting DisplayList -> thin TTY (VT100 diff) & GTK3/Wayland (Pango/Cairo C-bridge) & Daemon Unix socket frontends + zero-copy handle/pin-table emacs-module.h v32 ABI (supports vterm/treesit .so)"),
            ("B_FrameServer_GPUWindow", "Always-on headless Frame Server + custom wgpu/Vulkan GPU frontend + RPC proxy for TTY/client + isolated C-ABI bridge"),
            ("C_EmbeddedDirect_StaticABI", "Direct single-process event loop owning Wayland/TTY + direct pointer-passing C-ABI with GC stop-the-world pin"),
        ],
    },
]

phase("Bake-Off Phase 1: 18 Competing Principal Architects (6 Modules x 3 Branches)")

tasks = []
for m in MODULES:
    for bid, bdesc in m["branches"]:
        tasks.append({"module": m, "branch_id": bid, "branch_desc": bdesc})


async def propose_one(item):
    m = item["module"]
    bid = item["branch_id"]
    bdesc = item["branch_desc"]
    prompt = f"""You are a Principal Systems Architect competing in a 3-way architecture bake-off for **Isotope** (clean-room native rewrite of GNU Emacs 32.0.50 in Blood 0.0.22; priorities: #1 100% Drop-in Replacement, #2 Xx faster across all parameters; fLP/P4+ is OUT OF SCOPE).

Your assigned module: **{m['id']} ({m['name']})**
Your assigned competing architecture branch: **{bid}** — {bdesc}

Below is the **LIVE MEASURED GLOBAL E2E ARCHITECTURE ATLAS** recorded from unmodified GNU Emacs 32 across real core & Doom workflows:
```json
{atlas_compact}
```

And our **VERIFIED BLOOD 0.0.22 LEARNING PoC MEASUREMENTS**:
```json
{pocs_text}
```

Blood 0.0.22 mandatory rules:
- NEVER copy non-Copy structs out of slices (`let x = v[i]` deep-clones); NEVER store fixed `[T; N]` inside `Vec<Struct>` for hot indexing; `@derive(Copy)` <= 64B; `std.mem.Arena` is lexically non-escaping (9.5x faster); 1-core `u8x64` SIMD hits 144 GB/s (3x faster), while `PoolTasks` is ONLY faster on multi-ms CPU work (1.82x slower on sub-ms scans); `@derive(std.SoA)` is 7.77x faster on linear 2-field scans.

Engineer the STRONGEST, MOST HONEST architectural proposal for branch `{bid}`:
- Cite exact measured numbers from the Atlas above (e.g., `openat`, ephemeral death %, `parse_partial_sexp`, edit locality %, avg string bytes, coupling edges).
- Show clearly how your Fast Path (99%) stays ultra-fast while your Guarded Cold Escape Path (1%) guarantees 100% Emacs 32 Drop-in semantics.
- Be brutally honest about your branch's real weaknesses and specify a concrete, falsifiable PoC benchmark experiment.
- Do NOT write files; return your structured JSON via `finish`."""
    try:
        res = await agent(prompt, PROPOSAL_SCHEMA, role=f"Arch:{m['id']}:{bid}", model="inherit")
        log(f"[proposal] {m['id']}/{bid}: {res.get('predicted_speedup_range')}")
        return {"ok": True, "module_id": m["id"], "branch_id": bid, "proposal": res}
    except Exception as exc:
        log(f"[proposal-err] {m['id']}/{bid}: {exc}")
        return {"ok": False, "module_id": m["id"], "branch_id": bid, "error": str(exc)}


proposals_raw = await parallel(tasks, propose_one)

by_module = {}
for p in proposals_raw:
    if p["ok"]:
        by_module.setdefault(p["module_id"], []).append(p["proposal"])

(OUT_ROOT / "competing_proposals_18.json").write_text(json.dumps(by_module, indent=2))

phase("Bake-Off Phase 2: 6 Independent Empirical Judges (1 per Module)")


async def judge_one(m):
    mid = m["id"]
    cands = by_module.get(mid, [])
    prompt = f"""You are an Independent Principal Judge scoring 3 competing architecture proposals for Isotope module **{mid} ({m['name']})**.

Score STRICTLY against the live measured E2E Atlas and Blood 0.0.22 PoCs — zero sycophancy, punish hand-waving or Blood-taboo violations ruthlessly.

Measured Global E2E Atlas:
```json
{atlas_compact}
```

Blood 0.0.22 PoC Benchmarks:
```json
{pocs_text}
```

The 3 Competing Proposals for `{mid}`:
```json
{json.dumps(cands, indent=2)}
```

Rubric (100 points total):
1. `drop_in_invariant_fit_25` (0-25): 100% Emacs 32 semantic fidelity with clean Fast Path + Guarded Cold Escape.
2. `atlas_bottleneck_impact_25` (0-25): Directly eliminates the real #1/#2 measured bottlenecks in the Atlas.
3. `ram_and_gc_fit_15` (0-15): Slashes peak RSS and 80-99.5% ephemeral GC churn.
4. `blood_022_feasibility_15` (0-15): Idiomatic, taboo-free Blood 0.0.22 implementation.
5. `coupling_boundary_fit_10` (0-10): Matches the Atlas `global_data_coupling_graph` tight-kernel vs loose-boundary split.
6. `risk_and_poc_clarity_10` (0-10): Concrete low-risk PoC path and honest failure-mode engineering.

Pick ONE clear `winner_branch_id` (you may list 1-2 specific `hybrid_borrowings` from losing branches if strictly superior), list exact fatal weaknesses of rejected branches, and define the #1 PoC experiment to prove the winner. Do NOT write files; return JSON via `finish`."""
    try:
        res = await agent(prompt, JUDGE_SCHEMA, role=f"Judge:{mid}", model="inherit")
        log(f"[verdict] {mid} -> WINNER: {res.get('winner_branch_id')}")
        return {"ok": True, "module_id": mid, "verdict": res}
    except Exception as exc:
        log(f"[judge-err] {mid}: {exc}")
        return {"ok": False, "module_id": mid, "error": str(exc)}


verdicts_raw = await parallel(MODULES, judge_one)
verdicts = {v["module_id"]: v["verdict"] for v in verdicts_raw if v["ok"]}
(OUT_ROOT / "judge_verdicts_6.json").write_text(json.dumps(verdicts, indent=2))

phase("Bake-Off Phase 3: Chief Architect Cross-Module Coherency Audit")

winners_bundle = {}
for m in MODULES:
    mid = m["id"]
    v = verdicts.get(mid, {})
    wid = v.get("winner_branch_id")
    win_prop = next((p for p in by_module.get(mid, []) if p["branch_id"] == wid), None)
    winners_bundle[mid] = {"verdict": v, "winning_proposal": win_prop}

coherency_prompt = f"""You are the Chief Systems Architect auditing cross-module coherency of the 6 winning Isotope module branches before locking the architecture.

Winning Branches (`M1..M6`):
```json
{json.dumps(winners_bundle, indent=2)}
```

Measured Global E2E Atlas summary:
```json
{atlas_compact}
```

Verify that all 6 winning branches compose cleanly with ZERO contradictory assumptions (value tagging between M1/M2/M6, buffer/syntax/text-prop ownership between M1/M3/M5, VFS/Git/Reactor threading between M2/M4/M6, DisplayList between M3/M5/M6).
Produce:
- `coherent`: true/false
- `cross_module_contracts`: exact crisp contracts binding M1..M6 together
- `resolved_tensions`: any subtle boundary tensions and how they are cleanly resolved
- `ordered_poc_roadmap`: ordered PoC-first vertical slices (prove E2E on real Emacs workloads step by step)
- `executive_summary`: concise high-level architectural summary

Do NOT write files; return JSON via `finish`."""

coherency = await agent(coherency_prompt, COHERENCY_SCHEMA, role="Chief Architect Coherency", model="inherit")

final_bundle = {
    "winners": winners_bundle,
    "coherency": coherency,
}
(OUT_ROOT / "ISOTOPE_WINNING_ARCHITECTURE.json").write_text(json.dumps(final_bundle, indent=2))
log("Saved ISOTOPE_WINNING_ARCHITECTURE.json")
print(json.dumps({
    "winners": {k: v["verdict"].get("winner_branch_id") for k, v in winners_bundle.items()},
    "coherent": coherency.get("coherent"),
}, indent=2))
