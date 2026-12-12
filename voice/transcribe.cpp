// One short mono f32le clip on stdin, original-language transcript on stdout.
#include "whisper.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

int main() {
    constexpr int threads = 2;
    std::vector<float> samples(WHISPER_SAMPLE_RATE * 120 + 1);
    auto n = std::fread(samples.data(), sizeof(float), samples.size(), stdin);
    if (std::ferror(stdin) || n < WHISPER_SAMPLE_RATE / 3 || n >= samples.size()) return 2;
    samples.resize(n);
    double energy = 0;
    for (float sample : samples) {
        if (!std::isfinite(sample)) return 2;
        energy += sample * sample;
    }
    if (energy / n < 1e-8) return 2;
    auto config = whisper_context_default_params();
    config.use_gpu = false;
    std::unique_ptr<whisper_context, decltype(&whisper_free)> ctx(
        whisper_init_from_file_with_params("base.bin", config), whisper_free);
    if (!ctx) return 3;
    if (whisper_pcm_to_mel(ctx.get(), samples.data(), n, threads)) return 3;
    std::vector<float> scores(whisper_lang_max_id() + 1);
    if (whisper_lang_auto_detect(ctx.get(), 0, threads, scores.data()) < 0) return 3;

    // Avoid inventing a third language for very short notes. Prefer English on a close call.
    auto opts = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    float cs = scores[whisper_lang_id("cs")], en = scores[whisper_lang_id("en")];
    opts.language = cs > 1.15f * en ? "cs" : "en";
    opts.translate = false;
    opts.n_threads = threads;
    opts.no_context = true;
    opts.print_progress = false;
    opts.print_realtime = false;
    opts.print_timestamps = false;
    opts.suppress_nst = true;
    opts.greedy.best_of = 1;
    opts.temperature_inc = 0.0f;
    if (whisper_full(ctx.get(), opts, samples.data(), n)) return 3;
    std::string result;
    for (int i = 0; i < whisper_full_n_segments(ctx.get()); ++i) {
        result += whisper_full_get_segment_text(ctx.get(), i);
    }
    if (result.empty()) return 2;
    std::fwrite(result.data(), 1, result.size(), stdout);
}
