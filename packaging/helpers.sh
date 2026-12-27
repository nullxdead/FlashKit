#!/bin/bash
# Copy a minimal tool set from an extracted Ubuntu 24.04 target sysroot.
set -eu
p=$(realpath "$1")
dest=$2
mkdir -p "$dest"/{bin,lib,licenses}
cp -L "$p"/usr/lib/7zip/{7z,7z.so} "$p"/usr/sbin/{sfdisk,mkfs.fat,mkfs.exfat} "$p"/sbin/mkntfs "$p"/usr/bin/{mcopy,wimlib-imagex} "$dest/bin/"
cp -L "$p"/lib/*-linux-gnu/{libntfs-3g.so.89,libfuse3.so.3} "$p"/usr/lib/*-linux-gnu/{libwim.so.15,libsmartcols.so.1,libfdisk.so.1,libuuid.so.1,libblkid.so.1} "$dest/lib/"
for f in "$p"/usr/share/doc/*/copyright; do cp -L "$f" "$dest/licenses/$(basename "$(dirname "$f")")";done
