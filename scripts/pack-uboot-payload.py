#!/usr/bin/env python3
"""Nhet kernel vao o ramdisk cua boot image, de U-Boot khoi can driver luu tru.

lk nap phan ramdisk vao ramdisk_addr roi moi ban giao cho kernel (= U-Boot o day).
Nen neu dat kernel that vao do, U-Boot chi viec `booti` thang vao dia chi ay:
khong can mmc, khong can filesystem, khong phu thuoc khe the SD - thu ma U-Boot
tren may nay chua mo duoc (`Bad device specification mmc 1`).

Bo cuc o ramdisk:
    [0]           Image (kernel mainline)
    [DTB_OFFSET]  dtb

  ./pack-uboot-payload.py <anh-mau.img> <u-boot.bin> <Image> <dtb> <ket-qua.img>
"""
import gzip, hashlib, io, struct, sys

DTB_OFFSET = 0x2400000          # 37,7 MiB: Image 6.18 la 32,8 MiB


def roundup(n, page):
    return (n + page - 1) // page * page


def main(template, uboot, kernel_path, dtb_path, out):
    d = bytearray(open(template, "rb").read())
    if bytes(d[:8]) != b"ANDROID!":
        sys.exit(f"{template}: khong phai Android boot image")

    (ksz, kaddr, rsz, raddr, ssz, saddr, taddr, page, hver) = \
        struct.unpack_from("<9I", d, 8)
    dtb_size, = struct.unpack_from("<I", d, 1648)

    hdr_pages = roundup(1648 + 12, page)
    off = hdr_pages
    kernel_off = off; off += roundup(ksz, page)
    ramdisk_off = off; off += roundup(rsz, page)
    second_off = off; off += roundup(ssz, page)
    dtb_off = off

    orig_kernel = bytes(d[kernel_off:kernel_off + ksz])
    second = bytes(d[second_off:second_off + ssz])
    fdt = bytes(d[dtb_off:dtb_off + dtb_size])

    # U-Boot vao o kernel, nen gzip neu anh mau dung kernel nen
    ub = open(uboot, "rb").read()
    if orig_kernel[:3] == b"\x1f\x8b\x08":
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as g:
            g.write(ub)
        new_kernel = buf.getvalue()
    else:
        new_kernel = ub

    kern = open(kernel_path, "rb").read()
    dtb = open(dtb_path, "rb").read()
    if kern[56:60] != b"ARM\x64":
        sys.exit("Image khong co magic ARM64 o offset 56")
    if len(kern) > DTB_OFFSET:
        sys.exit(f"Image {len(kern)} B > DTB_OFFSET {DTB_OFFSET}")

    payload = bytearray(DTB_OFFSET + len(dtb))
    payload[0:len(kern)] = kern
    payload[DTB_OFFSET:DTB_OFFSET + len(dtb)] = dtb

    print(f"u-boot   : {len(ub)} B -> nen {len(new_kernel)} B")
    print(f"kernel   : {len(kern)} B @ {raddr:#010x}")
    print(f"dtb      : {len(dtb)} B @ {raddr + DTB_OFFSET:#010x}")
    print(f"=> bootcmd: booti {raddr:#x} - {raddr + DTB_OFFSET:#x}")

    head = bytearray(d[:hdr_pages])
    struct.pack_into("<I", head, 8, len(new_kernel))
    struct.pack_into("<I", head, 16, len(payload))

    img = bytearray(head)
    for part in (new_kernel, bytes(payload), second, fdt):
        if part:
            img += part + b"\0" * (roundup(len(part), page) - len(part))

    sha = hashlib.sha1()
    for part in (new_kernel, bytes(payload), second):
        sha.update(part); sha.update(struct.pack("<I", len(part)))
    sha.update(fdt); sha.update(struct.pack("<I", len(fdt)))
    img[576:576 + 32] = sha.digest() + b"\0" * 12

    open(out, "wb").write(bytes(img))
    print(f"ket qua  : {out}  {len(img)} B")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*sys.argv[1:])
