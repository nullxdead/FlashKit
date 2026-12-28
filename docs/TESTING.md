# Local beta test record

Ubuntu 26.04.1 x86_64, 2026-12-27. Development build from RELEASE.json.

| Check | Observed result |
| --- | --- |
| Unit and file-backed integration suite | 12 passed. Includes cancellation, corrupted gzip, short write, bad hash, changed identity, source drive, system mount, RAID and crypto policy fixtures. |
| Virtual storage | Tested IMG and gzip, bzip2, XZ round trips, GPT/MBR with FAT32, exFAT and NTFS, and an ISO with placeholder Windows paths. |
| Linux boot | Debian 13 netboot mini.iso matched the Debian SHA256SUMS entry. After writing and verifying a virtual disk, QEMU USB boot reached the BIOS installer menu. |
| EFI boot | A locally built GRUB EFI payload extracted from a synthetic ISO reached FLASHKIT_UEFI_OK under OVMF. |
| GUI | X11 screenshots in English, Ukrainian and Russian. Light and dark styles, repeated launch, 2× scale, settings, history, log and About opened. Real USB enumeration and simulated changes to the device list. Desktop and command launch tested. |
| Packaging | lintian on both DEBs, desktop-file-validate, offline AppStream check, APT dependency simulation, signed local repository with temporary test key, PackageKit installation, isolated dpkg reinstall and removal. |
| Flatpak | GNOME 51. Built both bundles. Installed and removed x86_64 in an isolated user profile, enumerated USB through UDisks2, checked a temporary FAT32 layout and helper availability. Manifest and AppStream checks passed after repository publication. |
| Snap | Both architectures packaged with snap pack and checked with --check-skeleton. Store checks passed on revisions 2 and 3. AMD64 GTK and filesystem helpers tested against core24 with GNOME and Mesa content, ARM64 helpers under QEMU. Both Store hashes matched. The complete installed snap was not tested. |

## Before public release

- Test UDisks2 exclusive writable descriptor authorization, physical unplug and replug, cancellation, power-off, automount races and busy drives in a disposable VM with USB passthrough. No physical device was written during development.
- Test an actual Windows 10/11 installer, split WIM above 4 GiB and Secure Boot. File layout fixtures do not test installation. Windows BIOS boot and NTFS boot are unavailable. Linux BIOS boot depends on the source image.
- Test actual drag-and-drop, screen readers, KDE, XFCE, Cinnamon, Fedora, ARM64 desktop execution, SD media, real Snap confinement and upgrades from an older release. Real LUKS, RAID, LVM, multipath and unusual firmware setups need testing.
- The extraction path requires temporary space for ISO, files and filesystem images. Format and ISO operations write the whole drive. Large devices are slow. Prepared layouts require 512-byte sectors and drives between 80 MiB and 2 TiB. Partition alignment reserves space at the edges.
- Major-zero source filesystems can be rejected on native builds. EFI, active holders, system mounts, configured RAID, encrypted members and inaccessible disk sequence information can lead to conservative refusals. Unsupported errors from external tools can appear in their original language.
- Raw verification compares the written region only. Cached reads are discouraged with posix_fadvise, not guaranteed to bypass the hardware cache. Power-off can fail after a completed write.
- A single checksum downloaded with the image provides no independent authenticity guarantee. Check the publisher's signed checksums where available.

GitHub Actions ran the automated suite and DEB checks on both native Ubuntu 24.04 runner architectures. The signed Pages archive served matching AMD64 and ARM64 packages to the APT client.

## Beta 2

The display test in tests/ui.py uses fixture device records. It checks the compact layout, image validation, selection persistence, removal while another drive remains, the six modes and the verification preference. It opens no block devices. Use GSK_RENDERER=cairo xvfb-run -a python3 tests/ui.py.

## Beta 3

Reproduced the session D-Bus name registration failure with the installed AMD64 Beta 2 Snap. Tested the corrected Python entry point in the installed strict profile with the GNOME and Mesa launchers. The 714-pixel window was visible and displayed the missing UDisks2 connection command. No device was opened for writing.

## Beta 4

The GNOME content provider in the installed Snap lacked four requested symbolic icons. Five application-owned SVGs now ship with the program. The UI test asserts that each is discoverable. Screenshots show the empty workspace, a selected Debian mini.iso in DD mode and the format settings. No target is needed to inspect these views.
