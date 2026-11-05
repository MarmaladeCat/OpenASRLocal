# OpenLocalASR functional tests

**English** | [简体中文](README.zh-CN.md)

[manifest.json](manifest.json) defines two scenario groups; [requirements.txt](requirements.txt) installs HTTP/WS dependencies only.

- service-startup: real CLI startup/restart, health/key/empty-model directory/invalid management. Management availability is not model readiness; no weight download. On Windows reap venv launcher/children, verify port closure before restart, never reuse leftovers as a pass.
- recognition-protocol: real HTTP whole-audio/WS synthetic streaming, authentication, partial/final ordering, session cleanup. Internal workers are simulated, not real quality evidence.

From product root, Python 3.10+:

```bash
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

Entry creates product venv/requirements and src/tests paths. Direct check_service.py debugging uses the same interpreter, which launches product source. Both groups support Linux/ARM64/Windows; no independent desktop UI.

Environments/downloads: .cache/. Test models/logs: test-results/. Neither enters Git. Real models use Python 3.12, [development preparation](../../docs/development.md), examples/transcribe.py, fixed audio, and explicit model directories to avoid duplicate weights. See [testing](../../docs/testing.md) for full scope/performance.
