#!/bin/bash
set -eu
arch=$1
root=$(mktemp -d)
chmod 755 "$root"
trap 'rm -rf "$root"' EXIT
./build.sh install "$root" /usr
bash packaging/helpers.sh "$2" "$root/helpers"
mkdir -p "$root"/{meta/gui,gnome-platform,gpu-2404}
cp data/512.png "$root/meta/gui/icon.png"
sed 's|^Icon=.*|Icon=${SNAP}/meta/gui/icon.png|' data/flashkit.desktop > "$root/meta/gui/flashkit.desktop"
cat > "$root/meta/snap.yaml" <<EOF2
name: flashkit
title: FlashKit
version: '$(python3 release.py version)'
architectures: [$arch]
summary: Create bootable USB drives with ease.
description: |
  FlashKit is a modern, native and open-source USB flashing utility for Linux.
  Create bootable Linux and Windows installation drives through a clean and intuitive interface.

  Write hybrid ISO and compressed IMG files, verify data using SHA256 and prepare FAT32 UEFI media.
  This beta is for disposable drives. Writing erases all data on the selected device.
  Windows installation and physical writes are still being tested.

  Allow access to UDisks2 with sudo snap connect flashkit:udisks2
  Unmount the target volumes before writing.
  To select images from removable media use sudo snap connect flashkit:removable-media
links:
  website: ['https://github.com/nullxdead/FlashKit']
  issues: ['https://github.com/nullxdead/FlashKit/issues']
license: GPL-3.0-or-later
base: core24
grade: devel
confinement: strict
plugs:
  gpu-2404:
    interface: content
    target: \$SNAP/gpu-2404
    default-provider: mesa-2404
  gnome-46-2404:
    interface: content
    target: \$SNAP/gnome-platform
    default-provider: gnome-46-2404
apps:
  flashkit:
    command: launch
    plugs: [desktop, desktop-legacy, wayland, x11, opengl, home, removable-media, udisks2, gnome-46-2404, gpu-2404]
EOF2
cat > "$root/launch" <<'RUN'
#!/bin/sh
export SNAP_DESKTOP_RUNTIME="$SNAP/gnome-platform"
export GTK_USE_PORTAL=1
exec "$SNAP/gpu-2404/bin/gpu-2404-provider-wrapper" "$SNAP_DESKTOP_RUNTIME/command-chain/desktop-launch" "$SNAP/usr/bin/flashkit"
RUN
chmod 755 "$root/launch"
mkdir -p dist
snap pack --check-skeleton "$root"
snap pack "$root" dist
