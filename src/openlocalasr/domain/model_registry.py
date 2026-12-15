"""模型描述与运行时解耦：新增 FunASR 模型只需登记仓库，无需修改 HTTP/WS 协议。"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL = "funasr_sensevoice_small"
# Keep the exact checkpoint, runtime, and directory for existing installations.
# These models are addressable by ID, but are not new catalog choices.
LEGACY_MODELS = {"qwen3_asr_0_6b": "qwen3_asr_06b"}
ASSETS = json.loads(Path(__file__).with_name("asr_assets.json").read_text(encoding="utf-8"))
NATIVE_STREAMS = {"libtorch", "sherpa-onnx", "zipformer_zh_en", "voxtral_realtime", "nemotron_streaming"}


# Only inference assets from these pinned upstream Transformers checkpoints.
# Do not download alternate quantizations, NeMo archives or repository code.
@dataclass(frozen=True)
class Checkpoint:
    files: tuple[str, ...]
    weight_bytes: int
    sha256: str


_COMMON = ("config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json")
CHECKPOINTS = {
    "parakeet": Checkpoint(
        (*_COMMON, "processor_config.json"),
        2508311120,
        "3a2026366188c8c68598edbbff92f8d11590a08e0ae2e6775544e7b07d6a5e11",
    ),
    "qwen3_asr": Checkpoint(
        (*_COMMON, "processor_config.json", "chat_template.jinja"),
        4076193080,
        "2db53c7d81bd9b8cbc6a074e89be2c968a0d373fb4ee68bb1b1e14f7042dfee1",
    ),
    "whisper": Checkpoint(
        (
            *_COMMON,
            "preprocessor_config.json",
            "added_tokens.json",
            "merges.txt",
            "normalizer.json",
            "special_tokens_map.json",
            "vocab.json",
        ),
        1617824864,
        "542566a422ae4f3fd23f1ba11add198fca01bbf82e66e6a2857b3f608b1eb9d1",
    ),
}


@dataclass(frozen=True)
class ModelSpec:
    name: str
    title: str
    description: str
    runtime: str
    repository: str = ""
    task: str = "asr"
    revision: str = "master"
    source: str = "modelscope"
    files: tuple = ()


BUILTINS = [
    *(
        ModelSpec(
            name,
            title,
            description,
            name,
            ASSETS[name]["repository"],
            revision=ASSETS[name]["revision"],
        )
        for name, title, description in (
            ("voxtral_realtime", "Mistral Voxtral Mini 4B Realtime", "中 / 英等 13 种语言"),
            ("firered_asr2", "FireRedASR2-AED", "普通话 / 方言 / 英语"),
            ("qwen3_asr_0_6b", "Qwen3-ASR 0.6B · Transformers (legacy)", "中 / 英等多语种 · 兼容旧版"),
            ("nemotron_streaming", "NVIDIA Nemotron 3.5 ASR Streaming 0.6B", "中 / 英等多语种"),
            ("fun_asr_nano", "Fun-ASR-Nano-2512", "中文 / 英文 / 日文"),
            ("vibevoice_asr", "Microsoft VibeVoice-ASR", "多语种 · 原语转写"),
        )
    ),
    ModelSpec(
        "parakeet_tdt_v3",
        "NVIDIA Parakeet TDT 0.6B v3",
        "25 种欧洲语言 · 含英文，不含中文",
        "parakeet",
        "nvidia/parakeet-tdt-0.6b-v3",
        revision="541d1f99c6b0c3cd0b11a95167540bb8edefd82b",
    ),
    ModelSpec(
        "qwen3_asr_1_7b",
        "Qwen3-ASR 1.7B",
        "中 / 英等多语种 · 自动检测",
        "qwen3_asr",
        "Qwen/Qwen3-ASR-1.7B-hf",
        revision="bcd2b5b7f32b480ab5790554cfa8347f246a14f3",
    ),
    ModelSpec(
        "whisper_large_v3_turbo",
        "OpenAI Whisper large-v3-turbo",
        "中 / 英等多语种 · 原语转写",
        "whisper",
        "openai/whisper-large-v3-turbo",
        revision="41f01f3fe87f28c78e2fbf8b568835947dd65ed9",
    ),
    ModelSpec("sensevoice_small", "SenseVoice Small · WeNet", "中 / 英 / 粤 / 日 / 韩", "python"),
    ModelSpec(
        "wenetspeech_u2pp_conformer_libtorch",
        "WeNet WenetSpeech · 量化",
        "中文 · CPU 流式识别",
        "libtorch",
    ),
    ModelSpec(
        "sos5537_wenetspeech_u2pp_conformer_libtorch",
        "WeNet WenetSpeech · 完整版",
        "中文 · 完整浮点权重",
        "libtorch",
    ),
    ModelSpec(
        "aishell2_u2pp_conformer_libtorch", "WeNet AISHELL-2", "中文朗读 · 流式识别", "libtorch"
    ),
    ModelSpec(
        "librispeech_u2pp_conformer_libtorch", "WeNet LibriSpeech", "英文 · 流式识别", "libtorch"
    ),
    ModelSpec(
        "funasr_paraformer_zh",
        "FunASR Paraformer · 中文",
        "中文通用识别 · 分段预览",
        "funasr",
        "iic/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
    ),
    ModelSpec(
        "funasr_paraformer_en",
        "FunASR Paraformer · 英文",
        "英文识别 · 分段预览",
        "funasr",
        "iic/speech_paraformer_asr-en-16k-vocab4199-pytorch",
    ),
    ModelSpec(
        "funasr_seaco_paraformer",
        "FunASR SeACo-Paraformer",
        "中文上下文增强识别 · 分段预览",
        "funasr",
        "iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
    ),
    ModelSpec(
        "funasr_sensevoice_small",
        "FunASR SenseVoice Small",
        "多语种 · FunASR 原生推理",
        "funasr",
        "iic/SenseVoiceSmall",
    ),
    ModelSpec(
        "funasr_ct_punc",
        "FunASR CT-Transformer · 自动标点",
        "为所有识别模型补全句中逗号和句末标点",
        "funasr",
        "iic/punc_ct-transformer_zh-cn-common-vocab272727-pytorch",
        "punctuation",
    ),
]

BUILTINS += [
    ModelSpec("whisper_small", "Whisper Small", "Multilingual · CPU INT8 / CUDA",
              "faster-whisper", "Systran/faster-whisper-small",
              revision="536b0662742c02347bc0e980a01041f333bce120", source="huggingface",
              files=("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")),
    ModelSpec("whisper_large_v3", "Whisper Large v3", "Multilingual · CUDA recommended",
              "faster-whisper", "Systran/faster-whisper-large-v3",
              revision="edaa852ec7e145841d8ffdb056a99866b5f0a478", source="huggingface",
              files=("config.json", "model.bin", "preprocessor_config.json",
                     "tokenizer.json", "vocabulary.json")),
    ModelSpec("zipformer_zh_en", "Streaming Zipformer Chinese/English",
              "Native streaming · decoder hotwords", "sherpa-onnx",
              "csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20",
              revision="98590b7ed6443e77b714204da2757d75e1a642f4", source="huggingface",
              files=("encoder-epoch-99-avg-1.onnx", "decoder-epoch-99-avg-1.onnx",
                     "joiner-epoch-99-avg-1.onnx", "tokens.txt", "bpe.vocab", "bpe.model")),
    ModelSpec("qwen3_asr_06b", "Qwen3-ASR 0.6B", "Multilingual · context keywords",
              "qwen-asr", "Qwen/Qwen3-ASR-0.6B",
              revision="5eb144179a02acc5e5ba31e748d22b0cf3e303b0", source="huggingface"),
    ModelSpec("qwen3_asr_17b", "Qwen3-ASR 1.7B", "Multilingual · CUDA recommended",
              "qwen-asr", "Qwen/Qwen3-ASR-1.7B",
              revision="7278e1e70fe206f11671096ffdd38061171dd6e5", source="huggingface"),
]


def check_model_selection(names):
    for legacy, current in LEGACY_MODELS.items():
        if legacy in names and current in names:
            raise ValueError(f"select only one model format: {current} or legacy {legacy}")


def load_catalog(models_dir):
    result = {spec.name: spec for spec in BUILTINS}
    path = Path(models_dir) / "catalog.json"
    if not path.is_file():
        return result
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("models/catalog.json 必须是模型描述数组")
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("自定义模型描述必须是对象")
        name, repository = item.get("name", ""), item.get("repository", "")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", name):
            raise ValueError("自定义模型名称只能包含字母、数字、下划线和连字符")
        if name in result:
            raise ValueError("自定义模型名称重复：" + name)
        if not isinstance(repository, str) or not re.fullmatch(r"[\w-]+/[\w.-]+", repository):
            raise ValueError("FunASR 仓库格式应为组织/模型名称")
        if item.get("runtime", "funasr") != "funasr" or item.get("task", "asr") != "asr":
            raise ValueError("自定义目录目前支持 FunASR 音频识别模型")
        revision = item.get("revision", "master")
        if not isinstance(revision, str) or not re.fullmatch(r"[\w.-]+", revision):
            raise ValueError("无效的模型版本")
        result[name] = ModelSpec(
            name,
            str(item.get("title", name)),
            str(item.get("description", repository)),
            "funasr",
            repository,
            revision=revision,
        )
    return result
