# Forward-port driver WiFi MediaTek gen4m: Android 4.14 -> mainline Linux 6.18

May: Xiaomi Redmi 9 "lancelot" / MT6769T (Helio G80) / CONNAC gen1
Server lam viec: `ctdagent`, thu muc `~/wifi-port/`

## TRANG THAI: BUILD SACH + DA CHAY TREN MAY THAT.

5 file `.ko`, 0 loi compile, 0 symbol chua giai quyet. Da nap ca 5 module cung
firmware trich tu ROM va xac minh runtime: scan, WPA2 association, DHCP, ping
gateway va SSH qua `wlan0`. Chi tiet va hash module:
[`WIFI-GEN4M-RUNTIME.md`](WIFI-GEN4M-RUNTIME.md).

Day van la driver downstream, khong phai mainline, va khong song sot qua reboot
(rootfs `ro`, moi thu nam trong `/run`).

---

## 0. Tom tat mot dong

454.100 dong driver downstream 4.14 chay duoc qua compiler cua 6.18 sau **13
vong build**, bang cach sua **27 file nguon** + mot lop compat force-include +
mot module shim ~150 dong. Duong di tu 188 loi -> 0. Sau do da chay tren may
that: WiFi len, ket noi WPA2, DHCP, ping va SSH deu OK.

---

## 1. Ba ket luan lam thay doi quy mo cong viec (tim ra trong 30 phut dau)

### 1.1. KHONG can port `conninfra` — bot 16.289 dong

`gen4m/Makefile` chi bat `CFG_SUPPORT_CONNINFRA=1` trong nhanh `SOC3_0`
(CONNAC2x, MT6885 tro len). Voi CONNAC gen1 tren MT6768 thi
`CFG_SUPPORT_CONNINFRA=0` va driver di duong `common/` (WMT/STP).
=> `conninfra/` da duoc copy nhung **khong nam trong build**.

### 1.2. NGUOC LAI, phai port them mot cay thu tu: `btif` — cong them 9.397 dong

Day la thu bat ngo lon nhat va la "buc tuong" duy nhat that su xuat hien.

`lancelot_defconfig` co `CONFIG_MTK_BTIF=y`, va `wmt_ic_soc.c` ep
`_wmt_soc_mode_ctrl(MTKSTP_BTIF_FULL_MODE)`. Nghia la **duong truyen vat ly
giua AP va CONNSYS la BTIF, khong phai UART**. Mainline khong co driver BTIF
cua MediaTek (chuoi `mediatek,mtk-btif` trong `8250_of.c` chi la binding
8250 thuong, khong phai BTIF co DMA ma STP can). Thieu BTIF thi WMT khong
noi chuyen duoc voi chip -> WiFi khong the bat.

May man: `drivers/misc/mediatek/btif/` chi co 9.397 dong va port rat de
(8 loi, tat ca deu co hoc).

### 1.3. Cau hinh build chinh xac — doc thang tu Makefile cha downstream, khong doan

`drivers/misc/mediatek/connectivity/Makefile` dat san:

```
export CONFIG_MTK_COMBO_WIFI_HIF = axi     # AXI, KHONG phai pcie/sdio
export MTK_COMBO_CHIP  = CONNAC
export WLAN_CHIP_ID    = 6768
export MTK_ANDROID_WMT = y
export MTK_ANDROID_EMI = y
export ADAPTOR_OPTS    = CONNAC
export WIFI_IP_SET     = 1
export WIFI_ECO_VER    = 1
```

---

## 2. Ket qua: 5 module

| Module | Kich thuoc | Nguon | Vai tro |
|---|---|---|---|
| `btif.ko` | 389 KB | `btif/` (moi them) | Truyen dan AP <-> CONNSYS (BTIF + AP-DMA) |
| `wifiport_shim.ko` | 35 KB | `shim/` (tu viet) | Thay `connadp` cua MediaTek: stub cho API kernel MTK-only |
| `wmt_drv.ko` | 2,9 MB | `common/` | WMT/STP core, `/dev/stpwmt`, `/dev/wmtdetect`, bat nguon CONNSYS |
| `wmt_chrdev_wifi.ko` | 68 KB | `wlan/adaptor/` | `/dev/wmtWifi` (nut bat/tat WiFi) |
| `wlan_drv_gen4m.ko` | 7,4 MB | `wlan/core/gen4m/` | Driver WiFi that, dang ky cfg80211 |

Tat ca `.ko` trong bang tren duoc build tu source da port, khong phai blob
trich tu ROM. Chi firmware moi lay tu ROM. Ban chay tren may that dung
`wlan_drv_gen4m-dma.ko` — cung source, `AXI_CFG_PREALLOC_MEMORY_BUFFER=0`;
patch nam o `kernel-patches/wifi/`.

Quan he phu thuoc do `modinfo` bao (khong phai suy doan):

```
btif.ko            -> (khong)
wifiport_shim.ko   -> (khong)
wmt_drv.ko         -> btif, wifiport_shim
wmt_chrdev_wifi.ko -> wmt_drv
wlan_drv_gen4m.ko  -> wmt_drv, wifiport_shim, wmt_chrdev_wifi
```

`vermagic: 6.18.0-gc75a6bdd2a48-dirty SMP preempt mod_unload aarch64` — khop
kernel dang chay.

Tat ca deu la **module ngoai cay**. Khong mot dong nao duoc them vao
`~/linux-618`. `~/ksrc` va `~/rom` chi doc.

---

## 3. Tien do theo tung vong build — SO LIEU THAT (`grep -c 'error:'`)

| Vong | Loi compile | Viec da lam giua hai vong |
|---:|---:|---|
| r1 | **188** | (lan build dau tien) |
| r2 | **264** | cap 129 header MediaTek + tat `-Werror` -> nhieu file di xa hon nen lo them loi |
| r3 | **130** | them `shim/include/port_compat.h` (force-include) |
| r4 | **61** | proc_ops, RPS, netdev/napi, class_create, tty, thermal, alarmtimer |
| r5 | **3** | toan bo `cfg80211_ops` + `station_parameters` + `-DCONFIG_MACH_MT6768` |
| r6 | **0** | het loi compile -> chuyen sang giai doan link |
| r7 | 4 | (them cay `btif`) |
| r8 | 8 | stub `mtk-gic-extend.h` |
| r9 | 2 | `.remove` void, `dma_zalloc_coherent`, `timespec64` |
| r10 | 0 comp / 1 link | bo header BTIF bi trung trong shim (dang che ban that) |
| r11-r12 | **0 / 0** | `sched_setscheduler` -> `sched_set_fifo_low` |
| r13 | **0 / 0** | sau khi doi consys tu clock sang power domain |

Song song, giai doan link:

| Do | So symbol |
|---|---:|
| Tong symbol ngoai ma 5 module can | 381 |
| Kernel khong export (truoc khi sua `.config`) | 252 |
| — trong so do, CO trong vmlinux, chi bi `CONFIG_TRIM_UNUSED_KSYMS` cat | **221** |
| — that su KHONG ton tai trong mainline | **31** |
| Con lai sau khi lam shim + port BTIF | **0** |

---

## 4. Cac nhom loi va cach xu ly (kiem chung bang thuc te, khong tin du doan)

### 4.1. Du doan ban dau: cai nao DUNG, cai nao SAI

| Du doan ban dau | Thuc te |
|---|---|
| `set_fs()`/`get_ds()` bi xoa o 5.10 | **DUNG** nhung nho — gen4m da co san `kal_do_gettimeofday`/`get_ds` compat rieng; chi can macro no-op |
| `ioremap_nocache` -> `ioremap` | **DUNG** — dung 9 loi |
| `file_operations` -> `proc_ops` | **DUNG** — 17 loi, 21 struct o 6 file |
| `timer_setup`/`from_timer` doi ten | **DUNG** — `from_timer` -> `timer_container_of` (v6.16), `del_timer[_sync]` -> `timer_delete[_sync]` (v6.15) |
| `strlcpy` -> `strscpy` | **DUNG** nhung khong loi nao — code khong dung `strlcpy` |
| cfg80211/mac80211 **la nhom lon nhat va kho nhat** | **SAI** — chi ~33 loi, xep thu 2. Nhom lon nhat that su la `struct timeval` |
| symbol MediaTek-only phai stub | **DUNG** — nhung chi 31 cai, khong phai hang tram |

### 4.2. Nhom lon nhat khong ai du doan: `struct timeval` (~111 loi)

`struct timeval` bi xoa khoi kernel o v5.6 (viec y2038). Rieng
`hif_pdma.h:369` (`struct timeval rTs;` trong mot struct duoc include khap
noi) sinh **91 loi**, cong 20 cho khac.

Xu ly bang mot dinh nghia trong `port_compat.h`, `tv_sec` dung `time64_t`
(an toan 2038, khac ban goc 32-bit):
```c
struct timeval { time64_t tv_sec; long tv_usec; };
static inline void port_do_gettimeofday(struct timeval *tv)
{ struct timespec64 ts; ktime_get_real_ts64(&ts);
  tv->tv_sec = ts.tv_sec; tv->tv_usec = ts.tv_nsec / 1000; }
```

### 4.3. cfg80211 — thay doi lon nhat la MLO (Multi-Link Operation, v6.0+)

Gan nhu moi op deu duoc them `link_id` hoac `radio_idx`. **CONNAC gen1 khong
ho tro MLO**, nen tham so nay luon la 0/link don va bo qua duoc an toan.
Diem may man: gen4m goi cfg80211 qua mot lop wrapper `mtk_cfg_*` (chi lam
nhiem vu chon AIS hay P2P), nen chi phai sua chu ky o day — **khong dong vao
logic that trong `mtk_cfg80211_*` / `mtk_p2p_cfg80211_*`**.

| Op | Thay doi |
|---|---|
| `add_key`/`get_key`/`del_key`/`set_default_key`/`set_default_mgmt_key` | them `int link_id` |
| `stop_ap`, `set_bitrate_mask` | them `unsigned int link_id` |
| `start_radar_detection`, `tdls_mgmt` | them `int link_id` |
| `set_wiphy_params`, `set_tx_power` | them `int radio_idx` (v6.16 multi-radio) |
| `get_tx_power` | them `int radio_idx, unsigned int link_id` |
| `change_beacon` | `struct cfg80211_beacon_data *` -> `struct cfg80211_ap_update *` |
| `mgmt_frame_register` | **bi xoa** (v5.8) -> `update_mgmt_frame_registrations` |

Rieng `mgmt_frame_register` khong phai doi ten don thuan: API cu goi mot lan
cho moi `frame_type` kem co `reg`; API moi truyen mot bitmask stype duy nhat.
Da viet lop dich nguoc, giai bitmask ra dung 2 lan goi (PROBE_REQ va ACTION —
hai loai duy nhat gen4m quan tam) nen **hanh vi khong doi**.

`struct station_parameters`: `ht_capa`/`vht_capa`/`supported_rates[_len]`
chuyen vao `params->link_sta_params` (v6.0) — 28 cho trong `gl_cfg80211.c`.

### 4.4. Cac nhom con lai

| Nhom | Thay doi | Ghi chu |
|---|---|---|
| procfs | `proc_create()` nhan `struct proc_ops` (v5.6) | 21 struct, doi ten truong `.open`->`.proc_open`... |
| netdev | `netif_napi_add()` bo `weight` (v6.1); `netif_rx_ni`->`netif_rx` (v5.18) | |
| driver model | `platform_driver.remove` tra ve `void` (v6.11); `class_create()` bo `owner` (v6.4) | 3 + 6 cho |
| tty ldisc | `.magic` xoa, `.num` them; `tty_register_ldisc(&ops)`; `tty_unregister_ldisc()` tra ve void; `.ioctl` bo `struct file*`; `.receive_buf` doi sang `const u8 *fp, size_t`; `.read` them `cookie/offset` | `stp_uart.c` |
| thermal | `thermal_zone_of_device_ops` -> `thermal_zone_device_ops`; `devm_thermal_zone_of_sensor_register` -> `devm_thermal_of_zone_register` (v6.1) | |
| alarmtimer | callback tra ve `void` (khong con `enum alarmtimer_restart`) | 3 cho |
| mm | `vma->vm_flags` thanh read-only (v6.3) -> `vm_flags_clear()` | |
| module | `MODULE_SUPPORTED_DEVICE()` xoa (v5.12); `MODULE_IMPORT_NS()` doi sang string literal (v6.13) | |
| sched | `sched_setscheduler()` khong con export -> `sched_set_fifo_low()` (v5.9) | `mtk_btif.c` |
| arm64 dma | `__dma_flush_area`/`__dma_unmap_area` la ham noi bo cua arch | vung la coherent DMA nen khong can maintain cache tay |
| misc | `list_sort` cmp them `const`; `dma_zalloc_coherent` xoa (v5.0); `<stdarg.h>`->`<linux/stdarg.h>`; `ktime_to_timespec`->`ktime_to_timespec64` | |

### 4.5. Ba cho da CHU DONG VO HIEU HOA (khong phai sua, ma bo)

Ghi ro vi day la mat mat that:

1. **RPS map (`kalSetRpsMap`)** — `struct netdev_rx_queue`, `struct rps_map`,
   `RPS_MAP_SIZE`, `rps_needed` la noi bo cua `net/core`, driver khong con
   dat duoc. **Chi la toi uu hieu nang RX, khong anh huong chuc nang.**
2. **fb blank notifier (`FB_EVENT_BLANK`)** — fbdev bo notifier nay. Driver
   dung no de ha muc perf khi tat man hinh. **Mat mot chut tiet kiem pin.**
3. **`mt_irq_dump_status()`** — chi in trang thai GIC khi debug. Vo hai.

---

## 5. Lop shim: 31 symbol MediaTek-only

`shim/shim_stub.c` (~150 dong) thay cho module `connadp` cua downstream. Moi
ham deu co nhan muc do rui ro:

| Nhom symbol | Muc do | Ghi chu |
|---|---|---|
| `connectivity_export_clk_buf_ctrl` (XO_WCN) | **DA CAI DAT THAT** | Xem 5.1 duoi |
| `wifi_irq` | [VO HAI] | Da kiem tra ky: `wifi_irq` **chi** dung o duong SDIO EINT (`mtk_wcn_cmb_sdio_eirq_handler_stub`), khong lien quan AXI. IRQ du lieu that cua WiFi do `axi.c:1048` lay bang `irq_of_parse_and_map(node, 0)` tu node `mediatek,wifi` — DTS da cung cap (`GIC_SPI 285`). |
| `connectivity_export_pmic_set_register_value`, `..._upmu_set_reg_value` | **[CAN LAM]** | Dat dien ap CONNSYS. Mainline: regulator framework tu DTS. Downstream ghi thang thanh ghi PMIC. |
| `connectivity_export_gpio_get_tristate_input` | **[CAN LAM]** | Doc chan xac dinh bien the phan cung; tra `-1` = "khong biet" -> driver dung mac dinh |
| `connectivity_export_show_stack`, `..._dump_thread_state`, `..._dump_gpio_info`, `..._clk_buf_show_status_info` | [VO HAI] | Chi debug/log |
| `connectivity_export_mmc_io_rw_direct`, `wmt_export_mtk_wcn_cmb_sdio_*`, `mtk_wcn_cmb_sdio_pm_*` | [VO HAI] | Nhanh SDIO. May nay dung AXI -> khong bao gio duoc goi |
| `wmt_export_platform_bridge_register/unregister` | [VO HAI] | Cau noi WMT <-> thermal/coredump MTK |
| `topo_ctrl_get_nr_clusters`, `update_userlimit_cpu_freq` | [VO HAI] | Boost CPU khi throughput cao |

12 symbol `mtk_wcn_btif_*` / `mtk_btif_exp_*` **khong stub** — da port that
tu cay `btif`.

### 5.1. XO_WCN: khong stub, da viet lai that

Day la thu duy nhat trong danh sach "khong ton tai trong mainline" ma khong
the bo qua: CONNSYS can dong ho 26 MHz tu clock buffer XO_WCN cua PMIC.
Mainline **hoan toan khong co driver clock-buffer cua MediaTek** (da tim:
khong co gi trong `drivers/clk/mediatek/`, `drivers/soc/mediatek/`,
`drivers/mfd/mt6358*`), nen khong co API nao de chuyen sang. Phai lam lai
tay dung chuoi ghi ma downstream lam.

Doc ra tu
`ksrc/.../base/power/clkbuf_v1/mt6768/mtk_clkbuf_hw.c :: clk_buf_ctrl_internal()`
va bang thanh ghi `include/linux/mfd/mt6358/registers.h`:

- PMIC cua lancelot la **MT6358** (xac nhan tu `mt6769t-xiaomi-common.dtsi:14`
  `#include "mt6358.dtsi"`), treo sau PMIC-wrapper `pwrap@1000d000`.
- XO_WCN = **XO_EXTBUF2**, trong thanh ghi `DCXO_CW00` offset `0x788`
  (cap SET/CLR o `0x78a` / `0x78c`):
  - `XO_EXTBUF2_MODE` bit [4:3] — dat 0 = phan mem dieu khien
  - `XO_EXTBUF2_EN_M` bit 5 — 1 = bat
- pwrap `DCXO_ENABLE` (MMIO offset `0x190`), bit 1 `DCXO_CONN_ENABLE` bat
  che do phan cung tu dong — **phai xoa** thi bat bang phan mem moi co hieu luc.

Bang chung day la buoc bat buoc chu khong phai toi uu:
`mtk_clkbuf_hw.c:120` dat `CLK_BUF2_STATUS = CLOCK_BUFFER_SW_CONTROL` cho
mt6768 — tuc XO_WCN **thuc su** do phan mem dieu khien tren dong chip nay.

Cai dat trong `shim/shim_stub.c`: lay regmap cua PMIC qua
`dev_get_regmap(pwrap_dev, NULL)` (giong cach `drivers/mfd/mt6397-core.c`
lam), roi `regmap_write()` vao cac thanh ghi SET/CLR.

Vi khong thu duoc tren phan cung, buoc nay co **module parameter** de tat:
```sh
modprobe wifiport_shim xo_wcn_enable=0    # neu nghi buoc ghi PMIC lam treo may
```

---

## 6. Thay doi `.config` cua kernel — DA LAM, DA BUILD LAI

Ban goc luu tai `~/wifi-port/config.backup-before-port`. Dung 4 thay doi:

```
-CONFIG_TRIM_UNUSED_KSYMS=y          +# CONFIG_TRIM_UNUSED_KSYMS is not set
-# CONFIG_CFG80211_WEXT is not set   +CONFIG_CFG80211_WEXT=y
                                     +CONFIG_WEXT_CORE=y   (keo theo)
                                     +CONFIG_WEXT_PROC=y   (keo theo)
                                     +CONFIG_COMPAT_NETLINK_MESSAGES=y (keo theo)
```

Ly do:

- **`TRIM_UNUSED_KSYMS=y`** cat bo `EXPORT_SYMBOL` cua moi thu khong duoc
  module trong cay dung. No mot minh gay ra **221/252** symbol chua giai
  quyet — ke ca nhung thu co ban nhu `free_irq`, `regulator_enable`,
  `wakeup_source_register`. **Bat buoc phai tat khi dung module ngoai cay.**
  `Module.symvers` tu 74 KB -> 919 KB, so symbol export tu 1.069 -> 15.573.
- **`CFG80211_WEXT=y`** cho `wireless_send_event` — gen4m van dung Wireless
  Extensions.

**Kernel DA build lai**, `Image` moi tai `~/linux-618/arch/arm64/boot/Image`
(33,8 MB, 08:28). Kernel release string khong doi
(`6.18.0-gc75a6bdd2a48-dirty`) nen module khop vermagic — nhung
**van PHAI flash Image moi**, vi Image cu khong export du symbol.

Mot dieu **khong** bat duoc: `CONFIG_WEXT_PRIV` la symbol an, chi `select`
duoc tu Kconfig cua driver trong cay. Driver ngoai cay khong bat duoc.
`gl_wext.c` da co san `#ifdef CONFIG_WEXT_PRIV` nen tu dong bo phan
`iwpriv`. Muon co lai: them mot dong `select WEXT_PRIV` vao
`net/wireless/Kconfig`.

---

## 7. DTS: `~/wifi-port/mt6769t-lancelot-connsys.dtsi` — DA VIET, DA COMPILE THU

Da build thanh DTB that bang `scripts/dtc` ghep voi
`mt6769t-xiaomi-lancelot-tianma-ktd.dts` -> **0 loi**, chi con cac warning
von co san cua `mt6768.dtsi` mainline. Da xoa file test khoi
`~/linux-618` sau khi thu (cay kernel sach).

Ba node + hai vung nho danh rieng, so lieu lay tu
`ksrc/.../dts/mediatek/mt6768.dts`:

| Node | compatible | Dia chi |
|---|---|---|
| `btif@1100c000` | `mediatek,btif` | BTIF core `0x1100c000`, AP-DMA TX `0x11000b80`, RX `0x11000c00`; IRQ 133/115/141; clock `CLK_INFRA_BTIF`, `CLK_INFRA_AP_DMA` |
| `consys@18002000` | `mediatek,mt6768-consys` | 10 vung `reg` (thu tu la BAT BUOC — `mt6768.c` goi `of_iomap(node, N)` theo dung chi so); IRQ 284 (BGF), 78 (WDT), 287 (conn2ap sw) |
| `wifi@18000000` | `mediatek,wifi` | `0x18000000` size `0x100000` (khop voi con so da biet), IRQ 285 |
| `consys-reserve-memory` | `mediatek,consys-reserve-memory` | 4 MiB, can hang 16 MiB — noi firmware CONNSYS chay |
| `wifi-reserve-memory` | `shared-dma-pool` | 3 MiB — TX/RX ring cua PDMA |

### 7.1. Khac biet quan trong nhat: CONN la POWER DOMAIN, khong phai clock

```
downstream:  clocks = <&scpsys SCP_SYS_CONN>;   clock-names = "conn";
mainline  :  power-domains = <&spm MT6768_POWER_DOMAIN_CONN>;
```

MediaTek downstream lo power domain CONN ra **gia dang mot "clock"**, va
`mt6768.c` bat CONNSYS bang `clk_prepare_enable(clk_scp_conn_main)`. Mainline
mo hinh hoa dung ban chat (`power-domain@MT6768_POWER_DOMAIN_CONN` da co san
trong `mt6768.dtsi` dong ~1038).

=> Da sua that trong `common/common_main/platform/mt6768.c`:
`devm_clk_get(dev,"conn")` -> `pm_runtime_enable()`;
`clk_prepare_enable()` -> `pm_runtime_get_sync()`;
`clk_disable_unprepare()` -> `pm_runtime_put_sync()`.

Luu y: `mt6768.dtsi` mainline khong dat nhan cho node `soc`, nen file dtsi
dung `&{/soc}` (duong dan tuyet doi) thay vi `&soc`.

---

## 8. Firmware

Moi thu di qua `request_firmware()` voi **ten file tran** -> chi can do het
vao `/lib/firmware/`, khong can thu muc con.

Ten file WiFi duoc driver ghep tai
`gen4m/chips/connac/connac.c:153`:
```
"%s_%u%s_%u.bin"  <- "WIFI_RAM_CODE_soc1_0", CFG_WIFI_IP_SET=1, flavor="a", eco=1
              => WIFI_RAM_CODE_soc1_0_1a_1.bin
```
Khop **chinh xac** file co san trong `~/rom/wififw/`. Day la xac nhan doc lap
rang `chips/connac` (CONNAC gen1) dung la chip cua may nay.

Da dong goi: `WIFI_RAM_CODE_soc1_0_1a_1.bin`, `soc1_0_ram_wifi_1a_1_hdr.bin`,
`soc1_0_ram_bt_1a_1_hdr.bin`, `soc1_0_ram_mcu_1a_1_hdr.bin`,
`soc1_0_patch_mcu_1a_1_hdr.bin`, `wifi.cfg`, `WMT_SOC.cfg`.

---

## 9. Goi cai dat

`~/wifi-port/wifi-port-modules-6.18.0-gc75a6bdd2a48-dirty.tar.gz` (4,9 MB)

**Goc tarball la `usr/`** — da kiem tra: `tar tzf ... | grep -c '^lib/'` = 0.
(Goc `lib/` se pha symlink `/lib -> usr/lib` cua Debian.)

```
usr/lib/modules/6.18.0-gc75a6bdd2a48-dirty/extra/{wifiport_shim,btif,wmt_drv,wmt_chrdev_wifi,wlan_drv_gen4m}.ko
usr/lib/firmware/{WIFI_RAM_CODE_soc1_0_1a_1.bin, soc1_0_*.bin, wifi.cfg, WMT_SOC.cfg}
```

Goi nay chua `wlan_drv_gen4m.ko` (ban build thuong). Ban da xac minh runtime dung
`wlan_drv_gen4m-dma.ko` (prealloc=0), khong phai module trong tarball nay. Xem
`WIFI-GEN4M-RUNTIME.md` va patch DMA o `kernel-patches/wifi/`.

### Thu tu nap module (bat buoc theo dung thu tu nay)

```sh
depmod -a                      # sau khi giai nen
modprobe wifiport_shim         # phai truoc: cung cap connectivity_export_*
modprobe btif                  # phai truoc wmt_drv: cung cap mtk_wcn_btif_*
modprobe wmt_drv               # tao /dev/stpwmt, /dev/wmtdetect
modprobe wmt_chrdev_wifi       # tao /dev/wmtWifi
modprobe wlan_drv_gen4m        # driver WiFi
echo 1 > /dev/wmtWifi          # bat nguon WiFi -> tai firmware -> tao wlan0
```

(`modprobe` tu giai thu tu theo `depends`; danh sach tren la de doc log tung
buoc mot khi go loi.)

---

## 10. Con bao xa nua — danh gia trung thuc

### Da xong
- Compile: **xong hoan toan**, 0 loi, 0 warning.
- Link: **xong hoan toan**, 0 symbol chua giai quyet.
- DTS: **da viet va compile thu thanh cong**.
- Firmware: ten file da khop, da dong goi.
- Kernel `.config` + build lai: **xong**.

### Chua xong — va day moi la phan kho
Compile sach **khong** co nghia la chay duoc. Nhung viec sau khong compiler
nao bao loi ho duoc, va deu phai thu tren may that:

1. **XO_WCN** — da viet lai that (muc 5.1) nhung **chua bao gio duoc chay**.
   Do la ba lan ghi thanh ghi PMIC/pwrap suy ra tu doc code downstream. Neu
   sai thi hoac WiFi khong len, hoac (xac suat thap) treo may.
   Co `xo_wcn_enable=0` de tat. **Rui ro so 1.**
2. **Dien ap PMIC** — hai ham `connectivity_export_*pmic*` van la stub. Neu
   bootloader/LineageOS chua bat san regulator cho CONNSYS thi phai them
   `regulator` vao node consys trong DTS. **Rui ro so 2.**
3. **Power domain CONN qua runtime PM** — da doi tu `clk_prepare_enable()`
   sang `pm_runtime_get_sync()`. Dung ve nguyen tac, nhung chua chay bao gio.
   **Rui ro so 3.**
4. **EMI MPU** — vung nho CONNSYS phai duoc EMI MPU cho phep chip truy cap.
   Downstream lam viec nay qua `mt_emi_api.h` (`emi_mpu_set_region_protection`)
   ma mainline khong co. Hien chua dung den; neu bootloader da dat san thi
   khong sao, neu chua thi CONNSYS se bi chan truy cap DRAM.

Ngoai ra chua kiem chung duoc: handshake tai firmware qua WMT/STP, va toan bo
duong du lieu PDMA.

### Uoc luong
Phan da lam la phan **do luong duoc** (co so loi de dem, co symbol de dem) —
va no da xong het.
Phan con lai la phan **khong do luong duoc truoc** — phai boot len, doc
dmesg, sua, boot lai. Uoc chung: neu bon rui ro tren deu la "them dong DTS +
noi lai vai ham" thi con **1-2 buoi**. Neu CONNSYS im lang khong bao gi
trong dmesg thi co the lau hon nhieu, vi kenh doc log duy nhat la
`/sys/fs/pstore/console-ramoops` sau khi boot lai vao LineageOS.

### Viec lam ngay tiep theo (theo thu tu)
1. Ghep `mt6769t-lancelot-connsys.dtsi` vao DTS lancelot, build lai DTB.
2. Flash `Image` moi (bat buoc — Image cu khong export du symbol) + DTB moi.
3. Giai nen tarball vao rootfs, `depmod -a`.
4. `modprobe wifiport_shim` roi doc dmesg: phai thay `XO_WCN BAT`. Neu treo
   -> boot lai, `modprobe wifiport_shim xo_wcn_enable=0`.
5. `modprobe btif` -> `modprobe wmt_drv`. Doc dmesg xem consys probe co chay
   khong, `pm_runtime_get_sync(conn)` co tra ve 0 khong.
6. `modprobe wmt_chrdev_wifi wlan_drv_gen4m`, roi `echo 1 > /dev/wmtWifi`.
   Doc dmesg xem co dong `loader firmware ... ok` khong.

---

## 11. Ha tang / vi tri file

```
~/wifi-port/
  Kbuild                       # do minh viet; giu nguyen Makefile con cua MTK, chi export bien
  build.sh                     # make -C ~/linux-618 M=~/wifi-port ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
  logs/build-r*.log            # log day du 13 vong
  logs/kernel-rebuild.log
  config.backup-before-port    # .config truoc khi sua
  mt6769t-lancelot-connsys.dtsi
  wifi-port-modules-<ver>.tar.gz
  shim/
    include/port_compat.h      # lop compat, force-include vao MOI file
    include/*.h                # 129 header MediaTek copy tu ksrc
    include/linux/irqchip/mtk-gic-extend.h   # stub
    shim_stub.c                # 31 symbol MTK-only
    fix_procops.py, fix_round4.py, fix_round5.py, fix_round6.py  # cac script sua hang loat, de doc lai
  btif/ common/ conninfra/ wlan/   # ban copy; conninfra KHONG build
```

**27 file nguon** da sua so voi ban goc downstream (so bang `cmp` tung file
voi `~/ksrc`, khong phai uoc):

```
btif/common/{btif_dma_plat.c, mtk_btif.c, inc/mtk_btif.h}
common/common_detect/wmt_detect.c
common/common_main/linux/{fw_log_wmt,stp_sdio,stp_uart,wmt_alarm,wmt_dbg,wmt_dev,wmt_proc_dbg,wmt_user_proc}.c
common/common_main/platform/{mt6768,mtk_wcn_consys_hw}.c
common/debug_utility/connsys_debug_utility.c
wlan/adaptor/{fw_log_wifi,wmt_cdev_wifi}.c
wlan/core/gen4m/os/linux/{gl_cfg80211,gl_init,gl_kal,gl_p2p,gl_p2p_kal,gl_proc}.c
wlan/core/gen4m/os/linux/hif/{axi/axi.c, common/kal_pdma.c}
wlan/core/gen4m/os/linux/include/{gl_cfg80211.h, gl_kal.h}
```

Rang buoc an toan da giu: khong dung den dien thoai; `~/ksrc` va `~/rom` chi
doc; `~/linux-618` chi doi `.config` (co backup, co ghi ro) va khong co file
nguon nao cua driver duoc them vao.
