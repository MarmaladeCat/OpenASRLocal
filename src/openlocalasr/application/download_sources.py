"""Public source presets. No user-supplied target is ever latency-probed."""

PYPI_SOURCES = {
    "official": ("PyPI", "PyPI", "https://pypi.org/simple"),
    "tsinghua": ("清华大学", "Tsinghua", "https://pypi.tuna.tsinghua.edu.cn/simple"),
    "sjtu": ("上海交通大学", "SJTU", "https://mirrors.sjtug.sjtu.edu.cn/pypi/web/simple"),
    "sdu": ("山东大学", "Shandong University", "https://mirrors.sdu.edu.cn/pypi/simple"),
    "ustc": ("中国科学技术大学", "USTC", "https://mirrors.ustc.edu.cn/pypi/simple"),
    "bfsu": ("北京外国语大学", "BFSU", "https://mirrors.bfsu.edu.cn/pypi/web/simple"),
    "aliyun": ("阿里云", "Aliyun", "https://mirrors.aliyun.com/pypi/simple"),
}
HF_SOURCES = {
    "official": ("Hugging Face", "Hugging Face", "https://huggingface.co"),
    "hf-mirror": ("HF-Mirror.com · 社区", "HF-Mirror.com · Community", "https://hf-mirror.com"),
    "hf-mirror-net": ("HF-Mirror.net · 社区", "HF-Mirror.net · Community", "https://hf-mirror.net"),
}
SOURCES = {"pypi": PYPI_SOURCES, "hf": HF_SOURCES}


def public_sources():
    return {group: [{"id": key, "zh": zh, "en": en, "url": url}
                    for key, (zh, en, url) in rows.items()] for group, rows in SOURCES.items()}
