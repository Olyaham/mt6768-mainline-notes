#!/bin/bash
# Pick which OS the next boot goes to, from the phone that is currently running.
#   PMOS_PASS=... ./reboot-to.sh pmos      -> write BCB "boot-recovery", lk loads
#                                             the recovery partition (pmOS/Debian)
#   PMOS_PASS=... ./reboot-to.sh lineage   -> clear the BCB, lk loads `boot`
#   add --now to reboot immediately
#
# BCB = bootloader control block, at the start of the `misc` partition:
#   struct bootloader_message { char command[32]; char status[32]; char recovery[768]; ... }
# MediaTek lk reads command[] to decide between boot and recovery.
#
# CAUTION: while bringing up a new payload in `recovery`, do NOT use this to
# pin the BCB to boot-recovery. A hang then re-enters the broken payload on
# every reset and you lose every fallback at once. Use the one-shot
# `fastboot reboot recovery` instead (see uboot-cycle.sh).
set -euo pipefail

HOST="${PMOS_HOST:-172.16.42.1}"
USER_="${PMOS_USER:-user}"
PASS="${PMOS_PASS:?set PMOS_PASS to the device password, e.g. PMOS_PASS=xxxx $0 ...}"
MISC=/dev/disk/by-partlabel/misc

red(){ printf '\033[31m%s\033[0m\n' "$*"; }
grn(){ printf '\033[32m%s\033[0m\n' "$*"; }

TARGET="${1:?usage: $0 pmos|lineage [--now]}"
case "$TARGET" in
  pmos)    CMD="boot-recovery" ;;
  lineage) CMD="" ;;
  *)       red "expected 'pmos' or 'lineage'"; exit 1 ;;
esac

SSH="sshpass -p $PASS ssh -o ConnectTimeout=10 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null $USER_@$HOST"

grn ">>> current BCB:"
$SSH "echo $PASS | sudo -S dd if=$MISC bs=32 count=1 2>/dev/null" | tr -d '\0' | sed 's/^/    /'

grn ">>> setting command[] = '${CMD:-<empty>}'"
$SSH "echo $PASS | sudo -S sh -c '
    printf \"%-32s\" \"$CMD\" | tr \" \" \"\\0\" | dd of=$MISC bs=32 count=1 conv=notrunc 2>/dev/null
    sync
'"

grn ">>> BCB after the write:"
$SSH "echo $PASS | sudo -S dd if=$MISC bs=32 count=1 2>/dev/null" | tr -d '\0' | sed 's/^/    /'

if [ "${2:-}" = "--now" ]; then
  grn ">>> rebooting..."
  # busybox `reboot` here powers the phone off; sysrq 'b' actually resets.
  $SSH "echo $PASS | sudo -S sh -c 'sync; echo 1 > /proc/sys/kernel/sysrq; echo b > /proc/sysrq-trigger'" || true
fi

# ---------------------------------------------------------------------------
# Once the BCB is empty the phone boots LineageOS, and this script no longer
# applies (it needs pmOS running to SSH into). To get back from LineageOS:
#
#   adb root
#   adb shell 'printf "%-32s" boot-recovery | tr " " "\0" \
#       | dd of=/dev/block/by-name/misc conv=notrunc'
#   adb reboot
#
# Or simply: adb reboot recovery
# ---------------------------------------------------------------------------
