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

**So the mainline path currently needs actual porting work**, not just a build:
create `board/mediatek/mt6768/`, write a defconfig, add a `XIAOMI_LANCELOT` Kconfig
symbol and DTS branch, then debug the chainload. That is development, not packaging.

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
