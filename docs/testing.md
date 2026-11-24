# OpenLocalASR testing requirements

**English** | [简体中文](testing.zh-CN.md)

Development/release acceptance follows this and [executable scenarios](../tests/functional/manifest.json). Run from this repository alone, without parent/other-product sources/interpreters.

## Repository-local tests

Use `--realtime` on `tests/functional/check_device_matrix.py` to pace WS PCM at recording speed and collect client-observed time to first non-empty text and finalization after `finish-task`. A successful socket connection or an intermediate event does not establish that the model is natively streaming. `tests/functional/score_fleurs.py --help` describes scoring a fresh prediction directory against the frozen manifest and low-volume subset; incomplete groups must not be ranked.

Protocol units: Python 3.10+. Real inference: Python 3.12. Use a browser for the model settings page.

```bash
python scripts/test.py list --suite core
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

setup creates protocol environment under .cache/functional/. Prepare real dependencies/weights separately in product-owned environments; substitutes cannot establish model acceptance. The app retains its runtime. Every run creates fresh test-results/functional/ logs/reports. `--case <ID>` selects one check, not product acceptance.

## Required coverage

| Layer                  | Checks                                                                                                                       |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| unit/core              | Catalog/download validation, safe extraction, session locks during loading/switching, auth/HTTP/WS/punctuation/error cleanup |
| UI                     | In a browser open `/settings`, test auth, list installed ASR models, activate two in succession and check readiness. |
| Native/install/service | CPU dependencies/health/auth, real model download, fixed public audio with nonempty correct finals; not-ready is not success |
| Performance            | Load time, fixed-audio RTF, first result/total time, accuracy, peak RSS; fixed threads/model hashes/punctuation              |

After matching builds:

```bash
python tests/check_container.py --image openlocalasr:test
```

## Result rules

- Failures nonzero; missing environments/dependencies/devices blocked, never passed.
- unittest skips mean incomplete/normally nonzero. Daily --allow-skips permits exit success, not full release acceptance.
- Simulation/synthetic audio verifies business/protocol behavior only, not real recognition/microphone/native input.
- Accept OS/CPU/desktop/input framework/install form separately; never copy platform passes.
- Recheck source/candidate after source/locks/resources change; old reports cannot replace current evidence.
- Temporary HOME/ports/configuration/databases/fictional keys only; no production data or user desktop/input-method restarts.

## Source GPU recognition check

For a source GPU smoke test, start FunASR as in the [user guide](user-guide.md#26-linux-x86-64-run-funasr-on-an-nvidia-gpu-from-source). With the same API key in a second shell, run this check on a known public 16 kHz mono PCM16 recording (up to 60 seconds):

```bash
.venv/bin/python tests/functional/check_real_audio.py test-results/sample.wav --expect 'known spoken phrase'
```

Set `--url` or `--model` for a non-default instance. Retain the worker's actual device log and the JSON output (audio hash, HTTP transcript, WS final, elapsed times). A matching phrase on both paths is a smoke check, not an accuracy benchmark.

`tests/functional/check_device_matrix.py --help` describes the real-model matrix. Supply the model root, English/Chinese WAVs, reference phrases, a new results directory and expected UUIDs in service-visible order. Run with `cpu`, `single`, a non-default ordinal, `all`, then a reordered list on two reserved cards. Use `--installed` inside the image. Check true CPU isolation separately with no devices mounted. `check_real_punctuation.py` uses the configured model directory and fails on rule fallback. WeNet libtorch GPU cells are unsupported, not GPU passes.

## Performance

The core suite checks quiet speech framing, silence, DC, packet-size independence and buffer limits without weights. For deployment acceptance, test a low-level real recording with a known phrase over both public protocols. Interrupt a live session, confirm its slot is released, submit digital silence and then the recording on the same service, and check final text, readiness and zero active sessions. Score empty outputs and failures against their full references; report request failures separately from CER/WER.

Fix machine/OS/interpreter/dependencies/input/resource hashes, threads, service configuration. Warm up, then interleave ≥5 baseline/candidate runs each. Keep raw samples/median/p95/error rate/peak memory. Functionality/accuracy must hold. Median >10% or p95 >15% regressions block no-regression claims pending investigation; noise/insufficient samples remain unconfirmed. Core duration is not user latency/real RTF. Measurements/baselines belong in test-results/, not old release state in source.

## Environment ownership

Commit reproducible Dockerfiles/Compose/scripts/locks. Exports/layers, VM disks/ISOs/snapshots, secrets/recordings/reports stay in .cache/ or test-results/. Clean only this run's processes/containers/volumes; isolate shared VMs from production data.

## Screenshot provenance

docs/images/linux-health.png: independent Linux amd64 source service/Chrome. windows-health.png: CPU ZIP under isolated Windows 11 amd64 Python 3.12/Edge. Both capture product **1.0**, with new ports/empty model directories, explicitly disabled startup model, real /health, browser zoom 200%. These remain capture-source versions, not 0.14.0 acceptance claims.

Both intentionally show unconfigured, distinguishing API liveness/model readiness. No fake ready or real weights. Windows test Python used app-local VC++ DLLs; captures do not certify system runtime installation/inference. Originals/scripts stay in test-results/; public images have no private paths/keys.
