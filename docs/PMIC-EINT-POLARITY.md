# MT6358 IRQ storm: EINT 144 polarity

Status: **root cause isolated at runtime; the DT workaround is not proven safe.**
The A/B/A experiment below is reproducible. The level-low boot candidate removed
the storm but the device then reset repeatedly, and the reset trigger is still
unexplained. The candidate was rolled back and must not be flashed blindly.

## Result in one table

| IRQ 172 trigger | Measurement window | IRQ count |
|---|---|---|
| `IRQ_TYPE_LEVEL_HIGH` (original) | 1 s | 28 622 |
| `IRQ_TYPE_LEVEL_LOW` (temporary) | 2 s | **0** |
| `IRQ_TYPE_LEVEL_HIGH` (restored) | 1 s | 28 449 |

The test changed only the SoC EINT trigger through
`irq_set_irq_type(172, ...)`. No PMIC register was written. A read-only snapshot
showed `EINT_POL` bit 16 cleared while level-low was active and set again after
the restore. The module restored the original type on unload and had a 5-second
automatic rollback.

This rules out the PMIC as the source: `TOP_INT_STATUS0`,
`TOP_INT_RAW_STATUS0` and `INT_STA` all read `0x0000`, while the SoC EINT status
bit re-asserts immediately after every acknowledge. The line is held at the SoC
input in the polarity that the original DT treats as asserted.

## Boot candidate

The candidate differs from the then-installed recovery image in exactly 33
bytes: one DTB trigger cell (`0x04` level-high to `0x08` level-low) and the
32-byte AVB hash that covers it. Kernel, ramdisk, all other DT nodes and every
other partition were unchanged.

| Item | SHA-256 |
|---|---|
| DTB | `69bdcb0e0bc5b906e86254ecae7b9e5c487e135511df976a9f6cf4306dc75e9e` |
| Boot image | `0a81d90dec467fe9ffa2114344c0685b0010b96e8ac983ed348e6a1534d58d8e` |
| Exact pre-flash recovery image | `5e6595f3e52a82bd0d4e8ebc668d5dc69aae11d404ee6c2e838aaab5adcccdb2` |

It was written to the 64 MiB `recovery` partition only, and the full partition
was read back and compared. `boot`, BCB, PMIC registers and the microSD rootfs
were not touched by the flash.

After the candidate booted:

- `uname -r` was the expected `6.18.66-00093-gda2d71f74943-dirty`;
- IRQ 172 (`mt-eint 144 Level mt6358-irq`) counted **0**;
- the root filesystem was still mounted `ro,norecovery`.

Then the USB ACM gadget disconnected about 30 seconds after enumeration and the
phone re-enumerated as a fresh `ztOS` gadget. This repeated several times. The
trigger for those resets has **not** been established. What is established is
why every reset came back to Linux: the BCB `command[]` field contained
`boot-recovery`, so lk re-entered `recovery` on every boot. That BCB state was
not created by the candidate flash and was discovered only during the rescue.
The earlier assumption that the BCB was empty was wrong.

Therefore the resets cannot be attributed to the polarity change from this
experiment alone. Equally, the experiment does not prove that level-low is safe
at runtime. Both statements matter.

## Rollback

The exact pre-flash image was restored over BROM/DA and the whole 64 MiB
partition was read back byte-for-byte:

```
recovery == 5e6595f3e52a82bd0d4e8ebc668d5dc69aae11d404ee6c2e838aaab5adcccdb2
```

The Android `boot` partition was read before and after the rescue and matched
the stock MIUI image in both reads. No Android partition was written during the
rescue. See [RESCUE-2026-12-02.md](RESCUE-2026-12-02.md) for the BCB repair and
the full evidence trail.

## What to do next

1. Reproduce the A/B/A test with the read-only and polarity modules in
   [`tests/pmic-eint/`](../tests/pmic-eint/). They are diagnostic, not a fix.
2. Establish why the candidate reset. Capture the previous boot's console from
   pstore/ramoops, and check whether the same resets occur with the stock DTB
   while BCB is empty.
3. Only then decide whether the DT trigger is a correct board description or a
   workaround for a PMIC/LK configuration difference. The register that would
   explain a PMIC-side polarity difference is `RG_INT_POLARITY`
   (`MT6358_TOP_INT_CON0`, `0x1a2`, bit 0), which reads `0` on this device.
4. Do not use a persistent BCB `boot-recovery` for any of these tests. Use a
   one-shot Fastboot command instead.

## Files

- [`kernel-patches/pmic-irq/0003-arm64-dts-mediatek-mt6769t-xiaomi-common-pmic-irq-level-low.patch`](../kernel-patches/pmic-irq/0003-arm64-dts-mediatek-mt6769t-xiaomi-common-pmic-irq-level-low.patch)
  — the exact DT change, marked experimental.
- [`tests/pmic-eint/eint_readonly.c`](../tests/pmic-eint/eint_readonly.c) —
  read-only EINT snapshot.
- [`tests/pmic-eint/eint_polarity_test.c`](../tests/pmic-eint/eint_polarity_test.c)
  — reversible polarity flip with automatic restore.
- [`docs/PMIC-IRQ-STORM.vi.md`](PMIC-IRQ-STORM.vi.md) — earlier investigation,
  PMIC register evidence and the top-level IRQ offset bug.
