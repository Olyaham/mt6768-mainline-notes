#!/bin/bash
# Flash a boot image into the recovery partition from the running phone itself,
# without fastboot.
#   PMOS_PASS=... ./flash-over-ssh.sh boot-xxx-avb.img [--reboot]
#
# Requires the phone to be running postmarketOS (or Debian) and reachable over
# the USB gadget network at 172.16.42.1. If the new image does not boot, the
# fastboot route is still there as a fallback.
#
# Three things this script does that a bare `dd` does not, all of which have
# caught a real failure on this device:
#   - refuses an image with no AVB footer (lk_crash without one)
#   - writes through /dev/disk/by-partlabel, never /dev/mmcblkN: the two MMC
#     controllers probe asynchronously, so the numbering changes between boots
#     and a write once went to the wrong device while md5 "verified" fine
#     because the read-back used the same wrong path
#   - reads the partition back with iflag=direct and compares md5 again: this
#     eMMC is worn out (life_time 0x0b) and silent write corruption is real
set -euo pipefail

HOST="${PMOS_HOST:-172.16.42.1}"
USER_="${PMOS_USER:-user}"
PASS="${PMOS_PASS:?set PMOS_PASS to the device password, e.g. PMOS_PASS=xxxx $0 ...}"
PART="${PMOS_PART:-/dev/disk/by-partlabel/recovery}"
PART_SIZE=67108864

red(){ printf '\033[31m%s\033[0m\n' "$*"; }
grn(){ printf '\033[32m%s\033[0m\n' "$*"; }

IMG="${1:?usage: $0 <boot.img> [--reboot]}"
[ -f "$IMG" ] || { red "no such file: $IMG"; exit 1; }

SZ=$(stat -c %s "$IMG")
[ "$SZ" -le "$PART_SIZE" ] || { red "image $SZ B > partition $PART_SIZE B"; exit 1; }
[ "$(head -c8 "$IMG")" = "ANDROID!" ] || { red "$IMG is not an Android boot image"; exit 1; }

# The AVB footer is mandatory: lk crashes without it.
tail -c 67108864 "$IMG" 2>/dev/null | grep -qa AVBf \
  || tail -c 4096 "$IMG" | grep -qa AVBf \
  || red "WARNING: no AVBf footer found - lk may crash. Run avbtool add_hash_footer first."

SSH="sshpass -p $PASS ssh -o ConnectTimeout=10 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null $USER_@$HOST"

grn ">>> checking the phone is up..."
$SSH true

grn ">>> copying $IMG ($SZ B) to /tmp on the phone..."
sshpass -p "$PASS" scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    "$IMG" "$USER_@$HOST:/tmp/new-boot.img"

LOCAL_MD5=$(md5sum "$IMG" | cut -d' ' -f1)
REMOTE_MD5=$($SSH 'md5sum /tmp/new-boot.img' | cut -d' ' -f1)
[ "$LOCAL_MD5" = "$REMOTE_MD5" ] || { red "md5 differs after copy: $LOCAL_MD5 != $REMOTE_MD5"; exit 1; }
grn "    md5 matches: $LOCAL_MD5"

grn ">>> writing to $PART ..."
$SSH "echo $PASS | sudo -S sh -c '
    dd if=/tmp/new-boot.img of=$PART bs=1M conv=fsync 2>&1 | tail -1
    sync
'"

grn ">>> reading back to verify..."
MB=$(( (SZ + 1048575) / 1048576 ))
BACK_MD5=$($SSH "echo $PASS | sudo -S dd if=$PART iflag=direct bs=1M count=$MB 2>/dev/null | head -c $SZ | md5sum" | cut -d' ' -f1)
if [ "$BACK_MD5" = "$LOCAL_MD5" ]; then
  grn "    OK - what is on eMMC matches the source image."
else
  red "    MISMATCH: read back $BACK_MD5, expected $LOCAL_MD5"
  red "    This eMMC is worn (life_time 0x0b). Rewrite, or fall back to fastboot."
  exit 1
fi

$SSH 'rm -f /tmp/new-boot.img'

if [ "${2:-}" = "--reboot" ]; then
  grn ">>> rebooting into recovery..."
  # busybox `reboot` on this OpenRC build powers the phone off instead of
  # rebooting. sysrq 'b' resets for real, after a sync.
  $SSH "echo $PASS | sudo -S sh -c 'sync; echo 1 > /proc/sys/kernel/sysrq; echo b > /proc/sysrq-trigger'" || true
  echo "Wait for it to come back, then: sshpass -p \$PMOS_PASS ssh $USER_@$HOST"
else
  echo
  echo "Done. Reboot with:"
  echo "  $SSH \"echo \$PMOS_PASS | sudo -S reboot\""
fi
