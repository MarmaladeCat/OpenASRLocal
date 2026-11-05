"""识别文字的自动标点：优先使用 TorchScript 模型，不可用时回退到离线规则。

Two engines are provided:

* ``model`` - the WeNet punctuation model (TorchScript ``PuncModel``) driven
  character by character. The model predicts one of {none, ，, 。, ？, ！}
  after every character of a CJK run. Used when torch and the model files
  are available (``PUNCTUATOR_MODEL`` / ``PUNCTUATOR_UNITS``).
* ``rule``  - a small offline heuristic engine used as a fallback so the
  feature always works.

The public entry point is :func:`punctuate`.
"""

import os
import re
import threading

from ..runtimes.punctuation_runtime import funasr_punctuation

QUESTION_ENDINGS = ("吗", "呢")
QUESTION_STARTS = (
    "为什么",
    "怎么",
    "如何",
    "是否",
    "多少",
    "哪",
    "谁",
    "什么",
    "何时",
    "几点",
)
END_MARKS = "。！？!?…"
SOFT_MARKS = "，,、；;：:"
MODEL_MARKS = {2: "，", 3: "。", 4: "？", 5: "！"}
MODEL_CONFIDENCE = 0.5
MIN_MODEL_RUN = 4

_lock = threading.Lock()
_model = None
_vocab = None
_model_failed = False

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")


def _load_model():
    """首次使用时加载模型和词表；用锁避免多个识别会话重复加载。"""
    global _model, _vocab, _model_failed
    if _model is not None or _model_failed:
        return _model
    with _lock:
        if _model is not None or _model_failed:
            return _model
        model_path = os.environ.get("PUNCTUATOR_MODEL", "")
        units_path = os.environ.get("PUNCTUATOR_UNITS", "")
        if not model_path or not os.path.isfile(model_path) or not os.path.isfile(units_path):
            _model_failed = True
            return None
        try:
            import torch  # type: ignore

            vocab = {}
            with open(units_path, "r", encoding="utf-8") as handle:
                for line in handle:
                    parts = line.rstrip("\n").split(" ")
                    if len(parts) >= 2:
                        try:
                            vocab[parts[0]] = int(parts[1])
                        except ValueError:
                            continue
            model = torch.jit.load(model_path, map_location="cpu")
            model.eval()
            _vocab = vocab
            _model = model
        except Exception as error:  # pragma: no cover - depends on image
            print("[control] punctuation model unavailable:", error, flush=True)
            _model_failed = True
            _model = None
        return _model


def _model_punctuate_run(run, soften_inner_period=True):
    """Punctuates a single CJK run; returns None when the model is missing."""
    model = _load_model()
    if model is None or _vocab is None:
        return None
    if len(run) < MIN_MODEL_RUN:
        return run
    try:
        import torch  # type: ignore

        ids = [_vocab.get(char, 0) for char in run]
        tensor = torch.tensor([ids], dtype=torch.long)
        lengths = torch.tensor([len(ids)], dtype=torch.long)
        log_probs, _mask = model(tensor, lengths)
        probs = log_probs.exp()[0]
        classes = probs.argmax(-1).tolist()
        out = []
        for index, char in enumerate(run):
            out.append(char)
            if index == len(run) - 1:
                continue  # the caller decides the trailing mark
            mark = MODEL_MARKS.get(classes[index])
            if mark is not None and probs[index][classes[index]].item() >= MODEL_CONFIDENCE:
                # An exclamation mark inside a run is almost always a model
                # quirk; downgrade it to a comma. Periods inside a run are also
                # downgraded when the user prefers fewer full stops.
                if mark == "！":
                    mark = "，"
                elif mark == "。" and soften_inner_period:
                    mark = "，"
                out.append(mark)
        return "".join(out)
    except Exception:
        return None


def _dispatch_model(text, soften_inner_period=True):
    """Punctuates all CJK runs of ``text``; ASCII runs are left untouched.

    Returns ``None`` when the model is unavailable so the caller can fall
    back to the rule engine.
    """
    pieces = []
    last = 0
    for match in CJK_RE.finditer(text):
        pieces.append(text[last : match.start()])
        result = _model_punctuate_run(match.group(0), soften_inner_period)
        if result is None:
            return None
        pieces.append(result)
        last = match.end()
    pieces.append(text[last:])
    return "".join(pieces)


def _is_question(text):
    stripped = text.strip()
    if stripped.endswith(QUESTION_ENDINGS):
        return True
    return any(stripped.startswith(word) for word in QUESTION_STARTS)


def rule_punctuate(text, boundary):
    """Offline heuristic punctuation for the trailing mark."""
    value = (text or "").strip()
    if value == "":
        return value
    if value[-1] in END_MARKS + SOFT_MARKS:
        return value
    if boundary == "continue":
        return value + "，"
    if _is_question(value):
        return value + "？"
    return value + "。"


def apply_trailing(text, boundary="end", end_mark="auto"):
    """Adds the trailing mark according to the user preference."""
    value = (text or "").strip()
    if value == "":
        return value
    # 识别或标点模型可能已补句号；短停顿应转为逗号，而不是把每段都当成句尾。
    if boundary == "continue":
        if value[-1] in "！？!?…":
            return value
        return value.rstrip("。，,.、；;：:") + "，"
    if end_mark == "none":
        return value.rstrip("。，,.！？!?")
    if value[-1] in "。！？!?…":
        return value
    value = value.rstrip("，,、；;：:")
    if end_mark == "period":
        return value + "。"
    if _is_question(value):
        return value + "？"
    return value + "。"


def punctuate(text, boundary="end", engine="auto", soften_inner_period=True, end_mark="auto"):
    """Returns ``{"text": ..., "engine": ...}``."""
    value = (text or "").strip()
    if value == "":
        return {"text": value, "engine": "none"}
    if end_mark not in ("auto", "period", "none"):
        end_mark = "auto"

    if engine in ("auto", "model"):
        internal = funasr_punctuation.punctuate(value)
        if internal is not None:
            if soften_inner_period:
                internal = re.sub(r"。(?!\s*$)", "，", internal)
            return {"text": apply_trailing(internal, boundary, end_mark), "engine": "funasr-ct"}
        internal = _dispatch_model(value, soften_inner_period)
        if internal is not None:
            return {"text": apply_trailing(internal, boundary, end_mark), "engine": "model"}
        if engine == "model":
            return {"text": apply_trailing(value, boundary, end_mark), "engine": "rule"}

    return {"text": apply_trailing(value, boundary, end_mark), "engine": "rule"}
