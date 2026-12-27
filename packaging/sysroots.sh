#!/bin/bash
set -eu
mkdir -p "$1"
cd "$1"
for a in amd64 arm64; do
 u=https://archive.ubuntu.com/ubuntu
 if [ "$a" = arm64 ];then u=https://ports.ubuntu.com/ubuntu-ports;fi
 mkdir -p "$a/lists/partial" "$a/pkg"
 pushd "$a"
 for suite in noble noble-updates noble-security;do
   echo "deb [arch=$a signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] $u $suite main universe"
 done > sources.list
 opt=(-o Dir::Etc::sourcelist=$PWD/sources.list -o Dir::Etc::sourceparts=- -o Dir::State::lists=$PWD/lists -o Dir::Cache=$PWD -o APT::Architecture=$a -o Acquire::Languages=none -o Dir::State::status=/dev/null)
 apt-get "${opt[@]}" update
 apt-get "${opt[@]}" download 7zip wimtools libwim15t64 libfuse3-3 libntfs-3g89t64 ntfs-3g mtools fdisk dosfstools exfatprogs libsmartcols1 libblkid1 libuuid1 libfdisk1
 for file in *.deb; do
   test "$(dpkg-deb -f "$file" Architecture)" = "$a"
   dpkg-deb -x "$file" pkg
 done
 popd
done
