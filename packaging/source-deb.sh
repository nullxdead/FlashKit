#!/bin/bash
set -euo pipefail
umask 022
key=$1
dest=$2
export GNUPGHOME=$(mktemp -d)
trap 'rm -rf "$GNUPGHOME"' EXIT
fingerprint=$(gpg --batch --show-keys --with-colons "$key" | awk -F: '$1=="fpr"{print $10}')
test "$fingerprint" = '8C71028541D19C6D4F7C596A2342467E4E0D86D4'
root=$(mktemp -d)
trap 'rm -rf "$root" "$GNUPGHOME"' EXIT
mkdir -p "$root/DEBIAN" "$dest"
install -Dm644 "$key" "$root/etc/apt/keyrings/flashkit.gpg"
install -Dm644 packaging/flashkit.sources "$root/etc/apt/sources.list.d/flashkit.sources"
install -Dm644 packaging/flashkit.pref "$root/etc/apt/preferences.d/flashkit.pref"
cat > "$root/DEBIAN/control" <<CONTROL
Package: flashkit-apt-source
Version: $(python3 release.py deb)
Architecture: all
Section: admin
Priority: optional
Maintainer: 0xdead <256448078+nullxdead@users.noreply.github.com>
Description: signed FlashKit beta repository for APT
 Adds a scoped public key, package preferences and a DEB822 source.
 No FlashKit application or maintainer scripts are included.
CONTROL
dpkg-deb --root-owner-group -Zxz -b "$root" "$dest/flashkit-apt-source.deb"
