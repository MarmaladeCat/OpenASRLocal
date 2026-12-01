"""Declared inference environments and the exact adapters they can host."""

PROFILES = {
    "funasr": {"title": "FunASR 1.4.16 · PyTorch 2.9.1", "adapters": ["funasr"],
               "modules": ["funasr"], "torch": True},
    "whisper": {"title": "faster-whisper 1.2.1 · CTranslate2 4.6.2",
                "adapters": ["faster-whisper"], "modules": ["faster_whisper"], "torch": False},
    "sherpa": {"title": "sherpa-onnx 2.0.3 · ONNX CPU", "adapters": ["sherpa-onnx"],
               "modules": ["sherpa_onnx"], "torch": False, "cpu_only": True},
    "qwen": {"title": "Qwen-ASR toolkit 0.0.6 · PyTorch 2.9.1", "adapters": ["qwen-asr"],
             "modules": ["qwen_asr"], "torch": True},
    "transformers": {"title": "Transformers 5.24.0 · PyTorch 2.9.1",
                     "adapters": ["parakeet", "qwen3_asr", "whisper", "qwen3_asr_0_6b",
                                  "voxtral_realtime", "nemotron_streaming", "vibevoice_asr"],
                     "modules": ["transformers", "torch", "torchaudio", "mistral_common"],
                     "torch": True},
    "funasr-nano": {"title": "Fun-ASR-Nano · FunASR 1.4.16 · Transformers 5.24.0",
                    "adapters": ["fun_asr_nano"], "modules": ["funasr", "transformers", "peft"],
                    "torch": True},
    "firered": {"title": "FireRedASR2-AED · pinned AED frontend · PyTorch 2.9.1",
                "adapters": ["firered_asr2"], "modules": ["fireredasr2s", "kaldi_native_fbank"],
                "torch": True, "supplement": "firered"},
    "wenet-python": {"title": "WeNet SenseVoice · pinned WeNet Python · PyTorch 2.9.1",
                     "adapters": ["python"], "modules": ["wenet", "torch", "torchaudio"],
                     "torch": True, "supplement": "wenet-python"},
    "wenet-native": {"title": "WeNet U2++ · LibTorch 2.2.0 · native CPU",
                     "adapters": ["libtorch"], "modules": ["openlocalasr_wenet_native"],
                     "torch": False, "cpu_only": True, "supplement": "wenet-native",
                       "platforms": [("linux", "x86_64"), ("linux", "aarch64"), ("win32", "x86_64")]},
}


def for_adapter(adapter):
    return next((name for name, profile in PROFILES.items() if adapter in profile["adapters"]), None)


def torch_requirements(recipe, index):
    channel = index.rstrip("/").rsplit("/", 1)[-1] if index else (
        "cpu" if recipe["device"] == "cpu" else "cu128")
    if channel in {"cu124", "cu128"} and recipe["device"] != "cuda":
        raise ValueError("selected PyTorch CUDA source requires the CUDA target device")
    if channel == "cpu" and recipe["device"] != "cpu":
        raise ValueError("selected CPU PyTorch source cannot create a CUDA environment")
    version = "2.6.0" if channel == "cu124" else "2.9.1"
    return ["torch==" + version, "torchaudio==" + version]


def supported(engine, target):
    profiles = PROFILES[engine].get("platforms")
    return not profiles or (target["os"], target["arch"]) in profiles


def title(engine, torch_index=""):
    value = PROFILES[engine]["title"]
    if PROFILES[engine]["torch"] and torch_index.rstrip("/").endswith("/cu124"):
        value = value.replace("2.9.1", "2.6.0")
    return value


def describe(engine, target, torch_index=""):
    if not engine:
        return {"name": "", "title": "Unregistered runtime", "supported": False}
    profile = PROFILES[engine]
    return {"name": engine, "title": title(engine, torch_index), "kind": "native" if engine == "wenet-native" else "python",
            "supported": supported(engine, target), "target": target,
            "devices": ["cpu"] if profile.get("cpu_only") else ["cpu", "cuda"],
            "supplement": profile.get("supplement", "")}
