#pragma once
#include <cmath>

// Leading-silence trimming for sample loading. Pure functions (no JUCE), so the
// unit tests can cover them.
//
// Many sample packs pad the start of each file with silence (two of SILA's own
// factory RD-6 hits start more than a second in). Played from sample 0, every hit
// then lands late, so Sampler::addFile skips that silence when a layer is loaded.
namespace sila::engine
{
// Samples of silence before the sound starts, minus a short pre-roll so the attack
// stays whole. Silence = more than kSilenceDb below the file's own peak (and below
// an absolute floor). Returns 0 for a silent buffer, or when the sound already
// starts within kMinTrimMs (nothing worth trimming).
inline int leadingSilence (const float* data, int n, double sampleRate)
{
    constexpr double kSilenceDb = -50.0, kFloor = 1.0e-5, kPreRollMs = 1.0, kMinTrimMs = 2.0;
    if (data == nullptr || n <= 0 || sampleRate <= 0.0)
        return 0;

    float peak = 0.0f;
    for (int i = 0; i < n; ++i)
        peak = std::fmax (peak, std::fabs (data[i]));
    if (peak <= (float) kFloor)
        return 0;

    const float threshold = std::fmax ((float) kFloor, peak * (float) std::pow (10.0, kSilenceDb / 20.0));
    int first = 0;
    while (first < n && std::fabs (data[first]) < threshold)
        ++first;

    const int lead = first - (int) (kPreRollMs * 0.001 * sampleRate);
    return lead >= (int) (kMinTrimMs * 0.001 * sampleRate) ? lead : 0;
}

// A layer end (0..1 of the original buffer) re-expressed as a fraction of the buffer
// after `lead` samples were removed from its start, so an end trim stays on the
// same audio.
inline float endAfterTrim (float end, int lead, int n)
{
    if (lead <= 0 || n <= lead || end >= 1.0f)
        return end;
    const double e = ((double) end * n - lead) / (double) (n - lead);
    return (float) (e < 0.0 ? 0.0 : (e > 1.0 ? 1.0 : e));
}
} // namespace sila::engine
