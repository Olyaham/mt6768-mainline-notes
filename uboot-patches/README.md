# U-Boot for MT6768 / Xiaomi Redmi 9 (`lancelot`)

A three-patch series that turns
[`mt6768-mainline/u-boot`](https://github.com/mt6768-mainline/u-boot) into a
U-Boot that runs as a second stage under MediaTek lk on the Redmi 9, boots a
mainline Linux 6.18 kernel, and hands it the correct memory map.

## Applying

The series is against **`mt6768-mainline/u-boot` commit
`0f587c97b74dbc161769a82b63249948eb15e143`** (2026-05-30, U-Boot 2026.01-rc2).
That fork is not vendored here — only the delta, so upstream authorship stays
where it belongs.

```sh
git clone https://github.com/mt6768-mainline/u-boot
cd u-boot
git checkout 0f587c97b74dbc161769a82b63249948eb15e143
git am /path/to/uboot-patches/00*.patch

make mt6768_defconfig
make CROSS_COMPILE=aarch64-linux-gnu- -j"$(nproc)"
```

Verified: the series applies with `git am` and builds clean on that commit,
producing `u-boot.bin` of 578 808 bytes with an ARM64 image header. Check it:

```sh
od -A d -t x1 -j 56 -N 4 u-boot.bin      # must read: 41 52 4d 64  ("ARM\x64")
```

(The only compiler warnings are pre-existing unused-variable ones in the base
fork's `clk-mt6768.c`.)

## The patches

| # | Subject |
|---|---|
| 0001 | `serial: add serial_memlog, a console into a fixed RAM address` |
| 0002 | `arm: mediatek: mt6768: add board support and the Xiaomi Redmi 9 target` |
| 0003 | `arm: mediatek: mt6768: size DRAM and reserved memory from the lk FDT` |

Files touched, for orientation:

```
drivers/serial/serial_memlog.c          new    the RAM console driver
drivers/serial/{Kconfig,Makefile}              SERIAL_MEMLOG, DEBUG_UART_MEMLOG
board/mediatek/mt6768/{mt6768.c,Makefile,MAINTAINERS}
                                        new    board support + early tracing
configs/mt6768_defconfig                new
include/configs/mt6768.h                       console and bootargs defaults
arch/arm/dts/mt6768-generic.dts                lancelot node, framebuffer, /memory
arch/arm/mach-mediatek/Kconfig                 XIAOMI_LANCELOT target
arch/arm/mach-mediatek/cpu.c                   skip dcache_enable(), tracing
arch/arm/mach-mediatek/mt6768/init.c           DRAM sizing + the lk FDT handover
arch/arm/Kconfig                               LNX_KRNL_IMG_TEXT_OFFSET_BASE default
drivers/usb/musb-new/mt6768.c                  comment: why no usb_add_gadget_udc()
```

## What each patch is really about

### 0001 — a console on a phone with no UART

There is no reachable UART on this device without opening the case, so a U-Boot
that dies before video comes up leaves nothing behind. `serial_memlog` is a
`UCLASS_SERIAL` driver that appends console bytes into a ring at a fixed
physical address, using Linux's `persistent_ram_buffer` layout. Point it at the
ramoops console zone (`0x4d05f000` here, found by scanning `/dev/mem` for the
`DBGC` signature) and U-Boot's log simply appears in
`/sys/fs/pstore/console-ramoops` on the next boot of *any* kernel.

Do **not** use the tail of the framebuffer carveout as a mailbox instead: it
looks free (36 MB reserved, `/dev/fb0` maps 30.9 MB) but reading `0x7fcb0000` on
a live system returns pixel data — lk paints its logo there, and it would erase
the log at exactly the reset you need it for.

The driver is generic; it is useful on any MediaTek phone with a ramoops zone.

**Price of doing it this way:** U-Boot and Linux are now sharing one buffer, so
every U-Boot boot overwrites Linux's own console record. `/sys/fs/pstore` will be
empty even though `4d05f000.ramoops` bound correctly and `CONFIG_PSTORE_CONSOLE=y`
— which looks exactly like a broken ramoops setup and is not. Give them separate
regions if you need both.

### 0002 — board support, and four things that stopped it building

`<common.h>` is gone from modern U-Boot; `board_late_init()` was defined twice;
`printch`/`printascii` collided with `serial_mtk.c` (hence `# CONFIG_MTK_SERIAL
is not set`); and the ARM64 image header needed two kconfig fixes —
`LINUX_KERNEL_IMAGE_HEADER` is a promptless bool that can only be `select`ed,
and `LNX_KRNL_IMG_TEXT_OFFSET_BASE` is a promptless hex that kconfig drops
entirely without a default, leaving `u-boot.lds` with an undefined symbol.
Without that header lk will not take the payload.

Two DTS details that each cost a debugging round:

- The memory node must be named plainly **`memory`**, no unit address.
  `skeleton64.dtsi` already declares `/memory` with `reg = <0 0 0 0>`, and
  `fdtdec_setup_mem_size_base()` looks up the literal path `/memory` — naming it
  `memory@40000000` creates a *second* node and U-Boot keeps reading the empty
  one, printing `DRAM: 0 Bytes`.
- The `serial-memlog` node needs `bootph-all`, or the console binds only after
  relocation and output stops right after the DRAM line.

And one config subtlety: `CONSOLE_MUX` implies `SYS_CONSOLE_IS_IN_ENV`, so
`stdout-path` in the device tree is ignored in favour of the environment — and
this board has nowhere to store one (`Loading Environment from nowhere`).
`CFG_EXTRA_ENV_SETTINGS` therefore names both consoles explicitly.

`enable_caches()` no longer calls `dcache_enable()`, which does not return on
this SoC. `initr_caches()` runs before `board_init()`, which is why this
originally looked like a DRAM failure. `CONFIG_SYS_DCACHE_OFF` is not an
alternative — it drops `cache_v8.c` from the build and the link fails on a pile
of missing cache functions. This is a workaround, not a fix, and it is marked as
such in the source.

### 0003 — 3 GiB instead of 871 MB, safely

The headline patch. Full reasoning is in
[`docs/RAM-3GB.vi.md`](../docs/RAM-3GB.vi.md); the short version:

- `CONFIG_SAVE_PREV_BL_FDT_ADDR=y` keeps `x0` at entry, which lk leaves pointing
  at the FDT it patched at `0x4bc80000`. Without that option
  `save_prev_bl_data.o` is never even linked and the whole path is dead code.
- That FDT carries the **real** memory range (`0x40000000 + 0xc0000000`, exactly
  3 GiB) and the **real** 18-entry reserved-memory list. Both are copied into
  Linux's dtb rather than transcribed by hand.
- The mainline DTS describes only 6 of those 18. The 12 missing ones total
  291.9 MiB and include `mblock-16-ccci`, 256 MiB shared with the modem.
  Declaring 3 GiB without them **destroyed two SD cards** before this patch
  existed.

Three deliberate non-actions, each of which is a trap in its own right:

- `fdt_fixup_memory()` is **not** used. Without `CONFIG_ARCH_FIXUP_FDT_MEMORY`
  it is an inline stub that returns 0 without doing anything, so the failure is
  invisible to return-value checking. The `reg` property is written directly and
  then read back out of the blob as evidence.
- `CONFIG_ARCH_FIXUP_FDT_MEMORY` is **not** enabled, because `arch_fixup_fdt()`
  would then write `gd->bd->bi_dram[]` — the relocation number, not the real
  size — into the same node.
- `no-map` is **not** set on the added regions.
  `early_init_dt_reserve_memory()` rejects a `no-map` region overlapping an
  already-reserved one with `-EBUSY`, **silently**, losing the protection
  entirely; a plain `memblock_reserve()` cannot fail that way. Dropping it takes
  the result to **12 of 12 protected**. The regions that genuinely need `no-map`
  (`tee@70000000`, `atf@4ce00000`, framebuffer, ram_console, pstore, minirdump)
  come from the mainline DTS and are in the skipped set, so they keep theirs.
  Everything is additionally written into the FDT `/memreserve/` block as an
  independent second layer.

And two things it does that are not obvious:

- **The copy happens in `board_late_init()`, not only in `ft_board_setup()`.**
  `image_setup_linux()` calls `boot_fdt_add_mem_rsv_regions()` and then
  `boot_relocate_fdt()` *before* `image_setup_libfdt()`, so by the time
  `ft_board_setup()` runs U-Boot has already picked where the dtb goes — and it
  picked the middle of `mblock-18-ccci` (`0x7c000000 + 0xc00000`), the memory
  shared with the modem. Patching the payload dtb early, while it is still at
  `0x4a080000`, lets LMB avoid the holes for the dtb and the initrd alike.
  `ft_board_setup()` still runs and is idempotent: `add=0 skip=18 memrsv=0/12`
  there is the *correct* result.
- **Every blob growth goes through `mt6768_grow()`, bounded by a real limit.**
  `fdt_open_into()` only rewrites the `totalsize` field; it allocates nothing.
  After `boot_relocate_fdt()`, libfdt already accounts for
  `CONFIG_SYS_FDT_PAD` (12 KiB), so claiming more headroom makes later writes
  run off the end of the LMB region. This overran by 10752 bytes and worked
  anyway, purely because the neighbouring memory happened to be free. The limit
  is the 64 KiB `cp.b` window on the early path, and zero on the `booti` path.

`gd->ram_size` is left alone at `0x3dcb0000`. That is the window U-Boot
relocates into and the only range its MMU maps; raising it makes U-Boot place
itself outside the mapped range and hang. So **`DRAM: 988.7 MiB` on the U-Boot
banner is correct and is not the number Linux gets.**

Since there is no dependable U-Boot log here, every step writes what it did into
`/chosen`. After Linux is up:

```sh
cat /proc/device-tree/chosen/u-boot,ram-fixup-booti
cat /proc/device-tree/chosen/u-boot,lk-memory          # 40000000+c0000000
cat /proc/device-tree/chosen/u-boot,lk-resv            # all 18 regions
cat /proc/device-tree/chosen/u-boot,lk-resv-copy-early # rc=0 add=12 skip=6  memrsv=12/12
cat /proc/device-tree/chosen/u-boot,lk-resv-copy       # rc=0 add=0  skip=18 memrsv=0/12
```

The second line reading `add=0 skip=18` is **correct**, not a failure: the early
path already did the work, so the `booti` path finds nothing left to do.

Measured result on the device:

```
MemTotal   2647064 kB (was 874832 kB)   /proc/iomem  7c000000-7cbfffff : reserved
dmesg      0 x "Reserved memory ... failed"          root  rw
```

Ten-minute stress after that: 2048 MB allocated and pattern-checked over four
passes, 1.2 GB written and re-read with the cache dropped, 8 CPU threads for
6 minutes at load 8.44 — zero mismatched blocks, zero EXT4 errors, no oops.

## Booting a kernel with no storage driver

U-Boot cannot open the SD slot on this board (`Bad device specification mmc 1` —
the `&mmc1` node has no pinctrl). It does not need to:
[`scripts/pack-uboot-payload.py`](../scripts/pack-uboot-payload.py) puts the
kernel `Image` and the dtb in the boot image's **ramdisk** slot, which lk loads
into RAM before jumping to U-Boot.

```
ramdisk slot @ 0x47c80000   [0] Image      [0x2400000] dtb -> 0x4a080000
bootcmd: cp.b 0x4a080000 0x60000000 0x10000; booti 0x47c80000 - 0x60000000
```

The `cp.b` is mandatory: `booti` relocates the Image to `0x47e00000`, which
swallows the dtb, giving `ERROR: Did not find a cmdline Flattened Device Tree`.

## Known limitations

- D-cache is off (see 0002). Slow, and unexplained.
- No USB gadget: `usb_add_gadget_udc()` kills U-Boot inside probe, so
  `fastboot usb 0` reports *"No UDC available in the system"*.
- No MMC access, hence the ramdisk-slot trick.
- The RAM ceiling and the safe fallback size are compile-time constants in
  `arch/arm/mach-mediatek/mt6768/init.c`, one `#define` each, so a new tier can
  be tested one step at a time.
- `bootargs` in `include/configs/mt6768.h` hardcodes
  `root=PARTUUID=1ace1007-02`, which is this particular microSD. Change it for
  your card. It ships as `rw` because the full 3 GiB tier has passed its load
  test; set it back to `ro` while testing a new tier.
- `serial_memlog` and Linux's ramoops share `0x4d05f000`, so `/sys/fs/pstore`
  stays empty on a U-Boot boot (see 0001).

## License

GPL-2.0+, matching U-Boot. `serial_memlog.c` is GPL-2.0+; the buffer format it
writes is Linux's `persistent_ram_buffer`.
