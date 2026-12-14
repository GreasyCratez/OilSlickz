// render_demo.cpp - renders a demo: a short beat with a synth riff, dry, then through a few OilSlickz programs, into
// one stereo WAV, so the sound can be heard before the plugin is installed. Same engine and programs as the plugin.
// Build and run (from the project folder):
//   g++ -std=c++17 -O2 -Isrc tests/render_demo.cpp -o build/render_demo && ./build/render_demo build/oilslickz-demo.wav
//
// SPDX-License-Identifier: MIT
#include "oil_engine.h"
#include "oil_params.h"
#include "oil_programs.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using namespace osk;
static const float FS = 48000.0f;
using Sig = std::vector<float>;

// 4 bars at 90 BPM: kick, snare, hats, and a saw riff with a little envelope.
static Sig loop(uint32_t seed)
{
    const float beat = 60.0f / 90.0f;
    Sig x((size_t)(16 * beat * FS), 0.0f);
    Rng g(seed);
    const float riff[] = { 57, 60, 64, 62, 57, 60, 67, 64 };
    for (int s = 0; s < 64; ++s)   // 16th notes
    {
        const int at = (int)(s * beat / 4.0f * FS);
        for (int i = 0; i < (int)(0.3f * FS) && at + i < (int)x.size(); ++i)
        {
            const float t = (float)i / FS;
            float v = 0.0f;
            if (s % 16 == 0 || s % 16 == 10) v += 0.45f * std::sin(2.0f * kPi * (48.0f + 90.0f * std::exp(-t * 28.0f)) * t) * std::exp(-t * 9.0f);
            if (s % 8 == 4) v += 0.25f * g.bi() * std::exp(-t * 18.0f);
            if (s % 2 == 0) v += 0.05f * g.bi() * std::exp(-t * 90.0f);
            x[(size_t)(at + i)] += v;
        }
        if (s % 2 == 0)
        {
            const float hz = 440.0f * std::exp2((riff[(s / 2) % 8] - 69.0f) / 12.0f);
            float ph = 0.0f;
            for (int i = 0; i < (int)(0.28f * FS) && at + i < (int)x.size(); ++i)
            {
                const float t = (float)i / FS;
                ph += hz / FS; if (ph >= 1.0f) ph -= 1.0f;
                x[(size_t)(at + i)] += 0.12f * (2.0f * ph - 1.0f) * std::exp(-t * 6.0f) * std::min(1.0f, t * 200.0f);
            }
        }
    }
    return x;
}

static void writeWav(const char* path, const Sig& L, const Sig& R)
{
    FILE* f = std::fopen(path, "wb");
    if (!f) return;
    const uint32_t n = (uint32_t)L.size(), bytes = n * 4, rate = (uint32_t)FS, br = rate * 4;
    const uint16_t ch = 2, bits = 16, align = 4, fmt = 1;
    const uint32_t riff = 36 + bytes, fsz = 16;
    std::fwrite("RIFF", 1, 4, f); std::fwrite(&riff, 4, 1, f); std::fwrite("WAVEfmt ", 1, 8, f);
    std::fwrite(&fsz, 4, 1, f); std::fwrite(&fmt, 2, 1, f); std::fwrite(&ch, 2, 1, f); std::fwrite(&rate, 4, 1, f);
    std::fwrite(&br, 4, 1, f); std::fwrite(&align, 2, 1, f); std::fwrite(&bits, 2, 1, f);
    std::fwrite("data", 1, 4, f); std::fwrite(&bytes, 4, 1, f);
    for (uint32_t i = 0; i < n; ++i)
    {
        const int16_t a = (int16_t)std::lround(std::max(-1.0f, std::min(1.0f, L[i])) * 32767.0f);
        const int16_t b = (int16_t)std::lround(std::max(-1.0f, std::min(1.0f, R[i])) * 32767.0f);
        std::fwrite(&a, 2, 1, f); std::fwrite(&b, 2, 1, f);
    }
    std::fclose(f);
}

int main(int argc, char** argv)
{
    const char* out = argc > 1 ? argv[1] : "build/oilslickz-demo.wav";
    const char* names[] = { nullptr, "Init", "Rising Spiral", "Falling Stairs", "Octave Shimmer", "Lo-Fi Seasick",
                            "Glitch Ladder", "Dub Siren Loop", "Bent: Reverse Rain" };
    Sig L, R;
    for (const char* name : names)
    {
        const Sig x = loop(11);
        Sig l((size_t)x.size() + (size_t)(1.5f * FS), 0.0f), r = l;
        Sig in = x; in.resize(l.size(), 0.0f);
        if (!name) { l = in; r = in; }
        else
        {
            for (const osp::ProgDef& p : osp::programs())
                if (std::strcmp(p.name, name) == 0)
                {
                    const std::vector<float> v = osp::programValues(p);
                    Engine e; e.set(osp::toSettings(v.data(), 90.0)); e.prepare(FS);
                    for (size_t i = 0; i < in.size(); i += 256)
                    {
                        const int m = (int)std::min<size_t>(256, in.size() - i);
                        e.process(in.data() + i, in.data() + i, l.data() + i, r.data() + i, m);
                    }
                }
        }
        // fade the tail into the next section
        for (size_t i = l.size() - (size_t)(0.5f * FS); i < l.size(); ++i)
        { const float g = (float)(l.size() - i) / (0.5f * FS); l[i] *= g; r[i] *= g; }
        std::printf("%s\n", name ? name : "dry");
        L.insert(L.end(), l.begin(), l.end()); R.insert(R.end(), r.begin(), r.end());
    }
    writeWav(out, L, R);
    return 0;
}
