"""模型描述与运行时解耦：新增 FunASR 模型只需登记仓库，无需修改 HTTP/WS 协议。"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL = "funasr_sensevoice_small"


@dataclass(frozen=True)
class ModelSpec:
    name: str
    title: str
    description: str
    runtime: str
    repository: str = ""
    task: str = "asr"
    revision: str = "master"


BUILTINS = [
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
