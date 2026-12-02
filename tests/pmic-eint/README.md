# PMIC EINT diagnostics

Two out-of-tree modules used to isolate the MT6358 IRQ storm on the Redmi 9
(`lancelot`, MT6768). They are diagnostics, not a fix.

| Module | Writes | Purpose |
|---|---|---|
| `eint_readonly.ko` | none | print all seven EINT ports and sample EINT 144 |
| `eint_polarity_test.ko` | IRQ trigger only | flip IRQ 172 to level-low, auto-restore after 5 s |

The polarity module refuses to run unless IRQ 172 is the expected `mt-eint`
line with hwirq 144 and `IRQ_TYPE_LEVEL_HIGH`. It does not touch PMIC registers.
The original trigger is restored on a five-second timer and again on `rmmod`.

## Build

The modules must match the exact running kernel. Build against the tree and
`.config` that produced it:

```sh
make -C /path/to/linux M="$PWD" modules
```

The result is `eint_readonly.ko` and `eint_polarity_test.ko` in this directory.

## Run

```sh
grep -E '^ *172:' /proc/interrupts

sudo dmesg -C
sudo insmod ./eint_readonly.ko
sudo dmesg | grep eint_readonly

grep -E '^ *172:' /proc/interrupts
sudo insmod ./eint_polarity_test.ko
sleep 3
grep -E '^ *172:' /proc/interrupts
sleep 3
grep -E '^ *172:' /proc/interrupts
sudo rmmod eint_polarity_test
sudo dmesg | grep eint_polarity_test
```

Measured on this device:

| Step | IRQ 172 |
|---|---|
| level-high, 1 s | 28 622 |
| level-low, 2 s | 0 |
| level-high restored, 1 s | 28 449 |

Read-only snapshot while level-low was active: `EINT_POL` bit 16 cleared.
After restore: set again. `EINT_SOFT` bit 16 stayed 0, so the line is not held by
a software interrupt.

## Limits

- IRQ number 172 and EINT 144 are hardcoded for this board and kernel.
- The polarity module changes global IRQ state for up to five seconds. The power
  key may be unresponsive during that window; a reset restores the DT value.
- It proves the polarity dependency only. It does not prove that a level-low DT
  is a correct board description or that the resulting kernel is stable. See
  [`docs/PMIC-EINT-POLARITY.md`](../../docs/PMIC-EINT-POLARITY.md).
- `eint_readonly` maps the EINT resource by index 9 of
  `mediatek,mt6768-pinctrl`; a different DT layout needs the index updated.
