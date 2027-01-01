# Colorful

![Colorful](docs/screenshots/colorful.png)

Colorful (called OilSlickz until 2026-12-14) is a pitch-shifting regeneration effect for standalone Akai MPCs, in the style of the "rainbow machine" pedal
type. Play anything into it and a PRIMARY voice follows it, shifted anywhere from a 4th down to a major 3rd up. A
SECONDARY voice adds an octave below or above the primary. TRACKING sets how far the voices lag behind you, from tight to
smeared and ambient. MAGIC feeds both voices back into themselves and each other, so every repeat is shifted again and
the trails climb (pitch above noon) or fall (below noon), up to self-oscillation, noise and grit.

![Colorful, PEDAL page](docs/skin-preview/Colorful%20-%20PEDAL%20(clean).png)

The first screen is the pedal face: PITCH, PRIMARY, SECONDARY, TONE, TRACKING and MAGIC, with the ACTIVATE and MAGIC
footswitches, and an outboard panel of our own: the expression pedal, Glide, Pitch Step (free or semitones), what
SECONDARY adds (Octave, Fifth or Chorus), Sync (the lag in notes of the MPC tempo), Dry, Mix, Width and Level. The BENT
page holds six circuit bends, a word-length switch and the BEND toggle.

Not affiliated with or endorsed by the makers of the original hardware.

**Status:** 0.2.1 (2026-12-31) adds the butcher-block desk behind the pedal pages, skin only, tested
on the MPC Key 61. 0.2.0 (2026-12-14): renamed Colorful and a new 3D pedal skin, skin only; built and checked offline
(DSP tests pass, validator clean, host_sim PASS) and tried on an MPC Key 61 (firmware 3.10.1.12). First public release.

## Look

0.2.0: the pedal as a 3D object, after the real pink-box pedal: white scalloped knobs in printed rings, a white panel
with rainbow arcs (ours are an oil film, muted colours that drift round the arc), a script "Colorful", the Greasy.wtf
mark, two footswitches with their LEDs. A plum control deck beside it holds the Q-Link columns and their values; press
PEDAL again for OUTBOARD. The BENT page is a circuit board with an oil drop in the copper.

## Requirements

* An MPC with MPC OS 3.10.1 or later.
* On the MPC, set **Preferences > Enhancements (Beta) > Enable Enhancements** and **External Plugin Support**.

## Install

1. Copy the folder `GreasyCratez - VST - Colorful` into the folder `VST2 Plugins` at the root of an MPC drive.
2. Restart the MPC.
3. Add Colorful as an insert effect: **External VST Plugins > GreasyCratez > Colorful**.

To remove Colorful, delete the folder.

## MPC Sample (Knob FX)

| Knob | Without Shift | With Shift |
|------|---------------|------------|
| 1 | Pitch | Primary |
| 2 | Magic | Secondary |
| 3 | Mix | Tracking |

Program 0 (Init) is engaged with the MAGIC switch on, so all six knobs do something.

## Controls

| Control | What it does |
|---------|--------------|
| PITCH | The primary voice: a 4th down (-5 st) .. unison at noon .. a major 3rd up (+4 st). |
| PRIMARY | The primary's level: off .. unity at about 2 o'clock .. +6 dB. |
| SECONDARY | An octave of the primary: counter-clockwise below, clockwise above, nothing at noon. |
| TONE | Darkens the wet path; fully clockwise is the full signal. |
| TRACKING | The lag behind the dry: 350 ms (loose, ambient) .. 6 ms (tight), fully clockwise. |
| MAGIC | Regeneration (with the MAGIC switch on): repeats, then ambience and flanging, then self-oscillation. |
| ACTIVATE / MAGIC | The two footswitches, each with its LED. Off is a clean bypass. |
| Exp Pedal / Exp On | An expression pedal that overrides PITCH, heel a 4th down, toe a 3rd up. |
| Glide | How slowly the pitch slides to a new setting: 4 ms .. 3 s (seasick bends). |
| Pitch Step | Free sweep, or whole semitones. |
| Sec Voice | What SECONDARY adds: an Octave (the pedal), a Fifth, or a Chorus (a slightly detuned double). |
| Sync | Sets TRACKING's lag in notes of the MPC tempo (1/32 .. dotted 1/4), so MAGIC repeats land on the grid. |
| Dry, Mix, Width, Level | Ours: dry level, input to pedal mix, primary left / secondary right, output level. |

## BENT

Xtal (the wet clock pulled down: aliasing), Splice (hard grain splices), Address (stepped, stuttering reads), Runaway
(the loop past unity, even with MAGIC off), Drift (the pitch sags with the input and wanders), Backwards (some grains
play reversed), Word (Stock, 12-bit, 8-bit). Everything is inert while BEND is down.

## Building

Put this folder in `<sdk>/plugins/Colorful` of Akai's MPC Plugin SDK and run `python tools/build_all.py`.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## License

MIT, see LICENSE. Copyright (c) 2026 GreasyCratez.

## Changes

* **0.2.1** (2026-12-31): skin only; both pedal pages lie on a butcher-block desk. Tested on the MPC Key 61.
* **0.2.0** (2026-12-14): first public release. Renamed from OilSlickz to Colorful, with a new 3D pedal skin; the DSP,
  parameters and Q-Links are unchanged from the 0.1.0 test build.
* **0.1.0** (2026-12-14): first build as OilSlickz (internal test build, never released).
