// OilSlickz.cpp - Oil Slickz: a pitch-shifting regeneration effect for standalone MPCs, after the "rainbow machine" pedal
// type: a PRIMARY voice from a 4th down to a major 3rd up, a SECONDARY octave above or below it, TRACKING lag, TONE and
// MAGIC regeneration that feeds both voices back into themselves and each other, every control on the pedal's own
// travel, plus our own output level, dry, mix, width, semitone steps, a choice of what SECONDARY adds, tempo-synced
// lag, glide, and a BENT page of bends.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/oil_engine.h, the parameters in src/oil_params.h, the defaults and programs in
// src/oil_programs.h (all shared with the tests). This file only feeds the engine.
//
// Threads: Oil Slickz never calls the host (bar the preset report after a program pick, gc_preset_report.h), never
// writes its own parameters and starts no threads. LEDs are drawn by the skin straight from the footswitch parameters.
// prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag and the
// engine is reset at the start of the next block, on the audio thread. The engine allocates once, in its constructor.
//
// MIDI: the pedal has none, and the MPC gives effects no MIDI, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "oil_engine.h"
#include "oil_params.h"
#include "oil_programs.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace osp;

class OilSlickz : public mpc::Plugin
{
public:
    OilSlickz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, defaultValue(idx), "", 0)); };
        auto choice = [&](const char* id, const char* name, std::vector<std::string> c, int idx) { addParam(choiceParam(id, name, std::move(c), (int)defaultValue(idx))); };
        auto toggle = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, defaultValue(idx) > 0.5f)); };
        knob("level", "Level", kLevel);               // ours: output level, square law, 100 = unity
        // the pedal face
        knob("pitch", "Pitch", kPitch);               // a 4th down .. unison at noon .. a major 3rd up
        knob("primary", "Primary", kPrimary);         // the shifted voice: off .. unity at 2 o'clock .. +6 dB
        knob("secondary", "Secondary", kSecondary);   // an octave of the primary: CCW below, CW above, none at noon
        knob("tone", "Tone", kTone);                  // the wet path: dark .. full signal
        knob("tracking", "Tracking", kTracking);      // the lag behind the dry: loose and ambient .. tight
        knob("magic", "Magic", kMagic);               // regeneration: repeats .. ambience .. self-oscillation
        toggle("activate", "Activate", kActivate);    // ACTIVATE footswitch
        toggle("magicsw", "Magic On", kMagicSw);      // MAGIC footswitch: regeneration on
        // outboard
        knob("exp", "Exp Pedal", kExp);               // the EXP jack: heel = a 4th down, toe = a major 3rd up
        toggle("expon", "Exp On", kExpOn);            // the expression pedal plugged in: it overrides PITCH
        knob("dry", "Dry", kDry);                     // ours: dry level, unity at 100
        knob("mix", "Mix", kMix);                     // ours: 0 = the input, 127 = the pedal
        knob("width", "Width", kWidth);               // ours: primary left, secondary right
        choice("step", "Pitch Step", { "Free", "Semi" }, kStep);
        choice("secvoice", "Sec Voice", { "Octave", "Fifth", "Chorus" }, kSecVoice);
        choice("sync", "Sync", { "Off", "1/32", "1/16T", "1/16", "1/8T", "1/16D", "1/8", "1/8D", "1/4", "1/4D" }, kSync);
        knob("glide", "Glide", kGlide);               // ours: how slowly the pitch slides to a new setting
        // BENT page: bends on the DSP board. Plugin-only; all inert while Bend is down (the stock pedal, bit for bit).
        knob("b_xtal", "Xtal", kBXtal);               // the wet path's clock pulled down: it aliases
        knob("b_splice", "Splice", kBSplice);         // the grain crossfade cut: hard splices
        knob("b_address", "Address", kBAddress);      // the read address's low bits stuck: stepped, stuttering reads
        knob("b_runaway", "Runaway", kBRunaway);      // the regeneration loop past unity, even with MAGIC off
        knob("b_drift", "Drift", kBDrift);            // the pitch sags with the input and wanders on its own
        knob("b_backwards", "Backwards", kBBackwards); // some grains read backwards
        choice("b_word", "Word", { "Stock", "12-bit", "8-bit" }, kBWord);
        addParam(boolParam("b_bend", "Bend", false)); // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("OilSlickz: parameter count mismatch");
        for (int i = 0; i < numParams() && i < kNumParams; ++i)
            if (param(i).def != defaultValue(i)) mpc::log("OilSlickz: parameter default mismatch");

        for (const ProgDef& p : programs()) addProgram(p.name, programValues(p));
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        const int n = ctx.numFrames;
        if (ctx.numInputs < 1 || ctx.numOutputs < 1 || !ctx.inputs || !ctx.outputs) return;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (!inL || !outL || n <= 0) return;
        if (!inR) inR = inL;
        if (!outR) outR = outL;

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = get(i);
        const double bpm = ctx.transport.tempoValid ? ctx.transport.bpm : 0.0;
        engine_.set(toSettings(v, bpm));
        if (outR == outL)
        {
            // mono output: process into a scratch right channel so the in-place contract holds for both
            for (int done = 0; done < n;)
            {
                const int blk = std::min(kChunk, n - done);
                engine_.process(inL + done, inR + done, outL + done, scratch_, blk);
                done += blk;
            }
            return;
        }
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto db = [&](float g) {
            if (g <= 1e-6f) return std::string("Off");
            std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
            return std::string(buf);
        };
        auto semis = [&](float st) {
            if (std::fabs(st) < 0.005f) return std::string("Unison");
            std::snprintf(buf, sizeof buf, "%+.2f st", (double)st);
            return std::string(buf);
        };
        switch (index)
        {
            case kLevel: out = db(osk::outGain(v)); return true;
            case kDry: out = db(osk::dryGain(v)); return true;
            case kPrimary: out = db(osk::primaryGain(v)); return true;
            case kPitch: case kExp: out = semis(osk::pitchSemis(v, getInt(kStep) == 1)); return true;
            case kSecondary:
            {
                const float a = osk::secAmount(v);
                if (a == 0.0f) { out = "Off"; return true; }
                const int mode = getInt(kSecVoice);
                const char* what = mode == 1 ? "5th" : mode == 2 ? "Chorus" : "Oct";
                std::snprintf(buf, sizeof buf, "%s %s %d %%", what, a < 0 ? "Dn" : "Up", (int)std::lround(std::fabs(a) * 100.0f));
                out = buf; return true;
            }
            case kTone:
            {
                const float hz = osk::toneHz(v);
                if (iv >= 127) { out = "Full"; return true; }
                if (hz >= 1000.0f) std::snprintf(buf, sizeof buf, "%.1f kHz", (double)hz / 1000.0);
                else std::snprintf(buf, sizeof buf, "%d Hz", (int)std::lround(hz));
                out = buf; return true;
            }
            case kTracking:
            {
                if (getInt(kSync) > 0) { out = "Synced"; return true; }
                std::snprintf(buf, sizeof buf, "%d ms", (int)std::lround(osk::trackingLag(v) * 1000.0f));
                out = buf; return true;
            }
            case kMagic:
            {
                const float g = osk::magicGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, g >= 1.0f ? "%d %% (runs)" : "%d %%", (int)std::lround(g * 100.0f));
                out = buf; return true;
            }
            case kGlide:
            {
                const float s = osk::glideSec(v);
                if (s < 1.0f) std::snprintf(buf, sizeof buf, "%d ms", (int)std::lround(s * 1000.0f));
                else std::snprintf(buf, sizeof buf, "%.1f s", (double)s);
                out = buf; return true;
            }
            case kMix:
                if (iv >= 127) out = "Pedal";
                else if (iv <= 0) out = "Input";
                else out = pct(v);
                return true;
            case kWidth: out = pct(v); return true;
            case kBXtal: case kBSplice: case kBAddress: case kBRunaway: case kBDrift: case kBBackwards:
                out = iv <= 0 ? "Off" : pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static constexpr int kChunk = 256;

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "OilSlickz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('O', 'l', 's', 'k');   // == "uid" in plugin.json
        i.version = 1000;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 8 * 48000;   // MAGIC trails can ring for several seconds
        return i;
    }

    osk::Engine engine_;
    double fs_ = 48000.0;
    float scratch_[kChunk] = {};
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(OilSlickz)
