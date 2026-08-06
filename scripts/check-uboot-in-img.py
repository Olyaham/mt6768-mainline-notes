#!/usr/bin/env python3
"""Check that a boot image really contains the u-boot.bin you just built.

U-Boot sits in the kernel slot of the boot image and is usually gzipped
(pack-uboot-*.py compresses it when the template kernel is compressed). This
decompresses that slot and compares its md5 with the file on disk.

Flashing a stale image once cost a whole debugging round, so run this before
every flash.

  ./check-uboot-in-img.py <boot.img> <u-boot.bin>
"""
import gzip, hashlib, struct, sys


def main(img, ub):
    d = open(img, "rb").read()
    if d[:8] != b"ANDROID!":
        sys.exit(f"{img}: not an Android boot image")
    ksz, kaddr, rsz, raddr, ssz, saddr, taddr, page, hver = \
        struct.unpack_from("<9I", d, 8)
    off = ((1648 + 12 + page - 1) // page) * page
    k = d[off:off + ksz]
    if k[:3] == b"\x1f\x8b\x08":
        k = gzip.decompress(k)
    r = open(ub, "rb").read()

    print(f"kernel slot : {ksz} B on disk, {len(k)} B decompressed")
    print(f"  md5 in image : {hashlib.md5(k).hexdigest()}  ({len(k)} B)")
    print(f"  md5 on disk  : {hashlib.md5(r).hexdigest()}  ({len(r)} B)")
    print("  => MATCH" if k == r else "  => MISMATCH - this image does NOT contain that build")
    print(f"ramdisk     : {rsz} B @ {raddr:#010x}   (real kernel + dtb)")
    print(f"cmdline     : {d[64:64 + 512].split(chr(0).encode())[0].decode('utf8', 'replace')}")
    return 0 if k == r else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
