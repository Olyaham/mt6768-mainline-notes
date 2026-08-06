#!/usr/bin/env python3
"""Read back U-Boot's console log after the phone has rebooted.

The Redmi 9 has no UART that can be reached without opening the case, so U-Boot
writes its console into RAM and lets the next Linux read it out. There are two
paths; this script tries both:

  1. /sys/fs/pstore/console-ramoops - the normal one, needs no tooling
  2. reading 0x4d05f000 through /dev/mem - useful when pstore has not exposed
     the record yet, or to look at the buffer within the current boot

Both point at the same place: the console zone of the ramoops reservation, in
persistent_ram_buffer format. The tail of the framebuffer reservation is NOT
usable - lk paints its logo there and would erase the log on exactly the reset
that follows a hang.

Run on the device as root:  read-uboot-log.py
"""
import os
import struct
import sys

MEMLOG_BASE = 0x4D05F000        # ramoops console zone
MEMLOG_SIZE = 0x00040000
MEMLOG_MAGIC = 0x43474244          # "DBGC", Linux PERSISTENT_RAM_SIG
HDR = struct.Struct("<III")        # sig, start, size (persistent_ram_buffer)


def read_memlog():
    """Read the ramoops region directly through /dev/mem.

    Uses pread rather than mmap: this is reserved memory, and touching an mmap
    of it raises SIGBUS (which Python cannot catch), whereas pread merely
    returns an error.
    """
    if not os.path.exists("/dev/mem"):
        return "no /dev/mem (CONFIG_DEVMEM=y required)"
    try:
        fd = os.open("/dev/mem", os.O_RDONLY | os.O_SYNC)
    except PermissionError:
        return "cannot open /dev/mem (root required)"
    try:
        try:
            head = os.pread(fd, HDR.size, MEMLOG_BASE)
        except OSError as exc:
            return f"cannot read {MEMLOG_BASE:#x}: {exc}"
        if len(head) < HDR.size:
            return f"short read at {MEMLOG_BASE:#x}"
        magic, length, _mirror = HDR.unpack(head)
        if magic != MEMLOG_MAGIC:
            return (f"no DBGC signature at {MEMLOG_BASE:#x} "
                    f"(read {magic:#010x})")
        length = min(length, MEMLOG_SIZE - HDR.size)
        out = []
        pos = 0
        while pos < length:
            chunk = os.pread(fd, min(0x1000, length - pos),
                             MEMLOG_BASE + HDR.size + pos)
            if not chunk:
                break
            out.append(chunk)
            pos += len(chunk)
        return f"[{length} bytes]\n" + b"".join(out).decode(errors="replace")
    finally:
        os.close(fd)


def read_ramoops():
    path = "/sys/fs/pstore"
    if not os.path.isdir(path):
        return "no /sys/fs/pstore"
    out = []
    try:
        names = sorted(os.listdir(path))
    except PermissionError:
        return "cannot list /sys/fs/pstore (root required)"
    for name in names:
        if "console" not in name and "dmesg" not in name:
            continue
        try:
            with open(os.path.join(path, name), errors="replace") as f:
                body = f.read()
        except OSError as exc:
            body = f"(cannot read: {exc})"
        out.append(f"--- {name} ---\n{body}")
    return "\n".join(out) if out else "(no console record)"


def main():
    print("=" * 60)
    print("memlog (0x%08x)" % MEMLOG_BASE)
    print("=" * 60)
    print(read_memlog())
    print()
    print("=" * 60)
    print("ramoops / pstore")
    print("=" * 60)
    print(read_ramoops())


if __name__ == "__main__":
    sys.exit(main())
