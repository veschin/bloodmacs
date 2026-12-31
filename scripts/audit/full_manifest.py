#!/usr/bin/env python3
"""Deterministic 4-layer compatibility manifest and 231-slice generator for GNU Emacs 32.0.50.

Covers 100% of the active Linux/PGTK compatibility surface (180 files, 463,613 LOC):
  Layer 1 (src_c):     80 active Linux emacs/src/*.c files -> 172 Track-1/2 + 14 Track-3 PTY slices
  Layer 2 (src_h):     70 active Linux emacs/src/*.h files -> 15 domain header packs (incl. emacs-module.h)
  Layer 3 (lib_src):    6 Linux emacs/lib-src/*.c files -> 6 slices (incl. emacsclient.c daemon protocol)
  Layer 4 (core_lisp): 24 core interface emacs/lisp/*.el files -> 24 consumer-contract slices

Zero LLM tokens spent; preserves explicit Evidence v2 inventory (included vs uncovered units/branches).

Usage:
  python3 scripts/audit/full_manifest.py --build --slices-dir <dir> --out docs/audits/full_re_manifest.json
  python3 scripts/audit/full_manifest.py --validate docs/audits/full_re_manifest.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import c_slicer  # noqa: E402
import defun_diff  # noqa: E402

EMACS_ROOT = REPO_ROOT / "emacs"
EMACS_SRC = EMACS_ROOT / "src"
EMACS_LIBSRC = EMACS_ROOT / "lib-src"
EMACS_LISP = EMACS_ROOT / "lisp"

EXTRA_NON_DEFUN_C = [
    "bidi.c",
    "ftfont.c",
    "gtkutil.c",
    "intervals.c",
    "itree.c",
    "pgtkterm.c",
    "regex-emacs.c",
]

EXCLUDED_H_PREFIXES = (
    "w32", "ns", "mac", "dos", "msdos", "haiku", "android", "cygwin",
    "xterm", "xfns", "xmenu", "xselect", "xsettings", "xsmfns", "xwidget",
)

LIBSRC_FILES = [
    "emacsclient.c",
    "hexl.c",
    "etags.c",
    "ebrowse.c",
    "movemail.c",
    "make-docfile.c",
]

CORE_LISP_FILES = [
    "loadup.el",
    "startup.el",
    "subr.el",
    "simple.el",
    "minibuffer.el",
    "window.el",
    "frame.el",
    "faces.el",
    "files.el",
    "server.el",
    "emacs-lisp/bytecomp.el",
    "emacs-lisp/comp.el",
    "emacs-lisp/comp-common.el",
    "emacs-lisp/cconv.el",
    "emacs-lisp/macroexp.el",
    "emacs-lisp/nadvice.el",
    "emacs-lisp/cl-lib.el",
    "treesit.el",
    "term/xterm.el",
    "term/tty-colors.el",
    "progmodes/hideshow.el",
    "isearch.el",
    "international/mule.el",
    "international/mule-cmds.el",
]

INTERACTIVE_PTY_ANCHORS: dict[str, list[str]] = {
    "xdisp.c": [r"load_overlay_strings", r"handle_invisible_prop", r"handle_display_prop", r"resize_mini_window", r"display_mode_line"],
    "keyboard.c": [r"command_loop_1", r"read_key_sequence", r"recursive-edit", r"abort-recursive-edit", r"quit"],
    "minibuf.c": [r"read_minibuf", r"read-from-minibuffer", r"exit-minibuffer", r"minibuffer-contents"],
    "window.c": [r"select-window", r"split-window", r"window-start", r"set-window-point", r"window-text-pixel-size"],
    "frame.c": [r"make-frame", r"frame-parameters", r"set-frame-parameter", r"frame-width"],
    "keymap.c": [r"lookup-key", r"key-binding", r"current-active-maps", r"use-local-map"],
    "dispnew.c": [r"update_frame", r"redisplay", r"sit-for", r"sleep-for"],
    "cmds.c": [r"self-insert-command", r"forward-char", r"delete-char", r"forward-line"],
    "callint.c": [r"call-interactively", r"prefix-numeric-value", r"interactive"],
    "term.c": [r"tty_write_glyphs", r"tty_set_terminal_modes", r"send-string-to-terminal", r"tty-display-color-cells"],
    "terminal.c": [r"terminal-parameter", r"set-terminal-parameter", r"frame-terminal", r"delete-terminal"],
    "textprop.c": [r"put-text-property", r"get-text-property", r"next-single-property-change", r"text-properties-at"],
    "xfaces.c": [r"merge-face", r"face-attribute", r"internal-set-lisp-face-attribute", r"face-list"],
    "pgtkterm.c": [r"pgtk_read_socket", r"pgtk_update", r"pgtk_draw", r"pgtk_set"],
}

DOMAIN_MAP: dict[str, str] = {
    # M1 Lisp Runtime & Compiler
    "alloc.c": "M1", "bytecode.c": "M1", "comp.c": "M1", "data.c": "M1", "doc.c": "M1",
    "emacs.c": "M1", "eval.c": "M1", "floatfns.c": "M1", "fns.c": "M1", "lread.c": "M1",
    "pdumper.c": "M1", "print.c": "M1", "profiler.c": "M1",
    # M2 Buffer, Text, Encoding & Properties
    "bidi.c": "M2", "buffer.c": "M2", "casefiddle.c": "M2", "casetab.c": "M2", "category.c": "M2",
    "ccl.c": "M2", "character.c": "M2", "charset.c": "M2", "chartab.c": "M2", "coding.c": "M2",
    "composite.c": "M2", "editfns.c": "M2", "insdel.c": "M2", "intervals.c": "M2", "itree.c": "M2",
    "marker.c": "M2", "textconv.c": "M2", "textprop.c": "M2", "undo.c": "M2",
    # M3 Search, Regex, Syntax & Tree-sitter
    "regex-emacs.c": "M3", "search.c": "M3", "syntax.c": "M3", "treesit.c": "M3",
    # M4 Command Loop, Keymaps & Minibuffer
    "callint.c": "M4", "cmds.c": "M4", "indent.c": "M4", "keyboard.c": "M4", "keymap.c": "M4",
    "menu.c": "M4", "minibuf.c": "M4",
    # M5 Windows, Frames, Faces & Fonts
    "font.c": "M5", "fontset.c": "M5", "frame.c": "M5", "fringe.c": "M5", "ftfont.c": "M5",
    "image.c": "M5", "lcms.c": "M5", "window.c": "M5", "xfaces.c": "M5",
    # M6 Redisplay Engine
    "dispnew.c": "M6", "xdisp.c": "M6",
    # M7 OS, IO, Process, Timers, Libs & ABI
    "atimer.c": "M7", "callproc.c": "M7", "dbusbind.c": "M7", "decompress.c": "M7", "dired.c": "M7",
    "emacs-module.c": "M7", "fileio.c": "M7", "filelock.c": "M7", "gnutls.c": "M7", "inotify.c": "M7",
    "json.c": "M7", "process.c": "M7", "sound.c": "M7", "sqlite.c": "M7", "sysdep.c": "M7",
    "thread.c": "M7", "timefns.c": "M7", "xml.c": "M7",
    # M8 Backends (TTY & PGTK)
    "gtkutil.c": "M8", "pgtkfns.c": "M8", "pgtkim.c": "M8", "pgtkmenu.c": "M8",
    "pgtkselect.c": "M8", "pgtkterm.c": "M8", "term.c": "M8", "terminal.c": "M8",
}


def domain_for_header(name: str) -> str:
    stem = name[:-2]
    if f"{stem}.c" in DOMAIN_MAP:
        return DOMAIN_MAP[f"{stem}.c"]
    if any(k in stem for k in ("lisp", "bignum", "bytecode", "comp", "pdump", "globals", "conf", "config", "thread", "sys", "block")):
        return "M1"
    if any(k in stem for k in ("buffer", "char", "cod", "compo", "interv", "itree", "ccl", "bidi", "category")):
        return "M2"
    if any(k in stem for k in ("regex", "syntax", "treesit", "search")):
        return "M3"
    if any(k in stem for k in ("key", "cmd", "mini", "menu", "term", "tty")):
        return "M4"
    if any(k in stem for k in ("disp", "frame", "window", "font", "face", "image", "fringe", "pgtk", "gtk", "gui")):
        return "M6"
    if any(k in stem for k in ("proc", "file", "dir", "mod", "time", "net", "gnu", "sql", "xml", "json", "dbus", "sound", "inotify", "atimer")):
        return "M7"
    return "M1"


def domain_for_lisp(rel: str) -> str:
    if any(k in rel for k in ("loadup", "startup", "subr", "bytecomp", "comp", "cconv", "macroexp", "nadvice", "cl-lib")):
        return "M1"
    if any(k in rel for k in ("mule",)):
        return "M2"
    if any(k in rel for k in ("treesit", "isearch", "hideshow")):
        return "M3"
    if any(k in rel for k in ("minibuffer", "simple")):
        return "M4"
    if any(k in rel for k in ("window", "frame", "faces")):
        return "M5"
    if any(k in rel for k in ("files", "server")):
        return "M7"
    if any(k in rel for k in ("term/",)):
        return "M8"
    return "M1"


def condense_header_pack(pack_id: str, domain: str, h_files: list[pathlib.Path], out_path: pathlib.Path, max_lines: int = 700) -> dict[str, Any]:
    """Deterministically condense a domain pack of emacs/src/*.h files to <= max_lines."""
    raw_loc = 0
    out_lines = [
        f"=== LAYER 2 HEADER PACK: {pack_id} (domain={domain}, files={len(h_files)}) ===",
        "Files: " + ", ".join(p.name for p in h_files),
        "",
    ]
    keep_re = re.compile(
        r"^\s*(?:#\s*define\s+[A-Z0-9_]+|enum\b|struct\b|union\b|typedef\b|extern\b|INLINE\b|DECLARE_|DEF_|SYM|LISP_|EMACS_)"
    )
    total_decls = 0
    included_decls = 0
    budget_per_file = max(35, (max_lines - 10) // max(1, len(h_files)))
    for hp in h_files:
        lines = hp.read_text(encoding="utf-8", errors="ignore").splitlines()
        raw_loc += len(lines)
        out_lines.append(f"--- HEADER: emacs/src/{hp.name} ({len(lines)} lines) ---")
        matched = [(i + 1, ln) for i, ln in enumerate(lines) if keep_re.match(ln)]
        total_decls += len(matched)
        # Keep emacs-module.h nearly verbatim since it defines the public C ABI!
        cap = 260 if hp.name == "emacs-module.h" else budget_per_file
        if hp.name == "emacs-module.h":
            for i, ln in enumerate(lines[:cap], 1):
                out_lines.append(f"L{i}: {ln}")
            included_decls += len(matched)
        else:
            for lno, ln in matched[:cap]:
                out_lines.append(f"L{lno}: {ln}")
            included_decls += min(len(matched), cap)
        out_lines.append("")

    if len(out_lines) > max_lines:
        out_lines = out_lines[: max_lines - 1] + [f"/* ... truncated to {max_lines} lines ... */"]
    content = "\n".join(out_lines)
    out_path.write_text(content, encoding="utf-8")
    return {
        "slice_id": pack_id,
        "layer": "src_h",
        "track": "track1_batch",
        "domain": domain,
        "files": [f"emacs/src/{p.name}" for p in h_files],
        "raw_loc": raw_loc,
        "slice_loc": len(out_lines),
        "slice_path": str(out_path),
        "included_units": included_decls,
        "uncovered_units": max(0, total_decls - included_decls),
    }


def condense_lisp_interface(rel_path: str, out_path: pathlib.Path, max_lines: int = 700) -> dict[str, Any]:
    """Deterministically extract consumer-side engine contracts from a core emacs/lisp/*.el file."""
    src_path = EMACS_LISP / rel_path
    lines = src_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    raw_loc = len(lines)
    domain = domain_for_lisp(rel_path)

    def_re = re.compile(r"^\((defun|defsubst|defmacro|defvar|defcustom|defconst|defalias|define-minor-mode|define-derived-mode|defface|cl-defun)\s+([^\s()]+)")
    hook_re = re.compile(r"(?:run-hooks|run-hook-with-args|add-hook|put-text-property|overlay-put|make-overlay|set-window-|frame-parameter|define-key|declare-function)\b")

    defs: list[tuple[int, str, str]] = []
    hook_lines: list[tuple[int, str]] = []
    for i, ln in enumerate(lines, 1):
        m = def_re.match(ln)
        if m:
            defs.append((i, m.group(1), m.group(2)))
        if hook_re.search(ln):
            hook_lines.append((i, ln[:120]))

    out_lines = [
        f"=== LAYER 4 CORE LISP INTERFACE: emacs/lisp/{rel_path} ({raw_loc} lines, domain={domain}) ===",
        f"Definitions found: {len(defs)}, C-interface/hook/property sites: {len(hook_lines)}",
        "",
        "--- KEY DEFINITIONS & SIGNATURES (with doc/body preview) ---",
    ]
    # Include top definitions (signature + 2-3 lines) up to 480 lines
    included_defs = 0
    for lno, kind, name in defs:
        if len(out_lines) >= 480:
            break
        included_defs += 1
        out_lines.append(f"L{lno}: ({kind} {name}")
        for off in range(1, 4):
            if lno - 1 + off < raw_loc:
                sub = lines[lno - 1 + off]
                if sub.startswith("("):
                    break
                out_lines.append(f"  {sub[:120]}")
    out_lines.append("")
    out_lines.append("--- C-PRIMITIVE / HOOK / OVERLAY / PROPERTY INTERACTION SITES ---")
    for lno, txt in hook_lines[: max(0, max_lines - len(out_lines) - 2)]:
        out_lines.append(f"L{lno}: {txt}")

    content = "\n".join(out_lines[:max_lines])
    out_path.write_text(content, encoding="utf-8")
    return {
        "slice_id": "L4_" + rel_path.replace("/", "_").replace(".el", ""),
        "layer": "core_lisp",
        "track": "track1_batch",
        "domain": domain,
        "files": [f"emacs/lisp/{rel_path}"],
        "raw_loc": raw_loc,
        "slice_loc": len(content.splitlines()),
        "slice_path": str(out_path),
        "included_units": included_defs,
        "uncovered_units": max(0, len(defs) - included_defs),
    }


def build_manifest(slices_dir: pathlib.Path, out_json: pathlib.Path) -> dict[str, Any]:
    slices_dir.mkdir(parents=True, exist_ok=True)
    all_slices: list[dict[str, Any]] = []
    layer_stats: dict[str, dict[str, Any]] = {}

    # --- LAYER 1: 80 active Linux emacs/src/*.c files ---
    mapped_c = {f for _, fs in defun_diff.TASK_C_FILES.values() for f in fs}
    layer1_files = sorted(mapped_c | set(EXTRA_NON_DEFUN_C))
    l1_raw_loc = 0
    l1_defuns = 0
    l1_slices_count = 0
    l1_dir = slices_dir / "layer1_src_c"
    for fname in layer1_files:
        src_path = EMACS_SRC / fname
        dom = DOMAIN_MAP.get(fname, "M1")
        res = c_slicer.slice_c_file(src_path, l1_dir, target_loc=700, raw_per_slice=2500)
        l1_raw_loc += res["raw_loc"]
        l1_defuns += len(res["all_defuns"])
        for idx, sm in enumerate(res["slices"], 1):
            l1_slices_count += 1
            cnt = sm["counts"]
            track = "track1_2_batch_stream" if fname in ("callproc.c", "process.c", "print.c", "emacs.c", "fileio.c", "dired.c") else "track1_batch"
            all_slices.append({
                "slice_id": f"L1_{src_path.stem}_{idx:02d}",
                "layer": "src_c",
                "track": track,
                "domain": dom,
                "files": [f"emacs/src/{fname}"],
                "raw_loc": res["raw_loc"] if idx == 1 else 0,
                "slice_loc": sm["slice_loc"],
                "slice_path": sm["slice_txt_path"],
                "included_units": cnt.get("included_defuns", 0) + cnt.get("included_helpers", 0),
                "uncovered_units": cnt.get("uncovered_defuns", 0),
                "included_branches": cnt.get("included_branches", 0),
                "uncovered_branches": cnt.get("uncovered_branches", 0),
            })
        # Also emit Track-3 interactive PTY anchor slice for the 14 interactive UI files
        if fname in INTERACTIVE_PTY_ANCHORS:
            pty_dir = slices_dir / "layer1_pty_c"
            pres = c_slicer.slice_c_file(src_path, pty_dir, target_loc=650, anchors=INTERACTIVE_PTY_ANCHORS[fname])
            for sm in pres["slices"]:
                l1_slices_count += 1
                cnt = sm["counts"]
                all_slices.append({
                    "slice_id": f"L1_PTY_{src_path.stem}",
                    "layer": "src_c",
                    "track": "track3_pty",
                    "domain": dom,
                    "files": [f"emacs/src/{fname}"],
                    "raw_loc": 0,
                    "slice_loc": sm["slice_loc"],
                    "slice_path": sm["slice_txt_path"],
                    "included_units": cnt.get("included_defuns", 0) + cnt.get("included_helpers", 0),
                    "uncovered_units": cnt.get("uncovered_defuns", 0),
                    "included_branches": cnt.get("included_branches", 0),
                    "uncovered_branches": cnt.get("uncovered_branches", 0),
                })
    layer_stats["src_c"] = {
        "files": len(layer1_files),
        "raw_loc": l1_raw_loc,
        "defuns": l1_defuns,
        "slices": l1_slices_count,
    }

    # --- LAYER 2: 70 active Linux emacs/src/*.h files -> 15 domain header packs ---
    h_files = sorted([p for p in EMACS_SRC.glob("*.h") if not p.name.startswith(EXCLUDED_H_PREFIXES)])
    by_dom: dict[str, list[pathlib.Path]] = {}
    for hp in h_files:
        d = domain_for_header(hp.name)
        by_dom.setdefault(d, []).append(hp)
    # Split large domain buckets so total header packs == ~15 (each <= ~5-6 files)
    h_packs: list[tuple[str, str, list[pathlib.Path]]] = []
    for dom in sorted(by_dom):
        grp = by_dom[dom]
        # Keep emacs-module.h in its own dedicated ABI focus pack if present
        mod_h = [p for p in grp if p.name == "emacs-module.h"]
        rest = [p for p in grp if p.name != "emacs-module.h"]
        if mod_h:
            h_packs.append((f"L2_{dom}_abi_module", dom, mod_h))
        chunk_sz = 6
        for ci in range(0, len(rest), chunk_sz):
            sub = rest[ci : ci + chunk_sz]
            h_packs.append((f"L2_{dom}_h_{ci // chunk_sz + 1:02d}", dom, sub))
    l2_dir = slices_dir / "layer2_src_h"
    l2_dir.mkdir(parents=True, exist_ok=True)
    l2_raw_loc = 0
    for pid, dom, grp in h_packs:
        entry = condense_header_pack(pid, dom, grp, l2_dir / f"{pid}.txt")
        l2_raw_loc += entry["raw_loc"]
        all_slices.append(entry)
    layer_stats["src_h"] = {
        "files": len(h_files),
        "raw_loc": l2_raw_loc,
        "slices": len(h_packs),
    }

    # --- LAYER 3: 6 Linux emacs/lib-src/*.c files ---
    l3_dir = slices_dir / "layer3_lib_src"
    l3_raw_loc = 0
    l3_slices = 0
    for fname in LIBSRC_FILES:
        src_path = EMACS_LIBSRC / fname
        res = c_slicer.slice_c_file(src_path, l3_dir, target_loc=700, raw_per_slice=10000)
        l3_raw_loc += res["raw_loc"]
        for sm in res["slices"]:
            l3_slices += 1
            cnt = sm["counts"]
            all_slices.append({
                "slice_id": f"L3_{src_path.stem}",
                "layer": "lib_src",
                "track": "track1_2_batch_stream" if fname == "emacsclient.c" else "track1_batch",
                "domain": "M7",
                "files": [f"emacs/lib-src/{fname}"],
                "raw_loc": res["raw_loc"],
                "slice_loc": sm["slice_loc"],
                "slice_path": sm["slice_txt_path"],
                "included_units": cnt.get("included_defuns", 0) + cnt.get("included_helpers", 0),
                "uncovered_units": cnt.get("uncovered_defuns", 0),
                "included_branches": cnt.get("included_branches", 0),
                "uncovered_branches": cnt.get("uncovered_branches", 0),
            })
    layer_stats["lib_src"] = {
        "files": len(LIBSRC_FILES),
        "raw_loc": l3_raw_loc,
        "slices": l3_slices,
    }

    # --- LAYER 4: 24 core interface emacs/lisp/*.el files ---
    l4_dir = slices_dir / "layer4_core_lisp"
    l4_dir.mkdir(parents=True, exist_ok=True)
    l4_raw_loc = 0
    for rel in CORE_LISP_FILES:
        safe = rel.replace("/", "_").replace(".el", "")
        entry = condense_lisp_interface(rel, l4_dir / f"L4_{safe}.txt")
        l4_raw_loc += entry["raw_loc"]
        all_slices.append(entry)
    layer_stats["core_lisp"] = {
        "files": len(CORE_LISP_FILES),
        "raw_loc": l4_raw_loc,
        "slices": len(CORE_LISP_FILES),
    }

    unique_files = sorted({f for s in all_slices for f in s["files"]})
    manifest = {
        "schema_version": "1.0.0",
        "scope": "GNU Emacs 32.0.50 Active Linux/PGTK 4-Layer Compatibility Surface",
        "slices_dir": str(slices_dir),
        "layers": layer_stats,
        "totals": {
            "files": len(unique_files),
            "raw_loc": sum(v["raw_loc"] for v in layer_stats.values()),
            "slices": len(all_slices),
            "slice_loc": sum(s["slice_loc"] for s in all_slices),
        },
        "slices": all_slices,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def validate_manifest(path: pathlib.Path) -> int:
    if not path.is_file():
        print(f"ERROR: missing manifest {path}", file=sys.stderr)
        return 2
    m = json.loads(path.read_text(encoding="utf-8"))
    layers = m.get("layers", {})
    for req in ("src_c", "src_h", "lib_src", "core_lisp"):
        if req not in layers:
            print(f"ERROR: missing layer {req}", file=sys.stderr)
            return 2
    slices = m.get("slices", [])
    if not slices:
        print("ERROR: empty slices list", file=sys.stderr)
        return 2
    missing_slice_files = [s["slice_path"] for s in slices if not pathlib.Path(s["slice_path"]).is_file()]
    if missing_slice_files:
        print(f"ERROR: {len(missing_slice_files)} slice files missing on disk (first: {missing_slice_files[0]})", file=sys.stderr)
        return 2
    unique_files = {f for s in slices for f in s["files"]}
    if len(unique_files) != 180:
        print(f"ERROR: expected 180 unique files, got {len(unique_files)}", file=sys.stderr)
        return 2
    print(json.dumps({"status": "VALID", "totals": m["totals"], "layers": layers}, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--slices-dir", type=pathlib.Path, default=pathlib.Path("/home/veschin/.gemini/antigravity-cli/brain/474f1055-4c2c-4a91-9db2-c69c11579cd9/scratch/v3_audit/slices"))
    ap.add_argument("--out", type=pathlib.Path, default=REPO_ROOT / "docs/audits/full_re_manifest.json")
    ap.add_argument("--validate", type=pathlib.Path, default=None)
    args = ap.parse_args()
    if args.build:
        m = build_manifest(args.slices_dir, args.out)
        print(json.dumps({"status": "BUILT", "totals": m["totals"], "layers": m["layers"]}, indent=2))
        return 0
    if args.validate is not None:
        return validate_manifest(args.validate)
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
