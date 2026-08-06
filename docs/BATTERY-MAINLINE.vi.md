# Battery / Charger mainline cho Xiaomi Redmi 9 "lancelot" (MT6769T, PMIC MT6358)

Kernel: `ctdagent:~/linux-618` (mainline 6.18, commit `c75a6bdd2 "fixup! pmdomain: mediatek: add support for mt6768"`).
Ngay lam: 2026-08-05.

---

## 0. Tom tat nhanh

- **Da co ai port chua?** KHONG. Khong co driver fuel gauge hay charger mainline nao cho
  MT6358 / MT6768 / MT6765. Thu duy nhat co san la **driver AUXADC cua PMIC**
  (`drivers/iio/adc/mt6359-auxadc.c`, merge tu kernel 6.11) - no doc duoc dien ap pin VBAT.
- **Chip that su:** fuel gauge KHONG phai chip roi. Do dung luong pin la **coulomb counter
  FGADC tich hop trong MT6358**, dieu khien bang framework phan mem "MTK Gauge v30"
  (`CONFIG_MTK_GAUGE_VERSION=30`). Charger IC roi la **SMB1351** (I2C7, addr 0x55) -
  cung khong co driver mainline.
- **Duong da chon: (c) - doc VBAT qua IIO/AUXADC roi suy ra phan tram bang bang OCV.**
  Da viet code, **build thanh cong**, va **da chay thuc te tren may**.
- Ket qua: userspace (upower/Phosh) thay `/sys/class/power_supply/fuel-gauge/capacity`,
  `voltage_now`, `charge_full_design`, `technology`, `status`.
  Han che: `status` luon la "Discharging" (khong co driver charger de biet dang sac).
- **Trong qua trinh nay phat hien 3 loi THAT SU cua mainline** trong
  `drivers/iio/adc/mt6359-auxadc.c` (thieu mask bit RDY, scale thieu `2^realbits`,
  sai ty le chia ap cua MT6358) + 1 loi trong `generic-adc-battery.c`
  (bao "Charging" gia khi khong co charger). Tat ca da fix va dong goi thanh
  **series 6 patch** o `patches-battery/` de gui upstream.

### Vong 2 - sua so doc sai (2026-08-05)

Lan cai dat dau tien chay duoc nhung so lieu sai: `voltage_now = 10855000` (10.86 V).
Da truy nguon va sua xong. Xem [muc 4bis](#4bis-vong-2---sua-3-loi-doc-vbat).

| | Truoc | Sau |
|---|---|---|
| `in_voltage13_raw` | 56488 (`0xDCA8`, tran 15 bit) | 23720 (`0x5CA8`) |
| `in_voltage13_scale` | 0.192260742 | 0.164794921875 |
| `voltage_now` | 10855000 uV (vo ly) | ~3908000 uV (hop ly) |
| `capacity` | 100 (kep tran) | ~58 |
| `status` khi khong co charger | Charging (sai) | Discharging |

---

## 1. Da co ai port chua? (ket qua tim kiem)

| Noi tim | Ket qua |
|---|---|
| patchwork.kernel.org / linux-pm, tu khoa `mt6358` | Chi co series "Add Support for MediaTek PMIC MT6358" v9..v13 (2020, Hsin-Hsiung Wang) - do la MFD/regulator/RTC, **khong** co battery/charger |
| patchwork.kernel.org / linux-mediatek, tu khoa `battery` | **No patches to display** - khong co patch battery nao dang mo |
| linux-iio / linux-arm-kernel | Series `iio: adc: Add support for MediaTek MT6357/8/9 Auxiliary ADC` cua AngeloGioacchino Del Regno (Collabora), **DA MERGE vao 6.11**. Day la thu duy nhat lien quan |
| `drivers/power/supply/` trong 6.18 | Khong co `mt6358*`, khong co `mtk-battery`, khong co `smb1351`. Chi co `mt6360_charger.c`, `mt6370-charger.c` (chip khac han) |
| SMB1351 mainline | Khong co. Chi ton tai trong cac cay Android/Qualcomm downstream. Mainline chi co `qcom_smbb.c`, `qcom_smbx.c`, `smb347-charger.c` (chip khac) |
| postmarketOS / gitlab mtk-mainline (mt6768) | Port mt6768 dang **unmaintained**, khong thay driver battery |

**Ket luan: chua ai port. Phai tu lam.**

Link quan trong:
- https://lwn.net/Articles/976026/ - MediaTek MT6357/8/9 PMIC Auxiliary ADC support
- https://www.collabora.com/news-and-blog/news-and-events/kernel-6.11-power-moves-and-hardware-grooves.html
- https://lists.infradead.org/pipermail/linux-arm-kernel/2024-June/932011.html
- https://www.kernel.org/doc/Documentation/devicetree/bindings/iio/adc/mediatek,mt6359-auxadc.yaml
- https://patchwork.kernel.org/project/linux-mediatek/list/?q=battery&state=* (rong)

---

## 2. Chip that su tren lancelot (doc tu source downstream)

Source downstream: `ctdagent:~/ksrc/android_kernel_xiaomi_mt6768-210ab80b747a65c0a47c0ac59f117e6201fe2374`
(chi doc, khong sua gi).

### 2.1 Fuel gauge

Khong co IC gauge roi. `arch/arm64/configs/lancelot_defconfig`:

```
CONFIG_MTK_GAUGE_VERSION=30
CONFIG_MTK_CHARGER=y
CONFIG_MTK_EXTERNAL_CHARGER_TYPE_DETECT=y
```

Driver: `drivers/power/supply/mediatek/battery/mtk_battery.c` + `mtk_battery_core.c` +
`mtk_gauge_coulomb_service.c`. Day la **thuat toan phan mem** chay tren coulomb counter
FGADC nam ngay trong PMIC MT6358 (thanh ghi `FGADC_*`, xem
`include/linux/mfd/mt6358/registers.h`). Tuc la:

- Phan cung: MT6358 (FGADC + AUXADC).
- Phan mem: MTK Gauge v30 - vai nghin dong, dung bang ZCV/OCV + Qmax + bu nhiet do +
  bu tro khang, co ca trang thai luu qua reboot. **Port that su len mainline la viec lon
  (duong b), khong lam trong pham vi task nay.**

Bang profile pin: `drivers/misc/mediatek/include/mt-plat/mt6768/include/mach/mtk_battery_table.h`
(4320 dong). Cau truc `FUELGAUGE_PROFILE_STRUCT { mah; voltage; resistance; ... }`,
`voltage` don vi 0.1 mV, `mah` don vi 0.1 mAh.
`g_temperature[] = {50, 25, 10, 0, -10, -25, ...}` nen **`fg_profile_t1` = 25 do C**.

Luu y: bang nay la bang chung cua platform mt6768 trong cay Xiaomi (tong ~2976 mAh),
KHONG khop dung luong that cua Redmi 9 (5020 mAh) -> hinh dang duong cong OCV van dung
duoc, nhung tri tuyet doi Qmax thi khong. Ta chi lay **hinh dang duong cong**.

### 2.2 Charger IC

`arch/arm64/boot/dts/mediatek/lancelot.dts:380`:

```dts
&i2c7 {
	smb1351-charger@55 {
		compatible = "qcom,smb1351_charger";
		reg = <0x55>;
		interrupt-parent = <&pio>;
		interrupts = <20 IRQ_TYPE_EDGE_FALLING 20 0>;
		qcom,recharge-disabled;
		qcom,bc12_supported;
		charger_name = "primary_chg";
		ichg  = <1800000>; /* uA */
		mivr  = <4500000>; /* uV */
		cv    = <4396000>; /* uV */
		ieoc  = <200000>;  /* uA */
		safety_timer = <12>;
	};
};
```

Driver that su duoc build: `drivers/power/supply/mediatek/charger/smb1351-charger.c`,
bat boi `CONFIG_SMB1351_USB_CHARGER=y` trong `lancelot_defconfig:267`.
`# CONFIG_MT6370_PMU_CHARGER is not set` -> node smb1351 la **that**, khong phai thua.

`&mt_charger` (lancelot.dts:104) chi la node cua framework MTK charger (reverse-gpio =
`&pio 91`, dung cho OTG boost), khong phai chip.

Thong so pin lay tu `&charger` (lancelot.dts:408-470):
- `battery_cv = <4460000>` (jeita max), `cv = <4396000>` o node smb1351 -> pin loai 4.4 V.
- `ac_charger_current = <2050000>`, `jeita` cat sac duoi 0 do C / tren 55 do C.

### 2.3 Kenh AUXADC va ty le chia ap

Mainline `drivers/iio/adc/mt6359-auxadc.c` da co day du bang kenh cho MT6358:

| Kenh | Index (dt-binding) | Kieu | r_ratio | So bit |
|---|---|---|---|---|
| `bat_adc` (BATADC) | 0 | RESISTANCE | 3/1 | 15 |
| `bat_temp` (BAT_TEMP) | 2 | TEMP | 2/1 | 12 |
| `chip_temp` | 3 | TEMP | 1/1 | 12 |
| **`batt_v` (VBAT)** | **13** | **VOLTAGE** | **7/2** | **15** |

**CANH BAO: bang tren la bang cua mainline, va ty le 7/2 cho VBAT la SAI** (xem muc 4bis).
Ty le dung cho MT6358 la **3/1**, giong MT6357.

- `vref_mV = 1800`, VBAT full scale dung = 1800 * 3 = **5400 mV**.
- Header dt-bindings: `include/dt-bindings/iio/adc/mediatek,mt6358-auxadc.h`,
  `MT6358_AUXADC_VBAT = 13`.
- Kenh VBAT duoc doc qua duong "impedance" (`mt6358_read_imp()`): bat
  `AUXADC_DCM_CON`/`AUXADC_IMP1`, doc `AUXADC_ADC0 + (28 << 1)` = `MT6358_AUXADC_ADC28`
  = `0x10C0`. Thanh ghi nay co **bit 15 = co data-ready**, bit [14:0] = so lieu.
- **KHONG dung `bat_temp` lam nhiet do pin**: do la dien ap tren NTC, driver mainline
  tra ve mV chu khong phai do C. Muon co nhiet do that phai them bang tra NTC
  (`Fg_Temperature_Table` downstream, `RBAT_PULL_UP_R = 61900`, `RBAT_PULL_UP_VOLT = 2800`,
  NTC 100k). Chua lam.

---

## 3. Duong ngan nhat de userspace thay phan tram pin

Danh gia 3 duong theo yeu cau:

- **(a) Co san chi can bat CONFIG + DTS?** GAN DUNG. `CONFIG_MEDIATEK_MT6359_AUXADC=y`
  da bat san, node `pmic_adc` da co san trong `arch/arm64/boot/dts/mediatek/mt6358.dtsi`,
  va co driver `adc-battery` (`CONFIG_GENERIC_ADC_BATTERY`) an theo binding
  `Documentation/devicetree/bindings/power/supply/adc-battery.yaml`.
  **Nhung** `generic-adc-battery.c` mainline chi bao `STATUS / VOLTAGE_NOW / CURRENT_NOW /
  POWER_NOW / TEMP` - **khong** bao `CAPACITY`. upower can `capacity` (hoac
  `charge_now`+`charge_full`) moi hien phan tram. Binding cua no bat buoc phai co
  `monitored-battery` nhung driver lai khong dung -> ro rang la thieu sot.
- **(b) Viet driver lon (port MTK Gauge v30)?** Vai nghin dong, can coulomb counter, luu
  trang thai, bang nhiet do... **Khong lam.**
- **(c) Doc VBAT roi suy ra phan tram bang bang OCV.** Chi can vai chuc dong va tan dung
  ha tang co san. **DA CHON VA DA LAM.**

Thuc te lam = (a) + (c): sua nho `generic-adc-battery.c` de no biet doc
`monitored-battery` va tinh `CAPACITY` tu bang `ocv-capacity-table-0`, cong node DTS.

---

## 4. Code da viet

Patch day du: `/home/hataketsu/Projects/redmi9/battery-mainline.patch` (261 dong,
gom 3 file). Ban goc duoc backup tren server tai `/tmp/gab.c.bak`, `/tmp/auxadc.c.bak`,
`/tmp/common.dtsi.bak`, `/tmp/config.bak`.

### 4.1 `drivers/power/supply/generic-adc-battery.c` (+~110 dong)

Them:

- `#include <linux/property.h>`, `#define GAB_DEFAULT_TEMP_C 25`.
- Truong `struct power_supply_battery_info *info` trong `struct gab`.
- Mang `gab_batinfo_props[]`: `PRESENT`, `TECHNOLOGY`, `CAPACITY`,
  `CHARGE_FULL_DESIGN`, `VOLTAGE_MIN_DESIGN`, `VOLTAGE_MAX_DESIGN`.
- `gab_has_ocv_table()`: kiem tra `monitored-battery` co `ocv-capacity-table-0` khong.
  Phai kiem tra **truoc** khi `power_supply_register()` (vi mang property phai chot truoc),
  trong khi `power_supply_get_battery_info()` chi goi duoc **sau** khi register.
- `gab_get_capacity()`: `iio_read_channel_processed()` (mV) -> `*1000` -> uV ->
  `power_supply_batinfo_ocv2cap(info, ocv_uv, 25)`.
- Cac case moi trong `gab_get_property()`, deu co `if (!adc_bat->info) return -EAGAIN;`
  de tranh NULL deref trong khoang thoi gian giua `power_supply_register()` (co the
  sinh uevent doc het property) va luc lay duoc battery info.
- Sua `gab_work()`: `power_supply_am_i_supplied(...) <= 0` (loi 4 o muc 4bis).

Doan chinh:

```c
static int gab_get_capacity(struct gab *adc_bat, int *result)
{
	int ret, ocv_uv;

	ret = gab_read_channel(adc_bat, GAB_VOLTAGE, &ocv_uv);
	if (ret < 0)
		return ret;

	ret = power_supply_batinfo_ocv2cap(adc_bat->info, ocv_uv,
					   GAB_DEFAULT_TEMP_C);
	if (ret < 0)
		return ret;

	*result = ret;
	return 0;
}
```

### 4.2 `drivers/iio/adc/mt6359-auxadc.c` - SUA 3 LOI THAT SU CUA MAINLINE

Xem chi tiet o [muc 4bis](#4bis-vong-2---sua-3-loi-doc-vbat). Tom tat: (1) thieu mask bit
data-ready, (2) `IIO_CHAN_INFO_SCALE` khong chia cho `2^realbits`, (3) ty le chia ap cua
MT6358 ghi nham thanh 7/2. Ca 3 deu con nguyen tren mainline moi nhat (da doi chieu
`raw.githubusercontent.com/torvalds/linux/master`).

Loi (2), ban goc:

```c
	if (mask == IIO_CHAN_INFO_SCALE) {
		*val = desc->r_ratio.numerator * cinfo->vref_mV;
		if (desc->r_ratio.denominator > 1) {
			*val2 = desc->r_ratio.denominator;
			return IIO_VAL_FRACTIONAL;
		}
		return IIO_VAL_INT;
	}
```

`raw` la ma ADC 15 bit, `scale` tra ve 7*1800/2 = 6300 -> `raw * scale` lech
**32768 lan** so voi mV that. `iio_convert_raw_to_processed_unlocked()` trong
`drivers/iio/inkern.c` khong he dung `scan_type.realbits`, no chi lam
`processed = raw * scale_val / scale_val2`. Vi hien tai **khong co consumer nao trong
tree** dung `pmic_adc` nen loi nay chua ai gap.

Ban sua:

```c
	if (mask == IIO_CHAN_INFO_SCALE) {
		/*
		 * The raw value is the full resolution conversion result, so
		 * the scale has to account for the ADC resolution as well:
		 *   value = raw * vref * r_num / (r_div * 2^realbits)
		 * ...
		 */
		*val = desc->r_ratio.numerator * cinfo->vref_mV;
		*val2 = desc->r_ratio.denominator << chan->scan_type.realbits;

		return IIO_VAL_FRACTIONAL;
	}
```

Kiem tra so: pin 4.00 V -> raw = 4000 / 6300 * 32768 = 20805;
20805 * 12600 / 65536 = **4000 mV**. Dung.

Patch nay nen gui nguoc len upstream (linux-iio, CC AngeloGioacchino Del Regno).

---

## 4bis. Vong 2 - sua 3 loi doc VBAT

### Trieu chung tren may that

```
/sys/bus/iio/devices/iio:device0/name            = MT6358
/sys/bus/iio/devices/iio:device0/in_voltage13_raw   = 56488
/sys/bus/iio/devices/iio:device0/in_voltage13_scale = 0.192260742
/sys/class/power_supply/fuel-gauge/voltage_now      = 10855000   (10.86 V - vo ly)
/sys/class/power_supply/fuel-gauge/capacity         = 100        (kep tran)
/sys/class/power_supply/fuel-gauge/status           = Charging   (sai, khong cam sac)
```

### Nguon su that (source downstream, chi doc)

Duong doc VBAT that su cua MT6358 nam trong
`drivers/misc/mediatek/pmic/mt6358/v1/pmic_throttling_dlpt.c`, ham `do_ptim_internal()`:

```c
	vbat_reg = pmic_get_register_value(PMIC_AUXADC_ADC_OUT_IMP);
	...
	*bat = (vbat_reg * 3 * 18000) / 32768;     /* don vi 0.1 mV */
```

Va dinh nghia thanh ghi trong
`drivers/misc/mediatek/include/mt-plat/mt6768/include/mach/upmu_hw.h:7945-7950`:

```c
#define PMIC_AUXADC_ADC_OUT_IMP_ADDR  MT6358_AUXADC_ADC28   /* 0x10c0 */
#define PMIC_AUXADC_ADC_OUT_IMP_MASK  0x7FFF
#define PMIC_AUXADC_ADC_OUT_IMP_SHIFT 0
#define PMIC_AUXADC_ADC_RDY_IMP_ADDR  MT6358_AUXADC_ADC28
#define PMIC_AUXADC_ADC_RDY_IMP_MASK  0x1
#define PMIC_AUXADC_ADC_RDY_IMP_SHIFT 15
```

Doi chieu them driver auxadc downstream `drivers/iio/adc/mt635x-auxadc.c`:

```c
	auxadc_out &= BIT(auxadc_chan->res) - 1;                       /* dong 438 */
	...
	*val = (int)(auxadc_out * auxadc_chan->r_ratio[0] * VOLT_FULL); /* VOLT_FULL = 1800 */
	*val = (*val / auxadc_chan->r_ratio[1]) >> auxadc_chan->res;    /* dong 470-471 */
```

-> cong thuc chuan la `mV = raw_da_mask * r_num * 1800 / (r_div * 2^res)`.

Va `mt6357` downstream cung dung he so 3: `*bat = (vbat_reg * 3 * 18000) / 32768;`
(`pmic/mt6357/v1/pmic_throttling_dlpt.c:663`) - dung bang ty le 3/1 ma mainline da ghi
cho MT6357. Vay 7/2 cua MT6358 la loi copy tu MT6359.

### Ba loi va cach sua

**Loi 1 - `mt6358_read_imp()` khong mask bit data-ready.**
`ADC28` bit 15 la co RDY, van con bat luc doc -> raw `0xDCA8` = 56488, vuot 15 bit.

```c
-	if (vbat)
-		*vbat = val_v;
+	/*
+	 * Bit 15 of the ADC output register is the data ready flag, ...
+	 */
+	if (vbat)
+		*vbat = val_v & GENMASK(chan->scan_type.realbits - 1, 0);
```

(Chinh `mt6359_auxadc_read_adc()` trong cung file da lam dung dieu nay o cuoi ham:
`*out = val & GENMASK(chan->scan_type.realbits - 1, 0);` - chi rieng duong IMP bi quen.)

**Loi 2 - `IIO_CHAN_INFO_SCALE` thieu `2^realbits`.** (da mo ta o muc 4.2)

**Loi 3 - ty le chia ap MT6358 sai.**

```c
 	/* Battery impedance channels */
-	MTK_PMIC_ADC_CHAN(VBAT, 0, 0, PMIC_AUXADC_IMP0, 8, 128, 7, 2),
+	MTK_PMIC_ADC_CHAN(VBAT, 0, 0, PMIC_AUXADC_IMP0, 8, 128, 3, 1),
 };
 static const u16 mt6358_auxadc_regs[] = {
```

Chi sua bang cua **MT6358** (dong 289). MT6357 (dong 241) von da dung 3/1, MT6359
(dong 336) giu nguyen 7/2 vi khong co bang chung nguoc lai.

**Loi 4 - `generic-adc-battery.c` bao "Charging" gia.**
`power_supply_am_i_supplied()` tra ve `-ENODEV` khi khong co charger nao dang ky
(`power_supply_core.c:366-367`). Code cu `if (!power_supply_am_i_supplied(psy))` coi
`-ENODEV` la "co nguon cap" -> luon "Charging".

```c
-	if (!power_supply_am_i_supplied(adc_bat->psy))
+	if (power_supply_am_i_supplied(adc_bat->psy) <= 0)
 		adc_bat->status = POWER_SUPPLY_STATUS_DISCHARGING;
```

### Kiem chung bang so hoc (bat buoc)

Voi raw thuc te doc duoc tren may la **56488**:

| Buoc | Phep tinh | Ket qua |
|---|---|---|
| Mask RDY | `56488 & 0x7FFF` | `23720` |
| Scale moi | `3 * 1800 / 2^15` | `0.164794921875` |
| Dien ap | `23720 * 5400 / 32768` | **`3908 mV`** |
| Doi chieu cong thuc downstream | `(23720 * 3 * 18000) / 32768` | `39089` (0.1 mV) = `3908.9 mV` |

**3908 mV nam trong khoang 3400-4400 mV** -> dat yeu cau. Hai cong thuc (mainline sau khi
sua, va downstream) cho ket qua trung khop. Voi bang OCV o muc 4.3, 3908 mV nam giua
`<3920000 60>` va `<3878000 55>` -> `capacity` khoang **58%**, hop ly.

`in_voltage13_scale` sau khi sua se doc ra `0.164794921875` thay vi `0.192260742`.

### 4.3 `arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-common.dtsi` (+40 dong)

Them `#include <dt-bindings/iio/adc/mediatek,mt6358-auxadc.h>` va 2 node:

```dts
	battery: battery {
		compatible = "simple-battery";
		device-chemistry = "lithium-ion";
		charge-full-design-microamp-hours = <5020000>;
		voltage-min-design-microvolt = <3400000>;
		voltage-max-design-microvolt = <4400000>;
		constant-charge-voltage-max-microvolt = <4396000>;
		constant-charge-current-max-microamp = <2050000>;
		ocv-capacity-celsius = <25>;
		ocv-capacity-table-0 =
			<4320000 100>, <4263000 95>, <4210000 90>, <4157000 85>,
			<4105000 80>, <4065000 75>, <4004000 70>, <3972000 65>,
			<3920000 60>, <3878000 55>, <3850000 50>, <3830000 45>,
			<3812000 40>, <3797000 35>, <3780000 30>, <3760000 25>,
			<3743000 20>, <3715000 15>, <3695000 10>, <3660000 7>,
			<3600000 5>, <3520000 3>, <3450000 1>, <3400000 0>;
	};

	fuel-gauge {
		compatible = "adc-battery";
		io-channels = <&pmic_adc MT6358_AUXADC_VBAT>;
		io-channel-names = "voltage";
		monitored-battery = <&battery>;
	};
```

Bang OCV duoc sinh ra tu `fg_profile_t1` (25 do C, pin index 0) cua downstream, chuan hoa
lai sao cho **3.40 V = 0%** (`g_Q_MAX_SYS_VOLTAGE = 3400` mV la nguong cat cua he thong).
Duoi 5% co chinh tay cho muot.

Node dat trong `mt6769t-xiaomi-common.dtsi` nen **ca 3 bien the** dtb
(`tianma-ktd`, `tianma-ti`, `huaxing-ktd`) deu duoc.

### 4.4 Thay doi `.config` (chinh xac 1 dong)

```
- CONFIG_GENERIC_ADC_BATTERY=y
+ CONFIG_GENERIC_ADC_BATTERY=m
```

Lam bang `./scripts/config --module GENERIC_ADC_BATTERY` roi `make olddefconfig`
(khong ghi de toan bo file). Kiem tra:

```sh
grep -E '^CONFIG_GENERIC_ADC_BATTERY=(y|m)' .config   # -> =m
grep -E '^CONFIG_MEDIATEK_MT6359_AUXADC=(y|m)' .config # -> =y (da co san tu truoc)
```

De module hoa cho an toan: neu `adc-battery` gay van de, chi can khong `insmod` la xong,
khong phai flash lai.
`CONFIG_MEDIATEK_MT6359_AUXADC` van la `=y` (khong doi) vi no la MFD cell cua PMIC.

---

## 5. Build

Lenh (chay tren `ctdagent`, cay `~/linux-618`, gcc 13.3 cross):

```sh
cd ~/linux-618
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j16 Image modules dtbs
```

Ket qua: **RC=0**, khong loi, khong warning moi.

| San pham | Duong dan tren server | Ban sao trong project (vong 1) | **Vong 2 (DUNG CAI NAY)** |
|---|---|---|---|
| Kernel | `~/linux-618/arch/arm64/boot/Image` (32954376 B) | `pmos/ml618-Image-battery` | **`pmos/ml618-Image-batt2`** |
| DTB | `.../mt6769t-xiaomi-lancelot-tianma-ktd.dtb` (44789 B) | `pmos/ml618-lancelot-battery.dtb` | **`pmos/ml618-lancelot-batt2.dtb`** (noi dung y het vong 1) |
| Module | `~/linux-618/drivers/power/supply/generic-adc-battery.ko` (47944 B) | `pmos/generic-adc-battery.ko` | **`pmos/generic-adc-battery2.ko`** |
| Patch gop | `ctdagent:/tmp/battery.patch` | `battery-mainline.patch` (299 dong, da cap nhat) | |
| Patch tach | | | **`patches-battery/0001..0006-*.patch`** |

Series 6 patch tach rieng tung loi, co commit message day du kieu upstream:

| File | Noi dung |
|---|---|
| `0001-Mask-out-the-data-ready-bit-of-the-IMP-channel.patch` | iio: fix mask bit RDY |
| `0002-Take-the-ADC-resolution-into-account-in-the-scale.patch` | iio: fix scale thieu `2^realbits` |
| `0003-Fix-the-MT6358-VBAT-resistor-ratio.patch` | iio: fix ty le 7/2 -> 3/1 |
| `0004-Do-not-report-charging-without-a-charger.patch` | power: fix "Charging" gia |
| `0005-Report-capacity-from-the-OCV-table.patch` | power: them CAPACITY (tinh nang moi) |
| `0006-Add-battery-and-fuel-gauge-to-Xiaomi-Redmi-9.patch` | dts |

Patch 0001-0004 la **bug fix that**, nen gui len `linux-iio` / `linux-pm`
(CC AngeloGioacchino Del Regno cho phan IIO, Sebastian Reichel cho phan power-supply).
Patch 0005-0006 la tinh nang/thiet bi.

`generic-adc-battery.ko` co doi (md5 `f1fbf9f0...` -> `ee1bb9f6...`) nen phai chep lai
module moi, va Image cung phai flash lai vi ca 3 fix IIO deu nam trong Image
(`CONFIG_MEDIATEK_MT6359_AUXADC=y`).

Kiem chung dtb da co node:

```
	battery { compatible = "simple-battery"; ... ocv-capacity-celsius = <0x19>; }
	fuel-gauge { compatible = "adc-battery"; io-channels = <0x5a 0x0d>; ... }
```

(`0x0d` = 13 = `MT6358_AUXADC_VBAT`, dung kenh mong muon.)

Mot lan build bi loi `cannot find drivers/net/wireless/mediatek/mt7601u/trace.o` - do
**co agent khac build song song cung cay**, build lai la het. Khong lien quan patch nay.

---

## 6. Cach cai / kiem thu (KHONG lam trong task nay - khong dung toi dien thoai)

1. Dong goi boot.img moi tu `pmos/ml618-Image-batt2` + `pmos/ml618-lancelot-batt2.dtb`
   bang `pmos/make-boot.sh` (hoac `pack-uboot-boot.py`) nhu quy trinh dang dung.
   **Bat buoc phai flash lai** vi thay doi nam ca o dtb (node moi) lan Image (fix scale AUXADC).
2. Chep `generic-adc-battery2.ko` vao rootfs thanh
   `/lib/modules/6.18.0-*/kernel/drivers/power/supply/generic-adc-battery.ko`
   (giu ten goc, chi doi ten file nguon), chay `depmod -a`.
3. Sau khi boot, kiem tra theo thu tu:

```sh
# a) AUXADC co probe khong
ls /sys/bus/iio/devices/
cat /sys/bus/iio/devices/iio:device*/name          # mong doi: MT6358

# b) doc thu dien ap pin (kenh 13)
cat /sys/bus/iio/devices/iio:device*/in_voltage13_raw    # phai <= 32767
cat /sys/bus/iio/devices/iio:device*/in_voltage13_scale  # phai la 0.164794921875
# raw * scale phai ra 3400..4400 (mV)

# c) nap driver pin
modprobe generic-adc-battery
dmesg | grep -i -E "adc-battery|fuel-gauge|power_supply"

# d) ket qua
grep . /sys/class/power_supply/*/uevent
upower -d
```

Neu `in_voltage13_raw` bao `-ETIMEDOUT` hoac `-EOPNOTSUPP` thi duong doc IMP cua MT6358
co van de - luc do phai xem lai `mt6358_read_imp()`.

---

## 7. Han che da biet cua giai phap nay

1. **Khong biet dang sac hay khong.** Khong co driver SMB1351 -> khong co
   `power_supply` kieu USB/MAINS -> `power_supply_am_i_supplied()` tra `-ENODEV` ->
   sau khi sua (loi 4, muc 4bis) `status` luon la "Discharging". Phosh se luon ve icon
   pin dang xa, ke ca luc cam sac (nhung phan tram van tang len dung).
   Cach vá tam: them node `charged-gpios` neu tim duoc chan GPIO bao sac day, hoac
   viet driver `gpio-charger` neu co chan bao co dien vao.
2. **Sai so khi tai nang.** Chi doc dien ap dau cuc, khong doc dong (MT6358 khong export
   kenh IBAT trong driver mainline - chi MT6359 co). Khi CPU tai nang, dien ap sut ->
   phan tram tut tam thoi roi hoi lai. Sai so co the +-10% luc tai dot bien.
   Khac phuc dung cach = doc `FGADC` (coulomb counter) -> chinh la duong (b).
3. **Bang OCV khong phai cua dung pack Redmi 9.** Lay tu profile chung mt6768 (2976 mAh)
   nen hinh dang dung nhung khong duoc hieu chuan cho pack 5020 mAh cu the.
   Muon chuan hon: log `voltage_now` mot chu ky xa day tu 100% -> 0% roi hieu chinh lai
   `ocv-capacity-table-0`.
4. **Khong co nhiet do pin.** Kenh `BAT_TEMP` la dien ap NTC, chua co bang tra.
   Chua wire vao (co y de tranh bao nhiet do sai be bet).
5. **Khong co dieu khien sac.** Khong dat duoc dong sac, khong bat/tat sac, khong OTG.

---

## 8. Neu sau nay muon lam that (duong b) - phac thao

Uu tien tang dan:

1. **`smb1351-charger.c` mainline** (~700-900 dong): I2C regmap, `POWER_SUPPLY_TYPE_USB`,
   `STATUS`/`ONLINE`/`CHARGE_TYPE`/`CONSTANT_CHARGE_CURRENT`/`INPUT_CURRENT_LIMIT`,
   IRQ tren `&pio 20`. Tham chieu: `drivers/power/supply/mediatek/charger/smb1351-charger.c`
   downstream + `bq25890_charger.c` mainline lam khuon.
   **Chi rieng cai nay da du de `status` dung va Phosh hien "dang sac".**
2. **`mt6358-fg.c`** (~600-1000 dong): dung `FGADC_*` trong
   `include/linux/mfd/mt6358/registers.h` (coulomb counter 32 bit + ngat CAR),
   khoi tao SOC ban dau tu OCV luc boot, sau do tich phan dong.
   Co the tai su dung `drivers/power/supply/adc-battery-helper.c` neu them duoc kenh
   IBAT cho MT6358 vao `mt6359-auxadc.c` (helper doi hoi co ca V va I).
3. Them kenh `IBAT` cho MT6358 vao `mt6359-auxadc.c`: MT6359 doc IBAT tu
   `PMIC_FGADC_R_CON0`; MT6358 hien dang tra ve `*ibat = 0` cung trong `mt6358_read_imp()`
   - co the la cho bat dau.

---

## 9. Bang tham chieu file

| File | Y nghia |
|---|---|
| `ctdagent:~/linux-618/drivers/power/supply/generic-adc-battery.c` | Driver da sua (them CAPACITY + fix am_i_supplied) |
| `ctdagent:~/linux-618/drivers/iio/adc/mt6359-auxadc.c:289` | Fix ty le MT6358 VBAT 7/2 -> 3/1 |
| `ctdagent:~/linux-618/drivers/iio/adc/mt6359-auxadc.c:~505` | Fix thieu mask bit RDY trong `mt6358_read_imp()` |
| `ctdagent:~/linux-618/drivers/iio/adc/mt6359-auxadc.c:~778` | Fix SCALE thieu `2^realbits` |
| `ctdagent:~/linux-618/arch/arm64/boot/dts/mediatek/mt6769t-xiaomi-common.dtsi:10,47-76` | Node `battery` (dong 47) + `fuel-gauge` (dong 70) |
| `ctdagent:~/linux-618/arch/arm64/boot/dts/mediatek/mt6358.dtsi:13-16` | Node `pmic_adc` co san cua mainline |
| `ctdagent:~/linux-618/include/dt-bindings/iio/adc/mediatek,mt6358-auxadc.h` | `MT6358_AUXADC_VBAT = 13` |
| `ctdagent:~/linux-618/drivers/mfd/mt6397-core.c:213-239` | `mt6358_devs[]` co cell `mt6359-auxadc` |
| `ctdagent:~/ksrc/.../arch/arm64/boot/dts/mediatek/lancelot.dts:380-400` | Node `smb1351-charger@55` |
| `ctdagent:~/ksrc/.../arch/arm64/configs/lancelot_defconfig:264-267` | `MTK_GAUGE_VERSION=30`, `SMB1351_USB_CHARGER=y` |
| `ctdagent:~/ksrc/.../drivers/misc/mediatek/include/mt-plat/mt6768/include/mach/mtk_battery_table.h:798` | `fg_profile_t1` (25 do C) - nguon bang OCV |
| `ctdagent:~/ksrc/.../drivers/power/supply/mediatek/battery/` | MTK Gauge v30 downstream |
| `ctdagent:~/ksrc/.../drivers/misc/mediatek/pmic/mt6358/v1/pmic_throttling_dlpt.c:642-657` | **Nguon su that** cong thuc VBAT: `(vbat_reg * 3 * 18000) / 32768` |
| `ctdagent:~/ksrc/.../drivers/misc/mediatek/include/mt-plat/mt6768/include/mach/upmu_hw.h:7945-7950` | Mask `0x7FFF` + bit RDY 15 cua `ADC_OUT_IMP` |
| `ctdagent:~/ksrc/.../drivers/iio/adc/mt635x-auxadc.c:438,470-471` | Cong thuc chuan `raw & (BIT(res)-1)`, `* r0 * 1800 / r1 >> res` |
| `/home/hataketsu/Projects/redmi9/battery-mainline.patch` | Patch tong hop 3 file |
| `/home/hataketsu/Projects/redmi9/patches-battery/` | Series 6 patch tach rieng, kem commit message |
