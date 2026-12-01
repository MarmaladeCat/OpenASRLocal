"""Human-readable model information; language support is not a benchmark claim."""

from .deployments import capabilities
from .model_registry import NATIVE_STREAMS

QWEN_LANGUAGES = "zh en yue ar de fr es pt id it ko ru th vi ja tr hi ms nl sv da fi pl cs fil fa el hu mk ro".split()
PARAKEET_LANGUAGES = "bg hr cs da nl en et fi fr de el hu it lv lt mt pl pt ro sk sl es sv ru uk".split()
VOXTRAL_LANGUAGES = "ar de en es fr hi it nl pt zh ja ko ru".split()
# Whisper's multilingual tokenizer language set, including Cantonese in large-v3.
WHISPER_LANGUAGES = (
    "en zh de es ru ko fr ja pt tr pl ca nl ar sv it id hi fi vi he uk el ms cs ro da "
    "hu ta no th ur hr bg lt la mi ml cy sk te fa lv bn sr az sl kn et mk br eu is hy "
    "ne mn bs kk sq sw gl mr pa si km sn yo so af oc ka be tg sd gu am yi lo uz fo ht "
    "ps tk nn mt sa lb my bo tl mg as tt haw ln ha ba jw su"
).split()


def languages(spec):
    name = spec.name
    if name == "vibevoice_asr":
        return {"codes": ("en zh es pt de ja ko fr ru id sv it he nl pl no tr th ar hu ca cs da "
                          "fa af hi fi et aa el ro vi bg is sl sk lt sw uk kl lv hr ne sr tl yi "
                          "ms ur mn hy jv").split(), "complete": True}
    if name == "nemotron_streaming":
        return {"codes": ("en es fr it pt nl de tr ru ar hi ja ko vi uk pl sv cs nb da bg fi "
                          "hr sk zh hu ro et").split(), "complete": True,
                "locales": ("en-US en-GB es-US es-ES fr-FR fr-CA it-IT pt-BR pt-PT nl-NL "
                            "de-DE tr-TR ru-RU ar-AR hi-IN ja-JP ko-KR vi-VN uk-UA pl-PL sv-SE "
                            "cs-CZ nb-NO da-DK bg-BG fi-FI hr-HR sk-SK zh-CN hu-HU ro-RO et-EE").split(),
                "note": {"zh": "28 种语言、32 个开箱可用的地区变体；希腊语、立陶宛语、拉脱维亚语、马耳他语、斯洛文尼亚语、希伯来语、泰语和新挪威语需另行微调。",
                         "en": "28 languages, 32 out-of-box locales. Greek, Lithuanian, Latvian, Maltese, Slovenian, Hebrew, Thai and Nynorsk require fine-tuning."}}
    if name.startswith("qwen3"):
        return {"codes": QWEN_LANGUAGES, "complete": True,
                "note": {"zh": "另支持 22 种中文方言；本适配器使用分段识别。",
                         "en": "Also supports 22 Chinese dialects; this adapter uses segmented inference."}}
    if name == "parakeet_tdt_v3":
        return {"codes": PARAKEET_LANGUAGES, "complete": True}
    if name == "voxtral_realtime":
        return {"codes": VOXTRAL_LANGUAGES, "complete": True}
    if "whisper" in name:
        return {"codes": WHISPER_LANGUAGES + (["yue"] if "large" in name else []), "complete": True}
    known = {
        "sensevoice_small": ["zh", "en", "yue", "ja", "ko"],
        "funasr_sensevoice_small": ["zh", "en", "yue", "ja", "ko"],
        "fun_asr_nano": ["zh", "en", "ja"],
        "firered_asr2": ["zh", "en"],
        "zipformer_zh_en": ["zh", "en"],
        "funasr_paraformer_en": ["en"],
        "librispeech_u2pp_conformer_libtorch": ["en"],
        "funasr_paraformer_zh": ["zh"],
        "funasr_seaco_paraformer": ["zh"],
        "funasr_ct_punc": ["zh", "en"],
        "wenetspeech_u2pp_conformer_libtorch": ["zh"],
        "sos5537_wenetspeech_u2pp_conformer_libtorch": ["zh"],
        "aishell2_u2pp_conformer_libtorch": ["zh"],
    }
    if name in known:
        return {"codes": known[name], "complete": True}
    # Upstream's advertised language count is not an enumerated, verified list.
    return {"codes": [], "complete": False,
            "note": {"zh": "完整支持语言清单需以该固定版本上游模型说明为准。",
                     "en": "Refer to the pinned upstream model card for its complete language list."}}


def presentation(spec):
    category = ("auxiliary" if spec.task != "asr" else
                "realtime" if spec.runtime in NATIVE_STREAMS else "segmented")
    return {"category": category, "languages": languages(spec),
            "capabilities": capabilities(spec) if spec.task == "asr" else {},
            "model_card": (f"https://huggingface.co/{spec.repository}/tree/{spec.revision}"
                           if spec.repository and (spec.source == "huggingface" or spec.runtime != "funasr")
                           else f"https://modelscope.cn/models/{spec.repository}" if spec.repository else
                           "https://github.com/wenet-e2e/wenet")}
