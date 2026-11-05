# OpenLocalASR 功能测试

[English](README.md) | **简体中文**

[manifest.json](manifest.json) 定义两组整体场景；[requirements.txt](requirements.txt)
只安装 HTTP/WS 依赖。

- `service-startup`：实际 CLI 服务进程启动/重启、健康、Key、空模型目录及非法模型管理。
  服务可管理不表示模型就绪；不触发权重下载。
  Windows 回收 venv 启动器及其服务子进程，每轮确认端口关闭后再重启，不能复用残留服务冒充通过。
- `recognition-protocol`：真实 HTTP 整段和 WebSocket 流式传输合成音频，验证认证、
  partial/final 顺序和会话释放。内部模型是模拟工作进程，不代表真实识别质量。

在本产品仓库根目录执行，协议测试使用 Python 3.10+：

```bash
python scripts/test.py setup --suite core
python scripts/test.py run --suite core
```

入口建立本产品 venv 并安装 requirements，执行时设置 `src`、`tests` 搜索路径。直接调试 `check_service.py` 时使用同一环境，它在该解释器下启动本产品源码进程。
两组场景支持 Linux、ARM64 和 Windows；产品没有独立桌面 UI。

环境/下载归 `.cache/`，测试模型目录/日志归 `test-results/`，不进 Git。
真实模型验收使用 Python 3.12，按 [开发说明](../../docs/development.zh-CN.md) 准备模型，再使用 `examples/transcribe.py` 和固定音频；显式指定模型目录，避免复制多份权重。完整验收范围和性能口径见 [测试约束](../../docs/testing.zh-CN.md)。
