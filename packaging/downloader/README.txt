OpenLocalASR Downloader only / 独立下载器
========================================

中文
----
这是下载工具，不是语音识别服务。它帮助你准备模型和推理依赖离线包，
然后将生成的 ZIP 导入单独安装的 OpenLocalASR 服务。

1. 完整解压到可写目录，不要在压缩软件中直接运行。
2. Windows x64：双击 downloader.cmd。
   Linux：选择匹配 amd64 或 arm64 的 ZIP，在终端运行 sh downloader.sh。
3. 无参数时打开独立窗口（Windows WebView2 或 Linux WebKitGTK 4.1 + Python GI）。
   缺少组件时回退到浏览器。若未打开，复制终端显示的完整带 Key 地址。
   自定义参数时可加 --desktop 或 --open-browser。关窗不停止任务，退出请用“退出下载器”。
4. 在“连接与设置”选择并保存目标 OpenLocalASR 的系统/架构及连接方式。
   启动器匹配下载机；目标可另选 Windows x64、Linux x64 或 Linux ARM64。
   直连不会继承代理；也可指定 HTTP(S) 代理或使用启动环境代理。
   按侧栏继续选择模型和 CPU/CUDA，点击一次“开始下载”。
   同一任务先核实模型/依赖的版本与大小，保留结果后自动下载完整文件并导出 ZIP。
   任务详情按图标区分模型和环境；返回任务列表可筛选状态，也可继续安排新任务。
   每个任务使用独立 tasks/<任务ID>/ 目录。完成后保存导入包，使用网页的退出按钮停止下载器。

每个 ZIP 只包含一个系统和架构。根目录是对应的 downloader.cmd 或 downloader.sh、
README.txt 和 app/。app/python/ 为该平台私有运行时，app/wheels/ 为产品和原生组件 wheel。
核心代码和页面共用源码；不混装其他平台运行时。请保留整个 app/，无需另外安装 Python。
任务和全部下载缓存默认保存在启动器旁的 LocalASREnv-0.15.0/。
网页下载设置必须点击“保存设置”才生效；可保存其他绝对目标目录。
PyPI/HF URL 仅在选择自定义来源时可编辑；PyTorch 提供 CPU、cu124、cu128 等来源。
非敏感设置跨重启保留，代理仅在本次下载器会话内生效。
如需指定目录、监听地址、端口或查看命令行帮助：
  Windows: downloader.cmd --work-dir "D:\ASR downloads" --port 10096
  Linux:   sh downloader.sh --work-dir "$HOME/ASR downloads" --port 10096
  监听全部 IPv4 网卡：sh downloader.sh --host 0.0.0.0 --port 10096
  Windows 对应：downloader.cmd --host 0.0.0.0 --port 10096
  默认 --host 127.0.0.1；局域网访问时，将打印的 URL 中的 127.0.0.1 换成本机局域网 IP，
  保留端口和 Key。--host 与 --port 一样在每次启动时指定。
  帮助:    downloader.cmd --help 或 sh downloader.sh --help

本包不附带模型权重，不预装推理引擎；原生环境以平台专用数据 wheel 随包提供。
准备推理依赖时应选择与目标服务匹配的
操作系统、CPU 架构和 CPU/CUDA 方案。解析及导出按保存的目标平台处理，与下载器主机无关。
仅源码的原生依赖需要目标平台的预构建 wheel，不能用主机构建产物替代。
Linux 下载器需要 glibc 2.27 或更新版本（Ubuntu 18.04 及以上），自带 Python 3.12，
无需系统 Python 或 Docker。Linux 目标推理服务及 WeNet 原生环境仍要求 glibc 2.36 及以上；
下载器只准备这些文件，不在旧系统上运行推理。Windows 需要匹配的 VC++ 运行库。
WeNet 核实和导入使用匹配目标平台的预构建载荷，不需要安装 Docker 或编译器。
跨平台准备 WeNet 时，从目标平台下载器的 app/wheels/ 复制 openlocalasr_wenet_native wheel
到当前下载器的 app/wheels/，再核实；其他平台的 Python 无需复制。
不要把网页地址中的 Key 发给其他人。许可证见 app/LICENSE 和 app/licenses/。

English
-------
This is the downloader, not the recognition service. Prepare model/dependency ZIPs
here, then import them into a separately installed OpenLocalASR service.

Extract the entire archive into a writable directory. On Windows double-click
downloader.cmd (x64); on Linux select the matching amd64 or arm64 ZIP and run sh downloader.sh.
With no arguments the launcher uses WebView2 on Windows or WebKitGTK 4.1 with Python GI
on Linux, falling back to the browser. If neither opens, use the full keyed URL printed in the terminal.
With custom options add --desktop or --open-browser. Closing the window leaves jobs running.
Match the launcher to this machine. The destination can be Windows x64, Linux x64 or Linux ARM64.
In Connection & settings, select and save the destination OpenLocalASR OS/architecture.
Choose Direct (ignore inherited proxies), an explicit HTTP(S) proxy, or process proxy settings.
Follow the sidebar to filter models, select CPU/CUDA, then click Start download once.
The same task verifies model/dependency versions and sizes, retains the results, then
automatically downloads and exports. Model/environment icons distinguish component progress.
Return to the task list to filter states or arrange another task. Each task owns
tasks/<task-id>/. Use Quit when finished.
Do not share the keyed URL.

Each ZIP contains one OS/architecture, its launcher, README.txt and app/.
Keep all of app/: python/ holds that platform's private runtime; wheels/ holds product
and native-component wheels. Core code and pages share source, not foreign runtimes.
No separate Python installation is needed.
Jobs and all download caches default to LocalASREnv-0.15.0/ beside the launchers.
Changes apply only after Save settings succeeds, including a different absolute target directory.
PyPI/HF URLs are editable only for custom sources. PyTorch offers CPU, cu124, cu128 and other sources.
Non-sensitive preferences persist across restarts; the proxy applies to this session only.
Use --work-dir to choose another location, --host to choose the listening address,
--port to choose a port, or --help for
command-line actions (examples above). Arguments are forwarded to the downloader.
Bind all IPv4 interfaces: sh downloader.sh --host 0.0.0.0 --port 10096
Windows: downloader.cmd --host 0.0.0.0 --port 10096
The default is --host 127.0.0.1. For LAN access, replace 127.0.0.1 in the printed URL
with this machine's LAN IP, keeping the port and key. Both options apply to that launch.

No model weights or preinstalled inference engines are included; platform-specific native
environment data wheels are supplied in the package. Prepare dependencies for the
service's target OS/architecture and CPU/CUDA choice. Resolution/export follow the saved
destination independently of the downloader host. Source-only native dependencies need a
prebuilt target wheel; host binaries are not substituted. The Linux downloader needs glibc 2.27
or newer (Ubuntu 18.04+), with private Python 3.12; no system Python or Docker is needed.
Linux inference-service targets and WeNet native environments still require glibc 2.36+.
The downloader prepares these files without running inference on its older host.
Windows needs the matching VC++ runtime. See app/LICENSE and app/licenses/.
WeNet verification/import uses matching prebuilt native assets; Docker and compilers
are not required on either the preparation or offline machine.
For cross-platform WeNet preparation, copy openlocalasr_wenet_native from the target
downloader's app/wheels/ into this downloader's app/wheels/ before verification.
Do not copy its Python runtime.
