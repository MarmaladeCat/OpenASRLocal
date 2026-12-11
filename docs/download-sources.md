# Download sources and latency

**English** | [简体中文](download-sources.zh-CN.md)

Both download interfaces use the same presets and task-local network settings.
New installations default to **Direct**, without process proxy variables. Explicit proxy settings
remain active for the current run; the environment-proxy choice persists. Proxy addresses and
credentials remain in memory only; after restarting, select and re-enter an explicit proxy.
Existing tasks and retries retain their source
snapshots. Review basic settings, sources, connection mode and output directory before creating
a task; selecting models in LocalASR opens that same editable wizard.

## Presets and maintainer references

PyPI offers seven choices, plus Custom:

- Official: `https://pypi.org/simple` — [PyPI index API](https://docs.pypi.org/api/index-api/).
- Tsinghua: `https://pypi.tuna.tsinghua.edu.cn/simple` —
  [TUNA instructions](https://mirrors.tuna.tsinghua.edu.cn/help/pypi/).
- Shanghai Jiao Tong: `https://mirrors.sjtug.sjtu.edu.cn/pypi/web/simple` —
  [SJTUG instructions](https://mirrors.sjtug.sjtu.edu.cn/docs/pypi-packages/).
- Shandong University: `https://mirrors.sdu.edu.cn/pypi/simple` —
  [SDU instructions](https://mirrors.sdu.edu.cn/help/pypi).
- USTC: `https://mirrors.ustc.edu.cn/pypi/simple` —
  [USTC instructions](https://mirrors.ustc.edu.cn/help/pypi.html). Uncached files may redirect to TUNA.
- BFSU: `https://mirrors.bfsu.edu.cn/pypi/web/simple` —
  [BFSU instructions](https://mirrors.bfsu.edu.cn/help/pypi/).
- Aliyun: `https://mirrors.aliyun.com/pypi/simple` —
  [Aliyun instructions](https://developer.aliyun.com/mirror/pypi/).

Hugging Face offers the official `https://huggingface.co`, two independent community gateways
and Custom:

- `https://hf-mirror.com` — [operator's HF_ENDPOINT instructions](https://hf-mirror.com).
- `https://hf-mirror.net` — [operator's HF_ENDPOINT instructions](https://hf-mirror.net/en/docs/quick-start).

These are third-party gateways, not Hugging Face-operated services or guarantees of complete
coverage. Metadata and file availability can differ by repository and revision. This downloader
uses public repository metadata and HTTP file transfers; it does not send Hugging Face login tokens.
Operator claims about throughput, token handling or universal compatibility are not product guarantees.
Legacy limited university model archives are not offered as general HF endpoints:
[TUNA's removal notice](https://mirrors.tuna.tsinghua.edu.cn/news/remove-hugging-face)
explains its old S3 mirror's limitations. ModelScope-backed models, including WeNet, do not use HF settings.

## What RTT means

Opening a source selector measures **backend access RTT in milliseconds**, not IP TTL.
The server sends HEAD to the fixed PyPI `pip` index or fixed HF model metadata endpoint.
Timing includes DNS, connection/TLS and response headers; no model body is downloaded.
A successful HTTP response, including a redirect without following it, establishes endpoint
reachability only. It does not measure model throughput or prove an entire repository works.
Timeouts and failed HTTP responses have no numeric RTT.

Measurements use the current task draft's direct/explicit-proxy/process-proxy policy, including
environment NO_PROXY rules. They run on the server, so container routing may differ from the browser.
Open selectors refresh at five-second intervals without overlapping batches. Closing, navigating
away, hiding the page or changing settings cancels the old request and discards late results.
The backend allows one batch per five seconds, at most three simultaneous requests, each with
a three-second total timeout. Busy requests receive HTTP 429; the next refresh retries.

Only preset destinations can be probed. Custom sources remain usable for downloading but show
no latency measurement. Probe requests never follow redirects, reject private destination DNS
answers and do not return transport exception text or proxy credentials. An explicitly selected
proxy may itself be local, matching the existing task proxy feature.

The lower-left **Backend RTT** is separate: it measures the authenticated browser-to-server
task-list request. It is not a mirror measurement.

## WeNet archive integrity

WeNet archives are resolved from the ModelScope dataset
[`wenet/wenet_pretrained_models`](https://modelscope.cn/datasets/wenet/wenet_pretrained_models).
Its Git LFS repository manifest replaces the former, now-empty OSS directory. Archive requests
pin the manifest revision and verify SHA-256 before safe extraction and atomic publication.
An HTTP response without Content-Length still uses the manifest size and digest. If the manifest
has a digest/revision but no exact size, the task shows an unknown total, caps transfer size, and
still requires the full SHA-256 match. Missing archives, invalid manifests, missing integrity
metadata, size mismatches and checksum failures remain errors; retry retains the task identity.
Published archives record the approved inventory and extracted-file hashes so recovery can
validate a complete cached model even if the worker stopped before its next checkpoint.
