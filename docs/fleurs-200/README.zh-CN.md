# FLEURS · 本地与在线模型评分

[English](README.md) | **简体中文**

2026-11-25 · 本地 4,200 / 4,200 次成功，在线 1,165 / 1,200 次成功。[完整指标 CSV](metrics.csv) · [汇总 JSON](metrics.json)。

普通话、美国英语各 100 条；低音量组是其中 60 条英语原录音。各模型使用同一份 [FLEURS](https://huggingface.co/datasets/google/fleurs) 样本清单，其 SHA-256 见汇总 JSON。CER/WER 按编辑距离总和除以参考单位总和计算，越低越好；成功但空文本、失败请求都按空转写计错。未跑满 200 条不报告准确率。归一化沿用原评测：Unicode NFKC、大小写折叠，无简繁转换。

## 模型 ID、来源与覆盖范围

- Qwen 每种规模各选一项：`qwen3_asr_0_6b` 和 `qwen3_asr_1_7b` 使用 Qwen 官方发布的原生 Transformers 权重；`qwen3_asr_06b` 和 `qwen3_asr_17b` 分别使用同规模的原始 `qwen-asr` 工具包格式。后者不重复排行，也不借用前者的成绩。2026-11-24 核对 Hub 仓库头：0.6B [HF 版 `7f1569a4`](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf/tree/7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c) / [原版 `5eb14417`](https://huggingface.co/Qwen/Qwen3-ASR-0.6B)；1.7B [HF 版 `bcd2b5b7`](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf/tree/bcd2b5b7f32b480ab5790554cfa8347f246a14f3) / [原版 `7278e1e7`](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)。HF 版仓库最后更新于 7 月 22 日，原版为 1 月 30 日。两个 HF revision 都与已测权重一致；仓库更新日期不等于重新训练日期。

- Whisper Small、Large-v3 和 Large-v3-turbo 是不同模型。Small、Large-v3 已各补测 200 条：使用当前适配器支持的 Hugging Face CTranslate2 权重 [Systran/Small `536b0662`](https://huggingface.co/Systran/faster-whisper-small)、[Systran/Large-v3 `edaa852e`](https://huggingface.co/Systran/faster-whisper-large-v3)，均与核查时的仓库头一致；它们是 OpenAI 模型的转换格式，不是 OpenAI 发布的原始权重。

## 指标如何比较

本地准确率和 RTF 来自完整 WAV 的 HTTP 请求；RTF = 全部请求墙钟耗时 / 全部音频时长，不含模型加载。是否 realtime 指 WS 解码是否按块更新模型状态，而非是否支持 WebSocket。本地首字与收尾来自另一次按真实语速发送的单条已知短语（中文约 5 秒 / 英文专用模型约 11 秒），非 200 条中位数。Whisper Small 输出繁体，短语检查因简繁不符未通过，表中保留其实际收到的 WS 时间。

在线使用相同 WAV 的未改动 PCM、相同参考文本和评分函数。每条录音单独建立显式指定档案的会话，以 200 ms 一块按真实语速上传，只拼接稳定定稿。在线 RTF 包括建连、实时上传和定稿，**不可与本地整段 HTTP RTF 直接排名**。在线首字为开始送音到首次非空文本，取有文本的成功会话中位数；收尾为发出 `audio.end` 到成功终态的中位数。使用部署现有设置，不向上游提供参考文本。

## 本地 realtime：原生流式

| 模型 | 成功 / 已测 | 成功但空文本 | 中文 CER | 英文 WER | 低音量英语 WER | RTF | 首字 s | 收尾 s |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `voxtral_realtime` | 200 / 200 | 1 | 8.69% | 6.13% | 6.22% | 1.023 | 1.61 | 1.83 |
| `nemotron_streaming` | 200 / 200 | 0 | 20.58% | 9.70% | 11.05% | 0.037 | 1.20 | 0.22 |
| `wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.34% | 100.00% | 100.00% | 0.117 | 1.47 | 0.15 |
| `sos5537_wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.39% | 100.00% | 100.00% | 0.276 | 1.51 | 0.34 |
| `aishell2_u2pp_conformer_libtorch` | 200 / 200 | 1 | 18.89% | 100.23% | 100.00% | 0.126 | 1.49 | 0.14 |
| `librispeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 262.54% | 29.19% | 33.84% | 0.123 | 1.46 | 0.16 |
| `zipformer_zh_en` | 200 / 200 | 2 | 12.49% | 37.12% | 44.82% | 0.142 | 0.84 | 0.12 |

## 本地非 realtime：分段 / 整段识别

| 模型 | 成功 / 已测 | 成功但空文本 | 中文 CER | 英文 WER | 低音量英语 WER | RTF | 首字 s | 收尾 s |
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

## 在线：经 Portal 的已启用云端档案

| 档案 · 上游模型 | 成功 / 已测 | 成功但空文本 | 中文 CER | 英文 WER | 低音量英语 WER | RTF | 首字 s | 收尾 s |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `doubao` · `volc.seedasr.sauc.duration` | 200 / 200 | 0 | 5.28% | 6.22% | 6.68% | 1.145 | 1.98 | 0.97 |
| `ali` · `qwen-audio-3.1-asr-flash-streaming` | 192 / 200 | 0 | 8.82% | 7.89% | 8.14% | 1.049 | 1.70 | 0.34 |
| `soniox` · `stt-rt-v6` | 200 / 200 | 0 | 5.81% | 11.28% | 10.74% | 1.134 | 2.54 | 0.40 |
| `higgs` · `higgs-stt-3.1` | 176 / 200 | 0 | 17.62% | 14.66% | 13.28% | 1.314 | 11.68 | 0.90 |
| `openai` · `gpt-live-transcribe` | 199 / 200 | 0 | 9.71% | 6.87% | 6.83% | 1.303 | 2.76 | 1.03 |
| `OpenAITranscription` · `gpt-transcribe` | 198 / 200 | 0 | 6.45% | 8.07% | 8.21% | 1.269 | 12.77 | 2.05 |

豆包启用了二遍识别；Higgs 配置不返回采集中预览；`openai_file` 为整段提交。其余档案也按 Portal 实际返回的稳定文本评分。

- `ali` 请求失败分类：`UPSTREAM_ERROR` × 8

- `higgs` 请求失败分类：`UPSTREAM_ERROR` × 24

- `openai` 请求失败分类：`UPSTREAM_ERROR` × 1

- `OpenAITranscription` 请求失败分类：`UPSTREAM_ERROR` × 2

## 雷达图

每个模型独立一幅、各组共用轴刻度（中心 0，外圈 1，越外越好）。三个错误率轴绘制 `1 − 错误率`；速度、首字与收尾轴绘制 `1 / (1 + 原值)`（延迟用秒）；成功率为成功数 / 200，非空率为成功且有文本数 / 200。任一 CER/WER **超过** 100% 的模型整幅排除，恰好 100% 保留；未完成组不绘图。排除：`aishell2_u2pp_conformer_libtorch`、`librispeech_u2pp_conformer_libtorch`、`parakeet_tdt_v3`、`funasr_paraformer_en`。

### 本地 realtime：原生流式

![本地 realtime：原生流式雷达图](radar-realtime.svg)

### 本地非 realtime：分段 / 整段识别

![本地非 realtime：分段 / 整段识别雷达图](radar-segmented.svg)

### 在线：经 Portal 的已启用云端档案

![在线：经 Portal 的已启用云端档案雷达图](radar-online.svg)
