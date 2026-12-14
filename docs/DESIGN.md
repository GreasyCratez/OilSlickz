# OilSlickz design notes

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
  feedback does not cross-feed the voices. OilSlickz follows the manuals instead on every one of those points.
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
