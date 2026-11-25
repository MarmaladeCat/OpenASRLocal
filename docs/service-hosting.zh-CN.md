# 无人值守服务部署

[English](service-hosting.md) | **简体中文**

Windows SCM、Linux 原生和 Linux Docker 运行同一套 HTTP/WS 应用、当前模型发现、双语管理页、
模型下载、运行环境安装/检查、部署持久化、多副本、队列与热词。服务启动表示监听可用，模型就绪
另由 `/v1/service` 报告。能加载哪些模型取决于硬件和已安装依赖。

## Windows

将内置 Python ZIP 解压到固定位置；仅 wheels 包先用 Python 3.12 安装。Windows 依赖包含 `pywin32`。
服务管理命令在管理员终端执行。默认以 LocalSystem 在 Session 0 运行，无需登录桌面。
可在“服务”中设置专用账户，授予软件包读取/执行权限，以及数据、模型、运行环境目录的读写权限。

在包外创建私有 UTF-8 托管文件，例如 `C:\ProgramData\OpenASR\localasr-host.json`：

```json
{
  "environment": {
    "OPENLOCALASR_API_KEY": "replace-with-a-private-random-key",
    "OPENLOCALASR_DATA": "C:\\ProgramData\\OpenASR\\localasr",
    "OPENLOCALASR_MODELS_DIR": "C:\\ProgramData\\OpenASR\\localasr\\models",
    "OPENLOCALASR_WHEELHOUSE": "C:\\OpenLocalASR\\wheels",
    "OPENLOCALASR_HOST": "127.0.0.1",
    "OPENLOCALASR_PORT": "10095"
  }
}
```

wheelhouse 使用真实包路径。文件包含 Key，只允许管理员和服务账户读取。文件/目录设置须为绝对路径。
此文件与网页管理部署用的 `service.json` 不同。SCM 不继承终端设置、映射盘或用户代理设置。
Key 不出现在注册的服务命令行中。

托管文件还支持 `CUDA_VISIBLE_DEVICES`、`HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`（含小写形式）、
`SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`，以及绝对缓存路径 `HF_HOME`、`MODELSCOPE_CACHE`、`TORCH_HOME`、
`XDG_CACHE_HOME`、`PIP_CACHE_DIR`。框架和 pip 缓存默认位于数据目录内。

在包目录执行：

```bat
run.cmd service install --config C:\ProgramData\OpenASR\localasr-host.json
run.cmd service start
run.cmd service status
run.cmd service restart
run.cmd service stop
run.cmd service remove
```

安装注册自动启动。`--name NAME` 指定独立实例，每个实例须使用独立端口及数据/配置目录。
卸载先停止服务，仅删除注册，保留全部数据。升级前停止；移动软件包时卸载注册后从新路径重新安装。
修改托管文件后重启。轮转日志位于 `OPENLOCALASR_DATA/service.log`。

停止/关机执行正常应用清理。Windows Job Object 管理工作进程/安装进程，服务意外退出时也会回收。
模型错误在管理页显示，监听或配置失败报告启动失败。启动问题可查 SCM、事件查看器和服务日志。

## Linux 原生

以下 systemd 示例使用预先创建的服务账户和固定软件包路径：

```ini
[Unit]
Description=OpenLocalASR
After=network.target

[Service]
Type=simple
User=openlocalasr
EnvironmentFile=/etc/openlocalasr/service.env
ExecStart=/bin/sh /opt/openlocalasr/run.sh
Restart=on-failure
TimeoutStopSec=120
KillMode=control-group

[Install]
WantedBy=multi-user.target
```

受保护的环境文件设置 `OPENLOCALASR_API_KEY`、`OPENLOCALASR_DATA`，以及可选的监听地址、端口、模型目录
和服务模式。授予账户数据目录写权限。启动器自动设置包内 wheelhouse。SIGTERM 与 SCM 停止进入相同清理流程。

## Linux Docker 与验证

使用随包 Compose，持久化数据/模型卷并保留同一 API Key，给容器足够停止时间。管理与识别 API 共用。
GPU 容器需要 NVIDIA 设备接入，原生 Windows/Linux 需要兼容驱动。

依照[测试要求](testing.zh-CN.md)分别验收生命周期、协议/界面、软件包与真实推理，比较相同模型、音频和设置。
安装、导入及进程存活不代表推理通过，CPU 虚拟机不代表目标硬件 CUDA 验收。
