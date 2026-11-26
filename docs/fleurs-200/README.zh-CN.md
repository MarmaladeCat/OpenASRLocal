# FLEURS · 本地与在线模型评分

[English](README.md) | **简体中文**

本地评测：**2026-11-26（UTC+08:00）** · 23 个 ASR 适配项，4,600 / 4,600 次请求成功，其中 42 次空转写已计入错误率。在线参考仍为 **2026-11-25** 的历史结果，本次未重测。[完整指标 CSV](metrics.csv) · [汇总 JSON](metrics.json)。

普通话、美国英语各 100 条；低音量组是其中 60 条英语原录音。各模型使用同一份 [FLEURS](https://huggingface.co/datasets/google/fleurs) 样本清单，其 SHA-256 见汇总 JSON。CER/WER 按编辑距离总和除以参考单位总和计算，越低越好；成功但空文本、失败请求都按空转写计错。未跑满 200 条不报告准确率。归一化沿用原评测：Unicode NFKC、大小写折叠，无简繁转换。

## 模型 ID、来源与覆盖范围

- 目录中全部 23 个 ASR 模型 ID 分别实测。`qwen3_asr_0_6b` 和 `qwen3_asr_1_7b` 使用原生 Transformers 权重（[0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf/tree/7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c)、[1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf/tree/bcd2b5b7f32b480ab5790554cfa8347f246a14f3)）；`qwen3_asr_06b` 和 `qwen3_asr_17b` 使用原始工具包格式（[0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B/tree/5eb144179a02acc5e5ba31e748d22b0cf3e303b0)、[1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B/tree/7278e1e70fe206f11671096ffdd38061171dd6e5)）。四项各有本轮独立预测，不互用成绩。

- Whisper Small、Large-v3 和 Large-v3-turbo 是不同模型。Small、Large-v3 使用固定版本的 CTranslate2 转换权重：[Systran/Small `536b0662`](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)、[Systran/Large-v3 `edaa852e`](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478)。

## 硬件与执行方式

Linux x86-64、双路 Intel Xeon Silver 4216、NVIDIA GeForce RTX 3090 24 GB；Python 3.12.13，每副本 3 个 CPU 线程。四个 WeNet LibTorch 模型和 Zipformer 使用 CPU，其余适配项使用单张 GPU。每条执行队列内部串行，CPU、主要 GPU 和工具包 Qwen 的 GPU 队列可能重叠，宿主机为共享环境。耗时是实测观测，不构成受控的性能无回退结论。

JSON 记录各适配器实际引擎版本。目录 Transformers 模型使用 Transformers 5.24.0；工具包 Qwen 在独立环境中使用 qwen-asr 0.0.6 和 Transformers 4.57.6；Whisper Small/Large-v3 使用 faster-whisper 1.2.1、CTranslate2 4.6.2。Zipformer 沿用原语料测试的贪心解码权重，不带可选热词词表。语料识别不传参考文本、热词或指定语言，关闭自动标点。

每个部署先完成 1 次合成预热及 3 次合成计时推理，再发送语料请求；这些测速不计入下表语料 RTF。CT 标点模型另用同一批 200 条参考文本、去除标点后单独评分：200 / 200 次成功，普通话标点 F1 **73.06%**，英语 **68.66%**。这是文本标点评分，不是语音识别准确率。

## 指标如何比较

本地准确率和 RTF 来自完整 WAV 的 HTTP 请求；RTF = 全部请求墙钟耗时 / 全部音频时长，不含模型加载。是否 realtime 指 WS 解码是否按块更新模型状态，而非是否支持 WebSocket。本地首字与收尾来自另一次按真实语速发送的单条已知短语（中文约 5 秒 / 英文专用模型约 11 秒），不是语料集分位数。23 项 HTTP/WS 短语检查全部通过；Whisper Small 按其繁体写法显式检查，语料评分仍不做简繁转换。

在线使用相同 WAV 的未改动 PCM、相同参考文本和评分函数。每条录音单独建立显式指定档案的会话，以 200 ms 一块按真实语速上传，只拼接稳定定稿。在线 RTF 包括建连、实时上传和定稿，**不可与本地整段 HTTP RTF 直接排名**。在线首字为开始送音到首次非空文本，取有文本的成功会话中位数；收尾为发出 `audio.end` 到成功终态的中位数。使用部署现有设置，不向上游提供参考文本。

## 本地 realtime：原生流式

| 模型 | 成功 / 已测 | 成功但空文本 | 中文 CER | 英文 WER | 低音量英语 WER | RTF | 首字 s | 收尾 s |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `voxtral_realtime` | 200 / 200 | 1 | 8.69% | 6.13% | 6.22% | 0.938 | 1.60 | 1.41 |
| `nemotron_streaming` | 200 / 200 | 0 | 20.58% | 9.70% | 11.05% | 0.039 | 1.20 | 0.15 |
| `wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.34% | 100.00% | 100.00% | 0.124 | 1.47 | 0.21 |
| `sos5537_wenetspeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 13.39% | 100.00% | 100.00% | 0.308 | 1.54 | 0.41 |
| `aishell2_u2pp_conformer_libtorch` | 200 / 200 | 1 | 18.89% | 100.23% | 100.00% | 0.131 | 1.46 | 0.14 |
| `librispeech_u2pp_conformer_libtorch` | 200 / 200 | 0 | 262.54% | 29.19% | 33.84% | 0.124 | 1.46 | 0.20 |
| `zipformer_zh_en` | 200 / 200 | 2 | 12.49% | 37.12% | 44.82% | 0.156 | 0.88 | 0.12 |

## 本地非 realtime：分段 / 整段识别

| 模型 | 成功 / 已测 | 成功但空文本 | 中文 CER | 英文 WER | 低音量英语 WER | RTF | 首字 s | 收尾 s |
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

## 在线：历史 Portal 云端档案 · 2026-11-25

这六个档案未随本地模型重测，保留的历史评测为 1,165 / 1,200 次请求成功。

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
