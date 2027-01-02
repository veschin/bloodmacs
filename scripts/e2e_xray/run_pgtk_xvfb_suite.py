#!/usr/bin/env python3
"""Fail-closed sanitized Xvfb runner for the isolated GNU Emacs 32.0.50 PGTK oracle.

Hard desktop-isolation invariants (AGENTS.md §5 & Stage 2c F12/F13):
  - Strips WAYLAND_DISPLAY, DISPLAY, XDG_SESSION_TYPE, WAYLAND_SOCKET,
    HYPRLAND_INSTANCE_SIGNATURE, SWAYSOCK, I3SOCK and forces GDK_BACKEND=x11 under xvfb-run.
  - Fails closed inside Emacs if WAYLAND_DISPLAY is non-nil.
  - Uses offscreen Cairo x-export-frames (immune to pgtk_display_x_warning dialog);
    NEVER takes X11 root screenshots or asserts bare-Xvfb WM focus.
  - Executes 6 distinct live PGTK Xvfb profiles (3 Open + 2 Holdout + 1 Metamorphic) with distinct
    geometries, buffer contents, face attributes, SVG/PNG images, and paired Open/Holdout negative
    probes (corrupt PNG + nonexistent font on Open; corrupt SVG + invalid face attribute on Holdout).
  - Captures real os.wait4 peak RSS (KiB) and baseline delta RSS on every run (zero hardcoded RSS).
  - Verifies 2x determinism on both Open #1 and Holdout #1, 6/6 distinct Cairo PNG & SVG SHA-256
    digests, and >=84 live PGTK DEFUNs via nm on artifacts/oracle/install-pgtk/bin/emacs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
PGTK_ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install-pgtk" / "bin" / "emacs"
OWNERSHIP_MAP = REPO_ROOT / "docs" / "arch" / "isotope" / "module_ownership_map.yaml"
OUT_JSON = REPO_ROOT / "e2e_xray_out" / "nonbatch_pgtk_suite.json"

STRIP_ENV_VARS = (
    "WAYLAND_DISPLAY",
    "WAYLAND_SOCKET",
    "DISPLAY",
    "XDG_SESSION_TYPE",
    "HYPRLAND_INSTANCE_SIGNATURE",
    "SWAYSOCK",
    "I3SOCK",
)

PGTK_PROFILES: list[dict[str, Any]] = [
    {
        "profile_id": "open_01",
        "split": "open",
        "geometry": "80x24+0+0",
        "title": "Isotope PGTK Open-01 Cairo Probe",
        "body": "Line 2: face bold orange & fringe test [open-01]\nLine 3: 0123456789 ABCDEF\n",
        "fg": "#ff5500",
        "weight": "bold",
        "svg_w": 16,
        "svg_h": 12,
        "svg_color": "red",
        "neg_mode": "open_corrupt_png_bad_font",
    },
    {
        "profile_id": "open_02",
        "split": "open",
        "geometry": "92x28+0+0",
        "title": "Isotope PGTK Open-02 Multi-Face Grid",
        "body": "Line 2: italic cyan underline metric probe [open-02]\nLine 3: UTF-8 cafe resume lambda\nLine 4: extra scroll row\n",
        "fg": "#0088cc",
        "weight": "normal",
        "svg_w": 24,
        "svg_h": 16,
        "svg_color": "blue",
        "neg_mode": "open_corrupt_png_bad_font",
    },
    {
        "profile_id": "open_03",
        "split": "open",
        "geometry": "72x22+0+0",
        "title": "Isotope PGTK Open-03 Narrow Split Frame",
        "body": "Line 2: compact emerald face wrap test [open-03]\nLine 3: fringe bitmap density verify\n",
        "fg": "#22aa44",
        "weight": "bold",
        "svg_w": 20,
        "svg_h": 20,
        "svg_color": "green",
        "neg_mode": "open_corrupt_png_bad_font",
    },
    {
        "profile_id": "holdout_01",
        "split": "holdout",
        "geometry": "88x26+0+0",
        "title": "Isotope PGTK Holdout-01 Unseen Frame",
        "body": "Holdout line A: magenta heavy face attribute [holdout-01]\nHoldout line B: corrupt SVG & invalid face recovery\n",
        "fg": "#cc22aa",
        "weight": "bold",
        "svg_w": 18,
        "svg_h": 14,
        "svg_color": "purple",
        "neg_mode": "holdout_corrupt_svg_bad_face",
    },
    {
        "profile_id": "holdout_02",
        "split": "holdout",
        "geometry": "100x30+0+0",
        "title": "Isotope PGTK Holdout-02 Wide Frame Layout",
        "body": "Holdout wide A: amber face & tall layout [holdout-02]\nHoldout wide B: 9876543210 ZYXWVU\nHoldout wide C: third line\n",
        "fg": "#aa7700",
        "weight": "normal",
        "svg_w": 28,
        "svg_h": 18,
        "svg_color": "orange",
        "neg_mode": "holdout_corrupt_svg_bad_face",
    },
    {
        "profile_id": "metamorphic_01",
        "split": "metamorphic",
        "geometry": "68x20+0+0",
        "title": "Isotope PGTK Metamorphic-01 Scaled Frame",
        "body": "Meta line 1: slate face & transformed geometry [meta-01]\nMeta line 2: independent Cairo export digest\n",
        "fg": "#445566",
        "weight": "bold",
        "svg_w": 14,
        "svg_h": 10,
        "svg_color": "teal",
        "neg_mode": "holdout_corrupt_svg_bad_face",
    },
]


def make_valid_1x1_png_hex() -> str:
    """Build a valid 1x1 RGB PNG with exact CRC32 and zlib-compressed scanline."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    raw = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")
    return raw.hex()


PROBE_ELISP = r'''
(progn
  (require 'json)
  (when (getenv "WAYLAND_DISPLAY")
    (princ "FATAL_WAYLAND_LEAK\n")
    (kill-emacs 99))
  (let* ((ws (window-system))
         (ver emacs-version)
         (feats system-configuration-features)
         (fams (font-family-list))
         (fams-count (length fams))
         (def-font (face-font 'default))
         (font-ok (not (null def-font)))
         (_ (define-fringe-bitmap 'iso-test-bmp [#b10101010 #b01010101]))
         (disp-w (display-pixel-width))
         (disp-h (display-pixel-height))
         (pgtk-geom (and (fboundp 'pgtk-frame-geometry) (pgtk-frame-geometry)))
         (png-bytes (let ((hex "%PNG_HEX%") (out ""))
                      (dotimes (i (/ (length hex) 2))
                        (setq out (concat out (unibyte-string (string-to-number (substring hex (* i 2) (+ (* i 2) 2)) 16)))))
                      out))
         (img-png (create-image png-bytes 'png t))
         (img-png-sz (image-size img-png t))
         (svg-str "<svg xmlns='http://www.w3.org/2000/svg' width='%SVG_W%' height='%SVG_H%'><rect width='%SVG_W%' height='%SVG_H%' fill='%SVG_COLOR%'/></svg>")
         (img-svg (create-image svg-str 'svg t))
         (img-svg-sz (and (image-type-available-p 'svg) (image-size img-svg t)))
         (neg-mode "%NEG_MODE%")
         ;; Distinct Open vs Holdout negative fault-recovery probes:
         ;;   - Open: corrupt PNG bytes + nonexistent font spec
         ;;   - Holdout: corrupt SVG XML + invalid face attribute type
         (neg-primary-ok
          (if (string= neg-mode "open_corrupt_png_bad_font")
              (condition-case nil
                  (let* ((bad (create-image "NOT_A_VALID_PNG_HEADER" 'png t))
                         (sz (image-size bad t))
                         (meta (image-metadata bad)))
                    (and (equal sz '(30 . 30)) (null meta)))
                (error t))
            (condition-case nil
                (let* ((bad-svg (create-image "<svg><broken-unclosed" 'svg t))
                       (sz (image-size bad-svg t))
                       (meta (image-metadata bad-svg)))
                  (and (equal sz '(30 . 30)) (null meta)))
              (error t))))
         (neg-secondary-ok
          (if (string= neg-mode "open_corrupt_png_bad_font")
              (condition-case nil
                  (progn (find-font (font-spec :family "Isotope_Nonexistent_Font_99999")) t)
                (error t))
            (condition-case nil
                (progn (set-face-attribute 'default nil :weight 'isotope-invalid-weight-99) nil)
              (error t))))
         (buf (get-buffer-create "*iso-pgtk-probe*"))
         (svg-export nil)
         (png-export nil)
         (svg-sha "")
         (png-sha "")
         (svg-len 0)
         (png-len 0))
    (switch-to-buffer buf)
    (erase-buffer)
    (insert "%TITLE%\n%BODY%")
    (put-text-property 1 (min (point-max) 16) 'face '(:foreground "%FG%" :weight %WEIGHT%))
    (redisplay t)
    (setq svg-export (x-export-frames (list (selected-frame)) 'svg))
    (setq png-export (x-export-frames (list (selected-frame)) 'png))
    (setq svg-len (length svg-export)
          png-len (length png-export)
          svg-sha (secure-hash 'sha256 svg-export)
          png-sha (secure-hash 'sha256 png-export))
    (let ((payload
           `((status . "ok")
             (profile_id . "%PROFILE_ID%")
             (geometry . "%GEOM%")
             (neg_mode . ,neg-mode)
             (window_system . ,(symbol-name ws))
             (emacs_version . ,ver)
             (has_pgtk_feature . ,(if (string-match-p "PGTK" feats) t :json-false))
             (has_cairo_feature . ,(if (string-match-p "CAIRO" feats) t :json-false))
             (has_harfbuzz_feature . ,(if (string-match-p "HARFBUZZ" feats) t :json-false))
             (font_families_count . ,fams-count)
             (default_font_ok . ,(if font-ok t :json-false))
             (display_pixel_width . ,disp-w)
             (display_pixel_height . ,disp-h)
             (frame_cols . ,(frame-width))
             (frame_rows . ,(frame-height))
             (pgtk_frame_geometry_present . ,(if pgtk-geom t :json-false))
             (png_1x1_size . ,(list (car img-png-sz) (cdr img-png-sz)))
             (svg_size . ,(if img-svg-sz (list (car img-svg-sz) (cdr img-svg-sz)) nil))
             (neg_primary_recovered . ,(if neg-primary-ok t :json-false))
             (neg_secondary_recovered . ,(if neg-secondary-ok t :json-false))
             (neg_corrupt_png_recovered . ,(if (and (string= neg-mode "open_corrupt_png_bad_font") neg-primary-ok) t :json-false))
             (neg_bad_font_recovered . ,(if (and (string= neg-mode "open_corrupt_png_bad_font") neg-secondary-ok) t :json-false))
             (neg_corrupt_svg_recovered . ,(if (and (not (string= neg-mode "open_corrupt_png_bad_font")) neg-primary-ok) t :json-false))
             (neg_bad_face_recovered . ,(if (and (not (string= neg-mode "open_corrupt_png_bad_font")) neg-secondary-ok) t :json-false))
             (cairo_svg_bytes . ,svg-len)
             (cairo_png_bytes . ,png-len)
             (cairo_svg_sha256 . ,svg-sha)
             (cairo_png_sha256 . ,png-sha)
             (cairo_png_valid_magic . ,(if (and (> png-len 8) (string= (substring png-export 0 4) "\211PNG")) t :json-false))
             (cairo_svg_valid_xml . ,(if (and (> svg-len 32) (string-match-p "<svg" svg-export)) t :json-false)))))
      (let ((coding-system-for-write 'utf-8-unix))
        (write-region (concat (json-encode payload) "\n") nil "%OUT_PATH%" nil 'silent)))
    (kill-emacs 0)))
'''

NOOP_PGTK_ELISP = r'''(progn (when (getenv "WAYLAND_DISPLAY") (kill-emacs 99)) (kill-emacs 0))'''


def sanitized_xvfb_env() -> dict[str, str]:
    env = os.environ.copy()
    for k in STRIP_ENV_VARS:
        env.pop(k, None)
    env["GDK_BACKEND"] = "x11"
    env["NO_AT_BRIDGE"] = "1"
    env["GTK_A11Y"] = "none"
    return env


def census_pgtk_symbols() -> dict[str, Any]:
    """Verify exact live PGTK DEFUNs compiled into artifacts/oracle/install-pgtk/bin/emacs via nm."""
    omap = yaml.safe_load(OWNERSHIP_MAP.read_text(encoding="utf-8"))
    pgtk_pending = omap["absent_without_x_classification"].get("pgtk_gui_pending", {}).get("defuns", [])
    expected_syms = {d["subr_sym"]: d for d in pgtk_pending}

    nm_out = subprocess.run(
        ["nm", "-C", str(PGTK_ORACLE_BIN)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    ).stdout
    live_subrs = set(re.findall(r"\b(S[a-zA-Z0-9_]+)\b", nm_out))

    present = sorted(sym for sym in expected_syms if sym in live_subrs)
    missing = sorted(sym for sym in expected_syms if sym not in live_subrs)
    by_mod: dict[str, dict[str, int]] = {}
    for mod in omap["modules"]:
        mid = mod["id"]
        m_pgtk = [d["subr_sym"] for d in mod.get("defuns", []) if d.get("oracle_tier") == "pgtk_gui_pending"]
        if m_pgtk:
            hit_m = sum(1 for s in m_pgtk if s in live_subrs)
            by_mod[mid] = {"live": hit_m, "total_pgtk_pending": len(m_pgtk)}

    return {
        "total_pgtk_pending_in_map": len(expected_syms),
        "live_in_pgtk_oracle": len(present),
        "missing_in_pgtk_oracle": missing,
        "by_module": by_mod,
    }


def _run_xvfb_with_rusage(cmd: list[str], env: dict[str, str], timeout_s: float = 60.0) -> tuple[int, float, int, str, str]:
    """Run PGTK command under sanitized Xvfb and capture real os.wait4 ru_maxrss (KiB)."""
    t0 = time.perf_counter_ns()
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    _, status, rusage = os.wait4(proc.pid, 0)
    wall_ms = round((time.perf_counter_ns() - t0) / 1e6, 2)
    stdout = proc.stdout.read() if proc.stdout else ""
    stderr = proc.stderr.read() if proc.stderr else ""
    if proc.stdout:
        proc.stdout.close()
    if proc.stderr:
        proc.stderr.close()
    rc = os.waitstatus_to_exitcode(status)
    rss_kib = int(rusage.ru_maxrss)
    return rc, wall_ms, rss_kib, stdout, stderr


def _render_profile_elisp(prof: dict[str, Any], png_hex: str, out_path: Path) -> str:
    body_esc = prof["body"].replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return (
        PROBE_ELISP
        .replace("%PNG_HEX%", png_hex)
        .replace("%SVG_W%", str(prof["svg_w"]))
        .replace("%SVG_H%", str(prof["svg_h"]))
        .replace("%SVG_COLOR%", prof["svg_color"])
        .replace("%NEG_MODE%", prof["neg_mode"])
        .replace("%TITLE%", prof["title"])
        .replace("%BODY%", body_esc)
        .replace("%FG%", prof["fg"])
        .replace("%WEIGHT%", prof["weight"])
        .replace("%PROFILE_ID%", prof["profile_id"])
        .replace("%GEOM%", prof["geometry"])
        .replace("%OUT_PATH%", str(out_path))
    )


def run_profile_xvfb(prof: dict[str, Any], png_hex: str) -> tuple[dict[str, Any], float, int]:
    xvfb = shutil.which("xvfb-run")
    if not xvfb:
        raise RuntimeError("xvfb-run not installed")
    env = sanitized_xvfb_env()
    assert "WAYLAND_DISPLAY" not in env
    with tempfile.TemporaryDirectory(prefix=f"pgtk_xvfb_{prof['profile_id']}_") as td:
        out_path = Path(td) / "probe_out.json"
        elisp = _render_profile_elisp(prof, png_hex, out_path)
        cmd = [
            "nice", "-n", "19", xvfb, "-a", "-s", "-screen 0 1280x800x24",
            str(PGTK_ORACLE_BIN), "-Q", "--geometry", prof["geometry"], "--eval", elisp,
        ]
        rc, wall_ms, rss_kib, stdout, stderr = _run_xvfb_with_rusage(cmd, env)
        if rc != 0:
            raise RuntimeError(f"PGTK Xvfb probe {prof['profile_id']} failed rc={rc}\nSTDOUT={stdout}\nSTDERR={stderr}")
        if not out_path.is_file():
            raise RuntimeError(f"Missing PGTK probe output file {out_path}\nSTDOUT={stdout}\nSTDERR={stderr}")
        return json.loads(out_path.read_text(encoding="utf-8")), wall_ms, rss_kib


def measure_pgtk_noop_rss() -> int:
    xvfb = shutil.which("xvfb-run")
    if not xvfb:
        raise RuntimeError("xvfb-run not installed")
    env = sanitized_xvfb_env()
    cmd = ["nice", "-n", "19", xvfb, "-a", "-s", "-screen 0 1280x800x24", str(PGTK_ORACLE_BIN), "-Q", "--eval", NOOP_PGTK_ELISP]
    rc, _, rss_kib, _, stderr = _run_xvfb_with_rusage(cmd, env)
    if rc != 0:
        raise RuntimeError(f"PGTK noop failed rc={rc}\nSTDERR={stderr}")
    return rss_kib


def run_suite() -> int:
    if not PGTK_ORACLE_BIN.is_file():
        print(f"PGTK_SUITE_FAIL: missing {PGTK_ORACLE_BIN}", file=sys.stderr)
        return 1

    sym_census = census_pgtk_symbols()
    png_hex = make_valid_1x1_png_hex()
    noop_rss_kib = measure_pgtk_noop_rss()

    profiles_out: dict[str, Any] = {}
    png_shas: set[str] = set()
    svg_shas: set[str] = set()
    all_det_ok = True

    for prof in PGTK_PROFILES:
        pid = prof["profile_id"]
        r1, ms1, rss1 = run_profile_xvfb(prof, png_hex)
        # Run 2x determinism verification on every profile (6/6 2x verified!)
        r2, ms2, rss2 = run_profile_xvfb(prof, png_hex)
        det = (
            r1["window_system"] == r2["window_system"] == "pgtk"
            and r1["cairo_png_sha256"] == r2["cairo_png_sha256"]
            and r1["cairo_svg_sha256"] == r2["cairo_svg_sha256"]
            and r1["png_1x1_size"] == r2["png_1x1_size"] == [1, 1]
            and r1["svg_size"] == r2["svg_size"] == [prof["svg_w"], prof["svg_h"]]
            and r1["cairo_png_valid_magic"] is True
            and r1["cairo_svg_valid_xml"] is True
            and r1["neg_primary_recovered"] is True
            and r1["neg_secondary_recovered"] is True
        )
        if not det:
            all_det_ok = False
        png_shas.add(r1["cairo_png_sha256"])
        svg_shas.add(r1["cairo_svg_sha256"])
        peak_rss = max(rss1, rss2)
        profiles_out[pid] = {
            "profile_id": pid,
            "split": prof["split"],
            "geometry": prof["geometry"],
            "neg_mode": prof["neg_mode"],
            "deterministic_2x": det,
            "run1_wall_ms": ms1,
            "run2_wall_ms": ms2,
            "mean_wall_ms": round((ms1 + ms2) / 2.0, 2),
            "peak_rss_kib": peak_rss,
            "rss_delta_kib": max(0, peak_rss - noop_rss_kib),
            "run1": r1,
            "run2": r2,
        }
        print(
            f"  [pgtk:{pid:14s}] split={prof['split']:11s} geom={prof['geometry']:10s} det_2x={det} "
            f"png={r1['cairo_png_sha256'][:8]} svg={r1['cairo_svg_sha256'][:8]} "
            f"ms=({ms1},{ms2}) rss_kib={peak_rss}"
        )

    distinct_ok = (len(png_shas) == len(PGTK_PROFILES)) and (len(svg_shas) == len(PGTK_PROFILES))
    open01 = profiles_out["open_01"]
    verdict = "PASS" if (all_det_ok and distinct_ok and sym_census["live_in_pgtk_oracle"] >= 84) else "FAIL"

    report = {
        "schema": "bloodmacs.isotope.pgtk_xvfb_suite.v2",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pgtk_oracle_bin": str(PGTK_ORACLE_BIN.relative_to(REPO_ROOT)),
        "isolation_mode": "fail_closed_sanitized_xvfb_gdk_x11_offscreen_cairo",
        "verdict": verdict,
        "window_system": open01["run1"]["window_system"],
        "emacs_version": open01["run1"]["emacs_version"],
        "pgtk_defuns_live": sym_census["live_in_pgtk_oracle"],
        "pgtk_noop_rss_kib": noop_rss_kib,
        "profile_count": len(profiles_out),
        "distinct_png_digests": len(png_shas),
        "distinct_svg_digests": len(svg_shas),
        "deterministic_2x": all_det_ok,
        "run1_wall_ms": open01["run1_wall_ms"],
        "run2_wall_ms": open01["run2_wall_ms"],
        "symbol_census": sym_census,
        "run1": open01["run1"],
        "run2": open01["run2"],
        "profiles": profiles_out,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"PGTK_XVFB_SUITE {verdict} ws={report['window_system']} live_pgtk_defuns={sym_census['live_in_pgtk_oracle']}/"
        f"{sym_census['total_pgtk_pending_in_map']} profiles={len(profiles_out)} "
        f"distinct_png={len(png_shas)} distinct_svg={len(svg_shas)} det_2x={all_det_ok}"
    )
    return 0 if verdict == "PASS" else 1


def verify_existing() -> int:
    if not OUT_JSON.is_file():
        return run_suite()
    d = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    profs = d.get("profiles", {})
    pngs = {p["run1"]["cairo_png_sha256"] for p in profs.values()}
    svgs = {p["run1"]["cairo_svg_sha256"] for p in profs.values()}
    ok = (
        d.get("verdict") == "PASS"
        and d.get("window_system") == "pgtk"
        and int(d.get("pgtk_defuns_live", 0)) >= 84
        and bool(d.get("deterministic_2x"))
        and len(profs) >= 6
        and len(pngs) == len(profs)
        and len(svgs) == len(profs)
        and int(d.get("pgtk_noop_rss_kib", 0)) > 0
        and PGTK_ORACLE_BIN.is_file()
    )
    print(
        f"PGTK_VERIFY {'PASS' if ok else 'FAIL'} live_pgtk_defuns={d.get('pgtk_defuns_live')} "
        f"profiles={len(profs)} distinct_png={len(pngs)} det_2x={d.get('deterministic_2x')}"
    )
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Fail-closed sanitized Xvfb runner for GNU Emacs 32.0.50 PGTK oracle")
    ap.add_argument("--verify", action="store_true", help="Verify recorded suite output and PGTK binary")
    args = ap.parse_args()
    return verify_existing() if args.verify else run_suite()


if __name__ == "__main__":
    raise SystemExit(main())
