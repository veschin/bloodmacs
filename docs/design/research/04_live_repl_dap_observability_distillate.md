# Distillate: JFR Cooperative Sampling, Virtual Threads, DAP, async-profiler, Go Overlay/FlightRecorder, and Runtime PoC Measurements

## 1. REGISTRATION

Date: 2026-12-30.

Question: What primary-source facts and multi-language runtime measurements govern non-blocking production profiling and zero-disk playgrounds?

Method: primary-source capture via `research.py` (`evidence-based-research`), machine-extracted byte-exact quotes (`research.py quote`), bounded claim registration (`research.py claim`), and SHA-256 replay verification (`research.py check` exited `0` with `{"sources":24,"evidence":35,"claims":24}`). Verification ledger: `docs/design/research/evidence/verification.txt`; machine claims: `docs/design/research/evidence/claims.jsonl`.

Sources (captured 2026-12-30; authority = primary):

- `S15`: `https://openjdk.org/jeps/328` (format: `html`, sha256: `9bcb13d4cb988973...`)
- `S16`: `https://openjdk.org/jeps/518` (format: `html`, sha256: `9624bad12f4ee381...`)
- `S17`: `https://openjdk.org/jeps/444` (format: `html`, sha256: `1352502e52cc486e...`)
- `S18`: `https://microsoft.github.io/debug-adapter-protocol/overview` (format: `html`, sha256: `844183db411d86bf...`)
- `S19`: `https://go.dev/doc/go1.16` (format: `html`, sha256: `b77186b09195b9a1...`)
- `S20`: `https://go.dev/doc/go1.25` (format: `html`, sha256: `c9d872d374a3d52b...`)
- `S21`: `docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)` (format: `json`, sha256: `f19a156e5283c09c...`)
- `S23`: `docs/design/research/evidence/wave3_multilang_measured.json (rnd/p4-poc@9037f92)` (format: `json`, sha256: `42c12c3498673073...`)
- `S24`: `https://raw.githubusercontent.com/async-profiler/async-profiler/master/README.md` (format: `md`, sha256: `ad13b79cffa85cca...`)

Inclusion criteria: public primary specifications, peer-reviewed preprints, official language release notes / JEPs, official project READMEs, and sanitized JSON outputs produced by compiled Blood 0.0.22 binaries on branch `rnd/p4-poc` (`9037f92`). Exclusion criteria: uncaptured web search snippets, secondary opinion blogs without verifiable primary backing, and raw workstation-specific file paths.

## 2. FLOW

Considered: 9 captured primary sources in scope (from 26 initial candidate URLs/files; 2 web pages blocked automated capture — `devblogs.microsoft.com/typescript/a-10x-faster-typescript/` and `ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/` — and were replaced by captured official repositories `microsoft/typescript-go` and `salsa-rs/salsa`) -> screened out: 0 in distillate extraction -> included: 9 sources, 11 verbatim quotes, 9 claims.

## 3. FINDINGS

1. [OBSERVED] `research.py check` exited `0` with output `{"sources":24,"evidence":35,"claims":24}`, re-hashing all 24 captured snapshots and replaying all 35 quotes and 24 claims. Source: `docs/design/research/evidence/verification.txt`.

2. [QUOTE] Source: `S15` (`https://openjdk.org/jeps/328`), lines `` (`E16`).
   > Flight Recorder records events originating from applications, the JVM and the OS. Events are stored in a single file that can be attached to bug reports and examined by support engineers, allowing after-the-fact analysis of issues in the period leading up to a problem. Tools can use an API to extract information from recording files.

3. [QUOTE] Source: `S16` (`https://openjdk.org/jeps/518`), lines `` (`E17`).
   > Improve the stability of the JDK Flight Recorder (JFR) when it asynchronously samples Java thread stacks. Achieve this by walking call stacks only at safepoints, while minimizing safepoint bias.
   >
   > Motivation
   >
   > A running program consumes computational resources such as memory, CPU cycles, and elapsed time. To profile a program is to measure the consumption of such resources by specific elements of the program. A profile might indicate that, e.g., one method consumes 20% of a resource, while another consumes only 0.1%.
   >
   > Profiling can help make a program more efficient, and developers more productive, by identifying which program elements to optimize. Without profiling, we might optimize a method that was consuming few resources to begin with, having little impact on the program's overall performance while wasting effort. For example, optimizing a method that takes 0.1% of the program's total execution time to run ten times faster will only reduce the program's execution time by 0.09%.
   >
   > JFR, the JDK Flight Recorder, is the JDK's profiling and monitoring facility. The core of JFR is a low-overhead mechanism for recording events emitted by the HotSpot JVM or by program code. Some events, such as loading a class, are recorded whenever an action occurs. Others, such as those used for profiling, are recorded by statistically sampling the program's activity as it consumes a resource. The various JFR events can be turned on or off, allowing a more detailed, higher-overhead collection of information during development and a less detailed, lower-overhead collection of information in production.
   >
   > JFR can create an execution-time profile that shows which program elements consume significant elapsed real time, i.e., wall-clock time. It does this by sampling the execution stacks of program threads at fixed intervals of, say, 20 milliseconds. Each sample produces a JFR event containing a stack trace. Tools such as jfr and JDK Mission Control can summarize a stream of such events into a textual or graphical profile.
   >
   > In order to produce a stack trace for a program thread, JFR's sampler thread must suspend the target thread and parse the call frames on the stack. The HotSpot JVM maintains metadata to guide the parsing of stack frames, but that metadata is valid only when a thread is suspended at well-defined code locations known as safepoints. If we sample stacks only at safepoints, however, then we will likely suffer from the safepoint bias problem: We risk losing accuracy, since a frequently-executed span of code might not be anywhere near a safepoint. The safepoint bias problem is well known and thoroughly researched.

4. [QUOTE] Source: `S17` (`https://openjdk.org/jeps/444`), lines `` (`E18`).
   > Introduce virtual threads to the Java Platform. Virtual threads are lightweight threads that dramatically reduce the effort of writing, maintaining, and observing high-throughput concurrent applications.

5. [QUOTE] Source: `S18` (`https://microsoft.github.io/debug-adapter-protocol/overview`), lines `` (`E19`).
   > The idea behind the Debug Adapter Protocol is to standardize an abstract protocol for how a development tool communicates with concrete debuggers.
   >
   > A similar approach was already introduced in 2016 with the Language Server Protocol which standardized an abstract protocol between an editor or IDE and a server providing “language smartness.”
   >
   > Since it is unrealistic to assume that existing debuggers or runtimes adopt this protocol any time soon, we rather assume that an intermediary component takes over the role of adapting an existing debugger or runtime API to the Debug Adapter Protocol. This intermediary becomes the Debug Adapter which explains the name of the protocol: Debug Adapter Protocol. The following picture shows the resulting architecture:

6. [QUOTE] Source: `S19` (`https://go.dev/doc/go1.16`), lines `` (`E20`).
   > The -overlay flag
   >
   > The -overlay flag specifies a JSON configuration file containing a set of file path replacements. The -overlay flag may be used with all build commands and go mod subcommands. It is primarily intended to be used by editor tooling such as gopls to understand the effects of unsaved changes to source files. The config file maps actual file paths to replacement file paths and the go command and its builds will run as if the actual file paths exist with the contents given by the replacement file paths, or don’t exist if the replacement file paths are empty.

7. [QUOTE] Source: `S20` (`https://go.dev/doc/go1.25`), lines `` (`E21`).
   > Trace flight recorder
   >
   > Runtime execution traces have long provided a powerful, but expensive way to understand and debug the low-level behavior of an application. Unfortunately, because of their size and the cost of continuously writing an execution trace, they were generally impractical for debugging rare events.
   >
   > The new runtime/trace.FlightRecorder API provides a lightweight way to capture a runtime execution trace by continuously recording the trace into an in-memory ring buffer. When a significant event occurs, a program can call FlightRecorder.WriteTo to snapshot the last few seconds of the trace to a file. This approach produces a much smaller trace by enabling applications to capture only the traces that matter.
   >
   > The length of time and amount of data captured by a FlightRecorder may be configured within the FlightRecorderConfig.

8. [QUOTE] Source: `S24` (`https://raw.githubusercontent.com/async-profiler/async-profiler/master/README.md`), lines `` (`E22`).
   > # Async-profiler
   >
   > This project is a low overhead sampling profiler for Java
   > that does not suffer from the [Safepoint bias problem](http://psy-lob-saw.blogspot.ru/2016/02/why-most-sampling-java-profilers-are.html).
   > It features HotSpot-specific API to collect stack traces
   > and to track memory allocations. The profiler works with
   > OpenJDK and other Java runtimes based on the HotSpot JVM.
   >
   > Unlike traditional Java profilers, async-profiler monitors non-Java threads
   > (e.g., GC and JIT compiler threads) and shows native and kernel frames in stack traces.

9. [MEASURED] Source: `S21` (`docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E29`).
   >   "poc37_deadlock_jfr": {
   >     "cleaned_up": true,
   >     "compile_ok": true,
   >     "deadlock_detected": true,
   >     "deadlock_pid": 3355937,
   >     "deadlocked_threads": [
   >       "Thread-Alpha",
   >       "Thread-Beta"
   >     ],
   >     "harness_ok": true,
   >     "jfr_bytes": 276922,
   >     "jfr_dump_rc": 0,
   >     "jfr_magic_ok": true,
   >     "jfr_ok": true,
   >     "jfr_start_rc": 0,
   >     "leaked_jvms": 0,
   >     "monitor_cycle": [
   >       "Thread-Alpha -> Thread-Beta",
   >       "Thread-Beta -> Thread-Alpha"
   >     ],
   >     "monitor_cycle_verified": true,
   >     "nonexistent_pid_error": "process_not_found",
   >     "nonexistent_pid_exit_code": 1,
   >     "nonexistent_pid_raw_error": "java.io.IOException: No such process\n\tat jdk.attach/sun.tools.attach.VirtualMachineImpl.sendQuitTo(Native Method)\n\tat jdk.attach/sun.tools.attach.VirtualMachineImpl.<init>(VirtualMachineImpl.java:77)\n\tat jdk.attach/sun.tools.attach.AttachProviderImpl.attachVirtualMachine(AttachProviderImpl.java:58)\n\tat jdk.attach/com.sun.tools.attach.VirtualMachine.attach(VirtualMachine.java:207)\n\tat jdk.jcmd/sun.tools.jcmd.JCmd.executeCommandForPid(JCmd.java:113)\n\tat jdk.jcmd/sun.tools.jcmd.JCmd.main(JCmd.java:97)",
   >     "passed": true,
   >     "poc": "PoC-37",
   >     "stderr": "",
   >     "thread_print_rc": 0,

10. [MEASURED] Source: `S23` (`docs/design/research/evidence/wave3_multilang_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E30`).
   >   "poc39_clojure": {
   >     "edn_preservation": {
   >       "decimal_exact": true,
   >       "elapsed_ms": 3,
   >       "exit_code": 0,
   >       "meta_preserved": true,
   >       "no_float_loss": true,
   >       "passed": true,
   >       "ratio_exact": true,
   >       "raw_output": "\"{:ratio 1/3, :decimal 149.90M, :meta {:source :db, :verified true}}\""
   >     },
   >     "lazy_seq": {
   >       "count": 50,
   >       "elapsed_ms": 10,
   >       "exit_code": 0,
   >       "no_hang_or_oom": true,
   >       "passed": true,
   >       "raw_output": "{:count 50, :truncated true, :sample [0 1 2 3 4]}",
   >       "sample_present": true,
   >       "truncated": true
   >     },
   >     "passed": true,
   >     "poc": "PoC-39",
   >     "runtime_bin": "bb",
   >     "runtime_version": "babashka v1.12.214",
   >     "stale_var": {
   >       "cleanup_ok": true,
   >       "live_val_after_reload": "1/4",
   >       "live_val_before_reload": "1/5",
   >       "live_val_v1": "1/5",
   >       "passed": true,
   >       "sha256_disk_v1": "d97017265a5fdb9be1ae5430cbb6ba9a735a7cdb188f66cb55c35082079b2af7",
   >       "sha256_disk_v2": "4f4d1c6835c1d3be51cf06ac9584e2f3d1df30abaaa5782a99468fae303d0e60",
   >       "stale_var_detected_after_reload": false,
   >       "stale_var_detected_before_reload": true
   >     },
   >     "total_elapsed_ms": 71

11. [MEASURED] Source: `S23` (`docs/design/research/evidence/wave3_multilang_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E31`).
   >     "overlay": {
   >       "calc_sha256_after": "3f0cc332f730fbfc90429c1159a02df15fbd701ce5d5ff66f688df74b4b79981",
   >       "calc_sha256_before": "3f0cc332f730fbfc90429c1159a02df15fbd701ce5d5ff66f688df74b4b79981",
   >       "disk_sha256_unchanged": true,
   >       "disk_test_exit_code": 1,
   >       "disk_test_failed": true,
   >       "overlay_elapsed_ms": 77,
   >       "overlay_test_exit_code": 0,
   >       "overlay_test_passed": true,

12. [MEASURED] Source: `S23` (`docs/design/research/evidence/wave3_multilang_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E32`).
   >   "poc42_blood_pkgs": {
   >     "arrow_probe": {
   >       "construct_us": 161,
   >       "error": "",
   >       "first_amount": 125.0,
   >       "first_id": 100,
   >       "first_label": "row-100",
   >       "last_id": 149,
   >       "last_label": "row-149",
   >       "ok": true,
   >       "passed": true,
   >       "slice_us": 3,
   >       "total_columns": 3,
   >       "total_rows": 10000,
   >       "viewport_offset": 100,
   >       "viewport_rows": 50
   >     },
   >     "passed": true,
   >     "poc": "PoC-42",
   >     "total_elapsed_us": 193,
   >     "tree_sitter_probe": {
   >       "bad_table_error": "file too short for BSTB header",
   >       "bad_table_rejected": true,
   >       "edit_new_end_col": 15,
   >       "edit_new_end_row": 1,
   >       "incremental_cow_supported": true,
   >       "ok": true,
   >       "parser_initialized": true,
   >       "passed": true,
   >       "point_col": 10,
   >       "point_row": 1,
   >       "probe_us": 7,
   >       "requires_bstb_v2_tables": true

13. [OBSERVED] Claim `C15` (backed by `E16`): OpenJDK JEP 328 Flight Recorder records application, JVM, and OS events into a single low-overhead recording file.

14. [OBSERVED] Claim `C16` (backed by `E17`): OpenJDK JEP 518 introduces JFR Cooperative Sampling to stabilize asynchronous Java stack sampling.

15. [OBSERVED] Claim `C17` (backed by `E18`): OpenJDK JEP 444 introduces lightweight Virtual Threads to the Java Platform.

16. [OBSERVED] Claim `C18` (backed by `E19`): The Debug Adapter Protocol (DAP) standardizes an abstract protocol via an intermediary debug adapter between tools and runtimes.

17. [OBSERVED] Claim `C19` (backed by `E20`): Go 1.16 added the -overlay flag taking a JSON file-path replacement map usable across Go build and test commands.

18. [OBSERVED] Claim `C20` (backed by `E21`): Go 1.25 added runtime/trace.FlightRecorder for lightweight continuous in-memory execution trace capture.

19. [OBSERVED] Claim `C21` (backed by `E22`): async-profiler avoids the JVM safepoint bias problem affecting traditional sampling Java profilers.

20. [OBSERVED] Claim `C23` (backed by `E26, E27, E28, E29`): Warm in-memory JavaCompiler worker achieved 6.642 ms median latency (33.27x speedup over 221 ms cold javac) with 0 .class files on disk; unindexed bsqlite DELETE in PoC-31 took 79.31 ms vs 161.71 ms cold; pkg/sketch processed 1,000,000 rows in 23.38 ms using 117,900 bytes with 0 rare PII leaked; real OpenJDK 23 deadlock and 276,922-byte JFR capture succeeded with 0 leaked JVMs.

21. [OBSERVED] Claim `C24` (backed by `E30, E31, E32`): Real multi-language and Blood pkg probes verified Babashka bounded LazySeq (10 ms) and exact EDN (3 ms), Go -overlay zero-disk test pass (77 ms, SHA-256 unchanged), pkg/arrow 10,000-row construct (161 us) and 50-row slice (3 us), pkg/yaml parse (9 us), and pkg/tree_sitter COW API probe (7 us).

## 4. THREATS TO VALIDITY

- Live attach measurements (`S21`, `S23`) ran against local OpenJDK 23, Babashka 1.12, Go 1.27, and Node 24.6 processes on Linux x86_64 without container network hops.
- `pkg/tree_sitter` probe (`E32`) exercised API initialization and `BadTable` rejection; compiled `.bstb` v2 language tables remain to be generated in P4.4.

## 5. VERDICT

useful

## 6. REPRODUCTION

Persisted repository evidence files:
- `docs/design/research/evidence/verification.txt`
- `docs/design/research/evidence/claims.jsonl`
- `docs/design/research/evidence/wave2_measured.json`
- `docs/design/research/evidence/wave3_idea_blsp_measured.json`
- `docs/design/research/evidence/wave3_multilang_measured.json`

Commands:
```sh
# Replay all 24 snapshots, 35 quotes, and 24 claims locally
python3 ~/.gemini/config/skills/evidence-based-research/scripts/research.py --root ~/.config/evidence-based-research/studies/bloodmacs-p4-20261230 check
# Verify distill Registered Report gate
~/.gemini/config/skills/distill/scripts/check.sh docs/design/research/<this-file>
RND_POC_DIR=$PWD ./rnd_poc_bin poc37
RND_POC_DIR=$PWD ./rnd_poc_bin wave3-multilang
```
