// oil_programs.h - Oil Slickz parameter defaults and factory programs, and how a full set of parameter values becomes
// engine settings. Shared by the plugin (src/OilSlickz.cpp) and the tests, so the tests render the programs that ship.
//
// SPDX-License-Identifier: MIT

#pragma once

#include "oil_engine.h"
#include "oil_params.h"

#include <algorithm>
#include <cmath>
#include <vector>

namespace osp {

// Every parameter's default, on its plain scale (knobs 0..127; choices as their index; toggles 0 / 1).
inline float defaultValue(int i)
{
    switch (i)
    {
        case kLevel: return 100.0f;
        case kPitch: return 64.0f;       // noon: unison
        case kPrimary: return 89.0f;     // about 2 o'clock: unity
        case kSecondary: return 64.0f;   // noon: no secondary
        case kTone: return 100.0f;
        case kTracking: return 96.0f;    // fairly tight (about 16 ms)
        case kMagic: return 40.0f;       // a few repeats
        case kActivate: return 1.0f;
        case kMagicSw: return 1.0f;      // on, so the Knob FX MAGIC knob does something on program 0
        case kExp: return 64.0f;
        case kDry: return 100.0f;
        case kMix: return 127.0f;
        case kWidth: return 64.0f;
        case kGlide: return 24.0f;
        default: return 0.0f;
    }
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::vector<KV> kv; bool exempt = false; };   // exempt: self-oscillating by design

// Pitch 0 = a 4th down, 64 = unison, 127 = a major 3rd up. Secondary 0 = full below, 64 = off, 127 = full above.
// Sec Voice 0 Octave, 1 Fifth, 2 Chorus. Sync 0 Off, 1 1/32, 2 1/16T, 3 1/16, 4 1/8T, 5 1/16D, 6 1/8, 7 1/8D, 8 1/4,
// 9 1/4D. Program 0 is a working, engaged pedal that plays with the six Knob FX knobs.
inline const std::vector<ProgDef>& programs()
{
    static const std::vector<ProgDef> list = {
        { "Init", {} },
        { "Rising Spiral", { { kPitch, 127 }, { kMagic, 98 }, { kTracking, 70 }, { kTone, 92 }, { kPrimary, 80 } } },
        { "Falling Stairs", { { kPitch, 0 }, { kMagic, 98 }, { kTracking, 60 }, { kTone, 104 }, { kPrimary, 84 } } },
        { "Octave Shimmer", { { kSecondary, 127 }, { kPrimary, 66 }, { kMagic, 84 }, { kTone, 112 }, { kTracking, 50 },
                                 { kWidth, 110 } } },
        { "Sub Drop", { { kSecondary, 0 }, { kPrimary, 60 }, { kMagicSw, 0 }, { kTracking, 120 }, { kTone, 90 } } },
        { "Lo-Fi Seasick", { { kPitch, 70 }, { kGlide, 96 }, { kSecVoice, 2 }, { kSecondary, 96 }, { kTracking, 34 }, { kPrimary, 78 },
                                { kTone, 62 }, { kMagic, 66 } } },
        { "Boom Bap Chorus", { { kSecVoice, 2 }, { kSecondary, 98 }, { kTracking, 112 }, { kMagicSw, 0 }, { kPrimary, 74 },
                                  { kWidth, 100 } } },
        { "Fifth Harmony", { { kSecVoice, 1 }, { kSecondary, 112 }, { kMagic, 34 }, { kTracking, 104 }, { kPrimary, 70 } } },
        { "Ambient Wash", { { kTracking, 0 }, { kMagic, 92 }, { kTone, 72 }, { kWidth, 127 }, { kSecondary, 104 },
                               { kPrimary, 70 } } },
        { "Detune Doubler", { { kPitch, 66 }, { kSecVoice, 2 }, { kSecondary, 84 }, { kTracking, 116 }, { kMagicSw, 0 },
                                 { kWidth, 120 } } },
        { "Glitch Ladder", { { kPitch, 127 }, { kStep, 1 }, { kMagic, 100 }, { kSync, 3 }, { kTone, 96 } } },
        { "Vinyl Warble", { { kPitch, 60 }, { kGlide, 112 }, { kTone, 56 }, { kMagic, 44 }, { kSecVoice, 2 }, { kPrimary, 72 },
                               { kSecondary, 76 }, { kTracking, 80 } } },
        { "Trap Octaves", { { kSecondary, 0 }, { kPrimary, 40 }, { kTracking, 127 }, { kMagicSw, 0 } } },
        { "Tape Ghost", { { kPitch, 58 }, { kTracking, 24 }, { kTone, 50 }, { kMagic, 76 }, { kPrimary, 76 } } },
        { "Neon Choir", { { kPitch, 64 }, { kSecondary, 127 }, { kSecVoice, 1 }, { kMagic, 70 }, { kTracking, 40 },
                             { kWidth, 127 }, { kTone, 104 } } },
        { "Dub Siren Loop", { { kPitch, 96 }, { kMagic, 114 }, { kSync, 7 }, { kTone, 84 } }, true },
        { "Drone Machine", { { kSecondary, 30 }, { kMagic, 122 }, { kTracking, 20 }, { kTone, 70 } }, true },
        { "Noise Bloom", { { kPitch, 104 }, { kMagic, 127 }, { kTone, 80 } }, true },
        // BENT programs: the DSP board after a circuit bender got to it
        { "Bent: Crystal Ladder", { { kBend, 1 }, { kBXtal, 88 }, { kPitch, 127 }, { kMagic, 92 } } },
        { "Bent: Reverse Rain", { { kBend, 1 }, { kBBackwards, 104 }, { kMagic, 74 }, { kTracking, 22 }, { kWidth, 110 } } },
        { "Bent: Broken Address", { { kBend, 1 }, { kBAddress, 72 }, { kBSplice, 84 }, { kBWord, 2 }, { kMagic, 60 } } },
        { "Bent: Sagging Board", { { kBend, 1 }, { kBDrift, 110 }, { kBRunaway, 56 }, { kMagic, 64 } } },
    };
    return list;
}

inline std::vector<float> programValues(const ProgDef& p)
{
    std::vector<float> v((size_t)kNumParams);
    for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = defaultValue(i);
    for (const KV& kv : p.kv) v[(size_t)kv.p] = kv.v;
    return v;
}

// A full set of plain values -> engine settings. bpm <= 0 means no tempo (Sync falls back to TRACKING).
inline osk::Settings toSettings(const float* v, double bpm = 0.0)
{
    osk::Settings s;
    const bool semi = v[kStep] > 0.5f;
    s.pitchSt = osk::pitchSemis(v[kExpOn] > 0.5f ? v[kExp] : v[kPitch], semi);
    s.secVoice = std::clamp((int)std::lround(v[kSecVoice]), 0, 2);
    s.secAmt = osk::secAmount(v[kSecondary]);
    s.gp = osk::primaryGain(v[kPrimary]);
    s.toneHz = osk::toneHz(v[kTone]);
    const int sync = (int)std::lround(v[kSync]);
    s.lagSec = (sync > 0 && bpm > 20.0) ? (float)(osk::syncBeats(sync) * 60.0 / bpm) : osk::trackingLag(v[kTracking]);
    s.magicOn = v[kMagicSw] > 0.5f;
    s.magic = osk::magicGain(v[kMagic]);
    s.engaged = v[kActivate] > 0.5f;
    s.dry = osk::dryGain(v[kDry]);
    s.mix = osk::n127(v[kMix]);
    s.width = osk::n127(v[kWidth]);
    s.out = osk::outGain(v[kLevel]);
    s.glide = osk::glideSec(v[kGlide]);
    s.bend = v[kBend] > 0.5f;
    s.xtal = osk::n127(v[kBXtal]); s.splice = osk::n127(v[kBSplice]); s.address = osk::n127(v[kBAddress]);
    s.runaway = osk::n127(v[kBRunaway]); s.drift = osk::n127(v[kBDrift]); s.backwards = osk::n127(v[kBBackwards]);
    s.word = std::clamp((int)std::lround(v[kBWord]), 0, 2);
    return s;
}

}  // namespace osp
