# Distribution checklist

These are maintainer instructions. No public installation endpoint is verified yet.

## APT

The GitHub Pages archive is independent of Ubuntu and Debian. Configure Pages for the gh-pages branch root. Keep pool files from earlier releases. The workflow rebuilds stable and beta indices from the retained pool, signs Release and InRelease and exports the public key. The stable suite stays empty for this beta.

Set protected environment secrets APT_GPG_KEY and APT_SIGNING_FINGERPRINT for a dedicated signing subkey with access restricted to approved runs. Test import and signing in a temporary keyring. Never reuse a development test key. Review the beta job before enabling RELEASE_APPROVED. Confirm access to Pages and the archive after deployment.

Only after publication, fetch the public key over HTTPS and compare the full fingerprint with an independently authenticated maintainer announcement. Stop on a mismatch or missing announcement.

```sh
wget -O flashkit.gpg https://nullxdead.github.io/FlashKit/apt/flashkit.gpg
gpg --show-keys --fingerprint flashkit.gpg
```

After verification, from the checked-out repository:

```sh
sudo install -Dm644 flashkit.gpg /etc/apt/keyrings/flashkit.gpg
sudo install -Dm644 packaging/flashkit.sources /etc/apt/sources.list.d/flashkit.sources
sudo apt update
sudo apt install flashkit
sudo apt upgrade
sudo apt remove flashkit
```

A [Launchpad PPA](https://help.launchpad.net/Packaging/PPA) is a separate option. Prepare a signed source package for each target series, test source builds and request the necessary build architectures. Official Debian inclusion requires a separate packaging review and sponsorship process.

## Local builds

Use an Ubuntu host with the Ubuntu archive keyring, snapd, flatpak-builder, flatpak, AppStream compose and GNOME SDK and Platform 51. Keep build inputs outside the repository.

```sh
roots=$(mktemp -d)
packaging/sysroots.sh "$roots"
for a in amd64 arm64; do packaging/pack-snap.sh "$a" "$roots/$a/pkg"; done
packaging/bundle.sh "$roots"
```

DEBs ship only architecture-independent Python and resources with native system dependencies. The helper scripts extract architecture-specific binaries from signed Ubuntu Noble package indexes for the standalone Snap and Flatpak. Retain matching source archives and copyright notices for third-party components before distributing. The local snap pack path uses the GNOME content provider. The separate Snapcraft recipe needs an actual Snapcraft build test.

## Snap Store draft

**FlashKit** — Create bootable USB drives with ease.

FlashKit is a modern, native and open-source USB flashing utility for Linux. Create bootable Linux and Windows installation drives through a clean and intuitive interface.

GPL-3.0-or-later · [Website](https://github.com/nullxdead/FlashKit) · [Issues](https://github.com/nullxdead/FlashKit/issues)

Use data/512.png, docs/banner.png and the three screenshots. Reserve flashkit using the publisher account. If unavailable, review flashkit-usb. A public lookup returning no snap does not guarantee name availability. Keep strict confinement. Request review for [udisks2](https://snapcraft.io/docs/reference/interfaces/udisks2-interface/). The application lists external devices and requests an exclusive descriptor for a confirmed target under host Polkit. It does not need an unrestricted block-devices plug. Desktop and display plugs serve GTK, home and removable-media allow selecting local images. Test manual connections before requesting automatic access.

After successful review and installation tests, enable SNAP_APPROVED with restricted SNAPCRAFT_STORE_CREDENTIALS. Target commands after publication:

```sh
sudo snap install flashkit --beta
sudo snap connect flashkit:udisks2
sudo snap connect flashkit:removable-media
```

## Flathub draft

Follow the [submission process](https://docs.flathub.org/docs/for-app-authors/submission). Generate a pinned source stanza with python3 packaging/flathub.py after tagging. Before submission, replace local sysroot staging with reproducible source modules for the filesystem tools and their dependencies. Check the pinned build with flathub-build, the manifest and repository linters. Confirm public links and test both architectures. Submit against new-pr only once the sandbox write path is verified.

Permission rationale for review: the file chooser uses portals. UDisks2 system bus access supports removable drive inventory, mount checks, exclusive opening and power-off through host policy. Only graphics, display and IPC resources are requested otherwise. No network, host filesystem or host command execution is requested. Target commands after acceptance:

```sh
flatpak install flathub io.github.nullxdead.FlashKit
flatpak run io.github.nullxdead.FlashKit
```
