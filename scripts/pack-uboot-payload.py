#!/usr/bin/env python3
"""Put the Linux kernel in the *ramdisk* slot so U-Boot needs no storage driver.

lk loads the ramdisk section to ramdisk_addr before handing control to the
"kernel" (which is U-Boot here). So if the real Image is placed there, U-Boot
can `booti` straight at that address: no MMC, no filesystem, no dependency on
the SD slot -- which U-Boot on this phone cannot open yet ("Bad device
specification mmc 1").

Layout of the ramdisk slot:
    [0]           Image (mainline kernel)
    [DTB_OFFSET]  dtb

  ./pack-uboot-payload.py <template.img> <u-boot.bin> <Image> <dtb> <out.img>
"""
import gzip, hashlib, io, struct, sys

DTB_OFFSET = 0x2400000          # 37.7 MiB: the 6.18 Image is 32.8 MiB


def roundup(n, page):
    return (n + page - 1) // page * page


def main(template, uboot, kernel_path, dtb_path, out):
    d = bytearray(open(template, "rb").read())
    if bytes(d[:8]) != b"ANDROID!":
        sys.exit(f"{template}: not an Android boot image")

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

    # U-Boot goes into the kernel slot, so gzip it when the template kernel is
    # itself gzip (lk gunzips that slot before jumping into it).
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
        sys.exit("Image has no ARM64 magic at offset 56")
    if len(kern) > DTB_OFFSET:
        sys.exit(f"Image {len(kern)} B > DTB_OFFSET {DTB_OFFSET}")

    payload = bytearray(DTB_OFFSET + len(dtb))
    payload[0:len(kern)] = kern
    payload[DTB_OFFSET:DTB_OFFSET + len(dtb)] = dtb

    print(f"u-boot   : {len(ub)} B -> compressed {len(new_kernel)} B")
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
    print(f"result   : {out}  {len(img)} B")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*sys.argv[1:])
