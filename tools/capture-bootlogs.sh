#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Read-only bootloop diagnostic collector for RE5C86L1 (RMX3869 / RMX3870).
# Never flashes, wipes, reboots, or modifies slots/partitions.
set -u

serial="${1:-}"
adb_args=()
if [[ -n "$serial" ]]; then
    adb_args=(-s "$serial")
fi

out="re5c86l1-logs-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$out/pstore"

command -v adb >/dev/null 2>&1 || { echo "adb not found in PATH" >&2; exit 2; }
adb "${adb_args[@]}" get-state >/dev/null 2>&1 || {
    echo "No adb device detected (boot into working Android or recovery first)." >&2
    exit 2
}

echo "Collecting read-only diagnostics into $out ..."
adb "${adb_args[@]}" shell getprop >"$out/getprop.txt" 2>"$out/getprop.err" || true
grep -iE "ro\.product\.|ro\.boot\.|ro\.build\.|ro\.vendor\.build\.|ro\.oplus\.|ro\.virtual_ab\.|crashrecovery|rescue|apexd|bootanim|init\.svc\.vendor\.boot|init\.svc\.keymint|init\.svc\.gatekeeper|init\.svc\.mobicore|init\.svc\.vold|init\.svc\.surfaceflinger" \
    "$out/getprop.txt" >"$out/getprop-summary.txt" 2>/dev/null || true

adb "${adb_args[@]}" shell "ls -la /sys/fs/pstore 2>/dev/null" >"$out/pstore-list.txt" 2>&1 || true
for f in $(adb "${adb_args[@]}" shell "ls /sys/fs/pstore 2>/dev/null" 2>/dev/null | tr -d '\r'); do
    [[ -n "$f" ]] || continue
    case "$f" in
        */*|..|.) continue ;;
    esac
    adb "${adb_args[@]}" shell "cat /sys/fs/pstore/$f 2>/dev/null" >"$out/pstore/$f" 2>/dev/null || true
done

adb "${adb_args[@]}" shell "snapshotctl dump 2>/dev/null" >"$out/snapshotctl.txt" 2>&1 || true
adb "${adb_args[@]}" shell "lpdump 2>/dev/null" >"$out/lpdump.txt" 2>&1 || true
adb "${adb_args[@]}" shell "cat /proc/cmdline 2>/dev/null" >"$out/proc_cmdline.txt" 2>&1 || true
adb "${adb_args[@]}" shell "dmesg 2>/dev/null" >"$out/dmesg.txt" 2>&1 || true
adb "${adb_args[@]}" shell "test -r /tmp/recovery.log && cat /tmp/recovery.log" >"$out/recovery.log" 2>&1 || true
adb "${adb_args[@]}" shell "logcat -d -t 500 2>/dev/null" >"$out/logcat-tail.txt" 2>&1 || true

echo "Saved read-only diagnostics in $out/"
ls -lh "$out" "$out/pstore" 2>/dev/null || true
