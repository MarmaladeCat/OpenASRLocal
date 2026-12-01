OpenLocalASR Downloader only / 独立下载器
========================================

中文
----
这是下载工具，不是语音识别服务。它帮助你准备模型和推理依赖离线包，
然后将生成的 ZIP 导入单独安装的 OpenLocalASR 服务。

1. 完整解压到可写目录，不要在压缩软件中直接运行。
2. Windows x64：双击 downloader.cmd。
   Linux：选择匹配 amd64 或 arm64 的 ZIP，在终端运行 sh downloader.sh。
3. 默认打开下载网页；若浏览器没有打开，复制终端显示的完整带 Key 地址。
4. 在“连接与设置”选择并保存目标 OpenLocalASR 的系统/架构及连接方式。
   直连不会继承代理；也可指定 HTTP(S) 代理或使用启动环境代理。
   按侧栏继续选择模型和 CPU/CUDA，点击“核实文件与环境大小”。
   先通过元数据逐项核实模型/依赖的版本与大小；确认后下载完整文件并导出 ZIP。
   提交后进入任务列表，点击任务查看组件进度；可继续安排新任务。
   每个任务使用独立 tasks/<任务ID>/ 目录。完成后保存导入包，使用网页的退出按钮停止下载器。

每个 ZIP 只包含一个系统和架构。根目录是对应的 downloader.cmd 或 downloader.sh、
README.txt 和 app/。app/python/ 为该平台私有运行时，app/wheels/ 为产品和原生组件 wheel。
核心代码和页面共用源码；不混装其他平台运行时。请保留整个 app/，无需另外安装 Python。
任务和全部下载缓存默认保存在启动器旁的 LocalASREnv-0.15.0/。
网页下载设置必须点击“保存设置”才生效；可保存其他绝对目标目录。
PyPI/HF URL 仅在选择自定义来源时可编辑；PyTorch 提供 CPU、cu124、cu128 等来源。
非敏感设置跨重启保留，代理仅在本次下载器会话内生效。
如需指定目录、端口或查看命令行帮助：
  Windows: downloader.cmd --work-dir "D:\ASR downloads" --port 10096
  Linux:   sh downloader.sh --work-dir "$HOME/ASR downloads" --port 10096
  帮助:    downloader.cmd --help 或 sh downloader.sh --help

本包不附带模型权重，不预装推理引擎；原生环境以平台专用数据 wheel 随包提供。
准备推理依赖时应选择与目标服务匹配的
操作系统、CPU 架构和 CPU/CUDA 方案。解析及导出按保存的目标平台处理，与下载器主机无关。
仅源码的原生依赖需要目标平台的预构建 wheel，不能用主机构建产物替代。
Linux 需要 glibc 2.36 或更新版本；Windows 需要匹配的 VC++ 运行库。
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
Each archive exposes only its platform launcher. With no arguments it opens the downloader browser page.
If no browser opens, copy the complete keyed URL printed in the terminal.
In Connection & settings, select and save the destination OpenLocalASR OS/architecture.
Choose Direct (ignore inherited proxies), an explicit HTTP(S) proxy, or process proxy settings.
Follow the sidebar to filter models, select CPU/CUDA, then click Verify files and environment sizes.
Metadata verification shows model/dependency versions and sizes item by item.
Confirm to download complete files and export the ZIP. Open a task for component progress,
or arrange another task. Each task owns tasks/<task-id>/. Use Quit when finished.
Do not share the keyed URL.

Each ZIP contains one OS/architecture, its launcher, README.txt and app/.
Keep all of app/: python/ holds that platform's private runtime; wheels/ holds product
and native-component wheels. Core code and pages share source, not foreign runtimes.
No separate Python installation is needed.
Jobs and all download caches default to LocalASREnv-0.15.0/ beside the launchers.
Changes apply only after Save settings succeeds, including a different absolute target directory.
PyPI/HF URLs are editable only for custom sources. PyTorch offers CPU, cu124, cu128 and other sources.
Non-sensitive preferences persist across restarts; the proxy applies to this session only.
Use --work-dir to choose another location, --port to choose a port, or --help for
command-line actions (examples above). Arguments are forwarded to the downloader.

No model weights or preinstalled inference engines are included; platform-specific native
environment data wheels are supplied in the package. Prepare dependencies for the
service's target OS/architecture and CPU/CUDA choice. Resolution/export follow the saved
destination independently of the downloader host. Source-only native dependencies need a
prebuilt target wheel; host binaries are not substituted. Linux needs glibc 2.36 or newer; Windows needs the matching VC++
runtime. See app/LICENSE and app/licenses/.
WeNet verification/import uses matching prebuilt native assets; Docker and compilers
are not required on either the preparation or offline machine.
For cross-platform WeNet preparation, copy openlocalasr_wenet_native from the target
downloader's app/wheels/ into this downloader's app/wheels/ before verification.
Do not copy its Python runtime.
