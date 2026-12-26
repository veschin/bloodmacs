#!/usr/bin/env bash
# Machine-measured parity report for Bloodmacs against frozen GNU Emacs 32.0.50 oracle.
# Never hand-edit parity percentages in README.md — generate them from this script!
set -u

BIN="${1:-./artifacts/tools/bloodmacs}"
TIMEOUT_S="${TIMEOUT_S:-5}"

if [ ! -x "$BIN" ]; then
  echo "ERROR: bloodmacs binary not found or not executable: $BIN" >&2
  exit 1
fi

pass=0
skip_only=0
fail=0
read_err=0
timeout_cnt=0
total=0
tests_passed=0
tests_unexpected=0
tests_skipped=0

echo "=== Bloodmacs Live Oracle Parity Report ($(date -Iseconds)) ==="
echo "Binary: $BIN"
echo ""
printf "%-36s %-10s %s\n" "Test File" "Status" "Detail"
printf "%-36s %-10s %s\n" "------------------------------------" "----------" "----------------------------------------"

for f in emacs/test/src/*-tests.el; do
  total=$((total + 1))
  base=$(basename "$f")
  out=$(ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 nice -n 19 timeout "$TIMEOUT_S" \
    "$BIN" -Q --batch -l "$f" -f ert-run-tests-batch-and-exit 2>&1)
  rc=$?
  last=$(printf "%s\n" "$out" | tail -n 1)

  if [ "$rc" -eq 124 ]; then
    timeout_cnt=$((timeout_cnt + 1))
    fail=$((fail + 1))
    printf "%-36s %-10s %s\n" "$base" "TIMEOUT" "exceeded ${TIMEOUT_S}s"
    continue
  fi

  if printf "%s" "$out" | grep -q "Invalid read syntax"; then
    read_err=$((read_err + 1))
    fail=$((fail + 1))
    printf "%-36s %-10s %s\n" "$base" "READ_ERR" "$last"
    continue
  fi

  if [ "$rc" -eq 0 ] && printf "%s" "$out" | grep -q "0 unexpected"; then
    ran_n=$(printf "%s" "$last" | sed -n 's/.*Ran \([0-9]*\) tests.*/\1/p')
    exp_n=$(printf "%s" "$last" | sed -n 's/.*, \([0-9]*\) results as expected.*/\1/p')
    skp_n=$(printf "%s" "$last" | sed -n 's/.*, \([0-9]*\) skipped.*/\1/p')
    ran_n=${ran_n:-0}; exp_n=${exp_n:-0}; skp_n=${skp_n:-0}
    tests_passed=$((tests_passed + exp_n))
    tests_skipped=$((tests_skipped + skp_n))
    if [ "$exp_n" -gt 0 ]; then
      pass=$((pass + 1))
      printf "%-36s %-10s %s\n" "$base" "PASS" "$last"
    else
      skip_only=$((skip_only + 1))
      printf "%-36s %-10s %s\n" "$base" "SKIP_ONLY" "$last"
    fi
  else
    fail=$((fail + 1))
    exp_n=$(printf "%s" "$last" | sed -n 's/.*, \([0-9]*\) results as expected.*/\1/p')
    unx_n=$(printf "%s" "$last" | sed -n 's/.*, \([0-9]*\) unexpected.*/\1/p')
    skp_n=$(printf "%s" "$last" | sed -n 's/.*, \([0-9]*\) skipped.*/\1/p')
    tests_passed=$((tests_passed + ${exp_n:-0}))
    tests_unexpected=$((tests_unexpected + ${unx_n:-0}))
    tests_skipped=$((tests_skipped + ${skp_n:-0}))
    printf "%-36s %-10s %s\n" "$base" "FAIL($rc)" "$last"
  fi
done

echo ""
echo "=== Summary: emacs/test/src/*-tests.el ==="
echo "Files PASS (live tests > 0): $pass / $total ($(( pass * 100 / total ))%)"
echo "Files SKIP_ONLY:             $skip_only / $total"
echo "Files FAIL:                  $fail / $total (read_syntax=$read_err, timeout=$timeout_cnt)"
echo "Individual ERT results:      expected=$tests_passed unexpected=$tests_unexpected skipped=$tests_skipped"

echo ""
echo "=== Real emacs/lisp/subr.el Load Check ==="
subr_out=$(ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 nice -n 19 timeout "$TIMEOUT_S" \
  "$BIN" -Q --batch -L emacs/lisp -L emacs/lisp/emacs-lisp -l emacs/lisp/subr.el 2>&1)
subr_rc=$?
echo "subr.el rc=$subr_rc: $(printf "%s\n" "$subr_out" | tail -n 1)"

if [ -f /home/veschin/.config/emacs/early-init.el ]; then
  echo ""
  echo "=== Real Unmodified Doom Emacs Check (READ-ONLY) ==="
  doom_out=$(ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 nice -n 19 timeout "$TIMEOUT_S" \
    "$BIN" --batch --eval '(setq user-emacs-directory "/home/veschin/.config/emacs/")' \
    -l /home/veschin/.config/emacs/early-init.el 2>&1)
  doom_rc=$?
  echo "Doom early-init.el rc=$doom_rc: $(printf "%s\n" "$doom_out" | tail -n 1)"
fi
