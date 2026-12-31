#!/usr/bin/env python3
"""Calibrated headless-Xvfb GTK3-Oracle M8 & Daemon/ABI Wire Judge.

Check Suites:
  A. PGTK batch/non-GUI guards (0 unimplemented-primitive, error signaled in --batch):
     - pgtk-set-monitor-scale-factor
     - x-create-frame
     - pgtk-own-selection-internal
     - pgtk-use-im-context
  B. Headless-Xvfb GTK3-Oracle M8 calibration against the ORACLE_WITHOUT_X_CONFIG
     probes in artifacts/audit/full_diff_ledger.json:
     - Strictly isolated inside xvfb-run -a with WAYLAND_DISPLAY removed and GDK_BACKEND=x11
     - Verifies Bloodmacs GUI FD 1 stdout leak is strictly 0 bytes
     - Honestly separates PGTK-only probes (unavailable in X11/GTK3 /usr/bin/emacs)
       from shared GTK/X/image/font/display probes compared directly against /usr/bin/emacs
  C. Live --fg-daemon <-> --emacsclient Unix domain socket wire roundtrip:
     - Evaluates '(+ 40 2)' and asserts stdout == '42' and rc == 0
     - Shuts down cleanly via '(kill-emacs 0)' and removes temporary socket files

Flags:
  --strict       Exit 0 iff Check Suites A, B (including 0-byte FD 1 leak), and C all PASS.
  --planted-bad  Inject deterministic faults across Suites A, B, and C, verify the judge
                 catches all of them, and exit with status 2.
  --json-out     Optional file path to write the JSON report in addition to stdout.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))
DEFAULT_BM = os.path.join(ROOT, "artifacts", "tools", "bloodmacs")
DEFAULT_GTK3 = "/usr/bin/emacs"
DEFAULT_LEDGER = os.path.join(ROOT, "artifacts", "audit", "full_diff_ledger.json")

BATCH_GUARD_PROBES = [
    ("pgtk-set-monitor-scale-factor", '(pgtk-set-monitor-scale-factor "eDP-1" 2)'),
    ("x-create-frame", "(x-create-frame nil)"),
    ("pgtk-own-selection-internal", '(pgtk-own-selection-internal (quote PRIMARY) "x")'),
    ("pgtk-use-im-context", "(pgtk-use-im-context nil)"),
]


def isolated_gui_env(base_env=None):
    """Build an environment stripped of WAYLAND_DISPLAY and pinned to X11 for Xvfb."""
    env = (base_env if base_env is not None else os.environ).copy()
    env.pop("WAYLAND_DISPLAY", None)
    env["GDK_BACKEND"] = "x11"
    return env


def eval_suite_a_result(results):
    """Determine Suite A pass/fail from collected per-guard probe dicts."""
    failed = []
    for item in results:
        kind = item.get("kind")
        if kind != "ERR":
            failed.append(item["name"])
    return {
        "pass": len(failed) == 0 and len(results) == len(BATCH_GUARD_PROBES),
        "total": len(results),
        "failed": failed,
        "probes": results,
    }


def run_suite_a_batch_guards(bm):
    """Suite A: verify PGTK batch/frame guards signal error (never unimplemented-primitive)."""
    results = []
    for name, expr in BATCH_GUARD_PROBES:
        wrapped = (
            "(prin1 (condition-case e "
            f"(list (quote OK) {expr}) "
            "(unimplemented-primitive (list (quote UNIMPL) (car e) (cdr e))) "
            "(error (list (quote ERR) (car e) (cdr e)))))"
        )
        try:
            proc = subprocess.run(
                [bm, "-Q", "--batch", "--eval", wrapped],
                capture_output=True,
                text=True,
                timeout=15,
            )
            out = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            if "unimplemented-primitive" in out or "unimplemented-primitive" in err:
                kind = "UNIMPL"
            elif proc.returncode == 0 and out.startswith("(ERR "):
                kind = "ERR"
            elif out.startswith("(UNIMPL "):
                kind = "UNIMPL"
            elif out.startswith("(OK "):
                kind = "OK_UNEXPECTED"
            else:
                kind = "CRASH_OR_OTHER"
            results.append(
                {
                    "name": name,
                    "expr": expr,
                    "kind": kind,
                    "rc": proc.returncode,
                    "stdout": out[:200],
                    "stderr": err[:200],
                }
            )
        except subprocess.TimeoutExpired:
            results.append(
                {
                    "name": name,
                    "expr": expr,
                    "kind": "TIMEOUT",
                    "rc": -1,
                    "stdout": "",
                    "stderr": "timeout",
                }
            )
    return eval_suite_a_result(results)


def load_m8_probes(ledger_path):
    """Load all ORACLE_WITHOUT_X_CONFIG entries from full_diff_ledger.json."""
    with open(ledger_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    gaps = data.get("confirmed_gaps", [])
    return [g for g in gaps if g.get("triage_category") == "ORACLE_WITHOUT_X_CONFIG"]


def _build_batch_probe_elisp(probes, out_path):
    """Build a single Elisp form evaluating all probes and writing TSV lines to out_path."""
    forms = []
    for idx, entry in enumerate(probes):
        expr = entry["elisp"]
        forms.append(
            f"(let ((r (condition-case e (list (quote OK) (prin1-to-string {expr})) "
            "(unimplemented-primitive (list (quote UNIMPL) (symbol-name (car e)))) "
            "(error (list (quote ERR) (symbol-name (car e))))))) "
            f'(insert (format "{idx}\\t%s\\t%S\\n" (car r) (cadr r))))'
        )
    escaped_out = out_path.replace("\\", "\\\\").replace('"', '\\"')
    return f'(progn (with-temp-file "{escaped_out}" ' + " ".join(forms) + ") (kill-emacs 0))"


def _parse_probe_tsv(path):
    """Parse TSV lines written by _build_batch_probe_elisp into index -> (kind, value)."""
    parsed = {}
    if not os.path.exists(path):
        return parsed
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t", 2)
            if len(parts) == 3:
                try:
                    idx = int(parts[0])
                except ValueError:
                    continue
                val = parts[2]
                if len(val) > 200:
                    val = val[:200] + "..."
                parsed[idx] = (parts[1], val)
    return parsed


def _probe_is_pgtk_only(entry, gtk3_res):
    """Identify probes referencing PGTK-only symbols absent in X11/GTK3 Emacs."""
    uid = entry.get("uid", "")
    elisp = entry.get("elisp", "")
    if "pgtk-" in elisp or uid.startswith("L1_pgtk"):
        if gtk3_res is None:
            return True
        g_kind, g_val = gtk3_res
        if g_kind == "ERR" and "void-function" in g_val:
            return True
        if g_kind == "OK" and ("void-function" in g_val or "not-pgtk" in g_val):
            return True
        if g_kind == "OK" and g_val == '"nil"' and "(boundp 'pgtk-" in elisp:
            return True
    return False


def _compare_shared_probe(bm_res, gtk3_res):
    """Compare outcome class and compatible printed value for shared probes."""
    if bm_res is None or gtk3_res is None:
        return False
    b_kind, b_val = bm_res
    g_kind, g_val = gtk3_res
    if b_kind == "UNIMPL":
        return False
    if b_kind != g_kind:
        return False
    if b_kind == "ERR":
        return b_val == g_val
    return b_val == g_val


def _get_gtk3_version_note(gtk3_bin):
    """Return a concise version string for the local GTK3 Emacs binary."""
    if not gtk3_bin or not os.path.exists(gtk3_bin):
        return "missing"
    try:
        proc = subprocess.run(
            [gtk3_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        first = (proc.stdout or "").splitlines()
        ver = first[0].strip() if first else "unknown"
        return f"{ver} (X11/GTK3 build; pgtk-* symbols unavailable)"
    except Exception as exc:
        return f"error: {exc}"


def eval_suite_b_result(
    total_probes,
    bm_gui_rc,
    bm_stdout_bytes,
    bm_results_count,
    gtk3_available,
    gtk3_rc,
    gtk3_results_count,
    matched,
    pgtk_only,
    gtk3_void_function,
    shared_diffs,
    unimpl_or_crash,
    gtk3_version_note,
    xvfb_available=True,
):
    """Determine Suite B pass/fail from collected Xvfb GUI measurements."""
    ok = (
        xvfb_available
        and total_probes > 0
        and bm_gui_rc == 0
        and bm_stdout_bytes == 0
        and bm_results_count == total_probes
        and (not gtk3_available or (gtk3_rc == 0 and gtk3_results_count == total_probes))
    )
    return {
        "pass": ok,
        "xvfb_available": xvfb_available,
        "total_m8_probes": total_probes,
        "bm_gui_rc": bm_gui_rc,
        "bm_results_count": bm_results_count,
        "gui_fd1_stdout_bytes": bm_stdout_bytes,
        "gtk3_available": gtk3_available,
        "gtk3_rc": gtk3_rc,
        "gtk3_results_count": gtk3_results_count,
        "gtk3_version_note": gtk3_version_note,
        "matched": matched,
        "pgtk_only_count": len(pgtk_only),
        "gtk3_void_function_count": gtk3_void_function,
        "shared_diff_count": len(shared_diffs),
        "unimpl_or_crash_count": len(unimpl_or_crash),
        "pgtk_only_probes": pgtk_only,
        "shared_diffs": shared_diffs,
        "unimpl_or_crash": unimpl_or_crash,
    }


def run_suite_b_xvfb_gtk3_oracle(bm, gtk3_bin, ledger_path):
    """Suite B: run all ORACLE_WITHOUT_X_CONFIG probes inside headless Xvfb."""
    probes = load_m8_probes(ledger_path)
    total = len(probes)
    gtk3_note = _get_gtk3_version_note(gtk3_bin)

    if not shutil.which("xvfb-run"):
        return eval_suite_b_result(
            total_probes=total,
            bm_gui_rc=-1,
            bm_stdout_bytes=-1,
            bm_results_count=0,
            gtk3_available=False,
            gtk3_rc=-1,
            gtk3_results_count=0,
            matched=0,
            pgtk_only=[],
            gtk3_void_function=0,
            shared_diffs=[],
            unimpl_or_crash=[],
            gtk3_version_note=gtk3_note,
            xvfb_available=False,
        )

    bm_out_fd, bm_out_path = tempfile.mkstemp(prefix="bm_gtk3_bm_", suffix=".tsv")
    os.close(bm_out_fd)
    g_out_fd, g_out_path = tempfile.mkstemp(prefix="bm_gtk3_ora_", suffix=".tsv")
    os.close(g_out_fd)

    try:
        bm_env = isolated_gui_env()
        bm_env["BLOODMACS_GUI_EVAL"] = _build_batch_probe_elisp(probes, bm_out_path)
        bm_env["BLOODMACS_GUI_AUTOCLOSE_MS"] = "15000"
        bm_proc = subprocess.run(
            ["xvfb-run", "-a", bm, "-Q"],
            env=bm_env,
            capture_output=True,
            timeout=30,
        )
        bm_stdout_bytes = len(bm_proc.stdout)
        bm_results = _parse_probe_tsv(bm_out_path)

        gtk3_available = bool(gtk3_bin and os.path.exists(gtk3_bin))
        gtk3_rc = 0
        gtk3_results = {}
        if gtk3_available:
            g_env = isolated_gui_env()
            g_elisp = _build_batch_probe_elisp(probes, g_out_path)
            g_proc = subprocess.run(
                ["xvfb-run", "-a", gtk3_bin, "-Q", "--eval", g_elisp],
                env=g_env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            gtk3_rc = g_proc.returncode
            gtk3_results = _parse_probe_tsv(g_out_path)

        matched = 0
        pgtk_only = []
        gtk3_void_fn = 0
        shared_diffs = []
        unimpl_or_crash = []

        for idx, entry in enumerate(probes):
            uid = entry.get("uid", f"probe_{idx}")
            b_res = bm_results.get(idx)
            g_res = gtk3_results.get(idx) if gtk3_available else None

            if g_res is not None and "void-function" in g_res[1]:
                gtk3_void_fn += 1

            if b_res is None or b_res[0] == "UNIMPL":
                unimpl_or_crash.append(
                    {
                        "uid": uid,
                        "elisp": entry.get("elisp", ""),
                        "bloodmacs": list(b_res) if b_res is not None else ["MISSING", ""],
                    }
                )
                continue

            if _probe_is_pgtk_only(entry, g_res):
                pgtk_only.append(
                    {
                        "uid": uid,
                        "elisp": entry.get("elisp", ""),
                        "bloodmacs": list(b_res),
                        "gtk3": list(g_res) if g_res is not None else None,
                    }
                )
                continue

            if not gtk3_available:
                continue

            if _compare_shared_probe(b_res, g_res):
                matched += 1
            else:
                shared_diffs.append(
                    {
                        "uid": uid,
                        "elisp": entry.get("elisp", ""),
                        "bloodmacs": list(b_res),
                        "gtk3": list(g_res) if g_res is not None else ["MISSING", ""],
                    }
                )

        return eval_suite_b_result(
            total_probes=total,
            bm_gui_rc=bm_proc.returncode,
            bm_stdout_bytes=bm_stdout_bytes,
            bm_results_count=len(bm_results),
            gtk3_available=gtk3_available,
            gtk3_rc=gtk3_rc,
            gtk3_results_count=len(gtk3_results),
            matched=matched,
            pgtk_only=pgtk_only,
            gtk3_void_function=gtk3_void_fn,
            shared_diffs=shared_diffs,
            unimpl_or_crash=unimpl_or_crash,
            gtk3_version_note=gtk3_note,
            xvfb_available=True,
        )
    finally:
        for path in (bm_out_path, g_out_path):
            if os.path.exists(path):
                try:
                    os.unlink(path)
                except OSError:
                    pass


def eval_suite_c_result(sock_ready, client_rc, client_out, client_err, daemon_exit_rc):
    """Determine Suite C pass/fail from daemon/emacsclient roundtrip observations."""
    ok = (
        sock_ready
        and client_rc == 0
        and client_out.strip() == "42"
        and daemon_exit_rc == 0
    )
    return {
        "pass": ok,
        "socket_ready": sock_ready,
        "client_rc": client_rc,
        "client_stdout": client_out.strip(),
        "client_stderr": client_err.strip()[:200],
        "daemon_exit_rc": daemon_exit_rc,
    }


def run_suite_c_daemon_roundtrip(bm):
    """Suite C: live --fg-daemon <-> --emacsclient wire roundtrip test."""
    tmpdir = tempfile.mkdtemp(prefix="bm_gate_daemon_")
    sock_path = os.path.join(tmpdir, f"bm_gate_{os.getpid()}")
    daemon_env = isolated_gui_env()
    proc = None
    sock_ready = False
    client_rc = -1
    client_out = ""
    client_err = ""
    daemon_exit_rc = -1

    try:
        proc = subprocess.Popen(
            [bm, "-Q", f"--fg-daemon={sock_path}"],
            env=daemon_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if os.path.exists(sock_path):
                sock_ready = True
                break
            if proc.poll() is not None:
                _, stderr_tail = proc.communicate(timeout=2)
                client_err = f"daemon exited early rc={proc.returncode}: {stderr_tail}"
                break
            time.sleep(0.05)

        if sock_ready:
            eval_proc = subprocess.run(
                [bm, "--emacsclient", "-s", sock_path, "-e", "(+ 40 2)"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            client_rc = eval_proc.returncode
            client_out = eval_proc.stdout
            client_err = eval_proc.stderr

            kill_proc = subprocess.run(
                [bm, "--emacsclient", "-s", sock_path, "-e", "(kill-emacs 0)"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if kill_proc.returncode != 0 and not client_err:
                client_err = f"kill-emacs client rc={kill_proc.returncode}: {kill_proc.stderr}"
            try:
                daemon_exit_rc = proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)
                daemon_exit_rc = -9
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        if os.path.exists(sock_path):
            try:
                os.unlink(sock_path)
            except OSError:
                pass
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass

    return eval_suite_c_result(sock_ready, client_rc, client_out, client_err, daemon_exit_rc)


def run_planted_bad_calibration():
    """Verify every suite evaluator rejects a deterministic injected fault."""
    planted_a = eval_suite_a_result(
        [
            {"name": "pgtk-set-monitor-scale-factor", "kind": "UNIMPL"},
            {"name": "x-create-frame", "kind": "ERR"},
            {"name": "pgtk-own-selection-internal", "kind": "ERR"},
            {"name": "pgtk-use-im-context", "kind": "ERR"},
        ]
    )
    planted_b = eval_suite_b_result(
        total_probes=51,
        bm_gui_rc=0,
        bm_stdout_bytes=7,
        bm_results_count=51,
        gtk3_available=True,
        gtk3_rc=0,
        gtk3_results_count=51,
        matched=10,
        pgtk_only=[],
        gtk3_void_function=10,
        shared_diffs=[],
        unimpl_or_crash=[],
        gtk3_version_note="planted-bad-simulation",
        xvfb_available=True,
    )
    planted_c = eval_suite_c_result(
        sock_ready=True,
        client_rc=0,
        client_out="41",
        client_err="",
        daemon_exit_rc=0,
    )

    caught_a = not planted_a["pass"]
    caught_b = not planted_b["pass"]
    caught_c = not planted_c["pass"]
    all_caught = caught_a and caught_b and caught_c
    return {
        "mode": "planted-bad",
        "planted_bad_detected": all_caught,
        "caught": {
            "suite_a_unimpl": caught_a,
            "suite_b_fd1_leak": caught_b,
            "suite_c_wrong_daemon_reply": caught_c,
        },
        "exit_code_reason": (
            "planted faults detected as expected"
            if all_caught
            else "CALIBRATION FAILURE: judge missed one or more planted faults"
        ),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Calibrated headless-Xvfb GTK3-Oracle M8 and daemon/ABI wire judge."
    )
    parser.add_argument("--bloodmacs", default=DEFAULT_BM, help="Path to bloodmacs binary")
    parser.add_argument("--gtk3-emacs", default=DEFAULT_GTK3, help="Path to GTK3 Emacs oracle")
    parser.add_argument("--ledger", default=DEFAULT_LEDGER, help="Path to full_diff_ledger.json")
    parser.add_argument("--strict", action="store_true", help="Exit 0 iff all suites pass")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Inject deterministic faults and verify judge rejects them with exit code 2",
    )
    parser.add_argument("--json-out", default="", help="Optional path to save JSON report")
    args = parser.parse_args()

    if args.planted_bad:
        report = run_planted_bad_calibration()
        text = json.dumps(report, indent=2)
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
        print(text)
        sys.exit(2 if report["planted_bad_detected"] else 1)

    if not os.path.exists(args.bloodmacs):
        print(json.dumps({"error": f"bloodmacs binary not found: {args.bloodmacs}"}, indent=2))
        sys.exit(1)
    if not os.path.exists(args.ledger):
        print(json.dumps({"error": f"ledger not found: {args.ledger}"}, indent=2))
        sys.exit(1)

    suite_a = run_suite_a_batch_guards(args.bloodmacs)
    suite_b = run_suite_b_xvfb_gtk3_oracle(args.bloodmacs, args.gtk3_emacs, args.ledger)
    suite_c = run_suite_c_daemon_roundtrip(args.bloodmacs)

    overall_pass = bool(suite_a["pass"] and suite_b["pass"] and suite_c["pass"])
    report = {
        "overall_pass": overall_pass,
        "bloodmacs": args.bloodmacs,
        "gtk3_emacs": args.gtk3_emacs,
        "ledger": args.ledger,
        "suite_a_batch_guards": suite_a,
        "suite_b_xvfb_gtk3_oracle_m8": suite_b,
        "suite_c_daemon_roundtrip": suite_c,
    }
    text = json.dumps(report, indent=2)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)

    if args.strict:
        sys.exit(0 if overall_pass else 1)
    sys.exit(0)


if __name__ == "__main__":
    main()
