// oil_engine.h - Oil Slickz DSP: a pitch-shifting regeneration effect in the style of the "rainbow machine" pedal type.
//
// SPDX-License-Identifier: MIT
//
// What the pedal type does (from the maker's own manuals; see docs/DESIGN.md for the sources and what is our reading):
//   * PRIMARY is a pitch-shifted copy of the input, set by PITCH from a 4th down to a major 3rd up, unison at noon.
//   * SECONDARY adds an octave of the primary: counter-clockwise an octave down, clockwise an octave up, none at noon.
//   * TRACKING sets how far the shifted voices lag the dry signal: clockwise is tight, lower settings smear into ambience.
//   * TONE darkens the wet path; clockwise is the full signal.
//   * MAGIC is regeneration: the primary and secondary are fed back into the shifter, into themselves and each other, so
//     each pass is shifted again and the trails climb (pitch above noon) or fall (below noon). Low settings give a few
//     repeats; higher ones ambience, flanging, then self-oscillation, noise and distortion. Only with MAGIC switched on.
//   * The dry signal passes at unity.
//
// How we do it: one input line (2.7 s at up to 192 kHz) read by two voices. Each voice is a classic two-tap delay-line
// shifter: two read taps half a grain apart, each sweeping its delay at (1 - ratio) samples per sample and faded by a
// sin^2 window, so the two windows always sum to one (unison is a plain, transparent delay). The grain length grows with
// the TRACKING lag (our reading of the manual's "more lag and ambience"). MAGIC writes the filtered, soft-clipped voices
// back into the same line, which is what makes the regeneration cross-feed: both voices read everything that is fed
// back. Everything is mono in the wet path (the pedal is mono); Width pans the two voices apart, and the dry stays
// stereo.
//
// Realtime: no allocation after construction, no locks, no I/O. Coefficients are worked out every 32 samples.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace osk {

constexpr float kPi = 3.14159265358979f;

struct Rng
{
    uint32_t s;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }   // 0..1
    float bi() { return uni() * 2.0f - 1.0f; }                             // -1..1
};

// ----- the knob scales (shared with the plugin's value text and the tests) -------------------------------------------
inline float n127(float v) { return std::clamp(v, 0.0f, 127.0f) / 127.0f; }
// PITCH: a 4th down (-5) .. unison at noon (64) .. a major 3rd up (+4). Semi = whole semitones.
inline float pitchSemis(float v, bool semi)
{
    v = std::clamp(v, 0.0f, 127.0f);
    float st = v < 64.0f ? -5.0f * (64.0f - v) / 64.0f : 4.0f * (v - 64.0f) / 63.0f;
    return semi ? std::round(st) : st;
}
inline float primaryGain(float v) { const float x = std::clamp(v, 0.0f, 127.0f) / 89.0f; return x * x; }   // unity at 2 o'clock
// SECONDARY: -1 (full, below) .. 0 at noon .. +1 (full, above); a small dead band so noon is truly off
inline float secAmount(float v)
{
    v = std::clamp(v, 0.0f, 127.0f);
    if (std::fabs(v - 64.0f) <= 1.0f) return 0.0f;
    return v < 64.0f ? -(63.0f - v) / 63.0f : (v - 65.0f) / 62.0f;
}
inline float secGain(float amt) { const float a = std::fabs(amt); return a * std::sqrt(a); }
inline float toneHz(float v) { return 600.0f * std::pow(20000.0f / 600.0f, n127(v)); }
inline float trackingLag(float v) { return 0.350f * std::pow(0.006f / 0.350f, n127(v)); }   // seconds; CW = tight
inline float magicGain(float v) { return v <= 0.0f ? 0.0f : 1.15f * std::pow(n127(v), 0.8f); }
inline float dryGain(float v) { const float x = std::clamp(v, 0.0f, 127.0f) / 100.0f; return x * x; }
inline float outGain(float v) { const float x = std::clamp(v, 0.0f, 127.0f) / 100.0f; return x * x; }
inline float glideSec(float v) { return 0.004f * std::pow(750.0f, n127(v)); }   // 4 ms .. 3 s
// Sync: index 0 = Off, then note lengths in beats
inline float syncBeats(int idx)
{
    static const float b[] = { 0.0f, 0.125f, 1.0f / 6.0f, 0.25f, 1.0f / 3.0f, 0.375f, 0.5f, 0.75f, 1.0f, 1.5f };
    return b[std::clamp(idx, 0, 9)];
}
constexpr int kSyncCount = 10;
// The wet level trim: the dry stays at unity like the pedal, but dry + a unity voice is louder than the input, so the
// whole pedal output is trimmed by how much wet there is (measured: defaults and programs land near bypass level).
inline float compGain(float gp, float gs) { return 1.0f / std::sqrt(1.0f + 0.55f * (gp * gp + gs * gs)); }

enum SecVoice { kSecOctave = 0, kSecFifth = 1, kSecChorus = 2 };

struct Settings
{
    float pitchSt = 0.0f;      // target semitones (knob or expression), before glide
    int secVoice = kSecOctave;
    float secAmt = 0.0f;       // -1 .. 1
    float gp = 1.0f;           // primary level
    float toneHz = 12000.0f;
    float lagSec = 0.016f;     // tracking lag
    bool magicOn = false;
    float magic = 0.0f;        // loop gain 0 .. 1.15
    bool engaged = true;
    float dry = 1.0f, mix = 1.0f, width = 0.5f, out = 1.0f;
    float glide = 0.01f;       // seconds
    // BENT (inert unless bend)
    bool bend = false;
    float xtal = 0, splice = 0, address = 0, runaway = 0, drift = 0, backwards = 0;
    int word = 0;              // 0 stock, 1 12-bit, 2 8-bit
};

class Engine
{
public:
    static constexpr int kBufBits = 19;
    static constexpr int kBuf = 1 << kBufBits;   // 524288 samples: 2.7 s at 192 kHz
    static constexpr int kMask = kBuf - 1;
    static constexpr int kSub = 32;

    Engine() : buf_((size_t)kBuf, 0.0f) { prepare(48000.0f); }

    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? std::min(fs, 192000.0f) : 48000.0f;
        reset();
    }

    void reset()
    {
        std::fill(buf_.begin(), buf_.end(), 0.0f);
        w_ = 0; phase_ = 0.0f;
        first_ = true;
        lpF_ = hpF_ = hpX_ = 0.0f;
        for (auto& t : tone_) t[0] = t[1] = 0.0f;
        rev_[0] = rev_[1] = false;
        for (auto& o : off_) o[0] = o[1] = 0.0f;
        holdP_ = holdS_ = 0.0f; holdCnt_ = 0.0f;
        env_ = 0.0f; wander_ = wanderT_ = 0.0f; wanderCnt_ = 0;
        chorusPh_ = 0.0f;
        engage_ = s_.engaged ? 1.0f : 0.0f;
        rng_ = Rng(0x1234567u);
    }

    void set(const Settings& s) { s_ = s; }

    // in-place safe: each frame's inputs are read before its outputs are written
    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        for (int done = 0; done < n;)
        {
            const int m = std::min(kSub, n - done);
            block(inL + done, inR + done, outL + done, outR + done, m);
            done += m;
        }
    }

    float sampleRate() const { return fs_; }

private:
    // smoothed control values (the state at the start of the current sub-block)
    struct Ctl { float r, r2, gp, gs, lag, W, tone, g, dry, mix, out, panP, panS, comp; };

    static float softClip(float x)
    {
        if (x > 3.0f) return 1.0f;
        if (x < -3.0f) return -1.0f;
        return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
    }

    float readCubic(float d) const
    {
        const float pos = (float)w_ - d;
        const float fl = std::floor(pos);
        const float t = pos - fl;
        const int i = (int)fl;
        const float y0 = buf_[(size_t)((i - 1) & kMask)], y1 = buf_[(size_t)(i & kMask)];
        const float y2 = buf_[(size_t)((i + 1) & kMask)], y3 = buf_[(size_t)((i + 2) & kMask)];
        const float c1 = 0.5f * (y2 - y0);
        const float c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3;
        const float c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
        return ((c3 * t + c2) * t + c1) * t + y1;
    }

    // Splice alignment: when a tap starts a new grain, nudge its delay (by up to R samples) so that what it reads lines
    // up with what the other tap, now at full level, is reading: the crossfade then joins two copies in phase instead
    // of beating (the classic delay-line shifter "warble" on held notes). Plain dot product over the last few ms, on
    // every second sample and every second lag; silence keeps the nominal delay. Our improvement, not the pedal's.
    float align(float dNew, float dOther, float R, float minD) const
    {
        const int pO = w_ - (int)std::lround(dOther);
        const int L = std::min(96, std::max(16, (int)(0.002f * fs_)));
        auto dot = [&](float d) {
            const int p = w_ - (int)std::lround(d);
            float acc = 0.0f;
            for (int j = 0; j < L; ++j) acc += buf_[(size_t)((pO - 2 * j) & kMask)] * buf_[(size_t)((p - 2 * j) & kMask)];
            return acc;
        };
        float best = 0.0f, bestS = dot(dNew);
        const int r = (int)R;
        for (int k = 2; k <= r; k += 2)
            for (int sgn = -1; sgn <= 1; sgn += 2)
            {
                const float dd = (float)(sgn * k);
                if (dNew + dd < minD) continue;
                const float sc = dot(dNew + dd);
                if (sc > bestS) { bestS = sc; best = dd; }
            }
        return best;
    }

    // the delay of one tap at grain phase ph (0..1) for pitch ratio r over grain length W, lag `lag`
    static float tapDelay(float ph, float r, float W, float lag, float minD, bool rev)
    {
        if (rev)   // read backwards at speed r: the delay grows by (1 + r) per sample
        {
            const float span = (1.0f + r) * W;
            return std::max(minD, lag - 0.5f * span) + span * ph;
        }
        const float span = std::fabs(1.0f - r) * W;
        const float base = std::max(minD, lag - 0.5f * span);
        return r > 1.0f ? base + span * (1.0f - ph) : base + span * ph;
    }

    void targets(Ctl& c, float pitchSt, float lagSmooth, float Wsmooth)
    {
        const Settings& s = s_;
        c.r = std::exp2(pitchSt / 12.0f);
        c.gs = secGain(s.secAmt);
        const float dir = s.secAmt < 0.0f ? -1.0f : 1.0f;
        switch (s.secVoice)
        {
            case kSecFifth: c.r2 = c.r * std::exp2(dir * 7.0f / 12.0f); break;
            case kSecChorus:
            {
                const float cents = (5.0f + 9.0f * std::fabs(s.secAmt)) * (1.0f + 0.35f * std::sin(chorusPh_));
                c.r2 = c.r * std::exp2(dir * cents / 1200.0f);
                break;
            }
            default: c.r2 = dir > 0.0f ? c.r * 2.0f : c.r * 0.5f; break;
        }
        c.gp = s.gp;
        c.lag = lagSmooth; c.W = Wsmooth;
        c.tone = std::min(s.toneHz, 0.45f * fs_);
        float g = s.magicOn ? s.magic : 0.0f;
        if (s.bend && s.runaway > 0.0f) g += 0.5f * s.runaway;
        c.g = g;
        c.dry = s.dry; c.mix = s.mix; c.out = s.out;
        c.panP = -0.6f * s.width; c.panS = 0.6f * s.width;
        c.comp = compGain(c.gp, c.gs);
    }

    void block(const float* inL, const float* inR, float* outL, float* outR, int m)
    {
        const Settings& s = s_;
        const float fsub = (float)m;
        // --- engage fade; fully bypassed = the input exactly, while the line keeps filling with dry input ---
        const float engTarget = s.engaged ? 1.0f : 0.0f;
        const float engStep = fsub / (0.015f * fs_);
        const float e0 = engage_;
        float e1 = engTarget > e0 ? std::min(engTarget, e0 + engStep) : std::max(engTarget, e0 - engStep);
        if (e0 <= 0.0f && e1 <= 0.0f)
        {
            for (int i = 0; i < m; ++i)
            {
                const float l = inL[i], r = inR[i];
                buf_[(size_t)w_] = 0.5f * (l + r);
                w_ = (w_ + 1) & kMask;
                outL[i] = l; outR[i] = r;
            }
            lpF_ = hpF_ = hpX_ = 0.0f;
            engage_ = 0.0f;
            return;
        }
        engage_ = e1;

        // --- control rate: glide the pitch, smooth the lag and grain, work out both ends of this sub-block ---
        const float a = 1.0f - std::exp(-fsub / (std::max(0.002f, s.glide) * fs_));
        if (first_) { pitchSm_ = s.pitchSt; }
        pitchSm_ += (s.pitchSt - pitchSm_) * a;
        float pitch = pitchSm_;
        if (s.bend && s.drift > 0.0f)
        {
            if (--wanderCnt_ <= 0) { wanderT_ = rng_.bi(); wanderCnt_ = (int)(0.4f * fs_ / kSub); }
            wander_ += (wanderT_ - wander_) * (fsub / (0.3f * fs_));
            pitch += s.drift * (-1.5f * std::min(1.0f, env_ * 3.0f) + 0.5f * wander_);
        }
        const float lagT = std::clamp(s.lagSec, 0.002f, 1.6f) * fs_;
        const float WT = std::clamp(1.2f * lagT, 0.012f * fs_, 0.08f * fs_);
        const float b = 1.0f - std::exp(-fsub / (0.08f * fs_));
        if (first_) { lagSm_ = lagT; Wsm_ = WT; }
        const float lag0 = lagSm_, W0 = Wsm_;
        lagSm_ += (lagT - lagSm_) * b; Wsm_ += (WT - Wsm_) * b;
        chorusPh_ += 2.0f * kPi * 0.27f * fsub / fs_;
        if (chorusPh_ > 2.0f * kPi) chorusPh_ -= 2.0f * kPi;
        Ctl c1{};
        targets(c1, pitch, lagSm_, Wsm_);
        if (first_) { cur_ = c1; cur_.lag = lag0; cur_.W = W0; first_ = false; }
        const Ctl c0 = cur_;
        cur_ = c1;
        const float inv = 1.0f / fsub;

        // filters: TONE (two cascaded TPT one-poles on each wet side), loop LP ~7 kHz, loop HP ~90 Hz
        const float gt = std::tan(kPi * c1.tone / fs_), tA = gt / (1.0f + gt);
        const float gl = std::tan(kPi * std::min(7000.0f, 0.45f * fs_) / fs_), lA = gl / (1.0f + gl);
        const float hA = std::exp(-2.0f * kPi * 90.0f / fs_);
        const float minD = std::max(4.0f, 0.0005f * fs_);
        const float grainInc0 = 1.0f / c0.W, grainInc1 = 1.0f / c1.W;
        const float envA = std::exp(-1.0f / (0.005f * fs_)), envR = std::exp(-1.0f / (0.2f * fs_));
        const float xtalStep = s.bend ? std::exp2(-5.0f * s.xtal) : 1.0f;
        const float addrQ = (s.bend && s.address > 0.0f) ? std::exp2(1.0f + 11.0f * s.address) : 0.0f;
        const float wordQ = !s.bend ? 0.0f : s.word == 1 ? 2048.0f : s.word == 2 ? 128.0f : 0.0f;

        for (int i = 0; i < m; ++i)
        {
            const float t = (float)(i + 1) * inv;
            auto lerp = [t](float x0, float x1) { return x0 + (x1 - x0) * t; };
            const float r = lerp(c0.r, c1.r), r2 = lerp(c0.r2, c1.r2);
            const float W = lerp(c0.W, c1.W), lag = lerp(c0.lag, c1.lag);
            const float l = inL[i], rr = inR[i];
            const float x = 0.5f * (l + rr);

            // grain phase and the two tap windows (sin^2 and cos^2 sum to one; Splice blends in a hard switch)
            phase_ += lerp(grainInc0, grainInc1);
            bool wrap0 = false, wrap1 = false;
            if (phase_ >= 1.0f) { phase_ -= 1.0f; wrap0 = true; }
            float ph1 = phase_ + 0.5f;
            if (ph1 >= 1.0f) ph1 -= 1.0f;
            if (ph1 < lerp(grainInc0, grainInc1) && !wrap0) wrap1 = true;
            if (s.bend && s.backwards > 0.0f)
            {
                if (wrap0) rev_[0] = rng_.uni() < s.backwards;
                if (wrap1) rev_[1] = rng_.uni() < s.backwards;
            }
            else { rev_[0] = rev_[1] = false; }
            const float sn = std::sin(kPi * phase_);
            float w0 = sn * sn, w1 = 1.0f - w0;
            if (s.bend && s.splice > 0.0f)
            {
                const float h0 = phase_ < 0.5f ? 1.0f : 0.0f;
                w0 += (h0 - w0) * s.splice; w1 = 1.0f - w0;
            }

            const float gs = lerp(c0.gs, c1.gs);
            float d00 = tapDelay(phase_, r, W, lag, minD, rev_[0]), d01 = tapDelay(ph1, r, W, lag, minD, rev_[1]);
            float d10 = tapDelay(phase_, r2, W, lag, minD, rev_[0]), d11 = tapDelay(ph1, r2, W, lag, minD, rev_[1]);
            if (wrap0 || wrap1)
            {
                const float R = std::min(0.2f * W, 0.006f * fs_);
                for (int v = 0; v < 2; ++v)
                {
                    if (v == 1 && gs <= 0.0f) { off_[1][0] = off_[1][1] = 0.0f; continue; }
                    const float a0 = v ? d10 : d00, a1 = v ? d11 : d01;
                    if (wrap0) off_[v][0] = rev_[0] ? 0.0f : align(a0, a1 + off_[v][1], R, minD);
                    if (wrap1) off_[v][1] = rev_[1] ? 0.0f : align(a1, a0 + off_[v][0], R, minD);
                }
            }
            d00 = std::max(minD, d00 + off_[0][0]); d01 = std::max(minD, d01 + off_[0][1]);
            d10 = std::max(minD, d10 + off_[1][0]); d11 = std::max(minD, d11 + off_[1][1]);
            if (addrQ > 0.0f)
            {
                d00 = std::max(minD, std::floor(d00 / addrQ) * addrQ); d01 = std::max(minD, std::floor(d01 / addrQ) * addrQ);
                d10 = std::max(minD, std::floor(d10 / addrQ) * addrQ); d11 = std::max(minD, std::floor(d11 / addrQ) * addrQ);
            }
            float yP = w0 * readCubic(d00) + w1 * readCubic(d01);
            float yS = gs > 0.0f ? w0 * readCubic(d10) + w1 * readCubic(d11) : 0.0f;

            if (s.bend)
            {
                if (xtalStep < 1.0f)
                {
                    holdCnt_ += xtalStep;
                    if (holdCnt_ >= 1.0f) { holdCnt_ -= 1.0f; holdP_ = yP; holdS_ = yS; }
                    yP = holdP_; yS = holdS_;
                }
                if (wordQ > 0.0f) { yP = std::round(yP * wordQ) / wordQ; yS = std::round(yS * wordQ) / wordQ; }
                const float ax = std::fabs(x);
                env_ = ax > env_ ? ax + (env_ - ax) * envA : ax + (env_ - ax) * envR;
            }

            // MAGIC: both voices back into the line, band-limited and soft-clipped
            const float gp = lerp(c0.gp, c1.gp);
            const float g = lerp(c0.g, c1.g);
            float fbw = 0.0f;
            if (g > 0.0f)
            {
                const float gpl = std::min(gp, 1.0f);
                float fb = (gpl * yP + gs * yS) / std::max(1.0f, gpl + gs);
                lpF_ += lA * (fb - lpF_);
                const float hpo = hpA_(hA, lpF_);
                fbw = 0.7f * softClip(g * hpo / 0.7f);
            }
            else { lpF_ = hpF_ = hpX_ = 0.0f; }
            buf_[(size_t)w_] = x + fbw;
            w_ = (w_ + 1) & kMask;

            // pan the two voices, then TONE on each side
            const float pP = lerp(c0.panP, c1.panP), pS = lerp(c0.panS, c1.panS);
            const float lP = std::cos((pP + 1.0f) * 0.25f * kPi) * 1.41421356f, rP = std::sin((pP + 1.0f) * 0.25f * kPi) * 1.41421356f;
            const float lS = std::cos((pS + 1.0f) * 0.25f * kPi) * 1.41421356f, rS = std::sin((pS + 1.0f) * 0.25f * kPi) * 1.41421356f;
            float wl = gp * yP * lP + gs * yS * lS;
            float wr = gp * yP * rP + gs * yS * rS;
            tone_[0][0] += tA * (wl - tone_[0][0]); tone_[0][1] += tA * (tone_[0][0] - tone_[0][1]);
            tone_[1][0] += tA * (wr - tone_[1][0]); tone_[1][1] += tA * (tone_[1][0] - tone_[1][1]);
            wl = tone_[0][1]; wr = tone_[1][1];

            const float comp = lerp(c0.comp, c1.comp), dry = lerp(c0.dry, c1.dry);
            const float mix = lerp(c0.mix, c1.mix), og = lerp(c0.out, c1.out);
            const float pedL = (dry * l + wl) * comp, pedR = (dry * rr + wr) * comp;
            const float effL = (l + (pedL - l) * mix) * og, effR = (rr + (pedR - rr) * mix) * og;
            const float e = e0 + (e1 - e0) * t;
            outL[i] = l + (effL - l) * e;
            outR[i] = rr + (effR - rr) * e;
        }
    }

    float hpA_(float hA, float x)   // one-pole high-pass (DC and rumble out of the loop)
    {
        const float y = hA * (hpF_ + x - hpX_);
        hpX_ = x; hpF_ = y;
        return y;
    }

    std::vector<float> buf_;
    int w_ = 0;
    float fs_ = 48000.0f;
    Settings s_;
    Ctl cur_{};
    bool first_ = true;
    float phase_ = 0.0f, pitchSm_ = 0.0f, lagSm_ = 0.0f, Wsm_ = 0.0f;
    float lpF_ = 0.0f, hpF_ = 0.0f, hpX_ = 0.0f;
    float tone_[2][2] = {};
    bool rev_[2] = { false, false };
    float off_[2][2] = {};   // per voice, per tap: the splice alignment offset (samples)
    float holdP_ = 0.0f, holdS_ = 0.0f, holdCnt_ = 0.0f;
    float env_ = 0.0f, wander_ = 0.0f, wanderT_ = 0.0f;
    int wanderCnt_ = 0;
    float chorusPh_ = 0.0f;
    float engage_ = 1.0f;
    Rng rng_;
};

}  // namespace osk
