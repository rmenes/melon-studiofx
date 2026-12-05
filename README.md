<p align="center">
  <img src="docs/images/banner.webp" alt="Melon StudioFX: any laptop + one USB stick = a Melon multi-FX rig" width="100%">
</p>

<p align="center">
  <a href="../../actions/workflows/build.yml"><img src="https://github.com/rmenes/melon-studiofx/actions/workflows/build.yml/badge.svg" alt="Build"></a>
  <img src="https://img.shields.io/badge/version-0.2.0-FF5D73" alt="Version 0.2.0">
  <img src="https://img.shields.io/badge/Debian_13-PREEMPT__RT-4CB35A" alt="Debian 13, PREEMPT_RT kernel">
  <img src="https://img.shields.io/badge/x86--64-laptops_·_Steam_Deck-1E3A2B" alt="x86-64 laptops and Steam Deck">
</p>

<p align="center">
  <b>Plug the stick and a USB audio interface into a laptop, boot, play.</b><br>
  Melon StudioFX is a live Linux system that boots straight into the Melon multi-FX:<br>
  the same engine as the <a href="https://github.com/rmenes/melon_pedal">Melon Pedal</a>, running the
  <a href="https://github.com/rmenes/melon_plugins">Melon Plugins</a>, on any x86-64 computer.
</p>

<br>

<p align="center">
  <img src="docs/images/gui-play.webp" alt="The Melon StudioFX Play screen: presets, two signal paths, one split into two branches" width="92%">
</p>

## 🍉 What you get

<table>
<tr>
<td width="50%" valign="top">

**A pedalboard on screen**<br>
Presets in 4 banks, the chain from **IN** to **OUT**, tap a block to edit it. Mouse, touch screen,
keyboard or the Livtra NexFoot footswitch: they all stay in step.

</td>
<td width="50%" valign="top">

**Up to 4 signal paths**<br>
Each path has its own input and output: guitar on input 2, vocals on input 1, each with its own
chain. As many paths as your interface has inputs.

</td>
</tr>
<tr>
<td valign="top">

**Split and merge**<br>
Split a path into 2–4 parallel branches that merge again: two amps blended, a wet/dry rig, a
clean and a dirty sound side by side.

</td>
<td valign="top">

**Every Melon Plugin**<br>
Drives, NAM amp captures, cabinets with IRs, modulation, delays, reverbs, EQs, pitch and synths,
built for any x86-64 CPU (old laptops too).

</td>
</tr>
<tr>
<td valign="top">

**Real-time audio**<br>
PREEMPT_RT kernel, JACK, audio pinned to its own CPU cores, a per-computer DSP benchmark, and a
buffer setting with a dropout warning.

</td>
<td valign="top">

**Your stick, your rig**<br>
Presets, settings, NAM models, IRs and Wi-Fi networks are saved on the stick. Copy files over SFTP or
from another USB stick.

</td>
</tr>
</table>

## 🚀 Quick start

1. **Download** `melon-studiofx-<version>-amd64.img.xz` from [Releases](../../releases), or the newest
   build under [Actions](../../actions/workflows/build.yml) → latest run → Artifacts.
2. **Flash** it to a USB stick (8 GB or more) with [balenaEtcher](https://etcher.balena.io/), or Rufus in
   **DD image** mode. Everything on the stick is erased.
3. **Boot** from the stick: the boot menu is usually F12, F9 or Esc. On a Steam Deck, hold **Volume Down**
   and press **Power**. Your laptop's own system is not touched.
4. **Plug in** a class-compliant USB audio interface. It is picked up by itself.
5. The first boot measures every plugin on this computer (2–3 minutes, no sound meanwhile).
   Then tap **IN** to choose the input your guitar is on, add blocks, and save a preset.

> [!TIP]
> If a laptop refuses to boot with Secure Boot on, switch Secure Boot off in its firmware settings.

## 🎛️ Signal paths

```mermaid
flowchart LR
    in2([In 2 · guitar]) --> gate[Gate] --> dirt[Dirt]
    dirt --> nam[NAM] --> cab[Cab] --> dly[Delay]
    dirt --> cho[Chorus] --> dly
    dly --> rev[Reverb] --> out12([Out 1+2])
    in1([In 1 · vocals]) --> comp[Comp] --> rev2[Reverb] --> out34([Out 3+4])

    classDef io fill:#1E3A2B,stroke:#7FD68A,color:#F4FBE9
    classDef fx fill:#21402F,stroke:#4CB35A,color:#F4FBE9
    classDef pink fill:#FF5D73,stroke:#C8384E,color:#0F2016
    class in1,in2,out12,out34 io
    class gate,cab,cho,dly,rev,comp,rev2 fx
    class dirt,nam pink
```

- **+ Add path** gives the next input its own chain to its own output: up to 4, one per input (2 on a
  PreSonus iOne, 4 on a 4-in / 4-out interface).
- **Split** a path into branches A–D. The "+" before the split, in each branch and after the merge adds a
  block right there; an empty branch carries the dry signal.
- **Move to…** sends the selected block to another path or branch, with its settings.
- A preset stores the whole rig: every path, its blocks and settings, and the inputs and outputs.

<table>
<tr>
<td width="33%"><img src="docs/images/gui-io.webp" alt="Choosing a path's input and output"></td>
<td width="33%"><img src="docs/images/gui-save.webp" alt="Saving a preset with the on-screen keyboard"></td>
<td width="33%"><img src="docs/images/gui-wifi.webp" alt="Joining a Wi-Fi network"></td>
</tr>
<tr>
<td align="center"><sub>Each path's input and output</sub></td>
<td align="center"><sub>Save a preset (on-screen keyboard for touch screens)</sub></td>
<td align="center"><sub>Wi-Fi, right from the header</sub></td>
</tr>
</table>

## 🎚️ NAM models and IRs

| | Folder on the stick | Files |
|---|---|---|
| **Melon NAM** (amp captures) | `/data/media/NAM` | `.nam`, `.aidax`, `.json` |
| **Melon Cab** (cabinet IRs) | `/data/media/IR` | `.wav`, `.aif`, `.flac` |

Sub-folders are fine. Two ways to get files there:

- **SFTP** (FileZilla, WinSCP or `sftp`): connect to the address shown on the **System** page, user
  `melon`, password `StudioFX`. The folders `NAM` and `IR` are right where you land.
- **Another USB stick** (FAT32 or exFAT) with folders `put_NAM_here` and `put_IR_here`: plug it in and the
  files are copied over.

New files show up the next time you open the model or IR list.

## 🛠️ Remote access and troubleshooting

Once the laptop is on Wi-Fi (or a cable), its address is on the **System** page:

```bash
ssh melon@<address>          # password: StudioFX, full sudo without a password
```

> [!WARNING]
> Anyone on the same network who knows the password can log in with full rights. Fine at home; on a
> shared network, run `passwd` first (it lasts until the next reboot).

On the laptop itself: **Ctrl+Alt+F1** opens a text console (already logged in as `melon`),
**Ctrl+Alt+F7** goes back to the GUI.

| What | Command |
|---|---|
| Which interface is used | `/usr/local/lib/melon-pedal/melon-audio list` |
| Pedal logs | `journalctl -u melon-pedald -f` |
| JACK / mod-host, xruns | `journalctl -u melon-jack -u melon-modhost -f` |
| First-boot steps (partition, settings) | `journalctl -u melon-studiofx-data` |
| Benchmark log | `journalctl -u melon-bench -b` or `/data/logs/bench-*.log` |
| Re-run the benchmark | `sudo systemctl start melon-bench` (or **Run benchmark** on the System page) |
| Pin audio to other cores | kernel option `melon.audiocpus=2,3 melon.ctrlcpus=0,1` |
| Laptop with GPU trouble in the kiosk | `MELON_KIOSK_FLAGS="--disable-gpu"` in `/data/config/kiosk.env` |

Settings live on the stick in `/data/config/melon-pedal` (interface, default buffer, MIDI footswitch options
in `PEDALD_ARGS`) and `/data/config/audio.d/<card>.conf` (buffer per interface, written by the GUI).

## 🧪 Tested hardware

| Computer | Interface | Notes |
|---|---|---|
| Dell laptop (Intel, HDA PCH sound) | PreSonus AudioBox iOne | guitar on input 2 (Hi-Z), 256 × 3 |

Tried it on something else? Open an issue with the computer, the interface and the buffer that runs clean.

<details>
<summary><b>🔩 What's inside the image</b></summary>

| Part | What it does |
|---|---|
| Debian 13 "trixie", `linux-image-rt-amd64` | PREEMPT_RT kernel, firmware for most laptops' Wi-Fi, sound and graphics |
| `melon-audio` (from melon_pedal) + `usb-first` | picks the audio interface: a USB one first (the one plugged in last), else the laptop's own sound card |
| JACK → mod-host → melon-pedald | the pedal's services as user `melon`; melon-pedald 0.6 adds signal paths and splits (`melon_pedal` branch `feature/paths`, its `docs/multifx-design.md` §7) |
| Melon Plugins (LV2) | every plugin, built for generic x86-64 so they run on old CPUs too |
| `melon-cpu-affinity` | pins JACK and mod-host to the upper half of the CPU cores, the rest to the lower half |
| melon-data partition | `/data` (presets, NAM models, IRs, settings, benchmark, Wi-Fi, SSH keys), `/home` and Bluetooth pairings survive reboots; it grows to fill the stick at first boot |
| First-boot benchmark | measures every plugin on *this* computer → `/data/plugin_costs.json`, so the pedal refuses a chain that wouldn't fit |
| Melon GUI + kiosk | `cage` + Chromium full screen on http://127.0.0.1:8080 (`status/server.py`), talking to melon-pedald's remote API like the phone app; Melon branding, Fredoka and Barlow fonts |
| Wi-Fi | NetworkManager through melon-pedald (as in the phone app); polkit rule for the `netdev` group; networks saved in `/data/network` |
| SSH / SFTP | `openssh-server` + `openssh-sftp-server`; host keys made once per stick and kept in `/data/ssh` |
| USB import | a FAT32/exFAT stick with `put_NAM_here` / `put_IR_here` folders is copied to `/data/media` |

</details>

<details>
<summary><b>🏗️ Build it yourself</b></summary>

GitHub Actions builds the image on every push to `main` (`.github/workflows/build.yml`): first the
components (mod-host, Melon Plugins, the pedal software) in a Debian 13 container, then the live image with
live-build. Publishing a release attaches the `.img.xz`, the `.iso` and checksums. A manual run can pin
`melon_pedal` / `melon_plugins` to a branch, tag or commit. New work collects on the `next` branch and is
merged into `main` when it's time for a build.

Locally, on Debian 13 as root (a VM or a privileged container):

```bash
sudo apt install live-build debootstrap xorriso squashfs-tools mtools dosfstools e2fsprogs fdisk \
    grub-efi-amd64-bin grub-pc-bin syslinux syslinux-common isolinux
sudo ./build.sh                 # components + image  ->  out/
```

| Path | Contents |
|---|---|
| `build.sh` | the whole build: components, `lb config`, `lb build`, `.img` |
| `scripts/build-components.sh` | builds mod-host and the Melon Plugins, copies the pedal software and the GUI fonts → `components/out` |
| `scripts/stage-melon.sh` | puts the components into the image and adapts the pedal's systemd units |
| `scripts/make-image.sh` | ISO → `.img` with the `melon-data` persistence partition |
| `live/` | live-build config: package list, chroot hook, files of the image (`includes.chroot`), the GUI in `usr/local/lib/melon-studiofx/status` |
| `image/persistence.conf` | what persists on `melon-data` |
| `docs/` | concept, plans and the images of this page |

</details>

## 🍉 The Melon family

<table>
<tr>
<td align="center" width="33%"><a href="https://github.com/rmenes/melon_plugins"><b>Melon Plugins</b></a><br><sub>The effects: VST3 and LV2 for Windows, macOS and Linux</sub></td>
<td align="center" width="33%"><a href="https://github.com/rmenes/melon_pedal"><b>Melon Pedal</b></a><br><sub>The Raspberry Pi floor pedal with LCD, knobs, footswitch and phone app</sub></td>
<td align="center" width="33%"><b>Melon StudioFX</b><br><sub>The same rig on any laptop, from one USB stick</sub></td>
</tr>
</table>

<p align="center"><br><img src="docs/images/melon-icon-64.png" alt="Melon" width="40"><br><sub>Made with 🍉</sub></p>
