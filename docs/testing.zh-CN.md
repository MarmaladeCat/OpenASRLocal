# OpenLocalASR 测试约束

[English](testing.md) | **简体中文**

用 `tests/functional/check_device_matrix.py --realtime` 按录音速度送入 WS PCM，记录客户端首个非空文字、`finish-task` 到最后定稿的耗时。仅连接成功或收到中间结果不等于原生流式。`tests/functional/score_fleurs.py --help` 说明如何以固定清单及低音量子集对新一轮预测计分；未跑完整的组不参与排名。

本文件是本产品开发与发布的验收约束；测试清单见 [可执行场景](../tests/functional/manifest.json)。
必须能在只克隆本仓库的环境运行，不依赖父仓库或其他产品的源码/解释器。

## 本仓库内启动测试

协议单元测试 Python 3.10+；真实推理使用 Python 3.12。用浏览器验证模型设置页。

```bash
python scripts/test.py list --suite core
python scripts/test.py setup --suite unit
python scripts/test.py run --suite unit --allow-skips
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

`setup` 在本产品 `.cache/functional/` 建立协议测试环境；实际模型依赖与权重另在本产品环境中准备，不用协议替身代替。
实际应用运行仍使用自己的运行时。每次 run 在本产品 test-results/functional/ 下产生新的报告与日志。
`--case <ID>` 可以定位单项，不能用单项通过代表整个产品通过。

## 必须覆盖的行为

| 层次               | 必测内容                                                                                             |
| ------------------ | ---------------------------------------------------------------------------------------------------- |
| unit / core        | 模型目录/下载清单校验、安全解包、加载切换的会话锁、认证、HTTP/WS、标点与错误清理                     |
| UI                 | 用浏览器打开 `/settings`，验证鉴权、列出已安装识别模型、依次切换两个模型并确认就绪。 |
| 原生 / 安装 / 服务 | CPU 容器依赖/健康/认证；下载真实模型，以公开固定音频验证非空且正确的定稿；模型未就绪不能算识别通过   |
| 性能               | 模型加载时间、固定音频 RTF、首个结果/总耗时、识别准确率、峰值 RSS；固定 CPU 线程、模型哈希和标点模式 |

包级检查入口示例（须先构建匹配平台的候选包）：

```bash
python tests/check_container.py --image openlocalasr:test
```

## 结果规则

- 测试失败返回非零；环境、依赖或真实设备不足记录为阻塞，不能改为 passed。
- unittest 的 skipped 计入报告，状态为 incomplete；默认返回非零。日常 `--allow-skips` 可允许退出成功，但报告仍不完整，不能作为平台发布验收。
- 仅测试模拟上游/合成音频时，只能声明业务/协议通过，不能声明真实识别、真实麦克风或实机输入通过。
- 发布目标按 OS、CPU、桌面/输入框架、安装形态分别验收。未测的平台不能复制其他平台的通过状态。
- 构建后源码、依赖锁或资源变化应重新确认候选包与源码的一致性。不能用历史报告替代当前候选。
- 测试使用临时 HOME、端口、配置、数据库和虚构 Key，不访问正式用户数据，不重启用户桌面/输入法。

## 源码 GPU 识别验证

按[使用手册](user-guide.zh-CN.md)第 2.6 节启动 FunASR。在另一终端设置同一 API Key，用已知内容的公开录音（16 kHz、单声道 PCM16 WAV，不超过 60 秒）测试两个接口：

```bash
.venv/bin/python tests/functional/check_real_audio.py test-results/sample.wav --expect '录音中的已知短语'
```

非默认实例用 `--url` 或 `--model` 指定。保留推理进程的实际设备日志以及测试输出的 JSON（音频哈希、HTTP 文本、WS 定稿与用时）。两路均匹配短语是功能验证，不是准确率基准。

`tests/functional/check_device_matrix.py --help` 给出真实模型矩阵入口。提供模型根目录、中英文 WAV、参考短语、新结果目录和按服务可见顺序排列的预期 GPU UUID。在两张预留的卡上分别运行 `cpu`、`single`、非默认卡序号、`all`、逆序指定两张卡；镜像内用 `--installed`。另用不挂载 GPU 设备的容器验证 CPU；`check_real_punctuation.py` 使用已配置的模型目录，规则回退不通过。WeNet libtorch 的 GPU 格记为不支持，不算 GPU 通过。

## 性能回归约束

core 套件在不加载权重时检查弱语音、静音、直流、不同网络分块和缓冲上限。部署验收应选一条原始低音量真实录音，通过 HTTP 和 WS 核对已知短语。中断实时会话，确认其占用已释放；继续在同一服务送入数字静音、再送入该录音，检查定稿、就绪状态和活动会话数归零。计算 CER/WER 时保留失败及空转写的完整参考文本，并另报请求失败数。

同一机器/系统/解释器/依赖、固定输入和固定资源哈希；固定 CPU 线程与服务配置。
先预热，再交错运行基线与候选各至少 5 次，记录全部原始样本以及中位数、p95、错误率和峰值内存。
功能与准确率必须同时满足。核心指标中位数劣化超过 10% 或 p95 超过 15% 时，阻止“性能无退化”结论并调查；噪声或样本不足标为未确认。
`core` 的整套执行耗时只是回归耗时，不能代替用户操作延迟或真实 ASR RTF。
基线、测量报告和性能采样放 test-results/，不在源码中保存旧产品发布状态。

## 测试环境归属

Dockerfile、Compose 模板、测试脚本与依赖锁属于可复现源码，可以提交。
容器导出、镜像层、VM 磁盘、ISO、快照、配置秘密、录音和运行报告均放 `.cache/` 或 test-results/，不得纳入 Git。
仅回收本次测试创建的进程、容器和卷；共享 VM 必须隔离实例与正式数据。

## 使用手册配图来源

`docs/images/linux-health.png`：Linux amd64 独立源码服务与 Chrome；`windows-health.png`：Windows 11 amd64 CPU ZIP 在隔离 Python 3.12 环境运行并用 Edge 查看。产品均为 1.0。使用新端口和空模型目录，显式关闭启动模型，再访问真实 `/health`；浏览器缩放 200% 以便阅读。

两图均有意显示 unconfigured，说明 API 存活与模型就绪是两件事；没有模拟 ready，也没有加载真实权重。Windows 测试 Python 使用应用本地 VC++ DLL，不能把截图当作系统级运行库安装或真实推理验收。原始日志与脚本留 test-results/，公开图无私人路径和 Key。
