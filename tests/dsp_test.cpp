// DSP tests for src/oil_engine.h and the factory programs in src/oil_programs.h (no plugin framework).
// Build: python tools/run_tests.py (or tools/build_all.py). On Linux, tools/check_linux.sh runs it under ASan/UBSan.
//
// What it checks: bypass is the input bit for bit; Bend off is bit-identical whatever the bends say; PITCH shifts by the
// semitones it says across its whole travel (a 4th down .. a major 3rd up); SECONDARY adds the octave below or above
// (and a fifth); TRACKING sets the lag; TONE darkens the wet; MAGIC makes repeats whose pitch climbs above noon and falls
// below it, and does nothing with the MAGIC switch off; in-place buffers; 44.1 / 96 kHz; the defaults and every factory
// program level-matched against bypass, finite, under full scale and not silent; a 30 s fuzz; and a CPU figure.
#include "oil_engine.h"
#include "oil_params.h"
#include "oil_programs.h"

#include <chrono>
#include <cmath>
#ifndef M_PI  // not defined by every C library (e.g. zig/MinGW on Windows)
#define M_PI 3.14159265358979323846
#endif
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

using namespace osk;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static float FS = 48000.0f;
static const int B = 128;
using Sig = std::vector<float>;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    Sig L, R;
    explicit Run(const Settings& s, float fs = FS) { e->set(s); e->prepare(fs); }
    void feed(const Sig& in, const Settings& s, int blk = B)
    {
        const int n = (int)in.size();
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        for (int i = 0; i < n; i += blk)
        {
            const int m = std::min(blk, n - i);
            e->set(s);
            e->process(in.data() + i, in.data() + i, L.data() + i, R.data() + i, m);
        }
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite() const
    {
        for (size_t i = 0; i < L.size(); ++i) if (!std::isfinite(L[i]) || !std::isfinite(R[i])) return false;
        return true;
    }
};

static float rms(const Sig& x, int from, int to)
{
    double s = 0;
    from = std::max(0, from); to = std::min((int)x.size(), to);
    for (int i = from; i < to; ++i) s += (double)x[(size_t)i] * x[(size_t)i];
    return (float)std::sqrt(s / std::max(1, to - from));
}
static float db(float a) { return 20.0f * std::log10(std::max(a, 1e-9f)); }
static int sec(float s) { return (int)(s * FS); }

static Sig sine(float hz, float dur, float amp = 0.5f)
{
    Sig x((size_t)sec(dur));
    for (size_t i = 0; i < x.size(); ++i) x[i] = amp * std::sin(2.0f * kPi * hz * (float)i / FS);
    return x;
}

// The strongest frequency between lo and hi (Hz) in x[from..to), by a fine Goertzel scan (0.25 Hz steps near the top).
static float peakHz(const Sig& x, int from, int to, float lo, float hi)
{
    auto power = [&](float f) {
        const double w = 2.0 * M_PI * f / FS, c = 2.0 * std::cos(w);
        double s1 = 0, s2 = 0;
        for (int i = from; i < to; ++i)
        {
            const double hann = 0.5 - 0.5 * std::cos(2.0 * M_PI * (i - from) / (to - from));
            const double s0 = x[(size_t)i] * hann + c * s1 - s2; s2 = s1; s1 = s0;
        }
        return s1 * s1 + s2 * s2 - c * s1 * s2;
    };
    float best = lo; double bp = -1;
    for (float f = lo; f <= hi; f += 2.0f) { const double p = power(f); if (p > bp) { bp = p; best = f; } }
    const float c0 = best;
    for (float f = c0 - 2.0f; f <= c0 + 2.0f; f += 0.1f) { const double p = power(f); if (p > bp) { bp = p; best = f; } }
    return best;
}

// A beat-like test signal: kick-ish thumps, snare-ish noise bursts and a held chord, peaking near -6 dBFS.
static Sig beat(float dur, uint32_t seed = 7)
{
    Sig x((size_t)sec(dur), 0.0f);
    Rng g(seed);
    const int step = sec(0.25f);
    for (int k = 0; k * step < (int)x.size(); ++k)
    {
        const int at = k * step;
        for (int i = 0; i < sec(0.2f) && at + i < (int)x.size(); ++i)
        {
            const float t = (float)i / FS;
            if (k % 4 == 0) x[(size_t)(at + i)] += 0.35f * std::sin(2.0f * kPi * (50.0f + 80.0f * std::exp(-t * 30.0f)) * t) * std::exp(-t * 14.0f);
            if (k % 4 == 2) x[(size_t)(at + i)] += 0.22f * g.bi() * std::exp(-t * 25.0f);
            if (k % 2 == 1) x[(size_t)(at + i)] += 0.08f * g.bi() * std::exp(-t * 80.0f);
        }
    }
    const float notes[] = { 220.0f, 261.63f, 329.63f };
    for (size_t i = 0; i < x.size(); ++i)
        for (float f : notes) x[i] += 0.06f * std::sin(2.0f * kPi * f * (float)i / FS);
    return x;
}

static Settings wetOnly()
{
    Settings s;
    s.dry = 0.0f; s.gp = 1.0f; s.secAmt = 0.0f; s.magicOn = false; s.toneHz = 20000.0f; s.width = 0.0f; s.lagSec = 0.03f;
    return s;
}

static float pitchOut(float st, float hz = 220.0f)
{
    Settings s = wetOnly(); s.pitchSt = st;
    Run r(s); const Sig x = sine(hz, 1.5f); r.feed(x, s);
    return peakHz(r.L, sec(0.4f), sec(1.5f), hz * 0.5f, hz * 1.5f);
}

int main()
{
    // ---- bypass is exact ----
    {
        Settings s; s.engaged = false;
        Run r(s); const Sig x = beat(1.0f); r.feed(x, s);
        bool same = true;
        for (size_t i = 0; i < x.size(); ++i) if (r.L[i] != x[i] || r.R[i] != x[i]) { same = false; break; }
        CHECK(same, "bypass is not the input bit for bit");
    }
    // ---- Bend off is bit-identical whatever the bends say ----
    {
        const std::vector<float> v0 = osp::programValues(osp::programs()[1]);
        std::vector<float> v1 = v0;
        v1[osp::kBXtal] = 100; v1[osp::kBSplice] = 90; v1[osp::kBAddress] = 70; v1[osp::kBRunaway] = 127;
        v1[osp::kBDrift] = 127; v1[osp::kBBackwards] = 127; v1[osp::kBWord] = 2;
        const Settings a = osp::toSettings(v0.data()), b = osp::toSettings(v1.data());
        Run ra(a), rb(b); const Sig x = beat(3.0f); ra.feed(x, a); rb.feed(x, b);
        bool same = true;
        for (size_t i = 0; i < x.size(); ++i) if (ra.L[i] != rb.L[i] || ra.R[i] != rb.R[i]) { same = false; break; }
        CHECK(same, "Bend off is not bit-identical");
    }
    // ---- PITCH: the knob's travel and the shift it makes ----
    CHECK(std::fabs(pitchSemis(0, false) + 5.0f) < 1e-4f && std::fabs(pitchSemis(64, false)) < 1e-4f
          && std::fabs(pitchSemis(127, false) - 4.0f) < 1e-4f, "PITCH travel is not a 4th down .. unison .. a 3rd up");
    for (float st : { -5.0f, -2.0f, -0.5f, 0.0f, 1.0f, 4.0f })
    {
        const float want = 220.0f * std::exp2(st / 12.0f), got = pitchOut(st);
        const float cents = 1200.0f * std::log2(got / want);
        std::printf("pitch %+.1f st: %.2f Hz (want %.2f, %+.1f cents)\n", st, got, want, cents);
        CHECK(std::fabs(cents) < 8.0f, "PITCH %+.1f st is %+.1f cents off", st, cents);
    }
    // ---- SECONDARY: an octave below / above the primary, a fifth, and nothing at noon ----
    {
        CHECK(secAmount(64) == 0.0f && secAmount(63) == 0.0f && secAmount(65) == 0.0f, "SECONDARY is not off at noon");
        CHECK(secAmount(0) == -1.0f && std::fabs(secAmount(127) - 1.0f) < 1e-6f, "SECONDARY travel wrong");
        struct C { int voice; float amt; float ratio; const char* what; };
        for (const C c : { C{ kSecOctave, 1.0f, 2.0f, "octave up" }, C{ kSecOctave, -1.0f, 0.5f, "octave down" },
                           C{ kSecFifth, 1.0f, 1.4983f, "fifth up" } })
        {
            Settings s = wetOnly(); s.gp = 0.0f; s.secVoice = c.voice; s.secAmt = c.amt; s.pitchSt = 2.0f;
            Run r(s); const Sig x = sine(220.0f, 1.5f); r.feed(x, s);
            const float want = 220.0f * std::exp2(2.0f / 12.0f) * c.ratio;
            const float got = peakHz(r.L, sec(0.4f), sec(1.5f), want * 0.7f, want * 1.3f);
            const float cents = 1200.0f * std::log2(got / want);
            std::printf("secondary %s of +2 st: %.2f Hz (want %.2f, %+.1f cents)\n", c.what, got, want, cents);
            CHECK(std::fabs(cents) < 10.0f, "SECONDARY %s is %+.1f cents off", c.what, cents);
            CHECK(rms(r.L, sec(0.4f), sec(1.5f)) > 0.1f, "SECONDARY %s is too quiet", c.what);
        }
    }
    // ---- TRACKING: the lag behind the dry (a click; unison, so the lag is the delay) ----
    for (float knob : { 0.0f, 64.0f, 127.0f })
    {
        Settings s = wetOnly(); s.lagSec = trackingLag(knob);
        Run r(s); Sig x((size_t)sec(1.0f), 0.0f); x[(size_t)sec(0.1f)] = 1.0f; r.feed(x, s);
        int at = 0; float best = 0;
        for (size_t i = 0; i < x.size(); ++i) if (std::fabs(r.L[i]) > best) { best = std::fabs(r.L[i]); at = (int)i; }
        const float lagMs = 1000.0f * (float)(at - sec(0.1f)) / FS, want = 1000.0f * s.lagSec;
        std::printf("tracking %3.0f: lag %.1f ms (set %.1f ms)\n", knob, lagMs, want);
        CHECK(std::fabs(lagMs - want) < 1.0f + 0.03f * want, "TRACKING %.0f lags %.1f ms, not %.1f", knob, lagMs, want);
    }
    CHECK(trackingLag(127) < trackingLag(0), "TRACKING is not tight clockwise");
    // ---- TONE: the wet darkens counter-clockwise ----
    {
        Settings s = wetOnly(); const Sig x = sine(6000.0f, 1.0f);
        s.toneHz = toneHz(127); Run a(s); a.feed(x, s);
        s.toneHz = toneHz(20); Run b(s); b.feed(x, s);
        const float full = rms(a.L, sec(0.3f), sec(1.0f)), dark = rms(b.L, sec(0.3f), sec(1.0f));
        std::printf("tone at 6 kHz: full %.1f dB, knob 20 %.1f dB\n", db(full), db(dark));
        CHECK(dark < 0.2f * full && full > 0.15f, "TONE does not darken the wet");
    }
    // ---- MAGIC: repeats climb above noon, fall below, nothing with the switch off ----
    {
        for (float st : { 4.0f, -5.0f })
        {
            Settings s = wetOnly(); s.pitchSt = st; s.magicOn = true; s.magic = magicGain(90); s.lagSec = 0.12f;
            Run r(s); Sig x((size_t)sec(2.0f), 0.0f);
            for (int i = 0; i < sec(0.08f); ++i) x[(size_t)i] = 0.5f * std::sin(2.0f * kPi * 440.0f * (float)i / FS) * std::sin(kPi * (float)i / sec(0.08f));
            r.feed(x, s);
            // the first and the third repeat
            const float lag = s.lagSec;
            auto rep = [&](int k) { const int a0 = sec(lag * (float)k), a1 = sec(lag * (float)k + 0.08f);
                                    return peakHz(r.L, a0, a1, 150.0f, 1200.0f); };
            const float f1 = rep(1), f3 = rep(3);
            std::printf("magic, pitch %+.0f st: repeat 1 %.0f Hz, repeat 3 %.0f Hz\n", st, f1, f3);
            CHECK(st > 0 ? f3 > f1 * 1.3f : f3 < f1 * 0.75f, "MAGIC trails do not %s", st > 0 ? "climb" : "fall");
        }
        Settings s = wetOnly(); s.magicOn = false; s.magic = 1.1f; s.lagSec = 0.1f;
        Run r(s); Sig x((size_t)sec(1.0f), 0.0f); x[100] = 1.0f; r.feed(x, s);
        CHECK(rms(r.L, sec(0.15f), sec(1.0f)) < 1e-6f, "MAGIC regenerates with its switch off");
    }
    // ---- in-place buffers, odd blocks, other rates ----
    for (float fs : { 44100.0f, 96000.0f })
    {
        const float save = FS; FS = fs;
        const std::vector<float> v = osp::programValues(osp::programs()[3]);
        const Settings s = osp::toSettings(v.data());
        Run r(s, fs); const Sig x = beat(2.0f); r.feed(x, s, 333);
        CHECK(r.finite() && r.peak() < 1.0f && rms(r.L, 0, (int)x.size()) > 1e-3f, "rate %.0f Hz misbehaves", fs);
        std::unique_ptr<Engine> e(new Engine()); e->set(s); e->prepare(fs);
        Sig a = x, b = x; e->process(a.data(), b.data(), a.data(), b.data(), (int)a.size());
        float diff = 0; for (size_t i = 0; i < x.size(); ++i) diff = std::max(diff, std::fabs(a[i] - r.L[i]));
        CHECK(diff < 1e-5f, "in-place differs at %.0f Hz (%g)", fs, diff);
        FS = save;
    }
    // ---- level: defaults and every program against bypass ----
    {
        const Sig x = beat(8.0f);
        const float inRms = rms(x, 0, (int)x.size());
        for (const osp::ProgDef& p : osp::programs())
        {
            const std::vector<float> v = osp::programValues(p);
            const Settings s = osp::toSettings(v.data(), 120.0);
            Run r(s); r.feed(x, s);
            const float outRms = std::sqrt(0.5f * (std::pow(rms(r.L, sec(1), (int)x.size()), 2.0f) + std::pow(rms(r.R, sec(1), (int)x.size()), 2.0f)));
            const float d = db(outRms) - db(rms(x, sec(1), (int)x.size()));
            const bool init = std::string(p.name) == "Init";
            std::printf("  %-22s %+5.1f dB  peak %.2f%s\n", p.name, d, r.peak(), p.exempt ? "  (self-oscillating, exempt)" : "");
            CHECK(r.finite(), "%s is not finite", p.name);
            CHECK(r.peak() < 1.0f, "%s reaches full scale (%.2f)", p.name, r.peak());
            CHECK(outRms > 0.1f * inRms, "%s is close to silent", p.name);
            if (!p.exempt)
            {
                if (init) CHECK(d > -2.0f && d < 2.5f, "defaults %+.1f dB from bypass", d);
                CHECK(d > -5.0f && d < 4.0f, "%s %+.1f dB from bypass", p.name, d);
                CHECK(r.peak() <= 0.9f, "%s peaks at %.2f", p.name, r.peak());
            }
        }
    }
    // ---- fuzz: 30 s of random settings and signals, block sizes 32..512 ----
    {
        Rng g(99); Settings s; Run r(s);
        Sig in(512), L(512), R(512);
        float worst = 0; bool fin = true;
        for (int t = 0; t < sec(30.0f); t += 512)
        {
            if ((t / 512) % 40 == 0)
            {
                std::vector<float> v((size_t)osp::kNumParams);
                for (int i = 0; i < osp::kNumParams; ++i) v[(size_t)i] = g.uni() * 127.0f;
                for (int i : { osp::kActivate, osp::kMagicSw, osp::kExpOn, osp::kStep, osp::kBend }) v[(size_t)i] = g.uni() < 0.5f ? 0 : 1;
                v[osp::kSecVoice] = (float)(g.next() % 3); v[osp::kBWord] = (float)(g.next() % 3); v[osp::kSync] = (float)(g.next() % 10);
                v[osp::kLevel] = std::min(v[osp::kLevel], 100.0f);
                s = osp::toSettings(v.data(), 60.0 + g.uni() * 120.0);
            }
            const int m = 32 + (int)(g.next() % 481);
            for (int i = 0; i < m; ++i) in[(size_t)i] = (g.uni() < 0.001f ? 1.0f : 0.5f) * g.bi() * (((t / 4800) % 3) ? 1.0f : 0.0f);
            r.e->set(s); r.e->process(in.data(), in.data(), L.data(), R.data(), m);
            for (int i = 0; i < m; ++i) { if (!std::isfinite(L[(size_t)i]) || !std::isfinite(R[(size_t)i])) fin = false;
                                          worst = std::max(worst, std::max(std::fabs(L[(size_t)i]), std::fabs(R[(size_t)i]))); }
        }
        std::printf("fuzz 30 s: worst peak %.2f\n", worst);
        CHECK(fin, "fuzz produced a non-finite sample");
        CHECK(worst < 8.0f, "fuzz output ran away (%.1f)", worst);
    }
    // ---- CPU: the heaviest everyday program (both voices, regeneration) ----
    {
        std::vector<float> v = osp::programValues(osp::programs()[3]);
        const Settings s = osp::toSettings(v.data());
        Run r(s); const Sig x = beat(10.0f);
        const auto t0 = std::chrono::steady_clock::now();
        r.feed(x, s);
        const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("CPU: 10 s of stereo audio in %.1f ms (%.2f %% of real time on this PC)\n", secs * 1000.0, secs * 10.0);
    }
    std::printf(fails ? "\n%d FAILED\n" : "\nall passed\n", fails);
    return fails ? 1 : 0;
}
