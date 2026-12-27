#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT
mkdir -p "$TMPDIR/tree/efi/boot"
printf 'serial --speed=115200\nterminal_output serial\necho FLASHKIT_UEFI_OK\nhalt\n' > "$TMPDIR/grub.cfg"
grub-mkstandalone -O x86_64-efi -o "$TMPDIR/tree/efi/boot/bootx64.efi" "boot/grub/grub.cfg=$TMPDIR/grub.cfg"
genisoimage -quiet -J -R -o "$TMPDIR/source.iso" "$TMPDIR/tree"
python3 - <<'PY'
import os,core as c
p=c.Path(os.environ['TMPDIR'])
work=p/'disk'
work.mkdir()
image=c.prepare(work,128*c.M,'GPT','FAT32','FLASHKIT',p/'source.iso',False,lambda:None)
with image.open('rb') as f,(p/'usb.raw').open('w+b') as out:
 n,h=c.digest(f,lambda n:None)
 f.seek(0)
 c.write(f,out,n,h,True,lambda *args:None)
PY
cp /usr/share/OVMF/OVMF_VARS_4M.fd "$TMPDIR/vars"
timeout 35 qemu-system-x86_64 -machine q35 -m 384 -nodefaults -display none -serial stdio \
 -drive if=pflash,unit=0,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
 -drive if=pflash,unit=1,format=raw,file="$TMPDIR/vars" \
 -device qemu-xhci -drive if=none,id=usb,format=raw,file="$TMPDIR/usb.raw" \
 -device usb-storage,drive=usb >"$TMPDIR/console" || true
grep -a FLASHKIT_UEFI_OK "$TMPDIR/console"
