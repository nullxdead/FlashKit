#!/bin/bash
set -euo pipefail
: "${SIGNING_FINGERPRINT:?Set the signing key fingerprint}"
channel=$(python3 release.py channel)
[[ "$channel" = stable || "$channel" = beta ]]
mkdir -p "$1/pool/$channel"
for a in amd64 arm64; do
 pkg="dist/flashkit_$(python3 release.py deb)_$a.deb"
 test "$(dpkg-deb -f "$pkg" Architecture)" = "$a"
 cp "$pkg" "$1/pool/$channel/"
done
cp packaging/flashkit.{sources,pref} "$1/"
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
  for index in "$dest"/Packages{,.gz}; do
   for bits in 256 512; do
    mkdir -p "$dest/by-hash/SHA$bits"
    digest=$(sha${bits}sum "$index" | cut -d' ' -f1)
    cp "$index" "$dest/by-hash/SHA$bits/$digest"
   done
  done
 done
 rm -f "$dir"/{InRelease,Release,Release.gpg}
 apt-ftparchive -o APT::FTPArchive::Release::Acquire-By-Hash=yes -o APT::FTPArchive::Release::Origin=FlashKit -o APT::FTPArchive::Release::Suite="$suite" \
  -o APT::FTPArchive::Release::Codename="$suite" -o APT::FTPArchive::Release::Architectures="amd64 arm64" \
  -o APT::FTPArchive::Release::Components=main release "$dir" >Release.tmp
 mv Release.tmp "$dir/Release"
 gpg --batch -u "$SIGNING_FINGERPRINT" --clearsign -o "$dir/InRelease" "$dir/Release"
 gpg --batch -u "$SIGNING_FINGERPRINT" -abs -o "$dir/Release.gpg" "$dir/Release"
 gpgv --keyring "$PWD/flashkit.gpg" "$dir/InRelease"
done
