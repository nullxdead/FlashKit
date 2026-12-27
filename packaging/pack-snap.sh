#!/bin/bash
set -eu
arch=$1
root=$(mktemp -d)
chmod 755 "$root"
trap 'rm -rf "$root"' EXIT
./build.sh install "$root" /usr
bash packaging/helpers.sh "$2" "$root/helpers"
mkdir -p "$root"/{meta/gui,gnome-platform}
cp data/512.png "$root/meta/gui/icon.png"
sed 's|^Icon=.*|Icon=${SNAP}/meta/gui/icon.png|' data/flashkit.desktop > "$root/meta/gui/flashkit.desktop"
cat > "$root/meta/snap.yaml" <<EOF2
name: flashkit
version: '$(python3 release.py version)'
architectures: [$arch]
summary: Create bootable USB drives with ease.
description: FlashKit writes disk images to removable drives with optional verification.
license: GPL-3.0-or-later
base: core24
grade: devel
confinement: strict
plugs:
  gnome-46-2404:
    interface: content
    target: \$SNAP/gnome-platform
    default-provider: gnome-46-2404
apps:
  flashkit:
    command: launch
    plugs: [desktop, desktop-legacy, wayland, x11, opengl, home, removable-media, udisks2, gnome-46-2404]
EOF2
cat > "$root/launch" <<'RUN'
#!/bin/sh
export SNAP_DESKTOP_RUNTIME="$SNAP/gnome-platform"
exec "$SNAP_DESKTOP_RUNTIME/command-chain/desktop-launch" "$SNAP/usr/bin/flashkit"
RUN
chmod 755 "$root/launch"
mkdir -p dist
snap pack --check-skeleton "$root"
snap pack "$root" dist
