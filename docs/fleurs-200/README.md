# FLEURS: local and online recognition scores

**English** | [简体中文](README.zh-CN.md)

2026-11-25 · All 4,200 local requests succeeded; 1,165 of 1,200 online requests succeeded. [Full metrics (CSV)](metrics.csv) · [Summary (JSON)](metrics.json).

Every model received the same 100 Mandarin and 100 US English recordings from [FLEURS](https://huggingface.co/datasets/google/fleurs). The quiet-English subset consists of 60 of those recordings at their original volume. The JSON records the sample manifest's SHA-256. Lower character error rate (CER) and word error rate (WER) are better. Each rate divides total edit distance by the total number of reference units, counting failed requests and successful empty results as empty transcripts. Scoring uses Unicode NFKC and case folding, without converting between simplified and traditional Chinese.

## Which models were scored?

- Each Qwen size appears once. `qwen3_asr_0_6b` and `qwen3_asr_1_7b` use Qwen's native Transformers weights ([0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf/tree/7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c), [1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf/tree/bcd2b5b7f32b480ab5790554cfa8347f246a14f3)). Both tested revisions matched the repository heads on November 24. `qwen3_asr_06b` and `qwen3_asr_17b` use the original `qwen-asr` toolkit format at the same sizes; their scores cannot be inferred from the Transformers runs.
- Whisper Small, Large-v3 and Large-v3-turbo are distinct models. The adapter used Systran's CTranslate2 conversions of [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) and [Large-v3](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478), both at the repository heads checked for this run.

## Reading the measurements

Local accuracy and real-time factor (RTF) come from whole-WAV HTTP requests. RTF divides total request time by total audio duration, excluding model loading. “Native streaming” means the WebSocket decoder updates model state as chunks arrive. Local first-text and finalization times come from a separate paced WebSocket probe: a single known phrase lasting about 5 seconds in Chinese or 11 seconds for English-only models. Whisper Small returned traditional Chinese, so the simplified-Chinese phrase check failed; its observed timing is included.

Online sessions used the same PCM and scoring function. Each recording was sent in 200 ms chunks at playback speed to an explicitly selected Portal profile. Only final transcripts were scored. **Online RTF includes connection setup, paced upload and finalization; it cannot be ranked directly against local HTTP RTF.** Online first-text time is the median from the start of audio delivery to the first nonempty text among successful sessions with text. Finalization time is the median from `audio.end` to successful completion. Profiles used their deployed settings and received no reference transcript.

## Local: native streaming

| Model | Successful / tested | Empty successes | Mandarin CER | English WER | Quiet-English WER | RTF | First text (s) | Finalization (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `voxtral_realtime` | 200 / 200 | 1 | 8.69% | 6.13% | 6.22% | 1.023 | 1.61 | 1.83 |
| `nemotron_streaming` | 200 / 200 | 0 | 20.58% | 9.70% | 11.05% | 0.037 | 1.20 | 0.22 |
| `wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.34% | 100.00% | 100.00% | 0.117 | 1.47 | 0.15 |
| `sos5537_wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.39% | 100.00% | 100.00% | 0.276 | 1.51 | 0.34 |
| `aishell2_u2pp_conformer_libtorch` | 200 / 200 | 1 | 18.89% | 100.23% | 100.00% | 0.126 | 1.49 | 0.14 |
| `librispeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 262.54% | 29.19% | 33.84% | 0.123 | 1.46 | 0.16 |
| `zipformer_zh_en` | 200 / 200 | 2 | 12.49% | 37.12% | 44.82% | 0.142 | 0.84 | 0.12 |

## Local: segmented or whole-recording recognition

| Model | Successful / tested | Empty successes | Mandarin CER | English WER | Quiet-English WER | RTF | First text (s) | Finalization (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `firered_asr2` | 200 / 200 | 0 | 10.91% | 8.82% | 9.29% | 0.114 | 1.62 | 1.13 |
| `qwen3_asr_0_6b` | 200 / 200 | 0 | 5.99% | 6.87% | 7.37% | 0.124 | 1.58 | 1.26 |
| `fun_asr_nano` | 200 / 200 | 0 | 5.46% | 6.82% | 6.75% | 0.120 | 1.54 | 0.75 |
| `vibevoice_asr` | 200 / 200 | 0 | 30.65% | 7.15% | 8.06% | 0.255 | 2.26 | 3.39 |
| `parakeet_tdt_v3` | 200 / 200 | 38 | 145.00% | 6.17% | 6.06% | 0.031 | 1.37 | 0.24 |
| `qwen3_asr_1_7b` | 200 / 200 | 0 | 5.38% | 6.08% | 6.68% | 0.151 | 1.56 | 1.04 |
| `whisper_large_v3_turbo` | 200 / 200 | 0 | 7.45% | 5.29% | 5.60% | 0.038 | 1.40 | 0.28 |
| `sensevoice_small` | 200 / 200 | 0 | 9.38% | 9.10% | 10.74% | 0.017 | 1.34 | 0.14 |
| `funasr_paraformer_zh` | 200 / 200 | 0 | 9.59% | 22.74% | 25.02% | 0.017 | 1.33 | 0.12 |
| `funasr_paraformer_en` | 200 / 200 | 0 | 253.82% | 10.07% | 11.82% | 0.017 | 1.37 | 0.09 |
| `funasr_seaco_paraformer` | 200 / 200 | 0 | 9.54% | 22.83% | 25.63% | 0.030 | 1.37 | 0.20 |
| `funasr_sensevoice_small` | 200 / 200 | 0 | 9.46% | 9.37% | 10.74% | 0.018 | 1.38 | 0.08 |
| `whisper_small` | 200 / 200 | 0 | 16.57% | 7.80% | 8.83% | 0.033 | 1.35 | 0.20 |
| `whisper_large_v3` | 200 / 200 | 0 | 5.99% | 5.15% | 5.30% | 0.069 | 1.57 | 0.78 |

## Online: Portal profiles

| Profile · upstream model | Successful / tested | Empty successes | Mandarin CER | English WER | Quiet-English WER | RTF | First text (s) | Finalization (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `doubao` · `volc.seedasr.sauc.duration` | 200 / 200 | 0 | 5.28% | 6.22% | 6.68% | 1.145 | 1.98 | 0.97 |
| `ali` · `qwen-audio-3.1-asr-flash-streaming` | 192 / 200 | 0 | 8.82% | 7.89% | 8.14% | 1.049 | 1.70 | 0.34 |
| `soniox` · `stt-rt-v6` | 200 / 200 | 0 | 5.81% | 11.28% | 10.74% | 1.134 | 2.54 | 0.40 |
| `higgs` · `higgs-stt-3.1` | 176 / 200 | 0 | 17.62% | 14.66% | 13.28% | 1.314 | 11.68 | 0.90 |
| `openai` · `gpt-live-transcribe` | 199 / 200 | 0 | 9.71% | 6.87% | 6.83% | 1.303 | 2.76 | 1.03 |
| `OpenAITranscription` · `gpt-transcribe` | 198 / 200 | 0 | 6.45% | 8.07% | 8.21% | 1.269 | 12.77 | 2.05 |

Doubao used second-pass recognition; the Higgs profile provided no preview during capture. The OpenAI file profile submitted whole recordings. The 35 upstream errors were counted in the error rates: 8 for `ali`, 24 for `higgs`, 1 for `openai` and 2 for `OpenAITranscription`.

## Radar charts

Each model has its own plot on the same scale: 0 at the center, 1 at the edge; farther out is better. Clockwise from the top: Mandarin CER, English WER, quiet-English WER (each plotted as `1 − error rate`), speed, finalization latency, first-text latency (each `1 / (1 + measured value)`, latencies in seconds), nonempty success rate, and success rate (both out of 200).

The tables retain every model. Four are omitted from the plots because at least one error rate exceeded 100%: `aishell2_u2pp_conformer_libtorch`, `librispeech_u2pp_conformer_libtorch`, `parakeet_tdt_v3`, and `funasr_paraformer_en`. Exactly 100% is included.

### Local: native streaming

![Native streaming models](radar-realtime.svg)

### Local: segmented or whole-recording recognition

![Segmented and whole-recording models](radar-segmented.svg)

### Online: Portal profiles

![Online profiles](radar-online.svg)
