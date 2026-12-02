# MT6768 / MT6769T mainline — Xiaomi Redmi 9 (`lancelot`)

**Debian 13 (trixie) on mainline Linux 6.18, with Phosh, a working display,
touchscreen and GPU — booted through a U-Boot port that runs as a second stage
under MediaTek lk.** No vendor 4.14 kernel is involved anywhere in that path.

```
Linux lancelot 6.18.0 aarch64 GNU/Linux
PRETTY_NAME="Debian GNU/Linux 13 (trixie)"
root: PARTUUID=1ace1007-02  (microSD)
touch: novatek-nvt-ts-spi on spi0.0 -> event1
MemTotal: 2647064 kB
```

This repository is the reference material for that: the **U-Boot port**
([`uboot-patches/`](uboot-patches/)), the **kernel patches**
([`kernel-patches/`](kernel-patches/)), the **tooling**
([`scripts/`](scripts/)), the detailed **engineering write-ups**
([`docs/`](docs/), in Vietnamese), and — below — the research log of how it got
there, including the parts that were wrong.

Companion repository:
[redmi9-lancelot-postmarketos](https://github.com/hataketsu/redmi9-lancelot-postmarketos),
which documents postmarketOS on the **downstream 4.14** kernel.

## The device

| | |
|---|---|
| Phone | Xiaomi Redmi 9, codename **`lancelot`**, non-A/B, bootloader unlocked |
| SoC | **MT6769T** (Helio G80), an **MT6768**-family part. Code, defconfigs and the SoC dtsi all say `mt6768`; the board DTS files say `mt6769t` |
| RAM | 3 GiB (`0x40000000`–`0x100000000`) |
| PMIC | MT6358 (HWCID `0x5820`) |
| GPU | Mali-G52 MC2 r1p0 @ `0x13040000` |
| Panel | 1080×2340 DSI (Tianma or Huaxing variant) |
| Touch | Novatek NT36672A on SPI |
| Charger | SMB1351 on i2c7 @0x55 |
| WiFi/BT/GPS/FM | MediaTek CONNAC gen1 "connsys", integrated in the SoC |
| Storage | eMMC is **worn out** (`life_time 0x0b 0x0b` = past its rated life). Everything runs from microSD; eMMC only keeps the small read-mostly `boot`/`recovery` partitions |

## What works, and what does not

| Area | Status | Detail |
|---|---|---|
| Bootloader | **works** | lk → U-Boot 2026.01-rc2 (`mt6768_defconfig`) → `booti` |
| Display | **works** | `mediatek-drm`, DSI, `card0-DSI-1` 1080×2340. Needs `clk_ignore_unused pd_ignore_unused` |
| Touch | **works** | `novatek-nvt-ts-spi`, `novatek,nt36672a-ts`, spi0.0 → `event1`. Needs the vendor blob installed as `/lib/firmware/ts.bin` |
| RAM | **works** | full 3 GiB declared, `MemTotal 2647064 kB` (was 874832 kB), all 12 firmware carveouts protected, 10 min stress clean, root `rw` |
| GPU | **works, with caveats** | panfrost, binds via `mediatek,mt8186-mali`. Two 6.19 commits backported: `DATA_INVALID_FAULT` 621 → **0**, total faults −6.3×. Bursty failures remain under memory pressure |
| Networking | **works** | SSH over USB ECM at `172.16.42.1`, serial console over USB ACM |
| Battery | **partial** | capacity / voltage / technology / charge_full_design via IIO + an OCV table. `status` is always `Discharging` |
| PMIC IRQ | **root cause found, workaround unproven** | EINT 144 polarity controls the storm: level-high ~28.6k IRQ/s, level-low measured 0. A level-low DT candidate booted with IRQ 172 = 0 but then reset repeatedly; cause unknown, candidate rolled back |
| WiFi (built-in) | **works, non-mainline** | gen4m forward-port (5 modules built from the ported sources) plus stock firmware loaded from `/run`: scan, WPA2 association, DHCP, gateway ping and SSH verified. Not upstream and not persistent across reboot |
| WiFi (workaround) | not needed | The USB-dongle route remains untested; the built-in path works at runtime |
| Charging | **not done** | no mainline SMB1351 driver exists |
| Bluetooth | **untested** | CONNSYS/WMT initializes as part of the Wi-Fi bring-up (`btif.ko` and `wmt_drv.ko` load), but no BT stack, HCI transport or pairing test was run |
| Camera, audio, modem | **not done** | no drivers / not attempted |

## Quick start

```sh
# 1. U-Boot
git clone https://github.com/mt6768-mainline/u-boot && cd u-boot
git checkout 0f587c97b74dbc161769a82b63249948eb15e143
git am ../uboot-patches/00*.patch
make mt6768_defconfig
make CROSS_COMPILE=aarch64-linux-gnu- -j"$(nproc)"

# 2. Kernel
git clone -b 6.18 https://github.com/mt6768-mainline/linux && cd linux
git am ../kernel-patches/battery/*.patch ../kernel-patches/pmic-irq/*.patch
# panfrost: cherry-pick 3d7c626716aa and 4da352cf8fb1, see kernel-patches/README.md
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- Image dtbs modules

# 3. Pack U-Boot + kernel + dtb into one Android boot image
python3 scripts/pack-uboot-payload.py <known-good-boot.img> u-boot.bin \
        Image mt6769t-xiaomi-lancelot-tianma-ktd.dtb boot-new.img
python3 avbtool.py add_hash_footer --image boot-new.img \
        --partition_name recovery --partition_size 67108864 --algorithm NONE
python3 scripts/check-uboot-in-img.py boot-new.img u-boot.bin   # always

# 4. Flash to recovery and boot it once (self-recovering, see the traps below)
fastboot flash recovery boot-new.img && fastboot reboot recovery
```

`<known-good-boot.img>` is the stock boot image already on your device — pull it
with `dd if=/dev/block/by-name/boot` from a rooted Android, or take it from the
LineageOS zip for `lancelot`. No prebuilt binaries are published here: the
`avbtool.py` is Google's from AOSP `external/avb`, and the vendor firmware blobs
(`nvt_tm_fw.bin`, `WIFI_RAM_CODE_soc1_0_1a_1.bin`, …) have to be extracted from
your own ROM — [`docs/`](docs/) explains how.

---

# The traps

Every one of these cost real time or real data. They are listed first on purpose.

### 1. lk gunzips the kernel slot

Compare the first bytes of a boot image that works: `code0 = 0x00088b1f`, i.e.
`1f 8b 08 00`, **gzip magic**. A raw ARM64 `Image` (`ARM\x64` at offset 56) makes
lk's decompressor fault before a single instruction of yours executes, and the
phone comes back with `androidboot.bootreason=lk_crash`.

**Gzip the payload.** This also refutes an earlier conclusion in this repo — lk
loads a mainline DTB perfectly well; the crash was never about the DTB.

### 2. `ramdisk_size = 0` is rejected, and the AVB footer is mandatory

Both produce the same silent `lk_crash`. Keep the template image's ramdisk, and
always run `avbtool add_hash_footer` afterwards, with `--partition_name` matching
the partition you actually flash.

### 3. Put the kernel in the *ramdisk* slot

U-Boot on this phone cannot open the SD slot (`Bad device specification mmc 1` —
the `&mmc1` node in U-Boot's DTS has no pinctrl). But lk already loads the boot
image's ramdisk into RAM before jumping to the "kernel". So put the real Image
there and `booti` straight at it: **no storage driver needed at all.**

Layout: `[0] Image`, `[0x2400000] dtb`, ramdisk slot at `0x47c80000` →
`bootcmd: cp.b 0x4a080000 0x60000000 0x10000; booti 0x47c80000 - 0x60000000`.

The `cp.b` is not optional: `booti` relocates the Image to `0x47e00000`, which
swallows the dtb, and you get `ERROR: Did not find a cmdline Flattened Device
Tree`. Copy the dtb out of the way first.

### 4. Declaring 3 GiB without the firmware carveouts destroys data

**This corrupted the SD card twice.** EXT4 reported `bad extent address block`,
binaries read back as garbage (`SIGILL`, `Exec format error`) while the bytes on
disk were fine, and the card needed `e2fsck` twice and a rebuild.

Knowing the *total* RAM size is **not enough** to declare memory. You also need
the list of holes that firmware occupies inside it. The mainline DTS reserves
only **6** regions, all below `0x80000000`. lk reserves **18**, of which 7 are
above `0x80000000` — including `mblock-16-ccci` at `0xae000000 + 0x10000000`,
**256 MiB of memory shared with the modem**. That is what ate the filesystem.

Downstream DTS is useless here: every downstream `reserved-memory` node is
dynamic (`size` + `alloc-ranges`, no fixed `reg`). The fixed addresses exist only
in lk's own FDT.

The fix in this port: enable `CONFIG_SAVE_PREV_BL_FDT_ADDR=y`, read the FDT lk
leaves at **`0x4bc80000`** (`x0` on entry), and copy both the real memory range
and the real reserved-memory list into Linux's dtb. Nothing is transcribed by
hand. The 18 regions lk reports:

| Range | Node | Size |
|---|---|---|
| `4ce00000..4ce60000` | `mblock-4-atf-reserved` | 384 KiB |
| `4d000000..4d010000` | `mblock-8-ram_console` | 64 KiB |
| `4d010000..4d0f0000` | `mblock-9-pstore` | 896 KiB |
| `4d0f0000..4d100000` | `mblock-10-minirdump` | 64 KiB |
| `70000000..74200000` | `mblock-7-tee-reserved` | 66 MiB |
| `77ff0000..78000000` | `mblock-13-SPM-reserved` | 64 KiB |
| `78000000..79000000` | `mblock-17-md_smem_ncache` | 16 MiB |
| `7c000000..7cc00000` | `mblock-18-ccci` | 12 MiB |
| `7dcb0000..7ff00000` | `mblock-11-framebuffer` | 34.3 MiB |
| `7ff00000..7ffc0000` | `mblock-6-SSPM-reserved` | 768 KiB |
| `7ffc0000..80000000` | `mblock-3-log_store` | 256 KiB |
| `9f900000..9ff00000` | `mblock-14-SCP-reserved` | 6 MiB |
| `9ffef000..9ffff000` | `mblock-15-ccci_tag_mem` | 64 KiB |
| `9ffff000..a0000000` | `mblock-1-dramc-rk0` | 4 KiB |
| **`ae000000..be000000`** | **`mblock-16-ccci`** | **256 MiB — shared with the modem** |
| `bfe00000..bfe40000` | `mblock-5-atf-log-reserved` | 256 KiB |
| `bff80000..c0000000` | `mblock-12-atf-ramdump-memory` | 512 KiB |
| `fffff000..100000000` | `mblock-2-dramc-rk1` | 4 KiB |

Four further sub-traps inside that work, each of which had to be hit first:

- **`fdt_fixup_memory()` is an empty stub** when `CONFIG_ARCH_FIXUP_FDT_MEMORY`
  is off — `include/fdt_support.h` gives it an inline `return 0;`. It *succeeds
  without doing anything*, so checking the return value cannot catch it. Write
  the `reg` property yourself, then **read it back out of the blob** as proof.

- **`no-map` is silently rejected on overlap, and that costs you everything.**
  In `drivers/of/of_reserved_mem.c` on 6.18:

  ```c
  if (nomap) {
          if (memblock_overlaps_region(&memblock.memory, base, size) &&
              memblock_is_region_reserved(base, size))
                  return -EBUSY;          /* protection lost, no message */
          return memblock_mark_nomap(base, size);
  }
  return memblock_reserve(base, size);    /* cannot fail this way */
  ```

  A `no-map` region overlapping something already reserved is refused outright
  — the *worst* possible outcome, and it says nothing. Dropping `no-map` and
  relying on plain `memblock_reserve()` takes the count from partial to
  **12 of 12 protected**. The regions that genuinely need `no-map`
  (`tee@70000000`, `atf@4ce00000`, framebuffer, ram_console, pstore, minirdump)
  come from the mainline DTS, are in the skipped set, and keep theirs.
  Everything is additionally written into the FDT `/memreserve/` block as an
  independent second layer.

- **Copy the carveouts in `board_late_init()`, not in `ft_board_setup()`.**
  `image_setup_linux()` runs in this order:

  ```c
  boot_fdt_add_mem_rsv_regions(*of_flat_tree);   /* feed LMB */
  boot_relocate_fdt(of_flat_tree, &of_size);     /* pick where the dtb goes */
  image_setup_libfdt(...) -> ft_board_setup()    /* too late */
  ```

  By the time `ft_board_setup()` runs, U-Boot has *already chosen* where to put
  the dtb — and it chose the middle of `mblock-18-ccci`
  (`0x7c000000 + 0xc00000`), the memory shared with the modem. Patching the
  payload dtb early (still at `0x4a080000`, before bootcmd's `cp.b`) means LMB
  knows the holes before it places anything, for the dtb *and* the initrd.
  `ft_board_setup()` still runs and is now idempotent — `add=0 skip=18
  memrsv=0/12` is the correct result there, not a failure.

- **`fdt_open_into()` does not allocate anything.** It only rewrites the
  `totalsize` field. After `boot_relocate_fdt()` libfdt already knows it has
  `CONFIG_SYS_FDT_PAD` (12 KiB) of headroom, so asking for more is a claim with
  nothing behind it and every later write runs past the end of the LMB region.
  This overran the buffer by 10752 bytes and *worked anyway*, purely because the
  memory next door happened to be free. Growth now goes through a helper that
  never exceeds a real, caller-supplied limit: the 64 KiB `cp.b` window on the
  early path, and zero on the `booti` path.

Keep `bootargs` at `ro` while testing a new memory tier, so that a bad map cannot
destroy the card. Promote to `rw` only after a tier passes: correct `MemTotal`,
10 minutes under load, zero `EXT4-fs error`.

Measured on the device once all four were right:

```
MemTotal            2647064 kB          (was 874832 kB)
memory reg          40000000 + c0000000 = 3 GiB exactly
u-boot,lk-memory    40000000+c0000000   (read from lk's FDT at 0x4bc80000)
lk-resv-copy-early  rc=0 add=12 skip=6  memrsv=12/12
lk-resv-copy        rc=0 add=0  skip=18 memrsv=0/12   (idempotent, correct)
/proc/iomem         7c000000-7cbfffff : reserved      (ccci-18 protected)
dmesg               0 x "Reserved memory ... failed"
root                rw
```

Ten-minute stress: 2048 MB allocated and pattern-checked over four passes → 0
mismatched blocks; 1.2 GB written, cache dropped, re-read → 0 differing files;
8 CPU threads for 6 minutes at load 8.44 → passed; 0 EXT4 errors, 0 oops, 0
failed services.

### 4b. U-Boot's RAM console and Linux's ramoops are the same buffer

`serial_memlog` writes to `0x4d05f000`, which is exactly the console zone Linux's
ramoops uses. That is the whole point — it is how U-Boot's log becomes readable —
but it means **every U-Boot boot overwrites Linux's console record**.
`/sys/fs/pstore` will be empty even though the driver is perfectly healthy
(`4d05f000.ramoops` bound, `CONFIG_PSTORE_CONSOLE=y`). If you want both, give
them separate regions.

### 5. `/dev/mmcblkN` numbering changes between boots

Two MMC controllers probe asynchronously, so `boot` is sometimes `mmcblk0p33`
and sometimes `mmcblk1p33`; the rootfs is `mmcblk1p2` or `mmcblk2p2`. A flash
once went to the wrong device and the md5 "verified" because the read-back used
the same wrong path.

- Flash through **`/dev/disk/by-partlabel/…`**, never `/dev/mmcblkN`.
- Verify md5 **before and after** the write, and read back with **`iflag=direct`**
  so you are not just re-reading the page cache. This eMMC is past its rated
  life; silent write corruption is real.
- In `bootargs`, use `root=PARTUUID=…` rather than a device node. For an MBR
  card you must first set a real disk signature (here `0x1ace1007`) — with the
  default all-zero signature, util-linux reports no PARTUUID at all.

### 6. A module tarball rooted at `lib/` destroys a Debian system

Debian has `/lib -> usr/lib`. Untarring an archive whose paths start with `lib/`
replaces that **symlink with a real directory**, and every binary on the system
stops resolving its interpreter (`required file not found`). The machine is gone.

Root module tarballs at `usr/lib/modules/<version>` and verify before extracting:

```sh
tar -tzf modules.tar.gz | grep -vcE '^usr/lib/'   # must print 0
```

### 7. Never pin the BCB to `boot-recovery` while testing

Flashing an experimental U-Boot over `recovery` — where the only SSH-capable OS
lived — *and* writing BCB `boot-recovery` lost both fallbacks in one action: the
BCB does not self-clear, so every watchdog reset re-entered the broken payload.
Recovery required `mtkclient` over BROM.

The safe cycle never writes the BCB:

```
BCB empty  ->  default boot target is `boot` = LineageOS
adb reboot bootloader
fastboot flash recovery boot-uboot.img
fastboot reboot recovery        # one-shot; lk obeys directly, BCB untouched
# hang -> watchdog reset -> BCB still empty -> LineageOS is back in ~50 s
adb shell cat /sys/fs/pstore/console-ramoops
```

That is [`scripts/uboot-cycle.sh`](scripts/uboot-cycle.sh). It self-recovers with
no physical access.

### 8. `fastboot boot` is broken on this device

It crashes with **any** image, including the known-good LineageOS `boot.img`.
Dozens of comparative experiments were run through it and every one of them was
invalid. **Always run a positive control first.** The only valid test path is:
flash to `recovery`, then `adb reboot recovery` / `fastboot reboot recovery`.

### 9. Smaller ones, still expensive

- **"The USB gadget came up" does not prove userspace is running.** The RNDIS/ECM
  gadget lives in the kernel via configfs and answers ICMP with zero userspace
  processes alive. Discriminators that do work: `Connection refused` on port 22,
  an empty `/var/log/journal`, no file written to the rootfs since build.
- **Enabling a CONFIG can wake up dead code.** Turning on
  `CONFIG_SAVE_PREV_BL_FDT_ADDR` revived a long-dead `fdt_copy_resv_mem_node()`
  call, which copied all 18 lk regions with no overlap check and let
  `mblock-9-pstore` swallow `ramoops@4d05f000` — killing the only log channel at
  exactly the moment it was needed. Delete dead code instead of leaving it there.
- **`ft_board_setup()` returning nonzero bricks the boot.**
  `image_setup_libfdt()` treats any nonzero as fatal. An `-EINVAL` on "no lk dtb"
  meant that merely enabling `CONFIG_OF_BOARD_SETUP` stopped the phone booting.
- **`System.map` proves nothing** about whether a function is *called*; it is
  defined unconditionally. Disassemble the call site.
- **`grep -q "CONFIG_X"` also matches `# CONFIG_X is not set`.** Anchor it:
  `grep -q '^CONFIG_X=y'`.
- **`scripts/config` uppercases symbol names** (`tr a-z A-Z`), so
  `--module MT76x0U` silently becomes the nonexistent `MT76X0U` and
  `olddefconfig` drops it. Use `-k` / `--keep-case`.
- **Do not put `role-switch-default-mode = "host"` in the DTS.** The USB-C port
  is the *only* control channel — ECM for SSH and ACM for the serial console.
  Switching it to host kills both. Switch at runtime, with a self-restoring
  timer.
- **Do not read `bat_temp` as a temperature.** The mainline MT6358 driver returns
  raw NTC millivolts.
- **Check the build succeeded before flashing.** A binary from an already-broken
  build was flashed once and a conclusion was nearly drawn from it.

---

# Layout

```
uboot-patches/    the U-Boot port, as a git-am-able patch series
kernel-patches/   battery, PMIC IRQ and panfrost patches for mainline 6.18,
                  plus the downstream gen4m Wi-Fi DMA patch
tests/            out-of-tree diagnostic modules (PMIC EINT read-only / polarity)
scripts/          the tooling every result in this repository was produced with
docs/             detailed engineering write-ups (Vietnamese *.vi.md, English reports)
dts/              lancelot device trees as built here
downstream/       configs from the working 4.14 vendor kernel (hardware inventory)
reference/        DTS from the abandoned mtk-mainline MT6768 fork
```

### `scripts/`

| Script | What it does |
|---|---|
| [`pack-uboot-boot.py`](scripts/pack-uboot-boot.py) | Swaps the kernel of a boot image known to boot, keeping every offset. Gzips the payload when the template's kernel is gzip, recomputes the header SHA1, keeps the ramdisk non-empty and the AVB footer. |
| [`pack-uboot-payload.py`](scripts/pack-uboot-payload.py) | Puts the mainline `Image` + dtb in the *ramdisk* slot so U-Boot can `booti` them with no storage driver at all. |
| [`check-uboot-in-img.py`](scripts/check-uboot-in-img.py) | Gunzips the kernel slot of a boot image and md5-compares it with the `u-boot.bin` on disk. Run it before every flash; a stale image once cost a whole debugging round. |
| [`read-uboot-log.py`](scripts/read-uboot-log.py) | Reads the RAM console back — via `/sys/fs/pstore/console-ramoops` (works) or `/dev/mem` (does not: reserved memory is not in `iomem`, so `devmem_is_allowed()` returns `EFAULT`). |
| [`uboot-cycle.sh`](scripts/uboot-cycle.sh) | The self-recovering test loop: build, pack, flash, one-shot boot, wait for the watchdog to return the phone to a known-good OS, print the log. Never writes the BCB. |
| [`flash-over-ssh.sh`](scripts/flash-over-ssh.sh) | Flash `recovery` from the phone itself, no fastboot. Checks the AVB footer, writes through `by-partlabel`, and re-reads with `iflag=direct` to verify. |
| [`reboot-to.sh`](scripts/reboot-to.sh) | Choose the next boot target by writing the BCB `command[]` field. |

The shell scripts take the device password from `$PMOS_PASS` and refuse to run
without it; nothing is hardcoded.

`avbtool.py` is **not** included — it is Google's, from AOSP
`external/avb/avbtool.py` (Apache-2.0). Fetch it from there.

### `docs/`

Long-form engineering write-ups, in Vietnamese. Each is the full record behind
one line of the status table above.

| File | Subject |
|---|---|
| [`RAM-3GB.vi.md`](docs/RAM-3GB.vi.md) | Going from 871 MB to the full 3 GiB, the two SD cards it cost, and the lk reserved-memory handover |
| [`GPU-PANFROST.vi.md`](docs/GPU-PANFROST.vi.md) | The panfrost infinite page-fault loop, the backport, and what is still wrong |
| [`PMIC-IRQ-STORM.vi.md`](docs/PMIC-IRQ-STORM.vi.md) | The MT6358 top-level IRQ offset bug, and why it is not the cause of the storm |
| [`PMIC-EINT-POLARITY.md`](docs/PMIC-EINT-POLARITY.md) | The A/B/A polarity measurement, the level-low boot candidate, and why it is not a proven fix |
| [`RESCUE-2026-12-02.md`](docs/RESCUE-2026-12-02.md) | Persistent BCB `boot-recovery`, the verified partition rollback, and the lessons |
| [`BATTERY-MAINLINE.vi.md`](docs/BATTERY-MAINLINE.vi.md) | Four AUXADC/power-supply bugs, and reading capacity from an OCV table |
| [`WIFI-MAINLINE.vi.md`](docs/WIFI-MAINLINE.vi.md) | Why mainline cannot drive connsys, and the USB-dongle route |
| [`WIFI-PORT-GEN4M.vi.md`](docs/WIFI-PORT-GEN4M.vi.md) | Forward-porting 454k lines of gen4m from 4.14 to 6.18 — builds clean and runs on the phone |
| [`WIFI-GEN4M-RUNTIME.md`](docs/WIFI-GEN4M-RUNTIME.md) | Hardware validation: five modules built from the ported sources, stock firmware, scan/association/DHCP/ping/SSH, and the non-persistent limits |

# License and credits

The U-Boot patches are **GPL-2.0+**, matching U-Boot, and are formatted as a
series on top of
[`mt6768-mainline/u-boot`](https://github.com/mt6768-mainline/u-boot) at
`0f587c97b74dbc161769a82b63249948eb15e143` — that fork is where the MT6768 SoC
support, the DTS and the MUSB glue come from. The `serial_memlog` buffer format
is Linux's `persistent_ram_buffer`.

The kernel patches are **GPL-2.0** and apply to
[`mt6768-mainline/linux`](https://github.com/mt6768-mainline/linux) branch
`6.18`, which is where the lancelot device trees live. The two panfrost commits
are Adrian Larumbe's (Collabora), cherry-picked from upstream, not reproduced
here.

`reference/` files are GPL-2.0 OR MIT, copyright their original authors.
`downstream/` configs derive from
[`LineageOS/android_kernel_xiaomi_mt6768`](https://github.com/LineageOS/android_kernel_xiaomi_mt6768)
(GPL-2.0). No Xiaomi source or firmware is redistributed here — only links and
extraction instructions.

Scripts and prose: MIT.

# The research log

What follows is the log, in the order it happened, including two conclusions
that later turned out to be wrong and are marked as retracted. It is kept
because the dead ends are most of the value.

## Starting point: no mainline support

Upstream `torvalds/linux` has device trees for these MediaTek SoCs:

```
mt2712e  mt6755  mt6779  mt6795  mt6797
mt7622  mt7981b  mt7986a  mt7986b  mt7988a
mt8167  mt8173  mt8183  mt8186  mt8188  mt8192  mt8195  mt8365  mt8370  mt8516
```

**MT6768 and MT6769 are not among them.** (`mt6357`/`mt6358`/`mt6359`/`mt6365`/`mt6380`
in that directory are PMICs, not SoCs — `mt6358` *is* the PMIC on this device and is
supported.)

There are **two** out-of-tree efforts, and picking the wrong one wastes a lot of time:

| | GitLab (dead) | GitHub (**active**) |
|---|---|---|
| Repo | gitlab.com/mtk-mainline/mt6768/linux | github.com/mt6768-mainline/linux |
| Kernel | 6.1-rc5 | **6.18** |
| Last activity | 2023-01-02 | **2026-02-11** (u-boot: 2026-05-30) |
| Device DTS | Volla Phone 22 only | **includes Redmi 9 (lancelot)** |
| MMC / display | absent | **present** |

The GitLab tree is abandoned and its Volla touchscreen driver does not even compile
(`omnivision_tcm_core.c: 'WAKEUP_GESTURE' undeclared`). **Use the GitHub org.**

---

## Gap analysis

### The dead GitLab fork (for contrast)

What [`reference/mt6768.dtsi`](reference/mt6768.dtsi) (552 lines) describes:

**Present**

- 8 CPU cores (Cortex-A55 / A75), GIC-v3, PSCI, arch timer
- Clocks: `topckgen`, `apmixedsys`, `infracfg`, `pericfg`, `clk26m`
- `pinctrl` (pio), `sysirq`, `watchdog`
- `i2c0`–`i2c8`, `spi0`–`spi5`, `uart0`/`uart1`
- `pwrap` (PMIC wrapper), `scp`, keypad
- `usb2` + `usb2phy` (MUSB, 4 ports)

**Absent — and each is required for a usable device**

| Missing | Consequence |
|---|---|
| `msdc` (MMC/SD host) | **cannot mount a rootfs from eMMC or SD** |
| DSI / display controller | no screen |
| Mali GPU | no acceleration |
| PMIC regulators (mt6358 nodes) | no rail control |
| Thermal zones | no throttling |
| WiFi / BT / modem | no connectivity |
| Touch, charger, fuel gauge | no input, no power management |

The `wip/emmc` branch name suggests MMC was being worked on when that project stopped.

### The active GitHub tree — much further along

`mt6768-mainline/linux` branch `6.18` already carries lancelot device trees:

```
mt6769t.dtsi                              matches this SoC exactly
mt6769t-xiaomi-common.dtsi
mt6769t-xiaomi-lancelot-tianma.dtsi       Tianma NT36672A panel
mt6769t-xiaomi-lancelot-tianma-ktd.dts    + Kinetic KTD3137 backlight
mt6769t-xiaomi-lancelot-tianma-ti.dts     + TI backlight
mt6769t-xiaomi-lancelot-huaxing-ktd.dts   Huaxing panel variant
mt6769t-xiaomi-lancelot-minimal-dtbo.dts
mt6769z-xiaomi-merlin.dts                 Redmi Note 9
```

Its `mt6768.dtsi` has **`mmc0`/`mmc1`**, a full display pipeline (`dsi0`, `mipi_tx0`,
`mmsys`, `ovl0`, `ovl_2l0`, `rdma0`, `wdma0`, `ccorr0`, `color0`, `dither0`, `gamma0`,
`aal0`), `gpu`/`mfg`, five thermal zones, `iommu`/`larb0-4`/`smi_common`, `scpsys`,
`dvfsrc`, `spm`, `pwm0/1`, `auxadc`, `efuse`, `imgsys`, `vdecsys`, `vencsys`.

That is a real port, not a UART-only bring-up.

`reference/mt6769z.dtsi` is a 13-line stub:

```c
#include "mt6768.dtsi"

/* TODO: address differences between MT6768 and MT6769Z!
 * - 100MHz faster max speed on small cluster
 * - update to LPDDR4x-1800 (from LPDDR3-1866)
 * - 1000 MHz GPU clock (up from 820 MHz)
 * - ...
 */
```

Note the target here is **MT6769T**, a third variant — neither the `mt6768.dtsi`
base nor the `mt6769z` stub matches it exactly.

---

## What the downstream kernel gives us

[`downstream/`](downstream/) holds material extracted from the working
`LineageOS/android_kernel_xiaomi_mt6768` (Linux 4.14.320) build:

- `lancelot_defconfig` — the vendor defconfig (447 lines)
- `config-pmos-4.14.txt` — the full expanded config actually used by the
  postmarketOS build that boots

These are useful as a **hardware inventory**: whatever the downstream kernel probes
successfully is a component that exists on the board and needs a mainline driver.
Confirmed working on downstream, with the relevant config symbol:

| Component | Downstream symbol / driver |
|---|---|
| Panel | `nt36672A_fhdp_dsi_vdo_tianma_j19_lcm_drv` (one of 4 LCM variants) |
| Touch | `CONFIG_TOUCHSCREEN_MTK_NT36672` (Novatek NT36672) |
| Charger | `CONFIG_SMB1351_USB_CHARGER`, i2c-7 @ 0x55 |
| USB-C | FUSB303, i2c-7 @ 0x21 |
| PMIC | MT6358 (`mt6358-regulator`, chip ID 0x5820) |
| SD host | `msdc1`, negotiates SDR104 |
| Fingerprint | `CONFIG_GOODIX_FINGERPRINT` |
| Audio | `mt6768-mt6358` ASoC card |
| NFC | NXP P61 |

Note that `lancelot_defconfig` lists **four** panel variants
(`nt36672A` tianma / `ft8719` huaxing / `nt36672A` dijing / `nt36672D` dijing) —
LK picks one at boot and passes `LCM_name=` on the cmdline. Any mainline panel
driver has to handle that, or at minimum hardcode the variant present.

---

## Build result and the remaining blocker

Linux 6.18 from the GitHub tree builds cleanly for this device:

```
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- mt6768_defconfig
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j16 Image.gz dtbs
-> arch/arm64/boot/Image.gz                                    12.8 MB
-> .../mt6769t-xiaomi-lancelot-tianma-ktd.dtb                  43470 B
```

Packing that into an Android boot image with lancelot's offsets and an AVB footer,
then flashing to `recovery`, gives:

```
ro.boot.bootreason = lk_crash
```

> **Retracted — this conclusion was wrong.** The cause of every `lk_crash` in this
> project is that **lk gunzips the kernel payload** before jumping to it; hand it
> anything that is not gzip and its decompressor dies. Evidence: the kernel of a boot
> image that does boot starts with `code0 = 0x00088b1f` (gzip magic), while the payloads
> tested below were raw ARM64 images. The DTB was never involved — lk boots a mainline
> DTB fine once the payload is compressed. See
> [lk gunzips the kernel](#the-one-that-explains-everything-lk-gunzips-the-kernel).
> The paragraph below is kept as the record of what was believed at the time.

~~**MediaTek's LK bootloader cannot consume a mainline DTB.**~~ LK does not merely load
the device tree — it *patches* it, injecting memory layout, serial number, `LCM_name`,
`lcd_bias_ic`, `tp_lockdown_info` and more (all visible in the downstream
`/proc/cmdline`). A mainline DTB has none of the nodes it expects, and LK crashes
before handing off. The downstream DTB is 109 KB; the mainline one is 43 KB.
(All true about what LK does to the DTB — but not why it crashed.)

This is why the project also maintains
[**mt6768-mainline/u-boot**](https://github.com/mt6768-mainline/u-boot)
(updated 2026-05-30) — a second-stage bootloader that LK *can* load, which then boots
mainline properly. The `-minimal-dtbo` device trees in the kernel tree exist for the
same reason.

### U-Boot is not buildable yet either

`mt6768-mainline/u-boot` (single squashed commit, 2026-05-30) has the Kconfig entry,
the mach code and a device tree, but **not the board support needed to configure it**:

```
arch/arm/mach-mediatek/Kconfig      TARGET_MT6768, XIAOMI_MERLIN     present
arch/arm/mach-mediatek/mt6768/      init.c, Makefile                 present
arch/arm/dts/mt6768-generic.dts     framebuffer, uart0               present
include/configs/mt6768.h            102 bytes                        present
configs/merlin.config               2-line fragment                  present

board/mediatek/mt6768/              MISSING   (Kconfig sets SYS_BOARD="mt6768")
configs/mt6768_defconfig            MISSING
```

```
$ make ARCH=arm CROSS_COMPILE=aarch64-linux-gnu- mt6768_defconfig
compilation terminated.
make: *** [Makefile:648: mt6768_defconfig] Error 2
```

The tree also only targets **merlin** (Redmi Note 9); there is no `XIAOMI_LANCELOT`
symbol. Its generic DTS hardcodes merlin's framebuffer at `0x7d9b0000`, whereas
lancelot's is at `0x7dcb0000` (both 1088×2340×4, stride 1088×4 — same layout, different
base).

### Filling those gaps — [`uboot-patches/`](uboot-patches/)

The missing pieces were written and U-Boot now **builds**. Four real defects in the
port had to be fixed along the way:

| Symptom | Cause | Fix |
|---|---|---|
| `undefined reference to clk_register` | `drivers/clk/mediatek-ccf` needs the common clock framework | `CONFIG_CLK_CCF=y` |
| `multiple definition of 'board_init'` | `mach-mediatek/mt6768/init.c` already defines it | board file must not |
| no ARM64 image magic in `u-boot.bin` | `LINUX_KERNEL_IMAGE_HEADER` is a promptless bool | `select` it from `TARGET_MT6768` |
| `u-boot.lds: undefined symbol CONFIG_LNX_KRNL_IMG_TEXT_OFFSET_BASE` | promptless `hex` with no default is dropped by kconfig | add `default 0x40000000 if TARGET_MT6768` |

Result:

```
$ od -A d -t x1 -j 56 -N 4 u-boot.bin
0000056 41 52 4d 64          <- "ARM64", valid Linux image header
u-boot.bin  525888 bytes,  text_offset 0x80000,  image_size 971312
```

Added: `board/mediatek/mt6768/`, `configs/mt6768_defconfig`, a `XIAOMI_LANCELOT`
Kconfig symbol and a matching DTS branch with lancelot's framebuffer at `0x7dcb0000`.

### Still blocked at the LK handoff

Packing that U-Boot as the kernel of an Android boot image — with a valid ARM64 header,
lancelot's load offsets, an AVB footer, and the **downstream** 109 KB DTB that LK
expects — still yields `lk_crash`. So LK rejects it for a reason beyond the DTB and
beyond the image header; size (525 KB versus a multi-megabyte kernel) is one
untested suspect.

Test matrix so far, all flashed to `recovery` and booted via `adb reboot recovery`:

| Payload | DTB | Image header | Result |
|---|---|---|---|
| Linux 6.1-rc5 (GitLab fork) | hand-written 15 KB | ARM64 | `lk_crash` |
| Linux 6.18 (GitHub) | upstream 43 KB | ARM64 | `lk_crash` |
| U-Boot | upstream 43 KB | none | `lk_crash` |
| U-Boot | downstream 109 KB | none | `lk_crash` |
| U-Boot | downstream 109 KB | ARM64 | `lk_crash` |
| LineageOS boot.img (control) | its own | ARM64 | **boots** |

### One necessary condition: LK rejects images with an empty ramdisk

(Believed at the time to be *the* cause. It is one of two: the payload must also be
gzip — see [lk gunzips the kernel](#the-one-that-explains-everything-lk-gunzips-the-kernel).)

Adding a non-empty ramdisk changed `lk_crash` into `Watchdog` — i.e. **LK accepted the
image and handed off**. Everything blamed earlier was innocent.

| Change | Result |
|---|---|
| mainline DTB -> downstream DTB | `lk_crash` |
| add ARM64 image header | `lk_crash` |
| gzip the payload | `lk_crash` |
| **non-empty ramdisk** | **`Watchdog`** — LK hands off |

MediaTek LK cannot cope with `ramdisk_size = 0` in the boot image header, and it fails
silently as a bootloader crash. Any second-stage payload — U-Boot, lk2nd, anything —
must ship a dummy ramdisk even if it never uses one.

Corrected test matrix:

| Payload | DTB | Header | Ramdisk | Result |
|---|---|---|---|---|
| Linux 6.1-rc5 | 15 KB hand-written | ARM64 | 939 KB | `lk_crash` |
| Linux 6.18 | upstream 43 KB | ARM64 | 939 KB | `lk_crash` |
| U-Boot | upstream 43 KB | none | empty | `lk_crash` |
| U-Boot | downstream 109 KB | none | empty | `lk_crash` |
| U-Boot | downstream 109 KB | ARM64 | empty | `lk_crash` |
| U-Boot gzipped | downstream 109 KB | ARM64 | empty | `lk_crash` |
| **U-Boot gzipped** | downstream 109 KB | ARM64 | **939 KB** | **`Watchdog`** |
| LineageOS boot.img (control) | its own | ARM64 | 1.6 MB | boots |

(The two Linux rows above did carry a ramdisk yet still failed — so the kernel images
have a separate problem from the ramdisk one; not yet isolated.)

That second problem was isolated later, and it is the same one behind every `lk_crash`
in this file: **lk gunzips the payload**, so whatever goes in the kernel slot has to be
gzip, ARM64 header or not.

### Where it stands now

U-Boot is loaded and executed by LK, then dies before initialising its console.
`CONFIG_VIDEO_SIMPLE` plus a `stdout-path` pointing at the framebuffer node were added
so U-Boot would print to the panel; the screen still shows only LK's Redmi splash, so
the crash happens earlier than console setup.

**Debugging past this point needs UART.** The MT6768 `uart0` is at `0x11002000`, but the
pads are not exposed on this handset without disassembly. Without serial there is no way
to see U-Boot's early output, and ramoops is a Linux facility that U-Boot does not write
to.

(Solved rather than worked around: U-Boot was *taught* to write ramoops. See
[a console when there is no UART](#u-boot-on-lancelot-a-console-when-there-is-no-uart).)

### Summary of what was proven here

| Step | Result | Status today |
|---|---|---|
| Linux 6.18 builds for MT6768 | yes, `Image.gz` 12.8 MB | holds |
| lancelot DTBs build | yes, 4 variants, ~43 KB each | holds |
| ~~LK boots a mainline DTB~~ | ~~**no** — `lk_crash`~~ | **retracted** — LK boots a mainline DTB; the `lk_crash` came from a payload that was not gzip |
| ~~U-Boot as second stage~~ | ~~**cannot build** — board support missing~~ | **superseded** — board support was written; U-Boot builds, runs and boots a mainline kernel |

~~The downstream 4.14 kernel remains the only thing that actually boots this device.~~
Superseded: Debian 13 on mainline Linux 6.18 boots this device, with display, GPU and
touch — see the last chapter.

---

---

## U-Boot on lancelot: a console when there is no UART

The blocker on this phone is not the port itself — it builds — but that a U-Boot
which dies before video is up leaves **nothing** behind. There is no reachable
UART without opening the case.

`drivers/serial/serial_memlog.c` (patch 0001) is a `UCLASS_SERIAL` driver that writes every
console byte into RAM, plus `DEBUG_UART` hooks so even pre-driver-model output is
captured. `stdout-path` points at it.

**Picking the address is the whole trick.** The obvious candidate is the tail of
the framebuffer reservation, which looks unused:

```
mblock-11-framebuffer   0x7dcb0000   size 0x2250000   (36 MiB)
/dev/fb0 maps           1088*7104*4                   (30.9 MiB)
```

It is not unused. Reading `0x7fcb0000` on a running system returns `0xf800f800` —
pixel data. **lk paints its boot logo across it**, so it would wipe the log on the
reset that follows a hang, which is exactly when you need it.

Use the ramoops console zone instead. Verified in situ by scanning `/dev/mem` for
the signature:

```
0x4d05f000   sig="DBGC"   start=0x36efe   data="[    0.00000..."
```

Writing Linux's own `persistent_ram_buffer` layout there (`sig`, `start`, `size`,
text — `start` and `size` must match) means the U-Boot log simply **appears in
`/sys/fs/pstore/console-ramoops`** on the next boot, with no tooling at all.

Note `/dev/mem` cannot read that region even with `CONFIG_DEVMEM=y` and
`STRICT_DEVMEM` off — reserved memory is not in `iomem`, so `devmem_is_allowed()`
rejects it with `EFAULT`. pstore is the path that works.

### Packing the image

`scripts/pack-uboot-boot.py` does **not** compute load addresses. It takes the
header of a boot image already known to boot on the device and swaps only the
kernel payload, so every offset stays identical. Two things silently kill lk:
`ramdisk_size = 0`, and a missing AVB footer.

```
kernel 552504 B @ 0x40080000   ARM64 magic at offset 56: "ARM\x64"
ramdisk 9160252 B (kept)
AVBf footer present
```

### Why this is not flashed yet

Flashing U-Boot to `recovery` and setting the BCB to `boot-recovery` is not
self-recovering: **the BCB is not cleared by lk** (measured — it survives a
reboot), so a hang means watchdog reset, lk reads the same BCB, and U-Boot runs
again. Forever. And on this device `recovery` is also where postmarketOS lives,
so that path takes SSH access with it.

For U-Boot to restore the safe path itself it would have to write the BCB the
moment it starts, which needs MMC up — so there is always a window where a hang
is unrecoverable without holding the volume keys.

---

## U-Boot actually runs now — three fixes, one blocker left

### 1. `lk_crash`: lk decompresses the kernel

The first attempt produced `androidboot.bootreason=lk_crash` and not a single log
line, despite a valid AVB footer and a non-zero ramdisk. Comparing the payload of
a boot image known to work:

```
working kernel : code0 = 0x00088b1f   ->  1f 8b 08 00 = gzip magic
u-boot.bin     : magic = "ARM\x64"    ->  raw ARM64 Image
```

**lk gunzips the kernel before jumping to it.** Hand it something that is not
gzip and its decompressor dies. Compressing `u-boot.bin` was the fix.
`scripts/pack-uboot-boot.py` now gzips the payload whenever the template's kernel
is gzip, and recomputes the header `id` (SHA1) instead of inheriting a stale one.

### 2. `DRAM: 4 GiB` — a probe that lies

`dram_init()` called `get_ram_size(CFG_SYS_SDRAM_BASE, SZ_8G)`, which sizes RAM by
writing and reading back across up to 8 GiB. On this phone it walks into secure
memory and reports 4 GiB, so U-Boot relocates to `0x140000000` — past the end of
physical RAM — and never comes back.

Dropping the probe in favour of the device tree exposed two more layers:

- `gd->ram_size = mt6768_mem_map[1].size` overwrote it with **zero** — that DDR
  entry has no `.size` field; the original code only worked because the probe
  overwrote it immediately after.
- The DTB ends up with **two** memory nodes. U-Boot's `skeleton64.dtsi` already
  declares `/memory` with `reg = <0 0 0 0>`, so a node named `memory@40000000`
  becomes a second one, and `fdtdec_setup_mem_size_base()` — which looks up the
  exact path `/memory` — reads the empty one. Name it plain `memory` so the two
  merge.

Result: `DRAM: 988.7 MiB`, the contiguous span from `0x40000000` up to the
framebuffer reservation.

### 3. Still dies right after the DRAM line

The log always stops after `DRAM:` and never reaches a marker placed in
`board_init()`. In `init_sequence_r`, `initr_caches` (MMU enable) runs before
`board_init()`, so the fault is in relocation or in bringing up the MMU.

Ruled out, each with an experiment:

- **Relocation target.** Shrinking RAM to 256 MiB moves it into the middle of
  known-good memory. Identical failure.
- **Console dying across relocation.** Added `bootph-all` to the console node and
  a marker that writes straight to ramoops, bypassing the console entirely. The
  marker never appears — so it is a real hang, not silence.
- **Framebuffer mapping overlap.** `dram_init` read the framebuffer address with
  `fdtdec_get_addr()`, a legacy helper that assumes single-cell addresses while
  this DTS uses `#address-cells = <2>`; it returned 0, putting a 12 MiB mapping at
  address 0 on top of the device mapping at `mem_map[0]`. Fixed with
  `fdtdec_get_addr_size_auto_noparent()` — a genuine bug, but not this one.

Next: confirm the MMU is the culprit by running with `CONFIG_SYS_DCACHE_OFF=y`.
That config currently makes the build itself segfault (`Error 139`), so it needs
untangling first.

**Resolved:** it was the MMU. `dcache_enable()` does not return on this SoC. The fix is
an early return in `enable_caches()` (`arch/arm/mach-mediatek/cpu.c`) rather than
`CONFIG_SYS_DCACHE_OFF`, which drops `cache_v8.c` from the build and makes the link fail
for want of a dozen cache functions. U-Boot then runs with caches off — slow, and
entirely sufficient: it reaches the prompt and boots a mainline kernel from there.

### The test loop matters more than the result

Flashing U-Boot over `recovery` while setting the BCB to `boot-recovery` destroys
both fallbacks at once: `recovery` is where postmarketOS lives, and **lk does not
clear the BCB**, so every reset re-enters the hung bootloader. Recovering took
mtkclient over BROM (hold both volume keys, then plug in USB) to erase `misc`.

The loop that works, and touches the BCB never:

```sh
# BCB empty, so the default boot target is `boot` = LineageOS
adb reboot bootloader
fastboot flash recovery boot-uboot.img
fastboot reboot recovery     # one-shot: lk honours it directly
# U-Boot hangs -> watchdog reset -> BCB still empty -> LineageOS comes back
adb shell cat /sys/fs/pstore/console-ramoops   # the U-Boot log
```

Self-recovers in about 50 seconds with no hands on the device. Six consecutive
iterations, no intervention.

The precondition worth stating plainly: **verify an out-of-band recovery path
before giving up your in-band one.**

---

# Debian 13 on mainline Linux 6.18, with a working GUI

This is the end state: a Xiaomi Redmi 9 booting **Debian 13 (trixie)** on **mainline
Linux 6.18** — real DRM panel, Mali-G52 via panfrost, working touchscreen, Phosh, SSH
over USB. No downstream kernel, no vendor blobs except two firmware files.

```
Linux lancelot 6.18.0 aarch64 GNU/Linux
PRETTY_NAME="Debian GNU/Linux 13 (trixie)"
root: PARTUUID=1ace1007-02 (microSD)
drm: card0-DSI-1 connected   backlight: ktd3137 @ max
gpu: panfrost mali-g52
touch: novatek-nvt-ts-spi on spi0.0 -> event1
```

## The one that explains everything: lk gunzips the kernel

Every `lk_crash` in this project — including the mainline attempts that led to an
earlier conclusion that "LK cannot consume a mainline DTB" — had the same cause.
Comparing a boot image known to work against ours:

```
working kernel : code0 = 0x00088b1f   ->  1f 8b 08 00 = gzip magic
u-boot.bin     : magic = "ARM\x64"    ->  raw ARM64 Image
```

MediaTek's lk **decompresses the kernel before jumping to it**. Hand it anything that
is not gzip and its decompressor dies before a single instruction of your code runs.
Compress the payload and it works. [`scripts/pack-uboot-boot.py`](scripts/pack-uboot-boot.py)
does this automatically whenever the template's kernel is gzip, and recomputes the header
`id` (SHA1) rather than inheriting a stale one.

## Getting a log out of a phone with no UART

There is no reachable serial port on this device, so an early hang leaves nothing
behind. The fix is to point the kernel's ramoops at **the same address the downstream
kernel uses for its console zone**:

```
ramoops@4d05f000 {
	compatible = "ramoops";
	reg = <0x0 0x4d05f000 0x0 0x40000>;
	console-size = <0x40000>;
	record-size = <0x0>;      /* console is the first zone, so it starts here */
	ftrace-size = <0x0>;
	pmsg-size = <0x0>;
};
```

The address was found by scanning `/dev/mem` for the `DBGC` signature
(`PERSISTENT_RAM_SIG`) — the format is identical, so after a crash the mainline log
appears in `/sys/fs/pstore/console-ramoops` on the next boot of *any* kernel on the
device, readable over adb. Every fix below was diagnosed through this channel, most of
them without touching the phone.
[`scripts/read-uboot-log.py`](scripts/read-uboot-log.py) pulls it out, and
[`scripts/uboot-cycle.sh`](scripts/uboot-cycle.sh) wraps the whole flash-boot-crash-read
cycle so a failed experiment costs about 50 seconds and no hands on the device.

U-Boot got the same treatment via
`drivers/serial/serial_memlog.c` (patch 0001), a `UCLASS_SERIAL`
driver that writes into that buffer.

**Do not use the tail of the framebuffer reservation for this.** It looks free —
`mblock-11-framebuffer` is 36 MiB while `/dev/fb0` only maps 30.9 MiB — but reading
`0x7fcb0000` on a live system returns `0xf800f800`: pixel data. lk paints its boot
logo across it, so it would erase the log on the reset that follows a hang.

## Booting a mainline kernel without any storage driver

U-Boot could not open the SD slot (`Bad device specification mmc 1` — the `&mmc1` node
has no pinctrl in the U-Boot DTS). Sidestep it entirely: lk loads the boot image's
**ramdisk** into RAM before handing off, so put the kernel there.

```
[0]           Image
[0x2400000]   dtb
bootcmd: cp.b 0x4a080000 0x60000000 0x10000; booti 0x47c80000 - 0x60000000
```

[`scripts/pack-uboot-payload.py`](scripts/pack-uboot-payload.py) builds this. The `cp.b` matters: `booti` relocates the
Image to `0x47e00000` and the destination range swallows the dtb, giving
`ERROR: Did not find a cmdline Flattened Device Tree`. Copy the dtb somewhere high
first.

## Four kernel-side blockers, in the order they appeared

**`clk: Disabling unused clocks`, then nothing.** The kernel gates clocks lk left
running for the panel — which is also why the screen filled with green noise.
`clk_ignore_unused pd_ignore_unused`.

**`VFS: Unable to mount root fs on mmcblk1p2`, then on `mmcblk0p2`.** Both controllers
probe asynchronously, so the SD card is `mmcblk0` on one boot and `mmcblk1` on the
next. Use `root=PARTUUID=...`; set a real MBR disk signature first, since util-linux
reports no PARTUUID at all for the all-zero default.

**Random `SIGSEGV` in unrelated processes** — `systemd-udevd` (`audit type=1701 sig=11`),
`free`, `apt`, plus a corrupted journal. The mainline DTS declares memory up to
`0x7e605000` but reserves only ramoops, while firmware still owns regions inside that
range. Reserve them:

```
atf@4ce00000       0x00060000
mtk-ram-console    0x4d000000 + 0x5f000    (up to the ramoops window)
mtk-pstore-tail    0x4d09f000 + 0x61000    (after it)
tee@70000000       0x04200000              <- 66 MiB, the one that matters
lk-framebuffer     0x7dcb0000 + 0x02250000
```

Addresses come from the downstream kernel's `/proc/device-tree/reserved-memory`.

**`CONFIG_USB_ETH=y`.** The legacy `g_ether` gadget is built into the mt6768 defconfig
and binds the UDC during kernel init, before userspace exists. Every configfs gadget
attempt therefore fails with `Resource busy`, the gadget is always `0525:a4a2` instead
of your composite, and `/dev/ttyGS0` never appears. Turn it off and ECM + ACM come up
together as `1d6b:0104`.

A corollary worth stating: **a USB gadget appearing does not prove userspace booted.**
With `g_ether` built in, the kernel alone brings it up.

## Touchscreen: already supported upstream

Mainline ships the driver and the device tree node:

```
drivers/input/touchscreen/novatek-nvt-ts-spi.c   compatible = "novatek,nt36672a-ts"
mt6769t-xiaomi-lancelot-tianma.dtsi:30           touchscreen@0 { ... }
```

Two things are still needed. The driver defaults to `=m`, so it must either be built
in or `make modules` must actually be run — building only `Image dtbs` leaves no `.ko`
anywhere. And the NT36672 is a "no flash" part:

```
Direct firmware load for ts.bin failed with error -2
error -ENOENT: failed to upload firmware
```

Copy the vendor firmware to `/lib/firmware/ts.bin` (see the postmarketOS notes for how
to extract it from `vendor.new.dat.br`). After that the driver binds and an input
device appears on `event1`.

## Debian rootfs: download, do not debootstrap

`debootstrap --foreign` runs its second stage through `qemu-aarch64-static`, which
translates arm64 to x86 one instruction at a time on a **single** core — 85 of 179
packages configured after 67 minutes, with 15 cores idle. Debian's own arm64 cloud
image is already configured:

```sh
curl -O https://cloud.debian.org/images/cloud/trixie/latest/debian-13-nocloud-arm64.tar.xz
tar xf debian-13-nocloud-arm64.tar.xz     # yields disk.raw, not a rootfs tree
losetup -fP disk.raw && mount /dev/loopXp1 /mnt
```

Installing `openssh-server` into it under qemu took 1m48s. Two gotchas: `/etc/resolv.conf`
in the image is a dangling symlink, so `cp` refuses to write through it; and
`systemd-firstboot` blocks the boot at `-- Press any key to proceed --` on a phone with
no keyboard. Mask that service **and** overwrite `/etc/machine-id`, which ships
containing the literal string `uninitialized` — the flag that triggers firstboot, and
which a `[ -s ]` test happily reports as non-empty.

Format the card's rootfs with features the vendor Android kernel understands
(`-O ^64bit,^metadata_csum,^metadata_csum_seed,^orphan_file`), or you can only ever
mount it read-only from the stock ROM — which is exactly the recovery path you want
when the phone will not boot.

## Access paths

Build several, and build them before you need them. On this device:

| Path | Survives |
|---|---|
| `/dev/ttyACM0` (gadget ACM) | network down, sshd dead |
| SSH over ECM at `172.16.42.1` | normal use |
| `getty` on `tty1` with autologin | no network at all |
| ramoops via `/sys/fs/pstore` | the kernel itself dying |
| fastboot, then BROM + mtkclient | the OS being unbootable |

The serial console is what diagnosed the failures that killed SSH, and mtkclient over
BROM is what recovered the phone after a bad flash left both fallbacks broken.
