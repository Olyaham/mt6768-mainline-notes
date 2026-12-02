# gen4m Wi-Fi: runtime validation

Status: **works on the phone with the forward-ported downstream driver.**
This is not a mainline driver and it is not persistent across reboot. It is a
runtime bring-up that was verified end to end.

## What was tested

Kernel: `6.18.66-00093-gda2d71f74943-dirty` (the recovery image installed before
the PMIC polarity experiment).

Five modules were loaded in dependency order:

| Module | SHA-256 of the tested binary |
|---|---|
| `wifiport_shim.ko` | `e911461a5539c2ce5a9dd1b4ac4bd52252eb495ca7e02aeac698569e6570d125` |
| `btif.ko` | `130a8bafd8d12681ab9e2aa69173e5844c89cb15d141373452046acf8e70fb8b` |
| `wmt_drv.ko` | `d887cb7ba3b0713a0e2d01f76379548d595accc3c5101543a91223b4e13475c7` |
| `wmt_chrdev_wifi.ko` | `55bb6e5441bc5b84dcf608959e905ce5a914698fba41f0aae4946124a60b9764` |
| `wlan_drv_gen4m-dma.ko` | `1027ba2d08fbdb3a9569faeba33e26e1ed38cf565f678f9dfb5a2ad2673f58dc` |

The `.ko` files were built from the forward-ported gen4m/btif sources, not
extracted from the ROM. Only the firmware is a vendor blob from the stock ROM.

The WLAN module is the **DMA variant**. The validated runtime used this module,
not the regular `wlan_drv_gen4m.ko` build. The difference is the DMA allocation
path: the DMA variant is built with
`AXI_CFG_PREALLOC_MEMORY_BUFFER=0`, so it uses `dma_alloc_coherent()` from the
system CMA pool instead of the vendor reserved-memory carve-out. The exact
change, including a fallback in `axiDmaSetup()` for the prealloc build, is
[`kernel-patches/wifi/0001-wifi-gen4m-use-generic-dma-when-reserved-memory-is-absent.patch`](../kernel-patches/wifi/0001-wifi-gen4m-use-generic-dma-when-reserved-memory-is-absent.patch).

Firmware (`WIFI_RAM_CODE_*`, `wifi.cfg`, `WMT_SOC.cfg`) was extracted from the
owner's stock ROM and staged under `/run/wifi-test/firmware`; it is not
distributed in this repository.

## Bring-up sequence

The root filesystem was mounted read-only, so every runtime file lived in
`/run`:

```sh
printf '%s' /run/wifi-test/firmware > \
    /sys/module/firmware_class/parameters/path

insmod /run/wifi-test/modules/wifiport_shim.ko
insmod /run/wifi-test/modules/btif.ko
insmod /run/wifi-test/modules/wmt_drv.ko
insmod /run/wifi-test/modules/wmt_chrdev_wifi.ko
insmod /run/wifi-test/modules/wlan_drv_gen4m-dma.ko

printf '1\n' > /dev/wmtWifi
ip link set wlan0 up
wpa_supplicant -B -i wlan0 -D nl80211 -c /run/wpa.conf
dhcpcd wlan0
```

`iw`, `wpa_supplicant` and `wpa_cli` came from a separately built userspace
bundle; the device rootfs did not contain them.

## Verified results

- `wlan0` appeared and `iw dev wlan0 scan` returned access points.
- WPA2 association completed (`CTRL-EVENT-CONNECTED`).
- DHCP obtained an IPv4 address.
- The default gateway answered ping.
- SSH login over `wlan0` succeeded from the host.
- The interface stayed usable for the whole test session.

The PMIC IRQ storm was still present during this test, so the network stack
worked despite that unrelated interrupt load.

## Reproducibility

The SHA-256 values above identify the exact binaries that were loaded. They do
not prove that a rebuild will be bit-identical: the output depends on the
kernel tree, compiler, configuration, generated `Module.symvers` and the state
of the forward-ported source. Rebuild from the patched source and compare
behaviour, not hashes.

To rebuild the validated WLAN module, apply the DMA patch to the downstream
gen4m tree and build with the flags in
[`WIFI-PORT-GEN4M.vi.md`](WIFI-PORT-GEN4M.vi.md). The patch sets
`AXI_CFG_PREALLOC_MEMORY_BUFFER=0`, which is the configuration that was
validated. The resulting module must match the running kernel's vermagic; this
run used `6.18.66-00093-gda2d71f74943-dirty`.

## Limits

- This is the **downstream gen4m driver** (454k lines forward-ported from 4.14),
  not an upstream MediaTek driver. It is not suitable for upstream submission in
  this form.
- The modules must match the exact kernel vermagic. Rebuilding the kernel
  requires rebuilding all five modules.
- Firmware is deliberately not committed: it is extracted from the owner's ROM.
  The modules are not committed either, but they are built from the
  forward-ported sources, not extracted from the ROM. The DMA patch and build
  notes are in `kernel-patches/wifi/`.
- The setup is not persistent. `/run` is volatile and the rootfs remains
  `ro,noload`; after a reboot the modules, firmware and WPA configuration are
  gone until the bootstrap is repeated.
- Bluetooth was not validated. The Wi-Fi bring-up loads `btif.ko` and
  `wmt_drv.ko`, and CONNSYS/WMT initialization succeeds, but no BT stack, HCI
  transport or pairing test was run. Do not read the Wi-Fi result as a BT
  result.
- No credentials, SSID, MAC addresses or device identifiers are published.

## Relation to the repository

The port itself, its build fixes and the module layout are described in
[`WIFI-PORT-GEN4M.vi.md`](WIFI-PORT-GEN4M.vi.md). That document used to say the
driver had never run; this report is the hardware validation that closes that
gap. The mainline limitation described in
[`WIFI-MAINLINE.vi.md`](WIFI-MAINLINE.vi.md) is unchanged.
