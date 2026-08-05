# MT6768 / MT6769T mainline notes

Research notes toward running a mainline Linux kernel on MediaTek MT6768-family
SoCs, with the Xiaomi Redmi 9 (`lancelot`, reports `Machine model: MT6769T`) as the
target device.

Companion to [redmi9-lancelot-postmarketos](https://github.com/hataketsu/redmi9-lancelot-postmarketos),
which documents getting postmarketOS running on the **downstream 4.14** kernel.

---

## Current state: no mainline support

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

**MediaTek's LK bootloader cannot consume a mainline DTB.** LK does not merely load
the device tree — it *patches* it, injecting memory layout, serial number, `LCM_name`,
`lcd_bias_ic`, `tp_lockdown_info` and more (all visible in the downstream
`/proc/cmdline`). A mainline DTB has none of the nodes it expects, and LK crashes
before handing off. The downstream DTB is 109 KB; the mainline one is 43 KB.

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

### The actual cause: LK rejects images with an empty ramdisk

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

### Where it stands now

U-Boot is loaded and executed by LK, then dies before initialising its console.
`CONFIG_VIDEO_SIMPLE` plus a `stdout-path` pointing at the framebuffer node were added
so U-Boot would print to the panel; the screen still shows only LK's Redmi splash, so
the crash happens earlier than console setup.

**Debugging past this point needs UART.** The MT6768 `uart0` is at `0x11002000`, but the
pads are not exposed on this handset without disassembly. Without serial there is no way
to see U-Boot's early output, and ramoops is a Linux facility that U-Boot does not write
to.

### Summary of what was proven here

| Step | Result |
|---|---|
| Linux 6.18 builds for MT6768 | yes, `Image.gz` 12.8 MB |
| lancelot DTBs build | yes, 4 variants, ~43 KB each |
| LK boots a mainline DTB | **no** — `lk_crash` |
| U-Boot as second stage | **cannot build** — board support missing |

The downstream 4.14 kernel remains the only thing that actually boots this device.

---

## Layout

```
downstream/   configs from the working 4.14 vendor kernel (hardware inventory)
reference/    DTS from the abandoned mtk-mainline MT6768 fork
```

## License

`reference/` files are GPL-2.0 OR MIT, copyright their original authors.
`downstream/` configs derive from `LineageOS/android_kernel_xiaomi_mt6768` (GPL-2.0).
Notes: MIT.

---

## U-Boot on lancelot: a console when there is no UART

The blocker on this phone is not the port itself — it builds — but that a U-Boot
which dies before video is up leaves **nothing** behind. There is no reachable
UART without opening the case.

`uboot-patches/serial_memlog.c` is a `UCLASS_SERIAL` driver that writes every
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
