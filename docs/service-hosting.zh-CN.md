# 无人值守服务部署

[English](service-hosting.md) | **简体中文**

Windows SCM、Linux systemd 和 Docker 托管同一套 HTTP/WS 应用与双语管理页。
监听已启动不代表模型就绪，后者由 `/v1/service` 报告。
默认监听 `127.0.0.1:10095`；在 `/admin` 初始化管理密码，再创建识别 Key。

**首次启动**：设置完成前仅监听回环地址，或通过可信隧道只允许管理员访问。
首次成功提交即完成初始化，请让管理员本人在“创建管理密码”页输入两遍密码。
启动器、部署脚本和监控应使用 `/health` 检查存活，不要调用 `/v1/admin/auth/setup` 预设或分发初始密码。
升级时保留原配置路径和对应的 `.auth.sqlite3` 数据库。若已显示登录页，请用已有密码登录，登录后可自行修改。

## Windows MSI

安装 `OpenLocalASR_0.15.1_windows_amd64.msi`。安装器将私有 Python 和程序放到
`%ProgramFiles%\OpenLocalASR`，向 SCM 注册 `OpenLocalASR` 服务并自动启动。
服务以 LocalSystem 在 Session 0 运行，无需登录桌面；安装向导可选择程序目录。

持久数据位于 `%ProgramData%\OpenASR\localasr`。安装器仅在缺失时创建 `host.json`，
将目录权限限定为 Administrators/System，并校验已有托管文件。
`host.json` 的 `environment` 对象包含绝对路径 `OPENLOCALASR_DATA`，
可选 `OPENLOCALASR_WHEELHOUSE`、`OPENLOCALASR_HOST`、`OPENLOCALASR_PORT`、
`OPENLOCALASR_MODELS_DIR`、`OPENLOCALASR_CONFIG`、`OPENLOCALASR_INFERENCE_PYTHON`。
它不同于网页管理的 `service.json`，不放 Key。
还接受设备、代理及缓存设置：`CUDA_VISIBLE_DEVICES`、`HTTP_PROXY`、`HTTPS_PROXY`、
`NO_PROXY`（含小写形式）、`SSL_CERT_FILE`、`REQUESTS_CA_BUNDLE`、
`HF_HOME`、`MODELSCOPE_CACHE`、`TORCH_HOME`、`XDG_CACHE_HOME`、`PIP_CACHE_DIR`。
路径设置必须为绝对路径，SCM 不继承终端代理或映射盘。
未覆盖 wheelhouse 时，托管入口使用已安装 Python 目录旁的 `wheels/`，
程序目录改变不会在持久配置中留下失效的默认路径。

在“服务”中管理，或用管理员 PowerShell：

```powershell
Get-Service OpenLocalASR
Restart-Service OpenLocalASR
Stop-Service OpenLocalASR
Start-Service OpenLocalASR
```

安装新 MSI 即可升级，也支持同版本重建包。MSI 先停止旧服务，再替换程序并启动新服务；
修复、重装保留托管配置和数据。通过 Windows 应用列表或 `msiexec /x <包.msi>` 卸载：
删除服务注册和程序文件，保留模型、受管环境、凭据、托管配置及日志，重装复用这些数据。
从手工注册的 ZIP 服务迁移时，先停止并取消旧服务注册，保留其数据，
再让安装版托管配置指向原数据目录；MSI 拒绝覆盖同名的非 MSI 服务。

高级独立实例仍可使用 `run.cmd service` CLI，分别设置名称、端口、配置和数据目录；
不要手工取消 MSI 管理的默认服务注册。SCM 停止执行正常清理；
Windows Job Object 回收工作/安装子进程。故障查看 SCM、事件查看器和数据目录的 `service.log`。

## Linux DEB

通过 APT 安装匹配的 amd64/arm64 包：

```bash
sudo apt install ./OpenLocalASR_0.15.1_linux_amd64.deb
systemctl status openlocalasr
sudo systemctl restart openlocalasr
```

DEB 将私有 Python 和程序安装到 `/opt/openlocalasr`，创建 `openlocalasr` 系统账户，
启用 `openlocalasr.service`，在 systemd 主机自动启动。
`/etc/openlocalasr/service.env` 是 dpkg conffile，升级保留修改。
状态默认位于 `/var/lib/OpenASR/localasr`，归服务账户所有，权限为 0700。
在环境文件设置监听地址、端口、模型路径或服务选项后重启。
若移动数据目录，需授予服务账户相应权限。启动器设置包内 wheelhouse；
用 `journalctl -u openlocalasr` 查看日志。

APT/dpkg 升级先停止服务、替换文件再重启。
`sudo apt remove openlocalasr` 停止并删除程序，保留配置及全部服务数据。
`sudo apt purge openlocalasr` 额外删除包提供的环境配置文件，但保留模型、
运行环境、凭据、日志和服务账户。无 systemd 容器遵循 `policy-rc.d`；
容器托管应使用 Docker 部署。

## 数据、Docker 与验收

将 `service.json` 和 `service.auth.sqlite3` 随模型、缓存和运行环境一并保留；
不跨机器复制 venv。卸载不删除这些私有数据目录。
Docker 使用带持久数据/模型卷的 Compose；GPU 容器需兼容驱动和设备接入，
Windows/Linux 原生部署也需兼容驱动。

新建 Linux amd64 实例时，从更新后的产品目录构建轻量控制镜像，或加载配套部署包中的镜像。
下面只透传一张已分配的 GPU，将 `GPU_UUID` 设为该卡完整的 `GPU-…` 标识。仅用 CPU 时去掉 `--gpus`。

```bash
python scripts/build.py --deployment docker --arch amd64 --engine none
docker run -d --name localasr-checked -p 127.0.0.1:10195:10095 \
  --gpus "device=${GPU_UUID:?set GPU_UUID}" -e NVIDIA_DRIVER_CAPABILITIES=compute,utility \
  -v localasr-state:/var/lib/OpenASR/localasr -v localasr-models:/models \
  openlocalasr:0.15.1-linux-amd64-none-cpu
```

镜像名后缀描述控制包。到 `/admin` 将下载目标设为 **CUDA**，勾选完整环境，导入后以“自动”、
容器内 `cuda:0` 部署。升级已有实例时，在维护窗口保留原数据卷、模型卷及其挂载路径并重建容器。
只重启容器不能增加 GPU 透传。两个运行实例不可同时写同一份数据。旧任务无法匹配时，重新导入其归档。

宿主运行 `nvidia-smi -L`，容器运行 `docker exec localasr-checked nvidia-smi -L`；仅容器失败时
核对 NVIDIA Container Toolkit、设备请求与驱动能力。`GET /v1/devices` 仅列设备清单。
核对所选环境的 Torch 构建、`device_available` 及 `GET /v1/deployments` 副本的 `placement`。
驱动或 CUDA 不兼容仍会在执行内核或模型测速时失败；最后用真实音频验证识别。

如果希望在 LocalASR 内部选卡，Docker 使用 `--gpus all`（或 GPU Compose 模板中的
`count: all`），控制服务不要设置 `CUDA_VISIBLE_DEVICES`。设置
`CUDA_DEVICE_ORDER=PCI_BUS_ID` 使数字编号顺序稳定，也可以使用状态页显示的 UUID。
在模型卡勾选 GPU，或在“高级设置 → 副本设备”按顺序填写 `cuda:0,cuda:1` 等设备列表，然后部署。
开放全部显卡不会在全部卡上加载模型，只有选中的副本分配模型显存；单个模型不会跨卡拆分。
将容器从仅开放一张卡改成全部卡前，可用 `cuda:GPU-<UUID>` 保持原来的物理卡；
重新创建后，原来的 `cuda:0` 可能对应另一张卡。

依照[测试要求](testing.zh-CN.md)分别验证安装生命周期、协议/界面、软件包和真实模型。
库导入或进程存活不代表推理验收。
