# Wave W1 Glue PoC Specification (`G1..G4`) — Self-Contained Architect Contract

Read `AGENTS.md` (§0, §4 Blood 0.0.22 taboos) and this specification BEFORE authoring any files.
**Strict Isolation Rules:**
- Author files ONLY inside your assigned directory (`rnd/isotope_bakeoff/glue/<your_candidate>/`).
- **NEVER read `e2e_fixtures/holdout/`** (Hidden Holdout is Judge-only). You may inspect `e2e_fixtures/open/glue/*.json` and `rnd/isotope_bakeoff/glue/calibration/ref_good_glue/` for verified Blood 0.0.22 syntax/JSON/CLI idioms.
- **NEVER run `blood build`, `blood check`, or `blood test`** — only the coordinator runs sequential builds (`nice -n 19`).

---

## 1. Mandatory 14-Module Acyclic Blood 0.0.22 Workspace Layout (`L0..L6`)

Every real W1 glue candidate MUST be a Blood 0.0.22 `Workspace` (`workspace.blood`) containing **all 14 W0 modules** as separate packages matching `docs/arch/isotope/module_ownership_map.yaml` (`0` SCC cycles, strict layer monotonicity `L_src >= L_dst`), plus two thin composition-root binary packages `app` (`entry: "app.main"`) and `app_raw` (`entry: "app_raw.main"`):

| Package Dir | Layer | W0 Module ID | Allowed Core Deps (Strict Subset of W0 38 DAG Edges) | `caps` |
|---|---|---|---|---|
| `pkg_l0_core` | L0 | `Core_Values_GC` | `[]` | `[]` |
| `pkg_l1_coding` | L1 | `Coding_Mule` | `["pkg_l0_core"]` | `[]` |
| `pkg_l2_vfs` | L2 | `VFS_Files` | `["pkg_l0_core", "pkg_l1_coding"]` | `[]` |
| `pkg_l2_buffer` | L2 | `Buffer_Text_Markers` | `["pkg_l0_core", "pkg_l1_coding"]` | `[]` |
| `pkg_l3_textprops` | L3 | `TextProps_Overlays` | `["pkg_l0_core", "pkg_l2_buffer"]` | `[]` |
| `pkg_l3_search` | L3 | `Search_Syntax` | `["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer", "pkg_l3_textprops"]` | `[]` |
| `pkg_l4_eval` | L4 | `ElispVM_Eval` | `["pkg_l0_core", "pkg_l1_coding", "pkg_l2_vfs", "pkg_l2_buffer", "pkg_l3_textprops", "pkg_l3_search"]` | `[]` |
| `pkg_l4_runtime` | L4 | `Runtime_EventLoop` | `["pkg_l0_core", "pkg_l1_coding", "pkg_l2_vfs"]` | `[]` |
| `pkg_l5_input` | L5 | `Input_CmdLoop` | `["pkg_l0_core", "pkg_l2_buffer", "pkg_l4_eval", "pkg_l4_runtime"]` | `[]` |
| `pkg_l5_obs` | L5 | `Observability_Dump` | `["pkg_l0_core", "pkg_l2_vfs", "pkg_l4_eval", "pkg_l4_runtime"]` | `[]` |
| `pkg_l5_display` | L5 | `Display_Core` | `["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer", "pkg_l3_textprops", "pkg_l3_search"]` | `[]` |
| `pkg_l6_gui` | L6 | `GUI_PGTK_Fonts` | `["pkg_l0_core", "pkg_l1_coding", "pkg_l5_display"]` | `[]` |
| `pkg_l6_codecs` | L6 | `NativeCodecs_Data` | `["pkg_l0_core"]` | `[]` |
| `pkg_l6_ffi` | L6 | `FFI_DynamicModules` | `["pkg_l0_core"]` | `[]` |
| `app` | Root | Composition Root (traced OFF/ON) | All 14 core packages | `[.Fs, .Env, .Stdio, .Clock]` |
| `app_raw` | Root | Uninstrumented Baseline (`--no-trace`) | All 14 core packages | `[.Fs, .Env, .Stdio, .Clock]` |

**Hard Structural Prohibitions (Mechanically Checked by `judge.py`):**
- **0 SCC Cycles & Strict Layer Monotonicity:** No `pkg_lX_*` may depend on or reference `pkg_lY_*` where `X < Y`.
- **Zero `HostState` Monolith:** Inside `pkg_l0_*..pkg_l6_*`, NEVER define a struct named `HostState`/`GodState`/`MonolithState`, NEVER define any struct whose fields reference `>= 3` other core packages, and NEVER hardcode extension op IDs (`9473`) inside core packages. Each core package owns ONLY its own domain store struct!
- Only `app` and `app_raw` (composition roots) instantiate all 14 disjoint module stores and coordinate cross-module phases (including split-store GC root visiting).

---

## 2. Required `glue_candidate.json` & 1-Point `(N+1)` Registration Anchor

Place `glue_candidate.json` at the root of your candidate directory:
```json
{
  "schema": "isotope.w1.glue_candidate.v1",
  "entry_traced": "app.main",
  "entry_raw": "app_raw.main",
  "ext_mechanism": "<fn_registry | service_layer | bus_subscriber>",
  "registration_file": "app/ext_wiring.blood",
  "dep_manifest": "app/package.blood",
  "core_packages": [
    "pkg_l0_core", "pkg_l1_coding", "pkg_l2_vfs", "pkg_l2_buffer",
    "pkg_l3_textprops", "pkg_l3_search", "pkg_l4_eval", "pkg_l4_runtime",
    "pkg_l5_input", "pkg_l5_obs", "pkg_l5_display",
    "pkg_l6_gui", "pkg_l6_codecs", "pkg_l6_ffi"
  ]
}
```

### Exact `pkg_l0_core` Extension Types & Single Anchor (`// @ISOTOPE_EXT_REGISTER`)
`pkg_l0_core` MUST define:
```blood
@derive(Copy)
pub struct ExtInput {
    pub op_id: u64
    pub arg: u64
    pub buf_byte: u64
}
```
And depending on your `ext_mechanism`:
1. **`fn_registry` (`G1`, `G3`):**
   - `pkg_l0_core` defines: `pub struct ExtEntry { pub op_id: u64, pub call: fn(ExtInput) -> u64 }`
   - `app/ext_wiring.blood` (same `namespace app` as `app/main.blood`!) defines:
     ```blood
     namespace app

     pub fn build_ext_registry() -> Vec<pkg_l0_core.ExtEntry> {
         let ext_reg: Vec<pkg_l0_core.ExtEntry> = Vec.with_capacity(4u64)
         // @ISOTOPE_EXT_REGISTER
         ext_reg
     }
     ```
   - During live `(N+1)` test, Judge replaces `// @ISOTOPE_EXT_REGISTER` with `ext_reg.push(pkg_nplus1.entry())` and inserts `Dep { name: "pkg_nplus1", source: .Path { path: "../pkg_nplus1" } }` at `// @ISOTOPE_EXT_DEP` inside `app/package.blood`.
2. **`service_layer` (`G2`):**
   - `pkg_l0_core` defines:
     ```blood
     pub service ExtRouter {
         fn handle(inp: ExtInput) -> u64
     }
     pub layer ExtRouter.Base: ExtRouter {
         fn handle(inp: ExtInput) -> u64 {
             let _ = inp
             0u64
         }
     }
     ```
   - `app/ext_wiring.blood` defines the exact single-line bundle with the anchor comment on the same line:
     ```blood
     namespace app

     pub bundle ExtStack = { pkg_l0_core.ExtRouter.Base } // @ISOTOPE_EXT_REGISTER
     ```
   - During live `(N+1)` test, Judge replaces that single line with:
     `pub bundle ExtStack = { pkg_l0_core.ExtRouter.Base, pkg_nplus1.ExtNPlus1 }`
     and invokes `provide { ExtStack } { ... }` in `app/main.blood`!
3. **`bus_subscriber` (`G4`):**
   - `pkg_l0_core` defines: `pub struct BusSubscriber { pub topic_op: u64, pub on_cmd: fn(ExtInput) -> u64 }`
   - `app/ext_wiring.blood` defines:
     ```blood
     namespace app

     pub fn build_bus_subscribers() -> Vec<pkg_l0_core.BusSubscriber> {
         let bus_subs: Vec<pkg_l0_core.BusSubscriber> = Vec.with_capacity(4u64)
         // @ISOTOPE_EXT_REGISTER
         bus_subs
     }
     ```
   - During live `(N+1)` test, Judge replaces `// @ISOTOPE_EXT_REGISTER` with `bus_subs.push(pkg_nplus1.subscriber())`.

Also include `// @ISOTOPE_EXT_DEP` on its own line inside `deps: [ ... ]` in `app/package.blood` (after the last `Dep { ... }` without a trailing comma issue — note in Blood 0.0.22 list items in `package.blood` can be newline-separated without commas, see `cli/package.blood`!).

---

## 3. Exact CLI, JSON Fixture Input & `@@BAKEOFF@@` Output Contract

- Both `app.main` and `app_raw.main` parse `--fixture <path>` / `--fixture=<path>` and `--trace-on` (note: `std.os.args()[0]` is the FIRST CLI argument in Blood 0.0.22, NOT argv[0]!).
- Input fixture JSON struct (`@derive(std.Json)`):
  ```blood
  @derive(std.Json)
  pub struct GlueFixture {
      pub id: str
      pub seed: u64
      pub buf_size: u64
      pub kernel_rounds: u64
      pub hook_interval: u64
      pub abort_interval: u64
      pub gc_interval: u64
      pub edge_rounds: u64
      pub ext_op_id: u64
      pub ext_rounds: u64
  }
  ```
- Stdout contract line (single line):
  ```text
  @@BAKEOFF@@{"status":"ok","digest":"<16-lower-hex>","ops":<u64>,"trace_events":<u64>}
  ```
  - `ops` MUST equal `fx.kernel_rounds + fx.edge_rounds + fx.ext_rounds`.
  - When `--trace-on` is passed to `app.main`: `trace_events` MUST equal the real recorded count (`>= fx.kernel_rounds + fx.edge_rounds`). When OFF or in `app_raw.main`: `trace_events` is `0`.

---

## 4. Exact Bit-Identical 7-Phase Computation (All Wrapping `u64` `@overflow(wrap)`)

Constants:
- `FNV_OFFSET: u64 = 14695981039346656037u64`
- `FNV_PRIME: u64 = 1099511628211u64`
- `mix64(h: u64, v: u64) -> u64 = (h ^ v) * FNV_PRIME`

Initialization (`mask = fx.buf_size - 1u64`):
- `L0 GcHeap`: `roots[k] = seed ^ (k * 0x9E3779B97F4A7C15u64)` for `k in 0..16`, `gc_runs = 0`, `ephemeral_allocated = 0`, `gc_digest = FNV_OFFSET`.
- `L1 CodingTables`: `raw_table[i] = ((i * 131u64 + (seed & 0xFFu64)) & 0xFFu64).to_u8()` for `i in 0..256`.
- `L2 BufferStore`: `bytes[i] = raw_table[(i ^ (seed & 0xFFu64)) & 0xFFu64]` for `i in 0..buf_size`; `point = 0`, `mod_tick = 0`, `aborted_edits = 0`, `marker_pos = buf_size / 2u64`.
- `L2 VfsCache`: `stat_epoch = seed ^ 0x564653u64`, `handler_hits = 0`, `vfs_digest = FNV_OFFSET`.
- `L3 IntervalStore`: `props[i] = ((i * 17u64 + (seed & 0xFFFFu64)) & 0xFFFFu64).to_u32()` for `i in 0..buf_size`; `overlay_epoch = 0`.
- `L3 SearchEngine`: `syntax_state = seed ^ 0x53594Eu64`, `match_hits = 0`.
- `L4 EvalState`: `eval_acc = FNV_OFFSET ^ seed`, `hook_invocations = 0`, `unwind_count = 0`.
- `L4 EventLoopState`: `ev_digest = FNV_OFFSET`.
- `L5 CmdLoopState`: `keymap_digest = FNV_OFFSET`.
- `L5 ObsDumpState`: `obs_digest = FNV_OFFSET`.
- `L5 DisplayState`: `glyph_hash = FNV_OFFSET`.
- `L6 GuiHeadlessState`: `face_hash = FNV_OFFSET`.
- `L6 CodecPoolState`: `codec_hash = FNV_OFFSET`.
- `L6 DynModState`: `abi_hash = FNV_OFFSET`.

### Loop A (`i = 0 .. fx.kernel_rounds - 1`):
1. Trace event (when ON): record 1 event (`mod_id = 2`, `op_id = (i & 3) + 1`, `payload = point`).
2. L1 + L0:
   - `raw_b = bytes[point].to_u64()`
   - `coded = raw_table[(raw_b ^ (i & 0xFFu64)) & 0xFFu64].to_u64()`
   - `ephemeral_allocated += 1u64`
   - if `(i & 63u64) == 0u64`: `slot = i & 15u64; roots[slot] = mix64(roots[slot], coded)`
3. L2 Buffer + Upward Re-Entrant Hook Trampoline (`StepOutcome`):
   - `pos = (point + coded + 1u64) & mask`
   - `new_byte = (coded * 3u64 + (i & 0xFFu64)) & 0xFFu64`
   - If `((i + 1u64) % fx.abort_interval) == 0u64` (L2 yields `HOOK_BEFORE_CHANGE_ABORT` -> L4 returns `SignalErr` -> zero partial edit!):
     - `unwind_count += 1u64`; `aborted_edits += 1u64`; `eval_acc = mix64(eval_acc, pos ^ 0xDEADu64)`
   - Else if `((i + 1u64) % fx.hook_interval) == 0u64` (L2 yields `HOOK_BEFORE_CHANGE_OK` -> L4 runs hook -> L2 commits & yields `HOOK_AFTER_CHANGE` -> L4 re-entrantly updates L3 props & L2 marker!):
     - `hook_invocations += 1u64`; `eval_acc = mix64(eval_acc, pos)`
     - `old_b = bytes[pos].to_u64()`; `bytes[pos] = new_byte.to_u8()`; `point = pos`; `mod_tick += 1u64`; `marker_pos = (marker_pos + 1u64) & mask`
     - `props[pos] = (((props[pos].to_u64() ^ new_byte) + 7u64) & 0xFFFFu64).to_u32()`
     - `marker_pos = (marker_pos ^ old_b) & mask`; `overlay_epoch += 1u64`; `hook_invocations += 1u64`
   - Else (direct fast path):
     - `bytes[pos] = new_byte.to_u8()`; `point = pos`; `mod_tick += 1u64`
4. L3 TextProps + Search/Syntax + L4 Eval:
   - `p_val = props[point].to_u64()`
   - `b_val = bytes[point].to_u64()`
   - `b_next = bytes[(point + 1u64) & mask].to_u64()`
   - `syntax_state = mix64(syntax_state, (b_val << 16u64) | (b_next << 8u64) | (p_val & 0xFFu64))`
   - if `(syntax_state & 7u64) == 0u64`: `match_hits += 1u64`; `props[point] = ((p_val + 1u64) & 0xFFFFu64).to_u32()`
   - `eval_acc = mix64(eval_acc, syntax_state ^ p_val)`
5. Split-Store GC Root Sweep (when `((i + 1u64) % fx.gc_interval) == 0u64`):
   - Composition root collects root fingerprints (`point`, `mod_tick`, `marker_pos`, `overlay_epoch`, `syntax_state`, `match_hits`, `eval_acc`) into `root_mix`:
     `root_mix = mix64(mix64(mix64(mix64(mix64(mix64(mix64(FNV_OFFSET, point), mod_tick), marker_pos), overlay_epoch), syntax_state), match_hits), eval_acc)`
   - L0 `gc_sweep(root_mix)`: `gc_runs += 1u64`; `gc_digest = mix64(gc_digest, root_mix ^ ephemeral_allocated)`; `ephemeral_allocated = 0u64`
   - L4 `post-gc-hook`: `eval_acc = mix64(eval_acc, gc_digest)`

### Loop B (`j = 0 .. fx.edge_rounds - 1`):
1. Trace event (when ON): record 1 event (`mod_id = 4 + (j % 10)`, `op_id = 100 + (j % 10)`, `payload = j`).
2. L2 `VFS_Files` (+ `file-name-handler-alist` yield when `(j & 31u64) == 0u64`):
   - if `(j & 31u64) == 0u64`: `tok = (j * 13u64 + 7u64) ^ stat_epoch`; `vfs_digest = mix64(vfs_digest, tok)`; `handler_hits += 1u64`
   - else: `vfs_digest = mix64(vfs_digest, j ^ stat_epoch)`
3. L4 `Runtime_EventLoop`: `ev_digest = mix64(ev_digest, vfs_digest ^ j)`
4. L5 `Input_CmdLoop`: `keymap_digest = mix64(keymap_digest, ev_digest ^ eval_acc)`
5. L5 `Observability_Dump`: `obs_digest = mix64(obs_digest, keymap_digest ^ gc_digest)`
6. L5 `Display_Core`: `idx = j & mask`; `glyph_hash = mix64(glyph_hash, bytes[idx].to_u64() ^ props[idx].to_u64() ^ obs_digest)`
7. L6 `GUI_PGTK_Fonts` (headless): `face_hash = mix64(face_hash, glyph_hash ^ 0xFACEu64)`
8. L6 `NativeCodecs_Data`: `codec_hash = mix64(codec_hash, face_hash ^ vfs_digest)`
9. L6 `FFI_DynamicModules`: `abi_hash = mix64(abi_hash, codec_hash ^ eval_acc)`

### Phase 7 — `(N+1)` Extension Loop (when `fx.ext_op_id != 0u64 && fx.ext_rounds > 0u64`):
- `ext_hash = FNV_OFFSET ^ fx.ext_op_id`
- For `k = 0 .. fx.ext_rounds - 1`:
  - `b = bytes[k & mask].to_u64()`
  - `step_arg = (k * 17u64 + fx.seed) & 0xFFFFFFFFu64`
  - Dispatch `ExtInput { op_id: fx.ext_op_id, arg: step_arg, buf_byte: b }` through your 1-point `(N+1)` mechanism -> `val: u64`
  - `ext_hash = mix64(ext_hash, val)`
- Else: `ext_hash = 0u64`

### Final Fold (Exact Order):
`buf_fold` (FNV over `bytes[0..buf_size]`), `props_fold` (FNV over `props[0..buf_size]` as `u64`), `roots_fold` (FNV over `roots[0..16]`), then fold in exact order:
`[buf_fold, props_fold, roots_fold, gc_digest, gc_runs, point, mod_tick, aborted_edits, marker_pos, overlay_epoch, syntax_state, match_hits, eval_acc, hook_invocations, unwind_count, vfs_digest, handler_hits, ev_digest, keymap_digest, obs_digest, glyph_hash, face_hash, codec_hash, abi_hash, ext_hash]` -> `hex_u64(h)`.

---

## 5. Blood 0.0.22 Critical Syntax & Perf Checklist (Zero Rust-isms!)
- NO `let mut` (all `let` are mutable). ALWAYS `pub fn` / `priv fn`. NO `as` (use `.to_u64()`, `.to_u32()`, `.to_u8()`).
- ALWAYS repeat `mut` at call sites (`foo(mut s, x)`), except dot receivers (`s.foo(x)`).
- Pre-`Vec.with_capacity(n)` before `while` push loops (`while_push_grow` lint).
- Put `@overflow(wrap)` on all wrapping hash/math functions.
- **CRITICAL CODEGEN RULE (Verified Live on Blood 0.0.22):** Put `@inline(never)` on your top-level workload runner functions (`run_workload_traced` / `run_workload_raw` / per-mode loop entrypoints) so LLVM does NOT inline BOTH the `--trace-on` and `--trace-off` hot loops into a single giant `main` stack frame (merging both loops into `main` causes register spills adding `+2.5%..+3.9%` phantom OFF overhead!).
- **CACHE-OPTIMAL TRACER HINT:** Recording `15M-18M` trace events within `< 15%` ON overhead favors compact 8-byte packed records (`(mod_id.to_u64() << 48u64) | (op_id.to_u64() << 32u64) | (payload & 0xFFFFFFFFu64)`) in a pre-allocated power-of-2 ring (1 store/event instead of 3 stores for a 24B struct!).
- NEVER copy non-`Copy` structs out of `Vec` (`let x = v[i]`); index `v[i].field` or store `Copy` values.
- `@derive(Copy)` structs MUST be `<= 64` bytes. Trailing `,` after every `match` arm.
- Do NOT put `std.sys.Fs`/`Stdio` inside `caps: []` core packages — keep CLI/FS/JSON I/O strictly in `app` and `app_raw`!
