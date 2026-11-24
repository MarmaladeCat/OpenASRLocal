"""Score a fresh FLEURS run against its frozen manifest. Never fill gaps with prior runs."""

import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from openlocalasr.domain.model_registry import BUILTINS, NATIVE_STREAMS


def units(text, locale):
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return (
        [c for c in text if c.isalnum()]
        if locale == "cmn_hans_cn"
        else re.findall(r"[^\W_]+(?:'[^\W_]+)*", text)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("manifest", "levels", "run", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument(
        "--probes",
        type=Path,
        nargs="*",
        default=[],
        help="Real-time-paced device matrix reports from this run",
    )
    args = parser.parse_args()
    manifest = {r["uid"]: r for r in json.loads(args.manifest.read_text())}
    quiet = {r["uid"] for r in json.loads(args.levels.read_text()) if r["ms_above_gate"] < 260}
    rows = []
    ct = {}
    for spec in BUILTINS:
        file = args.run / (spec.name + ".jsonl")
        samples = (
            [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []
        )
        if len(samples) != len(manifest):
            if spec.task == "asr":
                rows.append(
                    {
                        "model": spec.name,
                        "mode": "native" if spec.runtime in NATIVE_STREAMS else "segmented",
                        "count": len(samples),
                    }
                )
            continue
        if {s["uid"] for s in samples} != set(manifest):
            raise ValueError(f"Unexpected UID set: {spec.name}")
        if spec.task != "asr":
            for locale in ("cmn_hans_cn", "en_us"):
                group = [s for s in samples if s["locale"] == locale]
                tp, pred, ref = (
                    sum(s[k] for s in group) for k in ("tp", "prediction", "reference")
                )
                ct[locale] = {"f1": 2 * tp / (pred + ref), "ok": sum(s["ok"] for s in group)}
            continue
        row = {
            "model": spec.name,
            "mode": "native" if spec.runtime in NATIVE_STREAMS else "segmented",
            "count": len(samples),
            "device": ",".join(sorted({s["device"] for s in samples})),
            "http_ok": sum(s["ok"] for s in samples),
            "empty": sum(s["ok"] and not s["text"].strip() for s in samples),
        }
        totals = {k: [0, 0] for k in ("CER", "WER", "quiet_WER")}
        for sample in samples:
            r = manifest[sample["uid"]]
            if sample["model"] != spec.name or sample["sha256"] != r["sha256"]:
                raise ValueError(f"Model/audio mismatch: {sample['uid']}")
            ref = units(r["ref"], r["locale"])
            err = Levenshtein.distance(
                ref, units(sample["text"] if sample["ok"] else "", r["locale"])
            )
            keys = ["CER" if r["locale"] == "cmn_hans_cn" else "WER"]
            if r["uid"] in quiet:
                keys.append("quiet_WER")
            for k in keys:
                totals[k][0] += err
                totals[k][1] += len(ref)
        row.update({k: e / n for k, (e, n) in totals.items()})
        row["RTF"] = sum(s["elapsed"] for s in samples) / sum(
            r["seconds"] for r in manifest.values()
        )
        rows.append(row)
    probes = {}
    for path in args.probes:
        for result in json.loads(path.read_text()):
            if result["status"] != "passed":
                continue
            sample = result["samples"][0]
            if sample.get("realtime_paced"):
                probes[result["model"]] = sample
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "metrics.json").write_text(
        json.dumps(
            {
                "manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
                "asr": rows,
                "punctuation": ct,
                "paced_ws": probes,
            },
            indent=2,
        )
    )
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "model",
            "mode",
            "count",
            "device",
            "http_ok",
            "empty",
            "CER",
            "WER",
            "quiet_WER",
            "RTF",
        ],
    )
    writer.writeheader()
    writer.writerows(rows)
    (args.out / "metrics.csv").write_text(buf.getvalue())
    lines = [
        "# FLEURS · 全模型复测",
        "",
        "同一批普通话、美国英语各 100 条。按编辑距离总和 / 参考单位总和计算错误率；失败按空转写计错。低音量组是同一批英语中的 60 条原音量录音。RTF 为总请求耗时 / 总音频时长（不含启动），不同模型可能同时占用宿主资源。未跑满的模型不报告准确率。",
        "",
        "| 模型 | 实时方式 | 成功 / 已测 | 空文本 | 中文 CER | 英文 WER | 低音量英语 WER | RTF |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        mode = "原生流式" if r["mode"] == "native" else "分段"
        values = [
            f"`{r['model']}`",
            mode,
            f"{r.get('http_ok', '—')} / {r['count']}",
            str(r.get("empty", "—")),
        ]
        values.extend(f"{r[k]:.2%}" if k in r else "—" for k in ("CER", "WER", "quiet_WER"))
        values.append(f"{r['RTF']:.3f}" if "RTF" in r else "—")
        lines.append("| " + " | ".join(values) + " |")
    if ct:
        lines.extend(
            [
                "",
                f"辅助 CT 标点 F1：普通话 {ct['cmn_hans_cn']['f1']:.2%}，英语 {ct['en_us']['f1']:.2%}（以去标点的参考文本为输入）。",
            ]
        )
    if probes:
        lines.extend(
            [
                "",
                "## 按真实语速送入的 WebSocket 录音",
                "",
                "每模型一段已知短语：优先普通话，英文专用模型用英语。首字为客户端首次收到非空文字；定稿延迟从发出 finish-task 到最后定稿。单条观测，不是 P50/P95。分段模型也可产生中间文本。",
                "",
                "| 模型 | 音频秒数 | 首字（秒） | 定稿延迟（秒） | 中间结果数 |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for model, sample in probes.items():
            lines.append(
                f"| `{model}` | {sample['audio_seconds']:.2f} | {sample['first_text_s']:.2f} | {sample['final_after_finish_s']:.2f} | {sample['ws_partials']} |"
            )
    (args.out / "REPORT.zh-CN.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
