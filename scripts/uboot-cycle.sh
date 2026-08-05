#!/bin/bash
# Mot vong thu U-Boot tron ven, khong can cham vao may.
#   build -> dong goi -> nap vao recovery -> chay mot lan -> doc log
#
# Khong dung BCB: `fastboot reboot recovery` la lenh mot lan, LK nghe thang.
# U-Boot treo thi watchdog reset, BCB van rong nen may ve LineageOS, va log
# nam lai trong vung console cua ramoops.
set -e
D=~/Projects/redmi9
U=$D/mt6768-uboot
P=$D/pmos
cd "$U"
make CROSS_COMPILE=aarch64-linux-gnu- -j"$(nproc)" > /tmp/ub-build.log 2>&1 || {
    echo "BUILD HONG:"; grep -iE "error:|undefined ref" /tmp/ub-build.log | head -8; exit 1; }
echo "build OK  $(stat -c%s u-boot.bin) B"

cd "$P"
rm -f boot-uboot.img
python3 pack-uboot-boot.py boot-devmem.img "$U/u-boot.bin" boot-uboot.img > /dev/null
python3 avbtool.py add_hash_footer --image boot-uboot.img \
    --partition_name recovery --partition_size 67108864 --algorithm NONE > /dev/null

# Xoa ban ghi pstore cu truoc khi chay, neu khong de doc nham log cua lan truoc
# va ket luan sai (da dinh mot lan).
adb root > /dev/null 2>&1 || true
sleep 2
adb shell 'rm -f /sys/fs/pstore/console-ramoops' > /dev/null 2>&1 || true

adb reboot bootloader > /dev/null 2>&1 || true
for _ in $(seq 1 20); do fastboot devices 2>/dev/null | grep -q 81d4ca960401 && break; sleep 2; done
fastboot flash recovery boot-uboot.img > /dev/null 2>&1
fastboot reboot recovery > /dev/null 2>&1
echo "da chay U-Boot, cho may ve LineageOS..."

for _ in $(seq 1 40); do
    [ "$(adb devices 2>/dev/null | grep 81d4ca960401 | awk '{print $2}')" = "device" ] && break
    sleep 4
done
adb root > /dev/null 2>&1; sleep 3; adb wait-for-device
echo "=== LOG U-BOOT ==="
adb shell 'sed -n "1,200p" /sys/fs/pstore/console-ramoops' 2>/dev/null \
    | grep -avE "^\[ *[0-9]+\.[0-9]+\]" | head -40
