# Melon StudioFX — concept and plan

**Idea (2026-12-02):** a live USB Linux system that boots straight into the Melon multi-FX, so that any
x86-64 laptop (old ones included) or a Steam Deck becomes a Melon rig with a class-compliant USB audio
interface and a USB or Bluetooth MIDI footswitch. The Melon Pedal (Raspberry Pi) stays the dedicated
hardware; StudioFX is the free way into Melon: "plug this stick and your interface into any laptop".

## Decisions

| Topic | Decision |
|---|---|
| Name | **Melon StudioFX** (repo `melon-studiofx`, images `melon-studiofx-<version>-amd64.img`) |
| Base | Debian 13 "trixie", PREEMPT_RT kernel (`linux-image-rt-amd64`), live-build |
| Build | GitHub Actions: components job (Debian 13 container) → image job (privileged container) |
| Repos | Own repo for the distro. The software stays in `melon_pedal` and `melon_plugins` and is pulled in at a pinned ref; the shared core (melon-pedald, GUI) may become its own repo once the web GUI exists |
| Persistence | `melon-data` ext4 partition after the hybrid ISO; `/data`, `/home`, `/var/lib/bluetooth` persist; grows to fill the stick at first boot |
| Audio | The pedal's `melon-audio` + JACK + mod-host + melon-pedald, unchanged |
| CPU | Audio services on the upper half of the cores, everything else on the lower half (generator, works on 2–16+ cores) |
| DSP limit | The cost table is per machine: the first boot runs `dsp_bench.py` and writes `/data/plugin_costs.json` |
| Old CPUs | Plugins built for generic x86-64 (no AVX2 requirement); faster code paths chosen at run time later |
| Footswitches | Livtra NexFoot (USB MIDI) as on the pedal; BLE MIDI (M-Vave Chocolate) via BlueZ next |
| Screen | v0.1: status page in a kiosk (cage + Chromium). Next: the touch web GUI below |

## Roadmap

1. **v0.1 — bootable base (this release).** Boots on laptops and the Steam Deck, picks the interface,
   runs the pedal services, persistence, first-boot benchmark, status page, NAM/IR import from a USB stick.
2. **v0.2 — web GUI, first screens.** Preset list, chain view with add/move/remove, block parameters,
   tuner; touch, mouse and keyboard. Talks to melon-pedald's remote API (127.0.0.1:5601).
3. **v0.3 — parallel paths.** One path per interface input, split / merge inside a path, outputs paired
   to stereo, DSP meter per path (engine: preset format v3 with a grid instead of a list).
   Mock-up: Edit / Stage / Audio I/O screens (Melon Deck touch GUI mock-up, 2026-12-02).
4. **BLE MIDI footswitch** (M-Vave Chocolate): pairing from the GUI, auto-reconnect, scene mapping.
5. **Hardware list:** laptops and interfaces tested, best buffer per machine.

## Steam Deck notes

- Boot the stick: hold Volume Down + Power, choose the USB device. SteamOS on the internal drive stays untouched.
- Interface, charger and footswitch through a USB-C hub with power passthrough.
- The 1280×800 touch screen is the target for the v0.2 GUI; the Deck's buttons and trackpads can act as encoders (evdev, hid-steam).

## Audio interfaces at hand

Focusrite Scarlett 2i4 Gen 2 (2 combo in, 4 out: 1–2 balanced TRS, 3–4 RCA, MIDI I/O), PreSonus iOne,
Audient Sono. The 2i4 gives two paths with four outputs. Candidates for four paths: MOTU M6, Audient EVO 8.
