![FlashKit](docs/banner.png)

# FlashKit

**Flash anything. Boot anywhere.**

FlashKit is a native GTK 4 and Libadwaita utility for preparing removable drives on Linux. It runs locally without an account. This development beta is for testing on disposable drives. Confirm the model, path and capacity before writing. **All existing data on the target will be lost.**

| English | Русский | Українська |
|---|---|---|
| ![Light](docs/en.png) | ![Dark](docs/ru.png) | ![Ukrainian](docs/uk.png) |

## Choosing a mode

- Automatic uses raw writing for disk images and hybrid ISO files. Other ISO files go through FAT32 extraction for UEFI.
- DD preserves the image layout. Gzip, XZ and bzip2 IMG files are decompressed in a stream. The first pass checks size and computes SHA256. Optional verification reads back the written bytes.
- ISO and Windows extract a trusted ISO to a temporary tree, check for a removable-media EFI loader, and build a FAT32 partition. Windows also checks for installation files. An oversized install.wim is split with wimlib on the temporary copy. The original file is opened read-only.
- Format creates a single FAT32, exFAT or NTFS volume on GPT or MBR media. Restore creates one GPT exFAT volume. Neither mode recovers lost files.
- Turn on advanced settings to load a SHA256SUMS file. Select its row again to clear it. History restores the settings for review. Writing always requires a fresh confirmation.

## Installation

Use Ubuntu 24.04 or newer, or a compatible Debian desktop with GTK ≥ 4.10, Libadwaita ≥ 1.4, UDisks2 and a Polkit agent. Targets are AMD64 and ARM64. Actual tests ran on Ubuntu 26.04 AMD64. Fedora, other desktops and ARM hardware need validation.

From a local folder containing the verified packages, run:

```sh
sha256sum -c SHA256SUMS
sudo apt install ./flashkit_*_"$(dpkg --print-architecture)".deb
flashkit
```

Use `sudo apt remove flashkit` to uninstall. Personal settings and operation history remain in the XDG config directory under flashkit. Run as your normal desktop user.

For a locally built Flatpak with the matching GNOME platform available:

```sh
flatpak install --user ./flashkit-*-"$(uname -m)".flatpak
flatpak run io.github.nullxdead.FlashKit
```

The standalone bundles include additional filesystem tools. The base development manifest alone builds the raw image writer. Unmount target volumes before using a sandboxed build. The Snap and Flatpak do not request a host shell or an unrestricted filesystem. [Download the beta DEBs](https://github.com/nullxdead/FlashKit/releases/tag/v1.0.0-beta.1) or follow the [signed APT installation guide](https://nullxdead.github.io/FlashKit/). The APT key fingerprint is `8C71 0285 41D1 9C6D 4F7C 596A 2342 467E 4E0D 86D4`. After connecting the beta suite, use `sudo apt update && sudo apt install flashkit`. The [Snap Store beta](https://snapcraft.io/flashkit) is available on AMD64 and ARM64. Flathub is not published. See [distribution](docs/DISTRIBUTION.md) for details.

## Snap beta

```sh
sudo snap install flashkit --beta
sudo snap connect flashkit:udisks2
snap run flashkit
```

Unmount target volumes first. For source files on another removable drive, connect `flashkit:removable-media` using `sudo snap connect flashkit:removable-media`. Remove with `sudo snap remove flashkit`. The store accepted the packages. End-to-end operation in an installed Snap still requires testing.

## Development

```sh
sudo apt install python3-gi gir1.2-adw-1 gir1.2-gtk-4.0 gettext udisks2 polkitd fdisk dosfstools mtools ntfs-3g exfatprogs 7zip wimtools genisoimage lintian appstream desktop-file-utils
./build.sh amd64 arm64
python3 -m unittest discover -s tests -v
lintian dist/*.deb
appstreamcli validate --no-net data/*.metainfo.xml
./build.sh install "$PWD/dist/dev" /usr
dist/dev/usr/bin/flashkit
```

Use `/usr/bin/python3` if your default interpreter lacks PyGObject. For the optional firmware test install grub-efi-amd64-bin, ovmf and qemu-system-x86, then run `tests/boot.sh`. The script creates a temporary USB disk file. No real device is passed to QEMU.

Read [testing and limitations](docs/TESTING.md), [security](SECURITY.md) and [contribution notes](CONTRIBUTING.md) before testing. Copyright 2026 0xdead. [GPL-3.0-or-later](LICENSE).
