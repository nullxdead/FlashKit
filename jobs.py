import os, tempfile
from contextlib import ExitStack
from pathlib import Path
import core as c


def run(
    d, path, mode, table, fs, label, cluster, sums, verify, eject, report, identity=None
):
    with ExitStack() as stack:
        report("Checking drive", 0, 0)
        c.protect(d)
        original = None
        if mode < 4:
            original = stack.enter_context(
                open(
                    path,
                    "rb",
                    opener=lambda p, flags: os.open(p, flags | os.O_NONBLOCK),
                )
            )
            st = os.fstat(original.fileno())
            if identity and identity != (
                st.st_dev,
                st.st_ino,
                st.st_size,
                st.st_mtime_ns,
            ):
                raise ValueError("Changed")
            c.protect(d, original)
            iso, hybrid, name, compressed = c.inspect(original)
            if mode == 0:
                mode = 1 if not iso or hybrid else 2
            if (mode == 1 and iso and not hybrid) or (
                mode in (2, 3) and (not iso or compressed)
            ):
                raise ValueError("Invalid image")
            length = os.fstat(original.fileno()).st_size
            if length > d.size and not compressed:
                raise ValueError("Capacity")

            def progress(n):
                if n > d.size:
                    raise ValueError("Capacity")
                report("Checking image", original.tell(), length)

            if sums:
                original.seek(0)
                if c.digest(original, progress)[1] != c.checksum(sums, Path(path).name):
                    raise ValueError("Checksum")
            if mode == 1:
                size, sha = c.digest(c.stream(original), progress)
                source = c.stream(original)
        if mode != 1:
            if d.sector not in (0, 512):
                raise ValueError("Capacity")
            tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            copy = None

            def check():
                report("Preparing", 0, 0)

            check()
            if original:
                copy = tmp / "install.iso"
                original.seek(0)
                with copy.open("wb") as dest:
                    while buf := original.read(c.M):
                        check()
                        dest.write(buf)
                fs = "FAT32"
            if mode == 5:
                fs, table, label = "exFAT", "GPT", "FLASHKIT"
            prepared = c.prepare(
                tmp,
                d.size,
                table,
                fs,
                label,
                copy,
                mode == 3,
                check,
                cluster if fs == "FAT32" else "",
            )
            source = stack.enter_context(prepared.open("rb"))
            size, sha = c.digest(source, lambda n: report("Preparing", n, d.size))
            source.seek(0)
        if size > d.size or size % (d.sector or 512):
            raise ValueError("Capacity")
        if original:
            now = os.fstat(original.fileno())
            if (now.st_size, now.st_mtime_ns, now.st_ctime_ns) != (
                st.st_size,
                st.st_mtime_ns,
                st.st_ctime_ns,
            ):
                raise ValueError("Changed")
        report("Unmounting", 0, 0)
        with c.device(d, original) as out:
            report("Writing", 0, size)
            if d.size - size >= c.M:
                out.seek(-c.M, 2)
                if out.write(bytes(c.M)) != c.M:
                    raise OSError("I/O")
            c.write(source, out, size, sha, verify, report)
        if not any(x.dev == d.dev and x.seq == d.seq for x in c.disks()):
            raise ValueError("Changed")
        opts = c.GLib.Variant("(a{sv})", ({},))
        c.call(d.path, c.U + ".Block", "Rescan", opts)
        if eject:
            current = next(x for x in c.disks() if x.seq == d.seq and x.dev == d.dev)
            c.unmount(current, None)
            c.call(d.drive, c.U + ".Drive", "PowerOff", opts)
        return sha
