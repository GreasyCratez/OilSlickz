// oil_params.h - Oil Slickz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The pedal type this follows has six pots and two flexi footswitches. The pots are kept as plain 0..127 knobs on the
// pedal's own travel: PITCH runs a 4th down to a major 3rd up with unison at noon, SECONDARY is bipolar with nothing at
// noon, TRACKING is tight fully clockwise.

#pragma once

namespace osp {

enum P
{
    // --- param 0: LEVEL (ours; the host nudges parameter 0 on every load: an output level is harmless) ------------
    kLevel,
    // --- the pedal face: the six knobs in panel order, then the two footswitches --------------------------------
    kPitch, kPrimary, kSecondary,              // top row: PITCH, PRIMARY, SECONDARY
    kTone, kTracking, kMagic,                  // bottom row: TONE, TRACKING, MAGIC
    kActivate, kMagicSw,                       // ACTIVATE footswitch, MAGIC footswitch (regeneration on)
    // --- outboard: the expression jack, then ours -----------------------------------------------------------------
    kExp, kExpOn,                              // EXP jack: the pedal's position; plugged in or not (overrides PITCH)
    kDry, kMix, kWidth,                        // ours: dry level, input / pedal mix, stereo spread of the two voices
    kStep, kSecVoice, kSync, kGlide,           // ours: pitch in free or semitone steps, what SECONDARY adds, lag synced
                                               // to the MPC tempo, how slowly the pitch slides to a new setting
    // --- BENT page: bends on the DSP board, all inert while Bend is down ------------------------------------------
    kBXtal, kBSplice, kBAddress, kBRunaway, kBDrift, kBBackwards, kBWord, kBend,
    kNumParams
};

}  // namespace osp
