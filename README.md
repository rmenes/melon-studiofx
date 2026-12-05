# Melon StudioFX

A live USB Linux system that turns **any x86-64 laptop** (or a Steam Deck) into a Melon multi-FX:
plug the stick and a class-compliant USB audio interface in, boot, play.

It runs the same software as the [Melon Pedal](https://github.com/rmenes/melon_pedal) — JACK, mod-host,
`melon-pedald` and the [Melon Plugins](https://github.com/rmenes/melon_plugins) — on Debian 13 with a
real-time kernel.

> **v0.2.0 status:** bootable base with the Melon GUI. It boots into a full-screen page where you load and
> save presets, build the rig and set the parameters of each block, with mouse, touch or keyboard: up to
> **4 signal paths** (each from its own input to its own output, as many as the interface has inputs), and
> inside a path a **split into 2–4 parallel branches** that merge again. Wi-Fi, SSH / SFTP, buffer setting.
> The Livtra NexFoot and the phone app work as on the pedal.

## What's in the image

| Part | What it does |
|---|---|
| Debian 13 "trixie", `linux-image-rt-amd64` | PREEMPT_RT kernel, firmware for most laptops' Wi-Fi, sound and graphics |
| `melon-audio` (from melon_pedal) | picks the audio interface: the USB one plugged in last, else the laptop's own sound card |
| JACK → mod-host → melon-pedald | the pedal's three services, unchanged, as user `melon` |
| Melon Plugins (LV2) | every plugin, built for generic x86-64 so they run on old CPUs too |
| `melon-cpu-affinity` | pins JACK and mod-host to the upper half of the CPU cores, the rest to the lower half |
| melon-data partition | `/data` (NAM models, IRs, settings, benchmark), `/home` and Bluetooth pairings survive reboots |
| First-boot benchmark | measures every plugin on *this* computer → `/data/plugin_costs.json` (the pedal's DSP limit) |
| Melon GUI + kiosk | `cage` + Chromium full screen on http://127.0.0.1:8080: **Play** (presets, paths with their inputs / outputs, splits into branches, block parameters) and **System** (Wi-Fi, interface, buffer, computer, benchmark, power). Melon branding from `melon_plugins/branding`, Fredoka font |
| Wi-Fi | NetworkManager; scan / join / forget from the GUI (Wi-Fi button in the header) through melon-pedald, as in the phone app. A polkit rule lets the `netdev` group manage it; saved networks live in `/data/network` on the stick |
| SSH | `ssh melon@<address>` (address on the System page), password **StudioFX**, full `sudo` without a password. Host keys are made once per stick and kept on `/data`. Anyone on the same network who knows the password can log in: change it for the session with `passwd`, or don't join untrusted networks |
| NAM models and IRs | Melon NAM reads **`/data/media/NAM`** (.nam, .aidax, .json), Melon Cab reads **`/data/media/IR`** (.wav, .aif, .flac); sub-folders are fine. Copy them with **SFTP** (FileZilla, WinSCP, `sftp melon@<address>`, password StudioFX: the folders `NAM` and `IR` in melon's home point there) or with the USB import below. New files appear the next time the model / IR list is opened |
| Signal paths | melon-pedald 0.6 (`melon_pedal` branch `feature/paths`, see its `docs/multifx-design.md` §7): up to 4 paths, one per input, each with its own output; a path can split into 2–4 branches that merge again (an empty branch is the dry signal). A preset holds the whole rig |
| USB import | a FAT32/exFAT stick with `put_NAM_here` / `put_IR_here` folders is copied to `/data/media` |

## Use it

1. Download `melon-studiofx-<version>-amd64.img.xz` from the [Releases](../../releases) page
   (or the latest build: Actions → Build → Artifacts).
2. Flash it to a USB stick (8 GB or more) with [balenaEtcher](https://etcher.balena.io/), or Rufus in
   **DD image** mode. Everything on the stick is erased.
3. Plug the stick and your audio interface into the laptop, boot from USB (F12 / F9 / Esc boot menu;
   Steam Deck: hold Volume Down and press Power).
4. The first boot grows the `melon-data` partition to fill the stick and runs the benchmark once
   (2–3 minutes, no sound meanwhile).

Secure Boot: Debian's signed boot chain is used, so it usually boots with Secure Boot on. If a laptop refuses,
switch Secure Boot off in its firmware settings.

### Settings

`/data/config/melon-pedal` (on the stick; `/etc/default/melon-pedal` points to it): audio interface, buffer
(`JACK_PERIOD=128`, `JACK_NPERIODS=3` by default), MIDI footswitch options (`PEDALD_ARGS`). Per-interface
buffer and ports: `/data/config/audio.d/<card id>.conf`. After a change: **Restart audio** on the status page.

Text console: Ctrl+Alt+F1 (logs in as `melon` by itself; `sudo` works). Back to the GUI: Ctrl+Alt+F7. From another computer: `ssh melon@<address>`, password `StudioFX`.

| What | Command |
|---|---|
| Which interface is used | `/usr/local/lib/melon-pedal/melon-audio list` |
| Pedal logs | `journalctl -u melon-pedald -f` |
| JACK / mod-host, xruns | `journalctl -u melon-jack -u melon-modhost -f` |
| First-boot steps (partition, settings) | `journalctl -u melon-studiofx-data` |
| Re-run the benchmark | `sudo systemctl start melon-bench` |
| Pin audio to other cores | kernel option `melon.audiocpus=2,3 melon.ctrlcpus=0,1` |
| Laptop with GPU trouble in the kiosk | `MELON_KIOSK_FLAGS="--disable-gpu"` in `/data/config/kiosk.env` |

## Build it

GitHub Actions builds the image on every push to `main` (`.github/workflows/build.yml`): first the components
(mod-host, Melon Plugins, the pedal software) in a Debian 13 container, then the live image with live-build.
Publishing a release attaches the `.img.xz`, the `.iso` and checksums. A manual run can pin
`melon_pedal` / `melon_plugins` to a branch, tag or commit.

Locally, on Debian 13 as root (a VM or a privileged container):

```bash
sudo apt install live-build debootstrap xorriso squashfs-tools mtools dosfstools e2fsprogs fdisk \
    grub-efi-amd64-bin grub-pc-bin syslinux syslinux-common isolinux
sudo ./build.sh                 # components + image  ->  out/
```

| Path | Contents |
|---|---|
| `build.sh` | the whole build: components, `lb config`, `lb build`, `.img` |
| `scripts/build-components.sh` | builds mod-host and the Melon Plugins, copies the pedal software → `components/out` |
| `scripts/stage-melon.sh` | puts the components into the image and adapts the pedal's systemd units |
| `scripts/make-image.sh` | ISO → `.img` with the `melon-data` persistence partition |
| `live/` | live-build config: package list, chroot hook, files of the image (`includes.chroot`) |
| `image/persistence.conf` | what persists on `melon-data` |
| `docs/` | concept and plans |

## Related repositories

- [rmenes/melon_pedal](https://github.com/rmenes/melon_pedal) — the pedal: `melon-pedald`, system services, hardware
- [rmenes/melon_plugins](https://github.com/rmenes/melon_plugins) — the plugins (LV2 / VST3 / AU)
