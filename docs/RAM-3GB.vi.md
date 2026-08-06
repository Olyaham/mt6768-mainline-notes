# Linux mainline chi nhan ~871 MB tren Redmi 9 (lancelot)

> **DA XONG — ket qua cuoi cung, do that tren may.**
>
> ```
> MemTotal          : 2647064 kB   (truoc: 874832 kB)
> memory reg        : 40000000 + c0000000        = 3 GiB tron
> u-boot,lk-memory  : 40000000+c0000000          (doc tu FDT cua LK @ 0x4bc80000)
> lk-resv-copy-early: rc=0 them=12 bo-qua=6 memrsv=12/12
> lk-resv-copy      : rc=0 them=0  bo-qua=18 memrsv=0/12   (idempotent, dung)
> /proc/iomem       : 7c000000-7cbfffff reserved  (ccci-18 da duoc bao ve)
> dmesg "Reserved memory ... failed" : 0
> root              : rw
> ```
>
> Stress 10 phut: cap phat 2048 MB + kiem mau 4 vong = 0 khoi lech; ghi/xoa
> cache/doc lai 1,2 GB = 0 tep lech; ep 8 luong CPU 6 phut (load 8,44) = qua;
> 0 loi EXT4; 0 Oops/BUG; 0 dich vu failed.
>
> **Ba thay doi lam nen ket qua nay, khong co trong than bai duoi day:**
>
> 1. **Chep vung dat truoc SOM**, trong `board_late_init()` chu khong chi
>    `ft_board_setup()`. `image_setup_linux()` goi
>    `boot_fdt_add_mem_rsv_regions()` roi `boot_relocate_fdt()` **truoc**
>    `image_setup_libfdt()`, nen den luc `ft_board_setup()` chay thi U-Boot da
>    chon xong cho dat dtb — va no chon giua `mblock-18-ccci`
>    (`0x7c000000+0xc00000`), vung chia se voi modem.
> 2. **Bo `no-map`** cho 12 vung chep tu LK. Trong `of_reserved_mem.c` cua 6.18,
>    vung `no-map` giao voi vung da giu bi tra `-EBUSY` **im lang** — mat sach
>    su bao ve. Bo di thi du **12/12** vung duoc bao ve. Sau vung bao mat that
>    (`tee`, `atf`, framebuffer, ram_console, pstore, minirdump) nam trong nhom
>    bo qua nen van giu `no-map` cua mainline.
> 3. **`mt6768_grow()`** — `fdt_open_into()` chi ghi lai truong `totalsize`,
>    khong xin them bo nho. Sau `boot_relocate_fdt()` thi libfdt DA biet no co
>    `CONFIG_SYS_FDT_PAD` = 12 KiB trong; noi them nua la khai khong co thuc va
>    cac lan ghi sau tran ra ngoai vung LMB. Ban v6 tran 10752 byte, chay duoc
>    chi vi cho ke ben tinh co con trong.
>
> Phan con lai cua tai lieu la nhat ky theo dung thu tu no xay ra, ke ca hai
> ket luan sai o muc 4 va muc 5. Doan canh bao ben duoi la trang thai o vong 4,
> khong phai trang thai cuoi.

---

> **TRANG THAI VONG 4 (da vuot qua).** Vong 3 da ghi duoc node memory,
> nhung khai 3 GiB **lam hong du lieu the nho** (EXT4 bad extent, nhi phan doc
> len thanh rac). Ban hien tai (v4) **da quay ve con so an toan `0x3e605000`**
> va chi lam viec do dac: doc danh sach `reserved-memory` that ma LK de lai.
>
> Bai hoc: **biet tong dung luong KHONG DU de khai bao vung nho** — phai biet
> ca danh sach cac lo firmware nam trong do.
>
> Muc 4 va muc 5 co ket luan sai, da danh dau tai cho.

---


## 1. So RAM that: 0x40000000 .. 0xFFFF6000 (3 GiB tru 40 KiB)

Bang chung truc tiep, khong phai suy doan. Nhan **downstream 4.14 do chinh LK nap
tren dung may nay**, log luu san trong `logs/pmos-v4/console-ramoops`:

```
[    0.000000] memory  : 0xffffffe6c0000000 - 0xffffffe77fff6000   (  3071 MB)
[    0.000000] On node 0 totalpages: 750517
[    0.000000] Memory: 2570284K/3002068K available (... 327680K cma-reserved)
```

Anh xa tuyen tinh cua arm64 bat dau tai dia chi vat ly thap nhat = `0x40000000`.
Hieu hai dau:

```
0x7_7fff6000 - 0x6_c0000000 = 0xBFFF6000 = 3 221 200 896 B = 3071,96 MiB
```

=> RAM that trai tu **0x40000000** den **0xFFFF6000**.

Kiem tra cheo: `totalpages 750517 x 4096 = 3 074 117 632 B = 3002068 KB`, khop
dung dong `Memory:`. Phan chenh ~140 MiB so voi ca dai la cac vung `no-map`
(tee 66 MiB, lk-framebuffer 34,3 MiB, atf, ram_console/pstore, ...).

40 KiB cuoi (`0xFFFF6000..0xFFFFF000`) bi downstream cat ra khoi memblock lam ION
carveout — `logs/bootloop-original/last_kmsg`:

```
[    0.250616] [ION]ion_carveout_heap_create: addr 0xffff6000, size 36864, bit32: 0
```

Chip co du 3 GiB tron (toi `0x1_0000_0000`), nhung o day khai **dung con so ma
nhan downstream that su duoc cap** — `0xBFFF6000` — lay bang chung lam chuan,
khong lam tron len `0xC0000000`.

## 2. Nguyen nhan that (khac voi phong doan ban dau)

Phong doan ban dau la `dram_init()` ghi de node memory cua dtb Linux. **Sai.**
Da kiem chung:

* `fdt_fixup_memory(gd->fdt_blob, ...)` trong `dram_init()` ghi vao
  `gd->fdt_blob` = dtb **built-in cua chinh U-Boot** (`CONFIG_OF_SEPARATE=y`),
  khong phai dtb trao cho Linux. No chi ghi lai dung con so vua doc ra tu do —
  vo nghia.
* `ft_board_setup()` (cho duy nhat U-Boot dung toi dtb cua Linux) **chua bao gio
  chay**: `CONFIG_OF_BOARD_SETUP` khong duoc bat.
  `grep -E '^CONFIG_OF_BOARD_SETUP=y' .config` -> khong khop.
* Nen U-Boot **khong he dung** vao node memory cua dtb Linux. Con so `0x3e605000`
  nam san trong chinh file dtb mainline:

```
$ dtc -I dtb -O dts -o - pmos/ml618-lancelot-batt2.dtb | grep -A3 memory@
	memory@40000000 {
		device_type = "memory";
		reg = <0x00 0x40000000 0x00 0x3e605000>;
	};
```

`0x3e605000` = 998 MiB; tru cac vung dat truoc con ~871 MiB = dung `MemTotal`
da do. Khop hoan toan.

Ghi chu phu: `ft_board_setup()` ban cu con doc dtb cua LK qua env
`prevbl_fdt_addr`, nhung `CONFIG_SAVE_PREV_BL_FDT_ADDR` cung khong bat nen env do
khong bao gio ton tai. Duong doc FDT cua LK vi vay **da chet san**.

## 3. Da sua gi

### `configs/mt6768_defconfig`
```
+CONFIG_OF_BOARD_SETUP=y
```
De `image_setup_libfdt()` goi `ft_board_setup()` truoc khi `booti` trao dtb.
Da xac nhan `.config` chi doi dung dong nay (diff truoc/sau).

### `arch/arm/mach-mediatek/mt6768/init.c`

1. Them hang so kem chu thich bang chung:
```c
#define MT6768_LANCELOT_DRAM_BASE	0x40000000ULL
#define MT6768_LANCELOT_DRAM_SIZE	0xbfff6000ULL
```

2. `dram_init()`: **bo** loi goi `fdt_fixup_memory(gd->fdt_blob, ...)` (vo nghia,
   gay hieu nham). `gd->ram_size` **giu nguyen** = `0x3dcb0000` doc tu DTS
   built-in.

3. `ft_board_setup()`: viet lai, viec chinh la
```c
fdt_fixup_memory(blob, MT6768_LANCELOT_DRAM_BASE, MT6768_LANCELOT_DRAM_SIZE);
```
   va **khong con tra ve loi khi thieu dtb cua LK**. Ban cu tra ve `-EINVAL` —
   `image_setup_libfdt()` coi moi gia tri khac 0 la hong va bo han viec boot
   ("must RESET the board to recover"), tuc la chi can bat `OF_BOARD_SETUP` len
   la may khong boot noi. Day la mot cai bay that, da go.

### Tach bach hai con so (quan trong)

| Con so | Gia tri | Dung o dau |
|---|---|---|
| `gd->ram_size` / `mt6768_mem_map[1].size` | `0x3dcb0000` (0x40000000..0x7dcb0000) | U-Boot relocate + anh xa MMU. **KHONG doi.** |
| `MT6768_LANCELOT_DRAM_SIZE` | `0xbfff6000` (0x40000000..0xffff6000) | Chi ghi vao dtb cua Linux |

Da kiem lai dtb built-in sau khi build:
```
$ fdtget u-boot.dtb /memory reg
0 1073741824 0 1036713984      # = 0x40000000, 0x3dcb0000  -> khong doi
```

## 4. Da kiem chung `fdt_fixup_memory()` khong pha `reserved-memory`

> **SAI SOT CUA MUC NAY — xem muc 12.** Phep kiem chung offline duoi day
> **viet lai** logic cua `fdt_fixup_memory_banks()` thay vi goi chinh no. Ket
> luan ve *ngu nghia* thi dung, nhung no che mat mot su that quyet dinh:
> tren cau hinh nay `fdt_fixup_memory()` **khong duoc bien dich** — no la mot
> ham rong `return 0`. Do chinh la ly do vong 1 va vong 2 khong an gi.


Doc ma `boot/fdt_support.c`: `fdt_fixup_memory_banks()` chi dat lai hai thuoc
tinh `device_type` va `reg` cua node `/memory`. **Khong dung toi
`/reserved-memory`.**

Da chay thu that: bien dich mot chuong trinh host dung **chinh libfdt cua cay
U-Boot nay**, lap lai y het logic do, tren dung file dtb mainline dang dung:

```
TRUOC: node 'memory@40000000', reg len=16: 00000000 40000000 00000000 3e605000
  totalsize=44789
TRUOC /reserved-memory: atf@4ce00000, mtk-ram-console@4d000000,
  mtk-pstore-tail@4d09f000, tee@70000000, lk-framebuffer@7dcb0000,
  ramoops@4d05f000   (6 node)

>>> fixup(0x40000000, 0xbfff6000)  -> node tim duoc: 'memory@40000000', ket qua = 0

SAU:   node 'memory@40000000', reg len=16: 00000000 40000000 00000000 bfff6000
  totalsize=44789
SAU /reserved-memory: ... y nguyen 6 node
so node /memory* o goc: 1
```

Ba diem quan trong:

* Node ten `memory@40000000` **duoc tim thay** khi tra bang ten `memory`
  (`fdt_nodename_eq_()` so ten sau khi bo phan `@dia-chi`), nen **khong sinh ra
  node memory thu hai**.
* `totalsize` **khong doi** (44789) — thuoc tinh `reg` moi dai bang cu
  (`#address-cells=2`, `#size-cells=2`), nen khong can noi cho blob.
* Ca 6 vung dat truoc con nguyen: `atf@4ce00000`, `mtk-ram-console@4d000000`,
  `ramoops@4d05f000`, `mtk-pstore-tail@4d09f000`, `tee@70000000`,
  `lk-framebuffer@7dcb0000`.

Them nua, `arch_fixup_fdt()` chay **truoc** `ft_board_setup()` trong
`image_setup_libfdt()`, va `CONFIG_ARCH_FIXUP_FDT_MEMORY` van tat — nen khong ai
ghi de len con so cua minh.

## 5. Vung nho o nua tren: co gi nguy hiem khong?

> **KET LUAN CUA MUC NAY SAI — xem muc 13.** Muc nay ket luan "khong dam vao
> carve-out co dinh nao" tu viec DTS downstream chi khai cap phat dong. Nhung
> cac vung dia chi CO DINH **khong nam trong DTS downstream** — LK cam thang
> vao dtb luc chay. Khai 3 GiB theo ket luan nay da lam **hong du lieu the nho**
> that.

Da soi `pmos/downstream.dtb`. Moi vung dat truoc nam o nua tren deu la **cap phat
dong** (`size` + `alloc-ranges`, khong co `reg` co dinh) — nghia la nhan tu chon
dia chi luc chay, khong phai carve-out phan cung:

| Node | Kieu | Ghi chu |
|---|---|---|
| `zmc-default` (zone movable cma) 0x2d000000 | dong | CMA, nhan tu quan ly |
| `reserve-memory-sspm_share` 0x510000 | dong | chi cap khi driver SSPM chay |
| `reserve-memory-scp_share` 0x300000 | dong | mainline khong nap SCP |
| `consys-reserve-memory` 0x400000 | dong | |
| `wifi-reserve-memory` 0x300000 | dong | |
| `soter-shared-mem` 0xc00000 | dong | dem chia se voi TEE, chi dung khi goi |
| `ion-carveout-heap` 0x9000 | dong | da nam ngoai 0xBFFF6000 |

Toan bo vung **dia chi co dinh** do LK cam vao (atf, ram_console, pstore,
minirdump, tee, lk-framebuffer) deu nam **duoi 0x80000000** va deu da co trong
`reserved-memory` cua DTS mainline. Nen phan mo them
(`0x7e605000..0xffff6000`) khong dam vao carve-out co dinh nao.

## 6. Build

```
cd /home/hataketsu/Projects/redmi9/mt6768-uboot
make mt6768_defconfig
make CROSS_COMPILE=aarch64-linux-gnu- -j$(nproc)
```
Build sach, khong loi.

Ban vong 1 (da nap thu, khong an — xem muc 11):
```
u-boot.bin  575864 bytes   md5 ffc732fb00da329df152cb1e5b94e670
```

**Ban dang dung la vong 2** (muc 11.8):
```
u-boot.bin  576528 bytes   md5 95b245b0bf34a12c9eb0d0cf147890e5
```

> Canh bao ve cach xac nhan ban build: `System.map: T ft_board_setup` va
> `strings u-boot.bin | grep 'RAM cho Linux'` **khong chung minh gi ca** —
> `init.c` dinh nghia ham do vo dieu kien nen no luon co mat. Cho phai kiem la
> **noi goi** trong `image_setup_libfdt()`, xem muc 11.2.

## 7. Dong anh boot

```
cd /home/hataketsu/Projects/redmi9/pmos
python3 pack-uboot-payload.py <anh-mau.img> ../mt6768-uboot/u-boot.bin \
        ml618-Image-batt2 ml618-lancelot-batt2.dtb boot-uboot.img
python3 avbtool.py add_hash_footer --image boot-uboot.img \
        --partition_name recovery --partition_size 67108864 --algorithm NONE
```

**Luu y ve `--partition_name`.** Vong thu an toan trong `uboot-cycle.sh` nap vao
phan vung **`recovery`** (`fastboot flash recovery` + `fastboot reboot recovery`)
chu khong phai `boot`: BCB van rong, nen U-Boot treo thi watchdog reset va may tu
ve LineageOS. Neu nap vao `boot` thi mat duong lui do. Ten trong
`--partition_name` phai khop dung phan vung se nap, neu khong AVB bao sai.

## 8. Dau hieu nhan biet va duong lui

**Chay dung** — tren man hinh / trong `/sys/fs/pstore/console-ramoops`:

```
DRAM:  988.7 MiB                                   <- BINH THUONG, khong doi
ft_board_setup: RAM cho Linux: 0x40000000 + 3071 MiB
```

Dong `DRAM: 988.7 MiB` **van giu nguyen** — do la `gd->ram_size` danh cho
relocate cua U-Boot, co tinh giu nho. Thay dong nay khong doi **khong phai la
that bai**. Dong thu hai moi la thu can nhin.

Sau khi Linux len: `MemTotal` phai vao khoang **2,8 – 2,95 GB** (~2 900 000 kB),
va `/proc/iomem` phai co dai `System RAM` keo toi gan `ffff5fff`.

**Cac kieu hong va cach nhan ra:**

| Dau hieu | Nghia | Xu ly |
|---|---|---|
| `ERROR: board-specific fdt fixup failed: ...` roi `must RESET the board` | `ft_board_setup()` tra ve loi, U-Boot bo boot | Doc ma loi fdt in kem; gan nhu chac chan la blob het cho |
| U-Boot chay toi `ft_board_setup: RAM cho Linux: ...` roi kernel im, khong co dong nao cua Linux | kernel dam vao vung khong phai RAM hoac vung bao mat o nua tren | Ha `MT6768_LANCELOT_DRAM_SIZE` xuong `0x3e605000` (tra ve nguyen trang) |
| Linux len duoc nhung chet ngau nhien / `Synchronous External Abort` sau vai phut | co carve-out an o nua tren ma minh chua biet | Ha dan: thu `0x80000000` (2 GiB) truoc, roi `0xbfff6000` |
| U-Boot treo ngay sau `DRAM:` | KHONG phai loi nay — do la loi MMU/relocate cu | Kiem lai `gd->ram_size` con la `0x3dcb0000` khong |

**Duong lui, hai muc:**

1. *Lui phan mem*: doi mot dong
   `#define MT6768_LANCELOT_DRAM_SIZE 0xbfff6000ULL` -> `0x3e605000ULL` trong
   `arch/arm/mach-mediatek/mt6768/init.c`, build lai. Ve dung hanh vi cu.
   Hoac triet de hon: bo `CONFIG_OF_BOARD_SETUP=y` khoi
   `configs/mt6768_defconfig`.

2. *Lui tren may*: khong can. Nap vao `recovery` bang `fastboot reboot recovery`
   thi BCB van rong; U-Boot hong -> watchdog reset -> may ve LineageOS o phan
   vung `boot` sau ~50 giay. Log cua lan hong nam lai o
   `/sys/fs/pstore/console-ramoops`. **Khong dat BCB `boot-recovery`** — lam vay
   la mat ca hai duong lui cung luc (da dinh mot lan, phai cuu bang mtkclient
   qua BROM).

## 9. Rui ro con lai — noi thang

* Con so `0xBFFF6000` la **chac**: lay tu log nhan downstream chay that tren
  chinh may nay, kiem cheo bang hai phep tinh doc lap.
* Cho **chua chac 100%** la: trong dai moi mo them
  (`0x7e605000..0xffff6000`) co vung nao ma the gioi bao mat (ATF/TEE) dang dung
  ma khong khai bao ra dtb hay khong. Da soi `downstream.dtb` va khong thay
  carve-out dia chi co dinh nao o do — nhung khong the loai tru tuyet doi bang
  cach doc ma tinh. Chi lan nap dau tien moi tra loi duoc.
* Neu muon **an toan hon nua o lan thu dau**, dat tam
  `MT6768_LANCELOT_DRAM_SIZE = 0x80000000` (2 GiB, toi `0xc0000000`) — van gap
  doi hien tai, ma khong cham toi nua tren xa la. Boot duoc roi hay nang len
  `0xbfff6000`.

## 10. Cach khac (khong lam, ghi de biet)

Sua thang node `memory@40000000` trong DTS mainline
(`mt6769t-xiaomi-lancelot-tianma-ktd.dts` tren ctdagent) tu `0x3e605000` thanh
`0xbfff6000`. Don gian hon, nhung dang co nhieu agent khac lam tren cay
`~/linux-618` nen khong dung toi. Neu sau nay lam thi **bo**
`CONFIG_OF_BOARD_SETUP=y` di, dung de hai cho cung sua mot node.

---

# 11. Vong 2 — nap thu khong an, truy tiep

## 11.1 Gia thuyet `images->ft_len == 0` bi bac bo

Da doc `boot/image-fdt.c` trong chinh cay nay. Nhanh `no_fdt:` cua
`boot_get_fdt()` khong chi de `of_size = 0`, no de **ca hai**:

```c
int boot_get_fdt(void *buf, const char *select, uint arch,
		 struct bootm_headers *images, char **of_flat_tree,
		 ulong *of_size)
{
	*of_flat_tree = NULL;     <-- ca dia chi cung bi xoa
	*of_size = 0;
	...
no_fdt:
	debug("Continuing to boot without FDT\n");
	return 0;
```

Nen `ft_len == 0` keo theo `ft_addr == NULL`. Ma `boot_jump_linux()` cua arm64
trao dung `images->ft_addr` cho nhan:

```c
armv8_switch_to_el2((u64)images->ft_addr, 0, 0, 0, images->ep, ES_TO_AARCH64);
```

Neu `ft_len` bang 0 thi nhan nhan `x0 = NULL`, khong co dtb, **khong the boot**.

Con mot khoa nua: `arch/arm/lib/bootm.c boot_prep_linux()`

```c
if (CONFIG_IS_ENABLED(OF_LIBFDT) && IS_ENABLED(CONFIG_LMB) && images->ft_len) {
	if (image_setup_linux(images)) panic("FDT creation failed!");
} else if (BOOTM_ENABLE_TAGS) {
	...
} else {
	panic("FDT and ATAGS support not compiled in\n");
}
```

Tren cau hinh nay `BOOTM_ENABLE_TAGS` **bang 0** — khong co
`CONFIG_SETUP_MEMORY_TAGS`, `CMDLINE_TAG`, `INITRD_TAG`, `REVISION_TAG`,
`SERIAL_TAG` (da kiem bang `grep -E '^CONFIG_X='`, ca nam deu khong dat). Nen
neu `ft_len == 0` thi U-Boot **panic ngay**, khong the ra toi nhan.

May da boot len Linux, voi dung dtb mainline. => `ft_len != 0` =>
`image_setup_linux()` -> `image_setup_libfdt()` -> `ft_board_setup()` **da chay**.

## 11.2 Bang chung binary o vong truoc khong chung minh dieu gi

Hai chi dau da dung de xac nhan ban build **deu vo gia tri**:

* `System.map: T ft_board_setup` — `init.c` dinh nghia ham nay **vo dieu kien**,
  khong bao boc trong `#ifdef`. No co mat du `CONFIG_OF_BOARD_SETUP` bat hay tat.
* `strings u-boot.bin | grep 'RAM cho Linux'` — cung the, chuoi nam trong than
  ham do.

Cho phai kiem la **noi goi**, trong `image_setup_libfdt()`. Da dich nguoc:

```
$ aarch64-linux-gnu-objdump -d u-boot | awk '/<image_setup_libfdt>:/,/^$/' | grep 'bl'
    4008b1c4:  bl  40082090 <arch_fixup_fdt>
    4008b238:  bl  40082abc <ft_board_setup>      <-- co that
```

Va `CONFIG_LMB=y`, `CONFIG_OF_LIBFDT=y`, `CONFIG_OF_BOARD_SETUP=y` (kiem bang
`grep -E '^CONFIG_X='`). Nen trong **ban build nay** duong sua chac chan co.

## 11.3 Ket luan: rat co the U-Boot da khong chay

Gop 11.1 va 11.2: neu may that su chay ban U-Boot nay va vao Linux qua `booti`,
thi node memory **buoc phai** doi. No khong doi. Nen mot trong hai tien de sai —
kha nang cao nhat la **may khong boot qua ban U-Boot nay**.

Mot dau hieu phu ung ho: bao cao la `/sys/fs/pstore` khong co ban ghi console
nao. Neu U-Boot chay thi driver `serial_memlog` phai ghi vao vung console cua
ramoops.

## 11.4 KIEM TRA NGAY, khong can nap lai, khong can log

Chay tren may **dang boot san**:

```
cat /proc/cmdline
```

Hai ket qua phan biet ro rang:

**U-Boot CO chay** — `fdt_chosen()` ghi de `/chosen/bootargs` bang env `bootargs`
trong `include/configs/mt6768.h`, nen se ra dung chuoi nay:
```
console=tty0 earlycon root=PARTUUID=1ace1007-02 rootwait rw loglevel=4 clk_ignore_unused pd_ignore_unused audit=0
```

**U-Boot KHONG chay** (LK nap thang nhan) — se ra cmdline trong header anh boot,
da doc ra tu chinh cac anh trong `pmos/`:
```
console=tty0 loglevel=7 log_buf_len=8M panic=20 consoleblank=0 bootopt=64S3,32N2,64N2 pmos_boot_uuid=... pmos_root_uuid=...
```

Khong the nham: chuoi thu nhat co `root=PARTUUID=1ace1007-02` va `earlycon`,
chuoi thu hai co `log_buf_len=8M` va `pmos_*_uuid`. (dtb mainline tu no chi khai
`/chosen/bootargs = "clk_ignore_unused"`, nen bat ky chuoi dai nao cung la do
mot trong hai bootloader viet vao.)

Neu ra chuoi thu hai thi **toan bo van de chi la anh boot da nap khong chay
U-Boot** — khong phai loi ma nguon.

## 11.5 Kiem anh boot truoc khi nap (nen lam moi lan)

Da them `pmos/check-uboot-in-img.py`. No lay o kernel cua anh boot, giai gzip,
so md5 voi `u-boot.bin` tren dia:

```
$ ./check-uboot-in-img.py boot-uboot.img ../mt6768-uboot/u-boot.bin
o kernel  : 259971 B tren dia, 573392 B sau giai nen
  md5 trong anh : 44a58bf16076f74ccde7d8cfcc8bab3f  (573392 B)
  md5 tren dia  : 95b245b0bf34a12c9eb0d0cf147890e5  (576528 B)
  => KHONG KHOP - anh nay KHONG chua ban build do
```

(Vi du that o tren la `pmos/boot-ml618-batt2.img`, dong luc 15:23 — truoc ban
build dau tien luc 15:49, nen khong khop la dung.)

## 11.6 Da them: sua RAM som, khong phu thuoc `booti`

De khong con phu thuoc vao duong FDT cua `booti`, `board_late_init()` bay gio
sua thang vao dtb dang nam san trong RAM, **truoc khi** bootcmd chep no:

* LK nap ramdisk cua anh boot toi `0x47c80000` (truong `raddr`, da doc lai tu
  chinh anh). `pack-uboot-payload.py` dat dtb tai `DTB_OFFSET = 0x2400000`.
  => dtb o `0x4a080000` — dung dia chi bootcmd dang `cp.b`.
* Neu cho do khong co magic FDT thi quet `0x47c80000..0x4d000000` buoc 4 KiB.
  Khong thay thi khong lam gi (im lang, khong hong).
* Chi can U-Boot chay toi `board_late_init()` la an. Khong dinh gi toi `booti`,
  `image_setup_libfdt`, LMB hay `ft_len`.

`ft_board_setup()` van giu nguyen. Hai duong doc lap, chay ca hai cung duoc —
ghi cung mot gia tri.

## 11.7 Dau xac nhan trong dtb — tu chan doan, khong can log

Vi khong doc duoc log U-Boot, moi duong sua cam mot thuoc tinh rieng vao
`/chosen`. Sau khi Linux len:

```
ls /proc/device-tree/chosen/
cat /proc/device-tree/chosen/u-boot,ram-fixup-early
cat /proc/device-tree/chosen/u-boot,ram-fixup-booti
cat /proc/cmdline
xxd /proc/device-tree/memory@40000000/reg
grep MemTotal /proc/meminfo
```

Bang doc ket qua:

| `-early` | `-booti` | Nghia | Lam gi tiep |
|---|---|---|---|
| khong | khong | **U-Boot khong he chay** | Kiem anh boot bang `check-uboot-in-img.py`; doi chieu `/proc/cmdline` (muc 11.4) |
| co | khong | U-Boot chay, nhung duong FDT cua `booti` khong chay | Gia thuyet `ft_len` cua ban dung sau het; nhung RAM van duoc sua roi nen khong con la van de |
| co | co | Ca hai duong deu chay | Neu `reg` van la `3e605000` thi co thu gi ghi de sau `image_setup_libfdt` — bao lai |
| khong | co | Chi duong booti chay | Binh thuong, du dung |

Neu `reg` doc ra la `00000000 40000000 00000000 bfff6000` va `MemTotal` khoang
2,8–2,95 GB thi xong.

## 11.8 Ban build vong 2

```
u-boot.bin  576528 bytes
md5  95b245b0bf34a12c9eb0d0cf147890e5
```

Da kiem chung lai offline tren dung file `pmos/ml618-lancelot-batt2.dtb`, chay
ca hai luot sua lien tiep bang chinh libfdt cua cay U-Boot nay:

```
dtb goc 44789 byte, cua so cp.b = 65536 byte
--- luot 1: u-boot,ram-fixup-early ---
  ket qua=0  node='memory@40000000' reg= 00000000 40000000 00000000 bfff6000
  totalsize=45301 (con cach tran cua so 20235 byte)
--- luot 2: u-boot,ram-fixup-booti ---
  ket qua=0  node='memory@40000000' reg= 00000000 40000000 00000000 bfff6000
  totalsize=45813 (con cach tran cua so 19723 byte)

/chosen sau cung:
   u-boot,ram-fixup-booti     = 40000000+bfff6000
   u-boot,ram-fixup-early     = 40000000+bfff6000
   bootargs                   = clk_ignore_unused

node /memory* o goc: 1   |   node reserved-memory: 6
```

Sua hai lan lien tiep van dung mot gia tri, blob phinh tong cong 1024 byte, con
cach tran cua so `cp.b 0x10000` gan 20 KiB. Van dung mot node `/memory` va du 6
node `reserved-memory`.

---

# 12. Vong 3 — DA TIM RA NGUYEN NHAN THAT

## 12.1 `fdt_fixup_memory()` la ham rong

`include/fdt_support.h` dong 131–140:

```c
#ifdef CONFIG_ARCH_FIXUP_FDT_MEMORY
int fdt_fixup_memory_banks(void *blob, u64 start[], u64 size[], int banks);
int fdt_set_usable_memory(void *blob, u64 start[], u64 size[], int banks);
#else
static inline int fdt_fixup_memory_banks(void *blob, u64 start[], u64 size[],
					 int banks)
{
	return 0;
}
#endif
```

Trong `boot/fdt_support.c`, ban that cua `fdt_fixup_memory_banks()` (dong 520)
nam **trong** `#ifdef CONFIG_ARCH_FIXUP_FDT_MEMORY` (dong 496 … 607), con
`fdt_fixup_memory()` (dong 609) nam **ngoai** — nen no goi cai stub inline.

`mt6768_defconfig` co san dong `# CONFIG_ARCH_FIXUP_FDT_MEMORY is not set`.

=> `fdt_fixup_memory()` **khong lam gi ma van tra ve 0**.

Bang chung trong chinh binary da build:

```
$ grep -c fdt_fixup_memory_banks System.map
0                              <- ban that khong duoc bien dich

$ objdump -d u-boot | awk '/<fdt_fixup_memory>:/,/^$/'
000000004008a908 <fdt_fixup_memory>:
    4008a908:  52800000   mov  w0, #0x0
    4008a90c:  d65f03c0   ret
```

Hai lenh. `return 0`. Het.

## 12.2 Khop 100% voi moi thu do duoc

* Dau `/chosen/u-boot,ram-fixup-*` chi duoc ghi **khi `fdt_fixup_memory()` tra
  ve 0** (ma vong 2: `if (err) return err;` dat truoc doan ghi dau). Ham rong
  luon tra ve 0 => dau **luon** duoc ghi.
* `reg` khong bao gio bi cham => giu nguyen `3e605000`.
* Ca hai duong (`early` va `booti`) goi cung mot ham rong => cung ket qua.
* `reserved-memory` khong bi anh huong (dung, vi khong co gi chay ca).

Nen suy luan cua ban "`fdt_fixup_memory()` that bai va gia tri tra ve khong duoc
kiem" la **gan dung**: no khong that bai — no **thanh cong ma khong lam gi**.
Kiem gia tri tra ve cung khong bat duoc.

## 12.3 Loi cua toi o vong 1

Muc 4 co mot phep "kiem chung offline" ra ket qua dep. No **viet lai** logic cua
`fdt_fixup_memory_banks()` trong chuong trinh thu thay vi goi chinh ham do. Nen
no kiem chung *ngu nghia cua ma nguon toi doc duoc*, chu khong kiem chung *ma
that su chay tren may*. Bai hoc: khi kiem chung mot ham thu vien, phai goi dung
ham do, khong duoc mo phong.

Vong nay da lam dung: chuong trinh thu `#include` **nguyen van dong 168–303 cua
`init.c`** roi lien ket voi chinh libfdt cua cay U-Boot. Cung ma nguon, khong
phai ban chep tay.

## 12.4 Cach chua: tu ghi thuoc tinh `reg`

Bo han `fdt_fixup_memory()`. `mt6768_fixup_ram()` bay gio:

1. Tim node bo mo bang **`device_type = "memory"`** (dung tieu chi ma nhan Linux
   dung), khong dua vao `fdt_path_offset("/memory")`. Dem luon so node nhu vay.
2. Doc `#address-cells` / `#size-cells` cua node goc, dong goi `reg` theo dung
   so o nho do.
3. `fdt_setprop(blob, node, "reg", ...)`.
4. **Doc lai tu chinh blob** roi ghi ca ket qua vao dau xac nhan.

**Khong bat `CONFIG_ARCH_FIXUP_FDT_MEMORY`.** Bat len se keo theo
`arch_fixup_fdt()` ghi `gd->bd->bi_dram[]` (= `0x3dcb0000`, con so danh cho
relocate) vao dung node do, roi phai trong cho thu tu goi de ghi de lai. Tu ghi
thi khong phu thuoc thu tu nao.

## 12.5 Dau xac nhan bay gio mang ca chan doan

Dinh dang moi (theo dung de nghi cua ban):

```
<ten-node> c=<ac>/<sc> oi=<ret fdt_open_into> sp=<ret fdt_setprop> rb=<doc lai> dt=<so node device_type=memory>
```

Vi du khi chay dung:

```
$ cat /proc/device-tree/chosen/u-boot,ram-fixup-early
memory@40000000 c=2/2 oi=0 sp=0 rb=40000000+bfff6000 dt=1
$ cat /proc/device-tree/chosen/u-boot,ram-fixup-booti
memory@40000000 c=2/2 oi=0 sp=0 rb=40000000+bfff6000 dt=1
```

`rb=` la gia tri **doc lai tu blob sau khi ghi** — no la bang chung, khong phai
ma tra ve. Cach doc:

| Thay gi | Nghia |
|---|---|
| `rb=40000000+bfff6000` va `/memory@40000000/reg` cung vay | Xong |
| `rb=40000000+bfff6000` nhung `reg` doc ra `3e605000` | Co thu gi ghi de **sau** khi U-Boot sua — bao lai, day la tinh huong moi |
| `sp=-4` (`-FDT_ERR_NOSPACE`) | Blob het cho — tang so trong `fdt_open_into` |
| `dt=2` tro len | Co hon mot node bo nho, nhan se cong don — bao lai |
| `c=1/1` | Node goc dung mot o nho; ma da xu ly, nhung bao lai de biet |
| Khong co thuoc tinh nao | U-Boot khong chay — quay lai muc 11.4 |

## 12.6 Kiem chung — lan nay goi dung ma that

Chuong trinh thu `#include` nguyen van `init.c` dong 168–303, lien ket voi
libfdt cua cay U-Boot, chay tren `pmos/ml618-lancelot-batt2.dtb` trong bo dem
`0x10000` byte (dung cua so `cp.b`):

```
dtb goc 44789 byte
TRUOC : node='memory@40000000' reg= 00000000 40000000 00000000 3e605000  | totalsize=44789 resv=6 memnodes=1

>>> luot 1 (board_late_init)
u-boot,ram-fixup-early: memory@40000000 c=2/2 oi=0 sp=0 rb=40000000+bfff6000 dt=1
SAU 1 : node='memory@40000000' reg= 00000000 40000000 00000000 bfff6000  | totalsize=45813 resv=6 memnodes=1

>>> luot 2 (ft_board_setup)
u-boot,ram-fixup-booti: memory@40000000 c=2/2 oi=0 sp=0 rb=40000000+bfff6000 dt=1
SAU 2 : node='memory@40000000' reg= 00000000 40000000 00000000 bfff6000  | totalsize=46837 resv=6 memnodes=1
```

`reg` **that su doi**. Van dung 1 node bo nho, du 6 node `reserved-memory`,
totalsize 46837 con cach tran cua so `cp.b 0x10000` gan 18,7 KiB.

## 12.7 Ban build vong 3

```
u-boot.bin  577144 bytes
md5  6f8dc93ea4d89d0473a803b244afe922
```

Dong anh va nap nhu cu; nho chay `pmos/check-uboot-in-img.py` truoc khi nap.
Duong lui khong doi: mot dong `MT6768_LANCELOT_DRAM_SIZE` -> `0x3e605000ULL`.

---

# 13. Vong 4 — 3 GiB lam hong du lieu. Quay ve an toan, chuyen sang do dac.

## 13.1 BAI HOC CHINH

**Biet TONG dung luong KHONG DU de khai bao vung nho.**

Con so `0xbfff6000` van dung — nhan downstream that su duoc cap dung tung ay.
Nhung khai bao vung nho can hai thu, va toi moi co mot:

1. RAM trai tu dau den dau — **da co**, tu log downstream.
2. Trong dai do, cho nao phan cung/firmware dang chiem — **CHUA CO**, va toi da
   coi nhe no.

Muc 5 cua bao cao nay tung ket luan "phan mo them khong dam vao carve-out co
dinh nao", dua tren viec DTS downstream chi khai cap phat dong. Ket luan do
**sai**, vi cac vung dia chi co dinh **khong nam trong DTS downstream** — chung
do LK cam thang vao dtb luc chay (cac node `mblock-N-*`). DTS mainline chi chep
lai 6 vung, tat ca duoi `0x80000000`. Dai `0x80000000..0xffff6000` — dung 2 GiB
vua mo ra — **khong co mot khai bao nao**.

Hau qua that: EXT4 bao `bad extent address block`, nhi phan doc len thanh rac
(SIGILL, `Exec format error`) trong khi byte tren dia van dung, `dpkg -V` chi ra
dung mot file hong. Trieu chung dac trung cua bo nho bi ghi de. The nho phai
e2fsck hai lan roi tao lai.

Da xac nhan bang `~/ksrc/.../arch/arm64/boot/dts/mediatek/mt6768.dts`: toan bo
`reserved-memory` cua downstream la cap phat dong (`size` + `alloc-ranges`),
**khong co mot node nao co `reg` co dinh**. Nen nguon duy nhat cua danh sach dia
chi co dinh la LK.

Cac `alloc-ranges` cung he lo gioi han dia chi cua tung khoi phan cung — dang
luu y cho sau:

| Vung | alloc-ranges | Tran |
|---|---|---|
| `reserve-memory-scp_share` | `<0 0x40000000 0 0x50000000>` | 0x90000000 |
| `soter-shared-mem` (TEE) | `<0 0x40000000 0 0x50000000>` | 0x90000000 |
| `reserve-memory-sspm_share` | `<0 0x40000000 0 0x60000000>` | 0xa0000000 |
| `consys-reserve-memory` | `<0 0x40000000 0 0x80000000>` | 0xc0000000 |
| `wifi-reserve-memory` | `<0 0x40000000 0 0x80000000>` | 0xc0000000 |
| `zmc-default`, `ion-carveout-heap` | `<0 0xc0000000 4 0>` | tren 0xc0000000 |

## 13.2 Ban nay: quay ve an toan, khong mo rong gi

`MT6768_LANCELOT_DRAM_SIZE` = `MT6768_RAM_SIZE_SAFE` = **`0x3e605000`** —
dung con so cu da chay on dinh. **Khong the lam hong them.**

Cac nac da dat san, doi mot dong o `init.c`:

```c
#define MT6768_RAM_SIZE_SAFE  0x3e605000ULL   /* nguyen trang */
#define MT6768_RAM_SIZE_1G    0x40000000ULL   /* toi 0x80000000 */
#define MT6768_RAM_SIZE_2G    0x80000000ULL   /* toi 0xc0000000 */
#define MT6768_RAM_SIZE_FULL  0xbfff6000ULL   /* toi 0xffff6000 */

#define MT6768_LANCELOT_DRAM_SIZE  MT6768_RAM_SIZE_SAFE
```

## 13.3 Lay danh sach that tu LK — nguon su that cua phan cung

LK nap dtb cua anh boot toi dia chi `tags`, va **truoc khi nhay vao "kernel" no
tu va vao do node `/memory` that cung danh sach `/reserved-memory` that**.
"Kernel" duoi mat LK chinh la U-Boot, nen `x0` luc U-Boot khoi dong tro toi FDT
ay.

Dia chi doc thang tu header anh boot:

```
$ python3 -c "...struct.unpack_from('<9I', d, 8)..."
boot-ml618-batt2.img  kernel@0x40080000 ramdisk@0x47c80000 tags@0x4bc80000 dtb_addr=0x4bc80000
```

`0x4bc80000` nam trong cua so MMU cua U-Boot (`0x40000000..0x7dcb0000`), va
khong bi thu gi ghi de: U-Boot relocate len dinh, `booti` chuyen kernel ve
`0x40000000`, payload o `0x47c80000..0x4a08b000`, dtb Linux o `0x60000000`.

**Vi sao truoc gio khong doc duoc.** `CONFIG_SAVE_PREV_BL_FDT_ADDR` khong bat,
nen `save_prev_bl_data.o` khong duoc lien ket — no nam trong thu vien, khong ai
tham chieu thi linker bo qua. Bang chung trong `System.map` cua ban v3:

```
00000000400801e4 W save_boot_params        <- ban YEU, khong luu x0
(khong co get_prev_bl_fdt_addr)
```

Sau khi bat, ban v4:

```
0000000040082098 T save_boot_params        <- ban that, luu x0
00000000400820e4 T get_prev_bl_fdt_addr
00000000400820f0 T save_prev_bl_data
```

## 13.4 Ban v4 lam gi

Chi **do dac**, khong mo rong. `mt6768_report_lk_fdt()` doc FDT cua LK va chep
ra `/chosen` ba thuoc tinh:

```
u-boot,lk-fdt     = x0=0x4bc80000 ok c=2/2 nmem=1 nresv=12 oi=0 w=0/0
u-boot,lk-memory  = 40000000+bfff6000 ...        (TAT CA cac dai, khong chi dai dau)
u-boot,lk-resv    = mblock-0-xxx=...+... mblock-1-...=...  (TAT CA cac vung)
```

`w=0/0` la ma tra ve cua hai lenh ghi — de khong bao gio lap lai canh "bao thanh
cong ma khong ghi duoc gi" cua vong 3.

Doc tu Linux, khong can log U-Boot:

```
cat /proc/device-tree/chosen/u-boot,lk-fdt
cat /proc/device-tree/chosen/u-boot,lk-memory
cat /proc/device-tree/chosen/u-boot,lk-resv
```

## 13.5 Da kiem chung (goi dung ma that)

Chuong trinh thu `#include` nguyen van `init.c`, **anh xa dtb cua LK dung tai
`0x4bc80000`** bang `mmap(MAP_FIXED_NOREPLACE)` de qua duoc chinh phep kiem tra
bien cua ma that:

```
=== 1: x0 dung, dtb LK (downstream) ===
LK FDT : x0=0x4bc80000 ok c=2/2 nmem=1 nresv=0
  mem  : 40000000+3e605000
  ghi  : oi=0 lk-memory=0 lk-resv=0 lk-fdt=0

=== 2: x0 = 0            -> "x0=0 ngoai vung anh xa"      (khong sap)
=== 3: x0 tro vao rac    -> "x0=0x4bd00000 khong phai FDT" (khong sap)

=== 4: dtb LK CO reserved-memory kem reg ===
LK FDT : x0=0x4bc80000 ok c=2/2 nmem=1 nresv=6
  resv : atf@4ce00000=4ce00000+60000 mtk-ram-console@4d000000=4d000000+5f000
         mtk-pstore-tail@4d09f000=4d09f000+61000 tee@70000000=70000000+4200000
         lk-framebuffer@7dcb0000=7dcb0000+2250000 ramoops@4d05f000=4d05f000+40000
  ghi  : oi=0 lk-memory=0 lk-resv=0 lk-fdt=0

totalsize sau 4 luot = 55029 (cua so cp.b = 65536)
```

Dang chu y o truong hop 1: dtb tinh trong anh boot **da co san**
`memory = 40000000+3e605000`. Nen `0x3e605000` chi la **cho danh san cua nha
san xuat**, LK ghi de luc chay — va DTS mainline da chep lai dung cai cho danh
san do.

## 13.6 Buoc tiep, va cach lam khong the hong them

1. **Nap v4, doc ba thuoc tinh `u-boot,lk-*`.** Khong mo rong vung nho nen
   khong co rui ro. Ket qua cho biet chinh xac RAM that trai den dau va co bao
   nhieu vung phai giu.
2. Toi lay danh sach do, khai du vao `reserved-memory`, roi len nac
   `MT6768_RAM_SIZE_1G` truoc.
3. **Moi lan thu, doi `rw` thanh `ro`** trong `bootargs` o
   `include/configs/mt6768.h`. Root gan chi doc thi bo nho co bi ghi de cung
   khong pha duoc the. Chi doi lai `rw` khi mot nac da qua bai thu tai.
4. Tieu chi qua mot nac: `MemTotal` dung, chay 10 phut co tai, `dmesg` khong co
   dong `EXT4-fs error` nao.

**Duong doc thay the, khong can nap gi:** may van boot LineageOS tu eMMC (khong
dung the). Neu tien, doc ho hai thu nay thi co ngay danh sach that:

```
cat /proc/iomem | grep -i "System RAM"
for d in /proc/device-tree/reserved-memory/*/; do
    echo "$d"; xxd "$d/reg" 2>/dev/null | head -1
done
```

`/proc/iomem` con cho biet ca cac **lo khong phai RAM** — thu ma danh sach
`reserved-memory` khong the hien.

## 13.7 Ban build vong 4

```
u-boot.bin  578888 bytes
md5  783842e03e28dc080059d4706fe42663
```

`MT6768_LANCELOT_DRAM_SIZE = MT6768_RAM_SIZE_SAFE = 0x3e605000` — nguyen trang.
`CONFIG_SAVE_PREV_BL_FDT_ADDR=y`, `CONFIG_OF_BOARD_SETUP=y`,
`CONFIG_ARCH_FIXUP_FDT_MEMORY` van tat.

---

# 14. Vong 5 — RAM that 3 GiB tron; sua loi ramoops do chinh toi gay ra

## 14.1 Con so that, doc thang tu LK

Ban v4 doc duoc:

```
u-boot,lk-fdt    = x0=0x4bc80000 ok c=2/2 nmem=1 nresv=18 oi=0 w=0/0
u-boot,lk-memory = 40000000+c0000000
```

**RAM = `0x40000000..0x100000000`, dung 3 GiB TRON.** Khong phai `0xbfff6000`.

Vong 2 suy tu log downstream ra `0xbfff6000` va **dung con so do — sai**.
`0xbfff6000` la phan nhan downstream con dung duoc SAU KHI TRU cac vung dat
truoc, khong phai dai RAM vat ly. Bay gio khong suy nua: doc thang tu LK.

Kiem cheo khop khit — dinh vung downstream dung duoc noi lien mach toi het RAM:

```
0xffff6000  het phan nhan downstream dung
0xffff6000 + 0x9000  = 0xfffff000   ION carveout
0xfffff000 + 0x1000  = 0x100000000  mblock-2-dramc-rk1
```

`MT6768_RAM_SIZE_FULL` da sua thanh `0xc0000000`.

## 14.2 18 vung LK khai — ban do that

Sap theo dia chi, **khong vung nao chong lan vung nao**:

```
4ce00000..4ce60000  mblock-4-atf-reserved            60000
4d000000..4d010000  mblock-8-ram_console             10000
4d010000..4d0f0000  mblock-9-pstore                  e0000
4d0f0000..4d100000  mblock-10-minirdump              10000
70000000..74200000  mblock-7-tee-reserved          4200000
77ff0000..78000000  mblock-13-SPM-reserved           10000
78000000..79000000  mblock-17-md_smem_ncache       1000000
7c000000..7cc00000  mblock-18-ccci                  c00000
7dcb0000..7ff00000  mblock-11-framebuffer          2250000
7ff00000..7ffc0000  mblock-6-SSPM-reserved           c0000
7ffc0000..80000000  mblock-3-log_store               40000
9f900000..9ff00000  mblock-14-SCP-reserved          600000
9ffef000..9ffff000  mblock-15-ccci_tag_mem           10000
9ffff000..a0000000  mblock-1-dramc-rk0                1000
ae000000..be000000  mblock-16-ccci                10000000   <- 256 MiB, chia se voi modem
bfe00000..bfe40000  mblock-5-atf-log-reserved        40000
bff80000..c0000000  mblock-12-atf-ramdump-memory     80000
fffff000..100000000 mblock-2-dramc-rk1                1000
```

12 vung DTS mainline chua co (291,9 MiB), 7 trong so do tren `0x80000000`.

## 14.3 LOI CUA TOI: bat mot CONFIG da danh thuc ma chet

v4 lam hong ramoops. Nguyen nhan la toi, khong phai LK.

`ft_board_setup()` con mot doan **ma chet tu lau**:

```c
if (!lk_fdt || fdt_check_header(lk_fdt)) return 0;
fdt_set_totalsize(blob, fdt_totalsize(blob) + 4096);
fdt_copy_resv_mem_node(lk_fdt, blob);
```

`lk_fdt = get_prevbl_fdt_addr()` doc env `prevbl_fdt_addr`. Env do khong bao gio
ton tai, nen doan tren khong bao gio chay — toi da ghi dieu do trong chinh chu
thich cua muc 3.

**Roi v4 toi bat `CONFIG_SAVE_PREV_BL_FDT_ADDR=y`** de doc FDT cua LK. Viec do
lam env `prevbl_fdt_addr` ton tai, va **danh thuc doan ma chet do day**.

`fdt_copy_resv_mem_node()` khac han ham cua toi o hai diem chi mang:

| | `fdt_copy_resv_mem_node` (ma cu) | `mt6768_copy_lk_reserved` (ma moi) |
|---|---|---|
| Kiem tra chong lan | **Khong** | Co — bo qua vung nao giao voi node san co |
| `no-map` | Chi khi node LK co | **Luon dat** cho vung minh them |

Hau qua do duoc tren may:

```
ramoops@4d05f000          4d05f000..4d09efff   KHONG no-map  (kernel PHAI anh xa)
mblock-9-pstore@4d010000  4d010000..4d0effff   CO no-map     <- trum tron len ramoops
-> dmesg khong co ramoops, /sys/fs/pstore rong
```

Va nguoc lai `mblock-16-ccci` (256 MiB chia se voi modem) **khong** duoc
`no-map` vi LK khong danh dau — dung nhu ban da nhan ra.

**Da go han** ca loi goi lan ham `fdt_copy_resv_mem_node()` khoi tep, de khong
ai danh thuc lai duoc lan nua.

> **BAI HOC**: bat mot CONFIG co the danh thuc ma chet ma minh da quen. Go ma
> chet di thay vi de do. Va: chu thich "cho nay khong bao gio chay" chi dung
> cho toi khi mot CONFIG thay doi.

## 14.4 Cach chua — dung huong 1 cua ban

`mt6768_copy_lk_reserved()` **bo qua vung nao chong lan node da co** trong dtb
mainline. Giu nguyen bo cuc mainline cho dai `0x4d000000..0x4d100000`.

Ly do chon huong 1: `ramoops@4d05f000` phai giu **dung dia chi** vi do la dia
chi vung console ma nhan downstream dung — chinh la thu lam cho log U-Boot hien
ra o `/sys/fs/pstore/console-ramoops`. Doi bo cuc sang cua LK la mat lien do.

Va hai cach chia mo ta **cung mot vung vat ly**:

```
mainline: 4d000000..4d05f000 | 4d05f000..4d09f000 | 4d09f000..4d100000  = 4d000000..4d100000
LK:       4d000000..4d010000 | 4d010000..4d0f0000 | 4d0f0000..4d100000  = 4d000000..4d100000
```

HOP y het nhau, nen bo qua 3 vung cua LK o day **khong mat gi**.

Tat ca 12 vung duoc them deu dat `no-map` — ke ca `mblock-16-ccci`.

## 14.5 Kiem chung — lan nay chay THAT `ft_board_setup()`

Bai hoc vong 3 (thu ban chep tay thay vi ma that) da ap dung triet de: chuong
trinh thu `#include` nguyen van ma cua `init.c` **va goi thang
`ft_board_setup()`**, tren mot FDT dung lai y het cua LK (memory 3 GiB + 18
vung), anh xa tai dung `0x4bc80000` bang `mmap(MAP_FIXED_NOREPLACE)`.

```
u-boot,ram-fixup-early: memory@40000000 c=2/2 oi=0 sp=0 rb=40000000+40000000 dt=1
                        src=lk-cat lk=40000000+c0000000 nmem=1 cap=40000000
ft_board_setup: chep reserved-memory tu LK: rc=0 them=12 bo-qua=6
ft_board_setup tra ve 0

node                                   dai                   no-map
mblock-18-ccci@7c000000                07c000000..07cc00000   1
mblock-17-md_smem_ncache@78000000      078000000..079000000   1
mblock-16-ccci@ae000000                0ae000000..0be000000   1
mblock-15-ccci_tag_mem@9ffef000        09ffef000..09ffff000   1
mblock-14-SCP-reserved@9f900000        09f900000..09ff00000   1
mblock-13-SPM-reserved@77ff0000        077ff0000..078000000   1
mblock-12-atf-ramdump-memory@bff80000  0bff80000..0c0000000   1
mblock-6-SSPM-reserved@7ff00000        07ff00000..07ffc0000   1
mblock-5-atf-log-reserved@bfe00000     0bfe00000..0bfe40000   1
mblock-3-log_store@7ffc0000            07ffc0000..080000000   1
mblock-2-dramc-rk1@fffff000            0fffff000..100000000   1
mblock-1-dramc-rk0@9ffff000            09ffff000..0a0000000   1
atf@4ce00000                           04ce00000..04ce60000   1
mtk-ram-console@4d000000               04d000000..04d05f000   1
mtk-pstore-tail@4d09f000               04d09f000..04d100000   1
tee@70000000                           070000000..074200000   1
lk-framebuffer@7dcb0000                07dcb0000..07ff00000   1
ramoops@4d05f000                       04d05f000..04d09f000   0

so node=18  chong lan=0
ramoops: 04d05f000..04d09f000 no-map=0  => SONG
totalsize=57589 (cua so cp.b=65536)
```

Phep thu con kiem **lo ho**: duyet moi vung LK nam trong dai RAM da khai va hoi
"co duoc mot hoac nhieu node lien nhau bao khong". Chay o ca ba nac
(1G / 2G / FULL): **`so lo ho: 0`** o ca ba.

## 14.6 Hai con so, tach bach

Dung luong **khong** con la hang so bien dich. Lay tu FDT cua LK roi cat ve
tran cua nac hien tai:

```c
size = min(lk_size, MT6768_RAM_SIZE_CAP);
```

Dau xac nhan bao ro nguon: `src=lk` (dung nguyen), `src=lk-cat` (bi cat ve
tran), `src=cung` (khong doc duoc LK, lui ve hang so an toan).

**Nac cua ban giao nay: `MT6768_RAM_SIZE_CAP = MT6768_RAM_SIZE_1G`** — RAM
`0x40000000..0x80000000`. Nac nay da bao trum 6 trong 12 vung moi them
(SPM, md_smem_ncache, ccci-18, framebuffer, SSPM, log_store) nen no thu that
duoc bo may dat cho, ma pham vi anh huong con nho.

Len 3 GiB = doi **mot dong**, `init.c` dong 106:

```c
#define MT6768_RAM_SIZE_CAP		MT6768_RAM_SIZE_FULL
```

## 14.7 Ban giao

```
u-boot.bin  578512 bytes
md5  9a4202ce658f1ca20c5860425065335d
```

* `MT6768_RAM_SIZE_CAP = MT6768_RAM_SIZE_1G`
* `bootargs` dung **`ro`** (`include/configs/mt6768.h` dong 37) — luoi an toan
* `CONFIG_SAVE_PREV_BL_FDT_ADDR=y`, `CONFIG_OF_BOARD_SETUP=y`,
  `CONFIG_ARCH_FIXUP_FDT_MEMORY` van tat
* `fdt_copy_resv_mem_node()` **da go han khoi tep**

Kiem truoc khi nap: `./check-uboot-in-img.py <anh> ../mt6768-uboot/u-boot.bin`

Tieu chi qua nac nay:

```
dmesg | grep -i ramoops                 # phai co dong dang ky driver
ls /sys/fs/pstore/                      # phai truy cap duoc
reboot; cat /sys/fs/pstore/console-*    # doc lai duoc log lan boot truoc
grep MemTotal /proc/meminfo             # ~1 GiB
cat /proc/device-tree/chosen/u-boot,ram-fixup-booti
cat /proc/device-tree/chosen/u-boot,lk-resv-copy      # rc=0 them=12 bo-qua=6
```

---

# 15. Vong 6 — 3 GiB chay that; bit not lo `mblock-18-ccci`

## 15.1 Ket qua nghiem thu (CAP=FULL)

```
MemTotal    : 2659860 kB  (2,53 GiB)
memory reg  : 40000000 + c0000000        = 3 GiB tron
ram-fixup   : rb=40000000+c0000000 src=lk lk=40000000+c0000000 nmem=1 cap=c0000000
lk-resv-copy: rc=0 them=12 bo-qua=6
ramoops     : /sys/fs/pstore co 1 muc -> SONG
loi EXT4    : 0
```

11/12 vung duoc bao ve. Rieng `mblock-18-ccci` (`7c000000+c00000`, 12 MiB) van
nam trong `System RAM`.

## 15.2 Vi sao rieng no rot: `no-map` bi TU CHOI trong im lang

Khong phai quy tac bo-qua cua toi loai no — `7c000000+c00000` ket thuc o
`7cc00000`, con `lk-framebuffer` bat dau o `7dcb0000`, khong giao nhau. Da kiem
lai offline: no **duoc them** (`them=12`).

Thu phan la ben nhan. `drivers/of/of_reserved_mem.c` (6.18):

```c
static int __init early_init_dt_reserve_memory(phys_addr_t base,
					       phys_addr_t size, bool nomap)
{
	if (nomap) {
		/*
		 * If the memory is already reserved (by another region), we
		 * should not allow it to be marked nomap, but don't worry
		 * if the region isn't memory as it won't be mapped.
		 */
		if (memblock_overlaps_region(&memblock.memory, base, size) &&
		    memblock_is_region_reserved(base, size))
			return -EBUSY;

		return memblock_mark_nomap(base, size);
	}
	return memblock_reserve(base, size);
}
```

Vung `no-map` nao **giao voi mot vung da duoc giu truoc do** thi bi tu choi han
(`-EBUSY`) — tuc **mat sach su bao ve**, dung cai ket qua te nhat co the. Con
duong khong-`no-map` goi thang `memblock_reserve()`, **khong the that bai kieu
do**.

Nhan co in ra khi that bai, day la dong can tim:

```c
pr_err("Reserved memory: failed to reserve memory for node '%s': base %pa, size %lu MiB\n",
       uname, &base, (unsigned long)(size / SZ_1M));
```

=> `dmesg | grep -i "Reserved memory"` se goi ten dich danh node bi rot.

Ghi chu: `7c80c000-7c817fff : reserved` ma ban thay nam trong vung do **la HAU
QUA chu khong phai nguyen nhan** — vung khong duoc giu nen nhan cap phat vao do.

## 15.3 Cach chua: hai lop, va bo `no-map`

**Lop 1 — bo `no-map` cho 12 vung minh them.** Dieu minh can la "nhan khong
duoc cap phat vao day", va `memblock_reserve()` lam dung viec do, khong bao gio
bi tu choi. `no-map` chi them y nghia "dung anh xa tuyen tinh" — quy, nhung
khong dang doi lay rui ro mat trang su bao ve trong im lang.

Cac vung bao mat that (`tee@70000000`, `atf@4ce00000`) **van giu `no-map`** vi
chung nam san trong DTS mainline va nam trong nhom 6 vung duoc bo qua.

**Lop 2 — ghi them vao khoi `/memreserve/` cua FDT.** Doc lap hoan toan voi
viec doc node `/reserved-memory`: `early_init_fdt_scan_reserved_mem()` xu ly
khoi memreserve **truoc**, bang `memblock_reserve()` tran. Dung duoc ke ca khi
node vi ly do nao do khong duoc phan tich — dung voi quan sat cua ban rang
`/proc/device-tree/reserved-memory/` chi liet ke 6 node.

Hai lop nay **khong danh nhau**: ca hai deu la `memblock_reserve` tran, giu
trung mot vung chi la gop lai. (Neu de `no-map` ma con them memreserve thi
chinh memreserve se kich hoat `-EBUSY` — nen bo `no-map` la bat buoc, khong
phai tuy chon.)

## 15.4 Kiem chung — chay THAT `ft_board_setup()`, ten node THAT cua LK

Lan nay FDT gia lap dung **ten khong co hau to `@dia-chi`** nhu LK that
(`mblock-18-ccci`, khong phai `mblock-18-ccci@7c000000`), va chay het
`ft_board_setup()` roi `fdt_pack()` (tuong duong `fdt_shrink_to_minimum`):

```
ft_board_setup: chep reserved-memory tu LK: rc=0 them=12 bo-qua=6 memrsv=12/12

--- TRUOC pack: totalsize=59637 memrsv=12 ---
--- SAU   pack: totalsize=46861 memrsv=12 ---
   memreserve[11] = 7c000000 + c00000        <- vung bi rot, gio da co
/reserved-memory: 18 node
```

`dtc` tren dtb ket qua:

```
/memreserve/ 0x000000007c000000 0x0000000000c00000;   <- mblock-18-ccci
... du 12 dong ...

no-map: atf@4ce00000, mtk-ram-console@4d000000, mtk-pstore-tail@4d09f000,
        tee@70000000, lk-framebuffer@7dcb0000        <- chi 6 vung goc
mblock-18-ccci { reg = <0x00 0x7c000000 0x00 0xc00000>; };   <- khong no-map
```

12/12 vung co mat trong memreserve, 18 node song qua pack, dtb hop le.

## 15.5 Ban giao

```
u-boot.bin  578536 bytes
md5  df14de4085df9d5dc110e2fe0db91914
```

* `MT6768_RAM_SIZE_CAP = MT6768_RAM_SIZE_FULL` (3 GiB)
* `bootargs` van **`ro`** — doi sang `rw` khi ban chay bai thu tai
* `CONFIG_SAVE_PREV_BL_FDT_ADDR=y`, `CONFIG_OF_BOARD_SETUP=y`,
  `CONFIG_ARCH_FIXUP_FDT_MEMORY` van tat

Nghiem thu:

```
cat /proc/device-tree/chosen/u-boot,lk-resv-copy   # rc=0 them=12 bo-qua=6 memrsv=12/12
dmesg | grep -i "Reserved memory"                  # PHAI khong con dong "failed to reserve"
grep -E "7c000000|7cbfffff" /proc/iomem            # phai nam trong "reserved"
grep MemTotal /proc/meminfo
```

Xem ca khoi memreserve tu Linux (khong can U-Boot):

```
fdtdump /sys/firmware/fdt | grep -i memreserve
```

## 15.6 Bai hoc quy trinh: so hieu mmc doi giua cac lan boot

Ghi lai theo yeu cau. Hai controller mmc probe bat dong bo nen so hieu thiet bi
**doi giua cac lan boot**: `boot` luc la `/dev/mmcblk0p33` luc la
`/dev/mmcblk1p33`, rootfs luc `mmcblk1p2` luc `mmcblk2p2`. Flash bang duong dan
cung co lan ghi truot, va vi doc lai cung tu duong dan sai nen md5 van "khop" —
sai ma khong biet.

Quy trinh dung:

```
DEV=/dev/disk/by-partlabel/boot     # theo NHAN, khong theo so hieu
md5 TRUOC  (iflag=direct)
dd ... conv=fsync ; sync ; drop_caches
md5 SAU    (iflag=direct)  -> phai bang md5 anh nguon
```

Cung mot ho loi voi `CFG_EXTRA_ENV_SETTINGS` dung `PARTUUID=1ace1007-02` thay
vi `/dev/mmcblkN`: tren may nay **moi thu dinh danh theo so hieu deu khong dang
tin**.

---

# 16. Vong 7 — U-Boot dat dtb vao giua vung modem

## 16.1 Chan doan cua ban dung, va co ban do day du

Node `mblock-18-ccci` trong dtb hoan toan dung; loi la **cho dat dtb**.

```
memblock/reserved: 0x7c80c000..0x7c817fff   = 0xC000 = 49152 byte
/sys/firmware/fdt                            = 49152 byte   -> trung khit
mblock-18-ccci                               = 7c000000..7cc00000
```

`gd->ram_size = 0x3dcb0000` nen dinh vung LMB la `0x7dcb0000`;
`boot_relocate_fdt()` dat dtb ngay duoi dinh — roi thang vao giua vung chia se
voi modem. Nhan giu vung dtb truoc, nen den luot node `no-map` chong len do thi
bi tu choi (`-EBUSY`) va mat trang su bao ve.

## 16.2 Chon huong (1) cua ban — nhung khong can tu goi `lmb_reserve()`

U-Boot da co san bo may do. `boot/image-board.c image_setup_linux()`:

```c
	if (CONFIG_IS_ENABLED(OF_LIBFDT))
		boot_fdt_add_mem_rsv_regions(*of_flat_tree);   /* 1: nap vao LMB */
	...
	if (CONFIG_IS_ENABLED(OF_LIBFDT)) {
		ret = boot_relocate_fdt(of_flat_tree, &of_size);   /* 2: chon cho */
		...
	}
	if (CONFIG_IS_ENABLED(OF_LIBFDT) && of_size) {
		ret = image_setup_libfdt(...);   /* 3: -> ft_board_setup() */
	}
```

Va `boot_fdt_add_mem_rsv_regions()` doc **ca khoi memreserve LAN cac node
`/reserved-memory`** roi giu chung trong LMB (`LMB_NOMAP` cho `no-map`,
`LMB_NOOVERWRITE` cho phan con lai).

Nghia la chi can **cac vung co mat trong dtb TRUOC buoc 1**. Ma cua toi truoc
day chi them o buoc 3 — qua muon, LMB da dat dtb roi.

**Cach chua: chep cac vung LK ngay trong `board_late_init()`**, vao dtb goc con
nam o `0x4a080000`, truoc khi bootcmd `cp.b` no sang `0x60000000`. Khong phai tu
goi `lmb_reserve()`, va tu dung cho ca initrd/cmdline chu khong rieng dtb —
dung tinh than huong (1) cua ban.

`ft_board_setup()` van goi lai, va bay gio la **idempotent**: moi vung LK deu
chong lan node da them o buoc som nen bi bo qua het
(`them=0 bo-qua=18 memrsv=0/12`). Do la ket qua DUNG, khong phai loi.

## 16.3 Phep thu bat them mot loi TRAN BO DEM

Lam phep thu dung dia chi that (`mmap` dtb payload tai `0x4a080000`, FDT cua LK
tai `0x4bc80000`, chay that `mt6768_fixup_payload_dtb()` roi `ft_board_setup()`)
thi lo ra mot loi **co san tu ban v6**:

```
boot_relocate_fdt: of_len = 49909 + 12288 = 62197
sau booti: totalsize=69877 ... con trong buffer: -7680 byte
!! TRAN buffer relocate
```

`boot_relocate_fdt()` cap phat dung `of_len = ft_len + CONFIG_SYS_FDT_PAD`
(`0x3000`) roi dat `totalsize = of_len`. Tuc libfdt **da biet** no co san 12 KiB
cho trong. Goi `fdt_open_into(blob, blob, totalsize + N)` them nua la **khai
khong co thuc**: ham do chi ghi lai truong `totalsize`, khong xin them bo nho —
nen cac lan ghi sau tran ra ngoai vung LMB da cap.

Ban v6 cong them 10752 byte kieu do. Chay duoc chi vi cho ke ben tinh co con
trong.

Da chua bang mot ham noi cho co gioi han that:

```c
#define MT6768_PAYLOAD_WINDOW	0x10000u   /* dung bang cua so cp.b */

static int mt6768_grow(void *blob, unsigned int extra, unsigned int limit)
{
	unsigned int want = fdt_totalsize(blob) + extra;

	if (!extra || want > limit)
		return 0;
	return fdt_open_into(blob, blob, want);
}
```

* Duong som: `limit = MT6768_PAYLOAD_WINDOW` (bo dem that la 64 KiB cua `cp.b`).
* Duong booti: `limit = 0` — **khong noi gi ca**, dung 12 KiB `CONFIG_SYS_FDT_PAD`
  ma `boot_relocate_fdt()` da cap.

## 16.4 Ket qua phep thu sau khi chua

```
dtb payload goc 44789 byte @ 0x4a080000

>>> board_late_init(): mt6768_fixup_payload_dtb()
   chep reserved-memory tu LK: rc=0 them=12 bo-qua=6 memrsv=12/12
   sau early:   totalsize=49909  node=18  memrsv=12      (< 65536, vua cua so cp.b)

>>> boot_relocate_fdt: of_len = 49909 + 12288 = 62197

>>> ft_board_setup()  (idempotent)
   chep reserved-memory tu LK: rc=0 them=0 bo-qua=18 memrsv=0/12
   sau booti:   totalsize=62197  node=18  memrsv=12   con trong buffer: 0 byte
   sau pack:    totalsize=46935  node=18  memrsv=12

12 muc memreserve, trong do:  00007c000000 + c00000   <- mblock-18-ccci

u-boot,lk-resv-copy-early = rc=0 them=12 bo-qua=6 memrsv=12/12
u-boot,lk-resv-copy       = rc=0 them=0 bo-qua=18 memrsv=0/12
```

Khong tran bo dem, du 18 node, du 12 memreserve, va vung modem co mat truoc khi
LMB chon cho dat dtb.

Ghi chu: cac vung nam tren dinh LMB cua U-Boot (`0x9f900000`, `0xae000000`,
`0xfffff000`...) khi nap vao LMB se tra ve `-EINVAL`/`-EEXIST`, va
`boot_fdt_reserve_region()` **bo qua im lang** hai ma nay — khong co dong ERROR
nao tren console. Da doc ma de chac.

## 16.5 Ban giao

```
u-boot.bin  578840 bytes
md5  bef735dae1793fbfcbdd462e0fc849d1
```

* `MT6768_RAM_SIZE_CAP = MT6768_RAM_SIZE_FULL` (3 GiB)
* `bootargs` = **`ro`**. Toi thay trong cay dang la `rw` nen da doi lai `ro`:
  ban nay doi CHO DAT dtb, nen dang mot lan boot kiem chung co luoi an toan.
  Doi lai `rw` (`include/configs/mt6768.h` dong 37) khi chay bai thu tai.

Nghiem thu:

```
cat /proc/device-tree/chosen/u-boot,lk-resv-copy-early   # them=12 bo-qua=6 memrsv=12/12
cat /proc/device-tree/chosen/u-boot,lk-resv-copy         # them=0 bo-qua=18 memrsv=0/12  (dung)
dmesg | grep -i "Reserved memory"                        # het dong "failed to reserve"
grep -i nomap /sys/kernel/debug/memblock/memory          # phai co 7c000000..7cbfffff
grep 7c000000 /proc/iomem                                # phai la "reserved"
grep -c . /sys/kernel/debug/memblock/reserved            # dtb khong con nam trong vung LK nao
```
