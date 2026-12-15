# Colorful design notes (was OilSlickz until 2026-12-14)

## What it follows

The "rainbow machine" pedal type: a polyphonic pitch shifter with regeneration. Sources, all read 2026-12-14:

* The maker's own manuals (first and second versions). They give every control's travel: PITCH a 4th down to a 3rd
  up with unison / chorus at noon (an expression pedal overrides it); PRIMARY at unity around 2 o'clock; SECONDARY an
  octave of the primary, counter-clockwise below and clockwise above, "not present at all" at noon (the second manual;
  the first describes a chorus voice at noon); TRACKING tight fully clockwise, more lag and ambience lower down; TONE
  full clockwise; MAGIC regeneration that feeds the primary and secondary into themselves and each other, from repeats
  through ambience, flanging and self-oscillation to noise and distortion, and only with the MAGIC switch on. Above
  noon the trails rise; below noon they fall. The footswitches latch on a tap and are momentary on a hold.
* Reviews: Premier Guitar (2012-08-10) and MusicRadar / Total Guitar (2015-11-08), which describe MAGIC ramping the
  pitch up or down.
* Tone3000 can't capture pitch shifters (its captures are static), so there is no capture to compare against. The
  manuals are the only source, and everything below marked "our reading" is not stated in them.

## Overlap

* The Z-Series FX (OpenMPC) "Prismatic" model has the same six knob names. It is mono, its PITCH runs ±12 st, it uses
  TRACKING as a modulation speed, its SECOND is a vibrato voice rather than an octave, its dry sits at 0.6, and its
  feedback does not cross-feed the voices. Colorful follows the manuals instead on every one of those points.
* GreasyCratez's own TireFirez (delay-line shifter with feedback), Bathhouse (stepped pitch-shift delay) and
  RainDropletz (pitch-shifted delay) are neighbours; none has the octave secondary or the climbing cross-fed trails.

## DSP (src/oil_engine.h)

* One mono input line (2.7 s at 192 kHz), read by two voices, each a two-tap delay-line shifter: two taps half a grain
  apart sweep their delay at (1 - ratio) samples per sample under sin^2 / cos^2 windows that sum to one, so unison is a
  plain delay.
* Splice alignment (ours): when a tap starts a grain, its delay is nudged (up to 6 ms) to line up with what the other
  tap is reading, by a dot product over the last 2 ms. Held notes then come out at the right pitch without the classic
  grain-rate warble (measured within 4 cents across the travel; without it, small shifts measured up to 200 cents off
  on a sine).
* TRACKING (our reading): the lag behind the dry, 350 ms .. 6 ms, and the grain grows with it (1.2 x the lag, 12..80 ms).
* MAGIC writes the voices back into the same line through a 7 kHz low-pass, a 90 Hz high-pass and a soft clip, so both
  voices read everything fed back: the cross-feed the manual describes. Loop gain 0 .. 1.15 (above 1 it runs on its own).
* TONE: two one-pole low-passes, 600 Hz .. 20 kHz, on the wet. The dry stays at unity like the pedal; the pedal output
  is trimmed by 1/sqrt(1 + 0.55 (primary^2 + secondary^2)) so the defaults sit near bypass level.
* Ours: Width pans the primary left and the secondary right; Sync sets the lag from the MPC tempo; Glide; Pitch Step;
  Sec Voice Fifth and Chorus.
* BENT: Xtal (sample-and-hold), Splice (hard window), Address (read delay quantised to 2..4096 samples), Runaway (+0.5
  loop gain, even with MAGIC off), Drift (pitch sags up to 1.5 st with the input level and wanders 0.5 st), Backwards
  (each new grain reads backwards with that probability), Word (12 or 8 bits). Inert and bit-identical while BEND is down.

## Measured (tests/dsp_test.cpp)

Pitch within 4 cents from -5 to +4 st; secondary octave / fifth within 1 cent; tracking lag exact at 6, 45 and 350 ms;
MAGIC repeats climb 557 -> 883 Hz at +4 st and fall 331 -> 185 Hz at -5 st; defaults +1.5 dB from bypass; every
non-oscillating program between +0.1 and +2.7 dB and under 0.83 peak; 30 s fuzz finite; about 0.4 % of real time on a
desktop CPU (the MPC will be several times that).

## Rename and reskin 2026-12-14 (0.2.0): Colorful, the real pedal in 3D

Asked for by the user on 2026-12-14: "Following the steps you took with Junkz and Howlz can you redo the UI on
OilSlickz?" and, mid-way, "can we rename this to Colorful?". The name is the user's own, so it counts as confirmed.
Route: handbook `references/pedal-3d-process.md`. Skin and name only: no DSP, parameter or Q-Link change
(`skins/Q-Links.json` is byte-identical to 0.1.0, checked with `cmp`). The uid `Olsk` and every parameter id stay
(rename rule); the slug is now `colorful`, the folder `plugins/Colorful/`. The GitHub repo is still
`GreasyCratez/OilSlickz` (not renamed; GitHub redirects after a rename).

Reference: the maker's straight-down product photo, viewed in a browser and kept as screenshots in
`briefs/Colorful-ref/` (never shipped).

| Part | Real pedal | Ours |
|---|---|---|
| Box | pink enamel, white top panel | the same, a 3D box rendered in Blender |
| Knobs | white scalloped knobs in printed pink rings, two rows of three | the same; the pointer is a live film strip |
| Arcs | pink-on-white rainbow arcs behind the lower knobs | **our spin: an oil film**, muted interference colours drifting round the arcs |
| Wordmark | white script | white script spelling "Colorful", drawn stroke by stroke (`face_paint.py` glyphs; no font matched) |
| Maker's name | printed under the script | the Greasy.wtf mark |
| Footswitches | two chrome nuts, black caps | the same; LEDs above them light with ACTIVATE and MAGIC |

Files: `tools/face_geom.py` (positions), `tools/face_paint.py` (the flat print, `chassis/face.png`),
`tools/render_pedal.py` (Blender: `blender -b -P tools/render_pedal.py`, writes `chassis/pedal.png` and
`chassis/anchors.json`), `tools/make_skin.py` (live parts, control deck, Q-Links, previews). `build_all.py` never calls
Blender. Screen: the pedal on the left, a plum control deck on the right holding the unchanged Q-Link columns (PEDAL:
Pitch / Tone / Activate, Primary / Tracking, Secondary / Magic / Magic On; second press of PEDAL, OUTBOARD: the EXP
jack, Glide and Pitch Step, Sync and Sec Voice, Dry / Mix / Width / Level). BENT untouched except its title.

Still different: the real script is thin, ours thicker; the real arcs run lower behind the lettering. Built
2026-12-14: build_all clean (validator 0 errors, 1 old warning for the Knob FX label "Secondary"; host_sim 20 PASS),
desktop snap OK. Not seen on an MPC screen yet. The Key 61 still has the 0.1.0 test build under the old name OilSlickz
(same uid); remove it before installing Colorful.
