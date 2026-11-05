# 第三方源码

[English](README.md) | **简体中文**

WeNet 固定提交 `d17059667d6afe0680d19b3a4948ab825ef25105`，下载和准备脚本
将原始源码放入 `sources/wenet-<commit>/`。该目录不提交 Git。
可执行运行时安装到 `runtime/`，模型统一由 `OPENLOCALASR_MODELS_DIR` 指定。

WeNet 的 LibTorch 构建依赖由 `scripts/fetch-wenet-deps.sh` 固定版本并校验，
下载缓存位于 `.cache/wenet-deps/`，原生编译中间文件位于 `build/wenet/`。
兼容补丁保留在现有构建脚本中；下载资源、模型与框架分别遵守其许可证。
