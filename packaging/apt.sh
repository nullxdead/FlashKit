#!/bin/bash
set -euo pipefail
: "${SIGNING_FINGERPRINT:?Set the signing key fingerprint}"
channel=$(python3 release.py channel)
[[ "$channel" = stable || "$channel" = beta ]]
mkdir -p "$1/pool/$channel"
cp dist/*.deb "$1/pool/$channel/"
cd "$1"
gpg --batch --export "$SIGNING_FINGERPRINT" > flashkit.gpg
test -s flashkit.gpg
for suite in stable beta; do
 mkdir -p "pool/$suite"
 dir="dists/$suite"
 for arch in amd64 arm64; do
  dest="$dir/main/binary-$arch"
  mkdir -p "$dest"
  dpkg-scanpackages --multiversion -a "$arch" "pool/$suite" /dev/null > "$dest/Packages"
  gzip -9nc "$dest/Packages" > "$dest/Packages.gz"
 done
 rm -f "$dir"/{InRelease,Release,Release.gpg}
 apt-ftparchive -o APT::FTPArchive::Release::Origin=FlashKit -o APT::FTPArchive::Release::Suite="$suite" \
  -o APT::FTPArchive::Release::Codename="$suite" -o APT::FTPArchive::Release::Architectures="amd64 arm64" \
  -o APT::FTPArchive::Release::Components=main release "$dir" >Release.tmp
 mv Release.tmp "$dir/Release"
 gpg --batch -u "$SIGNING_FINGERPRINT" --clearsign -o "$dir/InRelease" "$dir/Release"
 gpg --batch -u "$SIGNING_FINGERPRINT" -abs -o "$dir/Release.gpg" "$dir/Release"
 gpgv --keyring "$PWD/flashkit.gpg" "$dir/InRelease"
done
