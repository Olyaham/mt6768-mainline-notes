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

The only MT6768 effort is an out-of-tree fork:

| | |
|---|---|
| Repo | https://gitlab.com/mtk-mainline/mt6768/linux |
| Last activity | **2023-01-02** |
| Branches | 4 (`mt6768/dev`, `mt6768/outgoing`, `legacy/6.1-rc3`, `wip/emmc`) |
| Device DTS | one — Volla Phone 22 (MT6769Z) |
| U-Boot | https://github.com/mt6768-mainline |

Abandoned for over three years.

---

## Gap analysis

What [`reference/mt6768.dtsi`](reference/mt6768.dtsi) (552 lines, from that fork)
actually describes:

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

The `wip/emmc` branch name suggests MMC was being worked on when the project stopped.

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

## Realistic assessment

Reviving this means: rebasing a three-year-old abandoned tree onto a current kernel,
writing the MMC driver (or finishing `wip/emmc`), then bringing up display, PMIC
regulators and the rest for a board variant that no existing DTS targets.

That is a multi-month driver-development project, and the realistic near-term
outcome is "boots, has UART, maybe a framebuffer" — which is roughly what the
downstream 4.14 kernel already does, except downstream also has working display,
touch, SD, charging and USB.

Mainline is worth pursuing as a learning project. It is not a shortcut to a usable
device.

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
