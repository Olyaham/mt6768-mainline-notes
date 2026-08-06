# WiFi tren kernel mainline cho Redmi 9 (lancelot / MT6768)

Ngay khao sat: 2026-08-05.
Cay nguon doi chieu: `~/linux-618` tren **ctdagent** (mt6768-mainline/linux, nhanh 6.18,
commit `c75a6bdd2 "fixup! pmdomain: mediatek: add support for mt6768"`, Makefile VERSION=6
PATCHLEVEL=18 SUBLEVEL=0).
Cay downstream doi chieu: `~/ksrc/android_kernel_xiaomi_mt6768-210ab80b747a65c0a47c0ac59f117e6201fe2374`
tren ctdagent (kernel 4.14 cua Xiaomi, co ca `lancelot_defconfig` va `lancelot.dts`).

**Chi doc, khong sua gi trong hai cay nguon nay.**

---

## 0. TL;DR

- **Mainline 6.18 KHONG co driver nao chay duoc WiFi tich hop cua MT6768.** Ho `mt76` co
  4 chip WiFi-trong-SoC nhung deu la SoC router (mt7628, mt7603e, mt7622, mt7981/mt7986).
  Khong co compatible string nao khop, va DTS `mt6768.dtsi` mainline cung **khong he co node
  WiFi** de bind.
- Chua ai dua WiFi CONNAC tich hop cua dong smartphone MediaTek (MT6765/MT6768/MT6785) len
  mainline. Wiki postmarketOS ghi thang cho MT6768: WiFi = **Broken**, ly do
  "MediaTek connsys is not supported by the mainline". Patchwork linux-wireless: **0 patch**
  nao nhac den mt6768.
- Port tu downstream la viec rat lon: rieng `gen4m` da **~454.000 dong** code, cong ngan xep
  `connectivity/common` (WMT/STP/BTIF) **~74.800 dong** va `conninfra` **~16.300 dong**.
  Tong **~545.000 dong**, so voi ca ho `mt76` trong mainline chi **~63.000 dong**.
- **Duong kha thi nhat trong thoi gian hop ly: USB WiFi qua OTG.** Va cai chan hien nay
  **khong phai FUSB303** - cay mainline nay da co san co che `mediatek,software-role-switch`
  cua `phy-mtk-tphy`, chi can them `role-switch-default-mode = "host"` (hoac ghi
  `/sys/class/usb_role/*/role`) la doi duoc sang host, khong can driver Type-C nao ca.
  FUSB303 chi can neu muon cam/rut tu dong nhan huong.
- **Khong nen viet driver FUSB303 de lay WiFi.** No khong lam WiFi chay; no chi lam viec
  auto-detect huong cong. Neu van muon: FUSB303 la chip CC-logic thuan (khong PD PHY), ban
  mau gan nhat trong mainline la `drivers/usb/typec/wusb3801.c` (435 dong), **khong phai**
  `fusb302.c` (1855 dong, TCPM/PD).
- **Muc 7 la phan da thuc su lam**: config WiFi USB da bat (`=m`), kernel + module da build,
  tarball module dong an toan (goc `usr/lib/`), va huong dan chuyen host/gadget luc chay.
  Luu y: **KHONG** dat `role-switch-default-mode = "host"` vao DTS — lam vay la mat ca SSH
  lan console vi ca hai deu di qua gadget USB. Chuyen host chi lam luc chay, co hen gio
  tu quay lai.

---

## 1. Mainline 6.18 co driver nao phuc vu WiFi tich hop MT6768 khong?

### 1.1 Kiem ke `drivers/net/wireless/mediatek/`

```
drivers/net/wireless/mediatek/
├── mt7601u/          (USB, 1T1R 2.4GHz - chip roi)
└── mt76/
    ├── mt76_connac*.{c,h}       thu vien CONNAC dung chung (~8.031 dong)
    ├── mt7603/ mt7615/ mt76x0/ mt76x2/ mt7915/ mt7921/ mt7925/ mt7996/
    ├── mt792x*.{c,h}
    └── pci.c sdio.c usb.c mmio.c dma.c ...
```

LOC (dem tren cay 6.18):

| Thanh phan | So dong |
|---|---|
| mt76 core (`*.c`, `*.h` o thu muc goc) | 30.904 |
| mt76_connac lib | 8.031 |
| mt7615 (gom mt7622 SoC + mt7663) | 12.684 |
| mt7921 + mt792x | 11.087 |
| **Ca ho mt76 (uoc luong)** | **~63.000** |

### 1.2 Tat ca compatible string ma mt76 khai

Grep `compatible` trong toan bo `drivers/net/wireless/mediatek/mt76/`:

| File | Compatible | Chip |
|---|---|---|
| `mt7603/soc.c:64` | `mediatek,mt7628-wmac` | MT7628 (SoC router MIPS) |
| `mt7615/soc.c:56` | `mediatek,mt7622-wmac` | MT7622 (SoC router ARM64) |
| `mt7915/soc.c:1293` | `mediatek,mt7981-wmac` | MT7981 (Filogic 820) |
| `mt7915/soc.c:1294` | `mediatek,mt7986-wmac` | MT7986 (Filogic 830) |

Ngoai 4 cai nay, mt76 **khong co** platform/OF driver nao khac. Moi thu con lai bind qua
PCI ID, USB ID hoac SDIO ID.

Trang tai lieu chinh thuc linux-wireless liet ke danh sach chip "SoC (Built-in)" cua mt76
dung y het: MT7603E, MT7628, MT7622, MT7986/MT7981. Khong co chip smartphone nao.

### 1.3 Kien truc cua chung co gan CONNAC cua MT6768 khong?

**Co - gan hon nhieu so voi truc giac ban dau, nhung van khong du de dung lai.**

Bang chung kien truc: node `wmac` cua MT7622 trong mainline (`mt7622.dtsi:723`) va node
`wifi` cua MT6768 trong DTS downstream (`mt6768.dts:3092`) co **cung dia chi va cung kich
thuoc vung MMIO**:

```dts
/* mainline arch/arm64/boot/dts/mediatek/mt7622.dtsi:723 */
wmac: wmac@18000000 {
        compatible = "mediatek,mt7622-wmac";
        reg = <0 0x18000000 0 0x100000>;
        interrupts = <GIC_SPI 211 IRQ_TYPE_LEVEL_LOW>;
        mediatek,infracfg = <&infracfg>;
        power-domains = <&scpsys MT7622_POWER_DOMAIN_WB>;
};

/* downstream arch/arm64/boot/dts/mediatek/mt6768.dts:3092 */
wifi@18000000 {
        compatible = "mediatek,wifi";
        reg = <0 0x18000000 0 0x100000>;
        interrupts = <GIC_SPI 285 IRQ_TYPE_LEVEL_LOW>;
        memory-region = <&wifi_mem>;
};
```

(MT6765 cung y het, `mt6765.dts:1849`, chi khac IRQ 268.)

Va ca hai deu la **CONNAC the he 1**:
- MT7622 duoc `mt7615` phuc vu, ma `mt7615` dung `MT76_CONNAC_LIB`.
- Downstream MT6768 build gen4m voi `MTK_COMBO_CHIP=CONNAC`, `WLAN_CHIP_ID=6768`,
  `CONFIG_MTK_COMBO_WIFI_HIF=axi` (`drivers/misc/mediatek/connectivity/Makefile:44-50`),
  tuc la chip `chips/connac/connac.c` + HIF AXI (`os/linux/hif/axi/axi.c`, 1590 dong).

Driver AXI downstream bind bang `.compatible = "mediatek,wifi"` (`axi.c:119-120`), la
platform driver ten `"wlan"` (`axi.c:142-144`) - dung mo hinh giong het `mt7622_wmac_probe()`
(`mt7615/soc.c:32-45`: `platform_get_irq` + `devm_platform_get_and_ioremap_resource` +
`mt7615_mmio_probe`).

**Nhung cho khac nhau chi tu (day la cho lam hong y tuong "chi can them compatible"):**

1. **Nap firmware.** MT7622 tu nap `mediatek/mt7622_rom_patch.bin` + `mediatek/mt7622_n9.bin`
   ngay trong driver WiFi (`mt7615/mt7615.h:41-42`). MT6768 thi khac han: con MCU cua khoi
   connectivity phai duoc **WMT/STP bat nguon va nap rom patch truoc**
   (`soc1_0_patch_mcu_1a_1_hdr.bin`, `soc1_0_ram_mcu_1a_1_hdr.bin`,
   `soc1_0_ram_wifi_1a_1_hdr.bin`), roi gen4m moi nap `WIFI_RAM_CODE_soc1_0_1a_1.bin`
   qua `connac_fw_dl_ops` (`chips/connac/connac.c:153,283`). Nghia la ngoai driver mac80211
   con phai co mot **driver "connsys"** thay the toan bo WMT/STP tren BTIF.
2. **Ha tang connsys rieng.** MT6768 co node `consys@18002000` compatible
   `mediatek,mt6768-consys` (`mt6768.dts:2113`) voi **10 vung reg** (CONN_MCU_CONFIG,
   TOP_RGU, INFRACFG_AO, SPM, CONN_HIF_ON, CONN_TOP_MISC_OFF, CONN_MCU_CFG_ON,
   CONN_MCU_CIRQ, CONN_TOP_MISC_ON, CONN_HIF_PDMA) va 3 IRQ (BGF_EINT, WDT_EINT,
   conn2ap_sw_irq). MT7622 khong co gi tuong duong - no chi can 1 phandle toi `infracfg`.
3. **Vung nho dat truoc.** MT6768 doi 2 vung reserved-memory: `consys-reserve-memory`
   (4 MB) va `wifi_mem` (3 MB) (`mt6768.dts:343-356`). MT7622 khong dung.
4. **Dung chung silicon voi BT/GPS/FM.** Khoi connectivity MT6768 phuc vu ca WiFi, BT, GPS,
   FM qua cung mot MCU. Do la ly do ton tai cua WMT/STP. MT7622 tach roi.

Ket luan muc 1: **khong co driver san**, nhung MT7622 la ban mau ky thuat gan nhat.

---

## 2. DTS mainline cho MT6768 da co node WiFi/connectivity chua?

**Chua co gi ca.**

Grep tren cay `~/linux-618`:

```
grep -inE "wifi|wlan|wmt|connac|connsys|conn_|btif|consys" \
  arch/arm64/boot/dts/mediatek/mt6768.dtsi \
  arch/arm64/boot/dts/mediatek/mt6769t.dtsi \
  arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-common.dtsi \
  arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-lancelot-*.dts*
```

Ket qua duy nhat trong `mt6768.dtsi`:

```
1038:  power-domain@MT6768_POWER_DOMAIN_CONN {
1039:          reg = <MT6768_POWER_DOMAIN_CONN>;
```

Tuc la mainline **da co power domain cua khoi connectivity** (trong node `scpsys`), nhung
**khong co node WiFi, khong co node consys, khong co reserved-memory cho wifi/consys**.

`mt6768.dtsi` co 88 node co label; toan bo la CPU, clock, pinctrl, iommu, mmc, i2c0-i2c8,
spi0-spi5, uart, usb, display, camera, codec... Khong co gi thuoc ho connectivity.

Cac file DTS lien quan lancelot trong mainline:
- `arch/arm64/boot/dts/mediatek/mt6768.dtsi`
- `arch/arm64/boot/dts/mediatek/mt6769t.dtsi` (13 dong)
- `arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-common.dtsi` (362 dong)
- `arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-lancelot-ktd.dtsi` (29 dong)
- `arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-lancelot-{huaxing,tianma}*.dts{,i}`

---

## 3. Tra cuu Internet: da co ai lam chua?

### 3.1 postmarketOS - nguon ro rang nhat

Trang wiki postmarketOS ve MT6768 (`MediaTek Helio P65 (MT6768)`) ghi:

- Mainline: **partial**
- **WiFi: Broken** - ly do ghi nguyen van: *"MediaTek connsys is not supported by the mainline"*
- **Bluetooth: Broken** - cung ly do
- **USB: Partial** - *"Dual-role is broken, manually switching `dr_mode` works"*

Nguon: https://wiki.postmarketos.org/wiki/MediaTek_Helio_P65_(MT6768)
(trang chan bot bang Anubis; doc qua proxy `https://r.jina.ai/`)

Ngoai ra, blog postmarketOS thang 2025-09 ghi maintainer cua msm8998/mt6763/**mt6768** da
rut lui, cac port nay dang o category `testing` va **khong co nguoi bao tri**.
Nguon: https://postmarketos.org/blog/2025/10/12/pmOS-update-2025-09/

### 3.2 linux-wireless / patchwork

Tim `mt6768` trong patchwork linux-wireless (ca archive):
**"No patches to display"** - khong co bat ky patch nao.
Nguon: https://patchwork.kernel.org/project/linux-wireless/list/?q=mt6768&archive=both

### 3.3 Tai lieu chinh thuc mt76

Danh sach chip mt76 ho tro, muc "SoC (Built-in)": MT7603E, MT7628, MT7622 (5.7+),
MT7986/MT7981 (5.18+). Khong co chip smartphone nao (MT6765/MT6768/MT6785/MT6779).
Nguon: https://wireless.docs.kernel.org/en/latest/en/users/drivers/mediatek.html

### 3.4 Cac du an mainline MT6768

- `github.com/mt6768-mainline` - 4 repo: `u-boot`, `linux`, `downstream-kernel-blobs`,
  `android_kernel_samsung_mt6768`. README cua `linux` chi liet ke thiet bi ho tro
  (Moto G13/23 penangf, va vai may Xiaomi theo panel/backlight), **khong nhac WiFi**.
  Nguon: https://github.com/mt6768-mainline va https://github.com/mt6768-mainline/linux/blob/6.18/README.md
- `gitlab.com/mtk-mainline/mt6768/linux` - mot fork mainline khac cho MT6768/MT6769Z
  (nham vao Volla Phone 22). Khong thay nhac WiFi/CONNAC/mt76.
  Nguon: https://gitlab.com/mtk-mainline/mt6768/linux

### 3.5 Xac nhan phia MediaTek

Repo gen4m out-of-tree do cong dong day len (`xiaomi-mt6789-devs/kernel_mediatek-modules_connectivity_wlan_core_gen4m`)
va repo chinh thuc `mediatek-opensource/vendor-mediatek-kernel_modules-connectivity-wlan-adaptor`
deu la code **downstream Android**, phu thuoc `connectivity/common` (WMT), khong phai
mac80211. MediaTek chua he gui phan nay len upstream.

**Ket luan muc 3: chua ai lam. Khong co code, khong co patch, khong co RFC.**

---

## 4. Ket luan thuc te - cac duong di, xep theo cong suc

### Phuong an A - "Co driver san, chi bat config + them node DTS"

**KHONG TON TAI.** Da chung minh o muc 1 va 2: khong compatible nao khop, khong node nao co.

Neu ai do thu them vao DTS:

```dts
wmac: wifi@18000000 {
        compatible = "mediatek,mt7622-wmac";   /* SAI */
        reg = <0 0x18000000 0 0x100000>;
        ...
};
```

thi `mt7622_wmac_probe()` se ioremap thanh cong (dia chi dung), roi **treo hoac timeout o
buoc doc chip ID / nap firmware**, vi khoi connectivity chua duoc bat nguon va MCU chua co
rom patch - viec ma o downstream do WMT/STP tren BTIF lam. Khong dang thu.

### Phuong an B - Port tu downstream

Hai cach con, ca hai deu la du an lon.

**B1. Bung nguyen gen4m + WMT vao mainline.**

Quy mo (dem tren cay downstream, chi `.c` va `.h`):

| Thanh phan | So file | So dong |
|---|---|---|
| `connectivity/wlan/core/gen4m/include` | 137 | 135.988 |
| `connectivity/wlan/core/gen4m/os` | 84 | 115.664 |
| `connectivity/wlan/core/gen4m/mgmt` | 52 | 82.657 |
| `connectivity/wlan/core/gen4m/nic` | 15 | 34.277 |
| `connectivity/wlan/core/gen4m/common` | 7 | 35.287 |
| `connectivity/wlan/core/gen4m/chips` | 18 | 24.293 |
| `connectivity/wlan/core/gen4m/wlan_service` | 18 | 23.605 |
| `connectivity/wlan/core/gen4m/dvt` | 2 | 2.329 |
| **gen4m tong** | **333** | **~454.100** |
| `connectivity/common` (WMT/STP/BTIF) | 109 | 74.832 |
| `connectivity/conninfra` | 71 | 16.289 |
| **Tong ngan xep** | **~513** | **~545.200** |

So sanh: ca ho `mt76` trong mainline la **~63.000 dong**. gen4m lon gap **~7 lan**.

Phu thuoc cua gen4m vao API kernel 4.14 cua MediaTek:
- Khong dung `mac80211`. gen4m tu cai dat toan bo tang MLME/SME va noi thang len `cfg80211`.
  Toan bo thu muc `mgmt/` (82.657 dong) la stack 802.11 rieng.
- `os/linux/hif/axi/axi.c` phu thuoc `mtk_wcn_consys_*` (API cua `connectivity/common`).
- WMT phu thuoc BTIF driver, `mtk_wcn_stp_*`, `wmt_build_in_adapter.c` moc vao mot dong
  ham noi bo cua platform 4.14 (`connectivity_build_in_adapter.c`).
- Toan bo lop nay chua tung qua review upstream; ve nguyen tac khong bao gio duoc merge
  vao mainline (mainline yeu cau mac80211 cho driver WiFi full-MAC/soft-MAC moi).

**Ket luan B1: khong kha thi. Ke ca chay duoc thi cung la out-of-tree vinh vien, va phai
theo API kernel doi 6.x - ~545k dong code viet cho 4.14.**

**B2. Viet driver mt76 moi cho CONNAC1-SoC + driver connsys.**

Day la duong "dung" ve mat ky thuat. Phai lam:

1. Driver `mediatek,mt6768-consys` (moi, khong co ban mau mainline):
   bat power domain CONN, thao reset, nap `soc1_0_patch_mcu` + `soc1_0_ram_mcu` +
   `soc1_0_ram_wifi` vao MCU, cai dat kenh lenh (thay WMT/STP tren BTIF), quan ly
   coredump/WDT. Uoc luong 2.000-4.000 dong neu viet gon.
2. Them ho tro chip vao `mt7615` (hoac module CONNAC1-SoC moi): dinh nghia reg map,
   `is_mt6768()`, khoi tao WFDMA/PDMA, doc EEPROM tu efuse/NVRAM cua may, nap
   `WIFI_RAM_CODE_soc1_0_1a_1.bin` theo dinh dang FWDL cua CONNAC1.
   Uoc luong 3.000-6.000 dong.
3. Reverse-engineer register map: downstream co san `include/chips/coda/` (chi cho soc3_0,
   **khong co soc1_0**) - tuc la voi soc1_0 phai doc nguoc tu `chips/connac/connac.c` va
   `include/chips/connac.h`.
4. Binding DTS moi + node trong `mt6768.dtsi` + reserved-memory.

**Uoc luong cong suc B2: 3-9 thang cua mot nguoi co kinh nghiem mt76 + kha nang doc
register dump.** Khong phai viec lam trong vai tuan. Va khong co ai khac dang lam de dua vao.

### Phuong an C - USB WiFi qua OTG  ← **KHUYEN NGHI**

Day la duong duy nhat co ket qua trong vai gio den vai ngay.

**Diem quan trong: bai toan khong phai FUSB303.**

Cay `~/linux-618` da co san co che chuyen role bang phan mem, va DTS lancelot da bat no:

```dts
/* mt6768.dtsi:1448 */
usb2: usb@11200000 {
        compatible = "mediatek,mt6768-musb", "mediatek,mtk-musb";
        reg = <0 0x11200000 0 0x1000>;
        interrupts = <GIC_SPI 97 IRQ_TYPE_LEVEL_LOW>;
        phys = <&usb2port0 PHY_TYPE_USB2>;
        dr_mode = "otg";
        usb-role-switch;
        status = "disabled";
};

/* mt6769t-xiaomi-common.dtsi:111-140 */
&usb2 { status = "okay"; ports { port@0 { usb2phy_port: endpoint {
        //remote-endpoint = <&usb_typec>;      <-- da chua cho san cho Type-C
}; }; port@1 { ... }; }; };

&usb2port0 {
        mediatek,software-role-switch;          <-- da bat
        port { phy_sw_ep: endpoint { remote-endpoint = <&usb_phy_ep>; }; };
};
```

Duong di trong kernel:
- `drivers/usb/musb/mediatek.c:118-141` dang ky `usb_role_switch` (`musb_usb_role_sx_set/get`)
  -> sinh ra `/sys/class/usb_role/<dev>/role`, ghi `host`/`device`/`none` duoc.
- `drivers/phy/mediatek/phy-mtk-tphy.c:1271-1273` doc property
  `mediatek,software-role-switch`; neu co thi `u2_phy_software_role_switch_init()`
  (`:893`) doc `usb_get_role_switch_default_mode()` cua node USB, dat role ban dau, roi
  chay `u2_phy_role_switch_work()` (`:863`) poll moi 100 ms de PHY bam theo role switch.
- Vay: **them `role-switch-default-mode = "host";` vao node `&usb2`** la may boot thang
  vao che do host. Hoac giu nguyen roi ghi runtime:
  `echo host > /sys/class/usb_role/*/role`.

Dieu nay khop voi ghi chu cua wiki postmarketOS ve MT6768: *"Dual-role is broken, manually
switching dr_mode works"*.

**Con VBUS 5V?** Hai lua chon:
1. **Hub USB co nguon ngoai (self-powered) hoac cap Y** - khong can may cap dien. Cach nay
   khong doi them driver nao. **Nen thu dau tien.**
2. **Bat boost OTG cua charger.** DTS downstream cho biet duong dieu khien:
   ```dts
   /* lancelot.dts:104-110 */
   &mt_charger {
           reverse-gpio = <&pio 91 0>;
           pinctrl-names = "reverse_high", "reverse_low";
   };
   ```
   Tuc la **GPIO 91** bat che do reverse/boost. Charger tren i2c7 la
   `smb1351-charger@55` (`lancelot.dts:381`, compatible `qcom,smb1351_charger`) - mainline
   **khong** co driver smb1351 (grep toan cay: khong ket qua). Nhung neu VBUS boost that su
   chi la mot chan GPIO thi co the mo phong bang `regulator-fixed` co `gpio = <&pio 91 ...>`
   va gan lam `vbus-supply`. Can do thuc te truoc khi tin.

**Danh gia FUSB303 (cau hoi rieng cua de bai):**

- Chip that: `on,fusb303` tren **i2c7 @ 0x21**, IRQ `&pio 41`
  (`lancelot.dts:362-375`); trung khop voi dmesg `fusb303 7-0021`.
- Driver downstream: `drivers/misc/mediatek/typec/tcpc/tcpc_fusb303.c`, **2.710 dong**,
  viet cho framework TCPC rieng cua MediaTek (`inc/tcpci.h`, `tcpci_notify_typec_state()`,
  `tcpc_device`) - **khong** phai TCPM cua mainline.
- **Register map khac han fusb302** (da doi chieu truc tiep):

  | FUSB303 (downstream `tcpc_fusb303.c:62-75`) | FUSB302 (mainline `fusb302_reg.h:11-161`) |
  |---|---|
  | `0x01 DEVICEID` | `0x01 DEVICE_ID` |
  | `0x02 DEVICETYPE` | `0x02 SWITCHES0` |
  | `0x03 PORTROLE` | `0x03 SWITCHES1` |
  | `0x04 CONTROL`, `0x05 CONTROL1` | `0x04 MEASURE`, `0x06..0x09 CONTROL0..3` |
  | `0x09 MANUAL`, `0x0A RESET` | `0x0A MASK`, `0x0B POWER`, `0x0C RESET` |
  | `0x11 STATUS`, `0x12 STATUS1`, `0x13 TYPE` | `0x40 STATUS0`, `0x41 STATUS1` |
  | `0x14/0x15 INTERRUPT/INTERRUPT1` | `0x42 INTERRUPT`, **`0x43 FIFOS`** |

  Chi co byte 0x01 la trung. Quan trong hon: **FUSB303 khong co `FIFOS`**, tuc la khong co
  BMC PD PHY. No la chip **CC-logic thuan** (DRP/Try.SNK/Try.SRC, phat hien orientation,
  auto-sink), khong lam Power Delivery.

- **Vay ban mau dung trong mainline khong phai `fusb302.c` (1.855 dong, TCPM/PD) ma la
  `drivers/usb/typec/wusb3801.c` (435 dong)** - Willsemi WUSB3801 cung la Type-C port
  controller CC-logic thuan, cung dang ky truc tiep vao `typec` class + `usb_role_switch`,
  khong qua TCPM. Cac ban mau tuong duong khac: `hd3ss3220.c` (464 dong),
  `stusb160x.c` (879 dong).
- Uoc luong viet `fusb303.c` theo khuon `wusb3801.c`: **~400-500 dong**, cong binding YAML.
  Kha thi trong 1-3 ngay neu co datasheet FUSB303B (register map da co day du trong
  `tcpc_fusb303.c` roi, khong can datasheet).
- Patchwork linux-usb: tim `fusb303` -> **"No patches to display"**. Chua ai gui.
  Nguon: https://patchwork.kernel.org/project/linux-usb/list/?q=fusb303&archive=both

**Nhung: khong can FUSB303 de co WiFi.** No chi lam cong tu dong nhan huong cam. Voi muc
tieu "co mang", `role-switch-default-mode = "host"` la du.

### Bang tong ket cong suc

| Phuong an | Kha thi? | Cong suc | Ket qua |
|---|---|---|---|
| A. Bat config + them DTS cho driver san | **Khong** | - | Khong ton tai driver |
| B1. Bung gen4m + WMT vao mainline | **Khong** | ~545k dong port tu API 4.14 | Vinh vien out-of-tree |
| B2. Viet mt76 CONNAC1-SoC + connsys | Ve ly thuyet co | 3-9 thang, ~5k-10k dong moi + RE | Dung chuan, nhung rat lau |
| **C. USB WiFi qua OTG** | **Co** | **Vai gio** (chi sua DTS) | Co mang ngay |
| C+. Them driver fusb303 kieu wusb3801 | Co | 1-3 ngay, ~450 dong | Cong tu nhan huong, khong bat buoc |

---

## 5. Cac buoc cu the (chi ghi ra, KHONG tu sua .config hay DTS)

### 5.1 Phuong an C - USB WiFi qua OTG

**Buoc 1. Sua DTS - them `role-switch-default-mode` vao node USB cua lancelot.**

Trong `arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-common.dtsi`, khoi `&usb2 { ... }`
(dong 111) them:

```dts
&usb2 {
        status = "okay";
        role-switch-default-mode = "host";   /* THEM */
        ports { ... };                        /* giu nguyen */
};
```

Ly do: `u2_phy_software_role_switch_init()` (`drivers/phy/mediatek/phy-mtk-tphy.c:893-932`)
di nguoc endpoint graph tu `usb2port0` -> `usb2`, roi goi `usb_get_role_switch_default_mode()`
tren node do. Neu tra ve `USB_DR_MODE_HOST` thi dat PHY sang `USB_ROLE_HOST` ngay tu dau.

**Luu y:** dat `"host"` co dinh se **mat che do gadget** (mat `adb`/RNDIS qua USB). Neu con
can gadget de debug thi **khong** them property nay, ma doi runtime:

```sh
ls /sys/class/usb_role/            # se thay 1 entry, vd 11200000.usb-role-switch
echo host > /sys/class/usb_role/*/role
```

**Buoc 2. Bat cac config kernel can thiet.** (Chi ghi ra, khong sua `.config`.)

Ha tang USB host cho musb:
```
CONFIG_USB=y
CONFIG_USB_MUSB_HDRC=y
CONFIG_USB_MUSB_MEDIATEK=y
CONFIG_USB_MUSB_DUAL_ROLE=y          # hoac CONFIG_USB_MUSB_HOST
CONFIG_USB_ROLE_SWITCH=y
CONFIG_PHY_MTK_TPHY=y
CONFIG_NOP_USB_XCEIV=y
CONFIG_USB_OTG=y
```

Ha tang WiFi (mac80211):
```
CONFIG_CFG80211=y
CONFIG_MAC80211=y
CONFIG_WLAN=y
CONFIG_WLAN_VENDOR_MEDIATEK=y   (neu dung dongle MediaTek)
CONFIG_WLAN_VENDOR_REALTEK=y    (neu dung dongle Realtek)
```

Driver theo dongle cu the (chon 1, deu la USB nen khong can DTS):

| Dongle | Config | Firmware can |
|---|---|---|
| MT7601U (re, 1T1R 2.4GHz) | `CONFIG_MT7601U=m` | `mediatek/mt7601u.bin` |
| MT7612U / MT7662U (2T2R AC) | `CONFIG_MT76x2U=m` | `mediatek/mt7662u_rom_patch.bin`, `mediatek/mt7662u.bin` |
| MT7921U / MT7961 (AX) | `CONFIG_MT7921U=m` | `mediatek/WIFI_RAM_CODE_MT7961_1.bin`, `mediatek/WIFI_MT7961_patch_mcu_1_2_hdr.bin` |
| RTL8188EU | `CONFIG_RTL8XXXU=m` | `rtlwifi/rtl8188eufw.bin` |
| RTL8812AU | (khong co in-tree; can out-of-tree) | - |

**Khuyen nghi mua:** dongle **MT7601U** hoac **RTL8188EU** - deu la USB 2.0, dong thap
(~250-400 mA), driver in-tree on dinh, firmware co san trong `linux-firmware` cua Debian 13
(`goi firmware-misc-nonfree` / `firmware-realtek`). Tranh dongle AC/AX 2T2R vi dong dinh
cao co the vuot kha nang cap dien.

Cong cu userspace (Debian 13 da co): `wpasupplicant`, `iw`, `wireless-regdb`.

**Buoc 3. Cap dien.**
- Thu truoc: hub USB **co nguon ngoai** (self-powered), hoac cap OTG Y co chan cap nguon.
  Khong can driver gi them.
- Neu muon phone tu cap VBUS: khao sat GPIO 91 (`reverse-gpio` trong `&mt_charger` cua
  `lancelot.dts:106`). Neu do duoc no dieu khien boost thi them vao DTS mot
  `regulator-fixed` (`gpio = <&pio 91 GPIO_ACTIVE_HIGH>; enable-active-high;
  regulator-name = "vbus";`) va gan `vbus-supply = <&vbus>;` cho node `&usb2`.
  Chua kiem chung - can do dien ap tren cong truoc khi tin.

**Buoc 4. Kiem tra.**
```sh
cat /sys/class/usb_role/*/role        # phai la "host"
lsusb                                  # thay dongle
dmesg | grep -i -E "musb|mt7601|rtl8|firmware"
ip link                                # thay wlan0
```

### 5.2 Phuong an C+ - driver FUSB303 (tuy chon, khong bat buoc cho WiFi)

Neu muon cong tu nhan huong cam (co ich khi dung ca gadget lan host):

1. Viet `drivers/usb/typec/fusb303.c` theo khuon `drivers/usb/typec/wusb3801.c` (435 dong).
   Register map lay tu `tcpc_fusb303.c:62-129` cua cay downstream (da liet ke o muc 4).
   Can: `regmap-i2c`, dang ky `typec_port` + `usb_role_switch_get()` de goi
   `usb_role_switch_set_role()`, IRQ threaded doc `0x14 INTERRUPT`.
2. `CONFIG_TYPEC=y`, `CONFIG_TYPEC_FUSB303=m` (config moi), `CONFIG_USB_ROLE_SWITCH=y`.
3. Binding YAML `Documentation/devicetree/bindings/usb/fcs,fusb303.yaml`.
4. Node DTS trong `mt6769t-xiaomi-common.dtsi`:
   ```dts
   &i2c7 {
           status = "okay";
           clock-frequency = <100000>;

           fusb303: typec-portc@21 {
                   compatible = "fcs,fusb303";
                   reg = <0x21>;
                   interrupt-parent = <&pio>;
                   interrupts = <41 IRQ_TYPE_EDGE_FALLING>;
                   /* try-power-role = "sink"; */

                   connector {
                           compatible = "usb-c-connector";
                           power-role = "dual";
                           data-role = "dual";
                           try-power-role = "sink";

                           port {
                                   usb_typec: endpoint {
                                           remote-endpoint = <&usb2phy_port>;
                                   };
                           };
                   };
           };
   };
   ```
   Va bo comment o `mt6769t-xiaomi-common.dtsi:121`:
   `remote-endpoint = <&usb_typec>;` - **cho da duoc chua san trong cay nay roi**.

   Luu y: mainline `mt6768.dtsi` khai `i2c7: i2c@11004000`. Can xac nhan lai bus so
   khop voi `7-0021` cua downstream (downstream dung `&i2c7`, mainline cung co
   `i2c7` -> nhieu kha nang trung, nhung phai xac minh bang dia chi thanh ghi).

### 5.3 Phuong an B2 (neu ai do muon lam that) - phac thao

1. Them binding + node vao `mt6768.dtsi`:
   ```dts
   reserved-memory {
           consys_mem: consys@... { compatible = "shared-dma-pool"; no-map;
                   size = <0 0x400000>; alignment = <0 0x1000000>; };
           wifi_mem: wifi@... { compatible = "shared-dma-pool"; no-map;
                   size = <0 0x300000>; alignment = <0 0x1000000>; };
   };

   consys: consys@18002000 {
           compatible = "mediatek,mt6768-consys";
           reg = <0 0x18002000 0 0x1000>,   /* CONN_MCU_CONFIG  */
                 <0 0x10007000 0 0x0100>,   /* TOP_RGU          */
                 <0 0x10001000 0 0x1000>,   /* INFRACFG_AO      */
                 <0 0x10006000 0 0x1000>,   /* SPM              */
                 <0 0x18007000 0 0x1000>,   /* CONN_HIF_ON      */
                 <0 0x180b1000 0 0x1000>,   /* CONN_TOP_MISC_OFF*/
                 <0 0x180a3000 0 0x1000>,   /* CONN_MCU_CFG_ON  */
                 <0 0x180a5000 0 0x0800>,   /* CONN_MCU_CIRQ    */
                 <0 0x180c1000 0 0x1000>,   /* CONN_TOP_MISC_ON */
                 <0 0x18004000 0 0x1000>;   /* CONN_HIF_PDMA    */
           interrupts = <GIC_SPI 284 IRQ_TYPE_LEVEL_LOW>,  /* BGF_EINT */
                        <GIC_SPI  78 IRQ_TYPE_LEVEL_LOW>,  /* WDT_EINT */
                        <GIC_SPI 287 IRQ_TYPE_EDGE_RISING>;/* conn2ap  */
           power-domains = <&scpsys MT6768_POWER_DOMAIN_CONN>;
           memory-region = <&consys_mem>;
   };

   wmac: wifi@18000000 {
           compatible = "mediatek,mt6768-wmac";   /* compatible MOI, phai viet driver */
           reg = <0 0x18000000 0 0x100000>;
           interrupts = <GIC_SPI 285 IRQ_TYPE_LEVEL_LOW>;
           memory-region = <&wifi_mem>;
           mediatek,infracfg = <&infracfg_ao>;
           mediatek,consys = <&consys>;
           power-domains = <&scpsys MT6768_POWER_DOMAIN_CONN>;
   };
   ```
   (Cac gia tri lay tu `mt6768.dts` downstream dong 343-356, 2113-2145, 3092-3097.)

2. Firmware can dat vao `/lib/firmware/mediatek/` (da co san trong
   `/home/hataketsu/Projects/redmi9/firmware/wifi/`):
   - `soc1_0_patch_mcu_1a_1_hdr.bin` (25.950 B)
   - `soc1_0_ram_mcu_1a_1_hdr.bin` (104.796 B)
   - `soc1_0_ram_wifi_1a_1_hdr.bin` (196.520 B)
   - `WIFI_RAM_CODE_soc1_0_1a_1.bin` (617.136 B)
   - `WMT_SOC.cfg`, `wifi.cfg`, `txpowerctrl.cfg`
   Luu y offset patch address: header `struct wmt_rom_patch`, `u4PatchAddr` o offset 24,
   phai mask bo 4 bit thap (`0x11` -> `0x00`) - chi tiet da ghi trong `TRACE.md` muc 20.

3. Viet driver connsys + module mt76 CONNAC1-SoC nhu mo ta o muc 4 (B2).

---

## 6. Nguon tham chieu

### Cay nguon (doc truc tiep)

| Duong dan | Noi dung |
|---|---|
| `ctdagent:~/linux-618/drivers/net/wireless/mediatek/mt76/` | Ho mt76 mainline 6.18 |
| `ctdagent:~/linux-618/drivers/net/wireless/mediatek/mt76/mt7615/soc.c:55-67` | compatible `mediatek,mt7622-wmac` |
| `ctdagent:~/linux-618/drivers/net/wireless/mediatek/mt76/mt7915/soc.c:1292-1305` | compatible `mediatek,mt7981-wmac` / `mt7986-wmac` |
| `ctdagent:~/linux-618/drivers/net/wireless/mediatek/mt76/mt7603/soc.c:63-68` | compatible `mediatek,mt7628-wmac` |
| `ctdagent:~/linux-618/arch/arm64/boot/dts/mediatek/mt6768.dtsi:1038` | Chi co power domain CONN, khong co node WiFi |
| `ctdagent:~/linux-618/arch/arm64/boot/dts/mediatek/mt6768.dtsi:1448-1461` | Node `usb2`, `dr_mode="otg"`, `usb-role-switch` |
| `ctdagent:~/linux-618/arch/arm64/boot/dts/mediatek/mt7622.dtsi:723-732` | `wmac@18000000`, doi chieu voi MT6768 |
| `ctdagent:~/linux-618/arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-common.dtsi:111-144` | `&usb2`, `mediatek,software-role-switch`, cho trong `usb_typec` |
| `ctdagent:~/linux-618/drivers/phy/mediatek/phy-mtk-tphy.c:863-932,1271-1273` | Co che software role switch |
| `ctdagent:~/linux-618/drivers/usb/musb/mediatek.c:118-146` | Dang ky `usb_role_switch` |
| `ctdagent:~/linux-618/drivers/usb/typec/wusb3801.c` | Ban mau 435 dong cho chip CC-logic |
| `ctdagent:~/linux-618/drivers/usb/typec/tcpm/fusb302_reg.h:11-161` | Register map FUSB302 (de doi chieu) |
| `ctdagent:~/ksrc/.../drivers/misc/mediatek/connectivity/` | Ngan xep downstream (~545k dong) |
| `ctdagent:~/ksrc/.../connectivity/Makefile:44-50` | `HIF=axi`, `MTK_COMBO_CHIP=CONNAC`, `WLAN_CHIP_ID=6768` |
| `ctdagent:~/ksrc/.../gen4m/os/linux/hif/axi/axi.c:119-144` | compatible `mediatek,wifi`, platform driver `wlan` |
| `ctdagent:~/ksrc/.../gen4m/chips/connac/connac.c:153,283-389` | Ten firmware `WIFI_RAM_CODE_soc1_0_*`, `connac_fw_dl_ops` |
| `ctdagent:~/ksrc/.../arch/arm64/boot/dts/mediatek/mt6768.dts:343-356,2113-2145,3092-3097` | reserved-memory, `consys@18002000`, `wifi@18000000` |
| `ctdagent:~/ksrc/.../arch/arm64/boot/dts/mediatek/lancelot.dts:104-110,362-375,379-391` | `reverse-gpio` GPIO 91, `on,fusb303` i2c7@0x21 IRQ pio41, `qcom,smb1351_charger` |
| `ctdagent:~/ksrc/.../drivers/misc/mediatek/typec/tcpc/tcpc_fusb303.c:62-129` | Register map FUSB303 (2.710 dong) |
| `ctdagent:~/ksrc/.../arch/arm64/configs/lancelot_defconfig:146-155,442` | `CONFIG_MTK_COMBO_CHIP_CONSYS_6768`, `CONFIG_WLAN_DRV_BUILD_IN` |
| `/home/hataketsu/Projects/redmi9/TRACE.md` muc 20 | Cach dung lai WMT userspace tren kernel 4.14 |
| `/home/hataketsu/Projects/redmi9/firmware/wifi/` | Firmware `soc1_0_*`, `WIFI_RAM_CODE_soc1_0_1a_1.bin` |

### Internet

- postmarketOS wiki, MediaTek Helio P65 (MT6768) - "WiFi: Broken - MediaTek connsys is not
  supported by the mainline"; "USB: Partial - Dual-role is broken, manually switching
  dr_mode works":
  https://wiki.postmarketos.org/wiki/MediaTek_Helio_P65_(MT6768)
- postmarketOS blog 2025-09 - maintainer mt6768 da rut lui, port o category testing:
  https://postmarketos.org/blog/2025/10/12/pmOS-update-2025-09/
- Linux Wireless docs, danh sach chip mt76 (muc SoC Built-in: MT7603E, MT7628, MT7622,
  MT7981/MT7986):
  https://wireless.docs.kernel.org/en/latest/en/users/drivers/mediatek.html
- Patchwork linux-wireless, tim `mt6768` -> "No patches to display":
  https://patchwork.kernel.org/project/linux-wireless/list/?q=mt6768&archive=both
- Patchwork linux-usb, tim `fusb303` -> "No patches to display":
  https://patchwork.kernel.org/project/linux-usb/list/?q=fusb303&archive=both
- GitHub org `mt6768-mainline` (4 repo, khong repo nao ve WiFi):
  https://github.com/mt6768-mainline
- README nhanh 6.18 cua `mt6768-mainline/linux` (chi liet ke thiet bi, khong nhac WiFi):
  https://github.com/mt6768-mainline/linux/blob/6.18/README.md
- GitLab `mtk-mainline/mt6768/linux` (fork mainline MT6768 khac, khong nhac WiFi/CONNAC):
  https://gitlab.com/mtk-mainline/mt6768/linux
- Repo gen4m out-of-tree (xac nhan gen4m la code downstream, khong phai mac80211):
  https://github.com/xiaomi-mt6789-devs/kernel_mediatek-modules_connectivity_wlan_core_gen4m
- Repo chinh thuc MediaTek wlan adaptor (cung la downstream):
  https://github.com/mediatek-opensource/vendor-mediatek-kernel_modules-connectivity-wlan-adaptor
- `mt7615/Kconfig` upstream (xac nhan `MT7622_WMAC` la SoC router, `select MT76_CONNAC_LIB`):
  https://github.com/torvalds/linux/blob/master/drivers/net/wireless/mediatek/mt76/mt7615/Kconfig
- `fusb302.c` upstream (de doi chieu quy mo TCPM/PD):
  https://github.com/torvalds/linux/blob/master/drivers/usb/typec/tcpm/fusb302.c

---

## 7. Duong di thuc te: USB host + dongle (DA LAM, 2026-08-05)

Muc 4/5 o tren moi la khao sat. Muc nay ghi lai **viec da thuc su lam**: bat config, build,
dong goi, va cach dung. Khong dung toi may that o buoc nao.

### 7.1 Nguyen tac an toan da tuan thu

Cong USB-C hien la **duong dieu khien duy nhat** vao may: gadget ECM cho SSH toi
`172.16.42.1` **va** gadget ACM cho serial console. Chuyen cong sang host mode se cat
**ca hai** cung luc.

Vi vay:

- **KHONG them `role-switch-default-mode = "host";` vao DTS.** Da kiem tra lai:
  ```
  grep -rn "role-switch-default-mode" arch/arm64/boot/dts/mediatek/
  ```
  chi khop mt8390/mt8395/mt8370 (may khac), **khong** khop file nao cua lancelot.
  Nghia la may van boot vao **gadget mode** nhu cu. Reboot luon la duong cuu.
- Chuyen host mode la **hanh dong runtime, dao nguoc duoc** bang cach ghi vao
  `/sys/class/usb_role/*/role`.
- Moi lan chuyen phai co **dong ho hen gio tu quay lai gadget** (muc 7.7), vi ngay khi
  ghi `host` la mat SSH lan console.

### 7.2 Da kiem chung tren cay `~/linux-618` (ctdagent)

| Diem | Ket qua |
|---|---|
| `mt6768.dtsi:1448-1461` `usb2` | `dr_mode = "otg"`, **co** `usb-role-switch`, `phys = <&usb2port0 PHY_TYPE_USB2>` |
| `mt6769t-xiaomi-common.dtsi:111-130` `&usb2` | `status = "okay"`, graph port@1 noi toi `phy_sw_ep` |
| `mt6769t-xiaomi-common.dtsi:132-140` `&usb2port0` | **co** `mediatek,software-role-switch` |
| `drivers/usb/musb/mediatek.c:132-139` | `usb_role_switch_register()` voi `role_sx_desc.allow_userspace_control = true` -> **sysfs `role` ghi duoc** |
| `drivers/usb/roles/class.c:277-297` `role_store` | Chap nhan chuoi `none`/`host`/`device` |
| `drivers/phy/mediatek/phy-mtk-tphy.c:863-891` | `u2_phy_role_switch_work()` poll `usb_role_switch_get_role()` **moi 100 ms** roi dat IDDIG cua PHY theo -> ghi sysfs la PHY bam theo trong ~0,1 s |
| `mtk_otg_switch_set()` `mediatek.c:66-116` | `USB_ROLE_HOST` -> `musb_platform_set_mode(MUSB_HOST)` |
| GPIO 91 trong DTS mainline lancelot | **khong ai dung** (`keyboard_pins` chi lay GPIO92/93). Pin 91 co mode 0 = `GPIO91` |

### 7.3 CONFIG: truoc / sau

Kiem tra bang `grep -E '^CONFIG_X=(y|m)'` (**khong** dung `grep -q CONFIG_X`, no khop ca
dong `# CONFIG_X is not set`).

Da co san, khong phai dong gi:

```
CONFIG_USB=y                 CONFIG_USB_MUSB_HDRC=y      CONFIG_USB_MUSB_MEDIATEK=y
CONFIG_USB_MUSB_DUAL_ROLE=y  CONFIG_USB_ROLE_SWITCH=y    CONFIG_PHY_MTK_TPHY=y
CONFIG_NOP_USB_XCEIV=y       CONFIG_USB_OTG=y            CONFIG_USB_GADGET=y
CONFIG_CFG80211=y            CONFIG_MAC80211=y           CONFIG_RFKILL=y
CONFIG_LEDS_CLASS=y          CONFIG_GPIO_CDEV=y          CONFIG_MODULES=y
CONFIG_MODULE_UNLOAD=y       CONFIG_FW_LOADER=y          CONFIG_REGULATOR_FIXED_VOLTAGE=y
```

`CONFIG_WLAN` **chua bat** -> toan bo cay driver WLAN bi an, khong co driver dongle nao.
Da bat them (`.config` cu luu tai `ctdagent:~/linux-618/.config.bak-prewifi`):

```
CONFIG_WLAN=y                    (menu, bat buoc de thay cac vendor)
CONFIG_WLAN_VENDOR_MEDIATEK=y
CONFIG_WLAN_VENDOR_REALTEK=y
CONFIG_WLAN_VENDOR_ATH=y

CONFIG_MT7601U=m                 <- dong may dan dinh dung
CONFIG_RTL8XXXU=m                <- dong may dan dinh dung (gom RTL8188EU)
CONFIG_RTL8XXXU_UNTESTED=y
CONFIG_MT76x0U=m                 (MT7610U, 11ac 1x1)
CONFIG_MT76x2U=m                 (MT7612U, 11ac 2x2)
CONFIG_MT7921U=m                 (MT7961, 11ax 2x2)
CONFIG_ATH9K_HTC=m               (AR9271/AR7010 - dongle 11n rat pho bien)
```

Cac symbol duoc `select` keo theo, deu `=m`:

```
CONFIG_MT76_USB=m       CONFIG_MT76_CONNAC_LIB=m  CONFIG_MT76x0_COMMON=m
CONFIG_MT76x2_COMMON=m  CONFIG_MT76x02_LIB=m      CONFIG_MT76x02_USB=m
CONFIG_MT7921_COMMON=m  CONFIG_MT792x_LIB=m       CONFIG_MT792x_USB=m
CONFIG_ATH9K_HW=m
```

**Tat ca driver dongle deu `=m`** dung y "lam can than keo lai crash kernel". `cfg80211`
va `mac80211` giu `=y` nhu cu (chung da san `=y` tu truoc, khong dung toi).

Bay loi da gap khi bat: `scripts/config` **tu dong viet hoa** ten symbol (dong 66:
`ARG="$(echo $ARG | tr a-z A-Z)"`). Nen `--module MT76x0U` bien thanh `MT76X0U` -> khong
ton tai -> `olddefconfig` xoa mat. Phai dung `-k`/`--keep-case`:

```sh
./scripts/config --file .config -k --module MT76x0U -k --module MT76x2U
```

### 7.4 Firmware trong Debian 13 (trixie) arm64

Ca hai goi la `Architecture: all`, nam trong component **`non-free-firmware`** (mac dinh
`sources.list` cua rootfs dang dung chi co `main`, phai them):

```sh
# tren may (sau khi da co mang), hoac chroot san khi dung rootfs
echo 'deb http://deb.debian.org/debian trixie main non-free-firmware' > /etc/apt/sources.list
apt update
apt install -y firmware-mediatek firmware-realtek firmware-ath9k-htc \
               wpasupplicant iw wireless-regdb
```

(`firmware-ath9k-htc` la firmware tu do, nam trong `main`; hai goi kia trong
`non-free-firmware`.)

Ten firmware lay bang `modinfo -F firmware` tren chinh `.ko` vua build, doi chieu voi
danh sach file cua goi Debian 13:

| Dongle | Module | File firmware (dung ten `modinfo` doi) | Goi Debian 13 |
|---|---|---|---|
| MT7601U | `mt7601u` | `mt7601u.bin` -> co o `/lib/firmware/mt7601u.bin` | `firmware-mediatek` |
| RTL8188EU | `rtl8xxxu` | `rtlwifi/rtl8188eufw.bin` | `firmware-realtek` |
| MT7610U | `mt76x0u` | `mediatek/mt7610u.bin` | `firmware-mediatek` |
| MT7612U/MT7662U | `mt76x2u` | `mt7662_rom_patch.bin`, `mt7662.bin` (**top-level**, khong phai `mediatek/`) -> co o `/lib/firmware/mt7662*.bin` | `firmware-mediatek` |
| MT7961 | `mt7921u` | `mediatek/WIFI_MT7961_patch_mcu_1_2_hdr.bin`, `mediatek/WIFI_RAM_CODE_MT7961_1.bin` | `firmware-mediatek` |
| AR9271 / AR7010 | `ath9k_htc` | `ath9k_htc/htc_9271-1.4.0.fw`, `ath9k_htc/htc_7010-1.4.0.fw` | `firmware-ath9k-htc` |

**Khuyen nghi mua: MT7601U hoac RTL8188EU.** USB 2.0, 1T1R 2.4 GHz, dong ~250-400 mA,
driver in-tree on dinh. Tranh dongle 11ac/11ax 2x2 vi dong dinh cao.

### 7.5 VBUS 5 V - cach kha thi

O host mode may phai cap 5 V cho dongle. Ket luan sau khi doc code:

**(a) Hub USB co nguon ngoai (self-powered) hoac cap OTG Y — KHUYEN NGHI, lam truoc.**
Khong can driver, khong can sua DTS, khong can dung toi GPIO nao. Dongle lay dien tu hub.

**(b) `regulator-fixed` + `vbus-supply` tren `&usb2` — KHONG DUNG DUOC. Da chung minh:**

```
grep -rn "vbus-supply" drivers/usb/musb/     -> chi co da8xx.c, khong co mediatek.c
grep -n  "set_vbus"    drivers/usb/musb/mediatek.c  -> rong
```

`mtk_musb_ops` khong cai dat `.set_vbus`, va `mediatek.c:459` goi
`usb_phy_generic_register()` **khong kem platform data va khong gan of_node**, nen
`nop_set_vbus()` trong `drivers/usb/phy/phy-generic.c:78` chi lay duoc dummy regulator.
Ket qua: neu them `vbus-supply = <&otg_vbus>;` vao `&usb2` thi **khong ai doc no ca** —
property bi bo qua im lang. Vi vay **khong viet patch DTS nay**.

**(b') GPIO 91 truc tiep tu userspace — cach dieu khien VBUS kha thi, khong can DTS.**

Downstream: `lancelot.dts:104-110` `&mt_charger { reverse-gpio = <&pio 91 0>; }` — GPIO 91
bat che do reverse/boost cua charger SMB1351 (chip nay **khong** co driver mainline).
Trong mainline lancelot **khong node nao dung GPIO 91**, va `&pio` la gpio-controller voi
`gpio-ranges = <&pio 0 0 186>`, pin 91 co mode 0 = `GPIO91`. `CONFIG_GPIO_CDEV=y` nen
libgpiod dung duoc, va khi request line, pinctrl-mtk tu chuyen pin sang mode GPIO.

```sh
apt install -y gpiod
gpiodetect                       # tim chip co 186 line (do la &pio)
gpioinfo | sed -n '92p'          # xem line 91 co dang bi driver nao giu khong

# libgpiod v2 (Debian 13): giu muc cao cho den khi bi ngat
sudo setsid gpioset --toggle 0 gpiochip0 91=1 </dev/null >/dev/null 2>&1 &
# ha xuong: giet tien trinh gpioset o tren
```

**CHUA KIEM CHUNG TREN PHAN CUNG.** Phai do dien ap chan VBUS cua cong (dong ho hoac USB
tester) truoc khi tin. Neu khong len 5 V thi quay ve cach (a).

**(b'') `regulator-fixed` + `regulator-always-on` trong DTS — KHONG NEN.** Ky thuat thi
chay (regulator core bat luc boot), nhung se bat boost 5 V **vinh vien**, xung dot voi
sac va khong tat duoc tu userspace. Bo qua.

### 7.6 Artefact da build

Cay: `ctdagent:~/linux-618`, commit `c75a6bdd2`, `KERNELRELEASE = 6.18.0-gc75a6bdd2a48-dirty`
(**trung voi kernel dang chay tren may**). Lenh build:

```sh
cd ~/linux-618
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j16 Image dtbs modules
```

Ket qua: `RC=0`, 68 file `.ko`.

| File | Kich thuoc | Ghi chu |
|---|---|---|
| `/home/hataketsu/Projects/redmi9/pmos/ml618-Image-wifi` | 32.954.376 B | kernel moi |
| `/home/hataketsu/Projects/redmi9/pmos/ml618-lancelot-wifi.dtb` | 44.789 B | xem canh bao ben duoi |
| `/home/hataketsu/Projects/redmi9/pmos/lancelot-modules-wifi.tar.gz` | 4.248.276 B | 98 entry, **goc `usr/lib/`** |
| `ctdagent:~/lancelot-modules-wifi.tar.gz` | | ban goc |
| `ctdagent:~/k618-wifi.log` | | log build |
| `ctdagent:~/linux-618/.config.bak-prewifi` | | `.config` truoc khi sua |

**Canh bao ve DTB.** Luc build, cay `~/linux-618` dang co san thay doi cua viec khac
(`git status`: `mt6769t-xiaomi-common.dtsi` + `mt6769t-xiaomi-lancelot-tianma-ktd.dts` —
node `battery`/`adc-battery`, va `reserved-memory` cho ramoops/atf/tee). `ml618-lancelot-wifi.dtb`
**co chua** nhung thay doi do. **Viec WiFi khong can sua DTS mot chut nao**, nen neu chua
muon nhan phan pin/ramoops thi cu dung DTB cu (`ml618-lancelot.dtb`) — hoan toan tuong thich.

Module `.ko` deu `vermagic = 6.18.0-gc75a6bdd2a48-dirty SMP preempt mod_unload aarch64`.
`CONFIG_MODVERSIONS` va `CONFIG_MODULE_SIG` deu **khong bat**, nen chi kiem tra vermagic.
Du vay **van nen nap `ml618-Image-wifi`** cung luc, vi `.config` da doi.

### 7.7 Giai nen module — LENH AN TOAN

Su co da tung xay ra: tarball co goc `lib/`, chay `tar -xzf ... -C /` tren Debian
(merged-usr) khien tar **thay symlink `/lib -> usr/lib` bang thu muc that**, moi binary bao
`required file not found`, SSH chet, may hong toan bo.

Tarball moi da duoc dong tu thu muc staging voi goc `usr/lib/modules/<ver>`:

```sh
make ... INSTALL_MOD_PATH=$STAGE modules_install
mkdir -p $STAGE/usr && mv $STAGE/lib $STAGE/usr/lib
rm -f $STAGE/usr/lib/modules/$KVER/{build,source}    # bo symlink tro ve cay nguon server
cd $STAGE && tar -czf lancelot-modules-wifi.tar.gz usr/lib/modules/$KVER
```

Da kiem chung: `tar -tzf ... | grep -vcE '^usr/lib/'` -> **0**, va khong entry nao bat dau
bang `lib/` hay `./lib/`.

**Luon tu kiem tra truoc khi giai nen — day la buoc bat buoc:**

```sh
# 1. Phai in ra 0. Neu khac 0 thi DUNG LAI, dung giai nen.
tar -tzf lancelot-modules-wifi.tar.gz | grep -vcE '^usr/lib/'

# 2. Phai khong in gi ca.
tar -tzf lancelot-modules-wifi.tar.gz | grep -E '^(\./)?lib/'

# 3. Giai nen (an toan vi moi duong dan deu la usr/lib/..., khong dung toi symlink /lib)
sudo tar -xzf lancelot-modules-wifi.tar.gz -C /
sudo depmod -a 6.18.0-gc75a6bdd2a48-dirty
```

**TUYET DOI khong** giai nen tarball cu `lancelot-modules.tar.gz` (goc `lib/`) bang
`-C /`. Neu buoc phai dung no, giai vao thu muc tam roi `rsync` sang:

```sh
mkdir /tmp/m && tar -xzf lancelot-modules.tar.gz -C /tmp/m
sudo rsync -a /tmp/m/lib/modules/ /usr/lib/modules/
```

### 7.8 Huong dan runtime: chuyen host, kiem tra, quay lai gadget

#### Truoc khi bat dau

1. Nap `ml618-Image-wifi` (dong boot.img theo quy trinh `pmos/make-boot.sh` +
   `pmos/flash-over-ssh.sh` nhu cu), giai nen module theo muc 7.7, `depmod -a`.
2. Cai firmware + `wpasupplicant` (muc 7.4) **khi con dang co mang qua USB ECM**.
3. Chuan bi san file `/etc/wpa_supplicant/wpa_supplicant-wlan0.conf` **tren may**
   (`wpa_passphrase 'SSID' > ...`). Khong ghi mat khau vao repo nay.
4. Cam dongle vao **hub co nguon ngoai** (hoac cap OTG Y), hub cam vao cong USB-C.

#### Tim role switch

```sh
ls /sys/class/usb_role/
#   -> vd: 11200000.usb-role-switch
cat /sys/class/usb_role/*/role
#   -> device        (mac dinh, dang la gadget)
```

#### Chuyen sang host mode — LUON kem dong ho tu quay lai

Ngay khi ghi `host`, **SSH va serial console deu chet**. Nen phai hen gio truoc.

Dat script nay len may (`/usr/local/sbin/otg-test.sh`):

```sh
#!/bin/sh
# Chuyen sang USB host trong N giay, ghi nhat ky, roi TU DONG quay lai gadget.
SECS="${1:-90}"
R=$(echo /sys/class/usb_role/*/role)
LOG=/tmp/otg-test.log
exec >"$LOG" 2>&1
trap 'echo device > "$R"' EXIT INT TERM HUP
echo "role truoc: $(cat "$R")"
echo host > "$R"
sleep 3
echo "role sau  : $(cat "$R")"
i=0
while [ "$i" -lt "$SECS" ]; do
    sleep 5; i=$((i+5))
    echo "--- t=${i}s ---"
    ls /sys/bus/usb/devices/
    ip -br link
done
dmesg | tail -200
echo device > "$R"
echo "role cuoi : $(cat "$R")"
```

Chay:

```sh
sudo chmod +x /usr/local/sbin/otg-test.sh

# Luoi an toan doc lap: du script tren co chet thi sau 300 s van quay ve gadget.
sudo setsid sh -c 'sleep 300; echo device > /sys/class/usb_role/*/role' \
     </dev/null >/dev/null 2>&1 &

# Chay thu 90 giay (SSH se dut ngay lap tuc — day la binh thuong)
sudo setsid /usr/local/sbin/otg-test.sh 90 </dev/null >/dev/null 2>&1 &
```

Doi ~110 giay cho gadget quay lai, SSH lai roi doc ket qua:

```sh
sshpass -p "$PMOS_PASS" ssh user@172.16.42.1 'cat /tmp/otg-test.log'
```

#### Dau hieu dongle da duoc nhan

Trong `/tmp/otg-test.log` can thay:

```
role sau  : host
ls /sys/bus/usb/devices/     -> co "usb1", "1-1", "1-1.1" ...  (gadget mode chi co "usb1")
dmesg                        -> "musb-hdrc ... MUSB HDRC host driver"
                                "usb 1-1: new high-speed USB device number 2"
                                "usb 1-1: New USB device found, idVendor=148f, idProduct=7601"
                                "mt7601u 1-1:1.0: ASIC revision: ..."
                                "mt7601u: firmware: direct-loading firmware mt7601u.bin"
ip -br link                  -> co dong "wlan0 DOWN"
```

Neu `/sys/bus/usb/devices/` khong co gi ngoai `usb1`: PHY da sang host nhung **khong co
VBUS** hoac hub chua cap dien -> xem muc 7.5.

Cach kiem tra nhanh khong can doi (chay truc tiep, khong mat SSH): xac nhan PHY bam theo
role bang cach doc lai `cat /sys/class/usb_role/*/role` — file la nguon su that ma
`u2_phy_role_switch_work()` poll moi 100 ms.

#### Quay lai gadget mode (lay lai SSH)

Theo thu tu uu tien:

1. **Tu dong** — script o tren tu ghi `device` khi het gio, cong them luoi an toan 300 s.
   Gadget ECM len lai sau vai giay, `172.16.42.1` song tro lai.
2. **Bang tay qua duong khac** — neu WiFi da chay, SSH vao qua IP cua `wlan0` roi:
   ```sh
   sudo sh -c 'echo device > /sys/class/usb_role/*/role'
   ```
3. **Reboot** — DTS **khong** co `role-switch-default-mode`, nen may **luon** boot lai vao
   gadget mode. Neu con SSH/console: `sync; echo 1 > /proc/sys/kernel/sysrq;
   echo b > /proc/sysrq-trigger`.
4. **Mat het duong dieu khien** — giu nut nguon ~10 giay de tat cung, bat lai. Van vao
   gadget mode. Khong can flash lai gi.

#### Khi da chay on dinh

Neu muon may luon o host mode va chi dung WiFi de dieu khien, **van khong nen** sua DTS.
Dat mot unit systemd chay sau khi `wlan0` co IP thi an toan hon nhieu, vi con duong lui:

```ini
# /etc/systemd/system/usb-host.service
[Unit]
Description=Chuyen cong USB sang host mode
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/bin/sh -c 'echo host > /sys/class/usb_role/*/role'
ExecStop=/bin/sh -c 'echo device > /sys/class/usb_role/*/role'
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
```

Chi `systemctl enable` unit nay **sau khi** da xac nhan WiFi tu dong ket noi luc boot.

### 7.9 Nhung gi van chua lam duoc

- **WiFi tich hop MT6768 van khong chay** — khong co gi thay doi so voi muc 1-4. Day la
  duong vong qua USB, khong phai loi giai.
- **VBUS tu may (GPIO 91)**: chua do thuc te, chua chac chay. Hub co nguon la duong chac an.
- **FUSB303**: van khong co driver, va van khong can (muc 5.2). Khong co no thi cong khong
  tu nhan huong cam — phai ghi tay vao `/sys/class/usb_role/*/role`, dung nhu muc 7.8.
- Chua thu tren may that (rang buoc cua nhiem vu: khong dung toi dien thoai).
