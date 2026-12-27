#!/bin/bash
set -eu
id=io.github.nullxdead.FlashKit
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
flatpak-builder --user --disable-rofiles-fuse --state-dir="$work/state" "$work/build" "$id.yml"
mkdir -p dist
for a in amd64 arm64;do
 arch=x86_64
 if [ "$a" = arm64 ];then arch=aarch64;fi
 stage=$work/$a
 mkdir "$stage"
 cp -r "$work/build"/{files,export,metadata} "$stage/"
 sed -i -E "s,/(x86_64|aarch64)/,/$arch/,g" "$stage/metadata"
 bash packaging/helpers.sh "$1/$a/pkg" "$stage/files/helpers"
 file "$stage/files/helpers/bin/sfdisk" | grep -E "$(if [ "$a" = amd64 ];then echo x86-64;else echo aarch64;fi)"
 flatpak build-export --arch=$arch "$work/repo" "$stage" master
 flatpak build-bundle --arch=$arch "$work/repo" "dist/flashkit-$(python3 release.py version)-$arch.flatpak" "$id" master
done
