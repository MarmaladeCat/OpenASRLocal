# OpenLocalASR 安装版服务

[English](README.md) | **简体中文**

OpenLocalASR 1.1.0 通过 HTTP/WS 提供本地识别和网页管理。
Linux DEB、Windows MSI 均自带 Python 3.12。`deployment.json` 记录架构、
引擎变体和 wheel 哈希，安装前核对发行 `SHA256SUMS`。

## 启动与管理

安装器注册自动启动的系统服务。从应用菜单打开 **OpenLocalASR** 或访问 `http://127.0.0.1:10095/admin`，
初始化管理密码，准备模型及环境，再创建部署。为 Portal 单独创建识别 Key。
关闭窗口不停止服务；监听可用不代表模型已经就绪。
桌面快捷方式使用 Windows WebView2 或 Linux WebKitGTK 4.1 和 Python GI，缺少组件时回退到浏览器。

Linux 安装到 `/opt/openlocalasr`，以 `openlocalasr` 账户运行，
数据位于 `/var/lib/OpenASR/localasr`。修改 `/etc/openlocalasr/service.env` 后执行
`sudo systemctl restart openlocalasr`；用 `systemctl status openlocalasr` 或
`journalctl -u openlocalasr` 检查状态和日志。

Windows 默认安装到 `%ProgramFiles%\OpenLocalASR`，以 LocalSystem 运行。
数据和 `host.json` 位于 `%ProgramData%\OpenASR\localasr`。
在“服务”中管理 `OpenLocalASR`，或用管理员 PowerShell 执行 `Restart-Service OpenLocalASR`。
托管文件的 `environment` 对象设置数据、监听及可选设备/缓存/代理参数；
SCM 不继承终端环境。

## 模型与离线准备

轻量服务不含权重和推理引擎。使用匹配联网准备电脑的独立下载器 ZIP：
Windows amd64、Linux amd64 或 Linux arm64。
按目标服务的系统/架构及 CPU/CUDA 方案准备导入 ZIP，再通过**离线导入包**导入。
原生 WeNet 使用目标平台预构建 wheel。服务自动发现包内 wheelhouse，
可用 `OPENLOCALASR_WHEELHOUSE` 覆盖。
Linux 要求 glibc 2.36 及以上；Windows 需要匹配的 Visual C++ 运行库。
CUDA 需要兼容 NVIDIA 驱动；依赖安装不代表真实推理验收。

## 升级与卸载

安装新 DEB/MSI 即可升级，包管理器负责停止和重启服务。
通过 APT 或 Windows 应用列表卸载：删除程序文件及服务注册，
保留模型、受管环境、认证、配置和日志。Linux purge 额外删除
`/etc/openlocalasr/service.env`，但保留数据目录及服务账户。
重装复用数据；保留 `service.json` 和 `service.auth.sqlite3`，不要跨机器复制 venv。
手工注册的旧 Windows 服务需先停止并取消注册，再安装 MSI；
保留旧数据并让新托管配置指向该目录。

发行文档归档保留完整双语使用、管理、离线准备和服务托管指南及其原始路径。
