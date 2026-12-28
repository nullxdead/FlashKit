#!/bin/bash
set -euo pipefail
umask 022
cd "$(dirname "$0")"
ID=io.github.nullxdead.FlashKit
python3 release.py
install_app(){
 local root="$1$2" app="$1$2/share/flashkit"
 install -d "$app/data" "$root/bin"
 install -m644 core.py jobs.py main.py RELEASE.json "$app"
 install -m644 data/icon.svg data/flight.svg data/style.css "$app/data"
 install -d "$app/data/icons"
 install -m644 data/icons/*.svg "$app/data/icons/"
 for lang in po/*.po; do
  l=$(basename "$lang" .po)
  mkdir -p "$app/locale/$l/LC_MESSAGES"
  msgfmt -c "$lang" -o "$app/locale/$l/LC_MESSAGES/flashkit.mo"
 done
 install -Dm644 data/flashkit.desktop "$root/share/applications/$ID.desktop"
 install -Dm644 "data/$ID.metainfo.xml" "$root/share/metainfo/$ID.metainfo.xml"
 install -Dm644 data/icon.svg "$root/share/icons/hicolor/scalable/apps/$ID.svg"
 for n in 128 256 512;do install -Dm644 "data/$n.png" "$root/share/icons/hicolor/${n}x$n/apps/$ID.png";done
 cat > "$root/bin/flashkit" <<'LAUNCH'
#!/bin/sh
export PATH="$PATH:/usr/sbin:/sbin"
exec python3 -B "$(dirname "$(readlink -f "$0")")/../share/flashkit/main.py" "$@"
LAUNCH
 chmod 755 "$root/bin/flashkit"
}
if [ "${1:-}" = install ];then install_app "$2" "$3";exit;fi
v=$(python3 release.py deb)
mkdir -p dist
for arch in "${@:-$(dpkg --print-architecture)}"; do
 case "$arch" in amd64|arm64);; *)exit 2;;esac
 stage=$(mktemp -d)
 trap 'rm -rf "$stage"' EXIT
 install_app "$stage" /usr
 doc="$stage/usr/share/doc/flashkit"
 install -Dm644 debian/copyright "$doc/copyright"
 mkdir -p "$stage/usr/share/man/man1"
 gzip -9n <data/flashkit.1 > "$stage/usr/share/man/man1/flashkit.1.gz"
 gzip -9n <debian/changelog > "$doc/changelog.gz"
 mkdir "$stage/DEBIAN"
 { echo "Package: flashkit";echo "Version: $v";echo "Architecture: $arch";grep -E '^(Section|Priority|Maintainer|Homepage):' debian/control; echo "Installed-Size: $(du -sk "$stage/usr"|cut -f1)";sed -n '/^Depends:/,$p' debian/control; } > "$stage/DEBIAN/control"
 dpkg-deb --root-owner-group -Zxz -b "$stage" "dist/flashkit_${v}_$arch.deb"
 rm -rf "$stage"
 trap - EXIT
done
