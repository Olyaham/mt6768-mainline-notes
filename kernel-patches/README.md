# Kernel patches

Most of these apply to **`mt6768-mainline/linux`, branch `6.18`** — the tree that
already carries the `mt6769t-xiaomi-lancelot-*` device trees. They were developed
on commit `c75a6bdd2` (*"fixup! pmdomain: mediatek: add support for mt6768"*),
kernel release string `6.18.0-gc75a6bdd2a48-dirty`.

The exception is [`wifi/`](wifi/): it patches the **downstream MediaTek gen4m
source** used by the Wi-Fi forward-port, not the mainline tree. It is documented
here because it is part of the same phone bring-up, but it is not upstreamable.

```sh
git clone -b 6.18 https://github.com/mt6768-mainline/linux
cd linux
git am ../kernel-patches/battery/*.patch          # or: patch -p1 < ...
git am ../kernel-patches/pmic-irq/*.patch
```

The `battery/` and `pmic-irq/` series are formatted as plain unified diffs with a
mail header, so `patch -p1` works too if `git am` complains.

| Directory | What it is | Upstream-ready? |
|---|---|---|
| [`battery/`](battery/) | 4 genuine mainline bug fixes + 1 feature + 1 DTS node | 0001–0005 yes |
| [`pmic-irq/`](pmic-irq/) | 1 genuine mainline bug fix + 1 hardening change + 1 experimental DT polarity change | 0001–0002 yes; 0003 no |
| [`wifi/`](wifi/) | downstream gen4m DMA/CMA fix for the Wi-Fi forward-port | no, downstream only |
| [`panfrost/`](panfrost/) | instructions for backporting two 6.19 commits | already upstream |

---

## `battery/` — reading the battery through the MT6358 AUXADC

There is **no mainline battery or charger driver for MT6358 / MT6768**. The
coulomb counter lives inside the PMIC and is driven downstream by MediaTek's
"Gauge v30" software framework (thousands of lines); the charger is an SMB1351
with no mainline driver at all.

What is available is `drivers/iio/adc/mt6359-auxadc.c` (merged in 6.11), which
can read VBAT — except that path had **four real bugs**, none of them previously
reported, and none of which anyone had hit because no in-tree consumer used
`pmic_adc`.

| Patch | File / function | Bug | Fix |
|---|---|---|---|
| 0001 | `iio/adc/mt6359-auxadc.c`, `mt6358_read_imp()` | bit 15 of `AUXADC_ADC28` is the **data-ready flag**, not data; it was handed to the IIO core as part of the value. Raw came out as `0xDCA8` = 56488, overflowing a 15-bit channel | mask with `GENMASK(realbits-1, 0)`, exactly as `mt6359_auxadc_read_adc()` already does |
| 0002 | same file, `IIO_CHAN_INFO_SCALE` | the scale carried only Vref and the divider ratio, so `raw * scale` was **32768× too large**. `iio_convert_raw_to_processed()` never looks at `scan_type.realbits`, so no consumer could correct it | fold `2^realbits` into the fractional denominator |
| 0003 | same file, channel table line 289 | MT6358 VBAT declared with the **MT6359** divider ratio `{7, 2}` | `{3, 1}` — matches the downstream formula `(vbat_reg * 3 * 18000) / 32768` and the already-correct MT6357 entry |
| 0004 | `power/supply/generic-adc-battery.c`, `gab_work()` | `power_supply_am_i_supplied()` returns **`-ENODEV`** when no charger power-supply is registered; `if (!ret)` treated that as "supplied", so the battery permanently reported `CHARGING` | treat any non-positive return as not supplied |
| 0005 | same file | the binding requires `monitored-battery` but the driver ignored it, so it could never report `CAPACITY` and UPower had nothing to show | register the battery info and derive capacity via `power_supply_batinfo_ocv2cap()` |
| 0006 | `arm64/dts/mediatek/mt6769t-xiaomi-common.dtsi` | — | add `battery` (simple-battery + 24-point OCV table) and `fuel-gauge` (`adc-battery` on `MT6358_AUXADC_VBAT`) |

Worked example with the value actually measured on the device:

| Step | Computation | Result |
|---|---|---|
| raw, before 0001 | — | `56488` |
| mask the ready bit | `56488 & 0x7FFF` | `23720` |
| scale, after 0002+0003 | `3 * 1800 / 2^15` | `0.164794921875` |
| voltage | `23720 * 5400 / 32768` | **3908 mV** |
| downstream cross-check | `(23720 * 3 * 18000) / 32768` | `39089` (0.1 mV) = 3908.9 mV |

Before: `voltage_now` 10855000 µV, `capacity` 100 (clamped), `status` Charging.
After: ~3908000 µV, capacity ≈ 58, status Discharging.

**Config:** `CONFIG_GENERIC_ADC_BATTERY=m` (deliberately a module, so a
misbehaving driver can simply not be loaded). `CONFIG_MEDIATEK_MT6359_AUXADC`
stays `=y` because it is an MFD cell of the PMIC — which is why the three IIO
fixes need a **kernel reflash**, not just a module drop.

**Limits, stated plainly.** `status` is always `Discharging`, because with no
charger driver there is no MAINS/USB power-supply to ask. Accuracy is ±10 % under
load spikes: this is terminal voltage only, since the mainline MT6358 driver
exposes no IBAT channel (`mt6358_read_imp()` returns `*ibat = 0`; only MT6359
has one). The OCV curve is the generic MT6768 2976 mAh profile rescaled to the
3.4 V cutoff, not calibrated for the 5020 mAh pack — the shape is right, absolute
Qmax is not. There is no battery temperature: `bat_temp` is **raw NTC
millivolts**, not degrees, so do not read it as a temperature.

Upstream destinations: 0001–0003 → linux-iio (AngeloGioacchino Del Regno,
Collabora); 0004–0005 → linux-pm (Sebastian Reichel).

---

## `pmic-irq/` — the MT6358 top-level interrupt offsets

**Read the caveat first: these patches fix a real bug, but they do NOT fix the
IRQ storm on this device.** Full write-up in
[`docs/PMIC-IRQ-STORM.vi.md`](../docs/PMIC-IRQ-STORM.vi.md).

### 0001 — the bug

The MT6358 aggregates its interrupt sources into **nine** top-level groups, one
bit each in `TOP_INT_STATUS0`:

```
BUCK=0  LDO=1  PSC=2  SCK=3  BM=4  HK=5  XPP=6  AUD=7  MISC=8
```

`enum mt6358_irq_top_status_shift` in `include/linux/mfd/mt6358/core.h` **is
missing `XPP`**, so it jumps straight from `HK_TOP` (5) to `AUD_TOP` (6) and
`MISC_TOP` (7) — both off by one. In `mt6358_irq_handler()` that means:

- an asserted AUD group (bit 7) makes the driver read and ack the **MISC**
  status registers (`0x194` instead of `0x2234`), which read back 0, so nothing
  is cleared;
- an asserted XPP group (bit 6) makes it read the **AUD** ones;
- the real MISC group (bit 8) is never looked at at all.

The parent interrupt is level-triggered, so any of those leaves the line
asserted and retriggering forever.

The two sibling PMICs already get this right: `mt6357/core.h` lists
`MT6357_XPP_TOP` between HK and AUD, and `mt6359/core.h` skips bit 6 by writing
`MT6359_AUD_TOP = 7` explicitly. **Only MT6358 is wrong.**

Hardware confirmation: `TOP_INT_MASK_CON0` (`0x0198`) reads `0x0040` on this
device — bit 6 is masked, which proves bit 6 is a real group.

`Fixes: 4cfc2ca2a5c7 ("mfd: Add support for the MediaTek MT6358 PMIC")`

### 0002 — hardening

Two ways an unserviced source can storm a level-triggered line, both currently
unguarded: a top-level group with no entry in `pmic_ints[]` (XPP, plus reserved
bits 9..15), and an individual source enabled in hardware with no consumer
(e.g. left on by the bootloader). The patch masks groups the driver cannot
service — proactively at probe and reactively in the handler — through
`TOP_INT_MASK_CON0_SET` (`0x19a`, same offset on all three PMICs), and disables
unclaimed sources instead of only acking them.

`pmic-irq-storm.diff` is the same work as one combined diff against the working
tree, including the `TOP_INT_MASK_CON0_SET` register definitions.

### What is still open

IRQ 172 (`mt-eint 144 mt6358-irq`) fires at roughly **28 000–39 000 /s** when
EINT 144 is level-high, and `irq/172-mt6358-irq` burns 14–22 % CPU permanently.
The PMIC has been exonerated by measurement: 32 back-to-back reads of
`TOP_INT_STATUS0`, `TOP_INT_RAW_STATUS0` and `INT_STA` are all `0x0000` and never
toggle a bit — the PMIC says it is not asserting the line at all, while the SoC
EINT `STA` re-asserts immediately after every ack.

The runtime A/B/A test settled the polarity question: level-high ~28.6k IRQ/s,
level-low **0 IRQ in 2 s**, level-high again ~28.4k IRQ/s. PMIC registers were
not written. A level-low boot candidate removed the storm (IRQ 172 = 0) but the
device then reset repeatedly; the reset trigger is still unexplained and the
candidate was rolled back. `RG_INT_POLARITY` = `MT6358_TOP_INT_CON0`
**`0x1a2` bit 0** still reads `0`; whether that is a reset default or set by
preloader/lk has not been established.

See [`docs/PMIC-EINT-POLARITY.md`](../docs/PMIC-EINT-POLARITY.md) and
[`docs/RESCUE-2026-12-02.md`](../docs/RESCUE-2026-12-02.md).

### 0003 — experimental DT polarity change

`0003-arm64-dts-mediatek-mt6769t-xiaomi-common-pmic-irq-level-low.patch`
switches the MT6358 interrupt input from level-high to level-low. It is the
exact change that was measured: level-high storms at ~28.6k IRQ/s, level-low
measured 0, and restoring level-high brought the storm back.

**Do not apply it as a fix yet.** A boot candidate with this change removed the
storm but the device reset repeatedly, and the reset trigger is unknown. The BCB
at the time also pinned `boot-recovery`, which explains the repeated returns to
the same kernel but not the resets. The candidate was rolled back.

Upstream destination: `linux-mediatek@lists.infradead.org`, Lee Jones.

---

## `wifi/` — generic DMA for the downstream gen4m driver

`0001-wifi-gen4m-use-generic-dma-when-reserved-memory-is-absent.patch`
applies to the **downstream MediaTek gen4m source** used by the Wi-Fi
forward-port, not to `mt6768-mainline/linux`. Apply it inside the gen4m
directory:

```sh
cd drivers/misc/mediatek/connectivity/wlan/core/gen4m
git apply -p1 /path/to/0001-wifi-gen4m-use-generic-dma-when-reserved-memory-is-absent.patch
# or: patch -p1 < /path/to/0001-...patch
```

The driver normally preallocates its TX/RX rings from the
`mediatek,wifi-reserve-memory` reserved-memory node. Mainline has no vendor
reserved-memory driver for that node, so `of_reserved_mem_device_init()` fails
and `axiDmaSetup()` aborts the probe. The patch:

- sets `AXI_CFG_PREALLOC_MEMORY_BUFFER` to `0`, which is the configuration that
  was actually loaded and validated on the phone. Each ring is then allocated
  with `dma_alloc_coherent()` from the system CMA pool.
- adds a fallback in `axiDmaSetup()`: if `of_reserved_mem_device_init()` fails,
  call `of_dma_configure()` and continue instead of returning an error. This is
  for builds that keep the prealloc path enabled; it was **not** the path used
  by the validated module.

The validated module is `wlan_drv_gen4m-dma.ko`, SHA-256
`1027ba2d08fbdb3a9569faeba33e26e1ed38cf565f678f9dfb5a2ad2673f58dc`. It was
built against kernel `6.18.66-00093-gda2d71f74943-dirty`; the vermagic must
match exactly.

The hash identifies the tested binary, not a reproducible build. The output
depends on the source state, compiler, configuration and generated
`Module.symvers`. Rebuild from the patched source and compare behaviour, not
hashes. Build flags and the module layout are in
[`docs/WIFI-PORT-GEN4M.vi.md`](../docs/WIFI-PORT-GEN4M.vi.md); the runtime
evidence is in [`docs/WIFI-GEN4M-RUNTIME.md`](../docs/WIFI-GEN4M-RUNTIME.md).

This is a downstream forward-port, not an upstream driver. Do not send it to
`linux-mediatek` as-is.

---

## `panfrost/` — two 6.19 commits that 6.18 needs

No patch files here on purpose: both changes are **already upstream**, so
cherry-picking is the honest way to carry them.

```sh
git remote add drm-misc https://gitlab.freedesktop.org/drm/misc/kernel.git
git fetch drm-misc
git cherry-pick 3d7c626716aa 4da352cf8fb1
```

| Commit | Subject | Landed |
|---|---|---|
| `3d7c626716aa` | drm/panfrost: Check sgt to know whether pages are already mapped | 6.19 |
| `4da352cf8fb1` | drm/panfrost: Handle page mapping failure | 6.19 |

Series by Adrian Larumbe (Collabora). It carries **no `Fixes:` tag and no
`Cc: stable`**, so it was never backported to 6.16.y/6.17.y/6.18.y — which is
the entire reason this has to be done by hand.

### The bug it fixes

In `panfrost_mmu_map_fault_addr()` the early-out is `if (pages[page_offset])
goto out;`, returning 0 = "handled". If an earlier fault partially filled
`pages[]` and then failed (`shmem_read_folio_gfp()` → `-ENOMEM` → `goto
err_unlock`), `pages[page_offset]` is non-NULL while the 2 MB block was **never
mapped into the GPU page tables**. Every subsequent fault at that address
returns 0, the handler writes `AS_COMMAND_UNLOCK`, the GPU touches it again and
faults again. Only a reboot ends it. The worst-hit buffer is the tiler heap —
Mesa allocates exactly one 128 MB `PAN_BO_INVISIBLE|PAN_BO_GROWABLE` BO per
device, the only `is_heap` BO.

`mmu_map_sg()` separately ignores `ops->map_pages()`'s return value and always
returns 0, so a BO can be marked `active` with holes in its page table — which
is where the `dev_WARN` *"matching BO is not heap type"* comes from.

### Two deltas when backporting to 6.18

1. 6.19 renamed `pfdev->dev` to `pfdev->base.dev`; revert that in the hunks.
2. Upstream calls `panfrost_mmu_map()` with the BO's `dma_resv` already held,
   but in 6.18 `panfrost_gem_open()` does not hold it and
   `drm_gem_shmem_get_pages_sgt()` takes it internally. The new `err_put_pages:`
   path must therefore wrap `drm_gem_shmem_put_pages_locked(shmem)` in
   `dma_resv_lock()` / `dma_resv_unlock(obj->resv)`, or it trips
   `dma_resv_assert_held()`.

### Measured effect (glmark2-es2-wayland, 90 s)

| Configuration | DATA_INVALID | JOB_READ | JOB_BUS | IMPRECISE | not-heap-type | Total |
|---|---|---|---|---|---|---|
| Mesa 25.0.7, unpatched | 621 | 2 | 9 | 19 | 12 | **663** |
| Mesa 26.1.2, unpatched | — | — | — | — | — | **195** |
| Mesa 26.1.2, **patched** | **0** | 32 | 21 | 0 | 53 | **106** |

`DATA_INVALID_FAULT` goes 621 → **0**: the infinite loop is genuinely broken, and
total fault events drop 6.3×. The rise in `JOB_READ_FAULT`/`JOB_BUS_FAULT` is an
older error becoming visible, not a regression.

**It is not a complete fix.** Failures still come in bursts — three identical
consecutive runs scored 1044 / 0 errors, 999 / 2 errors, 105 / 898 errors — and
they start exactly when `MemAvailable` drops (360 MB → 252 MB). Two further
candidates, both untried: `f45f73c68c59` ("Handle error when allocating AS
number", 6.19) and `b49c35ba0ce1` ("Fix a page leak … when THP is on", 7.0 —
its `Fixes:` target is not in 6.18, so it needs adapting).
