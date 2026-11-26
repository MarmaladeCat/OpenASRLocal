# FLEURS: local and online recognition scores

**English** | [简体中文](README.zh-CN.md)

Local evaluation: **2026-11-26 (UTC+08:00)** · 23 ASR adapters, 4,600 / 4,600 successful requests, including 42 empty transcripts counted in the error rates. Online references remain dated **2026-11-25** and were not rerun. [Full metrics (CSV)](metrics.csv) · [Summary (JSON)](metrics.json).

Every model received the same 100 Mandarin and 100 US English recordings from [FLEURS](https://huggingface.co/datasets/google/fleurs). The quiet-English subset consists of 60 of those recordings at their original volume. The JSON records the sample manifest's SHA-256. Lower character error rate (CER) and word error rate (WER) are better. Each rate divides total edit distance by the total number of reference units, counting failed requests and successful empty results as empty transcripts. Scoring uses Unicode NFKC and case folding, without converting between simplified and traditional Chinese.

## Which models were scored?

- All 23 ASR catalog IDs were scored independently. `qwen3_asr_0_6b` and `qwen3_asr_1_7b` use native Transformers weights ([0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf/tree/7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c), [1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf/tree/bcd2b5b7f32b480ab5790554cfa8347f246a14f3)). `qwen3_asr_06b` and `qwen3_asr_17b` use the original toolkit format ([0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B/tree/5eb144179a02acc5e5ba31e748d22b0cf3e303b0), [1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B/tree/7278e1e70fe206f11671096ffdd38061171dd6e5)); each has its own fresh predictions.
- Whisper Small, Large-v3 and Large-v3-turbo are distinct models. Small and Large-v3 use Systran's pinned CTranslate2 conversions of [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) and [Large-v3](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478).

## Hardware and execution

Linux x86-64, two Intel Xeon Silver 4216 processors, NVIDIA GeForce RTX 3090 24 GB; Python 3.12.13 and three CPU threads per replica. The four WeNet LibTorch models and Zipformer ran on CPU; other adapters ran on one GPU. Models were serial within each lane; CPU, primary GPU and toolkit-Qwen GPU lanes could overlap on this shared host. Timing is observational, not a controlled no-regression comparison.

The JSON records each adapter's engine versions. Catalog Transformers models use Transformers 5.24.0; toolkit Qwen uses qwen-asr 0.0.6 with Transformers 4.57.6 in a separate environment. Whisper Small/Large-v3 use faster-whisper 1.2.1 and CTranslate2 4.6.2. Zipformer uses the same greedy-decoder weights as the prior corpus run, without optional hotword vocabulary files. No reference text, hotwords or forced language were supplied to corpus recognition; automatic punctuation was off.

Each deployment completed one synthetic warmup and three timed synthetic inferences before corpus requests. Those probes are separate from the corpus RTF below. CT punctuation was also evaluated independently on the same 200 reference texts with punctuation removed: 200 / 200 successful, Mandarin punctuation F1 **73.06%**, English **68.66%**. This is text punctuation scoring, not ASR accuracy.

## Reading the measurements

Local accuracy and real-time factor (RTF) come from whole-WAV HTTP requests. RTF divides total request time by total audio duration, excluding model loading. “Native streaming” means the WebSocket decoder updates model state as chunks arrive. Local first-text and finalization times come from a separate paced WebSocket probe: a single known phrase lasting about 5 seconds in Chinese or 11 seconds for English-only models, not corpus percentiles. All 23 HTTP/WS phrase checks passed; Whisper Small's traditional-Chinese spelling was checked explicitly. Corpus scoring does not convert scripts.

Online sessions used the same PCM and scoring function. Each recording was sent in 200 ms chunks at playback speed to an explicitly selected Portal profile. Only final transcripts were scored. **Online RTF includes connection setup, paced upload and finalization; it cannot be ranked directly against local HTTP RTF.** Online first-text time is the median from the start of audio delivery to the first nonempty text among successful sessions with text. Finalization time is the median from `audio.end` to successful completion. Profiles used their deployed settings and received no reference transcript.

## Local: native streaming

| Model | Successful / tested | Empty successes | Mandarin CER | English WER | Quiet-English WER | RTF | First text (s) | Finalization (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `voxtral_realtime` | 200 / 200 | 1 | 8.69% | 6.13% | 6.22% | 0.938 | 1.60 | 1.41 |
| `nemotron_streaming` | 200 / 200 | 0 | 20.58% | 9.70% | 11.05% | 0.039 | 1.20 | 0.15 |
| `wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.34% | 100.00% | 100.00% | 0.124 | 1.47 | 0.21 |
| `sos5537_wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.39% | 100.00% | 100.00% | 0.308 | 1.54 | 0.41 |
| `aishell2_u2pp_conformer_libtorch` | 200 / 200 | 1 | 18.89% | 100.23% | 100.00% | 0.131 | 1.46 | 0.14 |
| `librispeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 262.54% | 29.19% | 33.84% | 0.124 | 1.46 | 0.20 |
| `zipformer_zh_en` | 200 / 200 | 2 | 12.49% | 37.12% | 44.82% | 0.156 | 0.88 | 0.12 |

## Local: segmented or whole-recording recognition

| Model | Successful / tested | Empty successes | Mandarin CER | English WER | Quiet-English WER | RTF | First text (s) | Finalization (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `firered_asr2` | 200 / 200 | 0 | 10.91% | 8.82% | 9.29% | 0.129 | 1.55 | 1.01 |
| `qwen3_asr_0_6b` | 200 / 200 | 0 | 5.99% | 6.87% | 7.37% | 0.135 | 1.52 | 0.87 |
| `fun_asr_nano` | 200 / 200 | 0 | 5.53% | 6.73% | 6.60% | 0.128 | 1.47 | 0.78 |
| `vibevoice_asr` | 200 / 200 | 0 | 30.06% | 7.19% | 8.06% | 0.212 | 2.21 | 2.19 |
| `parakeet_tdt_v3` | 200 / 200 | 38 | 145.00% | 6.17% | 6.06% | 0.026 | 1.31 | 0.16 |
| `qwen3_asr_1_7b` | 200 / 200 | 0 | 5.38% | 6.08% | 6.68% | 0.132 | 1.53 | 0.93 |
| `whisper_large_v3_turbo` | 200 / 200 | 0 | 7.45% | 5.29% | 5.60% | 0.042 | 1.38 | 0.31 |
| `sensevoice_small` | 200 / 200 | 0 | 9.38% | 9.10% | 10.74% | 0.017 | 1.33 | 0.12 |
| `funasr_paraformer_zh` | 200 / 200 | 0 | 9.54% | 22.74% | 25.33% | 0.017 | 1.33 | 0.09 |
| `funasr_paraformer_en` | 200 / 200 | 0 | 255.63% | 10.12% | 11.90% | 0.018 | 1.29 | 0.09 |
| `funasr_seaco_paraformer` | 200 / 200 | 0 | 9.54% | 22.83% | 25.63% | 0.033 | 1.33 | 0.21 |
| `funasr_sensevoice_small` | 200 / 200 | 0 | 9.43% | 9.14% | 10.44% | 0.018 | 1.29 | 0.08 |
| `whisper_small` | 200 / 200 | 0 | 16.57% | 7.80% | 8.83% | 0.033 | 1.33 | 0.18 |
| `whisper_large_v3` | 200 / 200 | 0 | 5.99% | 5.15% | 5.30% | 0.072 | 1.54 | 0.81 |
| `qwen3_asr_06b` | 200 / 200 | 0 | 5.41% | 6.87% | 7.29% | 0.133 | 1.66 | 1.17 |
| `qwen3_asr_17b` | 200 / 200 | 0 | 6.17% | 5.75% | 6.06% | 0.132 | 1.59 | 0.95 |

## Online: historical Portal profiles · 2026-11-25

These six profiles were not rerun with the local models. The retained evaluation had 1,165 / 1,200 successful requests.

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
