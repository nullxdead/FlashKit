import bz2, gzip, lzma, hashlib, os, re, stat, uuid, fcntl, shutil, subprocess
from pathlib import Path
from dataclasses import dataclass
from gi.repository import Gio, GLib

U = "org.freedesktop.UDisks2"
ROOT = "/org/freedesktop/UDisks2"
M = 1048576


def bus():
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None)


def call(path, interface, method, args=None):
    return (
        bus().call_sync(U, path, interface, method, args, None, 0, 30000, None).unpack()
    )


@dataclass(frozen=True)
class Disk:
    path: str
    drive: str
    node: str
    model: str
    size: int
    serial: str
    seq: int
    dev: int
    parts: tuple
    sector: int


def disks():
    objects = call(ROOT, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
    result = []
    for p, obj in objects.items():
        b = obj.get(U + ".Block", {})
        d = objects.get(b.get("Drive"), {}).get(U + ".Drive", {})
        if (
            not d
            or U + ".Partition" in obj
            or b["HintSystem"]
            or b["HintIgnore"]
            or b["ReadOnly"]
        ):
            continue
        link = d["ConnectionBus"]
        if link != "usb" and not (
            d["MediaRemovable"] and d["Media"].startswith(("flash_sd", "flash_mmc"))
        ):
            continue
        node = bytes(b["Device"]).rstrip(b"\0").decode()
        if not re.fullmatch("/dev/(sd[a-z]+|mmcblk[0-9]+|nvme[0-9]+n[0-9]+)", node):
            continue
        sys = Path("/sys/class/block") / Path(node).name
        if not b["Size"]:
            continue
        seq = next(
            (
                int(Path(bytes(x).rstrip(b"\0").decode()).name)
                for x in b["Symlinks"]
                if re.fullmatch(b"/dev/disk/by-diskseq/[0-9]+", bytes(x).rstrip(b"\0"))
            ),
            0,
        )
        try:
            seq = int((sys / "diskseq").read_text())
            sector = int((sys / "queue/logical_block_size").read_text())
        except OSError:
            sector = 0
        if not seq:
            continue
        parts = tuple(
            sorted(
                (k, v[U + ".Block"]["IdType"], v[U + ".Block"]["Size"])
                for k, v in objects.items()
                if v.get(U + ".Block", {}).get("Drive") == b["Drive"]
            )
        )
        result.append(
            Disk(
                p,
                b["Drive"],
                node,
                f"{d['Vendor']} {d['Model']} · {link.upper()}".strip(),
                b["Size"],
                d["Serial"],
                seq,
                b["DeviceNumber"],
                parts,
                sector,
            )
        )
    return result


def protect(d, source=None):
    if d not in disks():
        raise ValueError("Changed")
    objects = call(ROOT, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
    paths = {p for p, _, _ in d.parts}
    if not paths.issubset(objects):
        raise ValueError("Changed")
    for path, obj in objects.items():
        block = obj.get(U + ".Block", {})
        if block.get("CryptoBackingDevice") in paths:
            raise ValueError("Protected")
        if path not in paths:
            continue
        part = obj.get(U + ".Partition", {})
        # Reject an active firmware boot partition, including an unmounted ESP.
        if str(part.get("Type", "")).lower() in (
            "0xef",
            "c12a7328-f81f-11d2-ba4b-00a0c93ec93b",
        ):
            firmware = Path("/sys/firmware/efi/efivars")
            if firmware.exists():
                current = next(firmware.glob("BootCurrent-*"), None)
                if not current:
                    raise ValueError("Protected")
                number = int.from_bytes(current.read_bytes()[4:6], "little")
                entry = next(firmware.glob(f"Boot{number:04X}-*"), None)
                if not entry:
                    raise ValueError("Protected")
                data = entry.read_bytes()
                ident = part.get("UUID", "")
                if not ident:
                    raise ValueError("Protected")
                signature = (
                    uuid.UUID(ident).bytes_le
                    if len(ident) == 36
                    else bytes.fromhex(ident.split("-")[0])[::-1]
                )
                if signature in data:
                    raise ValueError("Protected")
        if (
            block.get("Configuration")
            or block.get("MDRaidMember", "/") != "/"
            or block.get("IdUsage") in ("raid", "crypto")
            or obj.get(U + ".Swapspace", {}).get("Active")
        ):
            raise ValueError("Protected")
        for m in obj.get(U + ".Filesystem", {}).get("MountPoints", []):
            if not bytes(m).startswith((b"/media/", b"/run/media/")):
                raise ValueError("Protected")
        if source and os.fstat(source.fileno()).st_dev == block["DeviceNumber"]:
            raise ValueError("Protected")
    if Path("/.flatpak-info").exists() or os.getenv("SNAP"):
        # The kernel must grant exclusive open even if a portal hides the source device.
        if any(objects[p].get(U + ".Filesystem", {}).get("MountPoints") for p in paths):
            raise ValueError("Protected")
        return
    if os.stat(d.node).st_rdev != d.dev:
        raise ValueError("Changed")
    base = Path("/sys/class/block") / Path(d.node).name
    nodes = [base] + [x for x in base.iterdir() if (x / "partition").exists()]
    ids = {(x / "dev").read_text().strip() for x in nodes}
    if any(list((x / "holders").iterdir()) for x in nodes):
        raise ValueError("Protected")
    if source:
        dev = os.fstat(source.fileno()).st_dev
        if f"{os.major(dev)}:{os.minor(dev)}" in ids or not os.major(dev):
            raise ValueError("Protected")
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        if fields[2] in ids and not fields[4].startswith(("/media/", "/run/media/")):
            raise ValueError("Protected")
    for line in Path("/proc/swaps").read_text().splitlines()[1:]:
        if Path(line.split()[0]).name in [x.name for x in nodes]:
            raise ValueError("Protected")


def unmount(d, source):
    protect(d, source)
    objects = call(ROOT, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
    for path, _, _ in d.parts:
        if objects[path].get(U + ".Filesystem", {}).get("MountPoints"):
            protect(d, source)
            call(path, U + ".Filesystem", "Unmount", GLib.Variant("(a{sv})", ({},)))
    protect(d, source)


def device(d, source):
    unmount(d, source)
    args = GLib.Variant("(sa{sv})", ("rw", {"flags": GLib.Variant("i", os.O_EXCL)}))
    reply, fds = bus().call_with_unix_fd_list_sync(
        U, d.path, U + ".Block", "OpenDevice", args, None, 0, 120000, None, None
    )
    f = os.fdopen(fds.get(reply.unpack()[0]), "r+b", buffering=0)
    try:
        protect(d, source)
        if os.fstat(f.fileno()).st_rdev != d.dev:
            raise ValueError("Changed")
        sector = int.from_bytes(fcntl.ioctl(f, 0x1268, bytes(4)), "little")
        if sector != (d.sector or 512):
            raise ValueError("Capacity")
        for request, expected in [(0x80081280, d.seq), (0x80081272, d.size)]:
            if int.from_bytes(fcntl.ioctl(f, request, bytes(8)), "little") != expected:
                raise ValueError("Changed")
        return f
    except BaseException:
        f.close()
        raise


def stream(f):
    f.seek(0)
    head = f.read(6)
    f.seek(0)
    for magic, op in [
        (b"\xfd7zXZ\0", lzma.open),
        (b"BZh", bz2.open),
        (b"\x1f\x8b", gzip.open),
    ]:
        if head.startswith(magic):
            return op(f, "rb")
    return f


def inspect(f):
    if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
        raise ValueError("Invalid image")
    s = stream(f)
    data = s.read(M)
    if len(data) < 512 or data.startswith(
        (b"PK\x03\x04", b"%PDF-", b"\x89PNG", b"\x7fELF")
    ):
        raise ValueError("Invalid image")
    iso = data[32769:32774] in (b"CD001", b"BEA01", b"NSR02", b"NSR03")
    hybrid = data[510:512] == b"\x55\xaa" and any(data[446:510])
    name = data[32808:32840].decode("ascii", "ignore").strip(" \0") if iso else ""
    if (
        not iso
        and not hybrid
        and data[510:512] != b"\x55\xaa"
        and not str(f.name).lower().endswith((".img", ".img.gz", ".img.xz", ".img.bz2"))
    ):
        raise ValueError("Invalid image")
    return iso, hybrid, name, s is not f


def digest(s, report, limit=None):
    h = hashlib.sha256()
    n = 0
    while chunk := s.read(min(M, limit - n) if limit is not None else M):
        h.update(chunk)
        n += len(chunk)
        report(n)
    return n, h.hexdigest()


def checksum(path, filename):
    for line in Path(path).read_text().splitlines():
        if re.fullmatch("[0-9a-fA-F]{64}", line[:64]) and line[64:].strip().lstrip(
            "*"
        ) in ("", filename, "./" + filename):
            return line[:64].lower()
    raise ValueError("Checksum")


def write(s, out, size, expected, verify, report):
    h = hashlib.sha256()
    n = 0
    out.seek(0)
    try:
        while block := s.read(4 * M):
            report("Writing", n, size)
            if n + len(block) > size:
                raise ValueError("Changed")
            view = memoryview(block)
            while view:
                done = out.write(view)
                if not done:
                    raise OSError("I/O")
                view = view[done:]
                n += done
            h.update(block)
        if (n, h.hexdigest()) != (size, expected):
            raise ValueError("Checksum")
        report("Sync", n, size)
    finally:
        out.flush()
        os.fsync(out.fileno())
    if verify:
        os.posix_fadvise(out.fileno(), 0, size, os.POSIX_FADV_DONTNEED)
        out.seek(0)
        if digest(out, lambda x: report("Verifying", x, size), size) != (
            size,
            expected,
        ):
            raise ValueError("Checksum")


def prepare(tmp, size, table, fs, label, iso, windows, check, cluster=""):
    if not re.fullmatch("[A-Za-z0-9 _-]{1,11}", label) or not label.strip():
        raise ValueError("Bad label")
    if size < 80 * M or size > 2**41 or size % 512:
        raise ValueError("Capacity")

    def run(*args, stdin=""):
        check()
        env = os.environ.copy()
        helpers = Path("/app/helpers")
        if env.get("SNAP"):
            helpers = Path(env["SNAP"]) / "helpers"
        if (env.get("SNAP") or Path("/.flatpak-info").exists()) and (
            helpers / "bin" / args[0]
        ).is_file():
            args = (str(helpers / "bin" / args[0]), *args[1:])
            env["LD_LIBRARY_PATH"] = (
                str(helpers / "lib") + ":" + env.get("LD_LIBRARY_PATH", "")
            )
        with subprocess.Popen(
            args,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            cwd=tmp,
        ) as proc:
            try:
                while True:
                    try:
                        _, err = proc.communicate(stdin, timeout=0.3)
                        break
                    except subprocess.TimeoutExpired:
                        stdin = None
                        check()
            except BaseException:
                proc.kill()
                raise
            if proc.returncode:
                raise RuntimeError(str(args[0]) + " " + err[-500:])

    folder = tmp / "tree"
    if iso:
        folder.mkdir()
        with iso.open("rb") as f:
            header = f.read(65536)
        fmt = "-tudf" if b"NSR02" in header or b"NSR03" in header else "-tiso"
        run(shutil.which("7zz") or "7z", "x", fmt, "-y", "-o" + str(folder), "--", iso)
        files = {}
        for p in folder.rglob("*"):
            if p.is_symlink() or not (p.is_dir() or p.is_file()):
                raise ValueError("Invalid image")
            files[p.relative_to(folder).as_posix().lower()] = p
        if not any(
            k in files
            for k in (
                "efi/boot/bootx64.efi",
                "efi/boot/bootaa64.efi",
                "efi/boot/bootia32.efi",
            )
        ):
            raise ValueError("UEFI")
        if windows and (
            "sources/boot.wim" not in files
            or not any(
                k in files
                for k in (
                    "sources/install.wim",
                    "sources/install.esd",
                    "sources/install.swm",
                )
            )
        ):
            raise ValueError("Invalid image")
        wim = files.get("sources/install.wim")
        if wim and wim.stat().st_size >= 2**32:
            run("wimlib-imagex", "split", wim, wim.with_suffix(".swm"), "3800")
            wim.unlink()
    image = tmp / "drive.img"
    with image.open("wb") as f:
        f.truncate(size)
    sectors = (size - 2 * M) // 512
    kind = (
        ("U" if iso else "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7")
        if table == "GPT"
        else ("c" if fs == "FAT32" else "7")
    )
    run(
        "sfdisk",
        image,
        stdin=f"label: {'gpt' if table=='GPT' else 'dos'}\n2048,{sectors},{kind}\n",
    )
    part = tmp / "part"
    with part.open("wb") as f:
        f.truncate(sectors * 512)
    if fs == "FAT32":
        run(
            "mkfs.fat",
            "-F",
            "32",
            "-n",
            label.upper(),
            *(["-s", str(int(cluster) // 512)] if cluster else []),
            part,
        )
        if iso:
            run("mcopy", "-s", "-i", part, *folder.iterdir(), "::/")
    elif fs == "NTFS":
        run("mkntfs", "-F", "-Q", "-L", label, "-p", "2048", "-s", "512", part)
    else:
        run("mkfs.exfat", "-L", label, part)
    with image.open("r+b") as dst, part.open("rb") as src:
        dst.seek(M)
        while block := src.read(4 * M):
            check()
            if block.count(0) == len(block):
                dst.seek(len(block), 1)
            else:
                dst.write(block)
    return image
